#!/usr/bin/env python3
"""A long Caltrans lane-list closure is named by its ends, never by the place nearest its middle (no network).

Live 2027-01-02 04:0xZ: Caltrans's lane closure list had US 395 closed both ways from Gorge Road (MP 232.975, north of Bishop) to
Route 182 (MP 309.842, Bridgeport), ~77 miles. Gorge Road is ~16 km from the page's nearest place (Bishop), over NEAR_KM, so
closures.near() fell back to the closure's middle and the home row and the US 395 road page headed 'US 395 closed near Crestview';
the pass pages said 'Gorge Road (over the summit)' because place() dropped 'Route 182'. Run after touching closures.near(),
closures.place(), closures.road_label() or build_site.road_closure_li()."""
import json
import os
import sys
import types
from datetime import datetime, timezone

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import build_site as b  # noqa: E402
import closures  # noqa: E402

fails = 0


def check(what, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "FAIL") + f" {what}: {got!r}" + ("" if ok else f" (want {want!r})"))


ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
US395 = next(c for c in json.load(open(os.path.join(ROOT, "config", "corridors.json")))["ready"] if c.get("slug") == "us-395-eastern-sierra")
PLACES = b.road_points(US395, {})  # as the build passes them

# place(): another route's bare name is a junction; the closure's own route is no place
check("junction kept", closures.place("Route 182", "US-395"), "Route 182")
check("own route dropped", closures.place("Route 80", "I-80"), "")
check("no route given: as before", closures.place("Route 182"), "")
check("freeway + own route dropped", closures.place("Sierra Freeway, Route 395", "US-395"), "")
check("chain area still dropped", closures.place("End Chain Control Area", "US-395"), "")
check("a name stays", closures.place("Gorge Road", "US-395"), "Gorge Road")


def row(a, z, at, mps, dirs=("northbound", "southbound")):
    return {"rank": 0, "lanes": set(), "of": 2, "dirs": list(dirs), "from": a, "to": z, "mp": list(mps), "start": None, "end": None,
            "work": "Emergency Closure Storm Event", "delay": 0, "shifts": False, "at": list(at)}


GORGE = (37.445772, -118.572277)
BRIDGEPORT = (38.255132, -119.223097)
LONG = row("Gorge Road", "Route 182", (GORGE, BRIDGEPORT), (232.975, 309.842))

# near(): the live case and its neighbours
check("long: Caltrans's name for the far end, page place for the near one", closures.near(LONG, PLACES, b.km), "Gorge Road to Bridgeport")
check("long, reversed row: still page order", closures.near(row("Route 182", "Gorge Road", (BRIDGEPORT, GORGE), (309.842, 232.975)), PLACES, b.km),
      "Gorge Road to Bridgeport")
check("long, unnamed end: no place rather than the middle", closures.near(row("", "Route 182", (GORGE, BRIDGEPORT), ()), PLACES, b.km), "")
check("long, both ends near page places: as before", closures.near(
    row("x", "y", ((37.3757, -118.4083), (37.952, -119.1177)), ()), PLACES, b.km), "Bishop to Lee Vining")
check("short closure: near its middle, as before", closures.near(
    row("Gorge Road", "", ((37.751, -118.984), (37.76, -118.99)), ()), PLACES, b.km), "near Crestview")
# other feeds' rows carry only "at" (build_site.road_spot() for WA/ND, Idaho 511): unchanged, never a KeyError
check("at-only long, both ends placed", closures.near({"at": [(37.3757, -118.4083), (37.952, -119.1177)]}, PLACES, b.km), "Bishop to Lee Vining")
check("at-only long, one end unplaced: no place, never the middle (tests/at_only_long.py)", closures.near({"at": [GORGE, BRIDGEPORT]}, PLACES, b.km), "")
check("at-only short", closures.near({"at": [(37.751, -118.984)]}, PLACES, b.km), "near Crestview")
check("one end without coordinates: as before", closures.near(row("a", "b", ((37.751, -118.984), (None, None)), ()), PLACES, b.km), "near Crestview")

# road_label(): the headline
x = dict(LONG, road="US 395", near=closures.near(LONG, PLACES, b.km))
check("headline", closures.road_label({"now": [x]}), "US 395 closed, Gorge Road to Bridgeport")
check("headline never the middle", "Crestview" in closures.road_label({"now": [x]}), False)

# road_closure_li(): one place line, not Caltrans's ends and ours side by side
b.REPORTS = types.SimpleNamespace(fetched=datetime(2027, 1, 2, 4, 0, tzinfo=timezone.utc))
li = b.road_closure_li(US395, dict(x, gate=""), "Closed both ways")
check("row names the stretch once", "Gorge Road to Bridgeport, no end time given" in li, True)
check("row has no 'between' repeat", "between" in li or "Route 182" in li, False)
short = dict(row("Crestview Rest Area", "June Lake Junction", ((37.751, -118.984), (37.76, -118.99)), ()), road="US 395", near="near Crestview", gate="")
check("short row keeps Caltrans's names + near", "Crestview Rest Area to June Lake Junction" in b.road_closure_li(US395, short, "Closed both ways"), True)
mid = dict(row("Colfax", "Drum Forebay Rd", ((0, 0), (0, 0)), ()), road="I-80", near="Colfax to Truckee", gate="")
check("page ends beside Caltrans names sharing one: names dropped", "Colfax to Truckee" in b.road_closure_li(US395, mid, "Closed both ways")
      and "Drum Forebay" not in b.road_closure_li(US395, mid, "Closed both ways"), True)
other = dict(row("Dutch Flat", "Drum Forebay Rd", ((0, 0), (0, 0)), ()), road="I-80", near="Colfax to Truckee", gate="")
check("no shared name: 'between' as before", "Dutch Flat to Drum Forebay Rd, between Colfax and Truckee" in b.road_closure_li(US395, other, "Closed both ways"), True)

# on_pass(): the live CSV row end to end (from/to from place() with the route)
HEAD = ("travelFlowDirection,beginRoute,beginLocationName,beginLatitude,beginLongitude,beginMilepost,endLocationName,endLatitude,"
        "endLongitude,endMilepost,closureStartEpoch,closureEndEpoch,isClosureEndIndefinite,typeOfClosure,typeOfWork,estimatedDelay,"
        "lanesClosed,totalExistingLanes,isCode1097,isCode1098,isCode1022,facility,recordEpoch")
LIVE = ("North / South,US-395,Gorge Road,37.445772,-118.572277,232.975,Route 182,38.255132,-119.223097,309.842,1798846200,,true,"
        "Full,Emergency Closure Storm Event,0,,2,true,false,false,Conventional Hwy,1798862400")
lists = {"9": closures.parse(HEAD + "\n" + LIVE + "\n", {"US-395"})}
got = closures.on_road(US395, PLACES, lists, datetime(2027, 1, 2, 4, 5, tzinfo=timezone.utc), b.km)
check("on_road from/to", (got["now"][0]["from"], got["now"][0]["to"]), ("Gorge Road", "Route 182"))
check("on_road near", got["now"][0]["near"], "Gorge Road to Bridgeport")
check("pass where()", closures.where(got["now"][0], 270.43, ("south", "north"), "the summit"), "Gorge Road to Route 182 (over the summit)")

print(f"{fails} failed" if fails else "all ok")
sys.exit(1 if fails else 0)
