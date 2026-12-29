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

# Q46 step 2: a Caltrans chain-control area page (build_caltrans_area) in the same order, its forecast point's weather in short
import nws as weather  # noqa: E402


def period(name, temp, short):
    return {"name": name, "temperature": temp, "temperatureUnit": "F", "shortForecast": short, "detailedForecast": short + ".",
            "isDaytime": True, "startTime": NOW.isoformat(), "endTime": (NOW + timedelta(hours=12)).isoformat()}


FAKE_NWS = {"alerts": [], "periods": [period("Tonight", 24, "Snow"), period("Wednesday", 31, "Snow Likely"),
                                      period("Wednesday Night", 22, "Cloudy")], "grid": None, "old": {}}
weather.bundle = lambda lat, lon, now=None: dict(FAKE_NWS, old={})
with open(os.path.join(ROOT, "config", "chain-rules.json")) as f:
    RULES = __import__("json").load(f)
CA = {"related": [{"slug": "donner-pass", "name": "Donner Pass"}], "slug": "cc-test", "name": "CC Test", "short": "CC Test", "route": "I-80", "between": "Auburn and Reno", "on": "I-80 over Donner Summit",
      "fc": {"lat": 39.32, "lon": -120.43, "elev_ft": 6070, "spot": "Kingvale", "name": "Kingvale",
             "note": "at the Caltrans chain-control point on I-80 at Kingvale"},
      "cam_note": "West to east along I-80. Donner Summit cameras are on the Donner Pass page.",
      "cc_routes": [{"route": "I-80", "name": "I-80", "via": "Donner Summit", "district": 3}]}


def cc(code, where):
    lv, kind, _ = b.CC_CODES[code]
    return {"strict": 0, "ri": 0, "pm": 0, "route": "I-80", "where": where, "at": (39.3, -120.3), "dir": "eastbound", "cond": kind, "kind": kind,
            "lv": lv, "notice": False}


def ca_page(n_cams, segs, cam_note=None):
    cs = [dict(cam(i, slug="cc-test"), title=f"I-80 at Spot {i}", url=f"https://example.org/{i}.jpg") for i in range(n_cams)]
    cfg = dict(CA, cams=[{} for _ in cs], **({"cam_note": cam_note} if cam_note is not None else {}))
    h, lv, label, _ = b.build_caltrans_area(cfg, segs, cs, NOW, RULES, manifest={"cams": cs}, found={"ok": True, "t": NOW, "now": [], "planned": []})
    return h, lv, label


b.REPORTS = getattr(b, "REPORTS", None) or __import__("types").SimpleNamespace(fetched=NOW)
calm = [cc("R-0", f"Point {i}") for i in range(6)]
hc, lvc, _ = ca_page(7, calm)
oc = outside_folds(hc)
order = [at(hc, x) for x in ('class="page-title"', 'class="verdict ', 'class="camstrip"', 'class="weather-now"', 'class="folds"', 'id="sections"',
                             'id="cams"', 'id="forecast"', 'id="rules"', 'id="about"', 'Pass pages on')]
check(f"Caltrans: order title, status, photos, weather, folds (checkpoints, cameras, forecast, rules, before you go) {order}",
      order == sorted(order) and order[-1] < 10 ** 9)
check("Caltrans: 'No chain controls now' answer in the status box", "No chain controls now" in oc.split('class="verdict ')[1].split("</section>")[0])
check("Caltrans: 6 of 7 small photos + the config's own words on where they are",
      oc.count("cam--small") == 6 and "6 of 7 Caltrans cameras. West to east along I-80." in oc and "See all 7 cameras" in oc)
check("Caltrans: credit next to the small photos", re.search(r"camstrip__all.*?Caltrans", oc, re.S) is not None)
check("Caltrans: weather now names Kingvale, two periods, third in the fold",
      "Kingvale weather" in oc and "Wednesday</div>" in oc and "Wednesday Night" not in oc and "Wednesday Night" in hc)
check("Caltrans: forecast note says where", "forecast at the Caltrans chain-control point on I-80 at Kingvale" in oc)
check("Caltrans: no full camera grid outside the folds", '<div class="cams">' not in oc)
sec = hc.split('id="sections"')[1].split('id="cams"')[0]
check("Caltrans: checkpoint list and 'wording as published' in the fold", "Point 5" in sec and "wording as published" in sec)
check("Caltrans: the QuickMap caveat stays in the status box", "Crashes are not included here" in oc.split('class="verdict ')[1].split("</section>")[0])
check("Caltrans: folds closed on a calm day", ' open>' not in hc.split('class="folds"')[1])
check("Caltrans: one h1", hc.count("<h1") == 1)
hs, lvs, _ = ca_page(7, calm + [cc("R-2", "Kingvale"), cc("R-1", "Nyack")])
check("Caltrans: chain controls -> answer and Caltrans's words in the box, chain rules fold stays closed (no second copy)",
      lvs == "snowice" and 'id="rules" open' not in hs and "Yes: chain controls" in outside_folds(hs).split("</section>")[0]
      and "chain controls R-2" in outside_folds(hs).split('class="verdict ')[1].split("</section>")[0])
many = calm + [cc("R-2", "Kingvale"), cc("R-2", "Kingvale"), cc("R-1", "Nyack"), cc("R-1", "Alta"), cc("R-1", "Colfax")]
hm_, _, _ = ca_page(7, many)
box = outside_folds(hm_).split('class="verdict ')[1].split("</section>")[0]
check("Caltrans: 5 checkpoints with controls -> one grouped line per route in the box, no checkpoint twice",
      box.count("Kingvale") <= 1 and "11 checkpoints in all" in box)
h1c, _, _ = ca_page(1, calm, cam_note="This is the only Caltrans camera on SR 88 in the mountains, far below Kirkwood. Check the chain controls.")
o1 = outside_folds(h1c)
check("Caltrans one camera: full width with its whole note and credit, no strip, no camera fold, no 'All 1'",
      "This is the only Caltrans camera on SR 88 in the mountains, far below Kirkwood. Check the chain controls." in o1
      and 'class="camstrip"' not in o1 and '<div class="cams">' in o1 and "Newest image from Caltrans" in o1
      and "Camera images from Caltrans" in o1 and "All 1" not in h1c and 'id="cams"' not in h1c)
h2c, _, _ = ca_page(2, calm)
check("Caltrans two cameras: 'Both Caltrans cameras.'", "Both Caltrans cameras. West to east" in outside_folds(h2c))
h0c, _, _ = ca_page(0, calm)
check("Caltrans no image: no strip, no camera fold, the page still builds, the camera note kept",
      'class="camstrip"' not in h0c and 'id="cams"' not in h0c and 'class="folds"' in h0c and "Donner Summit cameras are on the Donner Pass page" in h0c)
hn, _, _ = ca_page(3, [])
check("Caltrans no report: 'No current report' in the fold, box says unknown", "No current report" in hn and 'class="verdict is-unknown' in hn)

# NWS alerts card on a Caltrans page: the first 2 and every warning in view, only watches/advisories folded (D64: a warning is never folded)
_ra = b.road_alerts
b.ROAD_NWS["cc-test"] = {"n": 3, "of": 3, "alerts": [], "old": None}
b.road_alerts = lambda slug, now, tz: [(False, "NWS Winter Weather Advisory until 4 AM Tue", "", ["A"]), (False, "NWS Wind Advisory until 4 AM Tue", "", ["A"]),
                                       (True, "NWS Blizzard Warning from 10 AM Tue", "", ["B"]), (True, "NWS Winter Storm Watch from Wed", "", ["C"]),
                                       (True, "NWS Flood Watch from Wed", "", ["C"]), (True, "NWS High Wind Warning from 1 PM Tue", "", ["D"])]
card = b.road_alerts_html(CA, "I-80", NOW, b.ZoneInfo("America/Los_Angeles"), open_n=2)
shut_ = card.split('<details')[1] if "<details" in card else ""
check("alerts: warnings never folded, 2 watches folded with a summary that says what they are",
      "Blizzard Warning" not in shut_ and "High Wind Warning" not in shut_ and "Flood Watch" in shut_
      and "2 more NWS alerts on I-80 (watches, advisories or statements)" in card)
check("alerts: open_n off -> no fold (other road pages unchanged)", "<details" not in b.road_alerts_html(CA, "I-80", NOW, b.ZoneInfo("America/Los_Angeles")))
b.road_alerts = _ra
del b.ROAD_NWS["cc-test"]

print(f"\n{'all ok' if not fails else f'{fails} FAILED'}")
sys.exit(1 if fails else 0)
