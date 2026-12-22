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

print(f"ca_roads: {'all right' if not bad else f'{bad} wrong'}")
sys.exit(1 if bad else 0)
