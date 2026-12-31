#!/usr/bin/env python3
"""Every UDOT camera on /states/utah/cameras/ (Q48 step 4, OWNER D66; scripts/ut_cams.py, Reports.ut_cameras(),
allcams_html(kind='udot')): one row per enabled view on UDOT's image server; route = the first I-, US- or SR- number before
UDOT's '@', else city streets (last, no shield); UDOT's trailing city or county code dropped (after a comma always, also ', WB'
= Weber County; 'US-89/91' = two routes); place words in plain order ('Bangerter Hwy at 7000 S, NB'); milepost order with
cameras without one next to their nearest neighbour; 'near <city>' only within 25 km of a city we list and not when the shown
name says it; our pass cameras matched by route + milepost (UDOT renumbered its views), never when two list cameras share the
milepost; the key is only in the URL built at call time, never printed, and no redirect is followed; asked at most every 6
hours (a failed ask waits too), our copy kept up to 7 days; rows are plain links (no image loads with the page). Run it after
touching ut_cams.py, Reports.ut_cameras() or allcams_html()."""
import contextlib
import io
import json
import os
import sys
import tempfile
from pathlib import Path
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import build_site as b  # noqa: E402
import reports  # noqa: E402
import ut_cams  # noqa: E402

bad = 0


def check(got, want, what):
    global bad
    if got != want:
        bad += 1
        print(f"WRONG {what}: got {got!r}, want {want!r}")


U = "https://www.udottraffic.utah.gov/map/Cctv/"


def cam(i, loc, lat, lon, status="Enabled", url=None):
    return {"Id": i, "Roadway": "Unknown", "Direction": "Unknown", "Latitude": lat, "Longitude": lon, "Location": loc,
            "Views": [{"Id": i, "Status": status, "Url": url or f"{U}{i}", "Description": ""}]}


doc = [
    cam(1, "Little Cottonwood Rd / SR-210 WB @ Alta / MP 12.16, ALT", 40.59104, -111.63377),
    cam(2, "Little Cottonwood Rd / SR-210 EB @ Alta Bypass / MP 10.95, SL", 40.58493, -111.65407),
    cam(3, "Little Cottonwood Rd / SR-210 @ Wasatch Blvd, SL", 40.5717, -111.7964),
    cam(4, "I-80 WB @ Parleys Summit / MP 138.9, SL", 40.75389, -111.62432),
    cam(5, "I-80 EB @ Parleys Summit / MP 139.24, SU", 40.752869, -111.614788),
    cam(6, "I-80 EB @ 2400 E / MP 126.82, SLC (Tunnel)", 40.7286, -111.8205),
    cam(7, "I-15 SB @ Milepost 105.7, BV", 38.205, -112.64693),
    cam(8, "I-84 EB @ Mouth of Weber Cyn / MP 88.18, WB", 41.137, -111.906),
    cam(9, "Bangerter Hwy / SR-154 NB @ 7000 S, WJD", 40.6242, -111.97584),
    cam(10, "Main St / US-89/91 @ 100 S, LGN", 41.7298, -111.8347),
    cam(11, "I-70 RWIS WB @ Ghost Rocks / MP 123.11, EM", 38.862, -110.814),
    cam(12, "US-89/91 RWIS SB @ Milepost 19.9, WVL", 41.63, -111.89),
    cam(13, "I-15 NB Ramps @ 1600 S,SPV / 2700 N,SPF", 40.137, -111.63),
    cam(14, "100 S @ Flood St / 400 E, STG", 37.10654, -113.57482),
    cam(15, "Orem Blvd @ 400 S, ORM", 40.29, -111.70),
    cam(16, "I-80 EB @ 1300 E / MP 125, SLC", 40.73, -111.85, status="Disabled"),  # disabled view: left out
    cam(17, "I-80 @ somewhere", 40.7, -111.9, url="https://example.com/x.jpg"),       # not UDOT's server: left out
    cam(18, "I-80 WB @ Parleys Summit / MP 138.9, SL", 40.75389, -111.62432, url=f"{U}4"),  # same image twice: once
    cam(19, "US-6 @ Far away / MP 1", 10.0, 10.0),
]
rows = ut_cams.slim(doc)
check(len(rows), 16, "enabled UDOT views only, one row per image")
check(any("example.com" in r["i"] for r in rows), False, "no other server")
check([r["r"] for r in rows[:13]], ["SR 210", "SR 210", "SR 210", "I-80", "I-80", "I-80", "I-15", "I-84", "SR 154", "US 91", "I-70",
                                    "US 91", "I-15"], "routes ('US-89/91' = US 91: its mileposts are US 91's)")
check((rows[13]["r"], rows[14]["r"]), (ut_cams.LOCAL, ut_cams.LOCAL), "city streets")
check(rows[-1]["lat"], None, "a position outside Utah is dropped")
check([r["mp"] for r in rows[:8]], [12.16, 10.95, None, 138.9, 139.24, 126.82, 105.7, 88.18], "mileposts")

P = ut_cams.place
check(P("Little Cottonwood Rd / SR-210 WB @ Alta / MP 12.16, ALT", "SR 210"), "Little Cottonwood Rd at Alta, WB (MP 12.16)", "road name, place, way, MP")
check(P("I-80 WB @ 1900 W / MP 117.47, SLC", "I-80"), "1900 W, WB (MP 117.47)", "interstate row")
check(P("I-15 SB @ Milepost 105.7, BV", "I-15"), "Milepost 105.7, SB", "milepost only")
check(P("I-84 EB @ Mouth of Weber Cyn / MP 88.18, WB", "I-84"), "Mouth of Weber Cyn, EB (MP 88.18)", "', WB' after a comma is Weber County")
check(P("I-80 EB @ 2400 E / MP 126.82, SLC (Tunnel)", "I-80"), "2400 E, EB, tunnel (MP 126.82)", "note after the code kept")
check(P("Bangerter Hwy / SR-154 NB @ 7000 S, WJD", "SR 154"), "Bangerter Hwy at 7000 S, NB", "street name first")
check(P("Main St / US-89/91 @ 100 S, LGN", "US 91"), "Main St / US-89 at 100 S", "two routes on one road")
check(P("I-70 RWIS WB @ Ghost Rocks / MP 123.11, EM", "I-70"), "Ghost Rocks weather station, WB (MP 123.11)", "RWIS spelled out")
check(P("US-89/91 RWIS SB @ Milepost 19.9, WVL", "US 91"), "US-89, weather station at milepost 19.9, SB", "weather station at a milepost")
check(P("I-15 NB Ramps @ 1600 S,SPV / 2700 N,SPF", "I-15"), "1600 S / 2700 N, NB ramps", "codes inside the name, ramps")
check(P("I-215 S EB @ 1900 E / MP 7.98, CWH", "I-215"), "1900 E, EB (MP 7.98)", "belt letter")
check(P("Main St / SR 102 @ I-84 SB Ramp TRE", "SR 102"), "Main St at I-84 SB Ramp", "code without a comma")
check(P("100 S @ Flood St / 400 E, STG", ut_cams.LOCAL), "100 S at Flood St / 400 E", "city street")
check(ut_cams.route_name("Traverse Mtn Blvd @ Fox Canyon Rd, LHI"), ut_cams.LOCAL, "no route: city streets")
check(ut_cams.route_name("1000 W / SR-252 @ 200 N / SR-30, LGN"), "SR 252", "a route after '@' is the cross street")
check(ut_cams.mp_of("SR-224 @ Ute Blvd, SU"), None, "no milepost")
check(ut_cams.where({"n": "I-15 SB @ 11000 S / MP 293, SJO", "r": "I-15", "lat": 40.55, "lon": -111.897}), "near South Jordan", "near a city")
check(ut_cams.where({"n": "Orem Blvd @ 400 S, ORM", "r": ut_cams.LOCAL, "lat": 40.29, "lon": -111.70}), "", "city already in the shown name")
check(ut_cams.where({"n": "3500 W / SR-108 @ 5600 S, ROY", "r": "SR 108", "lat": 41.16, "lon": -112.03}), "near Roy",
      "the dropped code does not hide the city")
check(ut_cams.where({"n": "x", "r": "I-70", "lat": 38.86, "lon": -110.81}), "", "no city within 20 km")
check(ut_cams.where({"n": "Little Cottonwood Rd / SR-210 WB @ Alta / MP 12.16, ALT", "r": "SR 210", "lat": 40.591, "lon": -111.634}), "",
      "no 'near Park City' over the ridge from a canyon camera")
check(ut_cams.where({"n": "I-80 / Parleys Canyon EB @ Milepost 131.42, SL", "r": "I-80", "lat": 40.72, "lon": -111.77}), "",
      "'Canyon' in the name: no city")
check(ut_cams.read(json.dumps(doc).encode()), None, "a short answer is a broken one")
check(ut_cams.read(b'{"error": "bad key"}'), None, "an error object is no list")

groups = ut_cams.by_route(rows)
check([g[0] for g in groups], ["I-15", "I-70", "I-80", "I-84", "US 6", "US 91", "SR 154", "SR 210", ut_cams.LOCAL], "route order")
sr210 = next(g for g in groups if g[0] == "SR 210")
check((sr210[1], [c["mp"] for c in sr210[2]]), ("west to east", [None, 10.95, 12.16]),
      "SR 210 in milepost order; the camera without one sits by its nearest neighbour (canyon mouth)")
i80 = next(g for g in groups if g[0] == "I-80")
check([c["mp"] for c in i80[2]], [126.82, 138.9, 139.24], "I-80 milepost order")

# a route where most cameras have no milepost runs by position; ties beside one milepost camera run along the road, not by name
st = [{"n": f"Redwood Rd / SR-68 @ {nm}", "r": "SR 68", "mp": None, "lat": la, "lon": -111.94, "i": f"{U}r{k}"}
      for k, (nm, la) in enumerate((("A 10400 S", 40.55), ("Z 1000 N", 40.78), ("M 1100 N", 40.85), ("B 5400 S", 40.65)))]
g68 = ut_cams.by_route(st)[0]
check([c["lat"] for c in g68[2]], [40.85, 40.78, 40.65, 40.55], "no mileposts: along the road (north to south), not by name")
ties = [dict(c, r="I-15") for c in st] + [{"n": "I-15 @ MP 300", "r": "I-15", "mp": 300.0, "lat": 40.50, "lon": -111.94, "i": f"{U}m1"},
                                         {"n": "I-15 @ MP 330", "r": "I-15", "mp": 330.0, "lat": 40.90, "lon": -111.94, "i": f"{U}m2"},
                                         {"n": "I-15 @ MP 310", "r": "I-15", "mp": 310.0, "lat": 40.60, "lon": -111.94, "i": f"{U}m3"},
                                         {"n": "I-15 @ MP 320", "r": "I-15", "mp": 320.0, "lat": 40.75, "lon": -111.94, "i": f"{U}m4"},
                                         {"n": "I-15 @ MP 325", "r": "I-15", "mp": 325.0, "lat": 40.82, "lon": -111.94, "i": f"{U}m5"},
                                         {"n": "I-15 @ MP 305", "r": "I-15", "mp": 305.0, "lat": 40.56, "lon": -111.94, "i": f"{U}m6"},
                                         {"n": "I-15 @ MP 315", "r": "I-15", "mp": 315.0, "lat": 40.70, "lon": -111.94, "i": f"{U}m7"},
                                         {"n": "I-15 @ MP 302", "r": "I-15", "mp": 302.0, "lat": 40.53, "lon": -111.94, "i": f"{U}m8"}]
g15 = ut_cams.by_route(ties)[0][2]
check([round(c["lat"], 2) for c in g15], sorted(round(c["lat"], 2) for c in g15), "milepost order with ties along the road (south to north)")

# our pass cameras are named on a list row by exact image URL only (the route + milepost guess was dropped 12-30)
src = (Path(__file__).resolve().parent.parent / "scripts" / "build_site.py").read_text()
check("ut_cams.alias" in src or hasattr(ut_cams, "alias"), False, "no route + milepost guess naming our page")
al = {f"{U}1": [("Little Cottonwood Canyon", "/passes/little-cottonwood-canyon/")]}  # Alta at its new view number

# Reports.ut_cameras: key only in the URL, never printed; no redirect; 6-hour rule; copy kept 7 days
now = datetime(2026, 12, 30, 8, 0, tzinfo=timezone.utc)
big = rows * 70  # past MIN_ROWS (same rows; slim's dedupe is not under test here)


def rep(t):
    R = reports.Reports.__new__(reports.Reports)
    R.dir, R.fetched, R.mem, R.state, R.index, R.run_dir = d, t, {}, {}, {}, None
    return R


with tempfile.TemporaryDirectory() as d:
    R = rep(now)
    got = R.ut_cameras(fetch=lambda what: rows)
    check((got or {}).get("n"), 16, "first answer")
    R.save()
    asked = []
    got = rep(now + timedelta(hours=2)).ut_cameras(fetch=lambda what: (asked.append(what), None)[1])
    check((len(asked), (got or {}).get("n")), (0, 16), "copy within 6 hours, not asked again")
    R3 = rep(now + timedelta(hours=7))
    check((R3.ut_cameras(fetch=lambda what: None) or {}).get("n"), 16, "no answer after 6 h: our copy")
    R3.save()
    asked = []
    got = rep(now + timedelta(hours=8)).ut_cameras(fetch=lambda what: (asked.append(what), None)[1])
    check((len(asked), (got or {}).get("n")), (0, 16), "a failed ask waits 6 h too")
    check(rep(now + timedelta(days=8)).ut_cameras(fetch=lambda what: None), None, "copy older than 7 days dropped")
with tempfile.TemporaryDirectory() as d:
    R = rep(now)
    check(R.ut_cameras(fetch=lambda what: None), None, "no answer, no copy: nothing")
    R.save()
    asked = []
    check(rep(now + timedelta(hours=1)).ut_cameras(fetch=lambda what: (asked.append(what), rows)[1]), None, "no copy: still waits")
    check(len(asked), 0, "a failed first ask is not repeated within 6 h")
with tempfile.TemporaryDirectory() as d:  # no key and no copy: no call, nothing
    old = os.environ.pop("UDOT_KEY", None)
    calls = []
    real = reports._get
    reports._get = lambda *a, **k: (calls.append(a), (None, False))[1]
    try:
        check(rep(now).ut_cameras(), None, "no key: nothing")
        check(len(calls), 0, "no key: no call")
        os.environ["UDOT_KEY"] = "SECRET-k3y"
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rep(now).ut_cameras()
        check(len(calls), 1, "with a key: one call")
        url, _read, headers = calls[0]
        check(("key=SECRET-k3y" in url, bool(headers)), (True, True), "key in the URL; headers given, so no redirect is followed")
        check("SECRET" in out.getvalue(), False, "the key is never printed")
    finally:
        reports._get = real
        os.environ.pop("UDOT_KEY", None)
        if old is not None:
            os.environ["UDOT_KEY"] = old

# allcams_html(kind='udot'): links only, UDOT's name, our page named, shields only on routes, city streets last
copy = ut_cams.merge(rows, None, now)
find, html, n = b.allcams_html(copy, al, now, ZoneInfo("America/Denver"),
                               our_pages=[("Little Cottonwood Canyon", "/passes/little-cottonwood-canyon/")], kind="udot")
check(n, 16, "count")
check("<img" in html or "<img" in find, False, "no image loads with the page")
check(("Caltrans" in html + find, "WSDOT" in html + find, "ODOT" in html + find), (False, False, False), "no other agency's words")
check("Every UDOT camera, by highway" in html, True, "heading")
check("Newest image from UDOT, loaded when you tapped" in find, True, "tap credit names UDOT")
check('href="/passes/little-cottonwood-canyon/"' in html, True, "our page named on Alta's new view number")
check("In milepost order, roughly west to east." in html, True, "milepost order note")
check(html.count('class="allcams__cam"'), 16, "one link per camera")
check(">City streets and other roads (2 cameras)<" in html, True, "city streets heading")
check(html.count('class="shield"'), 8, "shields only on the eight routes")
check("Little Cottonwood Rd at Alta, WB (MP 12.16)" in html, True, "row name")
_, html_old, _ = b.allcams_html(copy, {f"{U}178136": al[f"{U}1"]}, now, ZoneInfo("America/Denver"), kind="udot")
check('href="/passes/little-cottonwood-canyon/"' in html_old, False, "an old view number not on the list names no row (no milepost guess)")
check(", SLC" in html or ", ALT" in html, False, "UDOT codes never shown")
check("ut:'sr'" in b.ALLCAMS_JS, True, "'ut 210' searches SR 210")
old = {"t": now.isoformat(), "cams": [{"n": "Main St / US-89/91 @ 100 S, LGN", "r": "US 89", "mp": 9.9, "lat": 41.73, "lon": -111.83, "i": f"{U}5"}]}
check([(c["r"], c["mp"]) for c in ut_cams.cameras(old)], [("US 91", None)], "a copy from an older build follows today's rules")
check(ut_cams.where({"n": "Deer Valley Dr / SR-224 @ Bonanza Dr, PKC", "r": "SR 224", "lat": 40.65, "lon": -111.50}), "near Park City",
      "Park City streets keep their city")
check(ut_cams.by_mp([{"mp": 1.0}, {"mp": None}, {"mp": None}]), False, "one milepost in three: position order")
check("querySelector('.allcams__ours')" in b.ALLCAMS_JS and "o.querySelectorAll('a')" in b.ALLCAMS_JS, True, "our page name is searchable (link text only)")
check("querySelector('.allcams__ours')}).concat(" in b.ALLCAMS_JS, True, "search lists the cameras we copy first")

# Q48 P3 (12-30 review): UDOT shorthand in words, milepost-first places, own-route ramps, 'Washington, UT'
P = ut_cams.place
check(P("I-15 NB @ MP 338.28 / 5600 S, ROY", "I-15"), "5600 S, NB (MP 338.28)", "milepost written first")
check(ut_cams.mp_of("I-15 NB @ MP 338.28 / 5600 S, ROY"), None, "milepost written first: shown, not sorted by (UDOT's 338.28 is south of 5800 S's 338.50)")
check(P("5600 S / SR-97 @ MP 3.59 / 3100 W, ROY", "SR 97"), "5600 S at 3100 W (MP 3.59)", "milepost first after a road name")
check(P("Bangerter Hwy / SR-154 / I-15 On-ramp NB @ 7000 S", "SR 154"), "Bangerter Hwy / I-15 on-ramp at 7000 S, NB", "another route's ramp keeps its word")
check(P("Main St / I-15 Off-ramp NB @ 100 S / MP 5", "I-15"), "Main St / I-15 off-ramp at 100 S, NB (MP 5)", "own ramp beside a road name kept")
check(P("I-15 NB @ North of POE / MP 1.17, STG", "I-15"), "North of the port of entry, NB (MP 1.17)", "POE after 'of'")
check(P("I-80 EB @ Echo POE / MP 180.7, SU", "I-80"), "Echo port of entry, EB (MP 180.7)", "POE after a name")
check(P("I-15 RWIS NB @ Willard/Perry POE / MP 358.88, PRY", "I-15"), "Willard/Perry port of entry weather station, NB (MP 358.88)", "POE + RWIS")
check(P("I-15 Off-ramp NB @ 10600 S / SR-151 / MP 293.62, SND", "I-15"), "Off-ramp at 10600 S / SR-151, NB (MP 293.62)", "own-route off-ramp")
check(P("I-215 N Off-ramp WB @ Redwood Rd / SR-68 / MP 27.44, NSL", "I-215"), "Off-ramp at Redwood Rd / SR-68, WB (MP 27.44)", "I-215 N off-ramp")
check(P("I-80 / Parleys Canyon WB @ Lambs Canyon Rd Off-ramp / MP 136.45, SL", "I-80"), "Parleys Canyon at Lambs Canyon Rd off-ramp, WB (MP 136.45)", "off-ramp mid-name")
check(P("7200 S / SR-48 @ I-15 Off-ramp SB, MDV", "SR 48"), "7200 S at I-15 off-ramp SB", "another route's off-ramp keeps its route")
check(P("I-15 NB Ramps @ 1600 S,SPV / 2700 N,SPF", "I-15"), "1600 S / 2700 N, NB ramps", "'Ramps' unchanged")
check(P("Portable RWIS 4", ut_cams.LOCAL), "Portable weather station 4", "portable RWIS in words")
check(ut_cams.where({"n": "I-15 NB @ Green Spring Dr / MP 10, WAS", "r": "I-15", "lat": 37.135, "lon": -113.52}), "near Washington, UT",
      "Washington the Utah city, not the state")

print("ut_cams: all right" if not bad else f"ut_cams: {bad} wrong")
sys.exit(1 if bad else 0)
