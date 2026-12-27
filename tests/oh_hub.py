#!/usr/bin/env python3
"""The Ohio hub's road sensors by route (persona usefulness 3, Ohio build 1b; no network): the worst-first list stays on top,
then one fold per interstate in route-number order (I-70 before I-270), then US and state routes in one fold each; every
current site is in exactly one fold, counts in our words, a built Ohio road page linked from its fold, and the road pages
keep their own list. Run after touching ohio_hub_html(), ohio_by_route() or oh_ohgo.route_key()."""
import os
import re
import sys
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
import build_site as b  # noqa: E402
import oh_ohgo as o  # noqa: E402

bad = 0


def check(cond, what):
    global bad
    if not cond:
        bad += 1
        print("WRONG", what)


NOW = datetime(2026, 12, 27, 14, 20, tzinfo=timezone.utc)  # 9:20 EST
T = "2026-12-27T09:05:00"
SITES = [("IR70", "IR70 @ US40", "FRA", "Dry"), ("IR70", "IR70 @ SR29", "MAD", "Wet"), ("IR270", "IR270 @ Cemetery Rd", "FRA", "Wet"),
         ("IR71", "IR71 @ CR40", "MED", "Dry"), ("IR77", "IR77 @ SR82", "CUY", "Dry"), ("SR32", "SR32 @ SR160", "VIN", "Snow Watch"),
         ("US6", "US6 @ Maumee River", "HEN", "Snow Watch"), ("SR2", "SR2 @ Huron River", "ERI", "Trace Wet"),
         ("SR13", "SR13 @ Sheridan Rd", "PER", "Dry"), ("US127", "US127 @ SR744", "PRE", "Chemically Wet"),
         ("IR76", "- IR76 WB @ IR77 Ramp", "SUM", "Dry"), ("IR480", "IR480 @ Old Mill Rd.", "SUM", "Dry"),
         ("IR77", "IR77 @ I-480", "CUY", "Dry"), ("IR275", "IR275 @ US50", "HAM", "Wet")]
WX = {"sites": [{"id": str(i), "location": f"D01 X {c} {r} 1.00 - {w}", "surface": [{"name": "A", "status": s, "t": T}]}
                for i, (r, w, c, s) in enumerate(SITES)]}
sw = o.statewide(WX, {"lastUpdated": "x", "incidents": []}, NOW)
pages = {"I-70": "/roads/i-70-ohio/", "I-71": "/roads/i-71-ohio/"}
html, label, lv = b.ohio_hub_html(sw, NOW, road_pages=pages)

check("Road sensors, worst first" in html and html.index("Road sensors, worst first") < html.index("Road sensors by route"),
      "worst-first list leads, by-route below")
folds = re.findall(r'<details class="segments-more" id="([^"]+)"><summary>([^<]+)</summary>(.*?)</details>', html, re.S)
ids = [f[0] for f in folds]
check(ids == ["i-70", "i-71", "i-76", "i-77", "i-270", "i-275", "i-480", "us-routes", "state-routes"], f"fold order {ids}")
summ = dict((f[0], f[1]) for f in folds)
check(summ["i-70"] == "I-70: 2 sensor sites: 1 wet, 1 dry", f"I-70 summary {summ['i-70']!r}")
check(summ["i-77"] == "I-77: 2 sensor sites, all read dry", f"I-77 summary {summ['i-77']!r}")
check(summ["i-76"] == "I-76: 1 sensor site, reads dry", f"one-site summary {summ['i-76']!r}")
check(summ["i-275"] == "I-275: 1 sensor site, reads wet", f"one wet site {summ['i-275']!r}")
check(summ["us-routes"] == "US routes: 2 sensor sites: 1 ice or snow watch, 1 wet", f"US summary {summ['us-routes']!r}")
check(summ["state-routes"] == "State routes: 3 sensor sites: 1 ice or snow watch, 1 wet, 1 dry", f"SR summary {summ['state-routes']!r}")
rows = sum(f[2].count('<li class=') for f in folds)
check(rows == len(SITES), f"every site once in the folds: {rows} of {len(SITES)}")
us = dict((f[0], f[2]) for f in folds)["us-routes"]
check(us.index("US-6 at") < us.index("US-127 at"), "US routes by number (US-6 before US-127)")
sr = dict((f[0], f[2]) for f in folds)["state-routes"]
check(sr.index("SR-2 at") < sr.index("SR-13 at") < sr.index("SR-32 at"), "state routes by number")
i70 = dict((f[0], f[2]) for f in folds)["i-70"]
check(i70.index("Wet") < i70.index("Dry"), "worst first inside a route")
check('href="/roads/i-70-ohio/"' in i70 and 'href="/roads/i-71-ohio/"' in dict((f[0], f[2]) for f in folds)["i-71"],
      "a built road page linked from its fold")
check("/roads/" not in dict((f[0], f[2]) for f in folds)["i-270"], "no link where we have no road page")
check("- I-76" not in html and "I-76 WB at I-77 Ramp" in html, "ODOT's second dash dropped")
check(html.count('id="by-route"') == 1, "one by-route heading")
check("more sites that" not in html, "8 or fewer not-dry sites: no 'more' line")

# review P3: more than 8 not-dry sites -> the rest are named as in the folds
WX9 = {"sites": [{"id": f"w{i}", "location": f"D01 X FRA SR{i + 100} 1.00 - SR{i + 100} @ X", "surface": [{"name": "A", "status": "Wet", "t": T}]}
                 for i in range(10)]}
h9, _, _ = b.ohio_hub_html(o.statewide(WX9, None, NOW), NOW)
check("2 more sites that are not dry: in the route folds below." in h9, "the 9th and 10th not-dry sites pointed to")
# review P3: natural order inside a fold ('CR9' before 'CR40')
WXN = {"sites": [{"id": str(i), "location": f"D01 X MED IR71 1.00 - IR71 @ {w}", "surface": [{"name": "A", "status": "Dry", "t": T}]}
                 for i, w in enumerate(("CR40", "CR9", "CR1"))]}
hn, _, _ = b.ohio_hub_html(o.statewide(WXN, None, NOW), NOW)
check(hn.index("I-71 at CR1,") < hn.index("I-71 at CR9,") < hn.index("I-71 at CR40,"), "natural order of places")

# all dry: the note, then the folds
dry = o.statewide({"sites": [s for s in WX["sites"] if s["surface"][0]["status"] == "Dry"]}, None, NOW)
h2, _, _ = b.ohio_hub_html(dry, NOW)
check("Every ODOT sensor reporting now reads dry (7 sites)." in h2 and "Road sensors by route" in h2, "all-dry hub keeps the folds")
check("/roads/" not in h2.split("Road sensors by route")[1], "no road_pages given: no links")

# a road page keeps its own list (no by-route folds)
r70 = o.statewide(WX, {"lastUpdated": "x", "incidents": []}, NOW, route="I-70")
h3, _, _ = b.ohio_hub_html(r70, NOW, road="I-70")
check("Road sensors by route" not in h3 and "Road sensors on I-70, worst first" in h3, "road page unchanged")

# nothing loaded: no folds
h4, _, _ = b.ohio_hub_html(o.nothing(), NOW)
check("by-route" not in h4, "no sensor data: no by-route section")

print(f"oh_hub: {bad} wrong" if bad else "oh_hub: all right")
sys.exit(1 if bad else 0)
