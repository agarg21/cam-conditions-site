#!/usr/bin/env python3
"""scripts/nws.py: the end of an NWS alert whose `ends` field is empty, and how the pages word it (no network). Real texts where
a date is given; the rest made up. Run after touching stated_end(), trimmed() or build_site.alert_span()."""
import os
import sys
from datetime import datetime
from zoneinfo import ZoneInfo

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
import build_site  # noqa: E402
import nws  # noqa: E402

MT = ZoneInfo("America/Denver")
NOW = datetime(2026, 12, 20, 7, 15, tzinfo=MT)
ON = "2026-12-20T05:57:00-07:00"
AVY = ("AVWBYZ\n\nThe Gallatin NF Avalanche Center in Bozeman has issued a\nBACKCOUNTRY AVALANCHE WARNING for the following areas:\n\n"
       "* WHAT...Avoid travel on and underneath slopes steeper than 30 degrees.\n\n* WHERE...The Bridger Range.\n\n* WHEN...{}\n\n"
       "* IMPACTS...Very dangerous avalanche conditions exist.")


def alert(when, event="Avalanche Warning", onset=ON, ends=None, text=AVY):
    return {"event": event, "status": "Actual", "messageType": "Alert", "severity": "Unknown", "onset": onset, "sent": onset,
            "ends": ends, "expires": "2026-12-21T05:00:00-07:00", "description": text.format(when)}


FLOOD = "* WHAT...Flooding is possible.\n\n* WHERE...Siletz River at Siletz.\n\n* WHEN...{}\n\n* IMPACTS...At 16.0 feet, expect minor flooding."
CASES = [
    # real, 2026-12-20: Billings and Great Falls (Bozeman Pass), Missoula (its message expires an hour before the stated end)
    ("real avalanche warning", alert("In effect from Sun 05:08 MST to Mon 06:00 MST."), "NWS Avalanche Warning (backcountry) until 6 AM Mon"),
    ("line break in the time", alert("In effect from Sun 05:08 MST to Mon\n06:00 MST."), "NWS Avalanche Warning (backcountry) until 6 AM Mon"),
    ("real flood watch (Portland)", alert("From Sunday afternoon until further notice.", "Flood Watch", text=FLOOD), "NWS Flood Watch until further notice"),
    # made up
    ("12-hour clock", alert("In effect until 6 AM MST Monday."), "NWS Avalanche Warning (backcountry) until 6 AM Mon"),
    ("noon", alert("In effect until 12 PM MST Monday."), "NWS Avalanche Warning (backcountry) until 12 PM Mon"),
    ("midnight", alert("In effect until 12 AM MST Tuesday."), "NWS Avalanche Warning (backcountry) until 12 AM Tue"),
    ("24:00", alert("In effect from Sun 05:08 MST to Sun 24:00 MST."), "NWS Avalanche Warning (backcountry) until 12 AM Mon"),
    ("ends today", alert("In effect from Sun 05:08 MST to Sun 18:00 MST."), "NWS Avalanche Warning (backcountry) until 6 PM"),
    ("another time zone", alert("In effect from Sun 05:08 PST to Mon 06:00 PST."), "NWS Avalanche Warning (backcountry) until 7 AM Mon"),
    ("a time we can't read: no end, and no claim there is none", alert("Through Monday morning."), "NWS Avalanche Warning (backcountry)"),
    ("no weekday", alert("In effect until 6 AM MST."), "NWS Avalanche Warning (backcountry)"),
    ("two ends: no guess", alert("From Sun 05:08 MST to Mon 06:00 MST, and again from Tue 05:00 MST to Wed 06:00 MST."), "NWS Avalanche Warning (backcountry)"),
    ("nonsense hour", alert("In effect to Mon 31:00 MST."), "NWS Avalanche Warning (backcountry)"),
    ("not for the backcountry", alert("In effect from Sun 05:08 MST to Mon 06:00 MST.", text=AVY.replace("BACKCOUNTRY ", "")), "NWS Avalanche Warning until 6 AM Mon"),
    ("NWS's own field wins", alert("In effect from Sun 05:08 MST to Mon 06:00 MST.", ends="2026-12-21T08:00:00-07:00"), "NWS Avalanche Warning (backcountry) until 8 AM Mon"),
    ("starts tomorrow", alert("In effect from Mon 05:00 MST to Tue 06:00 MST.", onset="2026-12-21T05:00:00-07:00"), "NWS Avalanche Warning (backcountry) from 5 AM Mon to 6 AM Tue"),
    ("starts later, open end", alert("From Monday until further notice.", "Flood Watch", "2026-12-21T05:00:00-07:00", text=FLOOD), "NWS Flood Watch from 5 AM Mon until further notice"),
    ("'backcountry' in another alert's text", alert("Until 8 AM MST Monday.\n\nBackcountry travel is dangerous.", "Winter Storm Warning", ends="2026-12-21T08:00:00-07:00"), "NWS Winter Storm Warning until 8 AM Mon"),
    ("a statement still ends when it expires", alert("In effect until 6 AM MST Monday.", "Special Weather Statement"), "NWS Special Weather Statement until 5 AM Mon"),
]


def main():
    bad = 0
    for name, p, want in CASES:
        x = build_site.alert_span(nws.trimmed(p), NOW, MT)
        if not x or x[3] != want:
            bad += 1
            print(f"WRONG {name}: {x and x[3]!r} != {want!r}")
    for text, want in (("underneath=E2=80=A6 slopes", "underneath\u2026 slopes"), ("a=FF=FF b, 5=10", "a=FF=FF b, 5=10")):
        if nws.unquoted(text) != want:
            bad += 1
            print(f"WRONG {text!r}: {nws.unquoted(text)!r}")
    texts = [("* WHAT...In effect from Sunday 6 AM PST to Sunday 6 PM\nPST.Very dangerous avalanche conditions could develop.",  # real, Spokane 2026-12-20
              "In effect from Sunday 6 AM PST to Sunday 6 PM PST. Very dangerous avalanche conditions could develop."),
             ("* WHAT...Gusts up to 1.5 times higher on U.S. 12. Snow above 3, 500 feet.", "Gusts up to 1.5 times higher on U.S. 12. Snow above 3,500 feet.")]
    for text, want in texts:
        if nws.what(text) != want:
            bad += 1
            print(f"WRONG {text!r}: {nws.what(text)!r}")
    n = len(CASES) + 2 + len(texts)
    print(f"{n - bad}/{n} right")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
