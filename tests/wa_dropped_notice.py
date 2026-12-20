"""When a WSDOT notice of work that stops traffic leaves the pass report before its time: python3 tests/wa_dropped_notice.py (no network)."""
import os
import sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
import wa_alerts as w

START = datetime(2026, 12, 20, 4, 0, tzinfo=ZoneInfo("America/Los_Angeles"))
BARE = "Compact snow and ice"
# real, 2026-12-19, as history keeps it (200 characters)
REAL = ("Compact snow and ice. Advance Notice: Avalanche control planned for US 2 Stevens Pass on 12/20/2026 at 4:00am. Eastbound traffic will be stopped at "
        "milepost 59 (scenic) and westbound traffic will be stopped at milepost 64.5 (Stevens Pass summit).")[:200]
FIRST = "Avalanche control planned for US 2 Stevens Pass on 12/20/2026 at 4:00am"
# (expected note, hours from the start now, text now, [(hours from the start, text then)])
C = [
("real", -6.7, BARE, [(-12, REAL), (-6.8, REAL)]),
("real", -6.0, "Snow and ice", [(-12, REAL), (-6.8, REAL), (-6.5, BARE), (-6.2, BARE)]),
("real", 1.5, BARE, [(-6.8, REAL), (-6.5, BARE)]),       # it may still be going on
("", 2.1, BARE, [(-6.8, REAL), (-6.5, BARE)]),           # over
("", 1.0, BARE, [(-6.8, REAL), (0.6, REAL)]),            # dropped after its start: the work is done
("", -6.0, REAL, [(-6.8, REAL)]),                        # still there
("", -6.0, BARE, [(-6.8, BARE)]),
("", -6.0, BARE, []),
("", -6.0, BARE + ". Avalanche control at Stevens Pass has been cancelled.", [(-6.8, REAL)]),
("", -5.0, BARE, [(-6.8, REAL), (-6.0, BARE + ". Avalanche control at Stevens Pass has been cancelled.")]),
("", -5.0, BARE, [(-6.8, REAL), (-6.0, "US 2 is closed at Stevens Pass.")]),
("", -5.0, "US 2 is closed at Stevens Pass.", [(-6.8, REAL)]),
("", -5.0, BARE, [(-6.8, BARE + ". Avalanche control is possible tonight.")]),   # no date and time
("", -5.0, BARE, [(-6.8, "Bare and wet. Avalanche control planned for SR 20 on 12/20/2026 at 4:00am.")]),
]
bad = 0
for want, h, text, then in C:
    now = START + timedelta(hours=h)
    got = w.dropped_notice([{"road": t, "_t": START + timedelta(hours=x)} for x, t in then], w.pass_report(text, [], "US 2", now), "US 2", now)
    last = max((x for x, t in then if t == REAL), default=0)
    if (got["note"] if got else "") != (FIRST if want else "") or (got and got["t"] != START + timedelta(hours=last)):
        bad += 1
        print("BAD", want or "none", h, text, "->", got)
print(f"{len(C) - bad} of {len(C)} right")
sys.exit(1 if bad else 0)
