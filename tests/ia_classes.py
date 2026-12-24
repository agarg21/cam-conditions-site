#!/usr/bin/env python3
"""Iowa hub classes from Iowa DOT's winter-driving titles (no network). On 2026-12-24 00:0xZ, in the blizzard, Iowa DOT titled
36 segments 'US 30: Travel is not advised.' (purple #660099; legend 'Travel Not Advised'). IA_CLASSES looked for 'travel not
advised' only, so the hub's tally said '0 travel not advised' (green) and '36 without wording we can place', and the 36 red
rows were listed after 204 'partially covered' ones. Run after touching IA_CLASSES, ia_class(), ia_statewide() or
ia_statewide_html()."""
import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import build_site as b  # noqa: E402

bad = 0


def check(name, got, want):
    global bad
    if got != want:
        bad += 1
        print(f"WRONG {name}: {got!r}, not {want!r}")


def feat(route, title, phrase, where, x):
    desc = (f"<div data-test-desc-type='winterDriving' data-test-desc-segments='{route} -- A to B'><p> {where}. "
            f"<span data-test-desc-phrase='41-17'> {phrase}</span>. </p> <p data-test-desc-ndfd><i>Forecast Weather "
            f"(next 6 hours):</i> Mostly cloudy. Wind gusts of up to 7 mph are expected. </p> </div>")
    return {"bbox": [x, 41.9, x + 0.2, 42.0], "tooltip": f"{route}: {title}", "uri": f"winterDriving/{route}/{x}",
            "title": f"{route}: {title}", "description": desc, "priority": 1, "color": "#000000"}


# Iowa DOT's own titles and sentences as sent 2026-12-24 (places made up)
F = [feat("US 30", "Travel is not advised.", "Travel is not advised", "Between Exit 146 (Ames) and County Road S52", -93.6),
     feat("I-80", "Travel is not advised.", "Travel is not advised", "Between Exit 1 and Exit 2", -95.0),
     feat("I-35", "Route impassable.", "The route is impassable", "Between Exit 111 and Exit 128", -93.6),
     feat("US 20", "Roadway is partially covered with snow.", "The roadway is partially covered with snow",
          "Between IA 14 and US 63", -92.9),
     feat("US 65", "Roadway is completely covered with snow.", "The roadway is completely covered with snow",
          "Between US 18 and IA 122", -93.2),
     feat("IA 92", "Seasonal roadway conditions.", "Seasonal roadway conditions", "Between US 69 and IA 14", -93.4)]

for title in ("Travel is not advised.", "Travel Not Advised", "travel not advised"):
    check(f"ia_class {title!r}", b.ia_class(title), "notravel")
check("ia_class impassable", b.ia_class("Route impassable."), "closed")
check("ia_class seasonal", b.ia_class("Seasonal roadway conditions."), "normal")

with tempfile.TemporaryDirectory() as d:
    with open(os.path.join(d, "iowa_winter_driving.json"), "w") as f:
        json.dump({"data": {"mapFeaturesQuery": {"mapFeatures": F}}}, f)
    sw = b.ia_statewide(d)
    check("classes", sw["cls"], {"notravel": 2, "closed": 1, "partial": 1, "covered": 1, "normal": 1})
    check("row order", [(r["route"], r["cls"]) for r in sw["rows"]],
          [("I-35", "closed"), ("I-80", "notravel"), ("US 30", "notravel"), ("US 65", "covered"), ("US 20", "partial")])
    check("row levels", [r["lv"] for r in sw["rows"]], ["closed", "closed", "closed", "snowice", "snowice"])
    top, _ = b.ia_statewide_html(sw, "https://511ia.org/")
    check("tally travel not advised", '<li class="is-closed"><span class="status-mark">2 travel not advised</span>' in top, True)
    check("no unplaced chip", "without wording we can place" in top, False)
    check("verdict names it", "travel not advised on 2 of 6 segments" in top, True)
    check("I-80 line", "<dt>I-80</dt><dd>travel not advised on 1 segment</dd>" in top, True)

    F2 = [x for x in F if "not advised" not in x["title"] and "impassable" not in x["title"]] + F[:2]
    with open(os.path.join(d, "iowa_winter_driving.json"), "w") as f:
        json.dump({"data": {"mapFeaturesQuery": {"mapFeatures": F2}}}, f)
    top, _ = b.ia_statewide_html(b.ia_statewide(d), "https://511ia.org/")
    check("headline without impassable", "Travel not advised on some roads" in top, True)

print(f"ia_classes: {'all right' if not bad else f'{bad} wrong'}")
sys.exit(1 if bad else 0)
