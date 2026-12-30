#!/usr/bin/env python3
"""Every ODOT Ohio camera on /states/ohio/cameras/ (Q48 step 2, OWNER D66; scripts/oh_cams.py, Reports.oh_cameras(),
allcams_html(kind='ohgo')): ODOT's own image server only, one row per image; names lose their camera numbers and the row's own
route; 'near <city>' only within 25 km of a city we list; our copy kept up to 7 days, asked for at most every 6 hours, the key
only in a header; rows are plain links (no image loads with the page). Run it after touching oh_cams.py or allcams_html()."""
import json
import os
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import build_site as b  # noqa: E402
import oh_cams  # noqa: E402
import reports  # noqa: E402

bad = 0


def check(got, want, what):
    global bad
    if got != want:
        bad += 1
        print(f"WRONG {what}: got {got!r}, want {want!r}")


IMG = "https://itscameras.dot.state.oh.us{p}/images/{n}.jpg"


def site(loc, lat, lon, img):
    return {"id": "1", "latitude": lat, "longitude": lon, "location": loc, "description": loc,
            "cameraViews": [{"direction": "View", "smallUrl": img, "largeUrl": img, "mainRoute": loc}]}


doc = {"results": [
    site("I-270 at SR-315, 2081", 40.1125, -83.0357, IMG.format(p="", n="CMH/CMH081")),
    site("US-33 at W of Avery Rd, 2134", 40.098986, -83.160191, IMG.format(p=":443", n="CMH/2134")),
    site("SR-2 at S Lightner Rd, 5060", 41.50557, -82.84921, IMG.format(p=":443", n="toledo/SR2-EB-WestSign")),
    site("Colerain Ave at Springdale Rd, 4389", 39.2482, -84.59682, IMG.format(p=":443", n="artimis/Colerain")),
    site("I-70 at US-68, 1071", 39.93, -83.86, IMG.format(p="", n="dayton/CCTV1071")),
    site("I-70 at Ohio/Indiana Line", 39.8284, -84.8004, IMG.format(p="", n="dayton/I-70_at_OHio-Indiana_Line")),
    site("I-70 at SR-315 duplicate image", 40.1, -83.0, IMG.format(p="", n="CMH/CMH081")),  # same image: one row
    site("Elsewhere", 40.0, -83.0, "https://example.com/x.jpg"),                           # not ODOT's server
    site("I-77 far from Ohio", 10.0, 10.0, IMG.format(p="", n="x/far")),                    # position dropped, row kept
]}
rows = oh_cams.slim(doc)
check(len(rows), 7, "one row per ODOT image")
check([r["r"] for r in rows], ["I-270", "US 33", "SR 2", oh_cams.LOCAL, "I-70", "I-70", "I-77"], "routes")
check(rows[0]["n"], "I-270 at SR-315", "camera number cut")
check(rows[-1]["lat"], None, "a position outside Ohio is dropped")
check(oh_cams.place("I-270 at SR-315", "I-270"), "At SR-315", "own route cut")
check(oh_cams.place("US-33 at W of Avery Rd", "US 33"), "West of Avery Rd", "W of spelled out")
check(oh_cams.place("I-70 WB Licking county rest area", "I-70"), "WB Licking county rest area", "rest area")
check(oh_cams.place("Colerain Ave at Springdale Rd", oh_cams.LOCAL), "Colerain Ave at Springdale Rd", "street kept")
check(oh_cams.place("I-71 at I-275", "I-71"), "At I-275", "cross route says at")
check(oh_cams.route_name("IR-71 at Brook Park"), "I-71", "IR-71")
check(oh_cams.place(oh_cams._clean("US-22/3 at Union Cemetery Rd"), "US 22"), "US-22/3 at Union Cemetery Rd", "two routes kept whole")
check(oh_cams._clean("US-250 at Strub Rd, D03-010"), "US-250 at Strub Rd", "district code cut")
check(oh_cams._clean("I-75 at W Riverview Ave, 1028.5"), "I-75 at W Riverview Ave", "number cut")
check(oh_cams._clean("I-270 at S Hamilton Rd, MM 44.8"), "I-270 at S Hamilton Rd, MM 44.8", "milepost kept")
check(oh_cams.where(rows[0]), "near Worthington, Columbus area", "a suburb on our list names its big city too")
check(oh_cams.where({"lat": 39.9599, "lon": -82.9640}), "near Columbus", "within 8 km of Columbus: the big city, not Bexley")
check(oh_cams.where({"lat": 39.3010, "lon": -84.3110}), "near Loveland, Cincinnati area", "I-71 near Mason/Loveland: not 'near Lebanon'")
check(oh_cams.where({"lat": 39.35, "lon": -84.30}), "near Mason, Cincinnati area", "Mason")
check(oh_cams.where({"lat": 41.37, "lon": -82.11}), "near Elyria, Cleveland area", "Elyria (Lorain County): Cleveland's metro")
check(oh_cams.where({"lat": 41.45, "lon": -82.18}), "near Lorain, Cleveland area", "Lorain")
check(oh_cams.where({"lat": 41.67, "lon": -81.34}), "near Mentor, Cleveland area", "Mentor (Lake County)")
check(oh_cams.where({"lat": 39.40, "lon": -84.56}), "near Hamilton, Cincinnati area", "Hamilton (Butler County)")
check(oh_cams.where({"lat": 39.52, "lon": -84.40}), "near Middletown, Cincinnati area", "Middletown")
check(oh_cams.where({"lat": 39.44, "lon": -84.21}), "near Lebanon, Cincinnati area", "Lebanon (Warren County)")
check(oh_cams.where({"lat": 41.22, "lon": -82.11}), "near Elyria", "17 km from Elyria: no area (may be another county)")
check(oh_cams.where({"lat": 40.80, "lon": -81.94}), "near Wooster", "Wooster (Wayne County): not in a metro, no area")
check(all(m in oh_cams.CORE and c in oh_cams.CITY and c not in oh_cams.AREA for c, m in oh_cams.METRO.items()), True,
      "every METRO city is on CITIES and its area a core")
check(oh_cams.where({"lat": 39.913, "lon": -83.914}), "near Springfield", "Enon (Clark County): no Fairborn/Dayton area past 10 km")
check(oh_cams.where({"n": "(Franklin County) Rohr Rd", "lat": None, "lon": None}), "Franklin County camera", "county tag, no position")
check(oh_cams.where({"n": "(City of Columbus) Polaris Pkwy at Orion Pl", "lat": 40.145, "lon": -82.98}), "City of Columbus camera",
      "ODOT's city tag says where; no 'near' guess beside it")
check(oh_cams.where({"n": "(Franklin County) Alum Creek Dr at Rohr Rd", "lat": 39.96, "lon": -83.0}), "Franklin County camera, near Columbus",
      "county tag + near")
check(oh_cams.where({"n": "(City of Cincinnati) 3rd St", "lat": None, "lon": None}), "City of Cincinnati camera", "tag without a position")
check(oh_cams.place("(City of Columbus) 4th St at Long St", oh_cams.LOCAL), "4th St at Long St", "owner tag out of the name")
check(oh_cams.route_name("(City of Columbus) US-23 / High St at Lazelle Rd"), oh_cams.LOCAL, "tagged rows stay with other streets")
check(oh_cams.place("I-70 @ MM 210.5 Belmont EB Rest Area", "I-70"), "At MM 210.5 Belmont EB Rest Area", "'@' said as 'At'")
check(oh_cams._clean("I-70 at MM 156, Looking West, D05-027.1"), "I-70 at MM 156, Looking West", "district code with a decimal cut")
check(len({nm for nm, *_ in oh_cams.CITIES + oh_cams.SUBURBS}), len(oh_cams.CITIES) + len(oh_cams.SUBURBS), "no name twice")
check(all(m in oh_cams.CORE for m in oh_cams.AREA.values()), True, "every area is a city on our list")
check(oh_cams.where({"lat": 41.4993, "lon": -81.6944}), "near Cleveland", "near Cleveland")
check(oh_cams.where({"lat": 39.8284, "lon": -84.8004}), "near Eaton", "Ohio/Indiana line: county seat")
check(oh_cams.where({"lat": 41.0, "lon": -80.0}), "", "no city within 30 km")
check(oh_cams.read(json.dumps(doc).encode()), None, "a short answer is a broken one")
check(oh_cams.slim({"results": [site("I-70 at MM 88", 40.0, -82.9, "https://itscameras.dot.state.oh.us/images/CMH/I-70 at MM 88.jpg")]})[0]["i"],
      "https://itscameras.dot.state.oh.us/images/CMH/I-70%20at%20MM%2088.jpg", "space in an image address")
t0 = datetime(2026, 12, 30, tzinfo=timezone.utc)
old = oh_cams.merge(rows, None, t0)
check(oh_cams.merge(None, old, t0 + timedelta(hours=7), tried=True)["asked"], (t0 + timedelta(hours=7)).isoformat(), "failed call: wait 6 h again")
check(oh_cams.where({"lat": None, "lon": None}), "", "no position, no city")
groups = oh_cams.by_route(rows)
check([g[0] for g in groups], ["I-70", "I-77", "I-270", "US 33", "SR 2", oh_cams.LOCAL], "route order")
i70 = next(g for g in groups if g[0] == "I-70")
check(i70[1], "west to east", "I-70 way")
check([c["n"] for c in i70[2]], ["I-70 at Ohio/Indiana Line", "I-70 at US-68"], "I-70 west to east")

# Reports.oh_cameras: key in header only, 6-hour rule, copy kept 7 days, nothing without a copy or key
now = datetime(2026, 12, 30, 5, 0, tzinfo=timezone.utc)
with tempfile.TemporaryDirectory() as d:
    asked = []
    R = reports.Reports.__new__(reports.Reports)
    R.dir, R.fetched, R.mem, R.state, R.index, R.run_dir = d, now, {}, {}, {}, None
    got = R.oh_cameras(fetch=lambda url: (asked.append(url), rows)[1])
    check((got or {}).get("n"), 7, "first answer")
    check("APIKEY" in asked[0] or "key" in asked[0].lower(), False, "no key in the URL")
    R.save()
    R2 = reports.Reports.__new__(reports.Reports)
    R2.dir, R2.fetched, R2.mem, R2.state, R2.index, R2.run_dir = d, now + timedelta(hours=2), {}, {}, {}, None
    asked2 = []
    got = R2.oh_cameras(fetch=lambda url: (asked2.append(url), None)[1])
    check((len(asked2), (got or {}).get("n")), (0, 7), "copy within 6 hours, not asked again")
    R3 = reports.Reports.__new__(reports.Reports)
    R3.dir, R3.fetched, R3.mem, R3.state, R3.index, R3.run_dir = d, now + timedelta(hours=7), {}, {}, {}, None
    got = R3.oh_cameras(fetch=lambda url: None)
    check((got or {}).get("n"), 7, "no answer after 6 h: our copy")
    R4 = reports.Reports.__new__(reports.Reports)
    R4.dir, R4.fetched, R4.mem, R4.state, R4.index, R4.run_dir = d, now + timedelta(days=8), {}, {}, {}, None
    got = R4.oh_cameras(fetch=lambda url: None)
    check(got, None, "copy older than 7 days dropped")

# allcams_html(kind='ohgo'): rows are links, no <img>, ODOT named, 'near' note, other roads fold without a shield
copy = oh_cams.merge(rows, None, now)
ours = {IMG.format(p="", n="dayton/CCTV1071"): [("I-70 Ohio roads", "/roads/i-70-ohio/")]}
find, html, n = b.allcams_html(copy, ours, now, ZoneInfo("America/New_York"), our_pages=[("I-70 Ohio roads", "/roads/i-70-ohio/")],
                               kind="ohgo")
check(n, 7, "count")
check("<img" in html or "<img" in find, False, "no image loads with the page")
check("Caltrans" in html + find, False, "no Caltrans words on the Ohio list")
check("Every ODOT camera, by highway" in html, True, "heading")
check('data-agency="ODOT"' in find, True, "agency for the tap credit")
check("Newest image from ODOT" in find, True, "tap credit names ODOT")
check('href="/roads/i-70-ohio/"' in html, True, "our page named on a copied camera")
check("near Worthington, Columbus area" in html, True, "near city shown")
check(html.count('class="allcams__cam"'), 7, "one link per camera")
check(f'id="all-{"other-roads-and-streets"}"' in html, True, "other roads fold")
check("APIKEY" in html + find, False, "no key in the page")
# Caltrans page words unchanged
ca = {"d": {"3": {"t": now.isoformat(), "cams": [{"n": "Hwy 80 at Kingvale", "p": "Truckee", "c": "Nevada", "r": "I-80", "lat": 39.3, "lon": -120.4,
                                               "i": "https://cwwp2.dot.ca.gov/data/d3/cctv/image/k/k.jpg"}]}}, "n": 1}
f2, h2, n2 = b.allcams_html(ca, {}, now, ZoneInfo("America/Los_Angeles"))
check(("Every Caltrans camera in service, by highway" in h2, 'placeholder="405, Sacramento, Kern"' in f2, "highway, town or county" in f2), (True, True, True),
      "Caltrans page words")

print("oh_cams: all right" if not bad else f"oh_cams: {bad} wrong")
sys.exit(1 if bad else 0)
