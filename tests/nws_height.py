#!/usr/bin/env python3
"""scripts/nws.py height() and where(), build_site.alert_height(): alerts NWS limits to a height (no network). Real texts of
December 21, 2026 (Medford, Eureka, Sacramento, Reno). Run after touching those, said(), alert_span() or road_note()."""
import os
import sys
from datetime import datetime
from zoneinfo import ZoneInfo

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
import build_site  # noqa: E402
import nws  # noqa: E402

PT = ZoneInfo("America/Los_Angeles")
NOW = datetime(2026, 12, 21, 8, 30, tzinfo=PT)
END = "2026-12-22T04:00:00-08:00"
W, A = "Winter Storm Warning", "Winter Weather Advisory"
JOSEPHINE = ("* WHAT...For the Winter Storm Warning Above 2000 feet in Josephine\nCounty, heavy snow. Additional snow accumulations between 2 and 5\ninches. "
             "For the Winter Weather Advisory Between the valleys floors\nand 2000 feet in Josephine County, wet snow expected.\n\n"
             "* WHERE...For the Winter Storm Warning, areas above 2000 feet in\nJosephine County, including the Interstate 5 passes north of Grants\nPass. "
             "For the Winter Weather Advisory, between the valley floors\nand 2000 feet in Josephine County, including Grants Pass.\n\n* WHEN...Until 4 AM PST Tuesday.")
JOSEPHINE_HEAD = ("WINTER STORM WARNING REMAINS IN EFFECT UNTIL 4 AM PST TUESDAY ABOVE 2000 FEET IN JOSEPHINE COUNTY... ...WINTER WEATHER ADVISORY REMAINS "
                  "IN EFFECT UNTIL 4 AM PST TUESDAY BETWEEN THE VALLEYS FLOORS AND 2000 FEET IN JOSEPHINE COUNTY")
WARN = ("For the Winter Storm Warning Above 2000 feet in Josephine County, heavy snow. Additional snow accumulations between 2 and 5 inches. \u2026 "
        "For the Winter Storm Warning, areas above 2000 feet in Josephine County, including the Interstate 5 passes north of Grants Pass.")
SISKIYOU = ("* WHAT...For the Winter Storm Warning Above 4000 feet in central and\neastern Siskiyou County, heavy snow. For the Winter Weather Advisory\nbelow 4000 feet, snow expected.\n\n"
            "* WHERE...A Winter Storm Warning is in effect above 4000 feet in\ncentral Siskiyou County. A Winter Weather Advisory is in effect for\nelevations below 4000 ft, including Weed and the Interstate 5\ncorridor.")
SISKIYOU_HEAD = ("WINTER STORM WARNING REMAINS IN EFFECT UNTIL 4 AM PST TUESDAY ABOVE 4000 FEET IN CENTRAL AND EASTERN SISKIYOU COUNTY... "
                 "...WINTER WEATHER ADVISORY REMAINS IN EFFECT UNTIL 4 AM PST TUESDAY")
FOOTHILLS = "* WHAT...Heavy snow Above 2200 feet in the Cascade foothills.\n\n* WHERE...The southern Oregon Cascades, and Interstate 5 at Siskiyou Summit."
DEL_NORTE = "* WHAT...Heavy snow above 2, 000 feet. Additional snow accumulations\nup to 7 inches.\n\n* WHERE...Interior Del Norte."
SACRAMENTO = "* WHAT...Heavy snow above 3500 feet. Dusting of snow possible down to\n2000 feet.\n\n* WHERE...Northern Sierra, Burney Basin above 3500 feet."
CASES = [  # name, event, headline, text, height, what the page quotes (None: not checked)
    ("warning above", W, JOSEPHINE_HEAD, JOSEPHINE, [2000, None], WARN),
    ("advisory in the valleys", A, JOSEPHINE_HEAD, JOSEPHINE, [None, 2000], None),
    ("the headline has no height, the text does", A, SISKIYOU_HEAD, SISKIYOU, [None, 4000], "For the Winter Weather Advisory below 4000 feet, snow expected. \u2026 "
     "A Winter Weather Advisory is in effect for elevations below 4000 ft, including Weed and the Interstate 5 corridor."),
    ("the other half of it", W, SISKIYOU_HEAD, SISKIYOU, [4000, None], None),
    ("a height for one part of the area only", W, "WINTER STORM WARNING REMAINS IN EFFECT UNTIL 4 AM PST TUESDAY ABOVE 2200 FEET IN THE CASCADE FOOTHILLS", FOOTHILLS, None,
     "Heavy snow Above 2200 feet in the Cascade foothills."),
    ("an area without a height is not repeated", W, "WINTER STORM WARNING REMAINS IN EFFECT UNTIL 3 AM PST TUESDAY ABOVE 2,000 FEET", DEL_NORTE, [2000, None],
     "Heavy snow above 2,000 feet. Additional snow accumulations up to 7 inches."),
    ("the text alone speaks of heights", W, "WINTER STORM WARNING REMAINS IN EFFECT UNTIL 4 PM PST MONDAY", SACRAMENTO, None,
     "Heavy snow above 3500 feet. Dusting of snow possible down to 2000 feet."),
    ("two heights", W, "WINTER STORM WARNING IN EFFECT UNTIL 4 AM PST TUESDAY BETWEEN 1500 AND 3000 FEET", "", [1500, 3000], None),
    ("no headline, no text", W, None, None, None, ""),
]


def alert(event, head, text, onset="2026-12-20T10:00:00-08:00", end=END):
    return {"properties": nws.trimmed({"event": event, "status": "Actual", "messageType": "Alert", "severity": "Severe" if event == W else "Moderate", "onset": onset,
                                       "sent": onset, "ends": end, "expires": end, "description": text, "parameters": {"NWSheadline": [head]} if head else {}})}


def main():
    bad, n = 0, 0

    def check(name, got, want):
        nonlocal bad, n
        n += 1
        if got != want:
            bad += 1
            print(f"WRONG {name}\n  got  {got!r}\n  want {want!r}")
    for name, event, head, text, height, quote in CASES:
        p = alert(event, head, text)["properties"]
        check(name, p["height"], height)
        if quote is not None:
            check(name + ": quote", p["what"], quote)
    both = {"alerts": [alert(W, JOSEPHINE_HEAD, JOSEPHINE), alert(A, JOSEPHINE_HEAD, JOSEPHINE)]}
    words = lambda elev: build_site.alert_words(both, NOW, PT, elev)[0]
    check("a road page names both heights", words(None), ["NWS Winter Storm Warning above 2,000 ft until 4 AM Tue", "NWS Winter Weather Advisory below 2,000 ft until 4 AM Tue"])
    check("Sexton Summit is in both, near the line", words(1960), ["NWS Winter Storm Warning until 4 AM Tue", "NWS Winter Weather Advisory until 4 AM Tue"])
    check("a place far below", words(960), ["NWS Winter Storm Warning above 2,000 ft until 4 AM Tue", "NWS Winter Weather Advisory until 4 AM Tue"])
    check("a place far above", words(4300), ["NWS Winter Storm Warning until 4 AM Tue", "NWS Winter Weather Advisory below 2,000 ft until 4 AM Tue"])
    old = alert(W, JOSEPHINE_HEAD, JOSEPHINE)
    del old["properties"]["height"]  # an answer saved before 2026-12-21
    check("a saved copy without a height", build_site.alert_words({"alerts": [old]}, NOW, PT)[0], ["NWS Winter Storm Warning until 4 AM Tue"])
    soon = {"alerts": [alert(A, None, None, "2026-12-21T08:32:00-08:00", "2026-12-21T10:00:00-08:00")]}
    check("one that starts before our next check is on", build_site.alert_words(soon, NOW, PT)[0], ["NWS Winter Weather Advisory until 10 AM"])
    later = {"alerts": [alert(A, None, None, "2026-12-21T09:00:00-08:00", "2026-12-21T10:00:00-08:00")]}
    check("one that starts after it is not", build_site.alert_words(later, NOW, PT)[0], ["NWS Winter Weather Advisory from 9 AM to 10 AM"])
    build_site.ROAD_NWS["x"] = {"alerts": [(old, ["Siskiyou Summit"]), (both["alerts"][0], ["Grants Pass"]), (both["alerts"][1], ["Grants Pass"])], "old": None, "n": 2, "of": 2}
    check("a board names one kind of alert once", build_site.road_note("x", NOW, PT)[0].count("Winter Storm Warning"), 1)
    print(f"nws_height: {n - bad}/{n} right")
    return bool(bad)


if __name__ == "__main__":
    sys.exit(main())
