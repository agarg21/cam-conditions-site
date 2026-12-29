#!/usr/bin/env python3
"""How a California road row says where its chain controls are (no network). Run after touching cc_spread(), cc_winter(), cc_at() or CC_CODES."""
import os
import re
import sys
from datetime import datetime, timezone
from types import SimpleNamespace

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import build_site as b  # noqa: E402


def rows(calm, *on):
    return [{"kind": b.CC_KIND["R-0"], "where": f"Calm {i}"} for i in range(calm)] + [
        {"kind": "Closed" if c == "closed" else b.CC_KIND[c], "where": w} for c, w in on]


AWD, TIRES = "required, except all-wheel drive with snow tires", "required, except cars with snow tires"
CASES = [
    (rows(5), None), ([], None),
    (rows(4, ("closed", "MONITOR PASS")), None),  # the gate alone: Highway 89 on a dry day
    (rows(4, ("HT", "Colfax"), ("W", "Nyack"), ("VM", "Alta")), None),  # held, 'watch for snow', metered: not a chain control
    (rows(48, ("closed", "MONITOR PASS"), ("R-2", "Luther Pass")), f"Chain controls R-2 at Luther Pass (1 of 50 Caltrans checkpoints): {AWD}"),
    (rows(0, ("R-1", "A"), ("R-1", "B"), ("R-1", "C")), f"Chain controls R-1 at 3 of 3 Caltrans checkpoints: {TIRES}"),
    (rows(6, ("R-2", "A"), ("R-1", "B"), ("R-1", "C"), ("R-2", "D")), f"Chain controls at 4 of 10 Caltrans checkpoints, strictest R-2: {AWD}"),
    (rows(8, ("R-3", "CASTLE PEAK"), ("R-1", "Nyack")), "Chain controls at Castle Peak and Nyack (2 of 10 Caltrans checkpoints), strictest R-3: required on all vehicles"),
    (rows(8, ("R-2", "Echo Summit"), ("R-2", "Echo Summit")), f"Chain controls R-2 at Echo Summit (2 of 10 Caltrans checkpoints): {AWD}"),
    (rows(9, ("R-1 MODIFIED", "Cajon")), "Chain controls R-1 for trucks and trailers at Cajon (1 of 10 Caltrans checkpoints)"),
    (rows(9, ("R-1", "3 miles south of Dunsmuir")), f"Chain controls R-1 3 miles south of Dunsmuir (1 of 10 Caltrans checkpoints): {TIRES}"),
    (rows(9, ("R-1", "20/80 Junction"),), f"Chain controls R-1 at 20/80 Junction (1 of 10 Caltrans checkpoints): {TIRES}"),
]
bad = 0
for segs, want in CASES:
    got = b.cc_spread(segs)
    if (got and got[1]) != want:
        bad += 1
        print(f"WRONG {got}\n  not {want!r}")
for segs, label, want in [  # the headline above already names the rule: not said twice
        (rows(1, ("R-1", "A"), ("R-1", "B"), ("R-1", "C")), b.CC_KIND["R-1"], "At 3 of 4 Caltrans checkpoints"),
        (rows(2, ("R-1", "A"), ("R-2", "B"), ("R-1", "C")), "Chain controls in effect", "At 3 of 5 Caltrans checkpoints, strictest R-2"),
        (rows(2, ("R-1", "3 miles south of Dunsmuir")), b.CC_KIND["R-1"], "3 miles south of Dunsmuir (1 of 3 Caltrans checkpoints)"),
        (rows(2, ("closed", "MONITOR PASS"), ("R-1", "A"), ("R-2", "B"), ("R-1", "C")), "Chain controls in effect; Monitor Pass closed for the winter", "At 3 of 6 Caltrans checkpoints, strictest R-2"),
        (rows(2, ("closed", "MONITOR PASS"), ("R-1", "A")), "Closed at Monitor Pass", "Chain controls R-1 at A (1 of 4 Caltrans checkpoints)")]:
    CASES.append(None)
    if (got := b.cc_spread(segs, label)[0]) != want:
        bad += 1
        print(f"WRONG {got}\n  not {want!r}")
TAHOE = [("I-80", "Nyack"), ("US 50", "Echo Summit"), ("SR 89", "Emerald Bay"), ("SR 28", "Kings Beach"), ("SR 267", "Brockway")]
for on, road, want in [  # a page over several highways names the ones that have controls (Lake Tahoe, 2026-12-20: only SR 89)
        ({"SR 89"}, " on SR 89", "Chain controls R-2 at Emerald Bay on SR 89 (1 of 5 Caltrans checkpoints)"),
        ({"I-80", "SR 89"}, " on I-80 and SR 89", "Chain controls R-2 at Nyack and Emerald Bay on I-80 and SR 89 (2 of 5 Caltrans checkpoints)"),
        ({"I-80", "US 50", "SR 89"}, " on I-80, US 50 and SR 89", "Chain controls R-2 on I-80, US 50 and SR 89 at 3 of 5 Caltrans checkpoints"),
        ({"I-80", "US 50", "SR 89", "SR 28"}, "", "Chain controls R-2 at 4 of 5 Caltrans checkpoints"),  # four or more: a list, not a headline
        ({r for r, _ in TAHOE}, "", "Chain controls R-2 at 5 of 5 Caltrans checkpoints"), (set(), "", None)]:
    CASES.append(None)
    segs = [{"kind": b.CC_KIND["R-2" if r in on else "R-0"], "where": w, "route": r} for r, w in TAHOE]
    if (got := (b.cc_roads(segs), (b.cc_spread(segs) or [None])[0])) != (road, want):
        bad += 1
        print(f"WRONG {got}\n  not {(road, want)!r}")
one = [{"kind": b.CC_KIND[k], "where": w, "route": r} for k, w, r in [("R-0", "Monitor Pass", "SR 89 over Monitor Pass"), ("R-2", "Emerald Bay", "SR 89 Luther Pass to Lake Tahoe")]]
CASES.append(None)
if b.cc_roads(one):  # two stretches of one highway
    bad += 1
    print("WRONG", b.cc_roads(one))
# A checkpoint closed at a gate Caltrans lists as "Winter Closure" is not the headline; any other closed checkpoint is.
NOW = datetime(2026, 12, 21, 6, 0, tzinfo=timezone.utc)
GATE = {"rank": 0, "work": "Winter Closure", "road": "SR 89", "near": "near Monitor Pass", "dirs": [], "lanes": set(), "of": 2, "from": "Closure Gate", "to": "", "gate": "",
        "mp": [17.5, 7.6], "start": NOW, "end": None, "delay": 0, "shifts": False, "at": [(38.660554, -119.726319), (38.680784, -119.593075)]}
C = {"slug": "test-89", "name": "Test 89", "short": "Test 89", "on": "SR 89", "route": "SR 89", "between": "A and B", "lcs": [{"route": "SR-89", "name": "SR 89"}],
     "cc_routes": [{"route": "SR-89", "name": "SR 89 over Monitor Pass", "via": "A", "district": 10}, {"route": "SR-89", "name": "SR 89 Luther Pass", "via": "B", "district": 3}]}
b.REPORTS = SimpleNamespace(fetched=NOW)


def point(code, where, at, route="SR 89 over Monitor Pass"):
    lv, kind, _ = ("closed", "Closed", 0) if code == "closed" else b.CC_CODES[code]
    return {"strict": 0, "ri": 0, "pm": 0, "route": route, "where": where, "at": at, "dir": "eastbound", "cond": kind, "kind": kind, "lv": lv, "notice": code in ("HT",)}


SHUT, CALM, R1, R2 = (point("closed", "MONITOR PASS", (38.66055, -119.72635)), point("R-0", "Topaz", (38.64, -119.53)),
                      point("R-1", "Markleeville", (38.69, -119.78)), point("R-2", "Luther Pass", (38.79, -119.95), "SR 89 Luther Pass"))
STORM, HELD = point("closed", "Emerald Bay", (38.95, -120.09), "SR 89 Luther Pass"), point("HT", "Truckee", (39.33, -120.2), "SR 89 Luther Pass")
WINTER = "; Monitor Pass closed for the winter"
for segs, now, level, want, head in [
        ([SHUT, CALM, R1, R2], [GATE], "snowice", "Chain controls in effect" + WINTER, "Yes: chain controls in effect" + WINTER),
        ([SHUT, CALM, R2], [GATE], "snowice", "Chain controls R-2" + WINTER, "Yes: chain controls R-2" + WINTER),
        ([SHUT, CALM], [GATE], "clear", "No chain controls now" + WINTER, "No chain controls now" + WINTER),
        ([SHUT, CALM, R2, STORM], [GATE], "closed", "Closed at Emerald Bay" + WINTER, "Closed at Emerald Bay (chain controls at 1 checkpoint)" + WINTER),
        ([SHUT, R2, HELD], [GATE], "snowice", "All eastbound traffic held at Truckee" + WINTER, "All eastbound traffic held at Truckee (chain controls at 1 checkpoint)" + WINTER),
        ([SHUT, CALM, R2], [], "closed", "Closed at Monitor Pass", "Closed at Monitor Pass (chain controls at 1 checkpoint)"),  # the list has no gate: a closure
        ([SHUT, CALM, R2], None, "closed", "Closed at Monitor Pass", "Closed at Monitor Pass (chain controls at 1 checkpoint)"),  # the list did not load
        ([SHUT, CALM], [dict(GATE, work="Slide removal")], "closed", "SR 89 closed near Monitor Pass", "SR 89 closed near Monitor Pass"),
        ([SHUT, CALM, R2], [dict(GATE, road="SR 203")], "closed", "Closed at Monitor Pass", "Closed at Monitor Pass (chain controls at 1 checkpoint)"),
        ([SHUT], [GATE], "closed", None, None)]:  # nothing else on the page: closed it is
    CASES.append(None)
    found = None if now is None else {"ok": True, "t": NOW, "now": now, "planned": []}
    page, lv, label, _ = b.build_caltrans_area(C, segs, [], NOW, {}, found=found)
    top = re.search(r'<h2 class="verdict__label">(.*?)</h2>', page)[1]
    if b.SIMPLE and head:  # Q46 page: the count of chain-control checkpoints is in the tally under the headline, not in it
        head = re.sub(r" \(chain controls at \d+ checkpoints?\)", "", head)
    if lv != level or (want and (label, top) != (want, head)) or (want is None and "losed" not in label):
        bad += 1
        print(f"WRONG {(lv, label, top)}\n  not {(level, want, head)}")
print(f"{len(CASES) - bad} of {len(CASES)} right")
sys.exit(bool(bad))
