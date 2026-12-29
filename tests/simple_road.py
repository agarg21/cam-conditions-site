#!/usr/bin/env python3
"""Q46 / OWNER D64 simpler road pages (docs/plan/pass-page-simpler.md, 'road pages follow with the same order'), made-up cases, no
network: a report-list road page (build_report_corridor) reads status box, small photos spread along the road, NWS alerts, closed
folds (sections, agency alerts, all cameras, before you go), pass pages, the agency disclaimer; ends of the road are in the strip;
greyed cameras give way to current ones; one camera; no image (Idaho refused) says so where the photos would be. Run after
touching simple_road_body(), road_strip_pick() or build_report_corridor()."""
import os
import re
import sys
from datetime import datetime, timedelta, timezone

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import build_site as b  # noqa: E402

NOW = datetime.now(timezone.utc).replace(microsecond=0)
fails = 0


def check(what, ok):
    global fails
    fails += not ok
    print(("ok  " if ok else "FAIL") + f" {what}")


def cam(i, mins=5, slug="i-84-test"):
    return {"pass": slug, "cam": i, "title": f"I-84 at Place {i}", "url": f"https://example.org/{i}.jpg", "saved": True,
            "site_url": f"/cams/{slug}/{i}.jpg", "lm": (NOW - timedelta(minutes=mins)).isoformat()}


def seg(i, lv="clear", cond="Dry"):
    return {"mp": 10.0 * i, "mp2": 10.0 * i + 9, "dir": "", "where": f"Section {i}", "lon": 0.0, "cond": cond, "kind": cond,
            "lv": lv, "updated": NOW - timedelta(minutes=20), "expired": False, "surface": (lv, cond), "chains": ""}


CFG = {"slug": "i-84-test", "source": "idaho-511", "route": "I-84", "short": "I-84", "between": "Oregon line to Utah line",
       "tz": "America/Boise", "order": "west-east", "related": [{"slug": "test-pass", "name": "Test Pass"}], "cams": []}


def page(cams, segs, manifest=None):
    html, worst, label = b.build_report_corridor(dict(CFG, cams=[{} for _ in cams]), segs, cams, NOW, (), manifest or {"cams": cams})
    return html, worst, label


def at(h, needle):
    i = h.find(needle)
    return i if i >= 0 else 10 ** 9


def outside_folds(h):
    return re.sub(r'<details class="fold".*?</details>', "", h, flags=re.S)


# road_strip_pick: both ends, road order, at most ROAD_STRIP
cams = [cam(i) for i in range(15)]
pick = b.road_strip_pick(cams, NOW)
check("strip: 6 of 15", len(pick) == 6)
check("strip: both ends of the road", pick[0] is cams[0] and pick[-1] is cams[-1])
check("strip: road order", [m["cam"] for m in pick] == sorted(m["cam"] for m in pick))
old = [cam(i, mins=600 if i in (0, 1, 2) else 5) for i in range(12)]
check("strip: greyed cameras give way to current ones", all(m["cam"] not in (0, 1, 2) for m in b.road_strip_pick(old, NOW)))
half = [cam(i, mins=600 if i % 2 else 5) for i in range(10)]
hp = b.road_strip_pick(half, NOW)
check("strip: 5 current of 10 -> all 5 current shown, 1 greyed fills", sum(1 for m in hp if m["cam"] % 2 == 0) == 5 and len(hp) == 6)
check("strip: k=1 does not divide by zero", len(b.road_strip_pick(cams, NOW, 1)) == 1)
check("caption: Idaho 511 title shortened", b.short_place("Smokey Boulder (between New Meadows and Pinehurst), northbound, milepost 171") == "Smokey Boulder")
few = [cam(i) for i in range(4)]
check("strip: 4 cameras -> all 4", len(b.road_strip_pick(few, NOW)) == 4)
mostly_old = [cam(i, mins=600 if i else 5) for i in range(4)]
check("strip: 4 cameras, 3 greyed -> still all 4", len(b.road_strip_pick(mostly_old, NOW)) == 4)

# the page
segs = [seg(i) for i in range(8)] + [seg(8, "snowice", "Snow and ice")]
h, worst, label = page(cams, segs)
check("page: worst is snow/ice", worst == "snowice")
order = [at(h, x) for x in ('class="page-title"', 'class="verdict ', 'class="camstrip"', 'class="folds"', 'id="sections"', 'id="cams"',
                            'id="about"', 'Pass pages on')]
check(f"page: order title, status, photos, folds (sections, cameras, before you go), pass pages {order}", order == sorted(order) and order[-1] < 10 ** 9)
out = outside_folds(h)
check("page: no full camera grid outside the folds", '<div class="cams">' not in out)
check("page: 6 small photos", out.count("cam--small") == 6)
check("page: 'See all 15 cameras'", "See all 15 cameras" in out)
check("page: credit next to the small photos", re.search(r'camstrip__all.*?Camera', out, re.S) is not None)
check("page: the section list is folded, the worst section is in the status box",
      "Section 8" in out[at(out, 'class="verdict '):at(out, 'class="camstrip"')])
check("page: every section still in the HTML", all(f"Section {i}" in h for i in range(9)))
check("page: one h1", h.count("<h1") == 1)
check("page: folds closed", ' open>' not in h and '" open' not in h.split('class="folds"')[1])
h4, _, _ = page(few, segs)
check("page: 'All 4 cameras along', never 'All of 4'", "All 4 cameras along I-84" in h4 and "All of" not in h4)
check("page: first strip photo loads at once", 'cam--small' in out and 'loading="lazy"' not in out.split('cam--small')[1].split('</figure>')[0])
check("page: how the agency words its reports is in the sections fold", "Wording as published by" in h.split('id="sections"')[1].split("</details>")[0])
check("page: the agency's caveat (coverage, update time) stays in the status box", b.CORRIDOR_AGENCY["idaho-511"]["meta"] in h.split('class="verdict ')[1].split("</section>")[0])
check("page: '6 of 15 cameras along I-84, west to east'", "6 of 15 cameras along I-84, west to east" in out)

h1_, _, _ = page([cam(0)], segs)
check("one camera: fold says 'The camera', never 'All 1 cameras'", "All 1 cameras" not in h1_ and "The camera</summary>" in h1_)
check("one camera: shown small, 'See the camera larger', no 'of 1'", "See the camera larger" in h1_ and "of 1 cameras" not in h1_)

refused = {"cams": [dict(cam(i), saved=False, error="HTTP 403") for i in range(3)]}
h0, _, _ = page([], segs, refused)
o0 = outside_folds(h0)
check("no image: the camera note is where the photos would be", at(o0, 'class="verdict ') < at(o0, "cameras are offline") < at(o0, 'class="folds"') and 'id="cams"' not in h0)

ore = dict(CFG, source="odot-rw", slug="i-84-or-test")
ho, _, _ = b.build_report_corridor(dict(ore, cams=[{}]), [seg(1)], [cam(0, slug="i-84-or-test")], NOW, (), {"cams": []})
check("ODOT: disclaimer outside the folds", "ODOT" in outside_folds(ho).split("<!--ROADS-->")[-1])

print(f"\n{'all ok' if not fails else f'{fails} FAILED'}")
sys.exit(1 if fails else 0)
