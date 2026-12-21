#!/usr/bin/env python3
"""scripts/signs.py: why Caltrans holds traffic, from its roadside signs (no network). The signs of US 50 and I-80 on 2026-12-21 at
8:26 AM PST, while US 50 was held at Sand Flat and Meyers. Run after touching signs.py or build_site.sign_words()."""
import os
import sys
from datetime import datetime

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
import signs  # noqa: E402

NOW = datetime(2026, 12, 21, 8, 30, tzinfo=signs.TZ)


def sign(name, route, way, mp, *pages, near="Tahoe", put=("2026-12-21", "08:18:45"), rec=("2026-12-21", "08:26:37"), on="True", display="2 Pages (Extended)"):
    msg = {"messageTimestamp": {"messageDate": put[0], "messageTime": put[1]}, "display": display}
    for n in (1, 2):
        lines = (pages[n - 1] if n <= len(pages) else []) + ["", "", ""]
        msg[f"phase{n}"] = {f"phase{n}Font": "Not Reported", **{f"phase{n}Line{i + 1}": lines[i] for i in range(3)}}
    return {"cms": {"recordTimestamp": {"recordDate": rec[0], "recordTime": rec[1]}, "inService": on, "message": msg,
                    "location": {"locationName": name, "nearbyPlace": near, "route": route, "direction": way, "milepost": str(mp)}}}


CHAIN = ["CHAIN CONTROL", "SPEED LIMIT", "25 MPH MAXIMUM"]
HELD = ["CRASH", "HOLDING TRAFFIC", "EXPECT DELAYS"]
TWIN = sign("007 - Twin Bridges", "US-50", "East", 87.1, HELD, CHAIN)
MEYERS = sign("010 - Meyers", "US-50", "West", 98.75, ["CHAINS OR 4X4 W/", "SNOW TIRES REQ", "25 MPH MAX"], HELD)
ICE = sign("077 - Ice House Rd", "US-50", "East", 68.18, ["CHAIN CONTROL", "7 MILES AHEAD", ""], ["CRASH", "HOLDING TRAFFIC", "7 MILES AHEAD"])
PLACERVILLE = sign("001 - Placerville", "US-50", "East", 48.37, ["CHAIN CONTROL", "15-30 MILES", "AHEAD"], ["CRASH", "OVER SUMMIT", "EXPECT DELAYS"])
MIDWAY = sign("044 - Midway Rd", "US-50", "West", 100.06, ["US50 / 89N / 89S", "CHAIN CONTROL", ""], ["HOLDING TRAFFIC", "10 MILES AHEAD", ""])
RAINBOW = sign("011 - Rainbow", "I-80", "East", 168.12, ["CHAIN CONTROL", "NEXT 37 MILES", ""], ["SPEED LIMIT", "30 MPH MAX", "ALL VEHICLES"])
ALL = [TWIN, MEYERS, ICE, PLACERVILLE, MIDWAY, RAINBOW]
ECHO, I80, US50 = {"route": "US-50", "mp": [58.8, 103.7]}, {"route": "I-80", "mp": [134.6, 198.2]}, {"route": "US-50", "mp": [48.0, 103.7]}
PUT = datetime(2026, 12, 21, 8, 18, 45, tzinfo=signs.TZ)
WORDS = "CRASH HOLDING TRAFFIC EXPECT DELAYS"
CASES = [
    ("the real hold on US 50", ALL, ECHO, (), (WORDS, ["Twin Bridges (eastbound)", "Meyers (westbound)"], PUT)),
    ("held one way only", ALL, ECHO, {"westbound"}, (WORDS, ["Meyers (westbound)"], PUT)),
    ("I-80's signs name no cause", ALL, I80, (), None),
    ("a hold without a cause says nothing new", [MIDWAY], ECHO, (), None),
    ("with miles when no other says it", [ICE, PLACERVILLE], US50, (), ("CRASH HOLDING TRAFFIC 7 MILES AHEAD", ["Ice House Rd (eastbound)"], PUT)),
    ("a crash that is not said to hold traffic", [PLACERVILLE], US50, (), ("CRASH OVER SUMMIT EXPECT DELAYS", ["Placerville (eastbound)"], PUT)),
    ("a sign off the stretch", [PLACERVILLE], ECHO, (), None),
    ("a sign out of service", [sign("007 - Twin Bridges", "US-50", "East", 87.1, HELD, on="False")], ECHO, (), None),
    ("a blank sign that keeps its last text", [sign("007 - Twin Bridges", "US-50", "East", 87.1, HELD, display="Blank")], ECHO, (), None),
    ("a message of two days ago", [sign("007 - Twin Bridges", "US-50", "East", 87.1, HELD, put=("2026-12-19", "08:18:45"))], ECHO, (), None),
    ("a list that is no longer renewed", [sign("007 - Twin Bridges", "US-50", "East", 87.1, HELD, rec=("2026-12-21", "05:26:37"))], ECHO, (), None),
    ("Caltrans's shorthand for a place", [sign("150 - Howe_Ave_JEO_SAC50_EB", "US-50", "East", 87.1, HELD, near="Sacramento")], ECHO, (), (WORDS, ["near Sacramento (eastbound)"], PUT)),
    ("a note behind the name", [sign("126 - Wrights Lake -EO", "US-50", "East", 82.46, HELD)], ECHO, (), (WORDS, ["Wrights Lake (eastbound)"], PUT)),
    ("trucks turned around are not a cause", [sign("003 - Gilardi Rd", "I-80", "East", 140, ["TURNING TRKS", "PULLING DOUBLES", "AT APPLEGATE"])], I80, (), None),
    ("broken rows", [{"cms": {}}, {}, {"cms": {"inService": "True", "message": {"display": "1 Page (Normal)"}}}], ECHO, (), None),
]


def main():
    bad = 0
    for name, rows, stretch, ways, want in CASES:
        got = signs.why(signs.parse({"data": rows}, NOW), [stretch], ways)
        bad += got != want
        if got != want:
            print(f"WRONG {name}\n  got  {got!r}\n  want {want!r}")
    print(f"caltrans_signs: {len(CASES) - bad}/{len(CASES)} right")
    return bool(bad)


if __name__ == "__main__":
    sys.exit(main())
