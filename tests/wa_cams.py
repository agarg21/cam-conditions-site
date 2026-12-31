#!/usr/bin/env python3
"""Every WSDOT camera on /states/washington/cameras/ (Q48 step 3, OWNER D66; scripts/wa_cams.py, Reports.wa_cameras(),
allcams_html(kind='wsdot')): WSDOT's own image server only (never ODOT TripCheck or other owners' webcams in the layer), one
row per image; route and milepost from WSDOT's title, rows in milepost order; ferry terminals, airports and other cameras last
without a shield; 'near <city>' only within 25 km of a city we list; asked at most every 6 hours (a failed ask waits too), our
copy kept up to 7 days; the tap credit is WSDOT's own words; rows are plain links (no image loads with the page). Run it after
touching wa_cams.py, Reports.wa_cameras() or allcams_html()."""
import json
import os
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import build_site as b  # noqa: E402
import reports  # noqa: E402
import wa_cams  # noqa: E402

bad = 0


def check(got, want, what):
    global bad
    if got != want:
        bad += 1
        print(f"WRONG {what}: got {got!r}, want {want!r}")


def f(title, img, lat=47.4, lon=-121.4):
    return {"attributes": {"CameraTitle": title, "ImageURL": img}, "geometry": {"x": lon, "y": lat}}


W = "https://images.wsdot.wa.gov/"
doc = {"features": [
    f("I-90 at MP 52: Snoqualmie Summit", W + "sc/090VC05200.jpg", 47.42, -121.41),
    f("I-90 at MP 10.5: Eastgate", W + "nw/090vc01050.jpg", 47.58, -122.15),
    f("I-90 at MP 257.9: Tyler Interchange (1)", W + "spokane/x1.jpg", 47.43, -117.80),
    f("I-5 SB at MP 132.4: SR 16 Interchange", W + "ORFlow/005vc13240.jpg", 47.23, -122.46),
    f("I-5 at 133.7: SB I-705 to NB I-5", W + "ORFlow/005vc13370.jpg", 47.26, -122.44),
    f("SR 101 MP 251.5: Kolonels Way", W + "rweather/101.jpg", 48.10, -123.30),
    f("SR 290 at MP .7: Hamilton", W + "spokane/290.jpg", 47.67, -117.39),
    f("SR 169 at MP 11.2", W + "nw/169.jpg", 47.40, -122.05),
    f("WSF Edmonds Holding", W + "wsf/edmonds/holding.jpg", 47.81, -122.38),
    f("Easton Airport", W + "airports/easton.jpg", 47.24, -121.18),
    f("3rd / Maple (Spokane)", W + "spokane/3rd.jpg", 47.65, -117.43),
    f("I-5 at Interstate Bridge SB, north end", "https://www.tripcheck.com/RoadCams/cams/I-5%20Bridge.jpg", 45.62, -122.67),
    f("Mt. Rainier", "https://www.nps.gov/x.jpg", 46.8, -121.7),
    f("I-90 at MP 52: duplicate in other case", W + "SC/090VC05200.jpg", 47.42, -121.41),
    f("I-82 far away", W + "sc/far.jpg", 10.0, 10.0),
    f("I-82 at MP 80: Horse Heaven", W + "rweather/Medium_HorseHeaven@I-82.jpg", 46.2, -119.6),
]}
rows = wa_cams.slim(doc)
check(len(rows), 13, "WSDOT's own server only, one row per image (case ignored)")
check(any("tripcheck" in r["i"] or "nps.gov" in r["i"] for r in rows), False, "no ODOT or other owners' images")
check([r["r"] for r in rows], ["I-90", "I-90", "I-90", "I-5", "I-5", "US 101", "SR 290", "SR 169", wa_cams.FERRY, wa_cams.AIRPORT,
                               wa_cams.LOCAL, "I-82", "I-82"], "routes")
check(rows[-2]["lat"], None, "a position outside Washington is dropped")
check([r["mp"] for r in rows[:8]], [52.0, 10.5, 257.9, 132.4, 133.7, 251.5, 0.7, 11.2], "mileposts")
check(wa_cams.place("I-90 at MP 52: Snoqualmie Summit", "I-90"), "Snoqualmie Summit (MP 52)", "name then milepost")
check(wa_cams.place("I-5 SB at MP 132.4: SR 16 Interchange", "I-5"), "SR 16 Interchange, SB (MP 132.4)", "direction kept")
check(wa_cams.place("I-90 at MP 257.9: Tyler Interchange (1)", "I-90"), "Tyler Interchange, view 1 (MP 257.9)", "view number")
check(wa_cams.place("SR 290 at MP .7: Hamilton", "SR 290"), "Hamilton (MP 0.7)", "leading dot")
check(wa_cams.place("SR 169 at MP 11.2", "SR 169"), "Milepost 11.2", "milepost only")
check(wa_cams.place("US 395 NSC at MP 161: Rowan Ave", "US 395"), "Rowan Ave, North Spokane Corridor (MP 161)", "NSC spelled out")
check(wa_cams.place("I-5: South 35th Ave", "I-5"), "South 35th Ave", "no milepost")
check(wa_cams.place("SR 7 at 152nd St S", "SR 7"), "152nd St S", "street number is no milepost")
check(wa_cams.mp_of("SR 7 at 152nd St S"), None, "no milepost from a street number")
check((wa_cams.mp_of("SR 28 at MP 4.3B: Bypass at Grant Rd"), wa_cams.place("SR 28 at MP 4.3B: Bypass at Grant Rd", "SR 28")),
      (4.3, "Bypass at Grant Rd (MP 4.3B)"), "milepost with a letter kept whole")
check(wa_cams.place("WSF Edmonds Holding", wa_cams.FERRY), "Edmonds Holding", "WSF cut under the ferry heading")
check(wa_cams.place("Easton Airport", wa_cams.AIRPORT), "Easton Airport", "airport kept")
check(wa_cams.where({"n": "I-90 at MP 10.5: Eastgate", "lat": 47.58, "lon": -122.15}), "near Bellevue", "near Bellevue")
check(wa_cams.where({"n": "3rd / Maple (Spokane)", "lat": 47.65, "lon": -117.43}), "", "city already in the name")
check(wa_cams.where({"n": "x", "lat": 46.0, "lon": -118.9}), "", "no city within 25 km")
check(wa_cams.read(json.dumps(doc).encode()), None, "a short answer is a broken one")
groups = wa_cams.by_route(rows)
check([g[0] for g in groups], ["I-5", "I-82", "I-90", "US 101", "SR 169", "SR 290", wa_cams.FERRY, wa_cams.AIRPORT, wa_cams.LOCAL],
      "route order")
i90 = next(g for g in groups if g[0] == "I-90")
check((i90[1], [c["mp"] for c in i90[2]]), ("west to east", [10.5, 52.0, 257.9]), "I-90 in milepost order, west to east")
i5 = next(g for g in groups if g[0] == "I-5")
check(i5[1], "south to north", "I-5 south to north")

# Reports.wa_cameras: no key, 6-hour rule (a failed ask waits too), copy kept 7 days
now = datetime(2026, 12, 30, 6, 0, tzinfo=timezone.utc)


def rep(t):
    R = reports.Reports.__new__(reports.Reports)
    R.dir, R.fetched, R.mem, R.state, R.index, R.run_dir = d, t, {}, {}, {}, None
    return R


with tempfile.TemporaryDirectory() as d:
    R = rep(now)
    got = R.wa_cameras(fetch=lambda url: rows)
    check((got or {}).get("n"), 13, "first answer")
    R.save()
    asked = []
    got = rep(now + timedelta(hours=2)).wa_cameras(fetch=lambda url: (asked.append(url), None)[1])
    check((len(asked), (got or {}).get("n")), (0, 13), "copy within 6 hours, not asked again")
    R3 = rep(now + timedelta(hours=7))
    got = R3.wa_cameras(fetch=lambda url: None)
    check((got or {}).get("n"), 13, "no answer after 6 h: our copy")
    R3.save()
    asked = []
    got = rep(now + timedelta(hours=8)).wa_cameras(fetch=lambda url: (asked.append(url), None)[1])
    check((len(asked), (got or {}).get("n")), (0, 13), "a failed ask waits 6 h too")
    check(rep(now + timedelta(days=8)).wa_cameras(fetch=lambda url: None), None, "copy older than 7 days dropped")
with tempfile.TemporaryDirectory() as d:
    R = rep(now)
    check(R.wa_cameras(fetch=lambda url: None), None, "no answer, no copy: nothing")
    R.save()
    asked = []
    check(rep(now + timedelta(hours=1)).wa_cameras(fetch=lambda url: (asked.append(url), rows)[1]), None, "no copy: still waits")
    check(len(asked), 0, "a failed first ask is not repeated within 6 h")
    check((rep(now + timedelta(hours=7)).wa_cameras(fetch=lambda url: rows) or {}).get("n"), 13, "asked again after 6 h")

# allcams_html(kind='wsdot'): links only, WSDOT's credit words, our page named (case ignored), shields only on routes
copy = wa_cams.merge(rows, None, now)
ours = {W + "sc/090vc05200.jpg": [("Snoqualmie Pass", "/passes/snoqualmie-pass/")]}
find, html, n = b.allcams_html(copy, ours, now, ZoneInfo("America/Los_Angeles"), our_pages=[("Snoqualmie Pass", "/passes/snoqualmie-pass/")],
                               kind="wsdot")
check(n, 13, "count")
check("<img" in html or "<img" in find, False, "no image loads with the page")
check(("Caltrans" in html + find, "ODOT" in html + find), (False, False), "no other agency's words")
check("Every WSDOT camera, by highway" in html, True, "heading")
check("Camera image provided by WSDOT, loaded when you tapped" in find, True, "WSDOT's own credit words on tap")
check(("WSDOT’s own cameras on its list" in html, "Webcams of other owners on WSDOT’s list (Oregon’s TripCheck cameras and a few others) are left out." in html),
      (True, True), "intro counts WSDOT's own cameras, names the left-out webcams (list held 1,710, 75 not WSDOT's, 12-30)")
faq = b.allcams_faq_html("wsdot", "WA", {"all_url": "https://wsdot.com/travel/real-time/map/"}, 13, 2, copy, ZoneInfo("America/Los_Angeles"))
check("We use WSDOT’s own camera list, minus other owners’ webcams: 13 cameras" in faq, True, "FAQ count says whose cameras (other owners' webcams left out)")
pages_txt = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "config", "camera-pages.json"), encoding="utf-8").read()
check(("Every WSDOT camera on its public camera list, {n} of them" in pages_txt, "Every camera on WSDOT’s public camera list" in pages_txt),
      (True, False), "lede says WSDOT's own cameras, not every camera on the list")
check(("Every WSDOT Highway & Pass Camera in Washington" in pages_txt, "All Washington Highway & Pass Cameras" in pages_txt,
       "all Washington highway and pass cameras" in pages_txt), (True, False, False),
      "title and H1 claim WSDOT's own cameras only (ODOT's I-5 bridge cameras and city webcams are left out)")
check("Camera image provided by WSDOT." in html, True, "WSDOT's credit words under the intro")
check('href="/passes/snoqualmie-pass/"' in html, True, "our page named on a copied camera (case ignored)")
check("In milepost order, roughly west to east." in html, True, "milepost order note")
check(html.count('class="allcams__cam"'), 13, "one link per camera")
check('id="all-ferry-terminals-wsf"' in html and 'id="all-airports"' in html, True, "ferry and airport folds")
check(html.count('class="shield"'), 6, "shields only on the six routes")
check(">Ferry terminals (1 camera)<" in html and ">Airports (1 camera)<" in html, True, "ferry and airport headings")
check("Snoqualmie Summit (MP 52)" in html, True, "row name")

print("wa_cams: all right" if not bad else f"wa_cams: {bad} wrong")
sys.exit(1 if bad else 0)
