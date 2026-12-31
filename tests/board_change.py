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
     "Since 9:11 PM: chains required (was advised)"),
    # chains say the new answer in words too, time first, not 'from "Not reported" to "Advised"' (Canyon Creek, 2026-12-31)
    ("chain advice now reported (Canyon Creek, real)",
     [row(-15, "snowice", SNOW, None, "Yes"), row(0, "snowice", SNOW, "Advised", "Yes")],
     "Since 9:11 PM: chains advised"),
    ("chain rule from the agency's 'None reported'",
     [row(-15, "snowice", SNOW, "None reported", "Yes"), row(0, "snowice", SNOW, "Required, except all-wheel drive", "Yes")],
     "Since 9:11 PM: chains required, except all-wheel drive"),
    ("chain rule dropped",
     [row(-15, "snowice", SNOW, "Advised", "Yes"), row(0, "snowice", SNOW, "Not reported", "Yes")],
     "Since 9:11 PM: no chain or traction-tire rule or advice reported (was chains advised)"),
    ("Oregon carry rule to required",
     [row(-15, "snowice", SNOW, CARRY, "Yes"), row(0, "snowice", SNOW, "Required", "Yes")],
     "Since 9:11 PM: chains required (was carry chains or traction tires)"),
    ("traction tires to chains for some vehicles",
     [row(-15, "snowice", SNOW, "Traction tires required", "Yes"), row(0, "snowice", SNOW, "Required for some vehicles", "Yes")],
     "Since 9:11 PM: chains required for some vehicles (was traction tires required)"),
    ("UDOT one-way rule after a stretch without a report",
     [row(-30, "snowice", SNOW, "Advised", "Yes"), row(-15, "unknown", "No current report", road="No report"),
      row(0, "snowice", SNOW, "Required, westbound only", "Yes")],
     "Since 9:11 PM: chains required, westbound only (was advised) (after a stretch with no report)"),
    ("ODOT either-rule keeps its first word (reviewer P2)",
     [row(-15, "snowice", SNOW, "Chains or traction tires required", "Yes"), row(0, "snowice", SNOW, "Required", "Yes")],
     "Since 9:11 PM: chains required (was chains or traction tires required)"),
    ("answer with its own semicolon after a gap",
     [row(-30, "snowice", SNOW, "Advised", "Yes"), row(-15, "unknown", "No current report", road="No report"),
      row(0, "snowice", SNOW, "Traction tires required; chains for some vehicles", "Yes")],
     "Since 9:11 PM: traction tires required; chains for some vehicles (was chains advised) (after a stretch with no report)"),
    ("from unknown says so",
     [row(-15, "snowice", SNOW, "Unknown", "Yes"), row(0, "snowice", SNOW, "Required", "Yes")],
     "Since 9:11 PM: chains required (was unknown)"),
    ("to unknown",
     [row(-15, "snowice", SNOW, "Required", "Yes"), row(0, "snowice", SNOW, "Unknown", "Yes")],
     "Since 9:11 PM: chain rule unknown (was chains required)"),
    ("chain answer between two no-rule words is no change",
     [row(-15, "snowice", SNOW, "Not reported", "Yes"), row(0, "snowice", SNOW, "None reported", "Yes")], ""),
    ("chain answer with markup characters is escaped",
     [row(-15, "snowice", SNOW, None, "Yes"), row(0, "snowice", SNOW, "Required <b>&</b>", "Yes")],
     "Since 9:11 PM: chains required &lt;b&gt;&amp;&lt;/b&gt;"),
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
    # only our wording changed: 'Changed 2:35 PM from "Closed" to "I-80 closed"' hid that I-80 had closed at 1:32 PM (Donner, 2026-12-31)
    ("closure label now names the road (Donner, real): the closing is the change",
     [row(-45, "snowice", "Chain controls R-2", "Required, except all-wheel drive", "Not reported"),
      row(-30, "closed", "Closed", "Required, except all-wheel drive", "Not reported"),
      row(-15, "closed", "Closed", "Required, except all-wheel drive", "Not reported"),
      row(0, "closed", "I-80 closed", "Required, except all-wheel drive", "Not reported")],
     "Changed 8:41 PM from \u201cChain controls R-2\u201d to \u201cClosed\u201d"),
    ("route-named closure only: no change",
     [row(-15, "closed", "Closed", None, "Not reported"), row(0, "closed", "US 50 closed", "Required", "Yes")], ""),
    ("route-named one-way closure is the plain one-way one",
     [row(-15, "closed", "Closed eastbound", "Required", "Not reported"), row(0, "closed", "I-80 closed eastbound", "Required", "Not reported")], ""),
    ("closed one way to closed both ways is still a change",
     [row(-15, "closed", "I-80 closed eastbound", "Required", "Not reported"), row(0, "closed", "I-80 closed", "Required", "Not reported")],
     "Changed 9:11 PM from \u201cI-80 closed eastbound\u201d to \u201cI-80 closed\u201d"),
    ("plain one-way closure to the road closed both ways is still a change",
     [row(-15, "closed", "Closed eastbound", "Required", "Not reported"), row(0, "closed", "I-80 closed", "Required", "Not reported")],
     "Changed 9:11 PM from \u201cClosed eastbound\u201d to \u201cI-80 closed\u201d"),
    ("traffic held to a road closure is still a change (Echo, real)",
     [row(-15, "closed", "All traffic held at 4 checkpoints", None, "Not reported"), row(0, "closed", "US 50 closed", None, "Not reported")],
     "Changed 9:11 PM from \u201cAll traffic held at 4 checkpoints\u201d to \u201cUS 50 closed\u201d"),
    ("a closure with its stretch is not folded",
     [row(-15, "closed", "Closed", None, "Not reported"), row(0, "closed", "I-80 closed, Colfax to the Nevada State line", None, "Not reported")],
     "Changed 9:11 PM from \u201cClosed\u201d to \u201cI-80 closed, Colfax to the Nevada State line\u201d"),
]
bad = 0
for name, rows, want in CASES:
    got = b.changed_tag(b.last_change(rows), T0 + timedelta(minutes=5), TZ)
    got = b.re.sub(r"<[^>]+>", "", got)
    if got != want:
        bad += 1
        print(f"WRONG {name}: {got!r}, not {want!r}")
# the board adds the zone when a row's zone is not the board's own: it must follow the time, before the colon
z = b.zoned(b.changed_tag(b.last_change(CASES[2][1]), T0 + timedelta(minutes=5), TZ), ZoneInfo("America/Denver"), TZ,
            T0 + timedelta(minutes=5))
if "Since 9:11 PM MST: chains required (was advised)" not in z:
    bad += 1
    print(f"WRONG zoned: {z!r}")
print(f"{len(CASES) + 1 - bad}/{len(CASES) + 1} right")
sys.exit(1 if bad else 0)
