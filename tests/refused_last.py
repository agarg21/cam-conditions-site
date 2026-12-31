#!/usr/bin/env python3
"""Q46 webcam pages: a pass whose summit camera has no image this run because Idaho 511 refuses us (or did not answer) and our
D37b copy is over 3 h old showed no photo at all, day or night (Lolo, Lost Trail, Fourth of July). Now last_daylight() also finds
our last daylight copy for it by day, further back, and the page links it under the refusal note with its time and age, labelled
old, in the 'Photos' fold (never on top, never read). Pages with a photo on top are unchanged by day. Fake HF, no network.
Run after touching no_photo_slugs(), last_daylight(), daylight_html(), daylight_ago() or simple_pass_body()'s daylight lines."""
import json
import os
import sys
import tempfile
import types
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import build_site as b  # noqa: E402
import hfraw  # noqa: E402

sys.argv = [sys.argv[0]]
import importlib.util  # noqa: E402
spec = importlib.util.spec_from_file_location("simple_page", os.path.join(ROOT, "tests", "simple_page.py"))

tmp = tempfile.mkdtemp()
UTC = timezone.utc
TZ = ZoneInfo("America/Los_Angeles")
fetched = datetime(2026, 12, 29, 21, 0, tzinfo=UTC)   # 1 PM PST: daylight at Lolo
LAST = fetched - timedelta(hours=5)                    # our last good copy of the refused camera: 8 AM PST
runs = [fetched - timedelta(minutes=15 * k) for k in range(1, 18 * 4)]
files = {}
for t in runs:
    folder = f"raw/{t:%Y-%m-%d}/{t:%H%M}"
    got = t <= LAST
    cams = [{"pass": "lolo", "cam": 0, "url": "https://511.idaho.gov/map/Cctv/1", "saved": got,
             **({} if got else {"error": "HTTP Error 403: Forbidden"})},
            {"pass": "wa", "cam": 0, "url": "https://images.wsdot.wa.gov/a.jpg", "saved": True, "lm": (t - timedelta(minutes=2)).isoformat()}]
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
b.jpeg_size = lambda p: (480, 270)
os.environ["HF_TOKEN"] = "fake"
passes = [{"slug": "lolo", "webcam": {"lead": 0}, "cams": [{"image": "https://511.idaho.gov/map/Cctv/1"}], "lat": 46.635, "lon": -114.58},
          {"slug": "wa", "webcam": {"lead": 0}, "cams": [{"image": "https://images.wsdot.wa.gov/a.jpg"}], "lat": 47.4, "lon": -121.4},
          {"slug": "copy", "webcam": {"lead": 0}, "cams": [{"image": "https://511.idaho.gov/map/Cctv/2"}], "lat": 46.6, "lon": -114.6},
          {"slug": "card", "webcam": {"lead": 0}, "cams": [{"image": "https://tripcheck.com/x.jpg"}], "lat": 45.3, "lon": -121.7},
          {"slug": "road", "cams": [{"image": "https://511.idaho.gov/map/Cctv/3"}], "lat": 46.6, "lon": -114.6}]
manifest = {"cams": [{"pass": "lolo", "cam": 0, "url": "https://511.idaho.gov/map/Cctv/1", "saved": False, "error": "HTTP Error 403: Forbidden"},
                     {"pass": "wa", "cam": 0, "url": "https://images.wsdot.wa.gov/a.jpg", "saved": True},
                     {"pass": "copy", "cam": 0, "url": "https://511.idaho.gov/map/Cctv/2", "saved": True, "stale_t": "x"},
                     {"pass": "card", "cam": 0, "url": "https://tripcheck.com/x.jpg", "saved": False, "problem": "placeholder"},
                     {"pass": "road", "cam": 0, "url": "https://511.idaho.gov/map/Cctv/3", "saved": False, "error": "HTTP Error 403: Forbidden"}]}
fail = 0


def check(what, ok):
    global fail
    fail += not ok
    print(("ok  " if ok else "FAIL") + f" {what}")


nophoto = b.no_photo_slugs(passes, manifest)
check("refused summit camera, no copy: no photo", nophoto == {"lolo"})
check("a D37b copy, an agency card, a saved image or a page without webcam layout: not in it", not nophoto & {"wa", "copy", "card", "road"})
check("server that did not answer counts too", b.no_photo_slugs(passes[:1], {"cams": [dict(manifest["cams"][0], error=None, no_answer=True)]}) == {"lolo"})

check("by day without the refusal: no daylight view (as before)", b.last_daylight(passes, fetched) == {})
dl = b.last_daylight(passes, fetched, nophoto)
check("by day, refused: our last copy found 20 runs back", set(dl) == {"lolo"} and dl["lolo"][3] == LAST)
check("a sunny page with its own photo gets none", "wa" not in dl)
item = dl["lolo"]
h = b.daylight_html(item, "Lolo Pass", "Idaho 511", TZ, fetched, "summit", dark=False)
check("by day the heading does not say 'Dark now'", "Dark now" not in h and "Our last photo from this summit camera" in h)
check("caption: copy time and age, then 'not now'", "Copied 8:00 AM PST (5 h ago)" in h and "It shows the road then, not now." in h and "before dark" not in h)
check("night wording unchanged", "Dark now: last daylight view" in b.daylight_html(item, "Lolo Pass", "Idaho 511", TZ, fetched)
      and "before dark" in b.daylight_html(item, "Lolo Pass", "Idaho 511", TZ, fetched))
check("daylight_ago", b.daylight_ago(item, TZ, fetched) == "8:00 AM PST (5 h ago)"
      and b.daylight_ago((None, 1, 1, fetched - timedelta(hours=26), True), TZ, fetched) == "11:00 AM PST yesterday (26 h ago)")

# the page: tests/simple_page.py's made-up pass (11 AM PST, so by day)
sp = importlib.util.module_from_spec(spec)
import io, contextlib  # noqa: E401,E402
with contextlib.redirect_stdout(io.StringIO()):
    try:
        spec.loader.exec_module(sp)
    except SystemExit:
        pass


def body(dl_item, dark, strip=None, **kw):
    base = sp.page(**kw)  # noqa: F841 (warm the module's helpers)
    orig = b.simple_pass_body

    def call(**a):
        a["daylight"], a["dark"] = dl_item, dark
        if strip is not None:
            a["strip"] = strip
        return orig(**a)
    b.simple_pass_body = call
    try:
        return sp.page(**kw)
    finally:
        b.simple_pass_body = orig


old = (f"/cams/test-pass/daylight/x.jpg", 480, 270, sp.NOW - timedelta(hours=5), False)
day_ref = body(old, False, refused=True)
top = sp.outside_folds(day_ref)
check("refused by day: the refusal note still leads", "refusing our requests" in top and top.index("refusing our requests") < top.index('href="#photos"'))
check("refused by day: one line links our last photo with its time and age",
      'href="#photos">See our last photo from the summit camera</a>, 6:00 AM PST (5 h ago). It shows the road then, not now.' in top)
check("refused by day: the photo itself is in the fold, not on top", "Our last photo from this summit camera" in day_ref.split('id="photos"')[1]
      and "Our last photo from" not in top and "/daylight/x.jpg" not in top)
night_ref = body(old, True, refused=True)
check("refused at night: links the last daylight photo too (none before)",
      'href="#photos">See our last daylight photo from the summit camera</a>, 6:00 AM PST (5 h ago).' in sp.outside_folds(night_ref))
day_ok = body(old, False)
check("by day with a photo on top: no last-photo line or section", "#photos\">See" not in day_ok and "Our last photo from" not in day_ok)
night_ok = body(old, True)
check("at night with a photo on top: unchanged link", 'href="#photos">See the last daylight photo</a>' in night_ok)
check("refused: the fold that holds it is titled for it (not 'last 3 hours')", '>Our last photo</summary>' in day_ref
      and '>Last daylight photo</summary>' in night_ref)
# Q46 P3 (2026-12-31): the fold said 'Photos from the last 3 hours' over a daylight photo 5 h old and a strip headed 'last 2 hours'
check("at night the fold holding a 5-hour-old daylight photo does not say 'last 3 hours'",
      "last 3 hours</summary>" not in night_ok and '>Last daylight photo' in night_ok)
T0 = sp.NOW
fr = [(f"/s/{k}.jpg", 240, 135, T0 - timedelta(minutes=30 * k), False) for k in (4, 3, 2, 1)]  # 2 h ago .. 30 min ago
check("strip_hours: frames 2 h to 30 min old under a current image = 2 (the strip's own heading)",
      b.strip_hours(fr, T0, T0) == 2 and "last 2 hours</h2>" in b.strip_html(fr, "X", "MDT", TZ, T0, now=T0))
check("strip_hours: one frame older than the image = no strip", b.strip_hours(fr[:1], T0, T0) is None and b.strip_html(fr[:1], "X", "MDT", TZ, T0) == "")
check("strip_hours: frames as new as the image shown are left out", b.strip_hours(fr[2:], T0 - timedelta(minutes=30), T0) is None)
# reviewer P2: a stuck, old-copy or missing summit image must not shrink the hours: count back from now (the build)
st = [(f"/s/{m}.jpg", 240, 135, T0 - timedelta(minutes=m), False) for m in (175, 150, 125)]
check("strip_hours: summit stuck 2 h, frames 2-3 h old -> 'last 3 hours', heading and fold alike",
      b.strip_hours(st, T0 - timedelta(hours=2), T0) == 3 and b.strip_hours(st, None, T0) == 3
      and "last 3 hours</h2>" in b.strip_html(st, "X", "Idaho 511", TZ, T0 - timedelta(hours=2), now=T0))
two = lambda m: [(None, 0, 0, T0 - timedelta(minutes=m), False), (None, 0, 0, T0 - timedelta(minutes=40), False)]
check("strip_hours: rounds up from now, past a 15-min slack (oldest 125 min = 2 hours, 140 min = 3)",
      b.strip_hours(two(125), None, T0) == 2 and b.strip_hours(two(140), None, T0) == 3)
full = [(None, 0, 0, T0 - timedelta(minutes=m), True) for m in (182, 152, 122, 92, 62, 32)]
check("strip_hours: the usual full strip (oldest ~182 min, lead 5 min old) is 'last 3 hours', not 4",
      b.strip_hours(full, T0 - timedelta(minutes=5), T0) == 3)
hr = [(f"/s/{m}.jpg", 240, 135, T0 - timedelta(minutes=m), True) for m in (50, 20)]
check("one hour says 'the last hour'", b.strip_hours(hr, T0, T0) == 1 and "camera, last hour</h2>" in b.strip_html(hr, "X", "MDT", TZ, T0, now=T0)
      and b.photos_fold_title(None, True, 1) == "Photos from the last hour")
check("fold titles say what the fold holds",
      b.photos_fold_title(None, True, 2) == "Photos from the last 2 hours"
      and b.photos_fold_title(old, True, 2) == "Last daylight photo and photos from the last 2 hours"
      and b.photos_fold_title(old, False, 3) == "Our last photo and photos from the last 3 hours"
      and b.photos_fold_title(old, True, None) == "Last daylight photo"
      and b.photos_fold_title(old, False, None) == "Our last photo"
      and b.photos_fold_title(None, False, None) == "Earlier photos")
check("no-photo passes are looked up last (their long scan can't eat the others' budget)",
      "want.sort(key=lambda p: p[\"slug\"] in nophoto)" in open(os.path.join(ROOT, "scripts", "build_site.py")).read())
check("no item: no line", "See our last" not in body(None, False, refused=True))
# the rendered page: the fold title and the strip heading give the same hours (a strip of frames 2-3 h old under a refused camera)
import re  # noqa: E402
for dk in (True, False):
    pg = body(old if dk else None, dk, strip=st, refused=True)
    fold_t = re.search(r'id="photos"><summary class="fold__title">([^<]*)<', pg)
    head = re.search(r'id="strip-h">[^<]*camera, ([^<]*)</h2>', pg)
    check(f"page ({'night' if dk else 'day'}): fold title and strip heading agree on the hours",
          bool(fold_t and head) and fold_t.group(1).endswith(head.group(1)) and "last 3 hours" in fold_t.group(1)
          and fold_t.group(1).startswith("Last daylight photo and " if dk else "Photos from "))
print("refused_last:", "OK" if not fail else f"{fail} FAILED")
sys.exit(1 if fail else 0)
