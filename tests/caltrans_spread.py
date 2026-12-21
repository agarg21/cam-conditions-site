#!/usr/bin/env python3
"""How a California road row says where its chain controls are (no network). Run after touching cc_spread(), cc_at() or CC_CODES."""
import os
import sys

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
print(f"{len(CASES) - bad} of {len(CASES)} right")
sys.exit(bool(bad))
