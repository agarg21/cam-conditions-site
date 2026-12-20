"""WSDOT, ODOT and Idaho 511 alerts that block a direction without the agency's closed flag: python3 tests/wa_blocked_lanes.py (no network)."""
import os
import sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
from datetime import datetime, timedelta, timezone
import wa_alerts as w

NOW = datetime(2026, 12, 20, 12, 12, tzinfo=timezone.utc)
# real, Satus Pass, 2026-12-20, RoadClosedFlag 0: the page answered "No closure reported ... its alert list has none on US 97"
REAL = ("Disabled vehicle on US 97 blocking northbound lanes at milepost 27 near Ski Lodge Road beginning at 3:26 am on December 20, 2026 until "
        "further notice. Slow down, use extreme caution through the area, and expect delays.")
C = [  # (does it say that the road or a whole direction is blocked?, text). Below the first, made up in WSDOT's style
    (True, REAL),
    (True, "Collision on US 2 blocking both directions at milepost 60 beginning at 5:10 am on December 20, 2026 until further notice."),
    (True, "Collision on I-90 blocking all eastbound lanes at milepost 47."),
    (True, "Collision on I-90 blocking all lanes near exit 34."),
    (True, "Collision on I-90 at exit 34 blocking eastbound lanes near the ramp to 468th Avenue."),
    (True, "Disabled semi blocking northbound and southbound lanes of US 97 at milepost 164."),
    (True, "A tree is blocking the roadway on US 12 at milepost 140."),
    (True, "A crash blocks the westbound travel lanes on US 2."),
    (True, "Crash on US 95. Northbound lanes blocked."),
    (True, "Both lanes are blocked on SR 20 at milepost 320."),
    (False, "Disabled vehicle on US 97 blocking the right northbound lane at milepost 27."),
    (False, "Disabled vehicle on US 97 blocking the right lane at milepost 27."),
    (False, "Collision on I-90 blocking two eastbound lanes at milepost 50."),
    (False, "Collision on I-90 eastbound at milepost 50. Two eastbound lanes blocked."),
    (False, "Collision on I-90 blocking the left lane and shoulder."),
    (False, "Collision on I-90 partially blocking eastbound lanes."),
    (False, "Disabled vehicle on US 97 not blocking traffic at milepost 27."),
    (False, "Disabled vehicle on US 97 no longer blocking northbound lanes."),
    (False, "The collision that was blocking northbound lanes has cleared."),
    (False, "Collision blocking northbound lanes on US 97. All lanes have reopened."),
    (False, "Collision blocking all lanes of the eastbound I-90 off-ramp to SR 18."),
    (False, "Debris blocking the roadway shoulder on US 2."),
    (False, "Disabled vehicle blocking northbound traffic in the right lane."),
    (False, "Construction has narrowed the northbound lanes of US 97."),
    (False, "From 9 a.m. to 3 p.m. Wednesday, Dec. 23rd, US 2/Stevens Pass Highway at Beckler Road (milepost 49) will alternate with flaggers for utilities work."),
]
bad = 0
for want, text in C:
    if w.says_shut(text) != want:
        bad += 1
        print("BAD", want, text)

PASS = {"name": "Satus Pass", "route": "US 97", "lat": 45.98, "lon": -120.65, "wsdot_road": {"mp": [13, 60], "from": "Goldendale", "to": "Toppenish"}}


def found(msg, closed=False, hours=0.3, kind="Incident"):
    row = {"cat": "Disabled vehicle", "type": kind, "dir": "Northbound", "msg": msg, "closed": closed, "lat": None, "lon": None, "updated": NOW - timedelta(hours=hours)}
    return w.on_pass(PASS, [row], [], lambda *a: 0, 27.1)


P = [  # (headline, "See WSDOT's alert", on the board)
    ((None, True, True), found(REAL)),
    ((None, True, False), found(REAL, hours=60)),  # not touched for two days: answered, not on the board
    (("Closed northbound", False, False), found(REAL, closed=True)),  # the flag makes it the headline, which the board shows already
    ((None, True, False), found(REAL, kind="Maintenance")),
    ((None, False, False), found("Disabled vehicle on US 97 blocking the right lane at milepost 27.")),
]
for i, (want, f) in enumerate(P):
    got = (w.label(f), bool(w.maybe_shut(f)), w.blocked_now(f, NOW) is not None)
    if got != want:
        bad += 1
        print("BAD", i, want, got)
n = len(C) + len(P)
print(f"{n - bad} of {n} right")
sys.exit(1 if bad else 0)
