#!/usr/bin/env python3
"""Renumbered cameras (scripts/camalias.py, config/passes.json camera "was"): UDOT renumbered its views between 2026-12-25 and
12-30 and our 17 moved Utah cameras now use the new numbers (each old and new address returned the same bytes, 2026-12-30
11:18Z). Photos saved before the move carry the old address: the 3-hour strip, the last daylight photo, the stale-copy
fallback and keep.cam_copies() still count them for the same camera, keep.seen() still knows a camera's unchanged photo; an
address not listed under "was" never counts (a config edit that points an index at another camera shows none of the old
camera's photos). Config: every "was" differs from its image, no address is both a camera's image and another's "was", and
the full Utah camera page's rows we copy use the current numbers. Run it after touching camalias.py, keep.py or the
url checks in build_site.py."""
import json
import os
import sys
import tempfile
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
import camalias  # noqa: E402
import keep  # noqa: E402

bad = 0


def check(got, want, what):
    global bad
    if got != want:
        bad += 1
        print(f"WRONG {what}: got {got!r}, want {want!r}")


U = "https://www.udottraffic.utah.gov/map/Cctv/"
passes = [{"slug": "a", "cams": [{"image": f"{U}2", "was": [f"{U}1"]}, {"image": f"{U}3"}]},
          {"slug": "b", "cams": [{"image": f"{U}5", "was": [f"{U}4", ""]}]}]
was = camalias.load(passes)
check(was, {f"{U}2": {f"{U}1"}, f"{U}5": {f"{U}4"}}, "load: only listed old addresses")
check(camalias.same(f"{U}1", f"{U}2", was), True, "old address = same camera")
check(camalias.same(f"{U}2", f"{U}2", was), True, "equal address")
check(camalias.same(f"{U}2", f"{U}1", was), False, "only old -> new, not the other way")
check(camalias.same(f"{U}4", f"{U}2", was), False, "another camera's old address")
check(camalias.same(f"{U}3", f"{U}2", was), False, "unlisted address")
check(camalias.same(None, f"{U}2", was), False, "no address")
check(camalias.same("", "", was), False, "empty")
check(camalias.olds(f"{U}5", was), [f"{U}4"], "olds")
check(camalias.olds(f"{U}3", was), [], "olds: none")

# the real config
with open(os.path.join(HERE, "..", "config", "passes.json")) as f:
    d = json.load(f)
cams = [c for p in d.get("ready", []) + d.get("pending", []) for c in p.get("cams") or []]
images = {c["image"] for c in cams if c.get("image")}
olds = [u for c in cams for u in c.get("was") or []]
check(sorted(u for u in olds if u in images), [], "no old address is a camera's current image")
check(len(olds), len(set(olds)), "each old address listed once")
check(all(u != c["image"] for c in cams for u in c.get("was") or []), True, "was differs from image")
real = camalias.load()
check(camalias.same(f"{U}178136", f"{U}183003", real), True, "Alta 178136 -> 183003")
check(camalias.same(f"{U}178136", f"{U}183003"), True, "default config")
check(f"{U}179403" in images and not camalias.olds(f"{U}179403", real), True, "US 189 MP 19.13 kept its number")
check(sum(1 for c in cams if "udottraffic" in c.get("image", "") and c.get("was")), 17, "17 Utah cameras moved")
with open(os.path.join(HERE, "..", "config", "camera-pages.json")) as f:
    cp = json.load(f)
ut = [v for v in cp.values() if isinstance(v, dict) and any("udottraffic" in u for u in v.get("cams", {}))]
check(len(ut), 1, "one Utah camera page")
check(sorted(set(ut[0]["cams"]) - images), [], "Utah camera page rows use our current numbers")

# keep.cam_copies and keep.seen across the move
tmp = tempfile.mkdtemp()
keep.KEEP, keep.CAMS, keep.SEEN = tmp, os.path.join(tmp, "cams"), os.path.join(tmp, "seen.json")
keep.ROOT = tmp
camalias._WAS = {f"{U}2": {f"{U}1"}}
now = datetime(2026, 12, 30, 12, 0, tzinfo=timezone.utc)
os.makedirs(os.path.join(keep.CAMS, "a"))
for i in (0, 1):
    open(os.path.join(keep.CAMS, "a", f"{i}.jpg"), "wb").write(b"x")
t = (now - timedelta(hours=1)).isoformat()
json.dump({"saved_at": t, "cams": {"a/0": {"url": f"{U}1", "t": t}, "a/1": {"url": f"{U}9", "t": t}}},
          open(os.path.join(keep.CAMS, "index.json"), "w"))
got, _ = keep.cam_copies({("a", 0): {"url": f"{U}2"}, ("a", 1): {"url": f"{U}3"}}, now)
check(sorted(got), [("a", 0)], "cam_copies: old address kept, another camera's copy not")

run = os.path.join(tmp, "out", "2026-12-30", "1200")
os.makedirs(run)
first = (now - timedelta(hours=2)).isoformat()
json.dump({f"{U}1": {"photo": "h1", "t": first, "last": (now - timedelta(minutes=15)).isoformat()},
           f"{U}7": {"photo": "h7", "t": first, "last": (now - timedelta(minutes=15)).isoformat()}}, open(keep.SEEN, "w"))
json.dump({"fetched_at": now.isoformat(), "cams": [
    {"pass": "a", "cam": 0, "url": f"{U}2", "saved": True, "photo": "h1"},
    {"pass": "a", "cam": 1, "url": f"{U}3", "saved": True, "photo": "h7"}]}, open(os.path.join(run, "manifest.json"), "w"))
line = keep.seen()
man = json.load(open(os.path.join(run, "manifest.json")))
check(man["cams"][0].get("since"), first, "seen: unchanged photo at the new address keeps its first time")
check("since" in man["cams"][1], False, "seen: an unlisted address is a new camera")
check(json.load(open(keep.SEEN))[f"{U}2"]["t"], first, "seen: stored under the new address")
check(line.startswith("1 of 2"), True, "seen: log line")
camalias._WAS = None

# build_site checks the url through camalias at the three reuse points
src = open(os.path.join(HERE, "..", "scripts", "build_site.py")).read()
check(src.count("camalias.same(") >= 3 and 'c.get("url") == w[1]' not in src and 'c.get("url") == url:' not in src
      and 'm.get("url") == need[k].get("url")' not in src, True, "build_site reuse checks use camalias.same")

print("camalias: all right" if not bad else f"camalias: {bad} wrong")
sys.exit(1 if bad else 0)
