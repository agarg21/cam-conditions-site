#!/usr/bin/env python3
"""MoDOT line names (scripts/mo_names.py, no network): Iowa DOT's route words to MoDOT's ('MO AW' -> 'Route AW', 'US 60BR'
-> 'US 60 BR'), MoDOT road-layer designations, concurrent routes joined interstate first, county test by point in polygon,
and config/mo-segments.json's shape (every line has a level 1-4 and at least one county; no conditions stored).
Run after touching scripts/mo_names.py or re-writing config/mo-segments.json."""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
import mo_names as m  # noqa: E402

bad = 0


def check(what, got, want):
    global bad
    if got != want:
        bad += 1
        print(f"WRONG {what}: got {got!r}, want {want!r}")


check("lettered route", m.route_name("MO AW"), "Route AW")
check("numbered MO route", m.route_name("MO 13"), "MO 13")
check("interstate", m.route_name("I-70"), "I-70")
check("business route spacing", m.route_name("US 60BR"), "US 60 BR")
check("business route kept", m.route_name("US 54 BR"), "US 54 BR")
check("blank", m.route_name("  "), None)
check("none", m.route_name(None), None)
check("MoDOT IS", m.modot_route("IS", "70"), "I-70")
check("MoDOT RT", m.modot_route("RT", "AW"), "Route AW")
check("MoDOT other", m.modot_route("CRD", "1"), None)
check("concurrent order", m.joined({"US 40", "I-70"}), "I-70/US 40")
check("three routes", m.joined({"US 71", "I-35", "I-29"}), "I-29/I-35/US 71")
check("route last", m.joined({"Route M", "MO 5"}), "MO 5/Route M")
check("no routes", m.joined(set()), None)
K = {"IS": {"70", "44"}, "US": {"61", "50"}, "MO": {"5", "13", "51"}}
check("Iowa's US 5 is MO 5", m.recheck("US 5", K), "MO 5")
check("real US kept", m.recheck("US 61", K), "US 61")
check("interstate kept", m.recheck("I-70", K), "I-70")
check("unknown everywhere kept", m.recheck("US 999", K), "US 999")
check("business route kept", m.recheck("US 61 BR", K), "US 61 BR")
check("concurrent kept", m.recheck("US 136/US 71", K), "US 136/US 71")
check("lettered kept", m.recheck("Route AW", K), "Route AW")
SQ = [[[0, 0], [10, 0], [10, 10], [0, 10]]]
check("inside", m.inside((5, 5), SQ), True)
check("outside", m.inside((15, 5), SQ), False)
check("title St.", m.title("ST. LOUIS CITY"), "St. Louis City")
check("title", m.title("KINGDOM CITY"), "Kingdom City")

cfg = json.load(open(os.path.join(HERE, "..", "config", "mo-segments.json")))
segs = cfg["segments"]
check("lines", len(segs) > 1000, True)
check("levels", sorted({v["level"] for v in segs.values()}), [1, 2, 3, 4])
check("every line has a county", all(v["counties"] for v in segs.values()), True)
check("no conditions stored", any("ROAD_COND_CODE" in v or "cond" in v for v in segs.values()), False)
check("sources", {v["route_src"] for v in segs.values()} <= {"iowa", "modot", None}, True)
check("unnamed lines carry no source", all(v["route_src"] is None for v in segs.values() if not v["route"]), True)

print("mo_names:", "all right" if not bad else f"{bad} wrong")
sys.exit(1 if bad else 0)
