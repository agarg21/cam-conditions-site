#!/usr/bin/env python3
"""Which Idaho 511 events close a road (no network). Run after touching id_events.py or wa_alerts.py's shared rules."""
import os
import sys
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import id_events as i  # noqa: E402
import wa_alerts as w  # noqa: E402

NOW = datetime(2026, 12, 21, 3, 0, tzinfo=timezone.utc)


def event(msg, full, kind="closures", road="I-90 Eastbound", hours=1):
    return i.slim([{"RoadwayName": road, "DirectionOfTravel": "East", "Description": msg, "EventType": kind, "IsFullClosure": full, "Severity": "None",
                    "LastUpdated": NOW.timestamp() - hours * 3600, "StartDate": NOW.timestamp() - 7200, "PlannedEndDate": None,
                    "Latitude": 47.45, "Longitude": -115.7}])


CLOSED, SEE, LISTED, OUT = "closed", "see", "listed", "left out"  # the headline; quoted under "Is it open?"; in the list; not on the page
CASES = [  # Idaho 511's own words (2026-12-18), then made up in its style
    (event("Road Construction on ramp from I-90 Westbound to SH-41. All lanes closed. 11/9/2026 8:00 PM PT to 12/31/2026 5:00 AM PT", True), OUT),
    (event("Utility work on I-84 Westbound Near Indian Creek (MP 67). All Ramps Closed.", False, "roadwork"), OUT),
    (event("Rest area closed on I-84 Eastbound at Bliss (MP 133).", True, road="I-84 Eastbound"), OUT),  # made up: ODOT marked one "Closure" on 2026-12-21
    (event("Minor Animal on Roadway on US-95 Northbound from W Palouse River Dr (MP 340.0) to W Palouse River Dr (MP 334).", False, "generalInfo"), LISTED),
    (event("Crash on I-90 Eastbound from Exit 5 to Exit 0. All lanes closed.", True, "accidentsAndIncidents"), CLOSED),
    (event("Closure on I-90 Eastbound from Mullan on-ramp (MP 69) to Montana State Line (MP 74). All lanes closed.", True), CLOSED),
    (event("Crash on I-90 Eastbound at the Mullan off-ramp (MP 68). All Ramps Closed.", True, "accidentsAndIncidents"), OUT),
    (event("Crash on I-90 Eastbound Near Lookout Pass (MP 73). All lanes closed.", False, "accidentsAndIncidents"), SEE),
    (event("Crash on I-90 Eastbound Near Lookout Pass (MP 73). 1 Right lane closed.", False, "accidentsAndIncidents"), LISTED),
    (event("Crash on I-90 Eastbound Near Lookout Pass (MP 73). All lanes closed in both directions.", True, "accidentsAndIncidents"), CLOSED),
    (event("Avalanche on US-12 Both Directions from MM (150) to MM (174). Road closed.", True, road="US-12"), CLOSED),
]
bad = 0
for data, want in CASES:
    found = {"rows": i.rows(data, NOW, ZoneInfo("America/Los_Angeles"))}
    got = OUT if not found["rows"] else CLOSED if w.shut(found) else SEE if w.maybe_shut(found) else LISTED
    if got != want:
        bad += 1
        print(f"WRONG {data[0]['Description']!r}: {got}, not {want}")
both = i.rows(CASES[-2][0], NOW, ZoneInfo("America/Los_Angeles"))[0]["way"]
if both:  # its words close both directions; Idaho 511's field says East
    bad += 1
    print(f"WRONG direction of a closure in both directions: {both!r}")
print(f"{len(CASES) - bad} of {len(CASES)} right")
sys.exit(bool(bad))
