#!/usr/bin/env python3
"""Storm check report (Q14, owner 2026-11-28: "check the quality during / after a storm").

For every storm window in the private HF dataset's readings/storms.json (written by read_cams.py storm mode), compares
during the window plus the 12 h after:
  - Sonnet readings vs their Opus re-reads ("why": "storm") on lane snow (bare / snow / can't tell), all pairs and the
    pairs where Sonnet was sure (k >= 0.7, the only readings the site shows);
  - the share of Sonnet readings answered at k >= 0.7;
  - lead time: when the cameras (confident readings, either camera) first showed snow on the lanes, or bare again,
    vs when the official report (status/ history) changed to snow or ice, or back.
Writes aggregates only to docs/bakeoff/storm-<window start date>-<pass>.md (no per-image readings: they stay on HF).

Optionally exports a 100-image owner check set for the window (light-balanced: up to 60 day, 15 twilight, 25 night;
every image that has a reading first) to review/<set>/img/<id>.jpg (640 px) + review/<set>/items.json, model readings
NOT included (same shape as review_export.py, so the owner check page works the same way).

Trigger: push ops/storm-request.json {"pass": "<slug>" (optional), "export": true|false, "requested": "..."}.
Env: HF_TOKEN. STORM_LOCAL=1 skips the download and reads readings/ and history/ as they are (for tests).
"""
import json
import os
import sys
from collections import Counter
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hfraw  # noqa: E402  (loose or packed raw files, Q12)
import bakeoff as b  # noqa: E402  (sun_elevation, bucket, collapse_v2; stdlib-only at import)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPO = os.environ.get("HF_DATASET", "agarg20/conditionsnow-cams")
RDIR, HDIR = os.path.join(ROOT, "readings"), os.path.join(ROOT, "history")
SHOW_K = 0.7
AFTER = timedelta(hours=12)
OFFICIAL = {"snowice": "snow", "closed": "snow", "clear": "bare", "caution": "bare"}  # status/ "lv" -> lanes
WANT = {"day": 60, "twilight": 15, "night": 25}


def days(a, z):
    d, out = a.date(), []
    while d <= z.date():
        out.append(d)
        d += timedelta(days=1)
    return out


def pull(windows_days):
    """Download storms.json, then the readings, audit and status files for the days the windows cover."""
    from huggingface_hub import hf_hub_download
    try:
        from huggingface_hub.errors import RemoteEntryNotFoundError as Missing
    except ImportError:
        from huggingface_hub.utils import EntryNotFoundError as Missing
    tok = os.environ["HF_TOKEN"]

    def get(path, local_dir, dest):
        try:
            p = hf_hub_download(REPO, path, repo_type="dataset", token=tok, local_dir=local_dir)
            os.replace(p, dest)
            return True
        except Missing:
            return False

    if windows_days is None:
        os.makedirs(RDIR, exist_ok=True)
        get("readings/storms.json", RDIR, os.path.join(RDIR, "storms.json"))
        return
    os.makedirs(HDIR, exist_ok=True)
    for d in windows_days:
        for name in (f"{d.isoformat()}.jsonl", f"audit-{d.isoformat()}.jsonl"):
            get(f"readings/{name}", RDIR, os.path.join(RDIR, name))
        get(f"status/{d.isoformat()}.jsonl", HDIR, os.path.join(HDIR, f"{d.isoformat()}.jsonl"))


def rows(path):
    out = []
    try:
        for line in open(path):
            try:
                r = json.loads(line)
                r["_t"] = datetime.fromisoformat(r["t"])
                out.append(r)
            except (ValueError, KeyError):
                pass
    except FileNotFoundError:
        pass
    return out


def windows(storms, now, only=None):
    out = []
    for slug, hist in storms.items():
        if only and slug != only:
            continue
        for h in hist:
            a, last = datetime.fromisoformat(h["since"]), datetime.fromisoformat(h["last"])
            out.append({"pass": slug, "since": a, "last": last, "end": last + AFTER, "why": h.get("why", ""),
                        "closed": now >= last + AFTER})
    return sorted(out, key=lambda w: w["since"])


def lanes(r):
    return b.collapse_v2(r.get("s"))


def pct(a, n):
    return f"{a}/{n} ({a / n:.0%})" if n else "0/0"


def mins(td):
    m = round(td.total_seconds() / 60)
    return f"{abs(m)} min {'before' if m < 0 else 'after'}"


def report(w, passes, now):
    slug, a, z = w["pass"], w["since"], min(w["end"], now)
    p = passes.get(slug, {"name": slug, "lat": 0, "lon": 0})
    ds = days(a, z)
    son = [r for d in ds for r in rows(os.path.join(RDIR, f"{d.isoformat()}.jsonl"))
           if r.get("p") == slug and a <= r["_t"] <= z]
    aud = {(r["t"], r.get("c")): r for d in ds for r in rows(os.path.join(RDIR, f"audit-{d.isoformat()}.jsonl"))
           if r.get("p") == slug and r.get("why") == "storm" and a <= r["_t"] <= z}
    st = sorted((r for d in ds for r in rows(os.path.join(HDIR, f"{d.isoformat()}.jsonl"))
                 if r.get("p") == slug and a - timedelta(hours=1) <= r["_t"] <= z), key=lambda r: r["_t"])
    son.sort(key=lambda r: r["_t"])
    light = Counter(b.bucket(b.sun_elevation(p["lat"], p["lon"], r["_t"])) for r in son)
    sure = [r for r in son if float(r.get("k") or 0) >= SHOW_K and lanes(r) != "unknown"]
    title = f"Storm check: {p['name']}, {a:%Y-%m-%d %H:%MZ} to {z:%Y-%m-%d %H:%MZ}"
    L = [f"# {title}", "",
         f"Trigger: {w['why'] or 'not recorded'}. Storm mode from {a:%H:%MZ %b %d}, last trigger {w['last']:%H:%MZ %b %d}, "
         f"window (+12 h) {'closed' if w['closed'] else 'still open'} at {w['end']:%H:%MZ %b %d}. Report made {now:%Y-%m-%d %H:%MZ}.",
         "Aggregates only; per-image readings stay in the private dataset. Readings run in daylight and twilight only.", "",
         "## Our readings (Sonnet, prompt pass-v4)", "",
         f"- Readings: {len(son)} ({', '.join(f'{k} {v}' for k, v in light.most_common()) or 'none'}), "
         f"{len({r['t'] for r in son})} reading runs.",
         f"- Answered (k >= {SHOW_K}, lanes bare or snow): {pct(len(sure), len(son))}.",
         f"- Sure readings: {', '.join(f'{k} {v}' for k, v in Counter(lanes(r) for r in sure).most_common()) or 'none'}; "
         f"snow falling seen in {sum(r.get('f') == 'y' for r in son)} of {len(son)}.", ""]
    pairs = [(r, aud[(r["t"], r.get("c"))]) for r in son if (r["t"], r.get("c")) in aud]
    L += ["## Sonnet vs Opus re-read (storm mode re-reads every reading)", ""]
    if pairs:
        sp = [(s, o) for s, o in pairs if float(s.get("k") or 0) >= SHOW_K and lanes(s) != "unknown"]
        L += ["| set | pairs | same lanes answer | Sonnet snow, Opus bare | Sonnet bare, Opus snow | snow falling agrees |",
              "|---|---:|---:|---:|---:|---:|"]
        for name, ps in (("all readings", pairs), (f"Sonnet sure (k >= {SHOW_K})", sp)):
            n = len(ps)
            L.append(f"| {name} | {n} | {pct(sum(lanes(s) == lanes(o) for s, o in ps), n)} "
                     f"| {sum(lanes(s) == 'snow' and lanes(o) == 'bare' for s, o in ps)} "
                     f"| {sum(lanes(s) == 'bare' and lanes(o) == 'snow' for s, o in ps)} "
                     f"| {pct(sum(s.get('f') == o.get('f') for s, o in ps), n)} |")
        firm = [(s, o) for s, o in pairs if lanes(o) in ("bare", "snow")]
        L += ["", "Per class, Opus re-read as reference (Q19; pairs where Opus says bare or snow; Sonnet below the gate or "
              "unknown = can't tell, a miss for recall):", "",
              "| Sonnet gate | snow precision | snow recall | bare precision | bare recall | answered |",
              "|---|---:|---:|---:|---:|---:|"]
        for g, name in ((SHOW_K, f"k >= {SHOW_K} (live)"), (0.5, "k >= 0.5"), (0.0, "no gate")):
            ans = [(lanes(s) if lanes(s) != "unknown" and float(s.get("k") or 0) >= g else "cant", lanes(o)) for s, o in firm]
            cells = []
            for c in ("snow", "bare"):
                hit = sum(a == c and o == c for a, o in ans)
                cells += [pct(hit, sum(a == c for a, _ in ans)), pct(hit, sum(o == c for _, o in ans))]
            L.append(f"| {name} | " + " | ".join(cells) + f" | {pct(sum(a != 'cant' for a, _ in ans), len(ans))} |")
        L += ["", f"Opus lanes on all pairs: {', '.join(f'{k} {v}' for k, v in Counter(lanes(o) for _, o in pairs).most_common())}. "
              f"Readings without a re-read: {len(son) - len(pairs)} (re-read failed or ran out of budget pace).", ""]
    else:
        L += ["No Opus re-reads found for this window.", ""]
    L += ["## Official report in the window", ""]
    if st:
        labels = Counter(r["lb"] for r in st if r["_t"] >= a)
        L.append(f"- Checks: {sum(1 for r in st if r['_t'] >= a)}; wording seen: "
                 + "; ".join(f"“{k}” {v}x" for k, v in labels.most_common()) + ".")
        ups = sorted({datetime.fromisoformat(r["up"]).astimezone(timezone.utc) for r in st if r.get("up") and r["_t"] >= a})
        L.append(f"- Report updated {len(ups)} time(s) in the window"
                 + (f" (first {ups[0]:%H:%MZ %b %d}, last {ups[-1]:%H:%MZ %b %d})" if ups else "") + ".")
        ch = [(st[i]["_t"], st[i - 1]["lb"], st[i]["lb"]) for i in range(1, len(st)) if st[i]["lb"] != st[i - 1]["lb"]]
        L.append(f"- Changes: {len(ch)}" + ("" if not ch else ": " + "; ".join(
            f"{t:%H:%MZ %b %d} “{x}” → “{y}”" for t, x, y in ch[:12])) + ".")
    else:
        L.append("- No official status rows for this window.")
    L += ["", "## Lead time (cameras vs official report)", ""]

    def first(seq, want, after=None):
        return next((t for t, v in seq if v == want and (after is None or t > after)), None)
    cam = [(r["_t"], lanes(r)) for r in sure]
    off = [(r["_t"], OFFICIAL.get(r["lv"], "unknown")) for r in st]
    c_snow, o_snow = first(cam, "snow"), first(off, "snow")
    cs = f"cameras first {c_snow:%H:%MZ %b %d}" if c_snow else f"cameras never showed it at k >= {SHOW_K}"
    if not o_snow:
        os_ = "official report never said snow or ice"
    elif o_snow <= a:
        os_ = "official report already said snow or ice at window start"
    else:
        os_ = f"official report first {o_snow:%H:%MZ %b %d}" + (f" (cameras {mins(c_snow - o_snow)} the report)" if c_snow else "")
    L.append(f"- Snow on the lanes: {cs}; {os_}.")
    c_bare = first(cam, "bare", c_snow) if c_snow else None
    o_bare = first(off, "bare", o_snow) if o_snow else None
    if c_snow or o_snow:
        L.append(f"- Bare again: cameras {f'{c_bare:%H:%MZ %b %d}' if c_bare else 'not seen'}; official "
                 f"{f'{o_bare:%H:%MZ %b %d}' if o_bare else 'not seen'}"
                 + (f" (cameras {mins(c_bare - o_bare)} the report)" if c_bare and o_bare else "") + ".")
    L += ["", "Note: the official report covers the whole pass and a camera one spot; “snow in places” vs one bare camera is not an error.", ""]
    return L, son


def raw_folders(api, d):
    try:
        loose = [x.path for x in api.list_repo_tree(REPO, path_in_repo=f"raw/{d.isoformat()}", repo_type="dataset")]
        return loose or hfraw.run_folders(d.isoformat())
    except Exception as ex:
        packed = hfraw.run_folders(d.isoformat())
        if packed:
            return packed
        print("raw listing failed", d, type(ex).__name__)
        return []


def saved_cams(folder, slug, ncam):
    """Q44 (sampling at save time, OWNER D61): the camera numbers of `slug` this run folder really holds, from its
    manifest ('saved' False = offline, refused or sampled out). Without a readable manifest:
    every camera, as before, and a missing image is counted later."""
    try:
        with open(hfraw.local(f"{folder}/manifest.json")) as fh:
            m = json.load(fh)
        cams = m.get("cams")
        if not isinstance(cams, list):
            raise ValueError("no cams")
    except Exception:  # noqa: BLE001
        return list(range(ncam))
    return sorted({c["cam"] for c in cams if isinstance(c, dict) and c.get("pass") == slug and c.get("saved")
                   and isinstance(c.get("cam"), int) and 0 <= c["cam"] < ncam})


def export(w, passes, son, set_name):
    """Up to 100 images of the window, light-balanced, read images first; no model readings written."""
    from huggingface_hub import HfApi, hf_hub_download
    from PIL import Image
    tok = os.environ["HF_TOKEN"]
    api = HfApi(token=tok)
    p = passes[w["pass"]]
    ncam = len(p.get("cams", [])) or 2
    z = min(w["end"], datetime.now(timezone.utc))
    folders = []
    for d in days(w["since"], z):
        for f in raw_folders(api, d):
            hhmm = f.rsplit("/", 1)[-1]
            try:
                t = datetime.strptime(d.isoformat() + hhmm, "%Y-%m-%d%H%M").replace(tzinfo=timezone.utc)
            except ValueError:
                continue
            if w["since"] - timedelta(minutes=5) <= t <= z:
                folders.append((f, t))
    import concurrent.futures as cf
    with cf.ThreadPoolExecutor(6) as ex:  # one manifest per run: only frames we stored (Q44 sampling drops most bare ones)
        held = list(ex.map(lambda ft: saved_cams(ft[0], w["pass"], ncam), folders))
    cands = []
    for (f, t), cs in zip(folders, held):
        for c in cs:
            cands.append({"path": f"{f}/{w['pass']}/{c}.jpg", "cam": c, "_t": t,
                          "light": b.bucket(b.sun_elevation(p["lat"], p["lon"], t))})
    read = {(r.get("c"), r["_t"].replace(second=0, microsecond=0)) for r in son}

    def was_read(x):
        return any((x["cam"], x["_t"] + timedelta(minutes=m)) in read for m in range(0, 6))
    picked = []
    for light, k in WANT.items():
        pool = [x for x in cands if x["light"] == light]
        first = [x for x in pool if was_read(x)]
        rest = [x for x in pool if not was_read(x)]
        take = first[:k]
        if len(take) < k and rest:  # spread the rest evenly over the window
            step = max(1, len(rest) / (k - len(take)))
            take += [rest[int(i * step)] for i in range(min(k - len(take), len(rest)))]
        picked += take
    short = 100 - len(picked)
    if short > 0:  # fill from whatever light is left
        left = [x for x in cands if x not in picked]
        picked += left[:short]
    out = os.path.join(ROOT, "review", set_name)
    os.makedirs(os.path.join(out, "img"), exist_ok=True)
    picked.sort(key=lambda x: (x["_t"], x["cam"]))
    import random
    random.Random(29).shuffle(picked)
    items, miss = [], 0
    for x in picked:
        try:
            local = hfraw.local(x["path"])
            im = Image.open(local).convert("RGB")
        except Exception:
            miss += 1
            continue
        im.thumbnail((640, 640))
        iid = f"{len(items) + 1:03d}"
        im.save(os.path.join(out, "img", f"{iid}.jpg"), quality=82)
        items.append({"id": iid, "path": x["path"], "pass": w["pass"], "cam": x["cam"], "when": x["_t"].isoformat(),
                      "light": x["light"]})
    json.dump(items, open(os.path.join(out, "items.json"), "w"), indent=1)
    c = Counter(x["light"] for x in items)
    print("exported", len(items), dict(c), "missing", miss)
    return len(items), c, sum(was_read(x) for x in picked)


def main():
    req = json.load(open(os.path.join(ROOT, "ops", "storm-request.json")))
    now = datetime.now(timezone.utc)
    local = os.environ.get("STORM_LOCAL") == "1"
    if not local:
        pull(None)
    try:
        storms = json.load(open(os.path.join(RDIR, "storms.json")))
    except (OSError, ValueError):
        print("no readings/storms.json")
        return 0
    ws = windows(storms, now, req.get("pass"))
    if not ws:
        print("no storm windows")
        return 0
    if not local:
        pull(sorted({d for w in ws for d in days(w["since"] - timedelta(hours=1), min(w["end"], now))}))
    with open(os.path.join(ROOT, "config", "passes.json")) as f:
        passes = {p["slug"]: p for p in json.load(f)["ready"]}
    os.makedirs(os.path.join(ROOT, "docs", "bakeoff"), exist_ok=True)
    for w in ws:
        L, son = report(w, passes, now)
        if req.get("export") and w["closed"] and not local:
            set_name = f"storm-{w['since']:%Y-%m-%d}-{w['pass']}"
            n, c, nr = export(w, passes, son, set_name)
            L += ["## Owner check set", "",
                  f"review/{set_name}/: {n} images ({', '.join(f'{k} {v}' for k, v in c.most_common())}), {nr} of them "
                  "are images we read; model readings are not in the set (compare after the owner answers).", ""]
        path = os.path.join(ROOT, "docs", "bakeoff", f"storm-{w['since']:%Y-%m-%d}-{w['pass']}.md")
        open(path, "w").write("\n".join(L) + "\n")
        print("\n".join(L))
    return 0


if __name__ == "__main__":
    sys.exit(main())
