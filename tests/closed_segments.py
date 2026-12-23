#!/usr/bin/env python3
"""The headline of a road page whose agency's road report marks sections closed: where and which way, never a bare 'Closed' for the
whole road (NDDOT closed 7 westbound miles of I-94 on 2026-12-21; no network). Run after touching closed_label() or hot_rank()."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import build_site as b  # noqa: E402


def seg(where, d="", lv="closed", cond="Closed; Travel speeds: Closed/Blocked", kind="Closed"):
    return {"where": where, "dir": d, "lv": lv, "cond": cond, "kind": kind}


OK = seg("Taylor to Richardton", "", "clear", "Seasonal Conditions", "Seasonal conditions")
CASES = [
    ([OK, seg("Richardton to Antelope", "westbound")], "I-94 closed westbound, Richardton to Antelope"),
    ([seg("Richardton to Antelope", "westbound"), seg("Richardton to Antelope", "eastbound")], "I-94 closed, Richardton to Antelope"),
    ([seg("Richardton to Antelope")], "I-94 closed, Richardton to Antelope"),
    ([seg("Richardton to Antelope", "westbound"), seg("Antelope to Hebron", "westbound")], "I-94 closed westbound in 2 places"),
    ([seg("Richardton to Antelope", "westbound"), seg("Antelope to Hebron", "eastbound")], "I-94 closed in 2 places"),
    ([OK], None),
    ([seg("Richardton to Antelope", "westbound", cond="No Travel Advised", kind="No travel advised")], None),  # not a closure
    # Iowa DOT 2026-12-23 (I-35): impassable is not 'closed' in its words, and 5 overlapping segments are not '5 places'
    ([seg("Between Exit 159 and Exit 176", cond="Route impassable", kind="Route impassable"),
      seg("Between Exit 170 and Exit 188", cond="Route impassable", kind="Route impassable"),
      seg("Between Exit 96 and Exit 111", cond="Travel is not advised", kind="Travel not advised")], "Route impassable"),
]
bad = 0
for segs, want in CASES:
    if (got := b.closed_label(segs, "I-94")) != want:
        bad += 1
        print(f"WRONG {got!r}, not {want!r}")
print(f"{len(CASES) - bad} of {len(CASES)} right")
sys.exit(bool(bad))
