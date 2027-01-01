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
# captions without the page's road (Q46 P3, live I-90 Washington 2026-12-31: 'I-90 at MP 33.2: North Bend' on every photo)
for t, r, want in [("I-90 at MP 33.2: North Bend", "I-90", "North Bend, milepost 33.2"), ("I-90 at MP 164.5", "I-90", "Milepost 164.5"),
                   ("I-35 at MM 7 (Lamoni rest area)", "I-35", "Lamoni rest area, mile marker 7"),
                   ("I-94 near Barnesville, milepost 21", "I-94", "Near Barnesville, milepost 21"),
                   ("I-90 at MP 164.5 (Looking East)", "I-90", "Milepost 164.5, looking east"),
                   ("I-70 at I-270", "I-70", "At I-270"), ("I-35 at US 34 (Osceola)", "I-35", "At US 34 (Osceola)"),
                   ("I-71 at US-36/SR-37", "I-71", "At US-36/SR-37"), ("I-80 at SR 267", "I-80", "At SR 267"),
                   ("I-70 at MM 156, East of Zanesville", "I-70", "East of Zanesville, mile marker 156"),
                   ("US 50 at Meyers", "I-80", None), ("I-900 at X", "I-90", None), ("I-90 at", "I-90", None)]:
    check(f"caption: off_route({t!r}, {r!r}) = {want!r}", b.off_route(t, r) == want)


def caps(titles, route):
    ms = [{"title": t} for t in titles]
    f = b.road_labels(ms, route)
    return [f(m) for m in ms]


check("caption: every title on the page's road -> place only",
      caps(["I-90 at MP 33.2: North Bend", "I-90 at MP 55.1: Hyak", "I-90 at MP 164.5"], "I-90") == ["North Bend", "Hyak", "Milepost 164.5"])
check("caption: a crossing road keeps 'At' in the short caption", caps(["I-70 at I-270", "I-70 at US-68"], "I-70") == ["At I-270", "At US-68"])
check("caption: a camera on another route -> every route kept (Lake Tahoe)",
      caps(["US 50 at Meyers", "I-80 at Truckee"], "I-80") == ["US 50 at Meyers", "I-80 at Truckee"])
check("caption: two cameras at one place keep what tells them apart, still without the road",
      caps(["I-40 at Kingman, eastbound, milepost 42.2", "I-40 at Kingman, eastbound, milepost 69.3"], "I-40")
      == ["Kingman, eastbound, milepost 42.2", "Kingman, eastbound, milepost 69.3"])
# a caption head that names no place keeps the place its tail names (Q46 P3, live 2026-12-31: 'The runaway truck ramp' lost Laurel
# Hill on US 26, 'The US 95 interchange' lost Fruitland on I-84 Idaho, 'At US 34' lost Osceola on I-35 Iowa)
for t, want in [("The runaway truck ramp (Laurel Hill), milepost 50", "Runaway truck ramp (Laurel Hill)"),
                ("The US 95 interchange (Fruitland), looking west, milepost 3", "US 95 interchange (Fruitland)"),
                ("The Yellowstone River bridge, Billings, looking east to the Lockwood interchange", "Yellowstone River bridge, Billings"),
                ("The Wye interchange (I-184, Boise), eastbound, milepost 49.2", "Wye interchange (I-184, Boise)"),
                ("At US 34 (Osceola)", "At US 34 (Osceola)"),
                ("The Valley interchange, westbound, milepost 189.7", "Valley interchange"),
                ("The Atkinson bridge, milepost 231", "Atkinson bridge"), ("The Coso rest area", "Coso rest area"),
                ("The x (Looking East)", "X"), ("The x (between A and B)", "X"), ("The x, EB", "X"), ("At I-270, westbound", "At I-270"),
                ("The x, West Yellowstone", "X, West Yellowstone"),
                ("Smokey Boulder (Lowman)", "Smokey Boulder"), ("Theater Lane (Boise)", "Theater Lane"),
                ("The Dalles, milepost 85", "The Dalles"), ("The x (Facing North)", "X"), ("The x (Northeast)", "X"),
                ("The x (westbound lanes)", "X"), ("The x, N", "X"), ("The x (cam 2)", "X")]:
    check(f"caption: short_place({t!r}) = {want!r}", b.short_place(t) == want)
check("caption: on the page, the ramp keeps Laurel Hill without the road",
      caps(["US 26 at Timber Junction (Sunset Highway), milepost 37.7", "US 26 at the runaway truck ramp (Laurel Hill), milepost 50"], "US 26")
      == ["Timber Junction", "Runaway truck ramp (Laurel Hill)"])
check("caption: on the page, I-35 Iowa's crossing keeps Osceola",
      caps(["I-35 at MM 7 (Lamoni rest area)", "I-35 at US 34 (Osceola)"], "I-35") == ["Lamoni rest area", "At US 34 (Osceola)"])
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
check("page: small photo captions name the place, not 'I-84 at'",
      re.search(r'cam--small.*?cam__title">Place 0<', out, re.S) is not None and 'cam__title">I-84 at' not in out)
check("page: alt text keeps the road", re.search(r'cam--small.*?alt="[^"]*I-84', out, re.S) is not None)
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
# Q46 P3 (storm 2026-12-31): a grouped box ('chain controls R-1 at 1') quotes a rule in force at one checkpoint too, once; Caltrans's real words
R1 = ("Chains are required on all vehicles except passenger vehicles and light-duty trucks under 6,000 pounds gross weight and equipped with snow "
      "tires on at least two drive wheels.  Chains must be carried by vehicles using snow tires.")
R2 = ("Chains or traction devices are required on all vehicles except four wheel / all wheel drive vehicles with snow-tread tires on all four wheels.  "
      "Four wheel / all wheel drive vehicles must carry traction devices in chain control areas.")


def said(code, where, words):
    return dict(cc(code, where), cond=words)


R1_FIRST = "Chains are required on all vehicles except passenger vehicles and light-duty trucks under 6,000 pounds gross weight"
lone = calm + [said("R-2", f"Spot {i}", R2) for i in range(4)] + [said("R-1", "Nyack", R1)]
hl_, _, _ = ca_page(7, lone)
boxl = outside_folds(hl_).split('class="verdict ')[1].split("</section>")[0]
secl = hl_.split('id="sections"')[1].split('id="cams"')[0]
check("Caltrans grouped box: a rule at one checkpoint is quoted (first sentence) beside the shared one, once each",
      boxl.count(R1_FIRST) == 1 and boxl.count("Chains or traction devices are required") == 1 and "chain controls R-1 eastbound at 1" in boxl)
check("Caltrans grouped box: link to the rest of the wording; the fold keeps R-1's whole sentence on its row and R-2's once on top (rows name it)",
      "The rest of Caltrans" in boxl and "Chains must be carried by vehicles using snow tires" in secl
      and secl.count("Four wheel / all wheel drive vehicles must carry") == 1)
few = calm + [said("R-2", "Kingvale", R2), said("R-1", "Nyack", R1)]
hf_, _, _ = ca_page(7, few)
boxf = outside_folds(hf_).split('class="verdict ')[1].split("</section>")[0]
check("Caltrans box with 3 or fewer active checkpoints: each rule's words once, on its own row (no extra quote)",
      boxf.count(R1_FIRST) == 1 and boxf.count("Chains or traction devices are required") == 1)
shut4 = calm + [said("HT", f"Gate {i}", "All traffic is being held.") for i in range(4)] + [said("R-1", "Nyack", R1)]
hs4, _, _ = ca_page(7, shut4)
sec4 = hs4.split('id="sections"')[1].split('id="cams"')[0]
check("Caltrans: no rule shared by two checkpoints -> no empty 'Caltrans's words ...' heading in the fold, R-1 quoted in the box",
      "words for the chain controls in effect" not in sec4
      and R1_FIRST in outside_folds(hs4).split('class="verdict ')[1].split("</section>")[0])
short = calm + [said("R-2", f"Spot {i}", "Chains or traction devices are required.") for i in range(4)] + [said("R-1", "Nyack", "Chains are required.")]
boxs = outside_folds(ca_page(7, short)[0]).split('class="verdict ')[1].split("</section>")[0]
check("Caltrans grouped box: one-sentence rules quoted whole, no 'rest of the wording' link (nothing cut)",
      "Chains are required." in boxs and "The rest of Caltrans" not in boxs)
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
# the truck note names the highway, never our route group (live Highway 89 CA 2027-01-01: 'Trucks at SR 89 Luther Pass to Lake Tahoe and
# Sierraville Sierraville (northbound)'); one highway and direction once ('US 50 eastbound at A, B and C')
TURN = "All truck trailer combinations are being turned around at the chain control camper due to traction problems over Donner Summit."
tk = [{"route": "SR 89 Luther Pass to Lake Tahoe and Sierraville", "where": "Sierraville", "dir": "northbound", "cond": TURN}] + \
     [{"route": "US 50", "where": w, "dir": d, "cond": "All trucks must stop at the chain check point."}
      for w, d in [("Sand Flat", "eastbound"), ("Strawberry", "eastbound"), ("Meyers", "westbound")]]
cs_t = [dict(cam(i, slug="cc-test"), title=f"I-80 at Spot {i}", url=f"https://example.org/{i}.jpg") for i in range(3)]
ht_ = b.build_caltrans_area(dict(CA, cams=[{} for _ in cs_t]), calm + [cc("R-2", "Kingvale")], cs_t, NOW, RULES, trucks=tk,
                            manifest={"cams": cs_t}, found={"ok": True, "t": NOW, "now": [], "planned": []})[0]
check("Caltrans truck note: 'Trucks on SR 89 northbound at Sierraville', no route group, no place twice",
      "Trucks on SR 89 northbound at Sierraville:" in ht_ and "Sierraville Sierraville" not in ht_ and "Luther Pass to Lake Tahoe" not in ht_)
check("Caltrans truck note: one highway and direction once",
      "Trucks on US 50 eastbound at Sand Flat and Strawberry; US 50 westbound at Meyers:" in ht_ and "Trucks at" not in ht_)
check("Caltrans truck line in the box still counts checkpoints", "Caltrans truck rules at 4 checkpoints" in outside_folds(ht_))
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

# Q46 step 2b: Ohio (ohgo_road_page), Arizona (az_road_page) and Iowa (build_corridors' Iowa branch) in the same order
import json  # noqa: E402
import oh_ohgo  # noqa: E402
import az511  # noqa: E402

CORR = json.load(open(os.path.join(ROOT, "config", "corridors.json")))["ready"]
OH70 = next(c for c in CORR if c["slug"] == "i-70-ohio")
T_OH = (NOW.astimezone(oh_ohgo.OH_TZ) - timedelta(minutes=15)).strftime("%Y-%m-%dT%H:%M:%S")
b.REPORTS.late = getattr(b.REPORTS, "late", None) or (lambda names: None)
b.REPORTS.run_dir = getattr(b.REPORTS, "run_dir", None)
OWX = {"sites": [{"id": str(i), "location": f"D01 X FRA IR70 {i}.00 - IR70 @ Place {i}", "surface": [{"name": "A", "status": st, "t": T_OH}]}
                 for i, st in enumerate(["Dry", "Wet", "Ice Watch", "Dry"])]}


def oh_page(inc, n_cams=8, sw=True):
    cs = [dict(cam(i, slug="i-70-ohio"), title=f"I-70 at Place {i}") for i in range(n_cams)]
    s = oh_ohgo.statewide(OWX, {"lastUpdated": "x", "incidents": inc}, NOW, route="I-70") if sw else None
    h, lv, label, _ = b.ohgo_road_page(OH70, s, cs, NOW, {"cams": cs})
    return h, lv, label


ho, lvo, labo = oh_page([])
oo = outside_folds(ho)
order = [at(ho, x) for x in ('class="page-title"', 'class="verdict ', 'class="camstrip"', 'class="folds"', 'id="closures"', 'id="sensors"',
                             'id="cams"', 'id="about"')]
check(f"Ohio: order title, status, photos, folds (closures, sensors, cameras, before you go) {order}", order == sorted(order) and order[-1] < 10 ** 9)
check("Ohio: 6 of 8 small photos with ODOT's credit", oo.count("cam--small") == 6 and "See all 8 cameras" in oo
      and re.search(r"camstrip__all.*?Ohio Department of Transportation", oo, re.S) is not None)
check("Ohio: no road report said in the status box, never 'clear'", "ODOT publishes no road-conditions report for I-70" in oo and lvo != "clear")
check("Ohio: sensor and closure lists only in the folds", 'id="sensors"' in ho and '<ul class="segments">' not in oo)
check("Ohio: every sensor site in the sensors fold", all(f"Place {i}" in ho.split('id="sensors"')[1].split("</details>")[0] for i in range(4)))
check("Ohio: no closure -> closures fold closed and says none", 'id="closures" open' not in ho and "No road closures on I-70" in ho)
check("Ohio: ODOT's credit and NWS outside the folds", "OHGO public API" in oo.split("<!--ROADS-->")[-1] if "<!--ROADS-->" in oo else "OHGO public API" in oo)
check("Ohio: one h1, no full camera grid outside the folds", ho.count("<h1") == 1 and '<div class="cams">' not in oo)
hc_, lvc_, labc_ = oh_page([{"routeName": "IR-70 East", "direction": "East", "category": "Crash", "roadStatus": "Closed",
                             "location": "x", "description": "I-70 EB closed at SR-256 for a crash."}])
check("Ohio closure: headline closed, closures fold (closed: the box quotes it) with ODOT's sentence", lvc_ == "closed" and 'id="closures"' in hc_
      and "I-70 EB closed at SR-256 for a crash." in hc_.split('id="closures"')[1].split("</details>")[0] and "Closures on I-70 (1)" in hc_)
_owx = OWX
OWX = {"sites": [dict(x, surface=[dict(x["surface"][0], status="Dry")]) for x in _owx["sites"]]}
hd_, lvd_, labd_ = oh_page([])
OWX = _owx
check("Ohio all dry (no sensor wording line): still the new layout", 'class="camstrip"' in hd_ and 'id="sensors"' in hd_ and lvd_ == "clear")
check("Ohio calm: the box says no closures on ODOT's list", "No road closures on I-70 in ODOT’s incident list" in ho.split('class="verdict ')[1].split("</section>")[0])
check("Ohio 1 closure: fold closed (the box quotes it), no double colon", 'id="closures" open' not in hc_ and "Closed: ODOT" not in hc_)
check("Ohio closure: where (ODOT's sentence) in the status box", "I-70 EB closed at SR-256 for a crash." in hc_.split('class="verdict ')[1].split("</section>")[0])
OWX = {"sites": [dict(x, surface=[dict(x["surface"][0], status="Ice")]) if i == 1 else x for i, x in enumerate(_owx["sites"])]}
hi_, lvi_, _ = oh_page([])
OWX = _owx
check("Ohio ice at a sensor: sensors fold open (where the ice is)", lvi_ == "snowice" and 'id="sensors" open' in hi_)
check("Ohio all dry: sensors fold closed", 'id="sensors" open' not in hd_)
hn_, lvn_, labn_ = oh_page([], sw=False)
check("Ohio no data: says not loaded in the box, page builds with folds", labn_ == "ODOT data not loaded" and "did not load" in outside_folds(hn_)
      and 'class="folds"' in hn_ and 'id="sensors"' not in hn_)
check("Ohio no data: says there is no ODOT road report, and 'did not load' once", "ODOT has no road report" in hn_ and outside_folds(hn_).count("did not load") == 1)
_owx = OWX
OWX = None  # Q46 P3: only the sensor list failed (incidents loaded, no closure): never 'No current road-sensor readings'
hw_, lvw_, labw_ = oh_page([])
hwc_, lvwc_, labwc_ = oh_page([{"routeName": "IR-70 East", "direction": "East", "category": "Crash", "roadStatus": "Closed",
                                "location": "x", "description": "I-70 EB closed at SR-256 for a crash."}])
hwp_, lvwp_, labwp_ = oh_page([{"routeName": "IR-70 East", "direction": "East", "category": "Construction", "roadStatus": "Lane Closure",
                                "location": "x", "description": "Right lane closed at SR-256."}])
OWX = _owx
check(f"Ohio sensor list not loaded: box says so, never 'no current readings' ({labw_})", labw_ == "ODOT road-sensor list not loaded"
      and lvw_ == "unknown" and "No current road-sensor readings" not in hw_ and "road-sensor list did not load" in outside_folds(hw_))
check(f"Ohio sensor list not loaded + closure: the closure still heads ({labwc_})", lvwc_ == "closed" and "not loaded" not in labwc_)
check(f"Ohio sensor list not loaded + lane closure: partial count kept, caution ({labwp_})",
      labwp_ == "ODOT road-sensor list not loaded; 1 partial closure" and lvwp_ == "caution")
check("Ohio sensors loaded, none current: still 'No current road-sensor readings'",
      b.ohio_hub_html(oh_ohgo.statewide({"sites": []}, {"lastUpdated": "x", "incidents": []}, NOW, route="I-70"), NOW, road="I-70")[1]
      == "No current road-sensor readings from ODOT")
check("Ohio hub, sensor list not loaded: says so",
      b.ohio_hub_html(oh_ohgo.statewide(None, {"lastUpdated": "x", "incidents": []}, NOW), NOW)[1] == "ODOT road-sensor list not loaded")
h0o, _, _ = oh_page([], n_cams=0)
check("Ohio no image: no strip, no camera fold", 'class="camstrip"' not in h0o and 'id="cams"' not in h0o)

AZ17 = next(c for c in CORR if c["slug"] == "i-17-arizona")
ats = lambda d: int((NOW + d).timestamp())


def aev(i, desc, typ, sub, full=False, lat=34.6):
    return {"ID": i, "RoadwayName": "I-17", "DirectionOfTravel": "North", "Description": desc, "EventType": typ, "EventSubType": sub,
            "IsFullClosure": full, "Severity": "Major", "LanesAffected": "No Data", "StartDate": ats(timedelta(hours=-1)), "PlannedEndDate": None,
            "LastUpdated": ats(timedelta(minutes=-5)), "Latitude": lat, "Longitude": -111.9}


def az_page(raw, n_cams=5, alerts=()):
    cs = [dict(cam(i, slug="i-17-arizona"), title=f"I-17 at Place {i}") for i in range(n_cams)]
    s = az511.road(az511.slim_events(raw), None, az511.slim_alerts(list(alerts)), NOW, AZ17)
    h, lv, label, _ = b.az_road_page(AZ17, s, cs, NOW, {"cams": cs})
    return h, lv, label


ha, lva, laba = az_page([])
oa = outside_folds(ha)
order = [at(ha, x) for x in ('class="page-title"', 'class="verdict ', 'class="camstrip"', 'class="folds"', 'id="alerts"', 'id="cams"', 'id="about"')]
check(f"Arizona: order title, status, photos, folds (ADOT list, cameras, before you go) {order}", order == sorted(order) and order[-1] < 10 ** 9)
check("Arizona: ADOT has no road report, said in the box; never clear", "ADOT publishes no road-conditions report for I-17" in oa and lva != "clear")
check("Arizona: all 5 small photos, ADOT credit", oa.count("cam--small") == 5 and re.search(r"camstrip__all.*?Arizona Department of Transportation", oa, re.S))
check("Arizona: nothing listed -> ADOT list fold closed", 'id="alerts" open' not in ha)
hx, lvx, labx = az_page([aev(1, "Road closed due to fire on I-17 Northbound Near Gen Crook TR (MP 285).", "closures", "Road closed due to wildfire", True)],
                        alerts=[{"Id": 4135, "Message": "I-17 northbound closed near Camp Verde", "StartTime": ats(timedelta(hours=-1)), "EndTime": ats(timedelta(hours=20))}])
check("Arizona closure: headline closed, ADOT list fold OPEN with ADOT's sentence, notice fold open",
      lvx == "closed" and "Road closed due to fire" in hx.split('id="alerts" open')[1].split("</details>")[0] if 'id="alerts" open' in hx else False)
check("Arizona closure: ADOT's sentence (where) in the status box", "Gen Crook TR (MP 285)" in hx.split('class="verdict ')[1].split("</section>")[0])
hz, _, _, _ = b.az_road_page(AZ17, az511.road(az511.slim_events({"x": 1}), None, None, NOW, AZ17), [], NOW, {"cams": []})
check("Arizona list not loaded: no road report said, 'did not load' once in view",
      "ADOT publishes no road-conditions report for I-17, and its closure and crash list did not load" in hz and outside_folds(hz).count("did not load") == 1)
check("Arizona closure: ADOT's notice naming I-17 in an open fold", 'id="notices" open' in hx and "closed near Camp Verde" in hx.split('id="notices" open')[1])
_road = az511.road
az511.road = lambda *a_: dict(_road(*a_), stations=[{"where": "Milepost 190.8", "surface": 30.0, "air": 25.0, "grip": None, "cold": True, "odd": False, "t": NOW}], of=1, none=0, wx=True)
AZ40 = next(c for c in CORR if c["slug"] == "i-40-arizona")
hcold = b.az_road_page(AZ40, az511.road(az511.slim_events([]), None, None, NOW, AZ40), [], NOW, {"cams": []})[0]
az511.road = _road
check("Arizona cold pavement at a sensor: sensors fold open", 'id="sensors" open' in hcold and "Milepost 190.8" in hcold)
check("Arizona no cold sensor: sensors fold not open", 'id="sensors" open' not in ha)
h0a, _, _ = az_page([], n_cams=0)
check("Arizona no image: no strip, no camera fold, page builds", 'class="camstrip"' not in h0a and 'id="cams"' not in h0a and 'class="folds"' in h0a)

# Iowa: build_corridors with a made-up Iowa DOT winter report in a temp run folder
import tempfile  # noqa: E402

IA80 = next(c for c in CORR if c["slug"] == "i-80-iowa")
tmp = tempfile.mkdtemp()
feats = [{"title": f"I-80: {k}", "bbox": [-96 + i, 41.6, -95.5 + i, 41.7],
          "description": f"<p>Between Town {i} and Town {i + 1}. <span data-test-desc-phrase>{k}</span></p>"}
         for i, k in enumerate(["Seasonal", "Seasonal", "Partially Covered", "Seasonal", "Seasonal"])]
json.dump({"data": {"mapFeaturesQuery": {"mapFeatures": feats}}}, open(os.path.join(tmp, "iowa_winter_driving.json"), "w"))
site_ = tempfile.mkdtemp()
_site, b.SITE = b.SITE, site_
ia_cams = [dict(cam(i, slug="i-80-iowa"), title=f"I-80 at Town {i}") for i in range(10)]
try:
    b.build_corridors(tmp, {"cams": ia_cams}, NOW, lambda m, w=None: m["site_url"], [])
    hi = open(os.path.join(site_, "roads", "i-80-iowa", "index.html")).read()
finally:
    b.SITE = _site
oi = outside_folds(hi)
order = [at(hi, x) for x in ('class="page-title"', 'class="verdict ', 'class="camstrip"', 'class="folds"', 'id="sections"', 'id="cams"', 'id="about"')]
check(f"Iowa: order title, status, photos, folds (segments, cameras, before you go) {order}", order == sorted(order) and order[-1] < 10 ** 9)
check("Iowa: worst segment in the box, every segment in the fold", "Town 2" in oi.split('class="camstrip"')[0]
      and all(f"Town {i}" in hi.split('id="sections"')[1].split("</details>")[0] for i in range(5)))
check("Iowa: 6 of 10 small photos with Iowa DOT's credit", oi.count("cam--small") == 6 and re.search(r"camstrip__all.*?Iowa DOT", oi, re.S))
check("Iowa: other roads list filled in", "<!--ROADS-->" not in hi)
check("Iowa: 'Wording as published' in the segments fold", "Wording as published by Iowa DOT" in hi.split('id="sections"')[1].split("</details>")[0])


# Q46 P3 (live I-80 Iowa and US 95 Idaho 2026-12-31): Iowa DOT and Idaho 511 give no image time, so the road page's small photos,
# its first images, showed no time at all; one sentence under them says when we checked, in the road's own zone
untimed = [{k: v for k, v in cam(i).items() if k != "lm"} for i in range(8)]
uh, _, _ = page(untimed, [seg(i) for i in range(3)])
strip = uh.split('class="camstrip"')[1].split("</section>")[0]
when = NOW.astimezone(b.ZoneInfo(CFG["tz"])).strftime("%-I:%M %p %Z")
check("no image time: one line says when we checked, in the road's zone", strip.count(f"These photos are from our check at {when};") == 1)
th, _, _ = page([cam(i) for i in range(8)], [seg(i) for i in range(3)])
check("agency image time: no such line", "from our check at" not in th.split('class="camstrip"')[1].split("</section>")[0])
print(f"\n{'all ok' if not fails else f'{fails} FAILED'}")
sys.exit(1 if fails else 0)
