#!/usr/bin/env python3
"""A small copy of what the next page build needs, carried from run to run in the GitHub Actions cache (folder keep/).

Why: the pages take their 24 h official history and the last images of cameras we could not fetch (D37b: Idaho's refusals;
from 2026-12-19 any agency whose server is silent) from our private
Hugging Face dataset. On 2026-12-16 07:42-07:49Z Hugging Face answered every request with 429 (too many requests): that
deploy had no history, no "changed" notes and no Idaho images, and the run's status rows were lost.

Public data only (this repo's caches can be read by fork pull requests): official report rows and public camera images.
Never our readings, labels or anything else from the dataset.

  keep/status/<date>.jsonl          today's and yesterday's official status rows, as history/ holds them after the build
  keep/cams/index.json              {"saved_at": run time, "cams": {"<pass>/<cam>": {"url", "t", "lm"?, "since"?}}}
  keep/cams/<pass>/<cam>.jpg        the newest image we got from each camera, at most MAX_AGE old (387 cameras, ~17 MB)

  keep/nws/<lat>_<lon>.json         the last NWS alerts and forecast for each point (written by nws.py itself)

  keep/reports/<feed>               the last good answer of each official report feed (written by reports.py itself)

  keep/seen.json                    {camera url: {"photo": hash, "t": first run that got this photo, "last": latest run}}

  keep.py seen    after the fetch, before the readings: marks cameras that still send a photo we already had ("since" in
                  manifest.json), so an agency that re-stamps a stuck image (Idaho 511, Iowa DOT) can't make it look new
  keep.py save    after the build (always exits 0: losing this copy must never fail a run)
"""
import glob
import json
import os
import shutil
import sys
from datetime import datetime, timedelta, timezone

import camalias
import nws

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KEEP = os.path.join(ROOT, "keep")
STATUS, CAMS = os.path.join(KEEP, "status"), os.path.join(KEEP, "cams")
MAX_AGE = timedelta(hours=3)    # same limit as build_site.STALE_MAX
SEEN = os.path.join(KEEP, "seen.json")
SEEN_AGE = timedelta(days=2)    # forget a camera we got no image from for this long
FRESH = timedelta(minutes=50)   # saved by the run before this one: nothing newer can be in the dataset


def cams_index():
    try:
        with open(os.path.join(CAMS, "index.json")) as f:
            d = json.load(f)
        return datetime.fromisoformat(d["saved_at"]), d["cams"]
    except Exception:  # noqa: BLE001 (no cache yet, or a broken one)
        return None, {}


def cam_copies(need, fetched):
    """{(pass, cam): (file, time, the image's own times as collect/seen wrote them)} of the kept images for `need`
    ({(pass, cam): manifest row}) under MAX_AGE old, and whether this copy was written by a recent run."""
    saved_at, idx = cams_index()
    out = {}
    for k, m in need.items():
        x = idx.get(f"{k[0]}/{k[1]}")
        path = os.path.join(CAMS, str(k[0]), f"{k[1]}.jpg")
        try:
            t = datetime.fromisoformat(x["t"])
        except (TypeError, KeyError, ValueError):
            continue
        if camalias.same(x.get("url"), m.get("url")) and fetched - MAX_AGE < t <= fetched and os.path.isfile(path):
            out[k] = (path, t, {a: x[a] for a in ("lm", "since") if x.get(a)} if x.get("lm") else {})
    return out, bool(saved_at and timedelta(0) <= fetched - saved_at <= FRESH)


def newest_manifest():
    runs = sorted(glob.glob(os.path.join(ROOT, "out", "*", "*", "manifest.json")))
    if not runs:
        return None, None
    with open(runs[-1]) as f:
        return runs[-1], json.load(f)


def seen():
    """Compare each camera's photo with the one the runs before got. Same photo: its manifest row gets "since" = the first
    run that had it (the photo is at least that old). Returns a log line."""
    path, man = newest_manifest()
    if not man:
        return None
    try:
        with open(SEEN) as f:
            old = json.load(f)
    except (OSError, ValueError):
        old = {}
    now, out, n, stuck = datetime.fromisoformat(man["fetched_at"]), {}, 0, []
    for u, x in old.items():
        try:
            if timedelta(0) <= now - datetime.fromisoformat(x["last"]) <= SEEN_AGE and datetime.fromisoformat(x["t"]) <= now:
                out[u] = x
        except (KeyError, TypeError, ValueError):
            continue
    prev = dict(out)  # two pages can share one camera: compare both with the earlier runs, never with each other
    for m in man.get("cams", []):
        u, h = m.get("url"), m.get("photo")
        if not (m.get("saved") and u and h):
            continue
        x = prev.get(u) or next((prev[o] for o in camalias.olds(u) if o in prev), None)  # renumbered camera: its old address
        if x and x.get("photo") == h:
            n += 1
            m["since"] = x["t"]
            out[u] = {"photo": h, "t": x["t"], "last": man["fetched_at"]}
            if now - datetime.fromisoformat(x["t"]) > timedelta(minutes=30):
                stuck.append(f'{m["pass"]}/{m["cam"]} since {x["t"][:16]}Z')
        else:
            out[u] = {"photo": h, "t": m.get("got") or man["fetched_at"], "last": man["fetched_at"]}
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(man, f, indent=1)
    os.replace(tmp, path)
    os.makedirs(KEEP, exist_ok=True)
    with open(SEEN, "w") as f:
        json.dump(out, f)
    return f'{n} of {len(man.get("cams", []))} cameras sent the photo we already had; over 30 min: {", ".join(stuck) or "none"}'


def save_status(now):
    os.makedirs(STATUS, exist_ok=True)
    days = {(now - timedelta(days=n)).date().isoformat() + ".jsonl" for n in (0, 1)}
    for n in os.listdir(STATUS):
        if n not in days:
            os.remove(os.path.join(STATUS, n))
    done = []
    for n in sorted(days):
        src = os.path.join(ROOT, "history", n)
        if os.path.isfile(src):
            shutil.copy(src, os.path.join(STATUS, n))
            done.append(n)
    return done


def save_cams():
    path, man = newest_manifest()
    if not man:
        return None
    run_dir, t = os.path.dirname(path), datetime.fromisoformat(man["fetched_at"])
    _, idx = cams_index()
    for m in man.get("cams", []):
        src = os.path.join(run_dir, str(m.get("pass")), f'{m.get("cam")}.jpg')
        if m.get("saved") and os.path.isfile(src):
            dst = os.path.join(CAMS, str(m["pass"]), f'{m["cam"]}.jpg')
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy(src, dst)
            idx[f'{m["pass"]}/{m["cam"]}'] = {"url": m["url"], "t": m.get("since") or man["fetched_at"],
                                              **{a: m[a] for a in ("lm", "since") if m.get(a)}}
    live = {}
    for k, x in idx.items():
        path = os.path.join(CAMS, f"{k}.jpg")
        if t - MAX_AGE < datetime.fromisoformat(x["t"]) <= t and os.path.isfile(path):
            live[k] = x
    for path in glob.glob(os.path.join(CAMS, "*", "*.jpg")):
        if os.path.relpath(path, CAMS)[:-4].replace(os.sep, "/") not in live:
            os.remove(path)
    os.makedirs(CAMS, exist_ok=True)
    with open(os.path.join(CAMS, "index.json"), "w") as f:
        json.dump({"saved_at": man["fetched_at"], "cams": live}, f)
    return len(live)


def save():
    for what, fn in (("status", lambda: save_status(datetime.now(timezone.utc))), ("camera copies", save_cams),
                     ("NWS points", nws.prune)):
        try:
            print(f"keep: {what}:", fn())
        except Exception as ex:  # noqa: BLE001
            print(f"keep: {what} not saved:", type(ex).__name__, str(ex)[:150])
    return 0


def mark_seen():
    try:
        print("seen:", seen())
    except Exception as ex:  # noqa: BLE001 (the pages then show images as before)
        print("seen: failed:", type(ex).__name__, str(ex)[:150])
    return 0


if __name__ == "__main__":
    cmd = {"save": save, "seen": mark_seen}.get(" ".join(sys.argv[1:]))
    sys.exit(cmd() if cmd else (print(__doc__) or 2))
