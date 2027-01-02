#!/usr/bin/env python3
"""Caltrans's highway conditions text (roads.dot.ca.gov, OWNER D41): which statements a pass page quotes and which close the road
(no network; the page shape as read on 2026-12-22). Run after touching scripts/ca_roads.py, hw_none(), highway_html() or shut_words()."""
import os
import sys
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import ca_roads as c  # noqa: E402

TZ = ZoneInfo("America/Los_Angeles")


def page(body, when="Monday, December 21st, 2026 at 10:17 PM"):
    return (f'<p><em>This highway information is the latest reported as of {when}.</em></p>{body}'
            '<!-- <h3>I 99</h3><p>Is closed from A to B</p> -->')


I80 = """<h3>I 80</h3>
<p>
<strong>[IN THE SAN FRANCISCO BAY AREA - SOLANO CO]</strong><br />
There is a dense fog advisory in effect from the Jct of I 505
/in Vacaville/ to the Solano/Yolo Co line
</p>
<p>
<strong>[IN THE NORTHERN CALIFORNIA AREA &amp; SIERRA NEVADA]</strong><br />
**For Eastbound Traffic:
Is closed from Colfax (Placer Co) to the Nevada State Line - Due to spin outs - Motorists are advised to use an alternate route
</p>
<p>
Please research chain control locations as Caltrans is currently working to
update chain control descriptions for consistency with quickmap.dot.ca.gov
</p>
<p>
**For Westbound Traffic:
Chains are required on all vehicles except 4-wheel-drive vehicles with snow tires on all 4 wheels from the Donner Lake
Interchange (Nevada Co) to 3.4 mi east of Gold Run (Placer Co)
</p>
</p>
"""
US50 = """<h3>US 50</h3>
<p>
<strong>[IN THE SACRAMENTO VALLEY &amp; THE LAKE TAHOE BASIN]</strong><br />
The westbound connector to southbound SR 99 /in Sacramento/ (Sacramento Co) is closed from 2300 hrs each night to 0500 hrs
</p>
<p>
Is closed from 2200 hrs to 0600 hrs from Kyburz to Strawberry (El Dorado Co) - Due to avalanche control
</p>
<p>
Is closed from Placerville to Pollock Pines (El Dorado Co) - Due to a crash
</p>
"""
SR267 = """<h3>SR 267</h3>
<p>
<strong>[IN THE NORTHERN CALIFORNIA AREA]</strong><br />
Chains are required on all vehicles except 4-wheel-drive vehicles with snow
tires on all 4 wheels from Kings Beach (Placer Co) to the Jct of I 80
(Nevada Co)
</p>
<p>
<strong>[NO AREA]</strong><br />
No traffic restrictions are reported for this area.
</p>
"""

d = c.parse(page(I80 + US50 + SR267), TZ)
NOW = datetime(2026, 12, 22, 6, 30, tzinfo=timezone.utc)
bad = 0


def check(what, got, want):
    global bad
    if got != want:
        bad += 1
        print(f"FAIL {what}: got {got!r}, want {want!r}")


check("time", datetime.fromtimestamp(d["t"], timezone.utc), datetime(2026, 12, 22, 6, 17, tzinfo=timezone.utc))
check("highways (not the one in a comment)", sorted(d["roads"]), ["I 80", "SR 267", "US 50"])
check("no boilerplate", [x["said"][:6] for x in d["roads"]["I 80"]], ["There ", "Is clo", "Chains"])
check("direction header", [x["way"] for x in d["roads"]["I 80"]], ["", "eastbound", "westbound"])
check("area", d["roads"]["I 80"][1]["area"], "IN THE NORTHERN CALIFORNIA AREA & SIERRA NEVADA")
check("nums", c.nums(["US 50", "I 80", "SR 267", "I 5"]), "5,50,80,267")

DONNER = {"hwy": "I 80", "words": ["Colfax", "Gold Run", "Donner", "Truckee", "Nevada State Line"]}
f = c.on_pass(d, DONNER, NOW)
check("donner statements", len(f["said"]), 2)
check("donner closure", c.label(f, "I-80"), "I-80 closed eastbound")
check("fog in Vacaville is not Donner's", [x for x in f["said"] if "fog" in x["said"]], [])

ECHO = {"hwy": "US 50", "words": ["Pollock Pines", "Kyburz", "Strawberry", "Meyers"]}
f = c.on_pass(d, ECHO, NOW)
check("echo: set hours and a connector are not 'closed now'", [x["said"][:22] for x in f["shut"]], ["Is closed from Placerv"])
check("echo label", c.label(f, "US 50"), "US 50 closed")
f = c.on_pass(d, {"hwy": "US 50", "words": ["Meyers"]}, NOW)
check("a closure that names none of our places is 'elsewhere'", (len(f["shut"]), len(f["elsewhere"])), (0, 1))

f = c.on_pass(d, {"hwy": "SR 267", "words": ["*"]}, NOW)
check("'*' keeps every statement", (len(f["said"]), c.label(f, "SR 267")), (1, ""))

check("old text is not now", c.on_pass(d, DONNER, datetime(2026, 12, 22, 8, 30, tzinfo=timezone.utc)), None)
check("highway not on the page", c.on_pass(d, {"hwy": "I 5", "words": ["*"]}, NOW), None)
check("nothing loaded", c.on_pass(None, DONNER, NOW), None)
check("page without its time", c.parse("<h3>I 80</h3><p>x</p>", TZ)["t"], 0)

for said, want in [("Eastbound traffic is closed from Colfax to Truckee", True), ("Is closed for the winter", True),
                   ("The right lane is closed at Kingvale", False), ("The Kingvale off-ramp is closed", False),
                   ("Is closed 24 hrs a day from Colfax to Truckee", True), ("Is closed from 2300 hrs to 0500 hrs", False),
                   ("Eastbound traffic is being held at Applegate", False), ("The rest area is closed", False)]:
    check(said, c.shut({"said": said}), want)

# Road pages (D41 on the 8 California road pages, 2026-12-22): every highway of the page, winter gates apart
SR89 = """<h3>SR 89</h3>
<p>
<strong>[IN THE CENTRAL CALIFORNIA AREA &amp; SIERRA NEVADA]</strong><br />
Is closed from the Jct of US 395 (Mono Co) to the Jct of SR 4 /Monitor Pass/ (Alpine Co) - For the Winter - Motorists are advised
to use an alternate route
</p>
<p>
<strong>[IN THE NORTHERN CALIFORNIA AREA]</strong><br />
Chains are required on all vehicles except 4-wheel-drive vehicles with snow tires on all 4 wheels from Bliss State Park (El Dorado
Co) to Truckee (Nevada Co)
</p>
"""
d2 = c.parse(page(I80 + US50 + SR267 + SR89), TZ)
f = c.on_pass(d2, {"hwy": "SR 89", "words": ["McCloud", "Mt Shasta"]}, NOW)
check("a gate shut for the winter elsewhere is not 'elsewhere' (Snowmans Hill, 12-22)", f["elsewhere"], [])
check("winter", (c.winter({"said": "Is closed from A to B - For the Winter"}), c.winter({"said": "Is closed from A to B - Due to a crash"})),
      (True, False))
TAHOE = [{"hwy": "I 80", "words": ["Colfax", "Truckee"]}, {"hwy": "US 50", "words": ["Meyers"]}, {"hwy": "SR 89", "words": ["*"]}]
r = c.on_road(d2, TAHOE, NOW)
check("road: closures now", [(x["hwy"], x["way"]) for x in r["shut"]], [("I 80", "eastbound")])
check("road: winter apart", [x["hwy"] for x in r["winter"]], ["SR 89"])
check("road: elsewhere keeps its highway", [x["hwy"] for x in r["elsewhere"]], ["US 50"])
check("road label", c.road_label(r), "I-80 closed eastbound, Colfax to the Nevada State Line")
check("road label: winter only gives none", c.road_label(c.on_road(d2, [{"hwy": "SR 89", "words": ["*"]}], NOW)), "")
check("road: one highway missing -> None", c.on_road(d2, TAHOE + [{"hwy": "SR 28", "words": ["*"]}], NOW), None)
check("road: old -> None", c.on_road(d2, TAHOE, datetime(2026, 12, 22, 8, 30, tzinfo=timezone.utc)), None)
r = c.on_road(d2, [{"hwy": "I 80", "words": ["Colfax"]}, {"hwy": "US 50", "words": ["Pollock Pines"]}], NOW)
check("road label, two highways", c.road_label(r), "I-80 and US 50 closed in places")
check("stretch, Caltrans's county and slashes tidied", c.stretch({"said": "Is closed from the Jct of US 395 (Mono Co) to the Jct of SR 4 /Monitor Pass/ (Alpine Co) - For the Winter"}),
      "the Jct of US 395 to the Jct of SR 4 (Monitor Pass)")
check("stretch, set hours give none", c.stretch({"said": "Is closed from 2200 hrs to 0600 hrs from Kyburz to Strawberry"}), "")
check("route names", [c.route(h) for h in ("I 80", "I 5", "US 50", "SR 89")], ["I-80", "I-5", "US 50", "SR 89"])

# Closed to some vehicles only (I-80 at Mogul, 2026-12-27 02:15 AM: the I-80 California page, Lake Tahoe page and home board said
# 'I-80 closed westbound' / 'Road closed? Yes' while cars went over Donner on R-2)
MOGUL = ("Is closed to westbound single drive axle tractor-semitrailers towing double trailers at 5 mi west of Reno /at Mogul/ "
         "(Washoe Co) - Due to snow - Single drive axle tractor-semitrailers towing doubles are being turned around")
for said, want in [(MOGUL, (False, True)), ("Is closed to vehicles towing trailers from Colfax to Truckee", (False, True)),
                   ("Is closed to trucks and RVs from Kyburz to Meyers - Due to high winds", (False, True)),
                   ("Westbound traffic is closed to all commercial vehicles at Truckee", (False, True)),
                   ("Is closed to all traffic from Colfax to Truckee", (True, False)),
                   ("Is closed to through traffic from Kyburz to Meyers", (True, False)),
                   ("Is closed to westbound traffic from Colfax to Truckee - Due to trucks spinning out", (True, False)),
                   ("Is closed to all vehicles from Colfax to Truckee", (True, False)),
                   ("Is closed to motorists from A to B - Due to an overturned truck", (True, False)),
                   ("Is closed from Colfax to Truckee - Due to jackknifed trailers", (True, False)),
                   ("Is closed to trucks from 2200 hrs to 0500 hrs at Kingvale", (False, False)),
                   ("Is closed to big rig trucks at Truckee", (False, True)),
                   # reviewer 2026-12-27: a truck that caused a full closure is not the class it is closed to
                   ("Is closed to all eastbound and westbound traffic due to an overturned truck", (True, False)),
                   ("Is closed to eastbound and westbound traffic, trucks are being turned around", (True, False)),
                   ("Is closed to both directions of traffic due to an overturned truck", (True, False)),
                   ("Is closed to all vehicular traffic due to an overturned truck", (True, False)),
                   ("Is closed to all non-emergency traffic due to a jackknifed truck", (True, False)),
                   ("Is closed to through-traffic due to a jackknifed truck", (True, False)),
                   ("Is closed to vehicles due to a jackknifed tractor-semitrailer", (True, False)),
                   ("Is closed to all motor vehicles due to jackknifed trucks", (True, False)),
                   ("Is closed to the motoring public due to a truck fire", (True, False)),
                   ("Is closed to public traffic due to a truck fire", (True, False)),
                   ("Is closed to all except emergency vehicles due to a jackknifed truck", (True, False)),
                   ("Is closed to vehicles towing trailers and to all other traffic", (True, False)),
                   ("Is closed to trucks and to all other traffic from A to B", (True, False)),
                   ("Is closed to passenger vehicles and trucks from A to B", (True, False)),
                   ("Is closed to cars and trucks from A to B", (True, False)),
                   ("Is closed to all vehicles towing trailers from A to B", (False, True)),
                   ("Is closed to all commercial vehicles at Truckee", (False, True)),
                   ("Is closed to all but trucks with chains", (True, False)),
                   ("Is closed to all but escorted commercial vehicles", (True, False)),
                   ("Is closed to everything but escorted trucks", (True, False)),
                   ("Is closed to every vehicle including trucks", (True, False)),
                   ("Is closed to all users including trucks", (True, False)),
                   ("Is closed to any vehicle or truck", (True, False)),
                   ("Is closed to vehicles and trucks", (True, False)),
                   ("Is closed to trucks and vehicles", (True, False)),
                   ("Is closed to all eastbound vehicles and trucks", (True, False)),
                   ("Is closed to light vehicles and trucks", (True, False)),
                   ("Is closed to all trucks and buses and everybody", (True, False)),
                   ("Is closed to trucks and anyone", (True, False)),
                   # reviewer P3 2026-12-27: a comma list naming cars is every car; a capitalised class word is a place
                   ("Is closed to trucks, cars and buses from A to B", (True, False)),
                   ("Is closed to trucks, buses, and passenger vehicles at Truckee", (True, False)),
                   ("Is closed to trucks, light vehicles and RVs", (True, False)),
                   ("Is closed to trailers, motorhomes and RVs from Kyburz to Meyers", (False, True)),
                   ("Is closed to trucks, traffic is being turned around at Truckee", (True, False)),
                   ("Is closed to trucks, and to all westbound traffic", (True, False)),
                   ("Is closed to trucks, and all traffic is being held at Kingvale", (True, False)),
                   ("Is closed to trucks, pickups, cars and buses", (True, False)),
                   ("Is closed to trucks, all vehicles are being turned around", (True, False)),
                   ("Is closed to trucks, and closed to all vehicles at X", (True, False)),
                   ("Is closed to trucks, commercial vehicles and RVs from A to B", (False, True)),
                   ("Is closed to trucks, chains required for others", (False, True)),
                   ("Is closed to trucks, 5 mi west of Reno", (False, True)),
                   ("Is closed to Commercial Row", (True, False)),
                   ("Is closed to Trailer Park Rd - Due to a crash", (True, False)),
                   ("Is closed to RVs from A to B", (False, True)),
                   # live 2026-12-31 11:20 AM: the direction after "closed"; Donner and the I-80 page read "I-80 closed" while cars went on R-2
                   ("Is closed eastbound to all tractor-semitrailer combinations from Applegate (Placer Co) to the Nevada State Line - Due to traction concerns", (False, True)),
                   ("Is closed westbound to vehicles towing trailers at Truckee", (False, True)),
                   ("Is closed eastbound to all traffic at Applegate", (True, False)),
                   ("Is closed eastbound to traffic from Colfax to Truckee", (True, False)),
                   ("Is closed eastbound to trucks and to all other traffic", (True, False)),
                   ("Is closed eastbound from Applegate (Placer Co) to the Nevada State Line - Due to spinouts", (True, False)),
                   ("Is closed eastbound towards Truckee", (True, False)),
                   # reviewer P3 2026-12-31: all traffic stopped after a dash is a closure; a class stopped after it is not
                   ("Is closed eastbound to trucks - Traffic is being held at Applegate", (True, False)),
                   ("Is closed to trucks - All westbound traffic is being held at Kingvale", (True, False)),
                   ("Is closed to trucks - Motorists are being turned around at Truckee", (True, False)),
                   ("Is closed to trucks - Due to snow - Traffic is being diverted to SR 20", (True, False)),
                   ("Is closed to trucks; vehicles are being stopped at Colfax", (True, False)),
                   ("Is closed to trucks - Due to snow - Trucks are being held at Applegate", (False, True)),
                   ("Is closed to trucks - Truck traffic is being held at Applegate", (False, True)),
                   ("Is closed to trucks - Commercial vehicles are being turned around", (False, True)),
                   ("Is closed to vehicles towing trailers - Vehicles towing trailers are being held at Truckee", (False, True)),
                   # reviewer P3 2026-12-31 (2nd look): short holds are delays; 'Vehicles' after a vehicles class is that class; more ways to say all traffic
                   ("Is closed to trucks - Traffic is being held intermittently for avalanche control", (False, True)),
                   ("Is closed to trucks - Traffic is being held for up to 30 minutes for snow removal", (False, True)),
                   ("Is closed to vehicles towing trailers from Colfax to Truckee. Vehicles are being turned around at Colfax", (False, True)),
                   ("Is closed to vehicles towing trailers - Due to wind - Vehicles are being held at Truckee", (False, True)),
                   ("Is closed to vehicles towing trailers - All vehicles are being held at Truckee", (True, False)),
                   ("Is closed to trucks - All traffic is currently being held at Kingvale", (True, False)),
                   ("Is closed to trucks - Traffic will be held at Kingvale", (True, False)),
                   ("Is closed to trucks - Through traffic is being held at Kingvale", (True, False)),
                   ("Is closed to trucks - Traffic in both directions is being held", (True, False)),
                   ("Is closed to trucks - Eastbound and westbound traffic is being held", (True, False)),
                   ("Is closed to trucks - Passenger vehicles are being held at Colfax", (True, False)),
                   ("Is closed to trucks - Traffic is being held at 5 mi. west of Truckee intermittently for avalanche control", (False, True)),
                   ("Is closed to trucks - Intermittently, traffic is being held for avalanche control", (False, True)),
                   ("Is closed to trucks - Traffic is being held for up to 1 hour", (False, True)),
                   ("Is closed to trucks - Traffic is being held for 1 hr", (False, True)),
                   ("Is closed to trucks - Traffic is being held for approximately 20 minutes at a time", (False, True)),
                   ("Is closed to trucks - Traffic is being held in 30 minute intervals", (False, True)),
                   ("Is closed to trucks - Traffic is being held at Kingvale, intermittent delays west of Truckee", (True, False))]:
    check(f"some: {said[:50]}", (c.shut({"said": said}), c.some({"said": said})), want)
I80M = I80.replace("</p>\n</p>", f"</p>\n<p>\n{MOGUL}\n</p>\n</p>")
d3 = c.parse(page(I80M.replace("Is closed from Colfax (Placer Co) to the Nevada State Line - Due to spin outs - Motorists are advised to use an alternate route",
                               "Chains are required from Colfax to the Nevada State Line")), TZ)
r3 = c.on_road(d3, [{"hwy": "I 80", "words": ["Colfax", "Truckee", "Mogul"]}], NOW)
check("road: Mogul doubles only -> no closure, 'some' kept", (r3["shut"], [x["way"] for x in r3["some"]], c.road_label(r3)), ([], ["westbound"], ""))
f = c.on_pass(d3, DONNER, NOW)
check("pass: Mogul doubles only is not 'elsewhere' nor a closure", (f["shut"], f["elsewhere"], c.label(f, "I-80")), ([], [], ""))

# what the road page says (build_site.road_closures_html)
from types import SimpleNamespace  # noqa: E402
import build_site as b  # noqa: E402
b.REPORTS = SimpleNamespace(fetched=NOW)
LCS = {"now": [], "planned": [], "ok": True, "t": NOW}
r = c.on_road(d2, TAHOE, NOW)
top, rest = b.road_closures_html({"lcs": []}, LCS, False, r)
check("road page: a closure in the highway text is the first answer", ("<strong>Yes</strong>" in top, "I-80 eastbound: \u201cIs closed from Colfax" in top), (True, True))
calm = c.on_road(d2, [{"hwy": "SR 267", "words": ["*"]}, {"hwy": "SR 89", "words": ["*"]}], NOW)
top, rest = b.road_closures_html({"lcs": []}, LCS, False, calm)
check("road page: none now -> 'names none either', winter named", (top, "names none either besides the winter closure." in rest, "may not be on it" in rest),
      ("", True, False))
top, rest = b.road_closures_html({"lcs": []}, LCS, False, None)
check("road page: text not loaded keeps the QuickMap advice", "may not be on it" in rest, True)
top, rest = b.road_closures_html({"lcs": []}, None, False, calm)
check("road page: lane list missing, text loaded", ("No closure listed" in rest, "names no closure on the roads this page covers" in rest), (True, True))
top, rest = b.road_closures_html({"lcs": []}, None, False, r)
check("road page: lane list missing, text closes", ("<strong>Yes</strong>" in top, rest), (True, ""))
away = c.on_road(d2, [{"hwy": "US 50", "words": ["Meyers"]}], NOW)
top, rest = b.road_closures_html({"lcs": []}, LCS, False, away)
check("road page: a closure elsewhere is named, never 'none'", ("lists a closure elsewhere: US 50: \u201cIs closed from Placerville" in rest, "none either" in rest), (True, False))

top, rest = b.road_closures_html({"lcs": []}, LCS, False, r3)
check("road page: closed to some vehicles is its own row, not 'Road closed? Yes'",
      (top, "<dt>Closed to some vehicles</dt>" in rest, "I-80 westbound: \u201cIs closed to westbound single drive axle" in rest,
       "names no closure to other traffic" in rest, "<strong>Yes</strong>" in rest), ("", True, False, True, False))
check("road page: way word not repeated", "I-80: \u201cIs closed to westbound single" in rest, True)
top, rest = b.road_closures_html({"lcs": []}, None, False, r3)
check("road page: lane list missing, some vehicles still named", ("No closure listed" in rest, "Closed to some vehicles" in rest), (True, True))
# a full closure and a closure to some vehicles on the same road (Lake Tahoe and I-80 CA, 2026-12-31: I-80 closed Colfax to the
# Nevada line, and closed to tractor-semitrailers from Applegate): the some-vehicles row must not say 'no closure to other traffic'
rm = c.on_road(c.parse(page(I80M), TZ), [{"hwy": "I 80", "words": ["Colfax", "Truckee", "Mogul"]}], NOW)
top, rest = b.road_closures_html({"lcs": []}, LCS, False, rm)
check("road page: full closure + some vehicles -> the some row points to the closures above",
      (bool(rm["shut"]), bool(rm["some"]), "<strong>Yes</strong>" in top, "<dt>Closed to some vehicles</dt>" in rest,
       "names no closure to other traffic" in top + rest, "Full closures are listed above" in rest),
      (True, True, True, True, False, True))
top, rest = b.road_closures_html({"lcs": []}, None, False, rm)
check("road page: lane list missing, full closure + some vehicles",
      ("<strong>Yes</strong>" in top, "names no closure to other traffic" in top, "Full closures are listed above" in top), (True, False, True))
FULL0 = {"rank": 0, "work": "Emergency Work", "road": "SR 89", "near": "near Emerald Bay", "dirs": [], "lanes": set(), "of": 2, "from": "Eagle Point",
         "to": "Rubicon Point", "gate": "", "mp": [17.5, 7.6], "start": NOW, "end": None, "delay": 0, "shifts": False, "at": []}
lane = {"now": [FULL0], "planned": [], "ok": True, "t": NOW}
top, rest = b.road_closures_html({"lcs": []}, lane, False, r3)
check("road page: lane-list full closure + some vehicles (no highway-text closure)",
      ("<strong>Yes</strong>" in top, "names no closure to other traffic" in rest, "Full closures are listed above" in rest), (True, False, True))
top, rest = b.road_closures_html({"lcs": []}, LCS, True, r3)
check("road page: closed checkpoints + some vehicles -> the some row points to the checkpoints",
      ("Yes, see the closed checkpoints above" in rest, "names no closure to other traffic" in rest, "Closed checkpoints are listed above" in rest),
      (True, False, True))
top, rest = b.road_closures_html({"lcs": []}, None, True, r3)
check("road page: lane list missing, closed checkpoints + some vehicles", ("Yes, see the closed checkpoints above" in rest,
      "Closed checkpoints are listed above" in rest), (True, True))

# a closed chain-control checkpoint beside a winter gate: 'Yes', never 'Only for the winter' (SR 89 2026-12-28: Emerald Bay
# checkpoints 'Closed to traffic', Monitor Pass gates on the lane closure list; the page said 'Road closed? Only for the winter')
GATE = {"rank": 0, "work": "Winter Closure", "road": "SR 89", "near": "near Monitor Pass", "dirs": [], "lanes": set(), "of": 2, "from": "Closure Gate",
        "to": "", "gate": "", "mp": [17.5, 7.6], "start": NOW, "end": None, "delay": 0, "shifts": False, "at": []}
C89 = {"lcs": [{"route": "SR-89", "name": "SR 89"}]}
WINTER = {"now": [GATE], "planned": [], "ok": True, "t": NOW}
top, rest = b.road_closures_html(C89, WINTER, True, calm)
check("road page: closed checkpoint + winter gate -> Yes, gate in its own row",
      (top, "<strong>Yes, see the closed checkpoints above</strong>" in rest, "Only for the winter" in rest,
       "<dt>Closed for the winter</dt>" in rest, "Closure Gate" in rest, "besides the winter closure below." in rest,
       "chain-control checkpoints say so, but its lane closure list, updated" in rest), ("", True, False, True, True, True, True))
top, rest = b.road_closures_html(C89, {**WINTER, "now": [GATE, GATE]}, True, calm)
check("road page: two gates -> 'closures'", "besides the winter closures below." in rest, True)
top, rest = b.road_closures_html(C89, LCS, True, calm)
check("road page: closed checkpoint alone says where 'Yes' comes from", (top, "<strong>Yes, see the closed checkpoints above</strong>" in rest,
      "checkpoints say so, but its lane closure list" in rest, "Closed for the winter" in rest, "besides" in rest.split("highway report")[0]),
      ("", True, True, False, False))
top, rest = b.road_closures_html(C89, WINTER, False, calm)
check("road page: winter gate alone still 'Only for the winter'", ("<strong>Only for the winter</strong>" in rest, "Yes" in rest), (True, False))

top, rest = b.road_closures_html(C89, {**LCS, "ok": False}, True, None)
check("road page: closed checkpoint, part of the list missing, text not loaded", ("<strong>Yes, see the closed checkpoints above</strong>" in rest,
      "covers in the part that loaded. Part of the list did not load" in rest, "may not be on it" in rest), (True, True, True))

# a chain rule in the highway text while the checkpoints near the pass say none (Fredonyer 2026-12-28 6:02 AM: the page said
# 'No chain controls now' and 'Do I need chains? None reported' over Caltrans's "Chains or snow tires are required from 5.1 mi west
# of Susanville ...")
SR36 = """<h3>SR 36</h3>
<p>
<strong>[IN THE NORTHERN CALIFORNIA AREA]</strong><br />
Chains or snow tires are required from 5.1 mi west of Susanville to 3 mi west of the Jct of US 395 (Lassen Co)
</p>
<p>
Chains are required on all trucks towing trailers from Westwood to Susanville (Lassen Co)
</p>
<p>
Chains or snow tires are required from 2300 hrs to 0500 hrs from Westwood to Susanville (Lassen Co)
</p>
"""
d4 = c.parse(page(SR36 + I80 + SR267), TZ)
FRED = {"hwy": "SR 36", "words": ["Westwood", "Susanville", "Fredonyer"]}
f = c.on_pass(d4, FRED, NOW)
check("chains: every-vehicle rule only (not trucks, not set hours)", [x["said"][:30] for x in f["chains"]], ["Chains or snow tires are requir"[:30]])
for said, want in [("Chains are required on all vehicles except 4-wheel-drive vehicles with snow tires on all 4 wheels from A to B", True),
                   ("Chains are required on all vehicles from A to B", True), ("Chains or snow tires are required from A to B", True),
                   ("No chain controls are in effect", False), ("Chains are required on all trucks from A to B", False),
                   ("Please research chain control locations", False),
                   ("Chains are required on all vehicles towing trailers from A to B", False),
                   ("Chains are required on all vehicles over 10,000 lbs from A to B", False)]:
    check(f"chains? {said[:40]}", c.chains({"said": said}), want)
check("donner: the R-2 rule in the text is a chain rule", [x["way"] for x in c.on_pass(d, DONNER, NOW)["chains"]], ["westbound"])


def fred(**kw):
    st = {"road": "No chain controls are in effect at this time.", "weather": "", "temp": "", "restrictions": [], "updated": None,
          "chain_points": 0, "label": "No chain controls now", "cc_top": "", "cc_watch": "", "cc_rule": "", "cc_places": "", "cc_none":
          "No chain controls are in effect at this time.", "cc_stops": [], "level": "clear", "lcs": dict(LCS, road="SR 36"),
          "hw": dict(f, route="SR 36")}
    st.update(kw)
    return st


st = fred()
check("hw_chain_rule applies", (b.hw_chain_rule(st, "SR 36"), st["label"], st["level"]), (True, "Chains on part of SR 36", "caution"))
rows = {q: (a, dd) for q, a, dd in b.answers(st, st["level"], "CA")[0]}
check("answer: on part of SR 36, never 'None reported'", rows["Chains?"][0], "On part of SR 36")
check("detail: Caltrans's words and its checkpoints'", rows["Chains?"][1],
      "Caltrans\u2019s highway report, as of 10:17 PM: \u201cChains or snow tires are required from 5.1 mi west of Susanville to 3 mi west "
      "of the Jct of US 395 (Lassen Co)\u201d. Its chain-control checkpoints near this pass: \u201cNo chain controls are in effect at this time\u201d")
line = b.status_line(st, st["level"], "CA", TZ, rows["Chains?"][0])
check("status line: whose words, the quote under the label",
      ("Chains on part of SR 36" in line, "no chain controls at its checkpoints near the pass" in line, "chains on part of" in line,
       "Caltrans highway report, as of 10:17 PM: \u201cChains or snow tires" in line), (True, True, False, True))
check("board/home: not 'chains required at' the pass", b.chain_line([({"name": "Fredonyer Pass", "state": "CA"}, st, st["level"])]),
      '<p class="board-intro__chains">Chain or traction-tire rules or advice at 1 pass.</p>')
for kw, want in [({"cc_top": "R-1", "level": "snowice", "label": "Chain controls R-1"}, ("Chain controls R-1", "snowice")),
                 ({"cc_stops": [("All traffic held", "x", ["Kingvale"])], "level": "snowice", "label": "All traffic held"}, ("All traffic held", "snowice")),
                 ({"level": "closed", "label": "SR 36 closed"}, ("SR 36 closed", "closed"))]:
    st = fred(**kw)
    check(f"a checkpoint's own answer stands: {want[0]}", (b.hw_chain_rule(st, "SR 36"), st["label"], st["level"], "hw_chains" in st),
          (False, *want, False))
st = fred(level="caution", label="No restrictions, watch for snow", cc_watch="Watch for snow")
check("watch for snow: the text's chain rule is the label, the watch stays under snow", (b.hw_chain_rule(st, "SR 36"), st["label"],
      b.answers(st, "caution", "CA")[0][1][1], b.answers(st, "caution", "CA")[0][2][1]), (True, "Chains on part of SR 36", "On part of SR 36", "Possible"))
st = fred(level="unknown", label=None, cc_none="")
b.hw_chain_rule(st, "SR 36")
check("no R-0 row: never 'no chain controls at its checkpoints'", "at its checkpoints" in b.status_line(st, st["level"], "CA", TZ, "On part of SR 36"), False)
check("history key keeps the exact answer, not 'Required'", b.chain_key("On part of SR 36"), "On part of SR 36")
st = fred(hw=dict(c.on_pass(d4, {"hwy": "SR 36", "words": ["Nowhere"]}, NOW), route="SR 36"))
check("no chain statement on the stretch: unchanged", (b.hw_chain_rule(st, "SR 36"), st["label"], b.answers(st, "clear", "CA")[0][1][1]),
      (False, "No chain controls now", "None reported"))


# the direction after "closed" (Caltrans 2026-12-31: 'Is closed eastbound to all tractor-semitrailer combinations ...'): a full closure
# written that way says which way, never a bare 'I-80 closed' for both directions
EAST = {"said": "Is closed eastbound from Applegate (Placer Co) to the Nevada State Line - Due to spinouts", "way": "", "hwy": "I 80"}
check("road label: direction after 'closed'", c.road_label({"shut": [EAST]}), "I-80 closed eastbound, Applegate to the Nevada State Line")
check("pass label: direction after 'closed'", c.label({"shut": [EAST]}, "I-80"), "I-80 closed eastbound")
check("said_way both sides", [c.said_way(s) for s in ("Westbound traffic is closed at X", "Is closed southbound at X", "Is closed from A to B",
                                                       "Is closed to eastbound traffic")], ["west", "south", "", ""])
# reviewer P2: a second direction or 'both' means no one direction (a headline must never tell the other side it is open)
check("said_way two directions", [c.said_way(s) for s in ("Is closed eastbound and westbound from Applegate (Placer Co) to the Nevada State Line",
                                                          "Is closed westbound/eastbound from A to B", "Is closed eastbound from A to B and westbound from C to D",
                                                          "Is closed eastbound from A to B in both directions", "Eastbound and westbound traffic is closed at X")],
      ["", "", "", "", ""])
TWO = {"said": "Is closed eastbound and westbound from Applegate (Placer Co) to the Nevada State Line", "way": "", "hwy": "I 80"}
check("labels: both directions", (c.road_label({"shut": [TWO]}), c.label({"shut": [TWO]}, "I-80")),
      ("I-80 closed, Applegate to the Nevada State Line", "I-80 closed"))

# the live I-80 statement (2026-12-31 12:09 PM PST) on Donner's page and an I-80 road page: no closure, kept as 'some'
TRUCKS = ("Is closed eastbound to all tractor-semitrailer combinations from Applegate (Placer Co) to the Nevada State Line - Due to "
          "traction concerns")
d4 = c.parse(page(I80.replace("Is closed from Colfax (Placer Co) to the Nevada State Line - Due to spin outs - Motorists are advised to use an alternate route",
                              TRUCKS)), TZ)
f = c.on_pass(d4, DONNER, NOW)
check("pass: trucks-only eastbound is quoted, never a closure", (len(f["said"]) >= 1, f["shut"], f["elsewhere"], c.label(f, "I-80")),
      (True, [], [], ""))
r4 = c.on_road(d4, [{"hwy": "I 80", "words": ["Colfax", "Truckee", "Applegate", "Nevada State Line"]}], NOW)
check("road: trucks-only eastbound -> 'some', no headline", (r4["shut"], len(r4["some"]), c.road_label(r4)), ([], 1, ""))


# the 'none' sentences after the lane-closure answer say 'all traffic' / 'full' while a some-vehicles closure is quoted (2026-12-31)
import build_site as b  # noqa: E402
hw = dict(f, route="I-80")
check("pass: hw_none with trucks-only", b.hw_none({"hw": hw}).split(", ", 2)[2],
      "names no closure to all traffic near this pass either, only to some vehicles (its words below). Check QuickMap right before you drive.")
plain = dict(hw, said=[x for x in hw["said"] if not c.some(x)])
check("pass: hw_none without one", "names no closure near this pass either" in b.hw_none({"hw": plain}), True)
check("road: hw_road_none with trucks-only", ("names no full closure either" in b.hw_road_none(r4, "QuickMap"),
                                               "names no full closure on the roads" in b.hw_road_none(r4, "QuickMap", either=False)), (True, True))
r5 = dict(r4, some=[])
check("road: hw_road_none without one", ("names none either" in b.hw_road_none(r5, "QuickMap"),
                                          "names no closure on the roads" in b.hw_road_none(r5, "QuickMap", either=False)), (True, True))

# Caltrans's start stamp (I-80, 2026-12-31 2:04 PM PST): "at 1332 hrs on 12/31/26" is when the closure began, not set hours; it was
# read as a nightly closure, so Lake Tahoe's headline named only SR 89 and the I-80 page and Donner never said I-80 was closed by it
STAMP = ("Is closed from Colfax (Placer Co) to the Nevada State line at 1332 hrs on 12/31/26 - Due to spinouts - Motorists are "
         "advised to use an alternate route")
for said, want in [(STAMP, True), ("Is closed from Colfax to Truckee at 0915 hrs on 1/2/2027 - Due to a crash", True),
                   ("Is closed from Colfax to Truckee since 1332 hrs on 12/31/26", True),
                   ("Is closed from 2200 hrs to 0600 hrs from Kyburz to Strawberry (El Dorado Co)", False),
                   ("Is closed from 2200 hrs to 0600 hrs on 12/31/26 from Kyburz to Strawberry", False),
                   ("Is closed nightly from Kyburz to Strawberry at 2200 hrs on 12/31/26", False),
                   ("The westbound connector is closed at 1332 hrs on 12/31/26", False)]:
    check(f"stamp: shut({said[:60]})", c.shut({"said": said}), want)
check("stamp: started", c.started({"said": STAMP}, c.PT), datetime(2026, 12, 31, 13, 32, tzinfo=c.PT))
check("stamp: none", c.started({"said": "Is closed from 2200 hrs to 0600 hrs"}, c.PT), None)
check("stamp: impossible time", c.started({"said": "Is closed at 2475 hrs on 12/31/26"}, c.PT), None)
check("stamp: stretch", c.stretch({"said": STAMP}), "Colfax to the Nevada State line")
check("stamp: chains with a stamp", c.chains({"said": "Chains or snow tires are required from Colfax to Truckee at 1332 hrs on 12/31/26"}), True)
check("stamp: trucks-only with a stamp stays 'some'",
      (c.some({"said": TRUCKS + " at 1100 hrs on 12/31/26"}), c.shut({"said": TRUCKS + " at 1100 hrs on 12/31/26"})), (True, False))
LIVE = """<h3>I 80</h3>
<p>
<strong>[IN THE NORTHERN CALIFORNIA AREA &amp; SIERRA NEVADA]</strong><br />
Is closed to all tractor-semitrailer combinations from Applegate (Placer Co) to the Nevada State Line - Due to traction concerns
</p>
<p>
Is closed from Colfax (Placer Co) to the Nevada State line at 1332 hrs on 12/31/26 - Due to spinouts - Motorists are advised to use an alternate route
</p>
"""
d6 = c.parse(page(LIVE, "Thursday, December 31st, 2026 at 2:04 PM"), TZ)
NOW6 = datetime(2026, 12, 31, 22, 16, tzinfo=timezone.utc)
f6 = c.on_pass(d6, DONNER, NOW6)
check("stamp: Donner closed by it", ([x["said"][:20] for x in f6["shut"]], c.label(f6, "I-80")), (["Is closed from Colfa"], "I-80 closed"))
r6 = c.on_road(d6, [{"hwy": "I 80", "words": ["Colfax", "Truckee", "Applegate", "Nevada State Line"]}], NOW6)
check("stamp: I-80 road headline", (c.road_label(r6), len(r6["some"])), ("I-80 closed, Colfax to the Nevada State line", 1))
d7 = c.parse(page(LIVE.replace("1332 hrs", "1430 hrs"), "Thursday, December 31st, 2026 at 2:04 PM"), TZ)
f7 = c.on_pass(d7, DONNER, NOW6)
check("stamp: a start after Caltrans's own time is not closed now", (f7["shut"], f7["elsewhere"], c.label(f7, "I-80")), ([], [], ""))
d8 = c.parse(page(LIVE.replace("1332 hrs", "1410 hrs"), "Thursday, December 31st, 2026 at 2:04 PM"), TZ)
check("stamp: up to 10 min after Caltrans's time still counts", c.label(c.on_pass(d8, DONNER, NOW6), "I-80"), "I-80 closed")

# reviewer P2/P3 2026-12-31: a later stamp is no rule or some-vehicles closure now either; stamps we cannot place stay set hours
for said, want in [("Is closed from Colfax to Truckee as of 1332 hrs on 12/31/26 - Due to snow", True),
                   ("Is closed from Colfax to Truckee at 1332 hrs on 12-31-26", True),
                   ("Is closed from Colfax to Truckee at 1332hrs on 12/31/26", True),
                   ("Is closed at 2475 hrs on 12/31/26", False), ("Is closed from A to B at 1332 hrs on 13/40/26", False),
                   ("Is closed from Kyburz to Strawberry at 2200 hrs on 12/30/26 and 12/31/26 - Due to avalanche control", False),
                   ("Is closed from A to B at 2200 hrs on 12/30/26 and at 2200 hrs on 12/31/26", False)]:
    check(f"stamp: shut({said[:70]})", c.shut({"said": said}), want)
LATER = LIVE.replace("</p>\n<p>\nIs closed from Colfax", "</p>\n<p>\nChains or snow tires are required from Colfax to Truckee at 1800 hrs on 12/31/26</p>\n"
                     "<p>Is closed to vehicles towing trailers from Colfax to Truckee at 1800 hrs on 12/31/26</p>\n<p>\nIs closed from Colfax")
d9 = c.parse(page(LATER, "Thursday, December 31st, 2026 at 2:04 PM"), TZ)
f9 = c.on_pass(d9, DONNER, NOW6)
check("stamp: later chain rule and trailer closure are not now", (len(f9["said"]), f9["chains"], [x["said"][:12] for x in f9["some"]]),
      (4, [], ["Is closed to"]))
r9 = c.on_road(d9, [{"hwy": "I 80", "words": ["Colfax", "Truckee", "Applegate", "Nevada State Line"]}], NOW6)
check("stamp: road 'some' leaves the later one out", [x["said"][:30] for x in r9["some"]], ["Is closed to all tractor-semit"])
d10 = c.parse(page(LATER.replace("1800 hrs", "1300 hrs"), "Thursday, December 31st, 2026 at 2:04 PM"), TZ)
f10 = c.on_pass(d10, DONNER, NOW6)
check("stamp: an earlier stamp keeps the rule and the trailer closure", (len(f10["chains"]), len(f10["some"])), (1, 2))

# Lake Tahoe 2026-12-31: the lane list had SR 89 near Emerald Bay; the highway text also I-80, US 50 and SR 267
def lane(road, near="near Emerald Bay", rank=0):
    return {"road": road, "near": near, "dirs": "", "rank": rank, "gate": "", "end": None, "work": "Emergency Work"}
lanes = {"now": [lane("SR 89")], "ok": True}
hw4 = {"shut": [{"hwy": h, "way": "", "said": "Is closed from A to B"} for h in ("US 50", "SR 89", "SR 267", "I 80")]}
check("area: lane list + 3 more roads", b.area_shut_label(lanes, hw4), "4 roads closed in places")
check("area: same road in both, a stretch without the lane list's place", b.area_shut_label(lanes, {"shut": [hw4["shut"][1]]}), "SR 89 closed in places")
check("area: same road in both, no stretch, keeps the lane list's place", b.area_shut_label(lanes, {"shut": [dict(hw4["shut"][1], said="Is closed at Emerald Bay")]}),
      "SR 89 closed near Emerald Bay")
check("area: one more road, each in its own words", b.area_shut_label(lanes, {"shut": [hw4["shut"][3]]}), "SR 89 closed near Emerald Bay; I-80 closed, A to B")
# Lake Tahoe 2026-12-31 8:09 PM: 'SR 89 and I-80 closed in places' while I-80 was shut from Colfax to the Nevada State line
TAHOE = {"shut": [{"hwy": "I 80", "way": "", "said": "Is closed from Colfax (Placer Co) to the Nevada State line at 1332 hrs on 12/31/26 - Due to spinouts - "
                   "Motorists are advised to use an alternate route"},
                  {"hwy": "SR 89", "way": "", "said": "Is closed from Emerald Bay to Bliss Park (El Dorado Co) - Due to snow - Motorists are advised to use an alternate route"}]}
check("area: Tahoe, both roads in their own words", b.area_shut_label(lanes, TAHOE), "SR 89 closed, Emerald Bay to Bliss Park; I-80 closed, Colfax to the Nevada State line")
check("area: two closures on one road keep 'in places'", b.area_shut_label(lanes, {"shut": [TAHOE["shut"][0], dict(TAHOE["shut"][0], said="Is closed from C to D")]}),
      "SR 89 and I-80 closed in places")
check("area: lane list with 2 spots on a road keeps 'in places'", b.area_shut_label({"now": [lane("SR 89"), lane("SR 89", "near Luther Pass")], "ok": True},
      {"shut": [TAHOE["shut"][0]]}), "SR 89 and I-80 closed in places")
check("area: a road both sources name with other directions keeps 'in places'", b.area_shut_label(
      {"now": [dict(lane("SR 89"), dirs=["eastbound"])], "ok": True}, {"shut": [TAHOE["shut"][0], dict(TAHOE["shut"][1], way="westbound")]}),
      "SR 89 and I-80 closed in places")
check("area: the highway text has more closures on the lane list's road", b.area_shut_label(lanes, {"shut": [TAHOE["shut"][0], TAHOE["shut"][1],
      dict(TAHOE["shut"][1], said="Is closed from Luther Pass to Meyers")]}), "SR 89 and I-80 closed in places")
check("area: too long for a headline keeps 'in places'", b.area_shut_label(lanes, {"shut": [dict(TAHOE["shut"][0],
      said="Is closed from the Junction of a very long named road (Placer Co) to the far end of another very long named road - Due to snow")]}),
      "SR 89 and I-80 closed in places")
check("area: one-way highway closure keeps its direction", b.area_shut_label(lanes, {"shut": [dict(TAHOE["shut"][0], way="eastbound", said="Is closed from Colfax to Truckee")]}),
      "SR 89 closed near Emerald Bay; I-80 closed eastbound, Colfax to Truckee")
check("area: highway text alone, two roads in their own words", b.area_shut_label(None, TAHOE),
      "I-80 closed, Colfax to the Nevada State line; SR 89 closed, Emerald Bay to Bliss Park")
check("area: highway text alone, lane list empty", b.area_shut_label({"now": [], "ok": True}, TAHOE),
      "I-80 closed, Colfax to the Nevada State line; SR 89 closed, Emerald Bay to Bliss Park")
check("area: highway text alone, two closures on one road", b.area_shut_label(None, {"shut": [TAHOE["shut"][0], dict(TAHOE["shut"][0], said="Is closed from A to B")]}),
      "I-80 closed in 2 places")
check("area: highway text alone, one road without a stretch", b.area_shut_label(None, {"shut": [TAHOE["shut"][0], dict(TAHOE["shut"][1], said="Is closed due to snow")]}),
      "I-80 and SR 89 closed in places")
# reviewer round 1: the lane list's place must be in Caltrans's words; a part without a place says nothing of where
check("area: lane list's short spot never stands for a long closure", b.area_shut_label({"now": [lane("I-80", "near Kingvale")], "ok": True}, TAHOE),
      "I-80 and SR 89 closed in places")
# reviewer round 3: a stretch in Caltrans's words never hides another closure on the lane list
check("area: lane list's other closure on the same road", b.area_shut_label({"now": [lane("SR 89", "near Meyers")], "ok": True}, TAHOE),
      "SR 89 and I-80 closed in places")
check("area: lane list with 2 spots on a road, Caltrans 1 stretch", b.area_shut_label({"now": [lane("SR 89"), lane("SR 89", "near Luther Pass")], "ok": True}, TAHOE),
      "SR 89 and I-80 closed in places")
check("area: lane 'A to B' not Caltrans's ends", b.area_shut_label({"now": [lane("I-80", "Colfax to Truckee")], "ok": True}, TAHOE),
      "I-80 and SR 89 closed in places")
check("area: lane point at one end of Caltrans's stretch", b.area_shut_label({"now": [lane("I-80", "near Kingvale")], "ok": True},
      {"shut": [dict(TAHOE["shut"][0], said="Is closed from Kingvale to the Nevada State line - Due to snow"), TAHOE["shut"][1]]}),
      "I-80 closed, Kingvale to the Nevada State line; SR 89 closed, Emerald Bay to Bliss Park")
check("area: highway text without a stretch keeps the lane list's place in its words", b.area_shut_label({"now": [lane("SR 89")], "ok": True},
      {"shut": [dict(TAHOE["shut"][1], said="Is closed at Emerald Bay (El Dorado Co) - Due to avalanche control"), {"hwy": "US 50", "way": "", "said": "Is closed from Meyers to Echo Summit"}]}),
      "SR 89 closed near Emerald Bay; US 50 closed, Meyers to Echo Summit")
check("area: lane place as a whole word in the highway text", b.area_shut_label({"now": [lane("SR 89", "near Bliss")], "ok": True},
      {"shut": [dict(TAHOE["shut"][1], said="Is closed at Bliss State Park - Due to snow"), {"hwy": "US 50", "way": "", "said": "Is closed from Meyers to Echo Summit"}]}),
      "SR 89 closed near Bliss; US 50 closed, Meyers to Echo Summit")
check("area: lane place only inside a longer word", b.area_shut_label({"now": [lane("US 50", "near Meyer")], "ok": True},
      {"shut": [{"hwy": "US 50", "way": "", "said": "Is closed at Meyers - Due to snow"}, TAHOE["shut"][1]]}), "US 50 and SR 89 closed in places")
check("area: lane place absent from the highway text", b.area_shut_label({"now": [lane("SR 89", "near Tahoma")], "ok": True},
      {"shut": [dict(TAHOE["shut"][1], said="Is closed at Emerald Bay - Due to snow"), {"hwy": "US 50", "way": "", "said": "Is closed from Meyers to Echo Summit"}]}),
      "SR 89 and US 50 closed in places")
check("area: lane spot inside the highway text's stretch", b.area_shut_label({"now": [lane("I-80", "near Colfax")], "ok": True},
      {"shut": [TAHOE["shut"][0], {"hwy": "US 50", "way": "", "said": "Is closed from Meyers to Echo Summit"}]}),
      "I-80 closed, Colfax to the Nevada State line; US 50 closed, Meyers to Echo Summit")  # Colfax is in Caltrans's words
check("area: lane spot without a place", b.area_shut_label({"now": [lane("SR 89", "")], "ok": True}, TAHOE), "SR 89 and I-80 closed in places")
check("area: lane-only road without a place", b.area_shut_label({"now": [lane("SR 89", "")], "ok": True}, {"shut": [TAHOE["shut"][0]]}),
      "SR 89 and I-80 closed in places")
check("area: 'A to B' lane spot with both ends in the highway text", b.area_shut_label({"now": [lane("SR 89", "Emerald Bay to Bliss Park")], "ok": True},
      {"shut": [TAHOE["shut"][1], {"hwy": "US 50", "way": "", "said": "Is closed from Meyers to Echo Summit"}]}),
      "SR 89 closed, Emerald Bay to Bliss Park; US 50 closed, Meyers to Echo Summit")
check("area: 'A to B' lane spot with one end missing", b.area_shut_label({"now": [lane("SR 89", "Emerald Bay to Tahoma")], "ok": True},
      {"shut": [TAHOE["shut"][1], {"hwy": "US 50", "way": "", "said": "Is closed from Meyers to Echo Summit"}]}),
      "SR 89 and US 50 closed in places")
# US 395 2027-01-02 10:11 PM PST: the lane list 'the SR 203 exit to Bridgeport', Caltrans's text 'from the Jct of SR 203 (Inyo Co) to the
# Jct of SR 182 /in Bridgeport/' (one closure) headed 'US 395 closed in places'
U395 = {"shut": [{"hwy": "US 395", "way": "", "said": "Is closed from the Jct of SR 203 (Inyo Co) to the Jct of SR 182 /in Bridgeport/ (Mono Co) - "
                  "Due to snow - Motorists are advised to use an alternate route"}]}
check("area: lane junction place matches Caltrans's 'Jct of', page names kept", b.area_shut_label({"now": [lane("US 395", "the SR 203 exit to Bridgeport")], "ok": True}, U395),
      "US 395 closed, the SR 203 exit to Bridgeport")
check("area: lane ends in the other order", b.area_shut_label({"now": [lane("US 395", "Bridgeport to the SR 203 exit")], "ok": True}, U395),
      "US 395 closed, Bridgeport to the SR 203 exit")
check("area: lane junction point keeps Caltrans's stretch", b.area_shut_label({"now": [lane("US 395", "near the SR 203 exit")], "ok": True}, U395),
      "US 395 closed, the Jct of SR 203 to the Jct of SR 182 (in Bridgeport)")
check("area: lane end not in Caltrans's stretch keeps 'in places'", b.area_shut_label({"now": [lane("US 395", "the SR 203 exit to Lee Vining")], "ok": True}, U395),
      "US 395 closed in places")
check("area: a junction place never matches a bare route number", b.area_shut_label({"now": [lane("US 395", "the SR 203 exit to Bridgeport")], "ok": True},
      {"shut": [dict(U395["shut"][0], said="Is closed from SR 203 to Bridgeport - Due to snow")]}), "US 395 closed in places")
check("area: both lane ends on one side of Caltrans's stretch keep Caltrans's words", b.area_shut_label({"now": [lane("US 395", "the SR 203 exit to Bridgeport")], "ok": True},
      {"shut": [dict(U395["shut"][0], said="Is closed from the Jct of SR 203 near Bridgeport to Lee Vining - Due to snow")]}),
      "US 395 closed, the Jct of SR 203 near Bridgeport to Lee Vining")
L395 = {"now": [lane("US 395", "the SR 203 exit to Bridgeport")], "ok": True}
def u395(said):
    return {"shut": [dict(U395["shut"][0], said=said)]}
# reviewer 2027-01-02: an end Caltrans qualifies is not the page's place; the stretch stays Caltrans's own
check("area: 'mi S of' end keeps Caltrans's stretch", b.area_shut_label(L395, u395("Is closed from the Jct of SR 203 (Inyo Co) to 5 mi S of Bridgeport (Mono Co) - Due to snow")),
      "US 395 closed, the Jct of SR 203 to 5 mi S of Bridgeport")
check("area: 'N of the Jct' end keeps Caltrans's stretch", b.area_shut_label(L395, u395("Is closed from 10 mi N of the Jct of SR 203 (Inyo Co) to Bridgeport - Due to snow")),
      "US 395 closed, 10 mi N of the Jct of SR 203 to Bridgeport")
check("area: three-part stretch never shortened", b.area_shut_label(L395, u395("Is closed from the Jct of SR 203 (Inyo Co) to Bridgeport to Walker - Due to snow")),
      "US 395 closed, the Jct of SR 203 to Bridgeport to Walker")
check("area: plain town end matches", b.area_shut_label(L395, u395("Is closed from the Jct of SR 203 (Inyo Co) to Bridgeport (Mono Co) - Due to snow")),
      "US 395 closed, the SR 203 exit to Bridgeport")
# a junction the road meets twice: SR 89's 'the SR 70 junction' (Greenville Wye) is not Caltrans's 'Jct of SR 70 /near Blairsden/'
check("area: SR 70 junction twice on SR 89 is never matched", b.area_shut_label({"now": [lane("SR 89", "the SR 70 junction to Greenville")], "ok": True},
      {"shut": [{"hwy": "SR 89", "way": "", "said": "Is closed from the Jct of SR 70 /near Blairsden/ (Plumas Co) to Greenville - Due to snow"}]}), "SR 89 closed in places")
check("area: SR 70 junction point is not Blairsden's", b.area_shut_label({"now": [lane("SR 89", "near the SR 70 junction")], "ok": True},
      {"shut": [{"hwy": "SR 89", "way": "", "said": "Is closed from the Jct of SR 70 /near Blairsden/ (Plumas Co) to Sierraville - Due to snow"}]}), "SR 89 closed in places")
check("area: junction end 'near' another town is not the page's", b.area_shut_label(L395, u395("Is closed from the Jct of SR 203 /near Lee Vining/ to Bridgeport - Due to snow")),
      "US 395 closed, the Jct of SR 203 (near Lee Vining) to Bridgeport")
check("area: mixed lane directions keep Caltrans's one-way words", b.area_shut_label({"now": [lane("US 395", "the SR 203 exit to Bridgeport"),
      dict(lane("US 395", "the SR 203 exit to Bridgeport"), dirs=["northbound"])], "ok": True}, u395("Northbound traffic is closed from the Jct of SR 203 (Inyo Co) to the Jct of SR 182 /in Bridgeport/ - Due to snow")),
      "US 395 closed northbound, the Jct of SR 203 to the Jct of SR 182 (in Bridgeport)")
check("area: one-way on both sources keeps the page names", b.area_shut_label({"now": [dict(lane("US 395", "the SR 203 exit to Bridgeport"), dirs=["northbound"])], "ok": True},
      u395("Northbound traffic is closed from the Jct of SR 203 (Inyo Co) to the Jct of SR 182 /in Bridgeport/ - Due to snow")),
      "US 395 closed northbound, the SR 203 exit to Bridgeport")
check("area: SR 203 junction in Caltrans's words on US 395", b.place_in_words("the SR 203 exit", "the Jct of SR 203 to Bridgeport", "US 395"), True)
check("area: a junction not in JCT_ONCE is never matched by name", b.place_in_words("the I-80 junction", "the Jct of I 80 to Truckee", "SR 89"), False)
check("area: another route's junction is not this one", b.place_in_words("the SR 203 exit", "the Jct of SR 2030 to Bridgeport", "US 395"), False)
check("area: a bare number is not a junction", b.place_in_words("the SR 203 exit", "the Jct of 203 to Bridgeport", "US 395"), False)
check("area: three roads stay counted", b.area_shut_label(lanes, {"shut": [TAHOE["shut"][0], {"hwy": "US 50", "way": "", "said": "Is closed from A to B"}]}),
      "3 roads closed in places")
check("area: highway text only", b.area_shut_label({"now": [], "ok": True}, {"shut": [hw4["shut"][3]]}), "I-80 closed, A to B")
check("area: lane list only", b.area_shut_label(lanes, None), "SR 89 closed near Emerald Bay")
check("area: roadwork is not a closed road", b.area_shut_label({"now": [lane("I-80", rank=2)], "ok": True}, {"shut": [hw4["shut"][1]]}), "SR 89 closed, A to B")
check("area: neither", b.area_shut_label(None, None), "")
# reviewer round 2: directions must agree; a lane row both ways is 'both'
eb = dict(lane("I-80", "near Kingvale"), dirs=["eastbound"])
check("area: lane eastbound, highway text westbound", b.area_shut_label({"now": [eb], "ok": True},
      {"shut": [{"hwy": "I 80", "way": "", "said": "Westbound I-80 is closed from Colfax to Truckee"}]}), "I-80 closed in places")
check("area: lane eastbound, highway text eastbound", b.area_shut_label({"now": [eb], "ok": True},
      {"shut": [{"hwy": "I 80", "way": "eastbound", "said": "Is closed near Kingvale"}]}), "I-80 closed eastbound near Kingvale")
check("area: lane eastbound, highway text eastbound stretch without it", b.area_shut_label({"now": [eb], "ok": True},
      {"shut": [{"hwy": "I 80", "way": "eastbound", "said": "Is closed from Colfax to Truckee"}]}), "I-80 closed in places")
check("area: lane both ways = highway text without a direction", b.area_shut_label(
    {"now": [dict(lane("SR 89"), dirs=["northbound", "southbound"])], "ok": True}, {"shut": [dict(hw4["shut"][1], said="Is closed at Emerald Bay")]}),
      "SR 89 closed near Emerald Bay")
# Highway 89 2027-01-01 05:20Z: 'SR 89 closed near Emerald Bay' while Lake Tahoe, from the same two rows, read 'SR 89 closed, Emerald
# Bay to Bliss Park': one road named by both sources takes Caltrans's stretch when the lane list's place is in its words, as two roads do
check("one road: Caltrans's stretch with the lane place in it", b.area_shut_label(lanes, {"shut": [TAHOE["shut"][1]]}),
      "SR 89 closed, Emerald Bay to Bliss Park")
check("one road: both ways = stretch", b.area_shut_label({"now": [dict(lane("SR 89"), dirs=["northbound", "southbound"])], "ok": True},
      {"shut": [TAHOE["shut"][1]]}), "SR 89 closed, Emerald Bay to Bliss Park")
check("one road: lane point at one end of the stretch", b.area_shut_label({"now": [lane("I-80", "near Kingvale")], "ok": True},
      {"shut": [dict(TAHOE["shut"][0], said="Is closed from Kingvale to the Nevada State line - Due to snow")]}), "I-80 closed, Kingvale to the Nevada State line")
check("one road: one way in both keeps it", b.area_shut_label({"now": [eb], "ok": True},
      {"shut": [{"hwy": "I 80", "way": "eastbound", "said": "Is closed from Kingvale to Truckee"}]}), "I-80 closed eastbound, Kingvale to Truckee")
check("one road: lane place not in the stretch never stands for it", b.area_shut_label({"now": [lane("I-80", "near Kingvale")], "ok": True},
      {"shut": [TAHOE["shut"][0]]}), "I-80 closed in places")
check("one road: highway text without a stretch keeps the lane list", b.area_shut_label(lanes,
      {"shut": [dict(TAHOE["shut"][1], said="Is closed at Emerald Bay (El Dorado Co) - Due to snow")]}), "SR 89 closed near Emerald Bay")
check("one road: 2 lane spots, 1 stretch keeps the lane list", b.area_shut_label({"now": [lane("SR 89"), lane("SR 89", "near Bliss Park")], "ok": True},
      {"shut": [TAHOE["shut"][1]]}), "SR 89 closed in 2 places")
check("one road: a long stretch is not cut to 'in places'", b.area_shut_label({"now": [lane("SR 89", "near Emerald Bay")], "ok": True},
      {"shut": [dict(TAHOE["shut"][1], said="Is closed from Emerald Bay to the far north end of D. L. Bliss State Park near Rubicon Point (El Dorado Co) - Due to snow")]}),
      "SR 89 closed, Emerald Bay to the far north end of D. L. Bliss State Park near Rubicon Point")
check("one road: lane row without a place beside a stretch", b.area_shut_label({"now": [lane("SR 89", "")], "ok": True}, {"shut": [TAHOE["shut"][1]]}),
      "SR 89 closed in places")
check("one road: lane place only in Caltrans's reason, not its stretch", b.area_shut_label({"now": [lane("SR 89", "near Tahoma")], "ok": True},
      {"shut": [dict(TAHOE["shut"][1], said="Is closed from Emerald Bay to Bliss Park - Traffic is being turned around at Tahoma")]}), "SR 89 closed in places")
check("two roads: lane place only in Caltrans's reason", b.area_shut_label({"now": [lane("SR 89", "near Tahoma")], "ok": True},
      {"shut": [dict(TAHOE["shut"][1], said="Is closed from Emerald Bay to Bliss Park - Traffic is being turned around at Tahoma"), TAHOE["shut"][0]]}),
      "SR 89 and I-80 closed in places")
check("one road: two lane rows at one place", b.area_shut_label({"now": [lane("SR 89"), lane("SR 89")], "ok": True}, {"shut": [TAHOE["shut"][1]]}),
      "SR 89 closed, Emerald Bay to Bliss Park")
for said, want in [("Is closed from Kyburz to Strawberry at 1140 hrs on 12/31/26, 2 mi east of Kyburz", True),
                   ("Is closed from A to B at 1140 hrs on 12/31/26 - 2 hour delays expected", True),
                   ("Is closed from A to B at 2200 hrs on 12/30/26 - 12/31/26", False)]:
    check(f"stamp: shut({said[:70]})", c.shut({"said": said}), want)
d11 = c.parse(page(LIVE.replace("1332 hrs", "1430 hrs"), "Thursday, December 31st, 2026 at 2:04 PM"), TZ)
f11 = c.on_pass(d11, DONNER, NOW6)
check("later: on_pass keeps it apart", (f11["shut"], len(f11["later"])), ([], 1))
check("later: hw_none never says none", "starts later" in b.hw_none({"hw": dict(f11, route="I-80")}), True)
r11 = c.on_road(d11, [{"hwy": "I 80", "words": ["Colfax", "Truckee", "Applegate", "Nevada State Line"]}], NOW6)
check("later: hw_road_none never says none", ("starts later" in b.hw_road_none(r11, "QuickMap"), c.road_label(r11)), (True, ""))
two89 = {"shut": [hw4["shut"][1], dict(hw4["shut"][1], said="Is closed from Picketts Jct to Luther Pass")]}
check("area: more closures on the same road than the lane list", b.area_shut_label(lanes, two89), "SR 89 closed in places")
check("area: lane list of 2 spots, highway text of 2", b.area_shut_label({"now": [lane("SR 89"), lane("SR 89", "near Luther Pass")], "ok": True}, two89),
      "SR 89 closed in 2 places")
check("area: hw without 'shut'", b.area_shut_label(lanes, {"said": []}), "SR 89 closed near Emerald Bay")
check("area: no lane list, hw on 2 roads, each in its own words", b.area_shut_label(None, {"shut": hw4["shut"][:2]}), "US 50 closed, A to B; SR 89 closed, A to B")
check("area: winter gate on the lane list is not a closed road", b.area_shut_label(
    {"now": [dict(lane("SR 89"), work="Winter Closure")], "ok": True}, {"shut": [hw4["shut"][3]]}), "I-80 closed, A to B")

# a closure from one side of the pass to the other with neither end one of its places (live US 395, 2027-01-01 2:06 PM: Deadman
# Summit's page called it 'a closure elsewhere' and headed 'Chain controls R-2' while Conway Summit said 'US 395 closed')
US395 = """<h3>US 395</h3>
<p>
<strong>[IN THE CENTRAL CALIFORNIA AREA &amp; SIERRA NEVADA]</strong><br />
Is closed from 11 mi north of Bishop (Inyo Co) to the Jct of SR 182 /in Bridgeport/ (Mono Co) - Due to snow - Motorists are advised
to use an alternate route
</p>
<p>
Chains are required on all vehicles except 4-wheel-drive vehicles with snow tires on all 4 wheels from 17 mi north of Bishop to 15
mi south of the Jct of SR 203 (Mono Co)
</p>
"""
DEADMAN = {"hwy": "US 395", "words": ["Mammoth", "Jct of SR 203", "Crestview", "Deadman", "June Lake", "SR 158", "Lee Vining", "Mono Lake"],
           "sides": [["Bishop", "Big Pine", "Independence", "Lone Pine", "Olancha"],
                     ["Bridgeport", "Jct of SR 182", "Jct of SR 108", "Walker", "Coleville", "Topaz", "Nevada State Line"]]}
NOW395 = datetime(2027, 1, 1, 22, 10, tzinfo=timezone.utc)
d395 = c.parse(page(US395, "Friday, January 1st, 2027 at 2:06 PM"), TZ)
f = c.on_pass(d395, DEADMAN, NOW395)
check("span: Bishop-to-Bridgeport closure shuts Deadman", (c.label(f, "US 395"), len(f["elsewhere"])), ("US 395 closed", 0))
check("span: the chain rule naming the Jct of SR 203 still quoted", [x["said"][:16] for x in f["said"]], ["Is closed from 1", "Chains are requi"])
check("span: without sides it is elsewhere, as before", (c.label(c.on_pass(d395, dict(DEADMAN, sides=None), NOW395), "US 395"),
      len(c.on_pass(d395, dict(DEADMAN, sides=None), NOW395)["elsewhere"])), ("", 1))
S = DEADMAN["sides"]
for said, want in [("Is closed from Bishop to Walker - Due to snow", True),
                   ("Is closed from Walker to Bishop (Inyo Co)", True),
                   ("Is closed from Big Pine to Bishop - Due to a crash", False),          # both ends south of the pass
                   ("Is closed from 20 mi north of Bishop to Bridgeport", False),         # 20 mi off Bishop: which side is unknown
                   ("Is closed from 14 mi north of Bishop to Bridgeport", True),
                   ("Is closed at Bishop", False),                                          # no stretch
                   ("Is closed from the Jct of SR 182 to Bridgeport and Bishop", False),   # an end naming both sides
                   ("Is closed from Lone Pine to the Nevada State Line at 0600 hrs on 1/1/27 - Due to snow", True),
                   ("Is closed at Big Pine - Due to flooding - Motorists traveling from Bridgeport to Bishop use SR 6", False),  # advice
                   ("Is closed from 50 miles north of Bishop to Bridgeport", False),     # distance in other words: no side
                   ("Is closed from approximately 20 mi north of Bishop to Bridgeport", False)]:
    check(f"span: {said[:60]}", c.spans({"said": said}, S), want)
check("span: no sides in config", c.spans({"said": "Is closed from Bishop to Walker"}, None), False)

# 'sides' from config for the other passes whose storm closures can start and end beyond their own places (queued 2027-01-01):
# Black Butte (I 5: Redding ... / Yreka ... Oregon State Line), Tejon (I 5: Santa Clarita ... / SR 223 ...), Hatchet (SR 299: Redding
# ... / Fall River Mills ... Alturas). Every side place is over SIDE_MI along the road from the summit, so a short offset keeps its side.
import json  # noqa: E402
CFG = {p["slug"]: p["ca_roads"] for p in json.load(open(os.path.join(os.path.dirname(__file__), "..", "config", "passes.json")))["ready"]
       if p.get("ca_roads")}
for slug, spec in CFG.items():
    sides = spec.get("sides")
    if not sides:
        continue
    flat = [w for s in sides for w in s]
    check(f"sides config {slug}: two lists, no place twice, none of its own words",
          (len(sides), len(flat) == len(set(flat)), sorted(set(flat) & set(spec["words"]))), (2, True, []))
BB, TJ, HM = CFG["black-butte-summit"]["sides"], CFG["tejon-pass"]["sides"], CFG["hatchet-mountain-pass"]["sides"]
for sides, said, want in [
        (BB, "Is closed from Redding to the Oregon State Line - Due to snow", True),
        (BB, "Is closed from the Jct of SR 299 in Redding (Shasta Co) to Yreka (Siskiyou Co) - Due to snow", True),
        (BB, "Is closed from 10 mi north of Redding to 5 mi south of Yreka", True),
        (BB, "Is closed from Redding to Anderson - Due to a crash", False),           # both ends south of the summit
        (BB, "Is closed from Yreka to the Oregon State Line", False),               # both ends north
        (BB, "Is closed from Lakehead to Dunsmuir", False),                         # Dunsmuir is a word: names() already has it
        (BB, "Is closed from Jct of SR 36 to Jct of SR 3", True),                   # SR 3 is not SR 36 (word ends)
        (BB, "Is closed from Castaic to Grapevine", False),                         # the same I 5, Tejon's places
        (BB, "Is closed from Cottonwood Creek to the Oregon State Line", False),    # the creek near Hornbrook, north (reviewer P3)
        (TJ, "Is closed from Santa Clarita to the Jct of SR 223 (Kern Co) - Due to snow", True),
        (TJ, "Is closed from Lake Hughes Rd to the Jct of SR 119", True),
        (TJ, "Is closed from Redding to the Oregon State Line", False),             # Black Butte's places
        (HM, "Is closed from Bella Vista to Fall River Mills - Due to snow", True),
        (HM, "Is closed from the Jct of I 5 in Redding to the Jct of US 395 /in Alturas/", True),
        (HM, "Is closed from Fall River Mills to Alturas", False),
        (HM, "Is closed from Weaverville to Redding", False)]:
    check(f"span config: {said[:60]}", c.spans({"said": said}, sides), want)
# Deadman: Caltrans names Lee Vining's junction 'Jct of SR 120' (reviewer P3 2027-01-01)
JCT120 = US395.replace("Is closed from 11 mi north of Bishop (Inyo Co) to the Jct of SR 182 /in Bridgeport/ (Mono Co)",
                       "Is closed at the Jct of SR 120 (Mono Co)")
f = c.on_pass(c.parse(page(JCT120, "Friday, January 1st, 2027 at 2:06 PM"), TZ), CFG["deadman-summit"], NOW395)
check("Deadman config: a closure at the Jct of SR 120 is on the pass", (c.label(f, "US 395"), len(f["elsewhere"])), ("US 395 closed", 0))

# Tejon: Castaic and Parker Rd (in Castaic) lie ~30 mi of I 5 south of the summit (reviewer P3 2027-01-01): a closure there alone is
# 'elsewhere on I 5', never Tejon closed; a stretch from Castaic over the summit still is on the pass (by its words or its sides).
TEJON = CFG["tejon-pass"]
def tejon(said):
    f = c.on_pass({"t": NOW395.timestamp(), "roads": {"I 5": [{"area": "", "way": "", "said": said}]}}, TEJON, NOW395)
    return (c.label(f, "I-5"), len(f["shut"]), len(f["elsewhere"]))
check("Tejon config: Castaic and Parker Rd are south-side places, not its own words",
      (sorted({"Castaic", "Parker Rd"} & set(TEJON["words"])), {"Castaic", "Parker Rd"} <= set(TEJON["sides"][0])), ([], True))
for said, want in [
        ("Southbound traffic is closed at Parker Rd /in Castaic/ (LA Co) - Due to a crash", ("", 0, 1)),
        ("Is closed at Castaic (LA Co) - Due to flooding", ("", 0, 1)),
        ("Is closed from Parker Rd /in Castaic/ (LA Co) to Grapevine Rd (Kern Co) - Due to snow", ("I-5 closed", 1, 0)),
        ("Is closed from Castaic (LA Co) to the Jct of SR 223 (Kern Co) - Due to snow", ("I-5 closed", 1, 0)),
        ("Is closed from Parker Rd to Lake Hughes Rd /in Castaic/ - Due to a crash", ("", 0, 1)),
        # from Castaic to a place on the pass that was no word before (reviewer P2 2027-01-02): still on the pass
        ("Is closed from Castaic to the Kern/Los Angeles Co Line - Due to snow", ("I-5 closed", 1, 0)),
        ("Is closed from Parker Rd /in Castaic/ (LA Co) to Hungry Valley Rd (LA Co) - Due to snow", ("I-5 closed", 1, 0)),
        ("Is closed from Castaic (LA Co) to Frazier Mountain Park Rd (Kern Co) - Due to snow", ("I-5 closed", 1, 0)),
        ("Is closed from Castaic to Bakersfield - Due to snow", ("I-5 closed", 1, 0)),
        # accepted: a one-point hold at Castaic alone is quoted as a closure elsewhere on I 5, not Tejon closed (reviewer P3)
        ("Northbound traffic is closed at Parker Rd /in Castaic/ (LA Co) - Due to snow", ("", 0, 1))]:
    check(f"Tejon: {said[:60]}", tejon(said), want)

# US 395 2027-01-01 ~19:10 PST (live): Caltrans stamped a storm closure 'at 1530 hrs on 1/127'. STARTED needs three date parts, so
# NOT_NOW read '1530 hrs' as set hours: the US 395 road page showed only the lane list's 'Gorge Road, near Crestview', never Caltrans's
# Bishop-to-Bridgeport closure. A stamp we cannot place is quoted as a closure with a start time we can't read, never 'closed now'.
US395 = ("<h3>US 395</h3>\n<p>\n<strong>[IN THE CENTRAL CALIFORNIA AREA &amp; SIERRA NEVADA]</strong><br />\nIs closed from 11 mi north of Bishop "
         "(Inyo Co) to the Jct of SR 182 /in Bridgeport/ (Mono Co) at 1530 hrs on 1/127 - Due to snow - Motorists are advised to use an "
         "alternate route\n</p>\n<p>\nChains are required on all vehicles except 4-wheel-drive vehicles with snow tires on all 4 wheels from "
         "8 mi north of the Jct of SR 203 to the South Jct of SR 158 (Mono Co)\n</p>")
d12 = c.parse(page(US395, "Friday, January 1st, 2027 at 7:10 PM"), TZ)
NOW12 = datetime(2027, 1, 2, 3, 12, tzinfo=timezone.utc)
live = {"said": d12["roads"]["US 395"][0]["said"]}
check("undated: the live statement is no closure now, and is undated", (c.shut(live), c.undated(live)), (False, True))
for said, want in [("Is closed from A to B at 1530 hrs on 1/127 - Due to snow", True),
                   ("Is closed from A to B at 1530 hrs on 1/1 - Due to snow", True),
                   ("Is closed at 2475 hrs on 12/31/26", True),  # a time that does not exist: start unknown, quoted
                   ("Is closed from A to B at 1332 hrs on 12/31/26 - Due to snow", False),  # placed: shut() decides
                   ("Is closed from Kyburz to Strawberry at 2200 hrs on 12/30/26 and 12/31/26 - Due to avalanche control", False),
                   ("Is closed from A to B at 2200 hrs on 12/30/26 - 12/31/26", False),
                   ("Is closed from A to B from 2200 hrs to 0500 hrs - Due to construction", False),  # set hours
                   ("Is closed to vehicles towing trailers from A to B at 1530 hrs on 1/127", False),  # some vehicles only
                   ("Is closed for the winter from A to B at 1530 hrs on 1/127", False),  # winter gate
                   ("Chains are required on all vehicles from A to B at 1530 hrs on 1/127", False)]:
    check(f"undated({said[:70]})", c.undated({"said": said}), want)
DEADMAN = next(p for p in json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "config", "passes.json")))["ready"]
               if p["slug"] == "deadman-summit")["ca_roads"]
f12 = c.on_pass(d12, DEADMAN, NOW12)
check("undated: Deadman keeps it apart, never shut", (f12["shut"], len(f12["undated"]), len(f12["said"])), ([], 1, 2))
got = b.hw_none({"hw": dict(f12, route="US 395")})
check("undated: hw_none quotes it, never 'names no closure'", ("start time we can\u2019t read" in got, "names no" in got, "1/127" in got), (True, False, True))
ES = next(x for x in json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "config", "corridors.json")))["ready"]
          if x["slug"] == "us-395-eastern-sierra")["ca_roads"]
d12b = c.parse(page(US395 + "\n<h3>SR 203</h3>\n<p>\nIs closed for the winter from the winter closure gate to the Madera Co line\n</p>",
                    "Friday, January 1st, 2027 at 7:10 PM"), TZ)
r12 = c.on_road(d12b, ES, NOW12)
check("undated: road page hw has it, no headline from it", (len(r12["undated"]), r12["shut"], c.road_label(r12)), (1, [], ""))
full = {"now": [dict(lane("US 395", "near Crestview"), delay=None, gate=False, mp=None, to="", **{"from": "Gorge Road"})], "planned": [], "ok": True, "t": NOW12}
top, rest = b.road_closures_html({"lcs": []}, full, False, r12)
check("undated: beside a lane-list closure it is quoted with its note",
      ("Caltrans highway report" in top, "Is closed from 11 mi north of Bishop" in top, "can\u2019t read when this closure started; it may be in effect now" in top), (True, True, True))
calm12 = {"now": [], "planned": [], "ok": True, "t": NOW12}
top, rest = b.road_closures_html({"lcs": []}, calm12, False, r12)
check("undated: no lane-list closure: named, never 'none'", ("start time we can\u2019t read" in rest, "names none" in rest, "names no" in rest), (True, False, False))
check("undated: no lane-list closure: the answer is not 'No full closure listed'", ("<strong>Caltrans lists a closure, start time unclear</strong>" in rest,
      "No full closure listed" in rest), (True, False))
top, rest = b.road_closures_html({"lcs": []}, None, False, r12)
check("undated: lane list not loaded: the answer is not 'No closure listed'", ("<strong>Caltrans lists a closure, start time unclear</strong>" in rest,
      "No closure listed" in rest, "start time we can\u2019t read" in rest), (True, False, True))
for said in ["Is closed from A to B at 1530hrs on 1/127 - Due to snow", "Is closed from A to B at 930 hrs on 1/2/27"]:  # reviewer P2
    check(f"undated: shut already, never both ({said[:40]})", (c.shut({"said": said}), c.undated({"said": said})), (True, False))
# the pass page's Open? answer (lane list loaded, no full closure there) never leads with 'No full closure listed' beside it
st12 = {"hw": dict(f12, route="US 395"), "lcs": {"ok": True, "now": [], "planned": [], "t": NOW12, "road": "US 395"}}
check("undated: pass page hw_none says it may be in effect now", "may be in effect now" in b.hw_none(st12), True)
try:
    rows12 = b.answers(dict(st12, restrictions=[], road=""), "unknown", "CA")[0]
    open12 = next(r for r in rows12 if r[0].startswith("Is ") or "open" in r[0].lower())
    check("undated: pass page Open? answer", (open12[1], "may be in effect now" in open12[2]), (b.UNDATED_HEAD, True))
except Exception as ex:  # noqa: BLE001
    check(f"undated: pass page Open? answer ran ({ex!r})", False, True)
# the pass page's Open? answer when the lane list did not load (Q48 LEFT 2027-01-02): Caltrans's highway text still speaks
def open_row(st):
    rows = b.answers(dict(st, restrictions=[], road=""), "unknown", "CA")[0]
    return next(r for r in rows if r[0] == "Open?")
for lost in (None, {"ok": False, "now": [], "planned": [], "t": NOW12, "road": "US 395"}):
    try:
        o = open_row({"hw": dict(f12, route="US 395"), "lcs": lost})
        check(f"undated: lane list not loaded ({bool(lost)}): pass Open? head", o[1], b.UNDATED_HEAD)
        check(f"undated: lane list not loaded ({bool(lost)}): says so, quotes it, may be in effect now",
              ("did not load" in o[2], "1/127" in o[2], "may be in effect now" in o[2], "either" in o[2]), (True, True, True, False))
    except Exception as ex:  # noqa: BLE001
        check(f"undated: lane list not loaded Open? ran ({ex!r})", False, True)
try:
    calm_hw = c.on_pass(c.parse(page("<h3>US 395</h3>\n<p>\nChains or snow tires are required from 12 mi south of the Jct of SR 203 to "
                                      "4.5 mi north of the Jct of SR 203 (Mono Co)\n</p>", "Friday, January 1st, 2027 at 7:10 PM"), TZ), DEADMAN, NOW12)
    o = open_row({"hw": dict(calm_hw, route="US 395"), "lcs": None})
    check("lane list not loaded, highway text calm: head stays 'Not reported'", o[1], "Not reported")
    check("lane list not loaded, highway text calm: names no closure, no 'either'",
          ("did not load" in o[2], "names no closure near this pass." in o[2], "either" in o[2]), (True, True, False))
    some_hw = dict(calm_hw, route="US 395", some=list(calm_hw["said"][:1]))  # reviewer P3: the some-vehicles line without 'either'
    o = open_row({"hw": some_hw, "lcs": None})
    check("lane list not loaded, highway text some vehicles: no 'either'",
          (o[1], "only to some vehicles" in o[2], "either" in o[2]), ("Not reported", True, False))
    o = open_row({"lcs": None})
    check("lane list and highway text both missing: unchanged", o[1:], ("Not reported", "Caltrans\u2019s lane closure list did not load at this check. Check QuickMap."))
    o = open_row({"hw": dict(calm_hw, route="US 395"), "lcs": {"ok": True, "now": [], "planned": [], "t": NOW12, "road": "US 395"}})
    check("lane list loaded, highway text calm: 'either' kept", (o[1], "names no closure near this pass either." in o[2]), ("No full closure listed", True))
except Exception as ex:  # noqa: BLE001
    check(f"lane list not loaded, calm Open? ran ({ex!r})", False, True)
mix = dict(f12, route="US 395", elsewhere=[{"hwy": "US 395", "way": "", "said": "Is closed from Olancha to Little Lake - Due to flooding"}])
check("undated: on the pass's stretch it comes before a closure elsewhere", "11 mi north of Bishop" in b.hw_none({"hw": mix}), True)
check("undated: off the stretch it says elsewhere", "lists a closure elsewhere on US 395 with a start time" in
      b.hw_none({"hw": dict(f12, route="US 395", said=[])}), True)
away12 = c.on_road(d12b, [{"hwy": "US 395", "words": ["Walker"]}], NOW12)
top, rest = b.road_closures_html({"lcs": []}, full, False, away12)
check("undated: off this page's stretch it is not listed beside the lane list", "Is closed from 11 mi" in top, False)

print(f"ca_roads: {'all right' if not bad else f'{bad} wrong'}")
sys.exit(1 if bad else 0)
