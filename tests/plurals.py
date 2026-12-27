#!/usr/bin/env python3
"""Counts on the hubs agree with their nouns (live 2026-12-27: Minnesota 'MN 73 and 1 more routes', 'Normal driving conditions
on all 1 segment'; South Dakota 'and 1 more routes'; Wisconsin '1 more segments, worst first'). count_of() and the MnDOT hub
lines (no network). Run it after touching count_of() or a hub's 'more routes' / 'more segments' words."""
import json
import os
import sys
import tempfile
from datetime import datetime, timezone

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import build_site as b  # noqa: E402

bad = 0


def check(got, want, what):
    global bad
    if got != want:
        bad += 1
        print(f"WRONG {what}: got {got!r}, want {want!r}")


check(b.count_of(1, "more route"), "1 more route", "one route")
check(b.count_of(2, "more route"), "2 more routes", "two routes")
check(b.count_of(0, "segment"), "0 segments", "zero is plural")
check(b.count_of(1, "more road section"), "1 more road section", "Missouri's unit, one")
check(b.count_of(24, "more road section"), "24 more road sections", "Missouri's unit, many")
check(b.count_of(1, "more closure or incident", "more closures and incidents"), "1 more closure or incident", "own singular")
check(b.count_of(3, "more closure or incident", "more closures and incidents"), "3 more closures and incidents", "own plural")


def feat(lon, title, where):
    return {"bbox": [lon - 0.5, 45.0, lon + 0.5, 46.0], "title": title, "tooltip": title, "uri": "event/X",
            "description": f"<div data-test-desc-type='winterDriving'><p> {where}. <span data-test-desc-phrase='1'> x</span>. </p> </div>"}


def hub(routes, normal_on=("I-90",)):
    """The Minnesota hub's top for one light-snow segment on each route in routes, plus one normal segment per route in normal_on."""
    feats = [feat(-95.0 + i * 0.1, f"{r}: Light slush on roadway.", f"Between A{i} and B{i}") for i, r in enumerate(routes)]
    feats += [feat(-93.0, f"{r}: Normal driving conditions.", "Between C and D") for r in normal_on]
    with tempfile.TemporaryDirectory() as d:
        with open(os.path.join(d, "mn_winter_driving.json"), "w") as f:
            json.dump({"data": {"mapFeaturesQuery": {"mapFeatures": feats}}}, f)
        sw = b.mn_statewide(d)
    now = datetime(2026, 12, 27, 20, 13, tzinfo=timezone.utc)
    top, _ = b.mn_statewide_html(sw, "https://511mn.org/", (), now, [("I-90", "/roads/i-90-minnesota/", ("I-90",))])
    return top


b.REPORTS = None
five = hub(["MN 1", "MN 6", "MN 65", "MN 73", "MN 11"])
check("and 1 more route)" in five, True, "five routes: 'and 1 more route'")
check("more routes" in five, False, "five routes: never 'more routes'")
six = hub(["MN 1", "MN 6", "MN 65", "MN 73", "MN 11", "US 71"])
check("and 2 more routes)" in six, True, "six routes: 'and 2 more routes'")
check("<dd>Normal driving conditions on its only segment</dd>" in five, True, "an interstate with one segment")
check("all 1 segment" in five, False, "never 'all 1 segment'")
two = hub(["MN 1"], ("I-90", "I-90"))
check("<dd>Normal driving conditions on all 2 segments</dd>" in two, True, "an interstate with two segments")
print(f"{'all' if not bad else bad} {'right' if not bad else 'wrong'}")
sys.exit(bool(bad))
