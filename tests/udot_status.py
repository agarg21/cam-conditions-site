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

# Reviewer P3s 2026-12-25: our direction words outside UDOT's quotes, a one-way rule says which way, 'None' attributed
st = status([seg(670, "EB"), seg(657, "WB", "Snowy", "Snowing", "Chains Required")])
rows = {q: (a, d) for q, a, d in b.answers(st, b.classify(st), "UT")[0]}
check("one-way chains answer", rows["Chains?"][0], "Required, westbound only")
check("one-way chains detail", rows["Chains?"][1], "UDOT: Restriction eastbound \u201cNone\u201d; westbound \u201cChains Required\u201d")
check("split road detail", rows["Snow on the road?"][1], "UDOT: eastbound \u201cDry\u201d; westbound \u201cSnowy\u201d")
check("one-way rule keeps its history key", b.chain_key(rows["Chains?"][0]), "Required")
check("one-way rule keeps its rank", b.chain_rank("Advised, westbound only"), b.chain_rank("Advised"))
st = status([seg(670, "EB", "Snowy", restr="Chains Required"), seg(657, "WB", "Snowy", restr="Chains Required")])
rows = {q: (a, d) for q, a, d in b.answers(st, b.classify(st), "UT")[0]}
check("both-way chains", rows["Chains?"], ("Required", "UDOT: Restriction \u201cChains Required\u201d"))
st = status([seg(670, "EB"), seg(657, "WB")])
check("none attributed", next(d for q, a, d in b.answers(st, "clear", "UT")[0] if q == "Chains?"), "UDOT: Restriction \u201cNone\u201d")
st = status([seg(670, "EB", restr=""), seg(657, "WB", restr="")])
check("blank restriction says nothing", next((a, d) for q, a, d in b.answers(st, "clear", "UT")[0] if q == "Chains?"),
      ("Not reported", "UDOT's report doesn't list chain rules here."))
for other in ("", "No Report"):  # reviewer P2: UDOT said nothing about the other way, so no "only"
    st = status([seg(670, "EB", restr=other), seg(657, "WB", "Snowy", "Snowing", "Chains Required")])
    check(f"other way {other!r} is not 'only'", next(a for q, a, _ in b.answers(st, b.classify(st), "UT")[0] if q == "Chains?"), "Required")
b.REPORTS = __import__("types").SimpleNamespace(fetched=NOW, run_dir=None)
check("hub row time", b.udot_time_tag(P, status([seg(670, "EB"), seg(657, "WB")])), '<span class="pass-row__road">UDOT report 6:20 AM MST</span>')
check("hub intro names the way", b.chain_line([(dict(P, name="Parleys Canyon"), status([seg(670, "EB"), seg(657, "WB", "Snowy", "Snowing", "Chains Required")]), "snowice")]),
      '<p class="board-intro__chains">Chain or traction-tire rules or advice at 1 pass; chains required at Parleys Canyon (westbound only).</p>')
check("no hub time off Utah", b.udot_time_tag(dict(P, state="ID"), status([seg(670, "EB"), seg(657, "WB")])), "")

# Reviewer P3 2026-12-25 (fixed 2026-12-27): a one-way closure kept our direction words inside UDOT's quotes in 'Is it open?' and
# 'Last report' ('UDOT: \u201cClosed (eastbound); Dry (westbound)\u201d') and the headline said 'Closed' for both ways
st = status([seg(670, "EB", "Closed"), seg(657, "WB")])
rows = {q: (a, d) for q, a, d in b.answers(st, b.classify(st), "UT")[0]}
check("one-way closure label", (b.classify(st), st["label"]), ("closed", "Closed eastbound"))
check("one-way closure open answer", rows["Open?"], ("Closed eastbound", "UDOT: eastbound \u201cClosed\u201d; westbound \u201cDry\u201d"))
found = {"dot": "UDOT", "rows": [], "t": NOW, "road": "SR-210", "tz": "America/Denver"}
check("one-way closure with UDOT's event list", b.answers(dict(st, alerts=found), "closed", "UT")[0][0][1:],
      ("Closed eastbound", "UDOT: eastbound \u201cClosed\u201d; westbound \u201cDry\u201d"))
st = status([seg(670, "EB", "Closed"), seg(657, "WB", "No Report")])
check("closed one way, other way unreported: no direction claimed", (st["label"], b.answers(st, "closed", "UT")[0][0][1:]),
      (None, ("Closed", "UDOT: eastbound \u201cClosed\u201d")))
st = status([seg(670, "EB", "Closed"), seg(657, "WB", "Closed")])
check("closed both ways", (st["label"], b.answers(st, "closed", "UT")[0][0][1:]), (None, ("Closed", "UDOT: \u201cClosed\u201d")))
row = {"lv": "closed", "lb": "Closed eastbound", "road": "Closed (eastbound); Dry (westbound)", "cx": "None reported",
       "rq": "eastbound \u201cClosed\u201d; westbound \u201cDry\u201d"}
check("last report keeps UDOT's quotes", b.last_report_words(row), "eastbound \u201cClosed\u201d; westbound \u201cDry\u201d")
check("last report of an older row (no rq)", b.last_report_words(dict(row, rq=None)), "\u201cClosed (eastbound); Dry (westbound)\u201d")
st = status([seg(670, "EB", "Closed"), seg(657, "WB", "Standing Water")])
check("one-way closure: board keeps UDOT's words for the open way (water not re-quoted)", b.water_tag(st, None), "")
P["udot_road"]["segs"].append("1")
check("same-direction closed segments named once", status([seg(670, "EB", "Closed"), seg(657, "EB", "Closed"), seg(1, "WB")])["label"],
      "Closed eastbound")
P["udot_road"]["segs"].remove("1")

# Reviewer P3s 2026-12-25 (fixed 2026-12-27): the hub's 'traction tires required at' list dropped the direction; a two-way board
# row read 'Chains and tires: UDOT: Restriction \u201c...\u201d'; two segments one way repeated their words
tt = status([seg(670, "EB"), seg(657, "WB", "Snowy", "Snowing", "Traction Tires Required")])
check("one-way traction answer", next(a for q, a, _ in b.answers(tt, b.classify(tt), "UT")[0] if q == "Chains?"), "Traction tires required, westbound only")
check("hub tires list names the way", b.chain_line([(dict(P, name="Parleys Canyon"), tt, b.classify(tt))]),
      '<p class="board-intro__chains">Chain or traction-tire rules or advice at 1 pass; traction tires required at Parleys Canyon (westbound only).</p>')
both = status([seg(670, "EB", "Snowy", restr="Chains Required"), seg(657, "WB", "Snowy", restr="Chains Required")])
check("two-way board row: UDOT's words, no field name", b.chain_tag(both, b.classify(both), "UT"),
      '<span class="pass-row__chains">Chains and tires: \u201cChains Required\u201d</span>')
check("two-way detail keeps the attribution", next(d for q, a, d in b.answers(both, b.classify(both), "UT")[0] if q == "Chains?"),
      "UDOT: Restriction \u201cChains Required\u201d")
mixed = status([seg(670, "EB", "Snowy", restr="Chains Required"), seg(657, "WB", "Snowy", restr="Traction Tires Required")])
check("two different rules: both ways on the row", b.chain_tag(mixed, b.classify(mixed), "UT"),
      '<span class="pass-row__chains">Chains and tires: eastbound \u201cChains Required\u201d; westbound \u201cTraction Tires Required\u201d</span>')
check("one-way board row unchanged", b.chain_tag(st := status([seg(670, "EB"), seg(657, "WB", "Snowy", "Snowing", "Chains Required")]), b.classify(st), "UT"),
      '<span class="pass-row__chains">Chains and tires: chains required, westbound only</span>')
nr = status([seg(670, "EB", "Snowy", restr="Chains Required"), seg(657, "WB", "Snowy", restr="No Report")])
check("other way unreported: row keeps UDOT's 'No Report', no 'only'", b.chain_tag(nr, b.classify(nr), "UT"),
      '<span class="pass-row__chains">Chains and tires: eastbound \u201cChains Required\u201d; westbound \u201cNo Report\u201d</span>')
P["udot_road"]["segs"].append("1")
two = status([seg(670, "EB", "Snowy", restr="Chains Required"), seg(1, "EB", "Snowy", restr="Chains Required"), seg(657, "WB")])
check("two segments one way: road named once", (two["road"], two["udot_q"]["road"]),
      ("Snowy (eastbound); Dry (westbound)", "eastbound \u201cSnowy\u201d; westbound \u201cDry\u201d"))
check("two segments one way: rule named once", two["udot_q"]["chains"],
      "UDOT: Restriction eastbound \u201cChains Required\u201d; westbound \u201cNone\u201d")
P["udot_road"]["segs"].remove("1")
check("other states unchanged", b.answers({"road": "Closed", "restrictions": []}, "closed", "MT")[0][0][1:], ("Closed", "MDT: \u201cClosed\u201d"))

print(f"udot_status: {'all right' if not bad else f'{bad} wrong'}")
sys.exit(1 if bad else 0)
