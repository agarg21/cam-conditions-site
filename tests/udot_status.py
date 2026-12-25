#!/usr/bin/env python3
"""UDOT's road report on a Utah pass (udot_status, OWNER D54): both directions in one line, 'None' as no restriction, a
sensor reading only while fresh and never coloured, 'No Report' as no report (no network). Run after touching udot_status(),
udot_said(), udot_rwis() or UDOT_NONE in scripts/build_site.py."""
import json
import os
import sys
import tempfile
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import build_site as b  # noqa: E402

NOW = datetime(2026, 12, 25, 14, 20, tzinfo=timezone.utc)
T = int((NOW - timedelta(hours=1)).timestamp())
P = {"slug": "little-cottonwood-canyon", "state": "UT", "tz": "America/Denver", "udot_rwis": "98",
     "udot_road": {"segs": ["670", "657"], "search": "SR-210 (White Pine to Alta)"}}


def seg(i, way, road="Dry", weather="Fair", restr="None"):
    return {"Id": i, "RoadwayName": f"SR-210 (White Pine to Alta) ({way})", "RoadCondition": road,
            "WeatherCondition": weather, "Restriction": restr, "LastUpdated": T, "SourceId": str(i)}


def rwis(age_min, surface="Dry"):
    return [{"MountainPassId": 98, "StationName": "SR-210 @ White Pine", "SurfaceStatus": surface, "SurfaceTemp": 24.1,
             "AirTemperature": 29.64, "LastUpdated": int((NOW - timedelta(minutes=age_min)).timestamp())}]


def status(rows, passes=None):
    with tempfile.TemporaryDirectory() as d:
        json.dump(rows, open(os.path.join(d, "udot_roadconditions.json"), "w"))
        json.dump(passes or [], open(os.path.join(d, "udot_mountainpasses.json"), "w"))
        return b.udot_status(d, P, NOW)


bad = 0


def check(name, got, want):
    global bad
    if got != want:
        bad += 1
        print(f"WRONG {name}: {got!r}, not {want!r}")


st = status([seg(670, "EB"), seg(657, "WB")], rwis(10))
check("dry both ways", (st["road"], st["weather"], b.classify(st)), ("Dry", "Fair", "clear"))
check("no restriction", st["restrictions"][0], ("Restrictions", "None"))
check("chains answer", next(a for q, a, _ in b.answers(st, "clear", "UT")[0] if q == "Chains?"), "None reported")
check("sensor row", st["restrictions"][1][0], "UDOT road sensor")
check("sensor words", st["restrictions"][1][1].split(" at ")[0], "road surface \u201cDry\u201d, road 24\u00b0F, air 30\u00b0F")
check("updated", st["updated"], datetime.fromtimestamp(T, timezone.utc))
check("link", st["link"], "https://www.udottraffic.utah.gov/roadconditions?search=SR-210%20%28White%20Pine%20to%20Alta%29")

st = status([seg(670, "EB"), seg(657, "WB")], rwis(200, "Ice Warning"))
check("old sensor left out", [k for k, _ in st["restrictions"]], ["Restrictions"])
st = status([seg(670, "EB", surface := "Dry"), seg(657, "WB", "Snowy", "Snowing", "Chains Required")], rwis(5, "Ice Warning"))
check("split directions", st["road"], "Dry (eastbound); Snowy (westbound)")
check("split level", b.classify(st), "snowice")
check("restriction one way", st["restrictions"][0], ("Chains and tires", "Chains Required (westbound)"))
check("sensor never colours", b.classify(dict(st, road="Dry", restrictions=[st["restrictions"][1]])), "clear")
st = status([seg(670, "EB", "Wet"), seg(657, "WB", "Wet")])
check("wet caution", (st["road"], b.classify(st)), ("Wet", "caution"))
check("no report", status([seg(670, "EB", "No Report"), seg(657, "WB", "")]), None)
check("other segments only", status([dict(seg(1, "EB"), Id=1)]), None)
check("stamp 6 h old = no current report (UDOT's 08:09Z holiday batch)", status([dict(seg(670, "EB"), LastUpdated=T - 5 * 3600), seg(657, "WB")]), None)
check("open answer names the missing closure list", next(a for q, a, _ in b.answers(status([seg(670, "EB"), seg(657, "WB")]), "clear", "UT")[0] if q == "Open?"), "No closure in its report")
check("odd sensor row keeps the report", status([seg(670, "EB"), seg(657, "WB")], [dict(rwis(5)[0], LastUpdated=10 ** 20)])["road"], "Dry")
check("missing feed", b.udot_status(tempfile.gettempdir() + "/no-such-run", P, NOW), None)

print(f"udot_status: {'all right' if not bad else f'{bad} wrong'}")
sys.exit(1 if bad else 0)
