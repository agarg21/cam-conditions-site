#!/usr/bin/env python3
"""Thin packed days older than 20 days (Q12c; OWNER D16b approved 2026-11-30, D40 20 days instead of 30, 2026-12-22).

For each packed day (raw-packed/<date>/, scripts/archive_pack.py) older than KEEP_DAYS that is not thinned yet:
  keep  - every frame archive_index.py tags "hourly" (nearest :00 per camera-hour) or "change" (within 1 h of an
          official-status change for the pass)
        - every image named in labels/ (any labelled set) or in a review/ set of this repo (owner swipe/check sets)
        - every frame Claude read (readings/<date>.jsonl, readings/audit-<date>.jsonl; student rows don't count)
        - every frame with a snow hint (bakeoff.snow_hints: official snow/ice report or a snowy reading within
          20 min, or a storm window) - the scarce images future labels are picked from
        - every non-image file (manifest and feed JSON)
  drop  - the rest of the frames
Then rewrite that day's hourly shards with the kept members only, verify every kept member byte-for-byte against the old
shard, and make ONE HF commit: new shards (same names) + index.json (with a "thinned" record) + index/<YYYY-MM>.parquet
without the dropped rows (so the bake-off inventory never lists a frame that is gone). After the commit, re-read 25 kept
frames through scripts/hfraw.py. Nothing is reclaimed from the quota until a super_squash (separate, monthly, D16b):
until then every dropped frame is still in the dataset's git history.

  archive_thin.py [--days 2026-11-26,...] [--dry-run] [--max N]
Workflow (archive.yml): runs on a push of ops/archive-request.json with a "thin" object {"days": [...], "dry_run": bool,
"max": N}; on the nightly cron only when the request file has "thin_auto": true. Writes docs/plan/archive-thin.md
(aggregates only). Needs HF_TOKEN.
"""
import glob
import json
import os
import random
import re
import shutil
import sys
import tempfile
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import hfraw  # noqa: E402

REPO = hfraw.REPO
KEEP_DAYS = 20  # OWNER D40
REPORT = os.path.join(ROOT, "docs", "plan", "archive-thin.md")
RAWPATH = re.compile(r"raw/\d{4}-\d{2}-\d{2}/\d{4}/[A-Za-z0-9_.-]+/\d+\.jpg")
READ_BEFORE, READ_AFTER = 840, 60  # seconds: a reading is made minutes after its run folder's time (HHMM)


def repo_review_paths(d):
    """raw paths of day d named in any review/**/*.json of this repo (owner check and swipe sets)."""
    out = set()
    for f in glob.glob(os.path.join(ROOT, "review", "**", "*.json"), recursive=True):
        try:
            out |= {p for p in RAWPATH.findall(open(f, errors="replace").read()) if p.startswith(f"raw/{d}/")}
        except OSError:
            continue
    return out


def read_times(rows):
    """{(pass, cam): [epoch]} from readings rows, Claude only (student rows are on every camera, not a review)."""
    out = defaultdict(list)
    for r in rows:
        if str(r.get("m", "")).startswith("student"):
            continue
        try:
            out[(r["p"], int(r["c"]))].append(datetime.fromisoformat(r["t"]).astimezone(timezone.utc).timestamp())
        except (KeyError, ValueError, TypeError):
            continue
    return out


def plan_day(frames, protected, reads, hints, hint_of):
    """frames: archive_index.index_day rows (path, pass, cam, t, keep, bytes). Returns ({path: reason}, Counter)."""
    keep, why = {}, Counter()
    for r in frames:
        t = datetime.fromisoformat(r["t"]) if isinstance(r["t"], str) else r["t"]
        ts = t.timestamp()
        reason = r.get("keep") or ""
        if not reason and r["path"] in protected:
            reason = "labelled"
        if not reason and any(-READ_AFTER <= x - ts <= READ_BEFORE for x in reads.get((r["pass"], r["cam"]), ())):
            reason = "read"
        if not reason and hints is not None:
            h = hint_of({"when": t.isoformat(), "pass": r["pass"], "cam": r["cam"]}, hints)
            reason = f"snow-{h}" if h else ""
        if reason:
            keep[r["path"]] = reason
        why[reason or "dropped"] += 1
    return keep, why


def cut(shard_file, off, size):
    with open(shard_file, "rb") as f:
        f.seek(off)
        data = f.read(size)
    if len(data) != size:
        raise IOError(f"short read {shard_file} @{off}: {len(data)} of {size}")
    return data


def rebuild(idx, keep_paths, old_dir, src, dst):
    """Cut kept members (+ every non-image file) out of the old shards in old_dir into src, then pack them into new
    shards in dst with archive_pack.build_shards. Returns (new index, problems)."""
    import archive_pack
    files = []
    for p, ent in sorted(idx.items()):
        if p.endswith(".jpg") and p not in keep_paths:
            continue
        data = cut(os.path.join(old_dir, ent[0]), int(ent[1]), int(ent[2]))
        local = os.path.join(src, p)
        os.makedirs(os.path.dirname(local), exist_ok=True)
        with open(local, "wb") as g:
            g.write(data)
        files.append((p, int(ent[2]), ent[3], False))  # hash kept as listed; bytes checked against the old shard
    d = next(iter(idx)).split("/")[1] if idx else ""
    new, problems = archive_pack.build_shards(d, files, src, dst)
    for p, ent in new.items():  # same bytes as the old shard's member, same size as the old index says
        if ent[2] != int(idx[p][2]) or ent[3] != idx[p][3]:
            problems.append(f"index differs {p}")
    if len(new) != len(files):
        problems.append(f"packed {len(new)} of {len(files)}")
    return new, problems


def days_to_thin(api, today, req_days):
    if req_days:
        return sorted(req_days)
    cutoff = (today - timedelta(days=KEEP_DAYS + 1)).isoformat()
    out = []
    for d in hfraw.packed_days(api):
        if d > cutoff:
            continue
        try:
            if "thinned" in json.load(open(hfraw._dl(f"{hfraw.PACKED}/{d}/index.json"))):
                continue
        except Exception:  # noqa: BLE001
            continue
        out.append(d)
    return out


def report(rows, now):
    head = ["# Archive thinning (Q12c, OWNER D16b + D40)", "",
            f"Updated {now:%Y-%m-%d %H:%MZ} by scripts/archive_thin.py. Aggregates only. Days older than {KEEP_DAYS} days keep "
            "the frame nearest :00 per camera-hour, frames within 1 h of an official-status change, labelled/reviewed/read "
            "frames, frames with a snow hint, and all JSON; the rest is dropped from the packed shards (still in the "
            "dataset's git history until a squash).", "",
            "| day | frames | kept | hourly | change | labelled | read | snow hint | size before | size after | sample re-read | at |",
            "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|"]
    old = []
    if os.path.exists(REPORT):
        old = [x for x in open(REPORT).read().splitlines() if re.match(r"\| \d{4}-\d{2}-\d{2} \|", x)]
    new_days = {r["day"] for r in rows}
    keep = [x for x in old if x.split("|")[1].strip() not in new_days]
    add = []
    for r in rows:
        w = r["why"]
        snow = sum(v for k, v in w.items() if k.startswith("snow-"))
        add.append(f"| {r['day']} | {r['frames']:,} | {r['kept']:,} ({r['kept'] / max(r['frames'], 1):.0%}) | "
                   f"{w.get('hourly', 0):,} | {w.get('change', 0):,} | {w.get('labelled', 0):,} | {w.get('read', 0):,} | "
                   f"{snow:,} | {r['before'] / 1e6:,.0f} MB | {r['after'] / 1e6:,.0f} MB | {r['sample']} | {r['at']} |")
    os.makedirs(os.path.dirname(REPORT), exist_ok=True)
    open(REPORT, "w").write("\n".join(head + sorted(keep + add)) + "\n")


def main():
    args = sys.argv[1:]
    try:
        req = json.load(open(os.path.join(ROOT, "ops", "archive-request.json")))
    except (OSError, ValueError):
        req = {}
    thin = req.get("thin") if isinstance(req.get("thin"), dict) else {}
    event = os.environ.get("GITHUB_EVENT_NAME", "manual")
    if event == "push" and not thin:
        print("thin: no 'thin' request in this push; nothing to do")
        return 0
    if event == "schedule" and not req.get("thin_auto"):
        print("thin: nightly thinning not switched on (thin_auto); nothing to do")
        return 0
    req_days = thin.get("days") or [] if event == "push" else []
    if "--days" in args:
        req_days = [x for x in args[args.index("--days") + 1].split(",") if x]
    dry = "--dry-run" in args or (event == "push" and bool(thin.get("dry_run")))
    nmax = int(args[args.index("--max") + 1]) if "--max" in args else int(thin.get("max") or 2)
    if not os.environ.get("HF_TOKEN"):
        print("HF_TOKEN not set")
        return 1
    import pyarrow as pa
    import pyarrow.compute  # noqa: F401
    import pyarrow.parquet as pq
    from huggingface_hub import CommitOperationAdd, CommitOperationDelete, HfApi, hf_hub_download
    import archive_index as ai
    import bakeoff as b
    api = HfApi(token=os.environ["HF_TOKEN"])
    tok = os.environ["HF_TOKEN"]
    now = datetime.now(timezone.utc)
    today = now.date()
    cutoff = today - timedelta(days=KEEP_DAYS)
    todo = [d for d in days_to_thin(api, today, req_days) if date.fromisoformat(d) < cutoff][:nmax]
    print("to thin:", todo or "nothing", "(dry run)" if dry else "", flush=True)
    if not todo:
        return 0
    label_files = [f.path for f in api.list_repo_tree(REPO, "labels", recursive=True, repo_type="dataset")
                   if f.path.endswith((".jsonl", ".json")) and hasattr(f, "size")]
    label_text = ""
    for f in label_files:
        label_text += open(hf_hub_download(REPO, f, repo_type="dataset", token=tok), errors="replace").read()
    labelled_all = set(RAWPATH.findall(label_text))
    print(f"labels: {len(label_files)} files, {len(labelled_all):,} raw paths named", flush=True)
    pts = ai.coords()
    rows = []
    for d in todo:
        dd = date.fromisoformat(d)
        idx = hfraw.packed_index(d)
        if not idx:
            print(d, "not packed; skip")
            continue
        try:
            if "thinned" in json.load(open(hfraw._dl(f"{hfraw.PACKED}/{d}/index.json"))):
                print(d, "already thinned; skip")
                continue
        except Exception:  # noqa: BLE001 (packed_index just read it; a failure here means not known thinned)
            pass
        files = [(p, int(e[2]), e[3]) for p, e in sorted(idx.items())]
        frames, _ = ai.index_day(dd, files, ai.status_rows(api, dd), pts)
        protected = {p for p in labelled_all if p.startswith(f"raw/{d}/")} | repo_review_paths(d)
        rrows = []
        for name in (f"readings/{d}.jsonl", f"readings/audit-{d}.jsonl"):
            try:
                for x in open(hf_hub_download(REPO, name, repo_type="dataset", token=tok)):
                    try:
                        rrows.append(json.loads(x))
                    except ValueError:
                        continue
            except Exception:  # noqa: BLE001 (no readings that day)
                pass
        hints = b.snow_hints([(dd - timedelta(days=1)).isoformat(), d], hf_hub_download)
        keep, why = plan_day(frames, protected, read_times(rrows), hints, b.hint_of)
        missing = [p for p in protected if p not in idx]
        before = sum(int(e[2]) for e in idx.values())
        after = sum(int(e[2]) for p, e in idx.items() if not p.endswith(".jpg") or p in keep)
        row = {"day": d, "frames": len(frames), "kept": len(keep), "why": why, "before": before, "after": after,
               "sample": "dry run", "at": now.strftime("%Y-%m-%d %H:%MZ")}
        print(f"{d}: {len(frames):,} frames, keep {len(keep):,} {dict(why)}; protected {len(protected)} "
              f"(not in the archive {len(missing)}); {before / 1e6:,.0f} MB -> {after / 1e6:,.0f} MB", flush=True)
        if dry:
            rows.append(row)
            continue
        work = tempfile.mkdtemp(prefix=f"thin-{d}-")
        old_dir, src, dst = (os.path.join(work, x) for x in ("old", "src", "dst"))
        os.makedirs(old_dir)
        shards = sorted({e[0] for e in idx.values()})
        for s in shards:
            hf_hub_download(REPO, f"{hfraw.PACKED}/{d}/{s}", repo_type="dataset", token=tok, local_dir=old_dir)
            shutil.move(os.path.join(old_dir, hfraw.PACKED, d, s), os.path.join(old_dir, s))
        new, problems = rebuild(idx, set(keep), old_dir, src, dst)
        expect = len([p for p in idx if not p.endswith(".jpg") or p in keep])
        if problems or len(new) != expect:
            print("STOP", d, len(new), expect, problems[:10])
            shutil.rmtree(work, ignore_errors=True)
            return 2
        meta = {"at": now.isoformat(timespec="seconds"), "policy": f"OWNER D16b + D40: {KEEP_DAYS} days full",
                "frames_before": len(frames), "frames_kept": len(keep), "bytes_before": before, "bytes_after": after,
                "why": dict(why)}
        json.dump({"v": 1, "day": d, "made": now.isoformat(timespec="seconds"), "thinned": meta, "files": new},
                  open(os.path.join(dst, "index.json"), "w"))
        new_shards = {e[0] for e in new.values()}
        ops = [CommitOperationAdd(f"{hfraw.PACKED}/{d}/{n}", os.path.join(dst, n)) for n in sorted(os.listdir(dst))]
        ops += [CommitOperationDelete(path_in_repo=f"{hfraw.PACKED}/{d}/{s}") for s in shards if s not in new_shards]
        month = f"index/{d[:7]}.parquet"
        try:
            t = pq.read_table(hf_hub_download(REPO, month, repo_type="dataset", token=tok))
            gone = pa.array(sorted(p for p in idx if p.endswith(".jpg") and p not in keep), pa.string())
            mask = pa.compute.invert(pa.compute.and_(pa.compute.equal(t.column("date"), d),
                                                     pa.compute.is_in(t.column("path"), value_set=gone)))
            t2 = t.filter(mask)
            local = os.path.join(work, "month.parquet")
            pq.write_table(t2, local, compression="zstd")
            ops.append(CommitOperationAdd(month, local))
            print(f"{month}: {t.num_rows:,} -> {t2.num_rows:,} rows")
        except Exception as e:  # noqa: BLE001 (no month index: bake-off reads the packed index instead)
            print(f"{month}: not updated ({type(e).__name__})")
        api.create_commit(repo_id=REPO, repo_type="dataset", operations=ops,
                          commit_message=f"thin raw-packed/{d} (D16b/D40): keep {len(keep)} of {len(frames)} frames")
        hfraw._index.pop(d, None)
        sample = random.Random(d).sample(sorted(p for p in new if p.endswith(".jpg")), min(25, len(keep)))
        ok = 0
        for p in sample:
            try:
                ok += hfraw.read(p) == open(os.path.join(src, p), "rb").read()
            except Exception as e:  # noqa: BLE001
                print("re-read failed", p, type(e).__name__, e)
        row["sample"] = f"{ok}/{len(sample)}"
        print(d, "committed; sample re-read", row["sample"], flush=True)
        rows.append(row)
        shutil.rmtree(work, ignore_errors=True)
        if ok != len(sample):
            report(rows, now)
            return 3
    if rows and not dry:
        report(rows, now)
    elif rows:
        report([dict(r, sample="dry run") for r in rows], now)
    return 0


if __name__ == "__main__":
    sys.exit(main())
