#!/usr/bin/env python3
"""Index the raw camera archive and measure it (Q12b, docs/plan/archive.md step 2).

For every complete UTC day under raw/ in the private HF dataset that the month's index does not have yet:
  - list raw/<date>/ once (recursive tree: path, size, content hash; no per-file downloads)
  - read status/<date>.jsonl (+ the days either side) for the official level at each check
  - write one row per saved camera frame to index/<YYYY-MM>.parquet (one HF commit for all months touched)
Each row: t, date, run, pass, cam, path, bytes, hash, dup (same picture as this camera's previous run),
sun (solar elevation at the pass), light, lv (official level at that check), keep (what the thinning policy (FULL_DAYS)
would keep: "hourly" = the frame nearest :00 per camera-hour, "change" = within 1 h of an official-status
change for the pass, "" = dropped after FULL_DAYS days; labeled and reviewed sets are kept separately, not here).

Also writes docs/plan/archive-measure.md: aggregates per day (counts and sizes only, public-safe).
Nothing is packed, moved or deleted here (scripts/archive_pack.py packs; packed days are read from their shard index).

  archive_index.py              index new complete days, commit, write the report
  archive_index.py --rebuild    re-index every complete day
  archive_index.py --dry-run    no HF commit (report still written)
Needs HF_TOKEN (read the dataset; write index/).
"""
import json
import os
import re
import sys
import tempfile
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import bakeoff as b  # noqa: E402  (sun_elevation, bucket; stdlib only at import)
import hfraw  # noqa: E402  (packed days, Q12)

REPO = os.environ.get("HF_DATASET", "agarg20/conditionsnow-cams")
REPORT = os.path.join(ROOT, "docs", "plan", "archive-measure.md")
FRAME = re.compile(r"raw/(\d{4}-\d{2}-\d{2})/(\d{4})/([^/]+)/(\d+)\.jpg$")
FREE_GB = 100
FULL_DAYS = 20  # OWNER D40 (was 30, D16b); scripts/archive_thin.py thins older days
PACKED_DAYS = set()  # filled in main()


def coords():
    """{(pass, cam): (lat, lon)}; corridor cams carry their own point, passes one point for all cams."""
    out = {}
    for name in ("passes.json", "corridors.json"):
        path = os.path.join(ROOT, "config", name)
        if not os.path.exists(path):
            continue
        for p in json.load(open(path))["ready"]:
            for i, c in enumerate(p.get("cams", [])):
                lat, lon = c.get("lat", p.get("lat")), c.get("lon", p.get("lon"))
                if lat is not None and lon is not None:
                    out[(p["slug"], i)] = (lat, lon)
    return out


def content_hash(f):
    lfs = getattr(f, "lfs", None)
    sha = getattr(lfs, "sha256", None) or (lfs.get("sha256") if isinstance(lfs, dict) else None)
    return sha or getattr(f, "xet_hash", None) or f.blob_id


def list_day(api, d):
    """All files under raw/<d>/: [(path, size, hash)]; a packed day (archive_pack.py) comes from its shard index."""
    packed = hfraw.packed_index(d.isoformat()) if d.isoformat() in PACKED_DAYS else {}
    if packed:
        return [(p, e[2], e[3]) for p, e in sorted(packed.items())]
    return [(f.path, f.size or 0, content_hash(f))
            for f in api.list_repo_tree(REPO, f"raw/{d}", recursive=True, repo_type="dataset")
            if hasattr(f, "size")]


def status_rows(api, d):
    """{pass: [(t, level tuple)]} for d-1..d+1, sorted; missing days are empty."""
    from huggingface_hub import hf_hub_download
    rows = defaultdict(list)
    for x in (d - timedelta(days=1), d, d + timedelta(days=1)):
        try:
            path = hf_hub_download(REPO, f"status/{x.isoformat()}.jsonl", repo_type="dataset",
                                   token=os.environ.get("HF_TOKEN"))
        except Exception:  # noqa: BLE001 (404 for days before Q4 or after today)
            continue
        for line in open(path):
            try:
                r = json.loads(line)
                rows[r["p"]].append((datetime.fromisoformat(r["t"]), (r.get("lv"), r.get("op"), r.get("ch"))))
            except (ValueError, KeyError):
                continue
    return {p: sorted(set(v), key=lambda x: x[0]) for p, v in rows.items()}


def changes(status):
    """{pass: [times the official level/open/chains differed from the previous check]}."""
    out = {}
    for p, rows in status.items():
        out[p] = [t for (t, s), (_, prev) in zip(rows[1:], rows) if s != prev]
    return out


def index_day(d, files, status, pts):
    """Rows for one day plus per-day aggregates."""
    chg = changes(status)
    lv_at = {(p, t.strftime("%Y-%m-%d%H%M")): s[0] for p, rows in status.items() for t, s in rows}
    frames, other = [], []
    for path, size, h in files:
        m = FRAME.match(path)
        if not m:
            other.append((path, size))
            continue
        t = datetime.strptime(m.group(1) + m.group(2), "%Y-%m-%d%H%M").replace(tzinfo=timezone.utc)
        frames.append({"t": t, "date": m.group(1), "run": m.group(2), "pass": m.group(3), "cam": int(m.group(4)),
                       "path": path, "bytes": size, "hash": h})
    frames.sort(key=lambda r: (r["pass"], r["cam"], r["t"]))
    prev = {}
    nearest = {}  # (pass, cam, hour) -> row nearest :00
    for r in frames:
        k = (r["pass"], r["cam"])
        r["dup"] = prev.get(k) == r["hash"]
        prev[k] = r["hash"]
        ll = pts.get(k)
        r["sun"] = round(b.sun_elevation(ll[0], ll[1], r["t"]), 1) if ll else None
        r["light"] = b.bucket(r["sun"]) if ll else ""
        r["lv"] = lv_at.get((r["pass"], r["date"] + r["run"])) or ""
        top = r["t"].replace(minute=0)
        for hour in (top, top + timedelta(hours=1)):  # :50 is nearer the next hour's :00 than :05 is
            off = abs((r["t"] - hour).total_seconds())
            key = (r["pass"], r["cam"], hour)
            if hour.date() == r["t"].date() and (key not in nearest or off < nearest[key][0]):
                nearest[key] = (off, id(r))
    hourly = {v[1] for v in nearest.values()}
    for r in frames:
        if id(r) in hourly:
            r["keep"] = "hourly"
        elif any(abs((r["t"] - c).total_seconds()) <= 3600 for c in chg.get(r["pass"], [])):
            r["keep"] = "change"
        else:
            r["keep"] = ""
    runs = {r["run"] for r in frames} | {p.split("/")[2] for p, _ in other if p.count("/") >= 3}
    feeds = defaultdict(int)
    for p, s in other:
        feeds[p.rsplit("/", 1)[-1]] += s
    agg = {
        "date": d.isoformat(), "runs": len(runs), "cams": len({(r["pass"], r["cam"]) for r in frames}),
        "frames": len(frames), "img_bytes": sum(r["bytes"] for r in frames),
        "json_files": len(other), "json_bytes": sum(s for _, s in other), "feeds": dict(feeds),
        "dup": sum(r["dup"] for r in frames), "dup_bytes": sum(r["bytes"] for r in frames if r["dup"]),
        "light": {k: sum(r["light"] == k for r in frames) for k in ("day", "twilight", "night", "")},
        "keep_hourly": sum(r["keep"] == "hourly" for r in frames),
        "keep_change": sum(r["keep"] == "change" for r in frames),
        "keep_bytes": sum(r["bytes"] for r in frames if r["keep"]),
        "status_changes": sum(len(v) for p, v in chg.items() if any(c.date() == d for c in v)),
    }
    for r in frames:
        r["t"] = r["t"].isoformat()
    return frames, agg


def mb(x):
    return f"{x / 1e6:,.0f} MB" if x < 1e9 else f"{x / 1e9:.2f} GB"


def sample_lines(log, now, how):
    """Q44 (OWNER D61): the sampler's own tally per UTC day, as each collect run counted it (HF sample/state.json "log",
    scripts/sample.apply). Counts and sizes only. In shadow mode nothing is dropped: the kept columns say what mode "on"
    would have stored. Today's row is the day so far."""
    if not isinstance(log, dict) or not log:
        return []
    out = ["", f"## Sampling at save time (Q44, OWNER D61; config/sample.json mode now: {how})", "",
           "Counted by scripts/sample.py in each collect run. Shadow = it decided and logged but still stored every frame, so "
           "'kept' is what mode on would store. Why: first rule that kept the frame (snow hint, strip, read, change, sample, "
           "nosignal); dropped = not stored (in shadow: would not be). Camera images only: JSON, readings, status and thumbs are always stored.", "",
           "| day | mode | runs | frames | kept | images | kept size | why kept |",
           "|---|---|---:|---:|---:|---:|---:|---|"]
    last = past = None
    for d in sorted(log):
        r = log[d] if isinstance(log[d], dict) else {}
        n, k = int(r.get("frames") or 0), int(r.get("kept") or 0)
        tot, kmb = float(r.get("mb") or 0), float(r.get("kept_mb") or 0)
        why = {w: c for w, c in (r.get("why") or {}).items() if w != "dropped"}
        so_far = " (so far)" if d >= now.strftime("%Y-%m-%d") else ""
        out.append(f"| {d}{so_far} | {r.get('mode') or 'shadow'} | {int(r.get('runs') or 0)} | {n:,} | "
                   f"{k:,} ({k / max(n, 1):.0%}) | {mb(tot * 1e6)} | {mb(kmb * 1e6)} ({kmb / max(tot, 1e-9):.0%}) | "
                   + ", ".join(f"{w} {c:,}" for w, c in sorted(why.items(), key=lambda x: -x[1])) + " |")
        if not so_far:
            past = (d, r)
            if int(r.get("runs") or 0) >= 80:
                last = (d, r)
    if last or past:
        d, r = last or past
        out += ["", f"- Latest {'full ' if last else ''}day {d} ({int(r.get('runs') or 0)} runs): {mb(float(r.get('kept_mb') or 0) * 1e6)} of {mb(float(r.get('mb') or 0) * 1e6)} "
                f"camera images kept, {int(r.get('kept') or 0):,} of {int(r.get('frames') or 0):,} frames."]
    return out


def report(aggs, now, sample_log=None, sample_mode="off"):
    days = sorted(aggs, key=lambda a: a["date"])
    full = [a for a in days if a["runs"] >= 80] or days
    last = full[-1] if full else None
    lines = [
        "# Archive measurement (Q12b)", "",
        f"Made {now:%Y-%m-%d %H:%MZ} by scripts/archive_index.py from the private dataset's file tree "
        "(sizes as stored) and status/ files. Aggregates only. Complete UTC days; frames = saved camera JPEGs.",
        f"Dup = the same picture as that camera's previous run (the DOT had not refreshed it). Kept after {FULL_DAYS} days "
        "= what docs/plan/archive.md's policy would keep (frame nearest :00 per camera-hour, plus frames within "
        "1 h of an official-status change); labelled, reviewed, read and snow-hinted frames are also kept (archive_thin.py) "
        "and not counted here.", "",
        f"| day | runs | cameras | frames | images | mean | JSON files | JSON | dup frames | kept after {FULL_DAYS} d | kept size |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for a in days:
        n = a["frames"] or 1
        kept = a["keep_hourly"] + a["keep_change"]
        lines.append(f"| {a['date']} | {a['runs']} | {a['cams']} | {a['frames']:,} | {mb(a['img_bytes'])} | "
                     f"{a['img_bytes'] / n / 1e3:.0f} KB | {a['json_files']:,} | {mb(a['json_bytes'])} | "
                     f"{a['dup']:,} ({a['dup'] / n:.0%}) | {kept:,} ({kept / n:.0%}) | {mb(a['keep_bytes'])} |")
    if last:
        n = last["frames"] or 1
        per_cam = last["img_bytes"] / max(last["cams"], 1)
        day_bytes = last["img_bytes"] + last["json_bytes"]
        kept_day = last["keep_bytes"] + last["json_bytes"] * min(1, 24 / max(last["runs"], 1))  # keep hourly runs' JSON
        files_day = last["frames"] + last["json_files"]
        lines += [
            "", f"## Latest complete day: {last['date']}", "",
            f"- Light: day {last['light']['day']:,}, twilight {last['light']['twilight']:,}, night "
            f"{last['light']['night']:,} frames; official-status changes that day: {last['status_changes']}.",
            f"- Per camera per day: {per_cam / 1e6:.1f} MB of images; whole day {mb(day_bytes)} in {files_day:,} files.",
            f"- JSON by feed: " + ", ".join(f"{k} {mb(v)}" for k, v in sorted(last["feeds"].items(), key=lambda x: -x[1])[:6]) + ".",
            f"- Duplicates: {last['dup']:,} frames ({last['dup'] / n:.0%}, {mb(last['dup_bytes'])}) repeat the previous run's picture.",
            f"- Unthinned, {FREE_GB} GB lasts ~{FREE_GB * 1e9 / day_bytes:,.0f} days at this rate (ignores growth and what is already stored).",
            f"- With the policy, a day older than {FULL_DAYS} days shrinks to ~{mb(kept_day)} "
            f"({(last['keep_hourly'] + last['keep_change']) / n:.0%} of frames): {FULL_DAYS} days full ≈ {mb(FULL_DAYS * day_bytes)}, "
            f"then +{mb(kept_day)}/day ≈ ~{max(0, (FREE_GB * 1e9 - FULL_DAYS * day_bytes)) / kept_day / 30.4:,.0f} months more to {FREE_GB} GB.",
        ]
    try:  # best effort: a bad tally never stops the index, pack or thin steps
        lines += sample_lines(sample_log, now, sample_mode)
    except Exception as ex:  # noqa: BLE001
        print("sample section left out:", type(ex).__name__, str(ex)[:120])
    os.makedirs(os.path.dirname(REPORT), exist_ok=True)
    open(REPORT, "w").write("\n".join(lines) + "\n")
    return lines


def main():
    if not os.environ.get("HF_TOKEN"):
        print("HF_TOKEN not set")
        return 1
    import pyarrow as pa
    import pyarrow.compute  # noqa: F401  (pa.compute.is_in)
    import pyarrow.parquet as pq
    from huggingface_hub import CommitOperationAdd, HfApi, hf_hub_download
    api = HfApi(token=os.environ["HF_TOKEN"])
    now = datetime.now(timezone.utc)
    today = now.date()
    PACKED_DAYS.update(hfraw.packed_days(api))
    days = sorted({date.fromisoformat(f.path.split("/")[1])
                   for f in api.list_repo_tree(REPO, "raw", repo_type="dataset")
                   if re.fullmatch(r"raw/\d{4}-\d{2}-\d{2}", f.path)} | {date.fromisoformat(x) for x in PACKED_DAYS})
    days = [d for d in days if d < today]
    months = defaultdict(list)
    for d in days:
        months[d.strftime("%Y-%m")].append(d)
    pts = coords()
    tmp = tempfile.mkdtemp()
    ops, aggs = [], []
    agg_path = "index/days.json"
    try:
        old_aggs = {a["date"]: a for a in json.load(open(hf_hub_download(REPO, agg_path, repo_type="dataset",
                                                                          token=os.environ["HF_TOKEN"])))}
    except Exception:  # noqa: BLE001 (first run)
        old_aggs = {}
    for month, ds in sorted(months.items()):
        name = f"index/{month}.parquet"
        old = None
        if "--rebuild" not in sys.argv:
            try:
                old = pq.read_table(hf_hub_download(REPO, name, repo_type="dataset", token=os.environ["HF_TOKEN"]))
            except Exception:  # noqa: BLE001 (no index for this month yet)
                old = None
        have = set(old.column("date").to_pylist()) if old is not None else set()
        todo = [d for d in ds if d.isoformat() not in have or d.isoformat() not in old_aggs]
        if not todo:
            aggs += [old_aggs[d.isoformat()] for d in ds if d.isoformat() in old_aggs]
            continue
        rows = []
        for d in ds:
            if d not in todo:
                aggs.append(old_aggs[d.isoformat()])
                continue
            files = list_day(api, d)
            fr, agg = index_day(d, files, status_rows(api, d), pts)
            print(f"{d}: {agg['runs']} runs, {agg['frames']} frames, {agg['img_bytes'] / 1e9:.2f} GB, "
                  f"dup {agg['dup']}, keep {agg['keep_hourly'] + agg['keep_change']}")
            rows += fr
            aggs.append(agg)
        table = pa.Table.from_pylist(rows) if rows else None
        if old is not None:
            keep = [x for x in have if x not in {d.isoformat() for d in todo}]
            old = old.filter(pa.compute.is_in(old.column("date"), value_set=pa.array(keep, pa.string())))
            table = pa.concat_tables([old, table.cast(old.schema)]) if table is not None else old
        local = os.path.join(tmp, f"{month}.parquet")
        pq.write_table(table, local, compression="zstd")
        ops.append(CommitOperationAdd(name, local))
        print(f"{name}: {table.num_rows:,} rows, {os.path.getsize(local) / 1e6:.1f} MB")
    local = os.path.join(tmp, "days.json")
    json.dump(sorted(aggs, key=lambda a: a["date"]), open(local, "w"), indent=1)
    ops.append(CommitOperationAdd(agg_path, local))
    sample_log, sample_mode = {}, "off"
    try:  # Q44: the sampler's tally; best effort, the report goes on without it
        import sample
        sample_mode = sample.mode()
        sample_log = json.load(open(hf_hub_download(REPO, sample.STATE_PATH, repo_type="dataset",
                                                    token=os.environ["HF_TOKEN"]))).get("log") or {}
    except Exception as ex:  # noqa: BLE001
        print("sample log not read:", type(ex).__name__, str(ex)[:120])
    print("\n".join(report(aggs, now, sample_log, sample_mode)))
    if "--dry-run" in sys.argv or len(ops) == 1 and old_aggs:
        print("no commit" if "--dry-run" in sys.argv else "nothing new to index")
        return 0
    api.create_commit(repo_id=REPO, repo_type="dataset", operations=ops,
                      commit_message=f"index: {', '.join(o.path_in_repo for o in ops)}")
    print("committed", len(ops), "files")
    return 0


if __name__ == "__main__":
    sys.exit(main())
