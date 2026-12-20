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


def row(t, lv, lb, ch=None, sn=None, road=""):
    return {"_t": T0 + timedelta(minutes=t), "lv": lv, "lb": lb, "ch": ch, "sn": sn, "road": road, "wa": False}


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
