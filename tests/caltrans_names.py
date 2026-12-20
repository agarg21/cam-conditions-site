#!/usr/bin/env python3
"""Caltrans's checkpoint names in plain words, which checkpoints count, and what a pass page says with two chain rules at once (no network).
Run after touching cc_plain(), cc_where(), cc_places(), caltrans_segments() or caltrans_status()."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import build_site as b  # noqa: E402

NAMES = {  # Caltrans's own names, read 2026-12-20
    "6 MILES EO JACKSON": "6 miles east of Jackson", "2 MILES WO KIRKWOOD - CARSON SPUR": "2 miles west of Kirkwood - Carson Spur",
    "PICKETT'S JUNCTION": "Pickett's Junction", "OK CORRAL": "OK Corral", "KIRKWOOD (ALP)": "Kirkwood (Alpine County)",
    "ALP/ELD CNTY LINE LUTHER PASS": "Luther Pass (Alpine/El Dorado county line)", "EAST OF CAPLES LAKE - CARSON PASS": "East of Caples Lake - Carson Pass",
    "BLACK BUTTE SUMMIT (3,917 ft)": "Black Butte Summit (3,917 ft)", "LASSEN SO. PARK BOUNDARY (6,550 ft)": "Lassen So. Park Boundary (6,550 ft)",
    "HILT INTERCHANGE (NB)": "Hilt Interchange (NB)", "0.8 MILES S/O FRAGUERO ROAD": "0.8 miles south of Fraguero Road",
    "DLI (Donner Lake Interchange)": "Donner Lake Interchange", "Castle Peak, (@ DRA Holding only)": "Castle Peak",
    "Echo Summit (Holding only)": "Echo Summit", "Dunsmuir (Watch Sign Only)": "Dunsmuir", "CA / NV Stateline - Gold Ranch": "Nevada state line - Gold Ranch",
    "CA / NV Stateline- Gold Ranch (End of Control)": "Nevada state line - Gold Ranch (End of Control)", "CA/NV State Line": "Nevada state line",
    "1.5mi S/O Upper Waterman Cyn. Rd thru to  Upper Waterman Cyn. Rd": "1.5 mi south of Upper Waterman Cyn. Rd to Upper Waterman Cyn. Rd",
    "Onion Valley - 17 Miles n/o Truckee": "Onion Valley - 17 Miles north of Truckee", "Riverton (unselect for split control)": "Riverton",
    "Wright's Lake": "Wright's Lake", "20/80 Junction": "20/80 Junction", "LA-Kern countyline": "LA-Kern countyline"}
WORDS = {"R-0": "No chain controls are in effect at this time.", "R-1": "R-1's sentence.", "R-2": "R-2's sentence.", "HT": "All traffic is being held."}
bad = n = 0


def check(what, got, want):
    global bad, n
    n += 1
    if got != want:
        bad += 1
        print(f"WRONG {what}: {got!r}\n  not {want!r}")


def row(name, mp, code, side="East"):
    return {"cc": {"index": "", "inService": "true", "statusData": {"status": code, "statusDescription": WORDS[code]}, "location": {
        "locationName": name, "milepost": str(mp), "route": "I-80", "district": "3", "direction": side, "latitude": "39", "longitude": "-120"}}}


for name, want in NAMES.items():
    check(name, b.cc_where({"locationName": name}), want)
check("held at the state line", b.cc_at(["Nevada state line - Gold Ranch"]), " at the Nevada state line")

area = {"district": 3, "cc_routes": [{"route": "I-80", "name": "I-80"}]}
storm = [row("Colfax", 134, "R-1"), row("Alta", 146, "R-1"), row("Nyack", 156, "R-2"), row("Kingvale", 170, "R-2"), row("Kingvale", 170, "R-2", "West"),
         row("Castle Peak, (@ DRA Holding only)", 177, "R-0"), row("Truckee", 184, "R-1"), row("Truckee", 184, "R-2"), row("Boca", 193, "R-0")]
segs = b.caltrans_segments(storm, area)
check("holding-only sign at R-0 is no checkpoint", [s["where"] for s in segs], ["Colfax", "Alta", "Nyack", "Kingvale", "Kingvale", "Truckee", "Boca"])
check("listed twice: the stricter rule", [s["kind"] for s in segs if s["where"] == "Truckee"], ["Chain controls R-2"])
check("a rule at two checkpoints is explained once", b.cc_shared(segs), {"Chain controls R-2": WORDS["R-2"].rstrip("."), "Chain controls R-1": WORDS["R-1"].rstrip(".")})
check("a rule at one checkpoint keeps its sentence there", b.cc_shared(segs[-2:]), {})
segs = b.caltrans_segments([row("Castle Peak, (@ DRA Holding only)", 177, "HT")], area)
check("holding-only sign in use", [(s["where"], s["kind"]) for s in segs], [("Castle Peak", "All traffic held")])

st = b.caltrans_status("I-80", storm)
check("two rules: the strictest sentence", (st["cc_top"], st["cc_rule"], st["road"]), ("R-2", WORDS["R-2"], WORDS["R-2"]))
check("two rules: where", st["cc_places"], "R-2 at 3 places, from Nyack to Truckee; R-1 at Colfax and Alta")
st = b.caltrans_status("I-80", [row("Colfax", 134, "R-0"), row("CA / NV Stateline - Gold Ranch", 205, "R-1", "West")])
check("one place", st["cc_places"], "R-1 at the Nevada state line")
st = b.caltrans_status("I-80", [row("Colfax", 134, "R-0")])
check("no controls", (st["label"], st["road"], st["cc_places"], st["cc_rule"]), ("No chain controls now", WORDS["R-0"], "", ""))
st = b.caltrans_status("I-80", [row("Applegate", 127, "HT"), row("Nyack", 156, "R-2")])
check("held", (st["label"], st["cc_places"], WORDS["HT"] in st["road"] and WORDS["R-2"] in st["road"]), ("All traffic held at Applegate", "R-2 at Nyack", True))
print(f"{n - bad} of {n} right")
sys.exit(bool(bad))
