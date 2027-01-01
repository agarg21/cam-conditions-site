#!/usr/bin/env python3
"""Which ODOT incidents close an Oregon pass, and what the page answers (no network). Run after touching or_incidents.py or wa_alerts.py's shared rules.

Until 2026-12-20 impact 8, "Closure with Detour", was not read as a closure: with "A crash has closed the road. Follow detour." on a pass the
page would have said that ODOT's list "has no closure" there. ODOT used it twice on 2026-12-18 (US 20 at Corvallis, OR 194), never on a pass."""
import os
import sys
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import closures  # noqa: E402
import or_incidents as o  # noqa: E402
import wa_alerts as w  # noqa: E402
import build_site as b  # noqa: E402

NOW = datetime(2026, 12, 21, 3, 0, tzinfo=timezone.utc)
PASS = {"name": "Government Camp (Mt. Hood)", "route": "US 26", "webcam": {"anchor": "Government Camp"},
        "odot_road": {"hwy": {"026": [24, 57.7]}, "at": 53.5, "from": "Sandy", "to": "Madras"}}


def row(kind, sub, impact, desc, headline, comments="", mp=(52.0, None), way="", lanes=("lane",), hours=1):
    """A feed row as ODOT sends it, through slim() as collect.py keeps it."""
    return o.slim({"incidents": [{
        "event-type-id": kind, "event-subtype-id": sub, "impact-id": impact, "impact-desc": desc, "headline": headline, "comments": comments, "is-active": "true",
        "update-time": (NOW - timedelta(hours=hours)).isoformat(), "location": {
            "route-id": "US26", "hwy-id": "026", "direction": way, "start-location": {"start-milepost": mp[0], "start-lat": 45.3, "start-long": -121.8,
                                                                                    "location-desc": "US26, 1 mile West of Government Camp"},
            "end-location": {"end-milepost": mp[1]} if mp[1] else {}},
        "travel-lanes": {"affected-lanes": [{"lane-type": t} for t in lanes]}, "off-hwy-lanes": {"affected-lanes": []}}]})


CLOSED, SEE, NONE = "closed", "see", "none"  # the headline; "See ODOT's alert" with the quote; "No closure reported"
CASES = [  # (row, what the page must do, its headline). ODOT's own words first: read in its feed 2026-12-18 to 12-20
    (row("VH", "370", "8", "Closure with Detour", "A crash has closed the road. Follow detour."), CLOSED, "Closed"),
    (row("VH", "370", "8", "Closure with Detour", "A crash has closed the road. Follow detour.", mp=(30, None)), CLOSED, "US 26 closed 24 mi west of Government Camp"),
    (row("VH", "370", "8", "Closure with Detour", "A crash has closed the road. Follow detour.", lanes=("cross-street",)), SEE, None),
    (row("OB", "270", "4", "Closure", "A landslide has occurred. Use an alternate route."), CLOSED, "Closed"),
    (row("MS", "466", "5", "Seasonal Closure", "The highway is closed for the season. Use an alternate route."), CLOSED, "Closed"),
    (row("VH", "370", "7", "No to Minimum Delay", "A crash has occurred causing minimal delay to traffic. Use caution and watch for emergency personnel."), NONE, None),
    (row("WT", "430", "7", "No to Minimum Delay", "Winter conditions are occurring causing minimal delay to traffic."), NONE, None),
    (row("RW", "325", "1", "Estimated delay under 20 minutes", "Road construction is occurring. Prepare to slow. Watch for workers."), NONE, None),
    (row("RW", "325", "7", "No to Minimum Delay", "Traffic Impacts: I-205 southbound lane and ramp closures in Oregon City and West Linn."), NONE, None),
    # 2026-12-20 21:57Z, US 26 at North Plains: a westbound row whose words close both directions; our headline said 'closed westbound'
    (row("VH", "370", "4", "Closure", "A crash has all lanes closed in both directions at Jackson School Rd.. Use an alternate route", way="WB"), CLOSED, "Closed"),
    (row("MS", "466", "4", "Closure", "The highway is closed. Use an alternate route."), CLOSED, "Closed"),  # real words, OR 58 at Pleasant Hill, 2026-12-20 18:45 PST
    # 2026-12-21, OR 204 and OR 35: a closure for some traffic only, one ODOT had not confirmed, one of a single direction with an empty direction field
    (row("MS", "465", "6", "Conditional Closure", "OR 204 is closed. Local freight and passenger vehicles only. No I84 access for commercial motor vehicles"), SEE, None),
    (row("OB", "290", "4", "Closure", "An unconfirmed report of hazardous tree or vegetation has been received. Use caution"), SEE, None),
    (row("OB", "290", "4", "Closure", "Hazardous tree blocking both NB and SB at MP 73.5. Use an alternate route"), CLOSED, "Closed"),
    (row("OB", "290", "4", "Closure", "Hazardous tree blocking SB at MP 70. Use an alternate route"), CLOSED, "Closed southbound"),
    (row("OB", "290", "4", "Closure", "Hazardous tree blocking SB at MP 70. Use an alternate route", mp=(30, None)), CLOSED, "US 26 closed southbound 24 mi west of Government Camp"),
    (row("OB", "290", "4", "Closure", "The highway is closed due to severe winter weather conditions. Use an alternate route", way="WB"), CLOSED, "Closed westbound"),  # I-84, MP 224 to 265
    (row("MS", "255", "4", "Closure", "The ramp gate has been closed. Use alternate routes", way="WB"), NONE, None),  # I-84, MP 264.92
    # made up, in ODOT's style
    (row("OB", "290", "4", "Closure", "Hazardous tree blocking SB at MP 70. Use an alternate route", way="BTH"), CLOSED, "Closed"),  # ODOT says both
    (row("OB", "290", "4", "Closure", "Hazardous tree blocking SB at MP 70. The highway is closed."), CLOSED, "Closed"),
    (row("OB", "290", "8", "Closure with Detour", "The highway is closed at MP 56 on US26 divert to NB Hwy 35. Follow detour"), CLOSED, "Closed"),  # NB is the detour
    (row("RW", "336", "6", "Conditional Closure", "Bridge work is occurring. The road is closed from 9 p.m. to 5 a.m."), SEE, None),
    (row("VH", "370", "4", "Closure", "A crash has closed westbound lanes. Eastbound traffic is slowed.", way="WB"), CLOSED, "Closed westbound"),
    # 2026-12-31 17:08 PST, US 26 at Kelso Rd (MP 21.1): an empty direction field, one direction closed in ODOT's words; our road page said 'US 26 closed'
    (row("VH", "370", "4", "Closure", "A crash has the WB lanes closed at Kelso Rd. Use an alternate route"), CLOSED, "Closed westbound"),
    (row("VH", "370", "4", "Closure", "A crash has the WB lanes closed at Kelso Rd. Use an alternate route", mp=(30, None)), CLOSED, "US 26 closed westbound 24 mi west of Government Camp"),
    (row("VH", "370", "4", "Closure", "Eastbound lanes are closed for a crash."), CLOSED, "Closed eastbound"),
    (row("OB", "290", "4", "Closure", "The highway is closed westbound at MP 52. Use an alternate route"), CLOSED, "Closed westbound"),
    (row("VH", "370", "4", "Closure", "A crash has the EB and WB lanes closed."), CLOSED, "Closed"),
    (row("VH", "370", "4", "Closure", "A crash has the WB lanes closed. EB traffic is detoured via OR 211."), CLOSED, "Closed"),  # another direction named
    (row("VH", "370", "4", "Closure", "A crash has the WB lanes closed at Kelso Rd.", way="BTH"), CLOSED, "Closed"),  # ODOT's field says both
    (row("VH", "370", "7", "No to Minimum Delay", "The WB lanes closed earlier have reopened. Use caution"), NONE, None),  # not a closure row
    # the road shut too, or less than a direction, or over: no direction from the words (review 2027-01-01)
    (row("VH", "370", "4", "Closure", "US 26 is closed at MP 21 due to a crash. The WB lanes are closed at Kelso Rd."), CLOSED, "Closed"),
    (row("VH", "370", "4", "Closure", "The highway is closed. Westbound traffic closed at Kelso Rd."), CLOSED, "Closed"),
    (row("VH", "370", "4", "Closure", "A crash has closed the highway. WB lanes closed at the scene. Follow detour"), CLOSED, "Closed"),
    (row("VH", "370", "4", "Closure", "All lanes closed. WB closed at Kelso Rd."), CLOSED, "Closed"),
    (row("VH", "370", "4", "Closure", "The left WB lane is closed for a crash."), CLOSED, "Closed"),
    (row("VH", "370", "4", "Closure", "The WB lanes closed earlier have reopened."), CLOSED, "Closed"),
    (row("VH", "370", "4", "Closure", "The highway is closed to WB traffic at MP 52."), CLOSED, "Closed westbound"),
    (row("VH", "370", "4", "Closure", "A crash has US 26 closed at Kelso Rd. WB lanes closed."), CLOSED, "Closed"),
    (row("VH", "370", "4", "Closure", "Closure at MP 21. WB lanes closed at Kelso."), CLOSED, "Closed"),
    (row("VH", "370", "4", "Closure", "A crash has the WB lanes closed. Full closure at Sandy."), CLOSED, "Closed"),
    (row("VH", "370", "4", "Closure", "A crash has closed the road. Expect delays in both directions.", way="WB"), CLOSED, "Closed westbound"),
    (row("VH", "370", "4", "Closure", "Eastbound and westbound lanes are closed for a crash.", way="EB"), CLOSED, "Closed"),
    (row("VH", "370", "8", "Closure with Detour", "A crash has closed the road. Follow detour.", way="EB"), CLOSED, "Closed eastbound"),
    (row("WT", "430", "4", "Closure", "Winter conditions have closed the highway. Use an alternate route.", mp=(45, 57)), CLOSED, "Closed"),
    (row("OB", "290", "9", "Closure, No Detour", "A fallen tree has closed the road."), CLOSED, "Closed"),  # a number and a name we have not seen
    (row("OB", "290", "9", "No Closure", "A fallen tree is on the road."), NONE, None),
    (row("OB", "290", "9", "Full Closure", "A fallen tree is on the road."), CLOSED, "Closed"),
    (row("OB", "290", "9", "Lane Closure", "A fallen tree is on the road."), NONE, None),
    (row("VH", "370", "3", "Estimated delay over 2 hours", "A crash has closed the road."), SEE, None),  # words without the mark
    (row("VH", "370", "3", "Estimated delay over 2 hours", "A crash has blocked all eastbound lanes."), SEE, None),
    (row("VH", "370", "2", "Estimated delay of 20 minutes to 2 hours", "A crash has closed the right lane. Expect delays."), NONE, None),
    (row("VH", "370", "2", "Estimated delay of 20 minutes to 2 hours", "A crash has closed one lane."), NONE, None),
    (row("VH", "370", "8", "Closure with Detour", "The off-ramp is closed. Follow detour."), NONE, None),
    # a closed exit with its direction may be the exit or the highway that way: quoted, never the headline (it read 'Closed westbound')
    (row("VH", "370", "4", "Closure", "Exit 62 WB closed. Use an alternate route"), SEE, None),
    (row("VH", "370", "4", "Closure", "Exit 62 westbound is closed for a crash."), SEE, None),
    (row("VH", "370", "4", "Closure", "Exit 62 WB closed. Use detour."), SEE, None),
    (row("VH", "370", "4", "Closure", "Exit 62 westbound closed. I-84 westbound closed."), CLOSED, "Closed westbound"),  # review 2027-01-01
    (row("VH", "370", "4", "Closure", "Exit 62 EB closed. Freeway closed eastbound."), CLOSED, "Closed eastbound"),
    (row("VH", "370", "4", "Closure", "I-84 closed at Exit 62 WB closed."), CLOSED, "Closed"),
    (row("VH", "370", "4", "Closure", "Exit 62 and Exit 64 closed."), NONE, None),  # two exits, as before
    (row("VH", "370", "4", "Closure", "Exit 62 and Exit 64 closed due to flooding."), NONE, None),
    (row("VH", "370", "4", "Closure", "Exit 62 is closed. Use an alternate route", way="WB"), NONE, None),
    (row("VH", "370", "4", "Closure", "Exit 62 WB has been closed. The highway is closed westbound."), CLOSED, "Closed westbound"),
    # the far end of a stretch is not a closed exit: these were read as ramps, so a highway closure said 'No closure reported'
    (row("WT", "430", "4", "Closure", "Exit 216 to Exit 265 closed due to snow. Use an alternate route"), CLOSED, "Closed"),
    (row("WT", "430", "4", "Closure", "Exit 216 to Exit 265 EB closed due to snow."), CLOSED, "Closed eastbound"),
    (row("WT", "430", "4", "Closure", "Between Exit 216 and Exit 265 closed due to snow."), CLOSED, "Closed"),
    (row("WT", "430", "4", "Closure", "Exit 216 through Exit 265 closed."), CLOSED, "Closed"),
    (row("WT", "430", "4", "Closure", "Exit 216-Exit 265 westbound closed."), CLOSED, "Closed westbound"),
    (row("WT", "430", "4", "Closure", "Exit 216 - Exit 265 westbound closed."), CLOSED, "Closed westbound"),
    (row("WT", "430", "4", "Closure", "Exit 216 - Exit 265 closed."), CLOSED, "Closed"),
    (row("WT", "430", "4", "Closure", "Exit 216 \u2013 Exit 265 closed."), CLOSED, "Closed"),
    (row("WT", "430", "4", "Closure", "Exits 216 to 265 closed."), CLOSED, "Closed"),
    (row("VH", "370", "4", "Closure", "The highway is closed westbound at Exit 62. Use an alternate route"), CLOSED, "Closed westbound"),
    (row("RW", "336", "8", "Closure with Detour", "Bridge work is occurring. The road is closed from 9 p.m. to 5 a.m. Follow detour."), SEE, None),
    (row("VH", "370", "8", "Closure with Detour", "A crash has closed the road. Follow detour.", mp=(80, None)), NONE, None),  # past the stretch
    # 2026-12-21 22:36 PST, I-5 southbound MP 62.82 (the Manzanita rest area), marked "Closure": I-5 Oregon, Sexton, Stage Road and
    # Canyon Creek said 'I-5 closed southbound' for 1 h 40 min. A closed rest area is not the road.
    (row("MS", "465", "4", "Closure", "The rest area is closed at this time", way="SB"), NONE, None),
    (row("MS", "7", "4", "Closure", "Rest area closed due to snow.", way="SB"), NONE, None),
    (row("VH", "370", "4", "Closure", "A crash near the Manzanita rest area has closed the highway. Use an alternate route", way="SB"), CLOSED, "Closed southbound"),
    (row("MS", "465", "4", "Closure", "The rest area is closed. Use an alternate route", way="SB"), CLOSED, "Closed southbound"),  # words beyond the rest area: as before
]
bad = 0
for data, want, label in CASES:
    found = o.on_pass(PASS, o.rows(data, NOW), NOW)
    got = CLOSED if w.shut(found) else SEE if w.maybe_shut(found) else NONE
    if (got, w.label(found)) != (want, label):
        bad += 1
        print(f"WRONG {data['incidents'][0]['impact-desc']!r} {data['incidents'][0]['headline']!r}: {got}, {w.label(found)!r}; not {want}, {label!r}")
# the road page's headline and where-words for the same real row (the board row and 'ODOT closure, westbound, ...' line)
road = o.on_road({"route": "US 26"}, o.rows(CASES[9][0], NOW), NOW, lambda a, b: True)
if (w.road_label(road, "US 26"), road[0]["at_words"]) != ("US 26 closed, 1 mile west of Government Camp", "MP 52, 1 mile west of Government Camp"):
    bad += 1
    print(f"WRONG road page: {w.road_label(road, 'US 26')!r}, {road[0]['at_words']!r}")
# 2026-12-31: the Kelso Rd crash (westbound only in ODOT's words, no direction field) on the Highway 26 road page and its board row
KELSO = next(c[0] for c in CASES if isinstance(c, tuple) and "Kelso" in c[0]["incidents"][0]["headline"])
road = o.on_road({"route": "US 26"}, o.rows(KELSO, NOW), NOW, lambda a, b: True)
CASES.append((KELSO, CLOSED, "road page"))
if (w.road_label(road, "US 26"), road[0]["at_words"]) != ("US 26 closed westbound, 1 mile west of Government Camp", "westbound, MP 52, 1 mile west of Government Camp"):
    bad += 1
    print(f"WRONG road page, one direction in words: {w.road_label(road, 'US 26')!r}, {road[0]['at_words']!r}")
# two closures on one road: ODOT's own words for US 26, 2026-12-20 23:59 PST. Until then the top of the page named only the nearest one.
EAST = row("OB", "290", "4", "Closure", "The highway is closed due to downed trees. Use an alternate route", mp=(58, 85))
WEST = row("OB", "290", "8", "Closure with Detour", "The highway is closed at MP 44 on US26 divert to NB Hwy 35. Follow detour", mp=(44, None))
CRASH = row("VH", "370", "2", "Estimated delay of 20 minutes to 2 hours", "A crash is on the road.", mp=(53, None))
WIDE = dict(PASS, odot_road=dict(PASS["odot_road"], hwy={"026": [24, 71]}, at=54.0))
b.REPORTS = SimpleNamespace(fetched=NOW)


def tops(*data):
    found = o.on_pass(WIDE, [r for d in data for r in o.rows(d, NOW)], NOW)
    st = {"alerts": dict(found, t=NOW)}
    return w.label(found), w.shut_places(found), [t.split(", ")[1] for t in b.alerts_top(st)], b.shut_words(st)


E_, W_ = "4 to 31 mi east of Government Camp", "10 mi west of Government Camp"
FAR = row("OB", "290", "4", "Closure", "The highway is closed. Use an alternate route.", mp=(30, None))
MORE = [
    (tops(EAST, WEST), ("Closed", f"{E_[:-19]} and {W_}", [E_, W_],
                        f"{E_}: \u201cThe highway is closed due to downed trees. Use an alternate route\u201d. Also {W_}: "
                        "\u201cThe highway is closed at MP 44 on US26 divert to NB Hwy 35. Follow detour\u201d")),
    (tops(EAST), ("Closed", E_, [E_], f"{E_}: \u201cThe highway is closed due to downed trees. Use an alternate route\u201d")),
    (tops(EAST, CRASH), ("Closed", E_, [E_], f"{E_}: \u201cThe highway is closed due to downed trees. Use an alternate route\u201d")),
    # the label names the one place far from the pass, so the row does not repeat it and the crash at the pass is on top, as before
    (tops(FAR, CRASH), ("US 26 closed 24 mi west of Government Camp", "24 mi west of Government Camp", ["at Government Camp"],
                        "\u201cThe highway is closed. Use an alternate route\u201d")),
    (tops(CRASH), (None, "", ["at Government Camp"], "")),
    (tops(), (None, "", [], "")),
]
for got, want in MORE:
    if got != want:
        bad += 1
        print(f"WRONG two closures: {got}\n  not {want}")
CASES += MORE
# OR 35 carries on ODOT's highway 026 after US 26 leaves it. Real row, 2026-12-21 00:24 PST: a US 26 closure, MP 44 to 62, with OR 35 as its
# detour, made Bennett Pass 'Closed'
BENNETT = {"name": "Bennett Pass", "route": "OR 35", "webcam": {"anchor": "Meadows Drive"}, "odot_road": {
    "hwy": {"026": [57.7, 102]}, "at": 63.8, "from": "US 26", "to": "Hood River", "sides": ["south", "north"], "own": ["OR35", "ORE35"]}}
LONG = row("OB", "290", "8", "Closure with Detour", "The highway is closed at MP 44 on US26 divert to NB Hwy 35. Follow detour", mp=(44, 62))
OWN = row("OB", "290", "4", "Closure", "The highway is closed. Use an alternate route.", mp=(66, None))
OWN["incidents"][0]["location"]["route-id"] = "OR35"
FOG = row("WT", "430", "7", "No to Minimum Delay", "White out conditions US 26. Use caution", mp=(48, 62))


def bennett(*data):
    found = o.on_pass(BENNETT, [r for d in data for r in o.rows(d, NOW)], NOW)
    return w.label(found), len(w.maybe_shut(found)), [w.where(r, found) for r in found["rows"]]


ON26 = "on US 26 at ODOT\u2019s mileposts 44 to 62"
for got, want in [(bennett(LONG), (None, 1, [ON26])), (bennett(FOG), (None, 0, [])), (bennett(OWN, LONG), ("Closed", 1, ["2 mi north of Meadows Drive", ON26])),
                  (tops(LONG, EAST)[:3], ("Closed", "around Government Camp and 4 to 31 mi east of it", ["around Government Camp", E_]))]:
    CASES.append(got)
    if got != want:
        bad += 1
        print(f"WRONG OR 35 / US 26: {got}\n  not {want}")
# a stretch that ODOT entered from its far end: mileposts and places in one order
# ODOT's real rows of 2026-12-21, 1 AM PST, on our own config: the long closure ran to Warm Springs, 48 mi, not the 17 where our stretch
# ends; the short one stops at the OR 35 junction, where highway 026 goes on as OR 35 (not "2 to 8 mi")
import json  # noqa: E402
with open(os.path.join(b.ROOT, "config", "passes.json")) as f:
    REAL = {p["slug"]: p for p in json.load(f)["ready"]}
SHORT = row("OB", "290", "8", "Closure with Detour", "The highway is closed at MP 56 on US26 divert to NB Hwy 35. Follow detour", mp=(56, 62))
TREES = row("OB", "290", "4", "Closure", "The highway is closed due to downed trees and high winds. Use an alternate route", mp=(102.5, 58))
TREES["incidents"][0]["location"]["hwy-id"] = "053"


def at(slug, *data):
    found = o.on_pass(REAL[slug], [r for d in data for r in o.rows(d, NOW)], NOW)
    return w.label(found), [w.where(r, found) for r in found["rows"]]


def moved(d, hwy, route):
    d["incidents"][0]["location"].update({"hwy-id": hwy, "route-id": route})
    return d


for got, want in [
    (at("government-camp", SHORT, TREES), ("Closed", ["2 to 4 mi east of Government Camp", "4 to 48 mi east of Government Camp"])),
    (at("bennett-pass", SHORT, TREES), (None, ["on US 26 at ODOT\u2019s mileposts 56 to 62"])),
    # made up: a closure that starts before our stretch of I-84 (MP 209) and one that ends in it
    (at("deadman-pass", moved(row("OB", "270", "4", "Closure", "The highway is closed.", mp=(188, 212)), "006", "I84")), ("I-84 closed 17 to 41 mi west of Deadman Pass", ["17 to 41 mi west of the summit"])),
    (at("deadman-pass", moved(row("OB", "270", "4", "Closure", "The highway is closed.", mp=(216, 265)), "006", "I84")), ("Closed", ["over the summit"])),
]:
    CASES.append(got)
    if got != want:
        bad += 1
        print(f"WRONG reach of a closure: {got}\n  not {want}")
# the road page lists rows from the end that comes first on the page, whichever end ODOT entered first
WARM = row("WT", "430", "7", "No to Minimum Delay", "Winter conditions are occurring.", mp=(95.8, None))
for d, one, two in ((TREES, -121.26, -121.68), (WARM, -121.35, None)):
    d["incidents"][0]["location"]["at"], d["incidents"][0]["location"]["at2"] = [45.0, one], [45.2 if two else None, two]
got = [r["mps"][0] for r in o.on_road({"route": "US 26"}, o.rows(WARM, NOW) + o.rows(TREES, NOW), NOW, lambda a, b: True)]
CASES.append(got)
if got != [58, 95.8]:
    bad += 1
    print(f"WRONG order on the road page: {got}")
back = row("OB", "290", "4", "Closure", "The highway is closed due to downed trees. Use an alternate route", mp=(85, 58))
back["incidents"][0]["location"].update({"where": "US26, Warm Springs Indian Reservation", "to": "US26, Intersection with ORE35"})
said = o.on_road({"route": "US 26"}, o.rows(back, NOW), NOW, lambda a, b: True)[0]["at_words"]
CASES.append(back)
if not (said.startswith("MP 58 to 85, ") and said.endswith(" to Warm Springs Indian Reservation")):
    bad += 1
    print(f"WRONG order of places: {said!r}")
# the board rows show a closure that is quoted only: OR 204 to some traffic, OR 35 unconfirmed (its words alone say nothing of a closure)
for text, desc, want in (("OR 204 is closed. Local freight and passenger vehicles only.", "Conditional Closure", True), ("An unconfirmed report of a tree has been received.", "Closure", True),
                         ("An unconfirmed report of a tree has been received.", "No to Minimum Delay", False)):
    found = o.on_pass(PASS, o.rows(row("OB", "290", "4" if desc == "Closure" else "7", desc, text), NOW), NOW)
    CASES.append(text)
    if bool(w.blocked_now(found, NOW)) != want:
        bad += 1
        print(f"WRONG board row: {desc!r} {text!r}")
# several closures on one road page: the direction stays in the headline when all of them close the same one. ODOT's two real rows for I-84,
# 2026-12-21 6:32 AM PST: the page went from "I-84 closed westbound, Pendleton to La Grande" to "I-84 closed in 2 places", eastbound open
SNOW = "The highway is closed due to severe winter weather conditions. Use an alternate route"
US30 = "US 30 closed. Local traffic only. I-84 is closed westbound due to weather conditiuons. No freeway access to I-84"
for way, want in (("WB", "I-84 closed westbound, Pendleton to Baker City"), ("EB", "I-84 closed in 2 places"), ("BTH", "I-84 closed in 2 places")):
    one, two = row("OB", "290", "4", "Closure", SNOW, way="WB", mp=(224, 265)), row("OB", "290", "4", "Closure", US30, way=way, mp=(265, 302))
    one["incidents"][0]["location"].update({"where": "I84, Pendleton", "to": "I84, La Grande"})
    two["incidents"][0]["location"].update({"where": "I84, La Grande", "to": "I84, Baker City"})
    got = w.road_label(o.on_road({"route": "I-84"}, o.rows(one, NOW) + o.rows(two, NOW), NOW, lambda a, b: True), "I-84")
    CASES.append(way)
    if got != want:
        bad += 1
        print(f"WRONG two closures, second {way}: {got!r}, not {want!r}")
# one closure posted as two rows: ODOT's I-84 rows, 2027-01-01 8:24-8:30 PM PST. A crash closure eastbound at MP 369 inside the eastbound
# closure MP 304 to 374; the page and board said 'I-84 closed eastbound in 2 places', not the 70 miles. Each row keeps its own place in the list.
def i84(text, mp, where, to=None, way="EB"):
    d = row("VH", "370", "4", "Closure", text, way=way, mp=mp)
    d["incidents"][0]["location"].update({"where": where, "to": to})
    return d
LONG = i84("The highway is closed eastbound due to a crash. Use an alternate route", (304, 374), "I84, Intersection with ORE7", "I84, Ontario")
INSIDE = i84("A crash has closed the road eastbound. Use an alternate route", (369, None), "I84, 8 miles West of Ontario")
for data, want, words in (
        ((LONG, INSIDE), "I-84 closed eastbound, the OR 7 junction to Ontario",
         ["eastbound, MP 304 to 374, the OR 7 junction to Ontario", "eastbound, MP 369, 8 miles west of Ontario"]),
        ((INSIDE, LONG), "I-84 closed eastbound, the OR 7 junction to Ontario", None),
        # made up: pieces that overlap, none spanning both: the outer ends' own words
        ((i84("The highway is closed.", (304, 340), "I84, Baker City", "I84, Huntington"), i84("The highway is closed.", (338, 374), "I84, Lime", "I84, Ontario")),
         "I-84 closed eastbound, Baker City to Ontario", ["eastbound, MP 304 to 340, Baker City to Huntington", "eastbound, MP 338 to 374, Lime to Ontario"]),
        # apart by more than a mile, or the other direction, or no direction given: two places, as before
        ((LONG, i84("The highway is closed.", (376, None), "I84, Ontario")), "I-84 closed eastbound in 2 places", None),
        ((LONG, i84("A crash has closed the road westbound.", (369, None), "I84, 8 miles West of Ontario", way="WB")), "I-84 closed in 2 places", None),
        ((LONG, i84("A crash has closed the road.", (369, None), "I84, 8 miles West of Ontario", way="")), "I-84 closed in 2 places", None),
        # a point where both rows start: one place, the long row's
        ((LONG, i84("A crash has closed the road eastbound.", (304, None), "I84, Intersection with ORE7")), "I-84 closed eastbound, the OR 7 junction to Ontario", None)):
    road = o.on_road({"route": "I-84"}, [r for d in data for r in o.rows(d, NOW)], NOW, lambda a, b: True)
    got = (w.road_label(road, "I-84"), [r["at_words"] for r in road] if words else None)
    CASES.append(want)
    if got != (want, words):
        bad += 1
        print(f"WRONG one closure in pieces: {got!r}, not {(want, words)!r}")
# review 2027-01-01: never one place when a row names only one of its ends, the rows are on two ODOT highway numbers (mileposts restart),
# or they close opposite directions
def hwy(d, n):
    d["incidents"][0]["location"]["hwy-id"] = n
    return d
for data, want in (
        ((i84("The highway is closed.", (304, 340), "I84, Baker City", "I84, Huntington"), i84("The highway is closed.", (338, 374), "I84, Lime")),
         "I-84 closed eastbound in 2 places"),  # no 'to': 'Baker City to Lime' hid Lime to Ontario
        ((i84("The highway is closed.", (374, 304), "I84, Ontario"), i84("The highway is closed.", (370, 380), "I84, X", "I84, Y")),
         "I-84 closed eastbound in 2 places"),  # a far-end row without 'to' stays in ODOT's order
        ((i84("The highway is closed.", (304, 374), "I84, Intersection with ORE7"), INSIDE), "I-84 closed eastbound in 2 places"),  # wide row names one end
        ((hwy(i84("The highway is closed.", (50, 60), "US26, Rhododendron", "US26, Government Camp"), "026"),
          hwy(i84("The highway is closed.", (52, 58), "US26, Mitchell", "US26, Dayville"), "041")), "I-84 closed eastbound in 2 places"),
        ((LONG, i84("The highway is closed westbound.", (330, 374), "I84, Durkee", "I84, Ontario", way="WB")), "I-84 closed in 2 places")):
    road = o.on_road({"route": "I-84"}, [r for d in data for r in o.rows(d, NOW)], NOW, lambda a, b: True)
    CASES.append(want)
    if w.road_label(road, "I-84") != want:
        bad += 1
        print(f"WRONG pieces that must stay apart: {w.road_label(road, 'I-84')!r}, not {want!r}")
# a row cut to a shared route has no words of this road's for its end: places stay as they were (c["odot_shared"], made up)
SH = {"route": "US 26", "odot_shared": [{"hwy": "004", "mp": [90, 100], "spot": "through Madras"}]}
a = i84("The highway is closed.", (80, 92), "US26, Warm Springs", "US26, Madras")
a["incidents"][0]["location"]["hwy-id"] = "004"
b2 = i84("The highway is closed.", (91, 99), "US97, Madras", "US97, Culver")
b2["incidents"][0]["location"]["hwy-id"] = "004"
road = o.on_road(SH, o.rows(a, NOW) + o.rows(b2, NOW), NOW, lambda x, y: False)
CASES.append("shared")
if w.road_label(road, "US 26") != "US 26 closed eastbound, through Madras":
    bad += 1
    print(f"WRONG shared route pieces: {w.road_label(road, 'US 26')!r}")
# a shared row inside a closure of the road's own (the 'wide' branch): the shared row keeps its place
own = hwy(i84("The highway is closed.", (58, 102.5), "US26, Intersection with ORE35", "US26, Warm Springs"), "053")
own["incidents"][0]["location"]["route-id"] = "US26"
a["incidents"][0]["location"]["route-id"] = "US97"
road = o.on_road(SH, o.rows(own, NOW) + o.rows(a, NOW), NOW, lambda x, y: x == "US26")
CASES.append("shared wide")
if sorted(r["spot"] for r in road) != ["the OR 35 junction to Warm Springs", "through Madras"]:
    bad += 1
    print(f"WRONG shared row inside a closure: {[r['spot'] for r in road]!r}")
for dirs, want in ((("eastbound",), "US 50 closed eastbound in 2 places"), (("westbound",), "US 50 closed in 2 places")):  # Caltrans's list, made up
    found = {"now": [{"rank": 0, "work": "Slide", "road": "US 50", "near": n, "dirs": d} for n, d in (("near Meyers", ("eastbound",)), ("near Kyburz", dirs))]}
    CASES.append(dirs)
    if closures.road_label(found) != want:
        bad += 1
        print(f"WRONG Caltrans closures: {closures.road_label(found)!r}, not {want!r}")
# the top of a road page: the longest delay ODOT estimates first, then the newest. On 2026-12-21 I-84's 'minimal delay' at MP 64 (newer)
# stood above '20 minutes - 2 hours' at MP 66. A closure stays above any delay.
MILD = row("WT", "430", "7", "No to Minimum Delay", "Winter conditions are occurring causing minimal delay to traffic. Use caution", mp=(64, None), hours=1)
SLOW = row("VH", "370", "2", "Estimated delay of 20 minutes to 2 hours", "A crash is on the road. Expect delays.", mp=(66, None), hours=3)
LONGEST = row("OB", "295", "3", "Estimated delay over 2 hours", "Rock fall is blocking a lane. Expect delays.", mp=(70, None), hours=5)
SHORT = row("VH", "405", "1", "Estimated delay under 20 minutes", "A disabled vehicle is on the shoulder.", mp=(60, None), hours=2)
SHUT = row("VH", "370", "4", "Closure", "A crash has closed the road westbound. Use an alternate route", mp=(85, None), way="WB", hours=6)
for data, want in (((MILD, SLOW), [66, 64]), ((MILD, SHORT, LONGEST, SLOW), [70, 66, 60, 64]), ((MILD, SLOW, SHUT), [85, 66, 64]),
                   ((MILD, row("WT", "430", "7", "No to Minimum Delay", "Ice. Use caution", mp=(61, None), hours=4)), [64, 61])):
    top = w.road_top(o.on_road({"route": "US 26"}, [r for d in data for r in o.rows(d, NOW)], NOW, lambda a, b: True))
    got = [r["mps"][0] for r in top]
    CASES.append(want)
    if got != want:
        bad += 1
        print(f"WRONG road page top order: {got}, not {want}")
print(f"{len(CASES) - bad} of {len(CASES)} right")
sys.exit(bool(bad))
