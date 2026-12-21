#!/usr/bin/env python3
"""Colour and headline for the agencies' road words (no network). Words we don't know must never be green. Run after touching classify()."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import build_site as b  # noqa: E402

N = None  # no headline of its own: the level's words, or the chain rule's
CASES = [  # road words, chain rule, level, the agency's words as the headline. The first block is real wording, the second made up.
    ("Bare and wet", "", "caution", N), ("Bare and wet with ice in places.", "", "snowice", N), ("Dry", "", "clear", N), ("Wet", "", "caution", N),
    ("Bare Pavement", "", "clear", N), ("Bare Pavement", "Carry Chains or Traction Tires", "caution", N), ("Spots of Ice", "", "snowice", N),
    ("Black Ice", "", "snowice", N), ("Standing Water / Flooding", "", "caution", N), ("Snow Pack Breaking Up", "", "snowice", N),
    ("No Report", "", "unknown", N), ("No Report", "Carry Chains or Traction Tires", "caution", N), ("Slush", "", "snowice", N),
    ("Frost and ice in places. ", "", "snowice", N), ("The road is bare and dry.", "", "clear", N), ("Roadway is bare and wet", "", "caution", N),
    ("Reports have ended for this season. Traditionally weather and road conditions are reported from November 1 to April 1.", "", "unknown", N),
    ("Icy Patches", "", "snowice", N), ("Packed Snow Patches", "", "snowice", N),

    ("Impassable", "", "snowice", "Impassable"), ("Travel not advised", "", "snowice", "Travel not advised"), ("Clear", "", "clear", N),
    ("Travel is not advised.", "", "snowice", "Travel is not advised"), ("Hazardous driving", "", "snowice", "Hazardous driving"),
    ("Blowing Dust", "", "caution", "Blowing Dust"), ("Debris on Roadway", "", "caution", "Debris on Roadway"), ("Unknown", "", "unknown", N),
    ("Fully Covered", "", "caution", "Fully Covered"), ("Conditions unknown", "", "unknown", N), ("No restrictions", "", "unknown", N),
    ("Good", "Vehicles carrying hazardous materials prohibited", "clear", N), ("Freezing rain", "", "caution", N),
    ("Debris on Roadway", "Carry Chains or Traction Tires", "caution", "Debris on Roadway"),
    ("Debris on Roadway", "Chains Required", "snowice", N), ("Impassable", "Chains Required", "snowice", "Impassable"),
    ("Mud, rock and branches on both lanes near the summit, drive with care", "", "caution", "Take care: read the report"),
]
bad = 0
for road, rule, level, label in CASES:
    st = {"road": road, "restrictions": [("Chains and tires", rule)] if rule else []}
    got = b.classify(st), b.odd_label(st, b.classify(st))
    if got != (level, label):
        bad += 1
        print(f"WRONG {road!r} {rule!r}: {got}, not {(level, label)}")
ENDS = [("The road is bare and wet/", "The road is bare and wet"), ("The road is bare and wet, ", "The road is bare and wet"),  # real, I-90 2026-12-20
        ("The road is snow covered. ", "The road is snow covered."), ("Wet, snow in places", "Wet, snow in places"), ("", "")]
for text, want in ENDS:
    if b.end_marks(text) != want:
        bad += 1
        print(f"WRONG {text!r}: {b.end_marks(text)!r}")
SPREAD = [  # real words first: "in places" belongs to its own sentence
    ("Compact snow and ice. Snow drifts in places", "Yes"), ("Compact snow and ice.", "Yes"), ("The roads are snow covered, compact snow and ice in places.", "Yes"),
    ("Some snow in places", "In places"), ("Bare and wet with ice in places.", "In places"), ("Frost and ice in places. ", "In places"), ("Spots of Ice", "In places"),
    ("Spots of Ice (northbound); Bare Pavement (southbound)", "In places"), ("Packed Snow Patches", "In places"), ("Icy Patches", "In places"), ("Bare and wet", ""),
    ("Packed Snow (northbound); Spots of Ice (southbound)", "Yes"), ("Compact snow, ice and slush in places", "In places"), ("Wet. Snow drifts in places. No ice", "In places"),
    ("No snow or ice", ""), ("Wet, snow in places", "In places"), ("", ""), (None, "")]
for text, want in SPREAD:
    if b.snow_spread(text) != want:
        bad += 1
        print(f"WRONG spread of {text!r}: {b.snow_spread(text)!r}, not {want!r}")
n = len(CASES) + len(ENDS) + len(SPREAD)
print(f"{n - bad} of {n} right")
sys.exit(bool(bad))
