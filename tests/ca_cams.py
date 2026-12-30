#!/usr/bin/env python3
"""Every Caltrans camera on /states/california/cameras/ (Q48 step 1, OWNER D66; scripts/ca_cams.py, Reports.ca_cameras(),
allcams_html()): in-service cameras only, Caltrans's own image server only; a district that does not answer keeps our copy up
to 7 days, never longer; the lists are asked for at most every 6 hours; names lose district codes; rows in order along the
road; each row is a plain link to the Caltrans image (no image loads with the page), cameras we copy link to our pages,
the search box is hidden without JS (no network). Run it after touching ca_cams.py, ca_cameras() or allcams_html()."""
import json
import os
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import build_site as b  # noqa: E402
import ca_cams  # noqa: E402
import reports  # noqa: E402

bad = 0


def check(got, want, what):
    global bad
    if got != want:
        bad += 1
        print(f"WRONG {what}: got {got!r}, want {want!r}")


def cam(name, route, lat, lon, img, on="true", place="Town", county="Kern"):
    return {"cctv": {"inService": on, "location": {"locationName": name, "nearbyPlace": place, "county": county, "route": route,
                                                     "latitude": str(lat), "longitude": str(lon)},
                     "imageData": {"static": {"currentImageURL": img}}}}


IMG = "https://cwwp2.dot.ca.gov/data/d{d}/cctv/image/{n}/{n}.jpg"
d3 = {"data": [cam("Hwy 80 at Kingvale", "I-80", 39.32, -120.43, IMG.format(d=3, n="kingvale")),
               cam("Hwy 80 at Colfax", "I-80", 39.10, -120.95, IMG.format(d=3, n="colfax")),
               cam("Out of service", "I-80", 39.2, -120.6, IMG.format(d=3, n="off"), on="false"),
               cam("Elsewhere", "I-80", 39.2, -120.6, "https://example.com/x.jpg"),
               cam("No route", "", 39.2, -120.6, IMG.format(d=3, n="noroute")),
               cam("SR-99 : (12) Elk Grove", "SR-99", 38.40, -121.37, IMG.format(d=3, n="elk")),
               cam("SR-99 : (13) Florin", "SR-99", 38.50, -121.40, IMG.format(d=3, n="florin"))]}
rows = ca_cams.slim(d3)
check(len(rows), 4, "in service, Caltrans image, known route only")
check({r["r"] for r in rows}, {"I-80", "SR 99"}, "route names as the site writes them")

# names
check(ca_cams.place("TV176 -- I-80 : AT LEISURE TOWN RD", "I-80"), "At Leisure Town Rd", "D4 code, route, capitals")
check(ca_cams.place("TVA69 -- I-880 : Industrial Pkwy", "I-880"), "Industrial Pkwy", "D4 letter code")
check(ca_cams.place("I-5 : (17) South of I-10", "I-5"), "South of I-10", "D7 route and number")
check(ca_cams.place("(C002) SR-163 : Just South Of I-8", "SR 163"), "Just South Of I-8", "D11 code")
check(ca_cams.place("137 - SB I-5 N/O Lathrop Rd", "I-5"), "SB I-5 N/O Lathrop Rd", "D10 number only")
check(ca_cams.place("US-395 : SR-108 Sonora Junction", "US 395"), "SR-108 Sonora Junction", "other route in the name kept")
check(ca_cams.place("I-110 : Avenue 26", "I-5"), "I-110 : Avenue 26", "a different route prefix stays")
check(ca_cams.place("SR70-US395", "SR 70"), "SR70-US395", "no capitals touched in codes")
check(ca_cams.place("Abrams Lake NB", "I-5"), "Abrams Lake NB", "plain names as written")
check(ca_cams.place("(C072) I-15 : I-805", "I-15"), "At I-805", "a name that is only a cross route")
check(ca_cams.read(b'{"data": [1, {"cctv": 2}]}'), None, "odd rows: an answer with nothing usable")
check(ca_cams.read(b'not json'), None, "not JSON: an answer with nothing usable")

# order along the road
groups = ca_cams.by_route(ca_cams.cameras({"d": {"3": {"t": "2026-12-30T00:00:00+00:00", "cams": rows}}}))
check([g[0] for g in groups], ["I-80", "SR 99"], "interstates before state routes")
check((groups[0][1], [c["n"] for c in groups[0][2]]), ("west to east", ["Hwy 80 at Colfax", "Hwy 80 at Kingvale"]), "I-80 west to east")
check((groups[1][1], [c["n"] for c in groups[1][2]]), ("north to south", ["SR-99 : (13) Florin", "SR-99 : (12) Elk Grove"]), "SR 99 north to south")
check(sorted(["SR 4", "US 101", "I-405", "I-5", "SR 1"], key=ca_cams.route_key), ["I-5", "I-405", "US 101", "SR 1", "SR 4"], "route order")

# a diagonal road (I-405 in Los Angeles runs north-west to south-east) keeps its order
diag = [{"n": n, "r": "I-405", "lat": la, "lon": lo, "i": n, "p": "", "c": ""} for n, la, lo in
        [("Sherman Oaks", 34.155, -118.47), ("Bel Air", 34.08, -118.47), ("Van Nuys", 34.20, -118.47), ("LAX", 33.95, -118.37),
         ("Long Beach", 33.82, -118.15), ("Culver", 34.00, -118.40)]]
check([c["n"] for c in ca_cams.by_route(diag)[0][2]], ["Van Nuys", "Sherman Oaks", "Bel Air", "Culver", "LAX", "Long Beach"], "I-405 north end first")

# merge: a silent district keeps our copy up to KEEP_MAX, never longer
now = datetime(2026, 12, 30, 2, 0, tzinfo=timezone.utc)
old = {"d": {"3": {"t": (now - timedelta(days=2)).isoformat(), "cams": rows},
             "7": {"t": (now - timedelta(days=8)).isoformat(), "cams": rows[:1]}}}
m = ca_cams.merge({4: rows[:2]}, old, now)
check(sorted(m["d"]), ["3", "4"], "district 4 new, 3 kept (2 days), 7 dropped (8 days)")
check(m["n"], 6, "count of kept rows")
check(m["d"]["4"]["t"], now.isoformat(), "new district carries this run's time")
check(ca_cams.oldest(m), now - timedelta(days=2), "oldest list time")

# Reports.ca_cameras(): our copy is used while younger than EVERY; then asked again
with tempfile.TemporaryDirectory() as tmp:
    asked = []

    def fake(url):
        asked.append(url)
        return (rows if "/d3/" in url else None), True

    with open(os.path.join(tmp, ca_cams.NAME), "w") as f:
        json.dump({"d": {"3": {"t": (now - timedelta(hours=2)).isoformat(), "cams": rows}}, "n": 4}, f)
    r = reports.Reports(None, now, folder=tmp)
    got = r.ca_cameras(fetch=fake)
    check((len(asked), got["n"]), (0, 4), "a 2-hour-old copy: nothing asked")
    r = reports.Reports(None, now - timedelta(hours=3), folder=tmp)  # run time before the copy's time (build after collect)
    check((r.ca_cameras(fetch=fake)["n"], len(asked)), (4, 0), "a copy newer than the run time counts")
    with open(os.path.join(tmp, ca_cams.NAME), "w") as f:
        json.dump({"d": {"3": {"t": (now - timedelta(hours=7)).isoformat(), "cams": rows}}, "n": 4}, f)
    r = reports.Reports(None, now, folder=tmp)
    got = r.ca_cameras(fetch=fake)
    check(len(asked), 12, "a 7-hour-old copy: all 12 districts asked")
    check((got["d"]["3"]["t"], r.state[ca_cams.NAME][1]), (now.isoformat(), "new"), "district 3 answered: new")
    r.run_dir = tmp + "/none"
    r.save()
    with open(os.path.join(tmp, ca_cams.NAME)) as f:
        check(json.load(f)["n"], 4, "saved for the next run")
    # one district answering with nothing usable for days must not bring all 12 lists every 15 minutes (review 2026-12-30)
    asked.clear()
    r = reports.Reports(None, now + timedelta(minutes=15), folder=tmp)
    r.ca_cameras(fetch=fake)
    check(len(asked), 0, "Caltrans answered 15 minutes ago: nothing asked, though 11 districts gave nothing")
    asked.clear()
    r = reports.Reports(None, now + timedelta(hours=7), folder=tmp)
    got = r.ca_cameras(fetch=lambda url: (asked.append(url), (None, False))[1])
    check((len(asked), got["n"], r.state[ca_cams.NAME][1]), (2, 4, "copy"), "Caltrans silent: 2 asks, our copy")

# the page section
copy = {"d": {"3": {"t": now.isoformat(), "cams": rows}}, "n": 4}
ours = {IMG.format(d=3, n="kingvale"): [("Donner Pass", "/passes/donner-pass/")]}
find, html, n = b.allcams_html(copy, ours, now, ZoneInfo("America/Los_Angeles"))
check(n, 4, "cameras counted")
f2 = b.allcams_html(copy, ours, now, ZoneInfo("America/Los_Angeles"), our_pages=[("Donner Pass", "/passes/donner-pass/")])[0]
check('<ul hidden id="allcams-pages"><li><a href="/passes/donner-pass/">Donner Pass</a></li></ul>' in f2, True, "our pages searchable")
check("allcams-pages" in find, False, "no page list when none given")
check(find.startswith('<div class="allcams__find" hidden '), True, "search box hidden without JS")
check("Find any of the 4 Caltrans cameras" in find and 'id="allcams-res"' in find, True, "search box with its result list")
check("aria-expanded" in html.split("<script")[0], False, "no 'collapsed' on plain links without JS")
check(html.count('class="allcams__cam"'), 4, "one row per camera")
check(f'href="{IMG.format(d=3, n="colfax")}"' in html, True, "row links the Caltrans image")
check("<img" in html.split("<script")[0], False, "no image loads with the page")
check('Copied every 15 minutes on <a href="/passes/donner-pass/">Donner Pass</a>' in html, True, "our camera links our page")
check(html.count("Copied every 15 minutes"), 1, "only our camera says so")
check('id="all-i-80"' in html and 'id="all-sr-99"' in html, True, "one fold per highway")
check(">Florin</a>" in html, True, "row name without the route and number")
check("Interstates (2 cameras)" in html and "State routes (2 cameras)" in html, True, "kind headings with counts")
check("Dec 29, 6:00 PM PST" in html, True, "list time in Pacific time")
check(b.allcams_html({"d": {}, "n": 0}, {}, now, ZoneInfo("America/Los_Angeles")), ("", "", 0), "no list: nothing")
check(b.allcams_html(None, {}, now, ZoneInfo("America/Los_Angeles")), ("", "", 0), "no copy: nothing")
check("Roughly west to east." in html and "Roughly north to south." in html, True, "order note per highway")

print("ca_cams:", "all right" if not bad else f"{bad} wrong")
sys.exit(1 if bad else 0)
