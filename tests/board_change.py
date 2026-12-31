#!/usr/bin/env python3
"""The board row's "Changed" note (no network). A new headline names both the old one and the new one: Santiam's row read
'Chains and tires: "Carry Chains or Traction Tires" Changed Sat 9:11 PM, was "Carry chains or traction tires"', as if nothing had
changed (2026-12-20). Run after touching last_change() or changed_tag()."""
import os
import sys
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import build_site as b  # noqa: E402

TZ = ZoneInfo("America/Los_Angeles")
T0 = datetime(2026, 12, 20, 5, 11, tzinfo=timezone.utc)  # Sat 9:11 PM PST


def row(t, lv, lb, ch=None, sn=None, road="", wa=False):
    return {"_t": T0 + timedelta(minutes=t), "lv": lv, "lb": lb, "ch": ch, "sn": sn, "road": road, "wa": wa}


CARRY = "Carry chains or traction tires"
SNOW = b.LEVELS["snowice"][1]
CASES = [
    ("headline: chain advice to snow (Santiam, real)",
     [row(-15, "caution", CARRY, "Advised", "Not reported", "Bare Pavement"), row(0, "snowice", SNOW, "Advised", "Yes", "Snow Pack Breaking Up")],
     f"Changed 9:11 PM from \u201c{CARRY}\u201d to \u201c{SNOW}\u201d"),
    ("headline: snow to chain advice (Willamette, real)",
     [row(-15, "snowice", SNOW, "Advised", "Yes", "Snow"), row(0, "caution", CARRY, "Advised", "In places", "Spots of Ice")],
     f"Changed 9:11 PM from \u201c{SNOW}\u201d to \u201c{CARRY}\u201d"),
    ("answer only: chains",
     [row(-15, "snowice", SNOW, "Advised", "Yes"), row(0, "snowice", SNOW, "Required", "Yes")],
     "Chains changed 9:11 PM from \u201cAdvised\u201d to \u201cRequired\u201d"),
    # a yes/no answer says what is reported now, not 'from "Not reported" to "Yes"' (Canyon Creek, 2026-12-31)
    ("water now reported (Canyon Creek, real)",
     [row(-15, "caution", CARRY, "Advised", "Not reported"), row(0, "caution", CARRY, "Advised", "Not reported", wa=True)],
     "Water on the road reported since 9:11 PM"),
    ("water no longer reported",
     [row(-15, "caution", CARRY, "Advised", "Not reported", wa=True), row(0, "caution", CARRY, "Advised", "Not reported")],
     "No water on the road reported since 9:11 PM"),
    ("snow answer now reported, same headline",
     [row(-15, "snowice", SNOW, "Advised", "Not reported"), row(0, "snowice", SNOW, "Advised", "Yes")],
     "Snow or ice on the road reported since 9:11 PM"),
    ("snow answer: report says none now (bare, dry, wet)",
     [row(-15, "snowice", SNOW, "Advised", "Yes"), row(0, "snowice", SNOW, "Advised", "None reported")],
     "No snow or ice on the road reported since 9:11 PM"),
    # 'Not reported' can mean the report left the surface out (Idaho 511 road text gone, special condition still snow):
    # never 'No snow or ice reported' under a snow headline
    ("snow answer left out of the report keeps both words",
     [row(-15, "snowice", SNOW, "Advised", "Yes"), row(0, "snowice", SNOW, "Advised", "Not reported")],
     "Snow or ice on the road changed 9:11 PM from \u201cYes\u201d to \u201cNot reported\u201d"),
    ("snow answer from the agency's 'None reported'",
     [row(-15, "snowice", SNOW, "Advised", "None reported"), row(0, "snowice", SNOW, "Advised", "Yes")],
     "Snow or ice on the road reported since 9:11 PM"),
    ("snow answer in places to yes keeps both words",
     [row(-15, "snowice", SNOW, "Advised", "In places"), row(0, "snowice", SNOW, "Advised", "Yes")],
     "Snow or ice on the road changed 9:11 PM from \u201cIn places\u201d to \u201cYes\u201d"),
    ("water after a stretch without a report",
     [row(-30, "caution", CARRY, "Advised", "Not reported"), row(-15, "unknown", "No current report", road="No report"),
      row(0, "caution", CARRY, "Advised", "Not reported", wa=True)],
     "Water on the road reported since 9:11 PM (after a stretch with no report)"),
    ("nothing changed", [row(-15, "snowice", SNOW, "Advised", "Yes"), row(0, "snowice", SNOW, "Advised", "Yes")], ""),
]
bad = 0
for name, rows, want in CASES:
    got = b.changed_tag(b.last_change(rows), T0 + timedelta(minutes=5), TZ)
    got = b.re.sub(r"<[^>]+>", "", got)
    if got != want:
        bad += 1
        print(f"WRONG {name}: {got!r}, not {want!r}")
print(f"{len(CASES) - bad}/{len(CASES)} right")
sys.exit(1 if bad else 0)
