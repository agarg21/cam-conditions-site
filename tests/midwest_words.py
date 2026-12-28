#!/usr/bin/env python3
"""Iowa DOT's Midwest winter road conditions (OWNER D51; scripts/midwest.py): a state's words -> class (never from Iowa DOT's 0-3
remap), place words, rows that are no report, and rows Iowa DOT's copy stopped reading (no network). Run it after touching
scripts/midwest.py or midwest_hub_html()."""
import os
import sys
from datetime import datetime, timedelta, timezone
from urllib.parse import unquote_plus

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import midwest as m  # noqa: E402

bad = 0


def check(got, want, what):
    global bad
    if got != want:
        bad += 1
        print(f"WRONG {what}: got {got!r}, want {want!r}")


# Kansas (CARS) headlines seen 2026-12-25, with Iowa DOT's ROAD_CONDITION beside them in the copy (1, 2, 2, 2, 2, 0)
for words, k in [("Icy Spots", "light"), ("Partially Covered With Snow", "light"), ("Partially Covered With Slush", "light"),
                 ("Partially Covered With Mixed Snow Ice Or Slush", "light"), ("Partially Covered With Ice", "light"),
                 ("Road Closed", "closed"), ("Completely Covered With Snow", "heavy"), ("Packed Snow", "heavy"),
                 ("Travel Not Advised", "notravel"), ("Wet Pavement", "slick"), ("Seasonal Roadway Conditions", "normal"),
                 ("Dry", "normal"), ("", "unknown"), ("Something new", "unknown"), ("Closed lane", "unknown"),
                 ("Lane Closed", "unknown")]:
    check(m.level(words), k, f"class of {words!r}")

check(m.where("I-70, between LOGAN-GOVE CO. LINE and JCT.I70/CAMPUS RD.", "I-70"),
      "Logan-Gove Co. Line to Jct. I70/Campus Rd", "place, county line and junction")
check(m.where("I-70, between END OF KTA/61ST ST and KS-MO STATE LINE", "I-70"), "End of KTA/61st St to KS-MO State Line",
      "place, turnpike and state line")


def att(head, status="ACTIVE-CURRENT", read=1798171874000, upd=1798165552000, route="I-70", seg="I-70, between A and B",
        desc=None, source="Kansas DOT"):
    return {"attributes": {"ROUTE_NAME": route, "SEGMENT_NAME": seg, "HEADLINE": head, "DESCRIPTION": desc or head,
                           "REPORT_UPDATED": upd, "FMEDATA_READ": read, "STATUS": status, "SOURCE": source}}


day_old = 1798171874000 - 36 * 3600 * 1000
T = datetime.fromtimestamp(1798171874, timezone.utc) + timedelta(minutes=5)  # our check, 5 min after Iowa DOT's newest read
d = m.slim({"features": [
    att("Icy Spots", route="I-135", seg="I-135, between JCT.I135/K260 and JCT.I135/U56"),
    att("Partially Covered With Snow", desc="Partially Covered With Snow,wet Pavement,treated Pavement", route="I-435"),
    att("Road Closed", read=day_old),  # Iowa DOT's copy stopped reading it 36 h ago: never a closure now
    att(None, status="INACTIVE-STALE", read=None), att(None, status=None, read=None),
    att("Clear", status="ACTIVE-STALE"),  # Missouri-style stale row: no report, never clear
    att("Seasonal Roadway Conditions"),
    att("Clear", source="Missouri DOT"),  # not in STATES: left out
]})
check(d["per_state"]["KS"]["total"], 7, "Kansas rows counted")
check(d["per_state"]["KS"]["current"], 4, "Kansas rows with a current report")
sw = m.statewide(d, "KS", T)
check(sw["reports"], 3, "reports after the dropped row")
check(sw["none"], 4, "no current report (stale, blank, dropped)")
check([r["head"] for r in sw["dropped"]], ["Road Closed"], "row Iowa DOT stopped reading")
check(sw["cls"].get("closed"), None, "a dropped 'Road Closed' never counts as closed")
check([r["route"] for r in sw["rows"]], ["I-135", "I-435"], "rows worst first, interstates by number, normal left out")
check(sw["rows"][1]["also"], ["Wet pavement", "Treated pavement"], "KDOT's other words on a segment")
check(m.statewide(d, "NE", T), None, "a state not in the copy")
check(sum(c["n"] for c in d["calm"]), 1, "a normal row kept as a count only")
check(m.statewide({"error": "x"}, "KS"), None, "an error answer")

# Live 2026-12-27 22:1xZ: Iowa DOT's whole Kansas copy last read 12-23 19:31Z (3 'Road Closed' I-70 rows, 880 stale, 146 blank):
# the hub said 'Closed roads reported'. A copy whose newest read is past COPY_STALE is no current report, never a closure.
check(m.statewide(d, "KS", T)["stalled"], False, "copy read 5 min ago: not stalled")
check(m.statewide(d, "KS", T + timedelta(hours=2, minutes=50))["stalled"], False, "copy read under 3 h ago: not stalled")
old = m.statewide(d, "KS", T + timedelta(days=4))
check((old["stalled"], old["reports"], old["cls"], old["rows"], old["none"]), (True, 0, {}, [], 7),
      "copy 4 days old: stalled, no class, no rows, every segment no current report")
check(sorted(r["head"] for r in old["dropped"]), ["", "Icy Spots", "Partially Covered With Snow", "Road Closed"],
      "stalled copy: every current row dropped (the normal one as a count)")

# OWNER D52 (2026-12-25 08:1xZ copy): WisDOT, SDDOT and NDOT words and places
for words, k in [("Normal", "normal"), ("Partially Covered", "light"), ("Dry Pavement", "normal"), ("Wet Pavement", "slick"),
                 ("Partially Covered with Ice", "light"), ("Snow Covered", "heavy"), ("Ice Covered", "heavy"),
                 ("Seasonal Roadway Conditions", "normal"), ("Partially Covered With Mixed Snow Ice Or Slush", "light")]:
    check(m.level(words), k, f"class of {words!r}")
check(m.where("STH 35, N Jct. USH 53 to Trempealeau Co. line", "WI-35"), "N Jct. USH 53 to Trempealeau Co. line",
      "WisDOT's place, its words kept")
check(m.where("I-90, MM 29 to STH 131 (Driving)", "I-90"), "MM 29 to STH 131 (Driving)", "WisDOT's mileposts")
check(m.where("SD46: Jct SD50 south to Jct SD37", "SD-46"), "Jct SD50 south to Jct SD37", "SDDOT's place")
check(m.where("SD87: Jct US385 at Wind Cave National Park to to Jct US16A west at Custer State Park", "SD-87"),
      "Jct US385 at Wind Cave National Park to Jct US16A west at Custer State Park", "SDDOT's doubled 'to' said once")
check(m.where("SD20: Jct US85 south south of Buffalo to Jct SD79 south west of Reva", "SD-20"),
      "Jct US85 south south of Buffalo to Jct SD79 south west of Reva", "a real doubled word stays")
check(m.where("NE 14, between NE 92; 16th Road (4 miles north of Central City) and Z Z Road (4 miles south of Fullerton)", "NE-14"),
      "Between NE 92; 16th Road (4 miles north of Central City) and Z Z Road (4 miles south of Fullerton)", "NDOT's Z Z Road stays")
check(m.where("I-70, between TOPEKA and TORONTO", "I-70"), "Topeka to Toronto", "a word starting 'to' is no doubled 'to'")
check(m.where("I-70, between TOPEKA TO TO LAWRENCE and OAKLEY", "I-70"), "Topeka to Lawrence to Oakley", "KDOT's capitals: doubled TO once, still title-cased")
check(m.where("SD1: Jct A to To-Go Rd", "SD-1"), "Jct A to To-Go Rd", "'to To-Go' is no doubled 'to'")
check(m.where("I-180, between Exit 401C: US 34; I 80 west and US 34; US 34; North 9th Street (Lincoln)", "I-180"),
      "Between Exit 401C: US 34; I 80 west and US 34; US 34; North 9th Street (Lincoln)", "NDOT's place, never split at 'and'")
check(m._words("scattered_wet"), "scattered wet", "SDDOT's code as words")

w = m.slim({"features": [
    att("Normal", source="Wisconsin DOT", route="I-94", seg="I-94, A to B"),
    att("Normal", source="Wisconsin DOT", route="I-94", seg="I-94, B to C"),
    att("Normal", source="Wisconsin DOT", route="US-10", seg="USH 10, C to D", read=day_old),  # dropped out of the copy
    att("Partially Covered", source="Wisconsin DOT", route="WI-29", seg="STH 29, E to F"),
    att("Wet Pavement", desc="scattered_wet", source="South Dakota DOT", route="I-90", seg="I90: Exit 1 to Exit 2"),
]})
check(len(w["rows"]), 2, "only rows that are not normal kept in full")
sw = m.statewide(w, "WI", T)
check((sw["reports"], sw["cls"], sw["none"], len(sw["dropped"])), (3, {"normal": 2, "light": 1}, 1, 1),
      "Wisconsin: normal counted, the dropped normal row is no report")
check(sw["routes"], {"I-94": 2, "WI-29": 1}, "routes counted with the normal rows")
n = m.statewide(m.slim({"features": [att("Seasonal Roadway Conditions", source="Nebraska DOT", upd=day_old),
                                     att("Partially Covered With Snow", source="Nebraska DOT")]}), "NE", T)
check(n["oldest"], m._iso(day_old), "NDOT's oldest report time counts its normal rows too")
sd = m.statewide(w, "SD", T)
check((sd["rows"][0]["cls"], sd["rows"][0]["also"], sd["rows"][0]["where"]), ("slick", ["Scattered wet"], "Exit 1 to Exit 2"),
      "South Dakota row: class, SDDOT's code as words, place")
check({st: c["file"] for st, c in m.STATES.items()},
      {"KS": "midwest_roads.json", "WI": "midwest_wi.json", "SD": "midwest_sd.json", "NE": "midwest_ne.json",
       "IL": "midwest_il.json", "MO": "midwest_mo.json"}, "one file per state")
check(all(f"SOURCE = '{c['source']}'" in unquote_plus(m.url(st)) for st, c in m.STATES.items() if not c.get("via")), True,
      "one state per GET")

# Illinois from IDOT's own layer (OWNER D53): IDOT's 4 words, its section names, one layer time for every row
for words, k in [("Clear", "normal"), ("Partly Covered with ice or snow", "light"), ("Mostly Covered with ice or snow", "heavy"),
                 ("Covered with ice or snow", "heavy")]:
    check(m.level(words), k, f"IDOT class of {words!r}")
for name, want in [("I 57 - EFFINGHAM (EFFINGHAM)", ("I-57", "Effingham (Effingham County)")),
                   ("011 - ARLINGTON HEIGHTS (COOK) (I)", ("Maintenance section", "Arlington Heights, no. 011 (I) (Cook County)")),
                   ("136 - NEW LENOX (WILL) (A)", ("Maintenance section", "New Lenox, no. 136 (A) (Will County)")),
                   ("IL 251 (WINNEBAGO)", ("IL-251", "Winnebago County")),
                   ("I 55B - SPRINGFIELD (SANGAMON)", ("I-55B", "Springfield (Sangamon County)")),
                   ("US 34 - SYCAMORE (DEKALB)", ("US-34", "Sycamore (DeKalb County)")),
                   ("US 336/136 - MACOMB (MCDONOUGH)", ("US-336/136", "Macomb (McDonough County)")),
                   ("US 67 - VIOLA TO MERCER/ROCK ISLAND CO. LINE (MERCER)",
                    ("US-67", "Viola to Mercer/Rock Island Co. Line (Mercer County)")),
                   ("US 67 - MONMOUTH To MCDONOUGH/WARREN Co. LINE (WARREN)",
                    ("US-67", "Monmouth to McDonough/Warren Co. Line (Warren County)")),
                   ("CARMAN RD - US 34 To IL 96 LOMAX (HENDERSON)", ("Carman Rd", "US 34 to IL 96 Lomax (Henderson County)")),
                   ("741 - FAIRFIELD (EDWARDS/WABASH)", ("Maintenance section", "Fairfield, no. 741 (Edwards/Wabash Counties)"))]:
    check(m.il_row(name), want, f"IDOT section {name!r}")


def il(name, cond):
    return {"attributes": {"DIST": "7", "WrcMntSectionName": name, "COUNTY_NAM": "X", "Condition": cond}}


ild = m.slim({"features": [il("I 57 - EFFINGHAM (EFFINGHAM)", "Partly Covered with ice or snow"),
                           il("I 70 - EFFINGHAM (EFFINGHAM)", "Clear"), il("I 70 - MARSHALL (CLARK)", "Clear"),
                           il("011 - ARLINGTON HEIGHTS (COOK)", "Covered with ice or snow")]})
check((len(ild["rows"]), ild["per_state"]["IL"]["total"], ild["calm"]), (2, 4, [{"st": "IL", "route": "I-70", "read": None,
      "n": 2, "upd": None}]), "IDOT: Clear rows counted per route, the rest in full")
t0 = datetime(2026, 12, 25, 10, 13, tzinfo=timezone.utc)
sw = m.statewide(ild, "IL", t0 + timedelta(minutes=20), t0.isoformat())
check((sw["reports"], sw["none"], sw["cls"], [r["cls"] for r in sw["rows"]], sw["read"]),
      (4, 0, {"normal": 2, "light": 1, "heavy": 1}, ["heavy", "light"], t0.isoformat()), "IDOT: the layer time is every row's")
check(sw["rows"][0]["where"], "Arlington Heights, no. 011 (Cook County)", "IDOT place kept as we wrote it")
old = m.statewide(ild, "IL", t0 + timedelta(hours=10), t0.isoformat())
check((old["reports"], old["none"], len(old["dropped"]), old["cls"]), (0, 4, 4, {}), "IDOT layer 10 h old: no current report, never clear")
check((m.statewide(ild, "IL", t0, None) or {}).get("reports"), 0, "IDOT layer time missing: no current report")
check(m.slim_meta({"editingInfo": {"lastEditDate": 1798193595651, "dataLastEditDate": 1798193595651}}),
      {"edited": "2026-12-25T10:13:15.651000+00:00"}, "IDOT layer time")
check(m.META_FILES, {"midwest_il_layer.json": "IL"}, "IDOT layer time file")

# OWNER D54 Missouri: MoDOT's own map service (codes from modot.org/winter-road-conditions; names from config/mo-segments.json)
for w, want in [("Mostly clear", "mostly"), ("Partly covered", "light"), ("Covered", "heavy"), ("Clear", "normal"),
                ("Closed", "closed"), ("", "unknown")]:
    check(m.level(w), want, f"MoDOT code {w!r}")
t1 = datetime(2026, 12, 26, 8, 20, tzinfo=timezone.utc)
mod = m.slim({"features": [{"attributes": {"DATA_ID": 1, "ROAD_COND_CODE": "MOSTLY CLEAR"}},
                           {"attributes": {"DATA_ID": 2, "ROAD_COND_CODE": "CLEAR"}},
                           {"attributes": {"DATA_ID": 999999, "ROAD_COND_CODE": "COVERED"}},
                           {"attributes": {"DATA_ID": 9, "ROAD_COND_CODE": "PARTLY COVERED"}}]})
check((len(mod["rows"]), mod["per_state"]["MO"]["total"], [c["route"] for c in mod["calm"]]), (3, 4, ["I-44"]),
      "MoDOT: CLEAR counted per route, the rest in full")
check(mod["rows"][0]["seg"], "Loma Linda to Sarcoxie (Newton and Jasper counties)", "MoDOT line named from config")
check((mod["rows"][1]["route"], mod["rows"][1]["seg"]), ("Road we could not name", "Missouri"), "MoDOT unnamed line")
check(m.mo_place({"from": None, "to": "Rolla", "counties": ["Phelps"]}), "near Rolla (Phelps County)", "one end named")
check(m.mo_place({"from": None, "to": None, "counties": ["St. Louis", "St. Louis City"]}),
      "St. Louis County and City of St. Louis", "St. Louis City is not a county")
check(m.mo_place({"from": "Cameron", "to": "Hamilton", "counties": ["Dekalb", "Caldwell"]}),
      "Cameron to Hamilton (DeKalb and Caldwell counties)", "DeKalb")
mt = datetime.fromisoformat(mod["per_state"]["MO"]["read"])
sw = m.statewide(mod, "MO", mt + timedelta(minutes=5))
check(m.statewide(mod, "MO", mt + timedelta(days=7))["stalled"], False, "MoDOT's own layer (via): never stalled by COPY_STALE")
check(m.statewide(ild, "IL", t0 + timedelta(days=7), t0.isoformat())["stalled"], False, "IDOT's own layer (via): its own 'stale' rule only")
check((sw["reports"], sw["none"], sw["cls"], [r["cls"] for r in sw["rows"]]),
      (4, 0, {"normal": 1, "light": 1, "mostly": 1, "heavy": 1}, ["heavy", "light", "mostly"]),
      "MoDOT statewide: worst first, our read time; 'mostly clear' its own class (Q5 P3 2026-12-27)")
check([m.LEVEL_OF[k] for k in ("heavy", "light", "mostly")], ["snowice", "snowice", "caution"],
      "MoDOT: 'mostly clear' (a small ribbon of snow) is amber, 'partly covered' and 'covered' red")
check([r["head"] for r in sw["rows"]], ["Covered", "Partly covered", "Mostly clear"], "MoDOT: partly covered before mostly clear")
check(m.slim({"features": [{"attributes": {"DATA_ID": 1, "ROAD_COND_CODE": "CLEAR"}}]}, )["per_state"]["MO"]["total"], 1,
      "MoDOT one line")


def clo(layer, desg, name, way, typ, cty, text, did=None, opp=None):
    return {"layerId": layer, "attributes": {"DATA_ID": did, "OPPOSING_DATA_ID": opp, "DESIGNATION": desg, "TRAVELWAY_NAME": name, "DIRECTION": way, "TYPE_CODE": typ,
            "COUNTY_NAME": cty, "EXT_COMMENT": text, "LEVEL_OF_IMPACT_CODE": "CLOSED", "STATUS_CODE": "ACTIVE",
            "START_DATE": "12/7/2026 1:20:00 PM", "LAST_CHANGED_USER": "abcd1", "LOC_LAST_CHANGED_USER": "efgh2"}}


cl = m.slim_closures({"results": [clo(14, "RT", "N", "N", "FLOODING", "SHELBY", "Please use an alternate route.", 1, 2),
                                  clo(14, "RT", "N", "S", "FLOODING", "SHELBY", "Please use an alternate route.", 2, 1),
                                  clo(13, "RP", "BROADWAY TO IS44E", "E", "UTILITY DAMAGE", "ST. LOUIS CITY",
                                      "Ramp closed. Call 314-555-1212 for info."),
                                  clo(17, "IS", "70", "E", "WINTER WEATHER", "DEKALB", "Closed. See www.modot.org")]})
check([(r["road"], r["ways"], r["county"], r["kind"], r["state_road"]) for r in cl["closures"]],
      [("Route N", ["northbound", "southbound"], "Shelby", "flood", True),
       ("Ramp, Broadway to I-44 E", ["eastbound"], "City of St. Louis", "traffic", False),
       ("I-70", ["eastbound"], "DeKalb", "winter", True)], "MoDOT closures: both directions as one row")
check([r["text"] for r in cl["closures"]], ["Please use an alternate route.", "Ramp closed.", "Closed."],
      "MoDOT closure sentences: no phone or link sentence")
check(cl["closures"][0]["since"], "2026-12-07T19:20:00+00:00", "MoDOT find dates are Central time")
check("abcd1" in str(cl) or "efgh2" in str(cl), False, "no MoDOT staff ids kept")
check("error" in m.slim_closures({"error": {"code": 500}}), True, "MoDOT closure error is no answer, never 'no closures'")
check(m.slim_closures({"results": []}), {"closures": []}, "no closures is an answer")
two = m.slim_closures({"results": [clo(13, "IS", "70", "E", "CRASH", "BOONE", "Crash at mile 128.", 5),
                                   clo(13, "IS", "70", "W", "CRASH", "BOONE", "Crash at mile 115.", 6)]})
check([(r["ways"], r["text"]) for r in two["closures"]], [(["eastbound"], "Crash at mile 128."), (["westbound"], "Crash at mile 115.")],
      "two closures on one road and county stay two rows (review: only OPPOSING_DATA_ID pairs)")
for t, want in [("Road closed. Contact Bob Jones at the Macon shed.", "Road closed."), ("Closed. See modot.org/closures", "Closed."),
                ("Closed. Call 555-1212.", "Closed."), ("Closed. Email bob (at) mo dot gov", "Closed."),
                ("Bridge out on Route VV.", "Bridge out on Route VV.")]:
    check(m._mo_sentence(t), want, f"MoDOT sentence filter {t!r}")
rv = m.slim_closures({"results": [clo(13, "RV", "70", "E", "UTILITY DAMAGE", "ST. LOUIS CITY", "Express Lanes closed.", 9)]})
check((rv["closures"][0]["road"], rv["closures"][0]["state_road"]), ("Express lanes, I-70", True), "I-70 express lanes are a state road")
check(m.CLOSURE_FILES, {"midwest_mo_closed.json": "MO"}, "MoDOT closure file")

print("midwest_words:", "all right" if not bad else f"{bad} wrong")
sys.exit(1 if bad else 0)
