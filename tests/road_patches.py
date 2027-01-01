#!/usr/bin/env python3
"""A report-list road page whose snow-coloured reports all put snow or ice on only part of the road heads its box and home row
'Snow or ice in places' (`patches_only()` in build_report_corridor()), as the pass pages do (in_places()). Live 2027-01-01: I-90 in
Montana read 'Snow or ice on the road' over 6 MDT sections that were all 'Packed Snow Patches' or 'Icy Patches' (Homestake Pass, on
one of them, said 'Snow or ice in places'). One kind keeps the agency's words; snow on all of the road, a chain rule, harsh words or
Idaho 511's 'Drifting Snow' keep the old headline (no network). Run it after touching patches_only() or build_report_corridor()."""
import os
import re
import sys
from datetime import datetime, timedelta, timezone

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import build_site as b  # noqa: E402

NOW = datetime.now(timezone.utc).replace(microsecond=0)
fails = 0


def check(what, ok):
    global fails
    fails += not ok
    print(("ok  " if ok else "FAIL") + f" {what}")


def seg(i, lv="clear", kind="Dry", chains=""):
    return {"mp": 10.0 * i, "mp2": 10.0 * i + 9, "dir": "", "where": f"Section {i}", "lon": 0.0, "cond": kind, "kind": kind,
            "lv": lv, "updated": NOW - timedelta(minutes=20), "expired": False, "surface": (lv, kind), "chains": chains}


CFG = {"slug": "i-90-test", "source": "idaho-511", "route": "I-90", "short": "I-90", "between": "Idaho line to Wyoming line",
       "tz": "America/Denver", "order": "west-east", "related": [], "cams": []}


def label(segs):
    html, worst, lab = b.build_report_corridor(CFG, segs, [], NOW, (), {"cams": []})
    box = re.search(r'<h2 class="verdict__label">(.*?)</h2>', html)
    return worst, lab, box and box.group(1)


mt = [seg(0, "snowice", "Packed Snow Patches")] + [seg(i, "snowice", "Icy Patches") for i in range(1, 6)] + \
     [seg(i, "caution", "Wet") for i in range(6, 23)] + [seg(i) for i in range(23, 41)]
w, lab, box = label(mt)
check(f"MDT patches of two kinds -> 'Snow or ice in places' ({lab})", w == "snowice" and lab == b.SNOW_IN_PLACES)
check(f"status box says the same ({box})", box == b.SNOW_IN_PLACES)

w, lab, _ = label([seg(0, "snowice", "Icy Patches"), seg(1, "snowice", "Icy Patches"), seg(2, "caution", "Wet")])
check(f"one kind keeps the agency's words ({lab})", lab == "Icy Patches")

w, lab, _ = label([seg(0, "snowice", "Icy Patches"), seg(1, "snowice", "Snow Covered")])
check(f"snow on all of one section: whole road ({lab})", lab == "Snow or ice on the road")

w, lab, _ = label([seg(0, "snowice", "Icy Patches"), seg(1, "snowice", "Slush")])
check(f"slush on one section: whole road ({lab})", lab == "Snow or ice on the road")

w, lab, _ = label([seg(0, "snowice", "Icy Patches"), seg(1, "snowice", "Icy patches; Drifting Snow")])
check(f"Idaho 511 drifting snow: whole road ({lab})", lab == "Snow or ice on the road")

w, lab, _ = label([seg(0, "snowice", "Spots of ice"), seg(1, "snowice", "Icy patches", chains="Chains Required")])
check(f"a chain rule on a worst section: old headline ({lab})", lab == "Snow or ice on the road")

w, lab, _ = label([seg(0, "snowice", "Icy Patches"), seg(1, "snowice", "Packed snow patches, travel not advised")])
check(f"harsh words: old headline ({lab})", lab == "Snow or ice on the road")

w, lab, _ = label([seg(0, "snowice", "Icy Patches"), seg(1, "snowice", "Severe driving conditions")])
check(f"MDT severe driving conditions still heads ({lab})", lab.startswith("Severe driving conditions"))

w, lab, _ = label([seg(0, "caution", "Wet"), seg(1, "caution", "Wet, fog")])
check(f"no snow: level words unchanged ({lab})", lab == b.LEVELS["caution"][1])

check("patches_only: empty list is not patches", not b.patches_only([]))

w, lab, _ = label([seg(0, "snowice", "Icy patches"), dict(seg(1, "snowice", "Spots of ice"), cond="Icy in spots. Chains required")])
check(f"chain words in the report text (WSDOT rows carry no chains field): old headline ({lab})", lab == "Snow or ice on the road")

# the real segment builders, from a made-up run: their kind keeps only the top word, so cond must count too (reviewer 2027-01-01)
import json  # noqa: E402
import tempfile  # noqa: E402

run = tempfile.mkdtemp()


def idaho(rows):
    with open(os.path.join(run, "idaho_winterroads.json"), "w") as f:
        json.dump([{"RoadwayName": "I-90", "LocationDescription": f"P{i} / P{i + 1} from MP {10 * i} to MP {10 * i + 10}",
                    "Overall Status": st, "Special Conditions": sp, "LastUpdated": int(NOW.timestamp()) - 600}
                   for i, (st, sp) in enumerate(rows)], f)
    return b.idaho_segments(run, {"route": "I-90"})


def mdt(codes):
    with open(os.path.join(run, "mdt_road_conditions.json"), "w") as f:
        json.dump({str(i): {"road_condition": c} for i, c in enumerate(codes)}, f)
    return b.mdt_segments(run, {"mdt_sections": [[str(i), "x", "", "", f"Section {i}"] for i in range(len(codes))]})


s = idaho([("Icy Patches", ""), ("Packed Snow Patches", "")])
check(f"Idaho 511 patches of two kinds -> in places ({label(s)[1]})", len(s) == 2 and label(s)[1] == b.SNOW_IN_PLACES)
s = idaho([("Icy Patches", "Travel Not Advised"), ("Packed Snow Patches", "")])
check(f"Idaho 511 'Travel Not Advised' beside patches: not in places ({label(s)[1]})", len(s) == 2 and label(s)[1] != b.SNOW_IN_PLACES)
s = idaho([("Icy Patches", ""), ("Packed Snow Patches", "Drifting Snow")])
check(f"Idaho 511 'Drifting Snow' beside patches: not in places ({label(s)[1]})", len(s) == 2 and label(s)[1] != b.SNOW_IN_PLACES)
s = mdt(["icy_patches", "packed_snow_patches", "wet", "dry"])
check(f"MDT icy + packed snow patches -> in places ({label(s)[1]})", len(s) == 4 and label(s)[1] == b.SNOW_IN_PLACES)
s = mdt(["icy_patches,slush", "packed_snow_patches"])
check(f"MDT slush beside icy patches on one section: whole road ({label(s)[1]})", len(s) == 2 and label(s)[1] != b.SNOW_IN_PLACES)

print(f"{fails} failed" if fails else "all right")
sys.exit(1 if fails else 0)
