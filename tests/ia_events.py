#!/usr/bin/env python3
"""Iowa DOT's closures and incidents on the Iowa road pages (ia_events.py, OWNER D48): what counts as a closure, place names
from Iowa DOT's winter segments, both directions as one row, future and expired events left out, crew phone numbers never kept
(no network). Shapes are Iowa DOT's open-data layers as read 2026-12-24 (first real one: I-35 blocked both ways, Ames to
Minnesota, in a blizzard). Run after touching scripts/ia_events.py or build_site.ia_event_html()."""
import os
import sys
from datetime import datetime, timezone

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import ia_events  # noqa: E402

bad = 0


def check(got, want, what):
    global bad
    if got != want:
        bad += 1
        print(f"WRONG {what}: got {got!r}, want {want!r}")


NOW = datetime(2026, 12, 24, 10, 30, tzinfo=timezone.utc)


def pt(id_, route, phrase, cause, style="priority_closure", x=-93.57, y=42.01, upd=("12/23/2026", "08:47 PM"),
       exp=("20301012", "000000"), msg0=None, desc0="Web Text: Grimes RCE (800-251-2707) - Polk County"):
    return {"attributes": {"ID": id_, "Route": route, "STYLE": style, "Priority": 1, "phrase": phrase, "cause": cause,
                           "msg0": msg0 or f"{phrase} {cause}", "Desc0": desc0, "UpdateDate": upd[0], "UpdateTime": upd[1],
                           "ExpireDate": exp[0], "ExpireTime": exp[1], "linktxt": f"https://511ia.org/event/{id_}"},
            "geometry": {"x": x, "y": y}}


SEGS = [{"lo": 41.791, "hi": 42.007, "ends": ("Exit 96: County Road F22 (near Ankeny)", "Exit 111 (near Ames)")},
        {"lo": 42.007, "hi": 42.239, "ends": ("Exit 111 (near Ames)", "Exit 128: County Road D65")},
        {"lo": 43.284, "hi": 43.500, "ends": ("Exit 203: IA 9", "the Minnesota Border")}]
C = {"route": "I-35", "order": "lat"}
raw = {"features": [
    pt("IADOT-25183692692BOTH", "I-35", "Blocked", "due to winter storm. "),
    pt("IADOT-25183692692BOTH", "I-35", "Blocked", "due to winter storm. ", msg0="Blockeddue to winter storm."),  # the layer's twin
    pt("IADOT-1BOTH", "I-35", "Both Shoulders Closed", "due to road construction. ", style="closure", y=41.8),
    pt("IADOT-2NB", "I-35 NB", "Exit Ramp Partially Closed", "due to road construction. ", style="warning", y=41.59),
    pt("IADOT-3SB", "I-35 SB", "Right Lane Blocked", "due to crash. ", style="lane_closure", y=42.1, upd=("12/24/2026", "04:10 AM")),
    pt("IADOT-4BOTH", "I-35", "Closed", "due to road construction. ", style="future_event", y=41.0),
    pt("IADOT-5BOTH", "I-35", "Closed", "due to winter storm. ", y=41.0, exp=("20261223", "120000")),
    pt("IADOT-6BOTH", "I-80", "Closed", "due to winter storm. ", x=-93.5, y=41.6),
    pt("IACARS4-7", "SW 2nd St", "Closed", "due to road construction. ", style="closure")]}
pts = ia_events.slim_points(raw)
check(len(pts["events"]), 8, "one row per Iowa DOT event")
check(any("800-" in str(v) or "RCE" in str(v) for ev in pts["events"] for v in ev.values()), False, "crew phone numbers never kept")
check(pts["events"][0]["cause"], "winter storm", "cause without 'due to'")
check(pts["events"][0]["updated"], "2026-12-24T02:47:00+00:00", "Iowa DOT's Central update time")
check(ia_events.clean("Blockeddue to winter storm. Call (515) 239-1101 for detours."), "Blocked due to winter storm.", "clean")
ext = ia_events.slim_extents({"features": [
    {"attributes": {"ID": "IADOT-25183692", "Route": "I-35 SB", "direction": "Southbound"},
     "geometry": {"paths": [[[-93.5713, 42.0126], [-93.40, 42.8]], [[-93.36, 43.0], [-93.3536, 43.4989]]]}},
    {"attributes": {"ID": "IADOT-25183692", "Route": "I-35 NB", "direction": "Northbound"},
     "geometry": {"paths": [[[-93.5711, 42.0126], [-93.3532, 43.4990]]]}}]})
check(ext["extents"][0]["a"], [-93.5713, 42.0126], "extent first end")
check(ext["extents"][0]["b"], [-93.3536, 43.4989], "extent last end, across paths")
rows, other = ia_events.rows(pts, ext, C, SEGS, NOW)
check([(r["what"], r["way"], r["closed"]) for r in rows], [("Blocked", "both ways", True), ("Right Lane Blocked", "southbound", False)],
      "closures and crashes on I-35 only, both directions as one row, future/expired/I-80/streets left out")
check(rows[0]["where"], "Exit 111 (near Ames) to the Minnesota Border", "place from Iowa DOT's winter segments")
check(rows[1]["where"], "between Exit 111 (near Ames) and Exit 128: County Road D65", "point event: its segment")
check(other, 2, "shoulder and ramp closures counted, not listed")
check(ia_events.place(42.5, 43.499, SEGS), "", "an end not at a segment boundary: no place")
check(ia_events.rows(None, None, C, SEGS, NOW), ([], 0), "no list: nothing")
# Iowa hub (2026-12-24 12:xxZ): every highway with a full closure or a crash; streets and other events only counted; working hours
hub = ia_events.slim_points({"features": raw["features"] + [
    pt("IADOT-25183837BOTH", "US 18", "Blocked", "due to winter storm. ", x=-93.346, y=43.099),
    pt("IADOT-8EB", "IA 92 EB", "Closed", "due to road construction. ", style="closure", x=-91.5, y=41.29,
       msg0="Closeddue to road construction. Working hours are 07:00 AM to 12:00 PM."),
    pt("IADOT-9NB", "US 63 NB", "Closed", "due to road construction. ", style="future_event")]})
hw = ia_events.highways(hub, NOW)
check(hw, (["I-35", "I-80", "US 18", "IA 92"], 2, 1), "highways with a closure or crash, I/US/IA order; others and streets counted")
check(ia_events.highways(None, NOW), None, "no list: None, never 'no closures'")
check(ia_events.highways({"error": {"code": 500}, "events": []}, NOW), None, "an error answer: None")
ext2 = ia_events.slim_extents({"features": [{"attributes": {"ID": "IADOT-25183837", "Route": "US 18 WB", "direction": "Westbound"},
                                             "geometry": {"paths": [[[-93.3441, 43.1015], [-93.1983, 43.1049]]]}},
                                            {"attributes": {"ID": "IADOT-25183837", "Route": "US 18 EB", "direction": "Eastbound"},
                                             "geometry": {"paths": [[[-93.346, 43.0989], [-93.1982, 43.1047]]]}}]})
us18 = [{"lo": -93.34845, "hi": -93.2016, "ends": ("Exit A (near Clear Lake)", "B Ave")}]
r18, _ = ia_events.rows(hub, ext2, {"route": "US-18", "order": "lon"}, us18, NOW)
check([(r["what"], r["way"], r["where"], r["closed"]) for r in r18], [("Blocked", "both ways", "Exit A (near Clear Lake) to B Ave", True)],
      "US 18 by longitude, both ways, place from its winter segment")
r92, _ = ia_events.rows(hub, None, {"route": "IA-92", "order": "lon"}, [], NOW)
check([(r["closed"], r["hours"], r["way"]) for r in r92], [(False, "07:00 AM to 12:00 PM", "eastbound")],
      "a closure with working hours is listed with them, never a headline")
print("ia_events:", "all right" if not bad else f"{bad} wrong")
sys.exit(1 if bad else 0)
