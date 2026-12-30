#!/usr/bin/env python3
"""Every Caltrans camera on /states/california/cameras/ (Q48 step 1, OWNER D66; scripts/ca_cams.py, Reports.ca_cameras(),
allcams_html()): in-service cameras only, Caltrans's own image server only; a district that does not answer keeps our copy up
to 7 days, never longer; the lists are asked for at most every 6 hours; names lose district codes; rows in order along the
road; each row is a plain link to the Caltrans image (no image loads with the page), cameras we copy link to our pages,
the search box is hidden without JS (no network). Run it after touching ca_cams.py, ca_cameras() or allcams_html()."""
import json
import os
import re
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
check(ca_cams.place("(C002) SR-163 : Just South Of I-8", "SR 163"), "Just south of I-8", "D11 code")
check(ca_cams.place("137 - SB I-5 N/O Lathrop Rd", "I-5"), "SB north of Lathrop Rd", "D10 number, own route, N/O")
check(ca_cams.place("US-395 : SR-108 Sonora Junction", "US 395"), "At SR-108 Sonora Junction", "other route in the name kept, 'at' it")
check(ca_cams.place("I-110 : Avenue 26", "I-5"), "I-110 : Avenue 26", "a different route prefix stays")
check(ca_cams.place("SR70-US395", "SR 70"), "SR70-US395", "no capitals touched in codes")
check(ca_cams.place("Abrams Lake NB", "I-5"), "Abrams Lake, NB", "plain names as written")
check(ca_cams.place("Hwy 80 at Kingvale", "I-80"), "At Kingvale", "District 3's own highway before 'at'")

# Caltrans shorthand in plain words (Q48 step 1b; every case seen on the live page 2026-12-30)
for raw, route, want in [
        ("At At Chadbourne Rd", "I-80", "At Chadbourne Rd"),
        ("At Atherton Ave", "US 101", "At Atherton Ave"),
        ("At Wof Barrett Av", "I-80", "West of Barrett Ave"),
        ("At Jwo Cutting Bl", "I-80", "Just west of Cutting Blvd"),
        ("Jeo Cummings Pkwy", "I-80", "Just east of Cummings Pkwy"),
        ("Nof Black Mountain Rd", "I-280", "North of Black Mountain Rd"),
        ("SO Colorado Blvd", "I-5", "South of Colorado Blvd"),
        ("Hwy 50 at Mayhew Rd WO 1", "US 50", "At Mayhew Rd WO 1"),
        ("0.7 mi w/o Yucaipa Blvd", "I-10", "0.7 mi west of Yucaipa Blvd"),
        ("I 10: (507) 0.2 mi W OF MALKI RD", "I-10", "0.2 mi west of Malki Rd"),
        ("I -10 : (564) Cherry Valley UC", "I-10", "Cherry Valley undercrossing"),
        ("SR-60 (490) e/o Perris Blvd.", "SR 60", "East of Perris Blvd."),
        ("N/O 15-210 Ic", "I-15", "North of 15-210 interchange"),
        ("E80 at American Canyon Rd OC", "I-80", "EB at American Canyon Rd overcrossing"),
        ("T251W -- SR-13 : E13 AT 7TH ST - Looking West", "SR 13", "EB at 7th St - Looking West"),
        ("FRE-5-AT Manning Ave", "I-5", "At Manning Ave"),
        ("FRE-5-SHIELDS Ave", "I-5", "Shields Ave"),
        ("KER-5-S/O Rte 46", "I-5", "South of Rte 46"),
        ("LAK 53: S of 20 JCT (Dome, Sign)", "SR 53", "South of 20 Jct (Dome, Sign)"),
        ("DN-101: 9th & L - Looking North", "US 101", "9th & L - Looking North"),
        ("Eureka / 4th & H - Looking North (CXXX)", "US 101", "Eureka / 4th & H - Looking North"),
        ("Q_St_Ofr_SAC5_NB_1", "I-5", "Q St off-ramp, NB 1"),
        ("Hwy 80 at Chiles_Rd_JEO_EB_1", "I-80", "Just east of Chiles Rd, EB 1"),
        ("Stockton_Bl_JEO_SAC50_WB", "US 50", "Just east of Stockton Blvd, WB"),
        ("Hwy 50 at Jefferson Blvd JWO EB3", "US 50", "Just west of Jefferson Blvd, EB3"),
        ("JCT80_YOL50_WB_1", "US 50", "Jct 80, WB 1"),
        ("Hwy 50 at Harbor_Blvd_Onr_YOL50_WB_1", "US 50", "At Harbor Blvd on-ramp, WB 1"),
        ("SB 5 Jso SR-78_T", "I-5", "SB just south of SR-78 Top"),
        ("SB 5 JSO Las Flores Dr B", "I-5", "SB just south of Las Flores Dr Bottom"),
        ("I- 5: SB at Carlsbad Village_B", "I-5", "SB at Carlsbad Village Bottom"),
        ("NB 15 : JNO Mesa Rock Rd_T", "I-15", "NB just north of Mesa Rock Rd Top"),
        ("I-125: NB JSO Jamacha Rd - T", "SR 125", "NB just south of Jamacha Rd Top"),
        ("(C 086 )I-15 : West Bernardo Drive", "I-15", "West Bernardo Drive"),
        ("NB 5 : SR-163", "I-5", "NB at SR-163"),
        ("EB 76 : I-15", "SR 76", "EB at I-15"),
        ("178 - NB 33 SR 132", "SR 33", "NB at SR 132"),
        ("(C242) I-905 : I-805", "SR 905", "At I-805"),
        ("I-905 : SR-11 1", "SR 905", "At SR-11 1"),
        ("Hwy 50 at Zinfandel Dr EO EB 2", "US 50", "East of Zinfandel Dr, EB 2"),
        ("Hwy 50 at Hazel Ave OC WO WB 1", "US 50", "West of Hazel Ave overcrossing, WB 1"),
        ("At Jwo Of Clawiter Rd", "SR 92", "Just west of Clawiter Rd"),
        ("Hwy 50 at Routier Rd JWO 1", "US 50", "Just west of Routier Rd, 1"),
        ("SR-55 (198) : RTE 22", "SR 55", "At Rte 22"),
        ("I-905 : SR-11 at La Media OFR", "SR 905", "SR-11 at La Media off-ramp"),
        ("SO GAGE AVE", "I-110", "South of Gage Ave"),
        ("I_405 : SO I-605", "I-405", "South of I-605"),
        ("SB 405 / WB 105 Connector", "I-405", "SB 405 / WB 105 Connector"),
        ("NB SR 99 South of Sultana Drive", "SR 99", "NB south of Sultana Drive"),
        ("WB SR 132 E/O I-580", "SR 132", "WB east of I-580"),
        ("EB SR-12 Jct SR-160 RWIS", "SR 12", "EB Jct SR-160 road weather station"),
        ("TV410 -- US-101 : AT JNO SFO IC", "US 101", "Just north of SFO interchange"),
        ("TVD14 -- I-80 : SFOBB METERING DOWNSTREAM", "I-80", "SFOBB Metering Downstream"),
        ("I-15 : (382) Next To CMS In Baker", "I-15", "Next To message sign In Baker"),
        ("Hwy 5 At Metro Air Pkwy 2", "I-5", "At Metro Air Pkwy 2")]:
    check(ca_cams.place(raw, route, 11 if re.search(r"[\W_][TB]$", raw) else None), want, f"plain words: {raw}")
# District 4's direction+route codes, its 'OR' on-ramps, District 1's postmiles (Q48 1b P3s; every case seen live 2026-12-30)
for raw, route, d, want in [
        ("TVB33 -- SR-17 : AT N17 AT JCT 35", "SR 17", 4, "NB at Jct 35"),
        ("TV415 -- US-101 : N101 JSO ANZA BLVD", "US 101", 4, "NB just south of Anza Blvd"),
        ("S101 just south of Jct-84", "US 101", 4, "SB just south of Jct-84"),
        ("N101 north of Rengstorff Ave", "US 101", 4, "NB north of Rengstorff Ave"),
        ("W24 just east of Jct 980", "SR 24", 4, "WB just east of Jct 980"),
        ("E12 Before County Line", "SR 12", 4, "Before County Line, EB"),
        ("E80 Manuel Campos Pkwy", "I-80", 4, "Manuel Campos Pkwy, EB"),
        ("E237 Lawrence Expwy OR", "SR 237", 4, "Lawrence Expwy on-ramp, EB"),
        ("TVB83 -- I-280 : N280 HICKEY BD NB LOOP ONRAMP", "I-280", 4, "NB at Hickey Bd NB Loop on-ramp"),
        ("At S680 at 237", "I-680", 4, "SB at 237"),
        ("US-101 : S101 at Jct 880", "I-880", 4, "US-101 SB at Jct 880"),
        ("I-80 : E80 at EB80 to EB 4 CR", "SR 4", 4, "I-80 EB at EB 80 to EB 4 CR"),
        ("At Davis St E112 Diagonal OR", "I-880", 4, "At Davis St EB 112 Diagonal on-ramp"),
        ("East of Jct N160", "SR 4", 4, "East of Jct NB 160"),
        ("At Fremont Blvd Loop Or", "I-880", 4, "At Fremont Blvd Loop on-ramp"),
        ("Powell Street Onramp", "I-80", 4, "Powell Street on-ramp"),
        ("At RTE505 Jct", "I-80", 4, "At Rte 505 Jct"),
        ("At Koopman Rd Uc", "I-680", 4, "At Koopman Rd undercrossing"),
        ("LAK 175: 0.280: Looking South", "SR 175", 1, "Postmile 0.280, Looking South"),
        ("8.465: H St (SE)", "SR 255", 1, "Postmile 8.465, H St (SE)"),
        # outside District 4 an 'OR' and a letter+number stay as written; another route's code at the start stays
        ("Lake Or", "SR 1", 5, "Lake Or"),
        ("Exit N5 Ramp", "I-5", 7, "Exit N5 Ramp"),
        ("N17 at Jct 35", "SR 17", None, "NB at Jct 35"),
        ("TV174 -- US-101 : S101 NOF Kastania Rd", "US 101", 4, "SB north of Kastania Rd"),
        ("TV486 -- SR-12 : E12 EOF MINERS TRAIL", "SR 12", 4, "EB east of Miners Trail"),
        ("N5 Ramp", "I-5", 7, "N5 Ramp"),
        ("E8 Exit 2", "I-8", 11, "E8 Exit 2"),
        ("AT UC BERKELEY", "I-80", 4, "At Uc Berkeley"),
        ("At Grapevine Uc", "I-5", 6, "At Grapevine undercrossing"),
        ("Sixth St Onramp", "US 101", 5, "Sixth St on-ramp"),
        ("N9 at Jct 35", "SR 17", 4, "NB 9 at Jct 35")]:
    check(ca_cams.place(raw, route, d), want, f"District codes: {raw}")
check(ca_cams.place("SR-73 : (337) Laguna Canyon Road Undercross B", "SR 73", 12), "Laguna Canyon Road Undercross B",
      "District 12's camera letters are not Top/Bottom")
check(ca_cams.place("SB 5 Jso SR-78_T", "I-5"), "SB just south of SR-78 T", "Top/Bottom only for District 11")

# county and town fields: a county outside the camera's district and the counties next to it is not shown; a 'town' that is
# a street or ramp is not shown (live 2026-12-30: Anaheim and Long Beach rows said 'Alameda County')
check(ca_cams.county({"c": "Alameda", "d": 12}), "", "Orange County district: Alameda dropped")
check(ca_cams.county({"c": "Alameda", "d": 7}), "", "Los Angeles district: Alameda dropped")
check(ca_cams.county({"c": "Alameda", "d": 3}), "", "District 3: Alameda dropped")
check(ca_cams.county({"c": "Alameda", "d": 10}), "Alameda", "District 10 next to Alameda: kept (I-580 at Flynn Rd)")
check(ca_cams.county({"c": "Santa Clara", "d": 10}), "Santa Clara", "SR 152 west of Casa de Fruta: kept")
check(ca_cams.county({"c": "Los Angeles", "d": 6}), "Los Angeles", "I-5 at Lebec from District 6: kept")
check(ca_cams.county({"c": "Orange", "d": 12}), "Orange", "own county")
check(ca_cams.county({"c": "Kern"}), "Kern", "no district: as written")
check(ca_cams.town({"p": "Metro Air Pkwy"}), "", "a street is not a town")
check(ca_cams.town({"p": "W/O 16th St"}), "", "shorthand street is not a town")
check(ca_cams.town({"p": "Yucaipa Blvd. WB Onramp"}), "", "a ramp is not a town")
check(ca_cams.town({"p": "Santa Ana"}), "Santa Ana", "a town")
check(ca_cams.town({"p": "Elysian Park", "c": "Alameda", "d": 7}), "", "wrong county: the record's town is not shown either")
check(ca_cams.town({"p": "Anaheim", "c": "Orange", "d": 12}), "Anaheim", "right county: town shown")
for junk in ("Not Reported", "xxx", "Route 105", "SBD 10 University"):
    check(ca_cams.town({"p": junk}), "", f"placeholder town: {junk}")
check(ca_cams.county({"c": "Los Angeles", "d": 9}), "Los Angeles", "District 9 (eastern Kern) next to Los Angeles")
check(ca_cams.town({"p": "Walnut Grove"}), "Walnut Grove", "a town with a road-like word inside")
for d, ks in ca_cams.DISTRICT_COUNTIES.items():
    check(sorted(ks & ca_cams.NEXT_TO[d]), [], f"district {d}: own counties are not its neighbours")
check(len(set().union(*ca_cams.DISTRICT_COUNTIES.values())), 58, "every California county in a district")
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
wrong = {"d": {"12": {"t": now.isoformat(), "cams": [{"n": "SB Lincoln Ave", "p": "Anaheim", "c": "Alameda", "r": "I-5", "lat": 33.83,
                                                     "lon": -117.91, "i": IMG.format(d=12, n="lincoln")}]}}, "n": 1}
h = b.allcams_html(wrong, {}, now, ZoneInfo("America/Los_Angeles"))[1]
check('allcams__where' not in h.split("<script")[0] and "Alameda" not in h and "Anaheim" not in h, True, "page row: wrong county, so no town or county")
check(b.allcams_html({"d": {}, "n": 0}, {}, now, ZoneInfo("America/Los_Angeles")), ("", "", 0), "no list: nothing")
check(b.allcams_html(None, {}, now, ZoneInfo("America/Los_Angeles")), ("", "", 0), "no copy: nothing")
check("Roughly west to east." in html and "Roughly north to south." in html, True, "order note per highway")
check("Every Caltrans camera in service, by highway" in html, True, "heading says the list is Caltrans's in-service cameras")

# Hub and home link: Caltrans's list is its in-service cameras only (3,458 of 3,644 on 2026-12-30), so the link says so
cp = {"CA": ("/states/california/cameras/", 79, "Caltrans"), "WA": ("/states/washington/cameras/", 57, "WSDOT")}
was = dict(b.ALLCAMS_N)
b.ALLCAMS_N.update({"CA": 3458, "WA": 1634})
check((b.cams_words("CA", cp), b.cams_words("WA", cp)),
      ("Every Caltrans camera in service in California (3,458), by highway", "Every WSDOT camera in Washington (1,634), by highway"),
      "link words: in service for Caltrans only")
b.ALLCAMS_N["CA"] = 0
check(b.cams_words("CA", cp), "All 79 of our Caltrans cameras, by highway", "no full list: never 'every'")
b.ALLCAMS_N.clear(); b.ALLCAMS_N.update(was)
check("Caltrans cameras in service:" in find, True, "find box says in service too")

print("ca_cams:", "all right" if not bad else f"{bad} wrong")
sys.exit(1 if bad else 0)
