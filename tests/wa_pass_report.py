"""WSDOT pass report texts and whether they close US 2 now: python3 tests/wa_pass_report.py (no network; exit 1 on a miss).
Most are made up; the real ones are marked. Add WSDOT's own words here whenever a page misread them."""
import os
import sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
from datetime import datetime
from zoneinfo import ZoneInfo
import wa_alerts as w

NOW = datetime(2026, 12, 20, 4, 20, tzinfo=ZoneInfo("America/Los_Angeles"))
# (expected closed, expected way, text)
C = [
(1, "", "An extended closure is expected, US 2 is closed between milepost 59 and milepost 64.5."),
(1, "", "US 2 is closed at Stevens Pass for avalanche control. An extended closure is expected."),
(1, "", "US 2 Stevens Pass is closed in both directions for planned avalanche control."),
(1, "", "US 2 is closed and the closure is expected to last until 8 a.m."),
(1, "", "US 2 is closed, expect an extended closure."),
(1, "", "US 2 is closed due to avalanche control work. Expect an extended closure."),
(1, "", "US 2 Stevens Pass closed for avalanche control, no estimated time to reopen."),
(1, "", "US 2 Stevens Pass is closed. WSDOT will provide an update should an extended closure become necessary."),
(1, "", "Both directions of US 2 are closed for scheduled avalanche control, possible closure until noon."),
(1, "eastbound", "Eastbound US 2 is closed at milepost 59 for avalanche control. Westbound is open."),
(1, "", "Expect extended closure. Eastbound US 2 is closed at milepost 59 and westbound is closed at milepost 64.5."),
(1, "", "The pass is closed, extended closure possible due to avalanche danger."),
(1, "", "US 2 remains closed if you are traveling to Leavenworth use I-90."),
(1, "", "US 2 is closed, if you must travel use I-90."),
(1, "", "If traveling east use I-90, US 2 is closed at Stevens Pass."),
(1, "", "US 2 is closed until further notice. If conditions improve the road could reopen at noon."),
(1, "", "Planned avalanche control: US 2 closed from milepost 59 to 64.5."),
(0, "", "Advance Notice: Avalanche control planned for US 2 Stevens Pass on 12/20/2026 at 4:00am. Eastbound traffic will be stopped at milepost 59 (scenic) and westbound traffic will be stopped at milepost 64.5 (Stevens Pass summit). WSDOT will provide an update should an extended closure become necessary."),
(0, "", "US 2 will be closed for avalanche control at 4 a.m. Sunday."),
(0, "", "An extended closure is expected if snowfall continues."),
(0, "", "An extended closure is possible, the pass is open."),
(0, "", "Expect intermittent closures for avalanche control, up to one hour."),
(0, "", "Traffic is stopped in both directions for avalanche control."),
(0, "", "A planned closure of US 2 starts at 4 a.m."),
(0, "", "A closure is expected, US 2 may be closed at 4 a.m."),
(0, "", "Planned closure tonight, the right lane is closed at milepost 60."),
(0, "", "US 2 is no longer closed, expect delays."),
(0, "", "US 2 is open, SR 20 is closed for the season."),
(0, "", "Avalanche control complete, US 2 has reopened."),
# real WSDOT words (Leavenworth city copy of a 2021 alert, KPQ 2017)
(0, "", "US 2 Stevens Pass will close on Monday, March 1st at 9:00 a.m. for extended avalanche control work. The highway will be closed in both directions from milepost 58 at Scenic to milepost 80, about 19 miles west of Leavenworth. There is no estimated time for reopening but WSDOT will provide an update at 1:00 p.m. An extended closure may become necessary."),
(0, "", "Highway 2 at Stevens Pass will be closed beginning at 4 a.m. tomorrow morning for avalanche control. The closure is expected to last between 30 minutes and two hours, but WSDOT will make that determination during the work."),
(0, "", "Eastbound traffic is stopped at milepost 58 at Scenic, and westbound traffic at milepost 65, the summit of Stevens Pass."),
(0, "", "WSDOT completed avalanche control work on US2 Stevens Pass and reopened US2 in both directions at 6:45am"),
# near them
(0, "", "US 2 Stevens Pass will close at 9 a.m. for avalanche control. The closure may be extended."),
(0, "", "US 2 will close at 4 a.m. The highway will be closed in both directions. This closure could last two hours."),
(0, "", "An extended closure may be necessary."),
(0, "", "Longer closures could be needed later in the week."),
(0, "", "US 2 is expected to be closed for avalanche control."),
(0, "", "US 2 is likely to be closed overnight."),
(1, "", "US 2 is closed. The closure may be extended."),
(1, "", "The closure of US 2 has been extended to 8 a.m. for avalanche control."),
(1, "", "The closure is expected to last until noon. US 2 is closed at milepost 59."),
(1, "", "US 2 Stevens Pass is closed in both directions from milepost 58 at Scenic to milepost 80. There is no estimated time for reopening. An extended closure may become necessary."),
(1, "", "Avalanche control planned for 12/20/2026 at 4:00am. US 2 is closed in both directions."),
(1, "", "Eastbound US 2 is closed at milepost 59. Westbound US 2 is closed at milepost 64.5."),
(1, "eastbound", "Eastbound US 2 is closed at milepost 59. Westbound traffic is moving, expect delays."),
(1, "westbound", "WB US 2 is closed at milepost 64.5 for avalanche control, possible extended closure."),
(1, "", "US 2 closed, avalanche control in progress, extended closure expected."),
(1, "", "Extended closure in effect for US 2 between Scenic and the summit."),
(1, "", "US 2 will remain closed until noon."),
(1, "", "Due to heavy snow and avalanche danger, US 2 Stevens Pass will remain closed overnight."),
(1, "", "US 2 is now closed from Scenic to Coles Corner, the next update is at noon and a longer closure is possible."),
(0, "", "US 2 is closed to oversize vehicles, expect intermittent closures."),
(0, "", "Intermittent closures are expected, the left lane is closed at milepost 62."),
(0, "", "Chains required. The chain-up area at milepost 58 is closed, a closure of the pass is possible."),
(0, "", "The closure has been lifted."),
(0, "", "Avalanche control work is complete and the closure has ended."),
]
bad = 0
for shut, way, text in C:
    r = w.pass_report("Compact snow and ice.\n" + text, [], "US 2", NOW)
    if r["closed"] != bool(shut) or r["way"] != way:
        bad += 1
        print("BAD closed =", r["closed"], "way =", r["way"] or "-", "|", text, "| shut:", r["shut"], "| note:", r["note"])
print(f"{len(C) - bad} of {len(C)} right")
sys.exit(1 if bad else 0)
