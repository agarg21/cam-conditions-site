#!/usr/bin/env python3
"""An NDDOT closure alert past its own end time while NDDOT's road report still says closed there is kept, so the page says why the
road is closed (2026-12-21: 'I94 WB is closed due to a traffic incident', MP 87-88, ended 6:15 PM CST by its own time while the
Richardton to Antelope segment, MP 84-91 westbound, still said 'Closed'; no network). Run after touching nd_still_closed()."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import build_site as b  # noqa: E402

ALERT = {"HwyName": "94W", "HwyDesc": "I 94", "Direction": "W", "MPFrom": 87.0, "MPTo": 88.0, "ConditionDesc": "Road Closed",
         "MapIconID": "incident-red", "TravelSpeedsDesc": "Closed/Blocked",
         "Comment": "I94 WB is closed due to a traffic incident. Westbound traffic should use alternate route."}


def seg(name="94W", cond="Closed", lo=84.0, hi=91.0):
    return {"properties": {"HwyName": name, "HwyDesc": "I 94", "CondDesc": cond, "ConditionDesc": cond, "MPFrom": lo, "MPTo": hi}}


CASES = [
    (ALERT, [seg()], True),                                    # the real case
    (ALERT, [seg("94E")], False),                              # the other direction is closed, not this one
    (ALERT, [seg(cond="Seasonal Conditions")], False),         # NDDOT has opened the segment again
    (ALERT, [seg(cond="No Travel Advised")], False),           # not a closure
    (ALERT, [seg(lo=95.0, hi=110.0)], False),                  # a closed segment elsewhere on I-94
    (ALERT, [seg(lo=88.3, hi=95.0)], True),                    # touches the alert's end (within half a mile)
    (dict(ALERT, ConditionDesc="Crash", MapIconID="incident-yellow", TravelSpeedsDesc="Reduced"), [seg()], False),  # not a closure alert
    (ALERT, [], False),
]
bad = 0
for a, roads, want in CASES:
    if bool(b.nd_still_closed(a, roads)) != want:
        bad += 1
        print(f"WRONG for {a.get('ConditionDesc')} on {[r['properties'] for r in roads]}: want {want}")
print(f"{len(CASES) - bad} of {len(CASES)} right")
sys.exit(bool(bad))
