#!/usr/bin/env python3
"""month_report.tally() (Q47 step 2 prep): a closure miles from the pass on the same highway ('I-5 closed southbound 17 mi south
of Stage Road Pass', wa_alerts.label() past SUMMIT_MI) counts as 'closed_away', never as the pass's own closed hours; a run of
checks that switches between a closure at the pass and one miles away is two closures, each marked. Made-up rows, no network.
Run it after touching tally(), away() or the closure lines of scripts/month_report.py."""
import os
import sys
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import month_report as m  # noqa: E402

bad = 0


def check(ok, what):
    global bad
    if not ok:
        bad += 1
        print("WRONG:", what)


T0 = datetime(2026, 12, 21, 10, 0, tzinfo=timezone.utc)


def rows(*spec):
    """spec: (minutes from T0, level, label) per check."""
    return [{"_t": T0 + timedelta(minutes=a), "t": (T0 + timedelta(minutes=a)).isoformat(), "lv": lv, "lb": lb} for a, lv, lb in spec]


# 1. Only miles-away closures: no 'closed' hours, no closed episode; the closure is kept, marked away.
v = rows((0, "clear", "Open"), (15, "closed", "I-5 closed southbound 17 mi south of Stage Road Pass"),
         (30, "closed", "I-5 closed southbound 17 mi south of Stage Road Pass"), (45, "clear", "Open"))
h, ep, shut = m.tally(v)
check(h.get("closed", 0) == 0 and abs(h["closed_away"] - 0.5) < 1e-9, f"away hours {dict(h)}")
check(ep["closed"] == 0 and ep["closed_away"] == 1, f"episodes {dict(ep)}")
check(len(shut) == 1 and shut[0]["away"] is True and shut[0]["w"] == ["I-5 closed southbound 17 mi south of Stage Road Pass"],
      f"one away closure {shut}")
check(abs(h["seen"] - 1.0) < 1e-9 and abs(h["clear"] - 0.5) < 1e-9, "seen and clear hours unchanged")

# 2. At the pass: 'Closed', 'Closed eastbound' count as closed (unchanged).
h, ep, shut = m.tally(rows((0, "closed", "Closed"), (15, "closed", "Closed eastbound"), (30, "snowice", "Snow")))
check(abs(h["closed"] - 0.5) < 1e-9 and h.get("closed_away", 0) == 0 and ep["closed"] == 1, f"at pass {dict(h)}")
check(len(shut) == 1 and shut[0]["away"] is False and shut[0]["w"] == ["Closed", "Closed eastbound"], f"one closure {shut}")

# 3. Miles away, then at the pass, then miles away again (Bennett 2026-12-21): three closures, hours split.
h, ep, shut = m.tally(rows((0, "closed", "OR 35 closed 11 mi north of Bennett Pass"), (15, "closed", "Closed"),
                           (30, "closed", "Closed"), (45, "closed", "OR 35 closed 19 mi north of Bennett Pass"), (60, "clear", "Open")))
check([x["away"] for x in shut] == [True, False, True], f"split closures {[(x['away'], x['w']) for x in shut]}")
check(abs(h["closed"] - 0.5) < 1e-9 and abs(h["closed_away"] - 0.5) < 1e-9, f"split hours {dict(h)}")
check(ep["closed"] == 1 and ep["closed_away"] == 2, f"split episodes {dict(ep)}")

# 4. A range ('4 to 17 mi east of Government Camp') and 'to past' wording are miles away; a 'Closed' with no place is not.
check(m.away({"lv": "closed", "lb": "US 26 closed 4 to 17 mi east of Government Camp"}), "range is away")
check(m.away({"lv": "closed", "lb": "US 12 closed 59 mi west of Lolo Pass to past Kooskia"}), "'to past' is away")
check(not m.away({"lv": "closed", "lb": "Closed westbound"}) and not m.away({"lv": "snowice", "lb": "3 mi east of X"}),
      "plain closed and non-closed rows are not away")

# 5. A gap over 2 h between closed checks starts a new closure (unchanged rule).
h, ep, shut = m.tally(rows((0, "closed", "Closed"), (180, "closed", "Closed")))
check(len(shut) == 2, f"gap splits {len(shut)}")

# 5b. A closure config/reports.json leaves out (Sexton 12-21 rest-area misread; also its neighbours miles away) counts as 'closed_out'; another
# closure the same day still counts; a start that matches nothing changes nothing; an unlisted miles-away closure stays away.
v = rows((0, "closed", "Closed"), (15, "closed", "Closed"), (30, "clear", "Open"), (60, "closed", "Closed"), (75, "clear", "Open"))
h, ep, shut = m.tally(v, ["2026-12-21T10:00"])
check(abs(h["closed_out"] - 0.5) < 1e-9 and abs(h["closed"] - 0.25) < 1e-9, f"left-out hours {dict(h)}")
check([x["out"] for x in shut] == [True, False] and ep["closed"] == 1 and ep["closed_out"] == 1, f"left-out marks {dict(ep)}")
h2, _, shut2 = m.tally(v, ["2026-12-22T10:00"])
check(abs(h2["closed"] - 0.75) < 1e-9 and not h2.get("closed_out") and not any(x["out"] for x in shut2), "no match: unchanged")
h3, _, shut3 = m.tally(rows((0, "closed", "OR 35 closed 11 mi north of Bennett Pass"), (15, "clear", "Open")), ["2026-12-21T10:00"])
check(shut3[0]["out"] and abs(h3["closed_out"] - 0.25) < 1e-9 and not h3.get("closed_away"),
      "a listed miles-away closure (the same misread at a neighbour, Stage Road 12-21) is left out too")
h4, _, shut4 = m.tally(rows((0, "closed", "OR 35 closed 11 mi north of Bennett Pass"), (15, "clear", "Open")))
check(not shut4[0]["out"] and abs(h4["closed_away"] - 0.25) < 1e-9, "unlisted miles-away closure stays 'closed_away'")

# 6. The same pattern as the report page (one rule for both).
import reports_page  # noqa: E402
check(m.MILES_AWAY.pattern == reports_page.MILES_AWAY.pattern, "one MILES_AWAY pattern")

# Q47 P3 (2026-12-30): one leave_out rule with the page (reports_page.leave_out_hit): a full UTC minute, optional 'to'.
# A misread our checks split in two (gap over 2 h): 'from' alone leaves out only the first piece; with 'to' both pieces.
split = rows((0, "closed", "Closed"), (15, "closed", "Closed"), (180, "closed", "Closed"), (195, "clear", "Open"))
h5, _, s5 = m.tally(split, [{"from": "2026-12-21T10:00"}])
check(len(s5) == 2 and s5[0]["out"] and not s5[1]["out"] and abs(h5["closed"] - 0.25) < 1e-9, f"'from' alone: first piece only {dict(h5)}")
h6, _, s6 = m.tally(split, [{"from": "2026-12-21T10:00", "to": "2026-12-21T13:00"}])
check(all(x["out"] for x in s6) and h6.get("closed", 0) == 0 and abs(h6["closed_out"] - 1.25) < 1e-9, f"'to' leaves out both pieces {dict(h6)}")
h7, _, s7 = m.tally(split, [{"from": "2026-12-21T10:00", "to": "2026-12-21T12:59"}])
check(s7[0]["out"] and not s7[1]["out"], "'to' is inclusive by the minute: a piece starting after it is kept")
# a prefix shorter than a minute ('2026-12-21T1') used to match every closure from 10:00 to 19:59: refused now
for badfrom in ("2026-12-21T1", "2026-12-21", "2026-12-21T10:0"):
    try:
        m.tally(split, [badfrom])
        check(False, f"from {badfrom!r} accepted")
    except ValueError:
        pass
try:
    m.tally(split, [{"from": "2026-12-21T13:00", "to": "2026-12-21T10:00"}])
    check(False, "'to' before 'from' accepted")
except ValueError:
    pass
# a minute off matches nothing (no silent near-match), and unmatched() names that entry for the report
h8, _, s8 = m.tally(split, ["2026-12-21T10:01"])
check(not any(x["out"] for x in s8) and abs(h8["closed"] - 1.25) < 1e-9, "a minute off leaves nothing out")
ents = [{"pass": "a", "from": "2026-12-21T10:00", "why": "x"}, {"pass": "a", "from": "2026-12-21T10:01", "why": "y"},
        {"pass": "b", "from": "2026-12-21T10:00", "why": "z"}]
miss = m.unmatched(ents, {"a": m.closure_runs(split)})
check([x["why"] for x in miss] == ["y", "z"], f"unmatched names the mistyped minute and the pass with no data {miss}")

# Pacific month (Claude in chat 2027-01-01): December = Dec 1 08:00Z to Jan 1 08:00Z; DST months use -07:00; 744 h.
wa, wz = m.month_window(2026, 12)
check((wa.isoformat(), wz.isoformat()) == ("2026-12-01T08:00:00+00:00", "2027-01-01T08:00:00+00:00"), f"December window {wa} {wz}")
ja, jz = m.month_window(2026, 7)
check((ja.isoformat(), jz.isoformat()) == ("2026-07-01T07:00:00+00:00", "2026-08-01T07:00:00+00:00"), f"July window (PDT) {ja} {jz}")
check(round(m.hrs(wz - wa)) == 744, "744 calendar hours in December")
edge = [{"_t": datetime(2026, 12, 1, 7, 59, tzinfo=timezone.utc)}, {"_t": datetime(2026, 12, 1, 8, 0, tzinfo=timezone.utc)},
        {"_t": datetime(2027, 1, 1, 7, 59, tzinfo=timezone.utc)}, {"_t": datetime(2027, 1, 1, 8, 0, tzinfo=timezone.utc)}]
check([r["_t"].minute for r in m.in_window(edge, wa, wz)] == [0, 59], "window keeps its start, drops its end")
# the last check's time never runs past the window's end (a check 10 min before the end counts 10 min, not 15 or 45)
endv = rows((0, "closed", "Closed"), (20, "closed", "Closed"))
hz, _, _ = m.tally(endv, end=T0 + timedelta(minutes=30))
check(abs(hz["closed"] - 0.5) < 1e-9, f"end clip {dict(hz)}")
hz2, _, _ = m.tally(endv)
check(abs(hz2["closed"] - (20 + 15) / 60) < 1e-9, f"no end: old rule {dict(hz2)}")
# what Caltrans's checkpoints said beside a closed check (the stored road words, not the highway text we misread)
check(m.checkpoints({"road": "Closed to traffic. Chain controls R-2"}) == "closed", "checkpoint closed")
check(m.checkpoints({"road": "Chains are required on all vehicles except 4WD with snow tires."}) == "rule", "chain rule, no closure")
check(m.checkpoints({"road": "Highway closed to all trucks."}) == "trucks", "closed to trucks only")
check(m.checkpoints({"road": ""}) == "none" and m.checkpoints({}) == "none", "no checkpoint words")
# reviewer 2027-01-01: a truck that caused a full closure is not the class it is closed to; any full sentence wins
for said in ("Closed to traffic due to an overturned truck.", "Closed to all vehicles due to a jackknifed tractor-semitrailer.",
             "Closed to traffic, trucks are being turned around.", "Closed to all trucks. Closed to traffic."):
    check(m.checkpoints({"road": said}) == "closed", f"full closure: {said}")
check(m.checkpoints({"road": "Closed to all tractor-semitrailer combinations. Chain controls R-2"}) == "trucks", "trucks only beside R-2")
ccv = rows((0, "closed", "I-80 closed"), (15, "closed", "I-80 closed"), (30, "closed", "I-80 closed"), (45, "clear", "Open"))
ccv[0]["road"], ccv[1]["road"], ccv[2]["road"] = "Chain controls R-2", "Chain controls R-2", "Closed to traffic."
br = m.cc_breakdown(ccv[:3], ccv, [0, 1, 2], T0 + timedelta(hours=5))
check(br["h"] == {"closed": 0.2, "trucks": 0.0, "rule": 0.5, "none": 0.0} and [x["n"] for x in br["runs"]] == [2, 1],
      f"breakdown {br['h']} {[x['n'] for x in br['runs']]}")

print("month_tally:", "all right" if not bad else f"{bad} wrong")
sys.exit(1 if bad else 0)
