#!/usr/bin/env python3
"""Iowa DOT's Midwest winter road conditions (OWNER D51; scripts/midwest.py): a state's words -> class (never from Iowa DOT's 0-3
remap), place words, rows that are no report, and rows Iowa DOT's copy stopped reading (no network). Run it after touching
scripts/midwest.py or midwest_hub_html()."""
import os
import sys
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
sw = m.statewide(d, "KS")
check(sw["reports"], 3, "reports after the dropped row")
check(sw["none"], 4, "no current report (stale, blank, dropped)")
check([r["head"] for r in sw["dropped"]], ["Road Closed"], "row Iowa DOT stopped reading")
check(sw["cls"].get("closed"), None, "a dropped 'Road Closed' never counts as closed")
check([r["route"] for r in sw["rows"]], ["I-135", "I-435"], "rows worst first, interstates by number, normal left out")
check(sw["rows"][1]["also"], ["Wet pavement", "Treated pavement"], "KDOT's other words on a segment")
check(m.statewide(d, "NE"), None, "a state not in the copy")
check(sum(c["n"] for c in d["calm"]), 1, "a normal row kept as a count only")
check(m.statewide({"error": "x"}, "KS"), None, "an error answer")

# OWNER D52 (2026-12-25 08:1xZ copy): WisDOT, SDDOT and NDOT words and places
for words, k in [("Normal", "normal"), ("Partially Covered", "light"), ("Dry Pavement", "normal"), ("Wet Pavement", "slick"),
                 ("Partially Covered with Ice", "light"), ("Snow Covered", "heavy"), ("Ice Covered", "heavy"),
                 ("Seasonal Roadway Conditions", "normal"), ("Partially Covered With Mixed Snow Ice Or Slush", "light")]:
    check(m.level(words), k, f"class of {words!r}")
check(m.where("STH 35, N Jct. USH 53 to Trempealeau Co. line", "WI-35"), "N Jct. USH 53 to Trempealeau Co. line",
      "WisDOT's place, its words kept")
check(m.where("I-90, MM 29 to STH 131 (Driving)", "I-90"), "MM 29 to STH 131 (Driving)", "WisDOT's mileposts")
check(m.where("SD46: Jct SD50 south to Jct SD37", "SD-46"), "Jct SD50 south to Jct SD37", "SDDOT's place")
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
sw = m.statewide(w, "WI")
check((sw["reports"], sw["cls"], sw["none"], len(sw["dropped"])), (3, {"normal": 2, "light": 1}, 1, 1),
      "Wisconsin: normal counted, the dropped normal row is no report")
check(sw["routes"], {"I-94": 2, "WI-29": 1}, "routes counted with the normal rows")
n = m.statewide(m.slim({"features": [att("Seasonal Roadway Conditions", source="Nebraska DOT", upd=day_old),
                                     att("Partially Covered With Snow", source="Nebraska DOT")]}), "NE")
check(n["oldest"], m._iso(day_old), "NDOT's oldest report time counts its normal rows too")
sd = m.statewide(w, "SD")
check((sd["rows"][0]["cls"], sd["rows"][0]["also"], sd["rows"][0]["where"]), ("slick", ["Scattered wet"], "Exit 1 to Exit 2"),
      "South Dakota row: class, SDDOT's code as words, place")
check({st: c["file"] for st, c in m.STATES.items()},
      {"KS": "midwest_roads.json", "WI": "midwest_wi.json", "SD": "midwest_sd.json", "NE": "midwest_ne.json"}, "one file per state")
check(all(f"SOURCE = '{c['source']}'" in unquote_plus(m.url(st)) for st, c in m.STATES.items()), True, "one state per GET")

print("midwest_words:", "all right" if not bad else f"{bad} wrong")
sys.exit(1 if bad else 0)
