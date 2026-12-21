#!/usr/bin/env python3
"""scripts/nws.py: what a short-lived storm warning or statement says when it has no "* WHAT" paragraph, and where it stands among
other alerts (no network). Real texts of December 2026. Run after touching storm_says(), opening(), said() or build_site.alert_span()."""
import os
import sys
from datetime import datetime
from zoneinfo import ZoneInfo

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
import build_site  # noqa: E402
import nws  # noqa: E402

MT = ZoneInfo("America/Denver")
NOW = datetime(2026, 12, 21, 7, 15, tzinfo=MT)
SOON = "Travel will become difficult and potentially dangerous within minutes."
# Missoula, 2026-12-21 7:12 AM: the first Snow Squall Warning on one of our roads (I-90 at Bearmouth)
SQUALL = ("The National Weather Service in Missoula has issued a\n\n* Snow Squall Warning for...\nEastern Granite County in west central Montana...\n\n"
          "* Until 815 AM MST.\n\n* At 712 AM MST, a dangerous snow squall was located along a line\nfrom over Ovando to 16 miles west of Philipsburg,\n"
          "moving southeast at 40 mph.\n\nHAZARD...Flash freeze on roads and rapidly falling visibility due\nto intense bursts of heavy snow and gusty winds. Wind\n"
          "gusts up to 35 mph.\n\nSOURCE...Doppler radar and webcams.\n\nIMPACT...Travel will become difficult and potentially dangerous\nwithin minutes.\n\n"
          "* Locations impacted include...\nDeer Lodge, Drummond, Anaconda, Bearmouth and Georgetown.\n\n{}")
ROADS = ("This includes the following highways...\nHighway 200 E between mile markers 37 and 64. Interstate 90 between\nmile markers 141 and 201. "
         "Highway 12 Garrison to MacDonald Pass\nbetween mile markers 0 and 16.")
FREEZE = "Flash freeze on roads and rapidly falling visibility due to intense bursts of heavy snow and gusty winds. Wind gusts up to 35 mph."
EXPIRED = ("The snow squall which prompted the warning has exited the area.\nTherefore, the Snow Squall Warning will be allowed to expire. Snow\n"
           "and ice-covered roads will continue to make travel difficult.")
RADAR = "At 1008 PM MST, Doppler radar was tracking an area of heavy snow 10\nmiles west of Haugan, moving\neast at 15 mph."
LOOKOUT = RADAR + "\n\nLocations impacted include...\nHaugan, Taft, East Portal, and Lookout Pass.\n\nThis includes Interstate 90 between mile markers 0 and 22."
GREAT_FALLS = (RADAR + "\n\nLocations impacted include...\nFort Benton, Big Sandy and Judith Landing.\n\nVisibilities will drop quickly to less than a quarter of a mile in\n"
               "these snow showers.")
RIVERTON = ("HAZARDS...A band of heavy snow accompanied by winds of up to 40 MPH\nwhich can rapidly reduce visibility to less than a quarter of a mile.\n\n"
            "LOCATION AND MOVEMENT...At 1013 PM MST, a band of heavy snow was\nalong a line extending from 9 miles west of Midwest.\n\n"
            "This includes Interstate 25 between mile markers 176 and 229.\n\nSAFETY INFO...\nUse extra caution if you must travel into this band of\nheavy snow.")
WINDY = "* WHAT...Southwest winds 45 to 65 mph.\n\n* WHERE...Livingston.\n\n* IMPACTS...Travel will be difficult."
radar = " ".join(RADAR.split())
W, S = "Snow Squall Warning", "Special Weather Statement"
CASES = [
    ("real snow squall warning", W, SQUALL.format(ROADS), f"{FREEZE} … {SOON} … {' '.join(ROADS.split())}"),
    ("no highways named", W, SQUALL.format(""), f"{FREEZE} … {SOON}"),
    ("one highway", W, SQUALL.format("This includes Highway 93 S between mile markers 24 and 60."), f"{FREEZE} … {SOON} … This includes Highway 93 S between mile markers 24 and 60."),
    ("a list too long is left out whole", W, SQUALL.format(ROADS + " " + "Highway 1 between mile markers 1 and 2. " * 9), f"{FREEZE} … {SOON}"),
    ("the note that it expires says nothing of a hazard", W, EXPIRED, ""),
    ("statement: the highway after the list", S, LOOKOUT, f"{radar} … This includes Interstate 90 between mile markers 0 and 22."),
    ("statement: how far one can see, after the list", S, GREAT_FALLS, f"{radar} … Visibilities will drop quickly to less than a quarter of a mile in these snow showers."),
    ("statement that starts with its hazard", S, RIVERTON, "A band of heavy snow accompanied by winds of up to 40 MPH which can rapidly reduce visibility to less than a quarter of a mile."
     " … This includes Interstate 25 between mile markers 176 and 229."),
    ("plain statement as before", S, RADAR, radar),
    ("a WHAT paragraph stays the whole quote", "High Wind Warning", WINDY, "Southwest winds 45 to 65 mph."),
    ("an advisory without WHAT stays silent", "Wind Advisory", "HAZARD...Wind.", ""),
    ("no text", W, None, ""),
]


def alert(event, onset, ends, text=SQUALL.format(ROADS), severity="Severe"):
    return {"properties": nws.trimmed({"event": event, "status": "Actual", "messageType": "Alert", "severity": severity, "onset": onset,
                                       "sent": onset, "ends": ends, "expires": ends, "description": text})}


def main():
    bad = 0
    for name, event, text, want in CASES:
        got = nws.said({"event": event, "description": text})
        bad += got != want
        if got != want:
            print(f"WRONG {name}\n  got  {got!r}\n  want {want!r}")
    wind = alert("High Wind Warning", "2026-12-21T02:00:00-07:00", "2026-12-21T17:00:00-07:00", WINDY)
    squall = alert(W, "2026-12-21T07:12:00-07:00", "2026-12-21T08:15:00-07:00")
    later = alert(W, "2026-12-21T09:00:00-07:00", "2026-12-21T10:00:00-07:00")
    for name, xs, want in (("the squall on the road now comes first", [wind, squall], ["NWS Snow Squall Warning until 8:15 AM", "NWS High Wind Warning until 5 PM"]),
                           ("one that has not begun does not", [later, wind], ["NWS High Wind Warning until 5 PM", "NWS Snow Squall Warning from 9 AM to 10 AM"])):
        got = build_site.alert_words({"alerts": xs}, NOW, MT)[0]
        bad += got != want
        if got != want:
            print(f"WRONG {name}\n  got  {got!r}\n  want {want!r}")
    n = len(CASES) + 2
    print(f"nws_storm: {n - bad}/{n} right")
    return bool(bad)


if __name__ == "__main__":
    sys.exit(main())
