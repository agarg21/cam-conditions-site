#!/usr/bin/env python3
"""MnDOT's closures and crashes on the Minnesota road pages (mn_events.py, Q42 rest): which close the road, the place in MnDOT's
words, branches, planned work, later starts, private sentences, and the headline (no network). Texts are MnDOT's own, seen
statewide on 2026-12-23 (the first: I-35 closed southbound to Iowa in a blizzard while every winter-driving segment said
'Normal driving conditions'). Run after touching scripts/mn_events.py or build_site.mn_road_rows()."""
import os
import sys
from datetime import datetime, timezone

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import mn_events  # noqa: E402
import wa_alerts  # noqa: E402

bad = 0


def check(got, want, what):
    global bad
    if got != want:
        bad += 1
        print(f"WRONG {what}: got {got!r}, want {want!r}")


NOW = datetime(2026, 12, 23, 6, 30, tzinfo=timezone.utc)
MS = int(NOW.timestamp() * 1000)


def raw(title, desc, lon=-93.3, lat=44.0, updated=MS - 3600_000, begin=MS - 3600_000):
    return {"bbox": [lon - 0.02, lat - 0.08, lon + 0.02, lat + 0.08], "tooltip": title, "uri": "event/CARSx-1", "title": title,
            "description": f"<div data-test-desc-type='roadReports' data-test-desc-segments=''><p> {desc} </p> </div>",
            "lastUpdated": {"timestamp": updated}, "beginTime": {"timestamp": begin}}


FEED = {"data": {"mapFeaturesQuery": {"error": None, "mapFeatures": [
    raw("I-35 southbound: Road closed.", "Between Exit 11 and Iowa State Line (Albert Lea). The road is closed. </p> <p><i>Comment:</i> "
        "I-35 south from exit 11 cr 46 to Iowa line closed for weather and blizzard conditions. I-35 from Minnesota to Ames Iowa also closed.",
        lat=43.58),
    raw("I-35W southbound: Exit ramp closed.", "At Exit 9A ramp to I-494 E. The exit ramp is closed. Until today at about 5:00AM CST.", lat=44.86),
    raw("I-94 eastbound: Crash.", "Between Exit 249 and Exit 250: Radio Drive (Woodbury). Look out for a crash.", lon=-92.95, lat=44.95),
    raw("MN 243 in both directions: Road closed.", "Between MN 95 and Wisconsin State Line. The road is closed because of construction work. "
        "The bridge is closed. <strong>Please follow the Minnesota DOT-recommended detour around the closure. See map for detour(s)</strong>."),
    raw("I-90 in both directions: Road closed.", "Between Exit 1 and Exit 5 (Beaver Creek). The road is closed because of construction work.",
        lon=-96.3, lat=43.6),
    raw("I-90 westbound: Road closed.", "Between Exit 119 and Exit 134 (Albert Lea). The road is closed. Comment: Call John Smith at 507-555-0100 "
        "for details. Closed for blizzard.", lon=-93.2, lat=43.65, begin=MS + 7200_000),
    raw("I-94 westbound: Road closed.", "Between I-35E (St. Paul) and Snelling Avenue (St. Paul). The road is closed.", lon=-93.1, lat=44.95),
    raw("County Road 9 (Quaker Ave) in both directions: Road closed.", "Between MN 282 and Valley View Drive (Jordan). The road is closed."),
    {"bbox": [-93.3, 44.86, -93.29, 44.87], "tooltip": "Show two events", "uri": "cluster/-93299514486129"},
]}}}

data = mn_events.slim(FEED)
check(len(data["events"]), 8, "events kept (a cluster is no event)")
check(data["clusters"], 1, "clusters counted")
check(any("507" in ev["text"] or "John Smith" in ev["text"] for ev in data["events"]), False, "a sentence with a phone number is dropped")
check(data["events"][0]["text"].startswith("Between Exit 11 and Iowa State Line (Albert Lea). The road is closed. Comment: I-35 south"), True,
      "markup gone, MnDOT's words kept")

I35 = {"route": "I-35", "mn_routes": ["I-35", "I-35E", "I-35W"], "order": "south-north"}
rows = mn_events.rows(data, I35, NOW)
check([r["cat"] for r in rows], ["Road closed", "Exit ramp closed"], "I-35 page: I-35 and its branches, south to north")
shut, ramp = rows
check((shut["closed"], shut["planned"], shut["way"], shut["where"]), (True, False, "southbound", "Exit 11 to Iowa State Line (Albert Lea)"),
      "blizzard closure")
check(shut["msg"].startswith("The road is closed. Comment: I-35 south from exit 11"), True, "the place sentence is not quoted twice")
check((ramp["closed"], ramp["where"]), (False, "I-35W: at Exit 9A ramp to I-494 E"), "a ramp is never the road closed; branch named first")
found = wa_alerts.on_road(rows, NOW, lambda ends: {tuple(r["ends"]): r["where"] for r in rows}.get(tuple(ends), ""))
check(wa_alerts.road_label(found, "I-35"), "I-35 closed southbound, Exit 11 to Iowa State Line (Albert Lea)", "I-35 headline")
check(wa_alerts.road_top(found)[0]["cat"], "Road closed", "the closure leads the top of the page")

I94 = {"route": "I-94"}
rows = mn_events.rows(data, I94, NOW)
check([(r["cat"], r["where"]) for r in rows], [("Road closed", "I-35E (St. Paul) to Snelling Avenue (St. Paul)"),
                                               ("Crash", "Exit 249 to Exit 250: Radio Drive (Woodbury)")],
      "I-94 page, west to east; 'St. Paul' stays in the place")
check(rows[1]["closed"], False, "a crash alone does not close the road")

I90 = {"route": "I-90"}
rows = mn_events.rows(data, I90, NOW)
work, later = rows
check((work["closed"], work["planned"], work["way"]), (True, True, ""), "construction closure: planned, both directions")
check((later["closed"], later["later"], later["impact"]), (False, True, "not started yet"), "a closure MnDOT starts later")
found = wa_alerts.on_road(rows, NOW, lambda ends: "")
check(wa_alerts.road_label(found, "I-90"), None, "planned work and a later closure are not the headline")
check(mn_events.rows(data, {"route": "MN 243"}, NOW), [], "a route we have no page for")

check(mn_events.rows({"error": None, "clusters": 0, "events": []}, I35, NOW), [], "no events")
if bad:
    sys.exit(f"{bad} wrong")
print("mn_events: all right")
