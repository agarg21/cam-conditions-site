#!/usr/bin/env python3
"""Caltrans's checkpoint names in plain words, which checkpoints count, and what a pass page says with two chain rules at once (no network).
Run after touching cc_plain(), cc_where(), cc_places(), cc_way(), cc_held(), caltrans_segments() or caltrans_status()."""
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
    # District 9, at its first controls (2026-12-20)
    "S End of Trees / 1 Mi. N of 203 _ _ _ _(15)1 _ (14)13 _ (10)41": "South end of the trees / 1 mi north of SR 203", "S Jct. 158 _ _ _ _ (20)34": "South SR 158 junction",
    "Scenic Loop Rc. / 4.5 Mi. N of Jct. 203": "Scenic Loop Rd. / 4.5 mi north of the SR 203 junction",
    "Crestview MTCE Stn. / 6 Mi. S of S Jct. 158": "Crestview maintenance station / 6 mi south of the south SR 158 junction",
    "1 Mi W of Jct. 395 / 0.3 Mi. E of Meridian Blvd.": "1 mi west of the US 395 junction / 0.3 mi east of Meridian Blvd.", "Jct. 395": "US 395 junction",
    "Sherwin Crk. Rd. / 1 Mi. S of Jct. 203": "Sherwin Creek Rd. / 1 mi south of the SR 203 junction", "MNO/ALP Co. Line": "Mono/Alpine county line",
    "Sattley (Jct. 89/49)": "Sattley (Jct. 89/49)", "WINTER CLOSURE GATE - Red's Meadow": "Winter closure gate - Red's Meadow", "at Idlewild": "at Idlewild",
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
check("two rules: where", st["cc_places"], "R-2 at 3 places, from Nyack to Truckee; R-1 eastbound at Colfax and Alta")
st = b.caltrans_status("I-80", [row("Colfax", 134, "R-0"), row("CA / NV Stateline - Gold Ranch", 205, "R-1", "West")])
check("one place", st["cc_places"], "R-1 westbound at the Nevada state line")
st = b.caltrans_status("I-80", [row("Colfax", 134, "R-0")])
check("no controls", (st["label"], st["road"], st["cc_places"], st["cc_rule"]), ("No chain controls now", WORDS["R-0"], "", ""))
st = b.caltrans_status("I-80", [row("Applegate", 127, "HT"), row("Nyack", 156, "R-2")])
check("held", (st["label"], st["cc_places"], WORDS["HT"] in st["road"] and WORDS["R-2"] in st["road"]), ("All eastbound traffic held at Applegate", "R-2 eastbound at Nyack", True))

# Donner at 18:17 PST on 2026-12-20: the first controls on the pass. R-3 eastbound, R-2 westbound, westbound cars held at Truckee; each
# of these signs is listed twice, the second row with Caltrans's code for trucks (MAX)
WORDS.update({"R-3": "R-3's sentence.", "MAX": "Truck chain requirements are maximum for all trucks using Donner Summit.", "VM": "Traffic is being metered."})
donner = [row("Rainbow", 168, "R-2", "West"), row("Kingvale", 170.37, "R-2", "West"), row("Kingvale", 170.57, "R-3"), row("DLI (Donner Lake Interchange)", 180.12, "R-3"),
          row("DLI (Donner Lake Interchange)", 180.95, "R-2", "West"), row("Truckee", 184, "R-3"), row("Truckee", 184, "HT", "West"), row("Boca", 193, "R-0")]
donner += [row(r["cc"]["location"]["locationName"], r["cc"]["location"]["milepost"], "MAX", r["cc"]["location"]["direction"]) for r in donner[:-1]]
st = b.caltrans_status("I-80", donner)
check("held in one direction", (st["label"], [(k, v) for k, _, v in st["cc_stops"]]), ("All westbound traffic held at Truckee", [("All westbound traffic held", ["Truckee (westbound)"])]))
check("a rule for each direction", st["cc_places"], "R-3 eastbound at 3 places, from Kingvale to Truckee; R-2 westbound at 3 places, from Rainbow to Donner Lake Interchange")
check("trucks apart, with where", st["restrictions"], [("Trucks", "At 4 places, from Rainbow to Truckee (both directions): " + WORDS["MAX"])])
segs = b.caltrans_segments(donner, area)
check("the car rule wins over the truck row of the same sign", [s["kind"] for s in segs if s["where"] == "Truckee"], ["Chain controls R-3", "All traffic held"])
check("board row", b.cc_spread(segs)[1], "Chain controls at 6 of 8 Caltrans checkpoints, strictest R-3 eastbound: required on all vehicles")
tahoe = segs + [dict(segs[0], route="SR 89"), dict(segs[0], route="SR 267", kind="No chain controls")]
check("board row over several highways", b.cc_spread(tahoe)[1],
      "Chain controls on I-80 and SR 89 at 7 of 10 Caltrans checkpoints, strictest R-3 eastbound on I-80: required on all vehicles")
st = b.caltrans_status("I-80", [row("Truckee", 184, "HT", "West"), row("Colfax", 134, "HT"), row("Boca", 193, "R-0")])
check("held in both directions", (st["label"], st["cc_stops"][0][0]), ("All traffic held at Truckee and Colfax", "All traffic held"))
st = b.caltrans_status("I-80", [row("Truckee", 184, "VM", "West"), row("Boca", 193, "R-0")])
check("metered in one direction", st["label"], "Westbound traffic metered at Truckee")
for args, want in [(("All traffic held",), "All traffic held"), (("All traffic held", "westbound", "I-80"), "All westbound I-80 traffic held"),
                   (("All traffic held", "", "I-80"), "All I-80 traffic held"), (("Traffic escorted by the CHP", "eastbound"), "Eastbound traffic escorted by the CHP"),
                   (("Closed", "westbound", "I-80"), "Closed"), (("No restrictions, watch for snow", "westbound"), "No restrictions, watch for snow")]:
    check(f"held {args}", b.cc_held(*args), want)

# Deadman Summit and Echo Summit at 20:01 PST on 2026-12-20
st = b.caltrans_status("I-80", [row("S End of Trees / 1 Mi. N of 203 _ _ _(15)1", 27, "R-1"), row("Crestview MTCE Stn. / 8 Mi. N of Jct. 203", 34, "R-1"), row("S Jct. 158 _ _ (20)34", 40, "R-1", "West")])
check("District 9: from where to where", st["cc_places"], "R-1 at 3 places, from 1 mi north of SR 203 to the south SR 158 junction")
check("held at a junction", b.cc_at(["South SR 158 junction"]), " at the south SR 158 junction")
check("held at the end of town", b.cc_at(["South end of Bishop / D09 District Office"]), " at the south end of Bishop")
check("a truck sentence naming another road's summit", b.cc_truck_words("Truck chain requirements are minimum for all trucks using Donner Summit.", "US-50"),
      "\u201cTruck chain requirements are minimum for all trucks using Donner Summit\u201d (Caltrans\u2019s standard sentence; its US 50 checkpoints show it too)")
check("the same on I-80", b.cc_truck_words(WORDS["MAX"], "I-80"), WORDS["MAX"])
spot = [{"where": w, "dir": d} for w, d in [("Alta", "westbound"), ("Nyack", "eastbound"), ("Truckee", "westbound"), ("Nevada state line - Gold Ranch", "westbound")]]
check("many truck signs", b.cc_truck_spots("I-80", spot), "I-80 at 4 checkpoints, from Alta to the Nevada state line")
check("few truck signs", b.cc_truck_spots("I-80", spot[:2]), "I-80 Alta (westbound); I-80 Nyack (eastbound)")
# the truck note in the checkpoints fold names the highway, never our route group (live Highway 89 CA 2027-01-01: 'Trucks at SR 89 Luther
# Pass to Lake Tahoe and Sierraville Sierraville (northbound)'); by highway then direction (live US 50: 7 'US 50 X (eastbound) and' pieces)
grp = "SR 89 Luther Pass to Lake Tahoe and Sierraville"
check("truck note: highway, not the route group", b.cc_truck_where([{"route": grp, "where": "Sierraville", "dir": "northbound"}]),
      "SR 89 northbound at Sierraville")
us50 = [{"route": "US 50", "where": w, "dir": d} for w, d in [("Sand Flat", "eastbound"), ("Fred's Place", "eastbound"), ("Twin Bridges", "eastbound"),
                                                              ("Twin Bridges", "westbound"), ("Meyers", "westbound")]]
check("truck note: one highway, two directions", b.cc_truck_where(us50),
      "US 50 eastbound at Sand Flat, Fred's Place and Twin Bridges; US 50 westbound at Twin Bridges and Meyers")
check("truck note: no direction, two highways, a repeated place once",
      b.cc_truck_where([{"route": "I-80", "where": "Applegate", "dir": ""}, {"route": "I-80", "where": "Applegate", "dir": ""},
                        {"route": "SR 267 over Brockway Summit", "where": "Northstar Rd", "dir": "southbound"}]),
      "I-80 at Applegate; SR 267 southbound at Northstar Rd")
check("truck note: a route that names no highway keeps its name", b.cc_truck_where([{"route": "Tioga Road", "where": "Lee Vining", "dir": ""}]),
      "Tioga Road at Lee Vining")
# Donner at 00:16 PST on 2026-12-22: MAX at the summit signs, MIN only westbound at Eagle Lakes, screening at Applegate and Mogul. The page
# listed "maximum" and "minimum" one under the other with no place.
WORDS.update({"MIN": "Truck chain requirements are minimum for all trucks using Donner Summit.", "TS": "All trucks must stop at the chain check point."})
st = b.caltrans_status("I-80", [row("Kingvale", 170.57, "MAX"), row("Kingvale", 170.37, "MAX", "West"), row("Eagle Lakes", 160, "MIN", "West"),
                                row("Applegate", 125, "TS"), row("Mogul", 200, "TS", "West")])
check("two truck rules, each with its place", st["restrictions"], [
    ("Trucks", "At Applegate (eastbound) and Mogul (westbound): " + WORDS["TS"]), ("Trucks", "At Kingvale (both directions): " + WORDS["MAX"]),
    ("Trucks", "Westbound at Eagle Lakes: " + WORDS["MIN"])])
check("one direction, many signs", b.cc_truck_at([{"locationName": n, "milepost": str(m), "direction": "East"} for n, m in [("Drum", 150), ("Nyack", 160), ("Truckee", 184)]]),
      "Eastbound at 3 places, from Drum to Truckee")
# Q38 P3 (2026-12-23): the headline names the direction when only one side has the strictest rule. Donner's first controls without the hold.
st = b.caltrans_status("I-80", [r for r in donner if r["cc"]["statusData"]["status"] in ("R-0", "R-2", "R-3")])
check("two rules, one each way", st["label"], "Chain controls R-3 eastbound, R-2 westbound")
st = b.caltrans_status("I-80", [row("Rainbow", 168, "R-2", "West"), row("Kingvale", 170.37, "R-2", "West"), row("Kingvale", 170.57, "R-0"), row("Boca", 193, "R-0")])
check("one rule, one way", (st["label"], st["cc_places"]), ("Chain controls R-2 westbound", "R-2 westbound at Rainbow and Kingvale"))
st = b.caltrans_status("I-80", [row("Kingvale", 170.37, "R-2", "West"), row("Kingvale", 170.57, "R-2"), row("Truckee", 184, "R-1", "West")])
check("same strictest rule both ways", st["label"], "Chain controls R-2")
check("checkpoints listed one way only say nothing of the other", b.caltrans_status("I-80", [row("Rainbow", 168, "R-2", "West"), row("Boca", 193, "R-0", "West")])["label"], "Chain controls R-2")
check("a rule row for both ways ('*')", b.caltrans_status("I-80", [row("Rainbow", 168, "R-2", "*"), row("Boca", 193, "R-0", "West"), row("Boca", 193, "R-0")])["label"], "Chain controls R-2")
check("held still comes first", b.caltrans_status("I-80", donner)["label"], "All westbound traffic held at Truckee")
segs = b.caltrans_segments([row("Rainbow", 168, "R-2", "West"), row("Kingvale", 170.37, "R-2", "West"), row("Kingvale", 170.57, "R-0"), row("Boca", 193, "R-0")], area)
check("road board row, one rule one way", b.cc_spread(segs)[1], "Chain controls R-2 westbound at Rainbow and Kingvale (2 of 4 Caltrans checkpoints): required, except all-wheel drive with snow tires")
check("road board row under its headline", b.cc_spread(segs, "Chain controls R-2")[0], "Westbound at Rainbow and Kingvale (2 of 4 Caltrans checkpoints)")
# Q39 P3 (2026-12-23): the California camera index put US 395 under R-1 before SR 88 under R-2 (it went by camera count).
for label, want in [("All westbound traffic held at Truckee", 9), ("Westbound traffic escorted by the CHP", 8), ("Chain controls R-3 eastbound, R-2 westbound", 7),
                    ("Chain controls R-2", 6), ("Chain controls R-2 westbound", 6), ("Chain controls R-1", 5), ("Chain controls R-1 for trucks and trailers", 4),
                    ("Eastbound traffic metered", 3), ("No restrictions, watch for snow", 1), ("No chain controls now", 0),
                    ("No chain controls now; Monitor Pass closed for the winter", 0), ("Snow or ice on the road", 0)]:
    check(f"strictness of {label!r}", b.cc_strict(label), want)
check("R-2 before R-1 in a sort", sorted(["Chain controls R-1", "Chain controls R-2", "All traffic held"], key=lambda x: -b.cc_strict(x)),
      ["All traffic held", "Chain controls R-2", "Chain controls R-1"])
# 2026-12-24 (live, I-5 north of Redding): Caltrans's "VS", not on its own chart. The board cut its sentence mid-word ("...a full s").
WORDS["VS"] = ("Vehicle Screening - All vehicles will be checked to make sure they have a full set of tire chains before being allowed to travel "
               "into areas where chains will be required.")
st = b.caltrans_status("I-80", [row("Colfax", 134, "VS", "West"), row("Alta", 146, "R-0"), row("Boca", 193, "R-0")])
check("vehicle screening headline", st["label"], "All westbound vehicles checked for chains at Colfax")
check("vehicle screening keeps Caltrans's sentence", WORDS["VS"] in st["road"], True)
check("strictness of vehicle screening", (b.cc_strict(st["label"]), b.cc_read(row("Colfax", 134, "VS")["cc"])[2]), (2, "caution"))
WORDS["ZZ"] = WORDS["VS"].replace("Vehicle Screening - ", "")
check("a code we don't know: whole words", b.cc_read(row("Colfax", 134, "ZZ")["cc"])[3],
      "All vehicles will be checked to make sure they have a full set of tire chains\u2026")
check("a short notice is not cut", b.cc_cut("Watch for crews."), "Watch for crews")
print(f"{n - bad} of {n} right")
sys.exit(bool(bad))
