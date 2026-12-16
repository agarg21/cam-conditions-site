#!/usr/bin/env python3
"""A small copy of what the next page build needs, carried from run to run in the GitHub Actions cache (folder keep/).

Why: the pages take their 24 h official history and the last images of refused Idaho cameras (D37b) from our private
Hugging Face dataset. On 2026-12-16 07:42-07:49Z Hugging Face answered every request with 429 (too many requests): that
deploy had no history, no "changed" notes and no Idaho images, and the run's status rows were lost.

Public data only (this repo's caches can be read by fork pull requests): official report rows and public camera images.
Never our readings, labels or anything else from the dataset.

  keep/status/<date>.jsonl          today's and yesterday's official status rows, as history/ holds them after the build
  keep/cams/index.json              {"saved_at": run time, "cams": {"<pass>/<cam>": {"url", "t"}}}
  keep/cams/<pass>/<cam>.jpg        the newest image fetched from a D37b host, at most MAX_AGE old

  keep.py save    after the build (always exits 0: losing this copy must never fail a run)
"""
import glob
import json
import os
import shutil
import sys
from datetime import datetime, timedelta, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KEEP = os.path.join(ROOT, "keep")
STATUS, CAMS = os.path.join(KEEP, "status"), os.path.join(KEEP, "cams")
HOSTS = ("511.idaho.gov",)      # same hosts as build_site.STALE_HOSTS
MAX_AGE = timedelta(hours=3)    # same limit as build_site.STALE_MAX
FRESH = timedelta(minutes=50)   # saved by the run before this one: nothing newer can be in the dataset


def refusable(url):
    return any(h in (url or "") for h in HOSTS)


def cams_index():
    try:
        with open(os.path.join(CAMS, "index.json")) as f:
            d = json.load(f)
        return datetime.fromisoformat(d["saved_at"]), d["cams"]
    except Exception:  # noqa: BLE001 (no cache yet, or a broken one)
        return None, {}


def cam_copies(need, fetched):
    """{(pass, cam): (file, time)} of the kept images for `need` ({(pass, cam): manifest row}) under MAX_AGE old, and
    whether this copy was written by a recent run."""
    saved_at, idx = cams_index()
    out = {}
    for k, m in need.items():
        x = idx.get(f"{k[0]}/{k[1]}")
        path = os.path.join(CAMS, str(k[0]), f"{k[1]}.jpg")
        try:
            t = datetime.fromisoformat(x["t"])
        except (TypeError, KeyError, ValueError):
            continue
        if x.get("url") == m.get("url") and fetched - MAX_AGE < t <= fetched and os.path.isfile(path):
            out[k] = (path, t)
    return out, bool(saved_at and timedelta(0) <= fetched - saved_at <= FRESH)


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
    runs = sorted(glob.glob(os.path.join(ROOT, "out", "*", "*", "manifest.json")))
    if not runs:
        return None
    with open(runs[-1]) as f:
        man = json.load(f)
    run_dir, t = os.path.dirname(runs[-1]), datetime.fromisoformat(man["fetched_at"])
    _, idx = cams_index()
    for m in man.get("cams", []):
        src = os.path.join(run_dir, str(m.get("pass")), f'{m.get("cam")}.jpg')
        if m.get("saved") and refusable(m.get("url")) and os.path.isfile(src):
            dst = os.path.join(CAMS, str(m["pass"]), f'{m["cam"]}.jpg')
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy(src, dst)
            idx[f'{m["pass"]}/{m["cam"]}'] = {"url": m["url"], "t": man["fetched_at"]}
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
    for what, fn in (("status", lambda: save_status(datetime.now(timezone.utc))), ("camera copies", save_cams)):
        try:
            print(f"keep: {what}:", fn())
        except Exception as ex:  # noqa: BLE001
            print(f"keep: {what} not saved:", type(ex).__name__, str(ex)[:150])
    return 0


if __name__ == "__main__":
    sys.exit(save() if sys.argv[1:] == ["save"] else (print(__doc__) or 2))
