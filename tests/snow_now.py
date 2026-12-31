#!/usr/bin/env python3
"""The 'snow or ice on the lanes now' box of the state camera pages (Q48 plan item 2, OWNER D66; snow_now_html()):
our own camera readings, worst first, each with its reading time and pass page; a camera's newest reading only, only when
sure and at most CALM old; calm, dark and no-reading cases are one line that never says clear or open; never Caltrans's
report (made-up readings, no network). Run it after touching snow_now_html() or its lines in build_camera_pages()."""
import os
import re
import sys
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import build_site as b  # noqa: E402

bad = 0


def check(got, want, what):
    global bad
    if got != want:
        bad += 1
        print(f"WRONG {what}: got {got!r}, want {want!r}")


tz = ZoneInfo("America/Los_Angeles")
now = datetime(2026, 12, 30, 21, 0, tzinfo=timezone.utc)  # 1:00 PM PST


def rd(s, mins_ago, k=0.9, **kw):
    return {"s": s, "k": k, "u": "ok", "_t": now - timedelta(minutes=mins_ago), **kw}


def cam(place, rows, route="I-80", page=("Donner Pass", "/passes/donner-pass/"), dark=False):
    return (route, place, page, rows, dark)


def text(h):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", h)).strip()


# calm: one line, counts the cameras read, never 'clear' or 'open'
h = b.snow_now_html([cam("Kingvale", [rd("bare", 30)]), cam("Soda Springs", [rd("bare", 90)])], now, tz, "Caltrans", every=True)
t = text(h)
check(h.startswith('<p class="note snownow"'), True, "calm is one line")
check("none seen. We read 2 cameras from 11:30 AM (1 h 30 min ago) to 12:30 PM: bare lanes on all." in t, True, "calm line counts and times: " + t)
check(bool(re.search(r"\b(clear|open)\b", t, re.I)), False, "calm never says clear or open")
check("not Caltrans’s report" in t and "not every camera listed here" in t, True, "whose reading, which cameras")
one = text(b.snow_now_html([cam("Kingvale", [rd("bare", 30)])], now, tz, "Caltrans"))
check("We read 1 camera at 12:30 PM: bare lanes." in one, True, "one camera: " + one)
check("not every camera" in one, False, "a page of only our cameras does not say 'not every camera'")

# dark everywhere, nothing recent: says so
t = text(b.snow_now_html([cam("Kingvale", [], dark=True), cam("Echo", [rd("bare", 300)], dark=True)], now, tz, "Caltrans"))
check("too dark to read the cameras now" in t, True, "dark line: " + t)
# daylight but nothing recent or sure
t = text(b.snow_now_html([cam("Kingvale", [rd("covered", 20, k=0.4)])], now, tz, "Caltrans"))
check("no current reading" in t, True, "unsure reading is no reading: " + t)
t = text(b.snow_now_html([cam("Kingvale", [rd("covered", b.CALM // 60 + 5)])], now, tz, "Caltrans"))
check("no current reading" in t, True, "a reading older than CALM counts for nothing")
t = text(b.snow_now_html([cam("Kingvale", [rd("covered", 50), rd("bare", 10, k=0.3)])], now, tz, "Caltrans"))
check("no current reading" in t, True, "an unsure newer reading means can't tell, not the older snow: " + t)

# snow: worst first, then newest; time and pass page on each row; model-alone note; bare count
cams = [cam("Kingvale", [rd("partly", 20, ms=1)]), cam("Echo Summit", [rd("covered", 40)], route="US 50",
                                                         page=("Echo Summit", "/passes/echo-summit/")),
        cam("Soda Springs", [rd("partly", 5)]), cam("Colfax", [rd("bare", 10)]), cam("Night", [], dark=True)]
h = b.snow_now_html(cams, now, tz, "Caltrans", every=True)
t = text(h)
check('class="camread is-snowice snownow"' in h, True, "snow box uses the camread style")
check("3 cameras show snow or ice, worst first" in t, True, "label: " + t)
order = re.findall(r"<li><strong>[^<]+</strong>: <a [^>]+>([^<]+)</a>", h)
check(order, ["Echo Summit", "Soda Springs", "Kingvale"], "worst first, then newest")
check("Snow-covered: Echo Summit, US 50, 12:20 PM" in re.sub(r"<[^>]+>", "", h), True, "row words: " + t)
check('href="/passes/echo-summit/"' in h, True, "row links its pass page")
check("Kingvale (Donner Pass), I-80, 12:40 PM (our model alone)" in re.sub(r"<[^>]+>", "", h) and "right about 4 times in 5" in t, True, "model-alone reading says so")
check("1 more camera we read shows bare lanes" in t, True, "bare count after the list: " + t)
check("not Caltrans’s report" in t, True, "never the agency's report")
check("Snow or ice on the lanes now" in t, True, "every reading CURRENT: 'now'")
check("<details" in h, False, "SNOWNOW_MAX or fewer rows: no fold")

# more than SNOWNOW_MAX: the rest fold; a yesterday reading keeps its weekday; names escaped
many = [cam(f"Cam {i}", [rd("partly", 10 + i)]) for i in range(b.SNOWNOW_MAX + 2)]
many.append(cam("Old", [rd("ice", b.CALM // 60 + 1)]))  # past CALM: left out
many.append(cam("<b>Odd</b> & co", [rd("ice", 3)], route="<i>R</i>"))
h = b.snow_now_html(many, now, tz, "Caltrans")
check(len(re.findall(r"<li><strong>", h)), b.SNOWNOW_MAX + 3, "every current snowy camera listed, the old one left out")
check("3 more cameras</summary>" in h, True, "the rest in a fold")
check("Old" in text(h), False, "a reading past CALM is not listed")
check("<b>Odd</b>" in h or "<i>R</i>" in h, False, "names escaped")
check(re.findall(r"<li><strong>([^<]+)</strong>", h)[0], "Ice", "ice before some snow")
late = now.replace(hour=8, minute=30)  # 12:30 AM PST: a 2-hour-old reading is yesterday
h = b.snow_now_html([cam("Kingvale", [{"s": "covered", "k": 0.9, "u": "ok", "_t": late - timedelta(hours=2)}])], late, tz, "Caltrans")
check("Tue 10:30 PM" in text(h), True, "yesterday's reading carries its weekday: " + text(h))
check(b.snow_now_html([cam("A", [rd("covered", 5, k=0.5, o="covered", _two=True)])], now, tz, "Caltrans").count("(two readers agree)"),
      1, "two-reader snow says so")

# review 2026-12-30 (integrity P2s): a CALM-old reading is not 'now'; in the dark only CURRENT readings count, earlier
# snow is said with its time; cameras without a sure reading are counted as can't tell, never bare
t = text(b.snow_now_html([cam("Kingvale", [rd("covered", 150)])], now, tz, "Caltrans"))
check("our latest readings" in t and "lanes now" not in t and "(2 h 30 min ago)" in t, True, "old snow is not 'now': " + t)
t = text(b.snow_now_html([cam("Kingvale", [rd("covered", 120)], dark=True), cam("Echo", [], dark=True)], now, tz, "Caltrans"))
check("Too dark to read the cameras now; our next readings come after first light." in t, True, "dark: " + t)
check("Snow or ice at our last daylight readings 1 camera showed snow or ice" in t and "Kingvale (Donner Pass), I-80, 11:00 AM (2 h ago)" in t,
      True, "dark keeps last-light snow as a card with its time: " + t)
check("lanes now" in t or "can’t tell" in t, False, "dark: an old reading is not 'now' and not 'can't tell'")
# mixed dusk (integrity review cycle 2): snow before dark at one pass, bare now at a pass still in daylight
t = text(b.snow_now_html([cam("Kingvale", [rd("covered", 90)], dark=True), cam("Echo", [rd("bare", 20)])], now, tz, "Caltrans"))
check("none seen" in t or "can’t tell" in t, False, "mixed dusk: never 'none seen' over the earlier snow: " + t)
check("1 camera showed snow or ice" in t and "11:30 AM (1 h 30 min ago)" in t and "1 more camera we read shows bare lanes" in t, True,
      "mixed dusk lists the earlier snow with its age and the bare count: " + t)
check("Too dark" in t, False, "mixed dusk: not every pass is dark")
t = text(b.snow_now_html([cam("Kingvale", [rd("covered", 30)], dark=True)], now, tz, "Caltrans"))
check("1 camera shows snow or ice" in t, True, "a CURRENT reading still counts at dusk")
t = text(b.snow_now_html([cam("A", [rd("bare", 10)]), cam("B", [rd("covered", 10, k=0.3)]), cam("C", [])], now, tz, "Caltrans"))
check("We can’t tell on 2 more cameras" in t, True, "can't tell counted in the calm line: " + t)
t = text(b.snow_now_html([cam("A", [rd("ice", 10)]), cam("C", [])], now, tz, "Caltrans"))
check("We can’t tell on 1 more camera " in t, True, "can't tell counted in the snow box: " + t)
check("worst first" in t, False, "one row: no 'worst first'")
t = text(b.snow_now_html([cam("A", [], dark=True)], now, tz, "Caltrans"))
check("We read only some of the Caltrans cameras" in t, True, "no reading given: 'we read only': " + t)
check(b.snow_now_html([cam("Spot", [rd("ice", 5)], page=("", "/x/"))], now, tz, "Caltrans").count("Spot"), 1, "empty pass name is safe")
t = text(b.snow_now_html([cam("A", [], dark=True) + (True,)], now, tz, "Caltrans"))
check("first light" in t, False, "every image stuck: no promise of a first-light reading")

# P3 2026-12-31: one unit family for ages ('115 min ago' stood beside '2 h ago'); under CURRENT no age at all
for mins, want in ((115, "(1 h 55 min ago)"), (120, "(2 h ago)"), (179, "(2 h 59 min ago)"), (185, "(3 h ago)"), (199, "(3 h ago)")):
    t = text(b.snow_now_html([cam("Kingvale", [rd("covered", mins)])], now, tz, "Caltrans"))
    check(want in t and " min ago)" not in t.replace(want, ""), True, f"age at {mins} min: " + t)
t = text(b.snow_now_html([cam("Kingvale", [rd("covered", b.CURRENT // 60)])], now, tz, "Caltrans"))
check("ago" in t, False, "a CURRENT reading carries no age: " + t)

# P3 2026-12-31: a camera on two pass pages, read on only one (ODOT 'US 20 at Tombstone Summit': Santiam's 3rd camera,
# Tombstone's 1st); read_copy() picks the copy whose page reads it, the newest reading when both do
P = {"santiam": ({"name": "Santiam"},), "tombstone": ({"name": "Tombstone"},), "off": ({"name": "Off", "read": False},),
     "named": ({"name": "Named", "read_cams": [2]},)}
santiam, tomb = {"pass": "santiam", "cam": 2}, {"pass": "tombstone", "cam": 0}
caps = {"santiam": ("", {}, [rd("bare", 10) | {"c": 0}]), "tombstone": ("", {}, [rd("covered", 40) | {"c": 0}, rd("ice", 20) | {"c": 0}])}
got = b.read_copy([santiam, tomb], P, caps)
check(got and got[0] is tomb and [r["s"] for r in got[1]], ["covered", "ice"], "the read copy wins over the first listed")
check(b.read_copy([santiam], P, caps), None, "a camera its only pass page does not read: no reading row")
check(b.read_copy([tomb, santiam], P, caps)[0] is tomb, True, "order does not matter")
both = {"santiam": ("", {}, [rd("bare", 5) | {"c": 2}]), "tombstone": caps["tombstone"]}
check(b.read_copy([santiam, tomb], P, both)[0] is santiam, True, "both read it: the newest reading wins")
check(b.read_copy([tomb, santiam], P, both)[0] is santiam, True, "both read it, other order: still the newest")
noyet = {"santiam": ("", {}, []), "tombstone": ("", {}, [])}
check(b.read_copy([santiam, tomb], P, noyet)[0] is tomb, True, "read but no reading yet: still the reading page's copy")
check(b.read_copy([{"pass": "off", "cam": 0}], P, {"off": ("", {}, [rd("ice", 5) | {"c": 0}])}), None, "a page not read ('read': false)")
check(b.read_copy([{"pass": "named", "cam": 2}], P, {"named": ("", {}, [])})[0]["pass"], "named", "read_cams names the camera")
check(b.read_copy([tomb], P, {"tombstone": ("", {})}), None, "no readings list for the page: none")
check(b.read_copy([{"pass": "road", "cam": 0}], P, caps), None, "a road page's copy is never read")

print("snow_now:", "all right" if not bad else f"{bad} wrong")
sys.exit(1 if bad else 0)
