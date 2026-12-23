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
# Where a closure that runs on past our stretch is (P3 2026-12-21): named by the place at that end, never cut there ("59 to 101 mi west").
import json  # noqa: E402
import build_site as b  # noqa: E402
ROADS = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "config", "id-roads.json")))
LOLO = {"name": "Lolo Pass", "route": "US 12", "idaho_road": {"from": "Kooskia", "to": "the Montana line"}}
PLACES = [  # Lolo's stretch runs from Kooskia (mile -100.8) to the Montana line at the summit
    ([(46.2794, -115.391), (46.227, -116.029)], "59 mi west of the summit to past Kooskia"),    # mile -59.3 to Kamiah, past Kooskia
    ([(46.2794, -115.391), (46.2902, -115.381)], "58 to 59 mi west of the summit"),             # all on our stretch
    ([(46.6353, -114.5801), (46.72, -114.30)], "at the summit"),                                 # on into Montana: nothing past a state line
    ([(46.2794, -115.391), (46.05, -115.60)], "59 to 101 mi west of the summit"),               # one end beside the road, not past an end: cut as before
]
for pts, want in PLACES:
    data = event("Closure on US-12 Both Directions. Road closed.", True, road="US-12")
    data[0].update(Latitude=pts[0][0], Longitude=pts[0][1], LatitudeSecondary=pts[1][0], LongitudeSecondary=pts[1][1])
    found = i.on_pass(LOLO, i.rows(data, NOW, ZoneInfo("America/Los_Angeles")), ROADS["lolo-pass"], NOW, b.km, lambda x, y: x.replace("-", " ") == y)
    got = w.where(found["rows"][0], found) if found["rows"] else "not on the stretch"
    if got != want:
        bad += 1
        print(f"WRONG place of {pts}: {got!r}, not {want!r}")
print(f"{len(CASES) + len(PLACES) - bad} of {len(CASES) + len(PLACES)} right")
sys.exit(bool(bad))
