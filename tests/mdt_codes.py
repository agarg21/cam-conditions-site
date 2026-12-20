#!/usr/bin/env python3
"""What the Montana pages make of MDT's road-condition codes (no network). Run after touching MDT_WORDS, mdt_status() or mdt_next().

"severe_driving_conditions" is the code MDT really sends (Bozeman Pass, 2026-12-20); until then we knew only "severe_driving" from the
map legend, and the pass page said "No current report"."""
import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import build_site as b  # noqa: E402

CASES = [  # codes of the two directions over the pass, level, label on boards and at the top
    ("severe_driving_conditions,reduced_vis", "severe_driving_conditions,reduced_vis", "snowice", "Severe driving conditions"),
    ("wet", "severe_driving_conditions", "snowice", "Severe driving conditions"),
    ("severe_driving", "dry", "snowice", "Severe driving conditions"),
    ("snow_covered,reduced_vis", "snow_covered", "snowice", "Snow or ice on the road"),
    ("wet", "wet", "caution", "Wet road, take care"),
    ("dry", "dry", "clear", "Clear road"),
    ("road_closed", "severe_driving_conditions", "closed", "Closed"),
    ("season_closed", "season_closed", "closed", "Closed"),
    ("closed", "closed", "closed", "Closed"),
    ("unknown", "unknown", "unknown", "No current report"),
    ("reduced_vis", "", "unknown", "No current report"),
    ("brand_new_code", "dry", "caution", "Brand new code"),       # never green, never "No current report"
    ("blowing_snow", "dry", "snowice", "Snow or ice on the road"),
]

bad = 0
p = {"slug": "x", "mdt_segments": ["1", "2"], "mdt_where": ""}
for a, z, level, label in CASES:
    with tempfile.TemporaryDirectory() as d:
        with open(os.path.join(d, "mdt_road_conditions.json"), "w") as f:
            json.dump({"1": {"road_condition": a}, "2": {"road_condition": z}}, f)
        st = b.mdt_status(d, p)
    got = (b.classify(st), b.status_label(st, b.classify(st), "MT"))
    if got != (level, label):
        bad += 1
        print(f"WRONG {a} / {z}: {got}, not {(level, label)}")

own = {"road": "Snow Covered"}
up = [{"own": True, "lv": "snowice", "word": "Severe Driving Conditions", "where": "Rocky Canyon"}]
if b.next_worse(up, own, "snowice") != [("Severe Driving Conditions", ["Rocky Canyon"])]:
    bad += 1
    print("WRONG: severe driving conditions on the road up are worse than snow at the pass")
print(f"{len(CASES) + 1 - bad} of {len(CASES) + 1} right")
sys.exit(bool(bad))
