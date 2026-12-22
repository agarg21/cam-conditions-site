#!/usr/bin/env python3
"""MnDOT 511 winter-driving segments (classic.511mn.org's map answer, OWNER D46): level, verdict order, place words, road order
and the closed headline (no network). Run after touching mn_level(), mn_rank(), mn_where() or mn_segments()."""
import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import build_site as b  # noqa: E402

bad = 0


def check(got, want, what):
    global bad
    if got != want:
        bad += 1
        print(f"WRONG {what}: got {got!r}, want {want!r}")


# MnDOT's own wording, all seen statewide on 2026-12-22, plus the closing words its legend uses
LEVELS = [("Normal driving conditions", "clear"), ("Very light snow on roadway", "snowice"), ("Light snow on roadway", "snowice"),
          ("Light slush on roadway", "snowice"), ("Slush on roadway", "snowice"), ("Light ice on roadway", "snowice"),
          ("Ice on roadway", "snowice"), ("Light compacted snow on roadway", "snowice"),
          ("Some risk of frost on the roadway", "caution"), ("Damp pavement", "caution"),
          ("Damp pavement with slick spots", "caution"), ("Travel not advised", "closed"), ("Road closed", "closed"),
          ("Something new", "unknown")]
for words, lv in LEVELS:
    check(b.mn_level(words), lv, f"level of {words!r}")
check(b.mn_rank("Ice on roadway") < b.mn_rank("Light ice on roadway"), True, "ice before light ice")
check(b.mn_rank("Light snow on roadway"), b.mn_rank("Very light snow on roadway"), "light and very light snow rank alike")

WHERE = [("Between the start of I-94 (near Moorhead) and I-35E (Saint Paul)", "Moorhead to I-35E (Saint Paul)"),
         ("Between I-35E (Saint Paul) and Wisconsin State Line (Lakeland)", "I-35E (Saint Paul) to Wisconsin State Line (Lakeland)"),
         ("Between MN 6; County Road 4 and MN 38", "MN 6; County Road 4 to MN 38"),
         ("On I-94 near Fergus Falls", "On I-94 near Fergus Falls")]
for raw, want in WHERE:
    check(b.mn_where(raw), want, f"place of {raw!r}")


def feat(lon, title, where):
    return {"bbox": [lon - 0.5, 45.0, lon + 0.5, 46.0], "title": title, "tooltip": title, "uri": "event/X",
            "description": f"<div data-test-desc-type='winterDriving'><p> {where}. <span data-test-desc-phrase='1'> x</span>. </p> </div>"}


FEED = {"data": {"mapFeaturesQuery": {"mapFeatures": [
    feat(-93.0, "I-94: Ice on roadway.", "Between I-35E (Saint Paul) and Wisconsin State Line (Lakeland)"),
    feat(-96.5, "I-94: Road closed.", "Between the start of I-94 (near Moorhead) and MN 34 (Barnesville)"),
    feat(-95.5, "I-94: Travel not advised.", "Between MN 34 (Barnesville) and MN 29 (Alexandria)"),
    feat(-94.0, "I-494: Road closed.", "Between I-94 and I-35W"),           # another route: never on the I-94 page
    feat(-95.0, "I-94W: Normal driving conditions.", "Somewhere")]}}}   # a longer name that starts with I-94: not I-94
with tempfile.TemporaryDirectory() as d:
    with open(os.path.join(d, "mn_winter_driving.json"), "w") as f:
        json.dump(FEED, f)
    rows = b.mn_segments(d, {"route": "I-94"})
check([r["kind"] for r in rows], ["Road closed", "Travel not advised", "Ice on roadway"], "I-94 rows west to east")
check(b.closed_label(rows, "I-94"), "I-94 closed, Moorhead to MN 34 (Barnesville)", "closed headline")
check([b.hot_rank(r) for r in rows], [0, 1, 3], "verdict order: closed, no travel, ice")
check(b.closed_label([r for r in rows if r["kind"] != "Road closed"], "I-94"), None, "'Travel not advised' is no closure")
# I-35 (Q42 run 2): south to north by the middle of each box, MnDOT's I-35E and I-35W branches included and named first
def feat2(lat, title, where):
    return dict(feat(-93.0, title, where), bbox=[-93.5, lat - 0.5, -92.5, lat + 0.5])


FEED2 = {"data": {"mapFeaturesQuery": {"mapFeatures": [
    feat2(46.0, "I-35: Light snow on roadway.", "Between I-35W; I-35E (Columbus) and MN 61 (Duluth)"),
    feat2(44.98, "I-35W: Normal driving conditions.", "Between I-35E; I-35 (Burnsville) and I-35E; I-35 (Columbus)"),
    feat2(44.1, "I-35: Road closed.", "Between Iowa State Line (9 miles south of Albert Lea) and I-35E; I-35W (Burnsville)"),
    feat2(44.98, "I-35E: Ice on roadway.", "Between I-35W; I-35 (Burnsville) and I-35; I-35W (Columbus)"),
    feat2(45.0, "I-394: Road closed.", "Somewhere")]}}}
with tempfile.TemporaryDirectory() as d:
    with open(os.path.join(d, "mn_winter_driving.json"), "w") as f:
        json.dump(FEED2, f)
    rows = b.mn_segments(d, {"route": "I-35", "mn_routes": ["I-35", "I-35E", "I-35W"], "order": "south-north"})
    one = b.mn_segments(d, {"route": "I-35", "order": "south-north"})
check([r["where"] for r in rows], ["Iowa State Line (9 miles south of Albert Lea) to I-35E; I-35W (Burnsville)",
                                    "I-35E: I-35W; I-35 (Burnsville) to I-35; I-35W (Columbus)",
                                    "I-35W: I-35E; I-35 (Burnsville) to I-35E; I-35 (Columbus)",
                                    "I-35W; I-35E (Columbus) to MN 61 (Duluth)"], "I-35 rows south to north, branches named")
check(len(one), 2, "without mn_routes only I-35's own segments")
check(b.closed_label(rows, "I-35"), "I-35 closed, Iowa State Line (9 miles south of Albert Lea) to I-35E; I-35W (Burnsville)", "I-35 closed headline")
check(b.road_place("I-35W in Minneapolis at 50th Street"), "Minneapolis at 50th Street", "branch camera as a place")
# Q42 run 3: the Minnesota hub tallies every segment statewide by class and leads with the worst
for words, k in [("Normal driving conditions", "normal"), ("Very light snow on roadway", "light"),
                 ("Wet pavement with icy patches", "light"), ("Light slush on roadway", "light"), ("Snow on roadway", "heavy"),
                 ("Ice on roadway", "heavy"), ("Damp pavement with slick spots", "slick"), ("Some risk of frost on the roadway", "slick"), ("Travel not advised", "notravel"),
                 ("Road closed", "closed"), ("Something new", "unknown")]:
    check(b.mn_class(words), k, f"hub class of {words!r}")


def feat3(lon, title, where, extra=""):
    f = feat(lon, title, where)
    f["description"] = f["description"].replace("</p>", f"<span data-test-desc-phrase='2'> {extra}</span>. </p>") if extra else f["description"]
    return f


FEED3 = {"data": {"mapFeaturesQuery": {"mapFeatures": [
    feat3(-95.0, "US 12: Normal driving conditions.", "Between A and B", "There is fog and visibility is half a mile or less"),
    feat3(-94.0, "MN 7: Light snow on roadway.", "Between C and D", "Snow is currently reported in the area"),
    feat3(-93.0, "I-94: Snow on roadway.", "Between the start of I-94 (near Moorhead) and MN 34 (Barnesville)"),
    feat3(-92.0, "US 2: Damp pavement.", "Between E and F")]}}}
with tempfile.TemporaryDirectory() as d:
    with open(os.path.join(d, "mn_winter_driving.json"), "w") as f:
        json.dump(FEED3, f)
    sw = b.mn_statewide(d)
    with open(os.path.join(d, "mn_winter_driving.json"), "w") as f:
        json.dump(FEED, f)
    sw_closed = b.mn_statewide(d)
check((sw["total"], sw["routes"], sw["cls"]), (4, 4, {"normal": 1, "light": 1, "heavy": 1, "slick": 1}), "hub tally")
check([r["route"] for r in sw["rows"]], ["I-94", "MN 7", "US 2"], "hub rows worst first, normal left out")
check(sw["rows"][0]["where"], "Moorhead to MN 34 (Barnesville)", "hub row place")
check(sw["also"], {"There is fog and visibility is half a mile or less": 1, "Snow is currently reported in the area": 1},
      "MnDOT's other sentences counted")
b.REPORTS = None
from datetime import datetime, timezone  # noqa: E402
now = datetime(2026, 12, 22, 16, 19, tzinfo=timezone.utc)
top, _ = b.mn_statewide_html(sw, "https://511mn.org/", (), now, [("I-94", "/roads/i-94-minnesota/", ("I-94",))])
check("Snow, slush or ice on the road in places" in top, True, "hub verdict for snow on roadway")
check("<dd>Snow on roadway on 1 of 1 segment</dd>" in top, True, "I-94 line in MnDOT's words")
top3, _ = b.mn_statewide_html(sw, "https://511mn.org/", (), now, [("I-90", "/roads/i-90-minnesota/", ("I-90",))])
check("<dd>Not in MnDOT’s winter driving report</dd>" in top3, True, "an interstate missing from the feed is never 'normal'")
check("0 closed for snow or ice" in top and "0 travel not advised" in top, True, "closed and travel-not-advised chips always shown")
top2, _ = b.mn_statewide_html(sw_closed, "https://511mn.org/", (), now, [("I-94", "/roads/i-94-minnesota/", ("I-94",))])
check("Closed roads reported" in top2 and "<dd>Road closed on 1 of 3 segments</dd>" in top2, True, "hub closed verdict")
print(f"{'all' if not bad else bad} {'right' if not bad else 'wrong'}")
sys.exit(bool(bad))
