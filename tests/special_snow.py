#!/usr/bin/env python3
"""Idaho 511's special conditions that name snow: the answer, the board row and the colour say the same (no network).
Run after touching special_snow(), answers(), classify() or report_words()."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import build_site as b  # noqa: E402

CASES = [  # surface, special conditions, level, answer, board row, special conditions still listed below. Real wording first (2026-12-21).
    ("Wet", "Drifting Snow", "snowice", "Drifting snow", "Wet; Drifting Snow", []),
    ("Slush", "Drifting Snow", "snowice", "Yes", "Slush; Drifting Snow", []),
    ("Packed Snow Patches", "Drifting Snow", "snowice", "In places", "Packed Snow Patches; Drifting Snow", []),
    ("Snow Covered", "Drifting Snow, Reduced Visibility", "snowice", "Yes", "Snow Covered; Drifting Snow", ["Drifting Snow, Reduced Visibility"]),
    ("Dry", "Animals on Roadway, Rock Fall", "clear", "None reported", "Dry", ["Animals on Roadway, Rock Fall"]),
    ("Wet", "Animals on Roadway", "caution", "None reported", "Wet", ["Animals on Roadway"]),
    ("Wet", "", "caution", "None reported", "Wet", []),
    ("Wet", "Animals on Roadway, Snow Chains Recommended", "caution", "None reported", "Wet", ["Animals on Roadway"]),
    ("Dry", "Blowing Snow", "snowice", "Blowing snow", "Dry; Blowing Snow", []),  # made up from here
    ("Dry", "Blowing Snow, Black Ice", "snowice", "Blowing snow, black ice", "Dry; Blowing Snow; Black Ice", []),
    ("Wet", "No Snow", "caution", "None reported", "Wet", ["No Snow"]),
]
bad = 0
for road, special, level, ans, row, below in CASES:
    st = {"road": road, "restrictions": [("Special conditions", t) for t in b.split_special(special)]}
    rows, other = b.answers(st, b.classify(st), "ID")
    got = b.classify(st), next(a for q, a, _ in rows if q == "Snow on the road?"), b.report_words(st), [t for _, t in other]
    if got != (level, ans, row, below):
        bad += 1
        print(f"WRONG {road!r} + {special!r}: {got}, not {(level, ans, row, below)}")
    quote = next(d for q, _, d in rows if q == "Snow on the road?")
    if any(t not in quote for t in b.special_snow(st)) or road not in quote:
        bad += 1
        print(f"WRONG quote {quote!r}")
nxt = [{"dot": "Idaho 511", "lv": "snowice", "surface": "Slush", "word": "Slush"}]
st = {"road": "Wet", "restrictions": [("Special conditions", "Drifting Snow")]}
up = next((a, d) for q, a, d in b.next_answers(nxt, b.answers(st, "snowice", "ID")[0]) if q == "Snow on the road?")
if up[0] != "Drifting snow" or "\u201cSlush\u201d on the road up" not in up[1]:
    bad += 1
    print("WRONG road up", up)
print(f"{len(CASES) + 1 - bad} of {len(CASES) + 1} right")
sys.exit(bool(bad))
