#!/usr/bin/env python3
"""UDOT events on the 7 Utah passes (no network): which rows are on the pass's road, what closes it, and that a project
contact's name, phone and email never survive slim(). Run after touching ut_events.py, id_events.py or wa_alerts.py."""
import json
import os
import sys
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
import ut_events as u  # noqa: E402
import wa_alerts as w  # noqa: E402
from build_site import km  # noqa: E402

NOW = datetime(2026, 12, 25, 16, 0, tzinfo=timezone.utc)
TZ = ZoneInfo("America/Denver")
with open(os.path.join(HERE, "..", "config", "passes.json")) as f:
    PASSES = {p["slug"]: p for p in json.load(f)["ready"] if p.get("udot_events")}
with open(os.path.join(HERE, "..", "config", "ut-roads.json")) as f:
    ROADS = json.load(f)


def event(msg, full, road, lat, lon, kind="closures", way="EB", hours=1, cat="", **more):
    """A UDOT row in the 2026-12-25 feed's shape (docs/discovery/feeds.txt), as collect.py keeps it."""
    return dict({"ID": 1, "RoadwayName": road, "DirectionOfTravel": way, "Description": msg, "EventType": kind, "IsFullClosure": full,
                 "Severity": "Unknown", "LastUpdated": NOW.timestamp() - hours * 3600, "StartDate": NOW.timestamp() - 7200,
                 "PlannedEndDate": None, "Latitude": lat, "Longitude": lon, "LatitudeSecondary": None, "LongitudeSecondary": None,
                 "RecurrenceSchedules": "", "EventCategory": cat, "Comment": "crew lead 801-555-0100", "EncodedPolyline": "abc"}, **more)


def page(slug, rows):
    p = PASSES[slug]
    found = u.on_pass(p, u.slim(rows), NOW, ROADS[slug], km, TZ)
    return found, w.label(found)


bad = 0


def check(what, got, want):
    global bad
    if got != want:
        bad += 1
        print(f"FAIL {what}: got {got!r}, want {want!r}")


# slim(): the feed's own example (2026-12-25) ends with a project contact; the Comment field never survives
kept = u.slim([event("Intermittent closures for I-215 Reconstruct\n\nProject contact: Jane Doe 801-555-0123 jdoe@utah.gov", False,
                     "Dwight D. Eisenhower Highway", 40.76, -111.97, "roadwork")])[0]
check("slim drops the contact", kept["Description"], "Intermittent closures for I-215 Reconstruct")
check("slim keeps no comment or geometry", sorted(k for k in kept if k in ("Comment", "EncodedPolyline")), [])
check("slim spells the direction as Idaho 511 does", kept["DirectionOfTravel"], "East")
check("no phone or email anywhere", any(t in json.dumps(u.slim([event("Call (801) 555-0123 or x@y.org.", False, "I-80", 40.7, -111.6)]))
                                        for t in ("555", "@")), False)

# road names
check("a highway's long name", u.norm("United States Highway 40"), "US40")
check("SR-210", u.norm("SR-210"), "SR210")

# Little Cottonwood: a canyon closure in UDOT's style on its road name, near the top of the canyon -> Closed
found, label = page("little-cottonwood-canyon", [event("SR-210 closed for avalanche control from the Wasatch Blvd gate to Alta.", True,
                                                       "Little Cottonwood Canyon Road", 40.5760, -111.6820)])
check("LCC avalanche closure label", label, "Closed eastbound")
check("LCC dot", found["dot"], "UDOT")

# the same closure filed as 'SR 210' with no direction, and the second point at Alta: both ways
found, label = page("little-cottonwood-canyon", [event("Road closed for avalanche control.", True, "SR 210", 40.5727, -111.7764,
                                                       way="", LatitudeSecondary=40.589, LongitudeSecondary=-111.6447)])
check("LCC whole canyon both ways", label, "Closed")

# Parleys: I-80 filed under its highway name at the canyon mouth, ~12 mi west of the summit (beyond SUMMIT_MI): the label says where
found, label = page("parleys-canyon", [event("Crash, WB I-80 at MP 129 (Mouth of Parleys). All lanes closed.", True, "Dwight D. Eisenhower Highway",
                                             40.7130, -111.8150, kind="accidentsAndIncidents", way="WB", cat="Crash")])
check("Parleys crash named by its category", [r["cat"] for r in found["rows"]], ["Crash"])
check("Parleys crash on its highway name is on the page", len(found["rows"]), 1)
check("Parleys label names where", bool(label) and label.startswith("I-80 closed westbound") and "of Parleys Summit" in label, True)

# real row (2026-12-25): emergency maintenance on I-80 at MP 113, far west of our stretch -> not on the page
found, label = page("parleys-canyon", [event("Emergency Maintenance, EB I-80 at MP 113 (5600 W ONR, Salt Lake City). Right Shoulder Blocked.",
                                             False, "I-80", 40.7692, -112.0242, kind="accidentsAndIncidents", cat="Emergency Maintenance")])
check("I-80 MP 113 is off the stretch", (len(found["rows"]), label), (0, None))

# a street beside the road ('Belt Route' = I-215 at the canyon mouth) is not I-80 even when it is close
found, _ = page("parleys-canyon", [event("Intermittent closures for I-215 Reconstruct Project", False, "Belt Route", 40.7125, -111.8195, "roadwork")])
check("I-215 at the mouth is not on the page", len(found["rows"]), 0)

# a row under a street name whose sentence names the route counts
found, _ = page("parleys-canyon", [event("Emergency Maintenance, EB I-80 at MP 133. Right Lane Blocked.", False, "", 40.7455, -111.6930,
                                         kind="accidentsAndIncidents", cat="Emergency Maintenance")])
check("sentence names I-80", [r["cat"] for r in found["rows"]], ["Emergency maintenance"])

# real row (2026-12-25): Provo Canyon widening, 'Lane and full closures', not flagged full -> listed as road work, never the headline
found, label = page("provo-canyon", [event("Lane and full closures for widening.", False, "US 189", 40.4300, -111.5000, "roadwork", way="NB",
                                           PlannedEndDate=1825135140)])
check("Provo road work listed, not closed", (len(found["rows"]), label, found["rows"][0]["planned"] if found["rows"] else None), (1, None, True))

# Daniels Summit: 'United States Highway 40' matches US 40; a closure at the summit
found, label = page("daniels-summit", [event("Crash. Road closed in both directions.", True, "United States Highway 40", 40.2993, -111.2536,
                                             kind="accidentsAndIncidents", way="")])
check("Daniels closed", label, "Closed")

# Soldier Summit: US 6 by its highway name
found, label = page("soldier-summit", [event("Jackknifed semi. All lanes closed.", True, "Grand Army of the Republic Highway", 39.9285, -111.0835,
                                             kind="accidentsAndIncidents", way="WB")])
check("Soldier closed westbound", label, "Closed westbound")

# Logan Canyon: a US 89 row in Salt Lake City (real, 2026-12-25) is not on the canyon
found, _ = page("logan-canyon", [event("Emergency Maintenance, SB State St at MP 376.5 (1900 S, Salt Lake City).", False, "US 89", 40.7270, -111.8882,
                                       kind="accidentsAndIncidents", way="SB")])
check("US 89 in Salt Lake City is not Logan Canyon", len(found["rows"]), 0)

# the review of 2026-12-25 (FAIL, P1): closures on other roads at the canyon mouths must not close the pass
for what, slug, row in (
        ("I-215 crash naming I-80 as its cross street", "parleys-canyon",
         event("Crash, NB I-215 at MP 1 (I-80 Interchange). All lanes closed.", True, "Belt Route", 40.7125, -111.8195, "accidentsAndIncidents", "NB")),
        ("SR 210 on Wasatch Blvd 1.7 km past the LCC mouth", "little-cottonwood-canyon",
         event("Crash, SB SR-210 at 9400 S (Wasatch Blvd). All lanes closed.", True, "SR 210", 40.5800, -111.7950, "accidentsAndIncidents", "SB")),
        ("SR 209 at the SR 210 junction", "little-cottonwood-canyon",
         event("Crash, WB SR-209 at SR-210. All lanes closed.", True, "SR 209", 40.5727, -111.7850, "accidentsAndIncidents", "WB")),
        ("SR 190 on Wasatch Blvd near the BCC mouth", "big-cottonwood-canyon",
         event("Crash, NB SR-190 (Wasatch Blvd) at 7000 S. All lanes closed.", True, "SR 190", 40.6300, -111.8050, "accidentsAndIncidents", "NB")),
        ("no coordinates", "little-cottonwood-canyon", event("Road closed.", True, "SR 210", None, None, way=""))):
    found, label = page(slug, [row])
    check(what, (len(found["rows"]), label), (0, None))
# the re-review of 2026-12-25 (P1): a closure whose two points lie just past opposite ends of the stretch is the whole stretch
for what, slug, row, want in (
        ("LCC from just below the mouth to just past Alta", "little-cottonwood-canyon",
         event("Road closed for avalanche control.", True, "SR 210", 40.5720, -111.7800, way="", LatitudeSecondary=40.5905, LongitudeSecondary=-111.6380), "Closed"),
        ("US 40 Heber to Duchesne", "daniels-summit",
         event("Road closed.", True, "US 40", 40.5070, -111.4130, way="", LatitudeSecondary=40.1630, LongitudeSecondary=-110.4030), "Closed"),
        ("US 6 Spanish Fork to Price", "soldier-summit",
         event("Road closed.", True, "US 6", 40.1100, -111.6550, way="", LatitudeSecondary=39.5990, LongitudeSecondary=-110.8100), "Closed")):
    found, label = page(slug, [row])
    check(what, label, want)
# ... and name variants of the pass's own road must not be missed (P2)
for what, slug, row, want in (
        ("U.S. Highway 40", "daniels-summit", event("Road closed for avalanche control.", True, "U.S. Highway 40", 40.3037, -111.2576, way=""), "Closed"),
        ("I-80 EB", "parleys-canyon", event("Road closed.", True, "I-80 EB", 40.7538, -111.6205), "Closed eastbound"),
        ("Interstate 80 opening the sentence", "parleys-canyon",
         event("Interstate 80 closed both ways at the summit.", True, "Parleys Canyon", 40.7538, -111.6205, way=""), "Closed"),
        ("Utah State Route 210", "little-cottonwood-canyon", event("Road closed.", True, "Utah State Route 210", 40.58, -111.68, way=""), "Closed"),
        ("a closure line with a phone number on the next line", "little-cottonwood-canyon",
         event("Road closed for avalanche control\n\nQuestions call 801-555-0123", True, "SR 210", 40.58, -111.68, way=""), "Closed")):
    found, label = page(slug, [row])
    check(what, label, want)
found, label = page("little-cottonwood-canyon", [event("Road closed nightly.", True, "SR 210", 40.58, -111.68, way="", RecurrenceSchedules=[
    {"StartDate": "12/1/2026 12:00:00 AM-07:00", "EndDate": "", "DaysOfWeek": ["Monday"], "Times": [{"StartTime": "20:00:00", "EndTime": "23:00:00"}]}])])
check("a closure at set hours is listed, not the headline", ([r["cat"] for r in found["rows"]], label), (["Closure at set hours"], None))
for raw, want in (("Lane closures. Call 8015550123 for info.", "Lane closures."), ("Shoulder work. Info: jdoe [at] utah.gov, Jane Doe", "Shoulder work."),
                  ("Lane closures. More info at https://udot.utah.gov/x", "Lane closures."),
                  ("Road closed for avalanche control\n\nQuestions call 801-555-0123", "Road closed for avalanche control")):
    check(f"slim {raw!r}", u.slim([{"Description": raw}])[0]["Description"], want)

print(f"ut_events: {bad} wrong" if bad else "ut_events: all right")
sys.exit(1 if bad else 0)
