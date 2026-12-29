#!/usr/bin/env python3
"""A camera without an image time that keeps sending one photo (keep.py 'since') is not shown as new copies (no network;
fake HF). Lolo Pass 2026-12-29: both Idaho 511 views sent one 8:54 AM photo for 16 h; the 3-hour strip showed it as
'copied 11:18 PM' and 'copied 12:12 AM' and the last daylight view as 'Copied 3:32 PM'. Run after touching
summit_strips(), last_daylight() or strip_time()."""
import json
import os
import sys
import tempfile
import types
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import build_site as b  # noqa: E402
import hfraw  # noqa: E402

tmp = tempfile.mkdtemp()
UTC = timezone.utc
fetched = datetime(2026, 12, 29, 9, 5, tzinfo=UTC)          # 1:05 AM PST, dark at Lolo
STUCK = datetime(2026, 12, 28, 16, 25, tzinfo=UTC)          # 8:25 AM PST: the photo every run got since
REPEAT = fetched - timedelta(minutes=95)                     # a slow camera: one photo in three runs inside the window
FIRST = fetched - timedelta(minutes=60)                      # a 30-min target
REP = {FIRST + timedelta(minutes=15), FIRST + timedelta(minutes=30)}
# runs every 15 min for 18 h back, as collect does
runs = [fetched - timedelta(minutes=15 * k) for k in range(1, 18 * 4)]
files = {}
for t in runs:
    folder = f"raw/{t:%Y-%m-%d}/{t:%H%M}"
    cams = [{"pass": "lolo", "cam": 0, "url": "https://511.idaho.gov/map/Cctv/1", "saved": True,
             **({"since": STUCK.isoformat()} if t > STUCK else {})},
            {"pass": "slow", "cam": 0, "url": "https://511.idaho.gov/map/Cctv/2", "saved": True,
             **({"since": REPEAT.isoformat()} if REPEAT < t <= REPEAT + timedelta(minutes=30) else {})},
            {"pass": "wa", "cam": 0, "url": "https://images.wsdot.wa.gov/a.jpg", "saved": True,
             "lm": (t - timedelta(minutes=2)).isoformat()},
            # reviewer P2: a photo first got in a run on a 30-min target (no 'since' there, got 47 s after the run's start),
            # repeated in the next two runs with since = that got
            {"pass": "first", "cam": 0, "url": "https://511.idaho.gov/map/Cctv/3", "saved": True,
             "got": (t + timedelta(seconds=47)).isoformat(), "photo": f"p{t:%H%M}" if t not in REP else f"p{FIRST:%H%M}",
             **({"since": (FIRST + timedelta(seconds=47)).isoformat()} if t in REP else {})},
            # an agency that re-stamps one photo: exact time in the first run, a new stamp + since in the repeats
            {"pass": "re", "cam": 0, "url": "https://atms.iowadot.gov/re.jpg", "saved": True,
             "got": (t + timedelta(seconds=47)).isoformat(), "photo": f"q{t:%H%M}" if t not in REP else f"q{FIRST:%H%M}",
             "lm": (t - timedelta(minutes=2)).isoformat(),
             **({"since": (FIRST + timedelta(seconds=47)).isoformat()} if t in REP else {})}]
    files[f"{folder}/manifest.json"] = json.dumps({"fetched_at": t.isoformat(), "cams": cams})
    for c in cams:
        files[f'{folder}/{c["pass"]}/0.jpg'] = "jpg"


def local(path):
    p = os.path.join(tmp, "hf", path)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w") as fh:
        fh.write(files[path])
    return p


class Api:
    def __init__(self, token=None):
        pass

    def list_repo_tree(self, repo, path, repo_type=None):
        return [types.SimpleNamespace(path=f"{path}/{t:%H%M}") for t in runs if path.endswith(f"{t:%Y-%m-%d}")]


sys.modules["huggingface_hub"] = types.SimpleNamespace(HfApi=Api)
hfraw.local = local
b.SITE = os.path.join(tmp, "site")
b.card_file = lambda src, url: False
b.shrink_jpeg = lambda src, dst, w, quality=75: False
b.jpeg_size = lambda p: (240, 135)
os.environ["HF_TOKEN"] = "fake"
geo = {"lat": 46.635, "lon": -114.58}
passes = [{"slug": "lolo", "webcam": {"lead": 0}, "cams": [{"image": "https://511.idaho.gov/map/Cctv/1"}], **geo},
          {"slug": "slow", "webcam": {"lead": 0}, "cams": [{"image": "https://511.idaho.gov/map/Cctv/2"}], **geo},
          {"slug": "first", "webcam": {"lead": 0}, "cams": [{"image": "https://511.idaho.gov/map/Cctv/3"}], **geo},
          {"slug": "re", "webcam": {"lead": 0}, "cams": [{"image": "https://atms.iowadot.gov/re.jpg"}], **geo},
          {"slug": "wa", "webcam": {"lead": 0}, "cams": [{"image": "https://images.wsdot.wa.gov/a.jpg"}], "lat": 47.4, "lon": -121.4}]
fail = 0


def check(what, got, want):
    global fail
    if got != want:
        fail += 1
        print("FAIL", what, "got", got, "want", want)


out = b.summit_strips(passes, fetched)
check("a photo stuck since before the 3 h window gives no strip frames", out.get("lolo"), None)
check("no strip section for it", b.strip_html(out.get("lolo", []), "Lolo Pass", "Idaho 511", timezone.utc), "")
slow = [it[3] for it in out.get("slow", [])]
check("a repeated photo inside the window is one frame, at the run that first got it", slow.count(REPEAT), 1)
check("no frame between the first copy and its repeats", [t for t in slow if REPEAT < t <= REPEAT + timedelta(minutes=30)], [])
check("still no image time for Idaho", {it[4] for it in out.get("slow", [])}, {False})
fr = [it[3] for it in out.get("first", [])]
check("first copy of a photo on a target + its repeats = one frame, at its got time", fr.count(FIRST + timedelta(seconds=47)), 1)
check("no second frame of that photo", [t for t in fr if FIRST < t <= FIRST + timedelta(minutes=31)], [FIRST + timedelta(seconds=47)])
re_ = [(it[3], it[4]) for it in out.get("re", [])]
check("re-stamped photo: one frame, its exact time", [x for x in re_ if FIRST - timedelta(minutes=3) <= x[0] <= FIRST + timedelta(minutes=31)],
      [(FIRST - timedelta(minutes=2), True)])
check("WSDOT frames keep their own image time", bool(out.get("wa")) and all(it[4] for it in out["wa"]), True)
check("WSDOT 6 frames", len(out.get("wa", [])), 6)

dl = b.last_daylight(passes, fetched)
lolo = dl.get("lolo")
check("last daylight view of a stuck photo carries the time we first got it", lolo and lolo[3], STUCK)
h = b.daylight_html(lolo, "Lolo Pass", "Idaho 511", b.ZoneInfo("America/Los_Angeles") if hasattr(b, "ZoneInfo") else timezone.utc, fetched)
check("caption says when we first copied it, not 3:32 PM", "Copied 8:25 AM" in h or "Copied 4:25 PM" in h, True)
check("caption age 16 h", "(16 h ago)" in h, True)
check("WSDOT daylight keeps its image time", dl.get("wa") and dl["wa"][4], True)
check("strip_time without lm or since = the run", b.strip_time({}, fetched), (fetched, False))
check("strip_time bad lm, no since = the run", b.strip_time({"lm": "x"}, fetched), (fetched, False))
print("stuck_strip:", "OK" if not fail else f"{fail} FAILED")
sys.exit(1 if fail else 0)
