#!/usr/bin/env python3
"""UDOT events (crashes, closures, road work) on the road over each Utah pass: "Is it open?" on the 7 Utah pages.

Why: the Utah pages (D54, 2026-12-25) read UDOT's road-condition report only, and said so: canyon closures and crashes are
in UDOT's event list (API v2 get/event, same key and 511 software as Idaho 511; 62 rows statewide on 2026-12-25, read by
scripts/discover.py utah_events). The rows have Idaho 511's shape, so id_events.rows() and id_events.on_pass() place them.

Differences from Idaho, seen in the 2026-12-25 listing (docs/discovery/feeds.txt):
- RoadwayName is often a street or a highway's name: 'Big Cottonwood Canyon Road', 'United States Highway 40',
  'Dwight D. Eisenhower Highway' (I-80), 'Grand Army of the Republic Highway' (US 6), 'US 189', 'SR 39'. A row is on the
  pass's road when its name is the route ('US 189', 'United States Highway 40'), one of config udot_events "names", or its
  sentence names the route ('EB I-80 at MP 113'); and then only where its points lie on the stretch (config/ut-roads.json).
- DirectionOfTravel is 'EB', 'WB', 'NB', 'SB'.
- Descriptions can end with 'Project contact: <name> <phone> <email>': slim() drops that sentence and any phone or email at
  collection (the feed's `Comment` is never kept), so nothing private reaches the pages, the run files or Hugging Face.
- EventCategory ('Emergency Maintenance', 'Crash' ...) names an incident better than its type: used for incidents only.
Never "open": only that no closure is listed.
"""
import math
import re

import id_events
import or_incidents

KEEP = id_events.KEEP + ("EventCategory",)
WAY = {"NB": "North", "SB": "South", "EB": "East", "WB": "West"}
_CONTACT = re.compile(r"\s*\b(?:project )?contacts?\s*:.*$", re.I | re.S)
# phone numbers with or without separators ('8015550123', review 2026-12-25), emails, '[at]' emails, web links
_PRIVATE = re.compile(r"\(?\b\d{3}\)?[-. ]*\d{3}[-. ]?\d{4}\b|\S+@\S+|\S+\s*[\[(]at[\])]\s*\S+|https?://\S+|www\.\S+", re.I)
_LONG = (("UNITEDSTATESHIGHWAY", "US"), ("USHIGHWAY", "US"), ("INTERSTATEHIGHWAY", "I"), ("INTERSTATE", "I"), ("UTAHSTATEROUTE", "SR"),
         ("UTAHSTATEHIGHWAY", "SR"), ("STATEROUTE", "SR"), ("STATEHIGHWAY", "SR"))
_DIR = re.compile(r"\s*\b(?:(?:north|south|east|west)bound|[NSEW]B|both directions)\s*$", re.I)
# a stretch point is on the road only this near it, between its ends: a crash on Wasatch Blvd 1.7 km past the canyon mouth, on the
# same route number, is not in the canyon (review 2026-12-25; id_events.reach alone takes anything within 3 km of an end)
ON_KM = 1.0


def slim(rows):
    """The feed as we keep it (collect.py): the fields the pages use. No comments, geometry, contacts, phone numbers or emails."""
    out = []
    for r in rows or []:
        # the contact first, then line by line: plain() drops a whole sentence that holds a phone number, and UDOT's lines
        # have no full stop ('Road closed for avalanche control\n\nQuestions call ...' must keep its first line)
        lines = re.split(r"\s*\n\s*", _CONTACT.sub("", r.get("Description") or ""))
        # and every sentence that still holds a phone number, an email or a link goes whole ('Call 8015550123 for info.')
        # (read before plain(), which cuts links out and would leave 'More info at')
        msg = " ".join(t for x in lines for raw in re.split(r"(?<=[.!?])\s+", x) if not _PRIVATE.search(raw)
                       for t in [(or_incidents.plain(raw) or "").strip()] if t)
        out.append(dict({k: r.get(k) for k in KEEP}, Description=msg, DirectionOfTravel=WAY.get(r.get("DirectionOfTravel"), r.get("DirectionOfTravel"))))
    return out


def norm(name):
    """'United States Highway 40' -> 'US40', 'SR-210' -> 'SR210', 'I 84' -> 'I84'."""
    s = re.sub(r"[^A-Z0-9]", "", _DIR.sub("", name or "").upper())
    for a, b in _LONG:
        s = s.replace(a, b)
    return s


def on_this_road(r, p):
    """Is this UDOT row on the pass's route by its road name or its own sentence?"""
    names = {norm(p["route"])} | {norm(x) for x in p["udot_events"].get("names") or []}
    if any(norm(part) in names for part in str(r.get("RoadwayName") or "").split(",")):
        return True
    # the sentence names the route right after a direction ('Emergency Maintenance, EB I-80 at MP 113'), never as a cross street
    # ('Crash, NB I-215 at MP 1 (I-80 Interchange)')
    kind, num = re.match(r"([A-Z]+)\s*-?\s*(\d+)", p["route"]).groups()
    kind = {"I": r"(?:I|Interstate)", "US": r"(?:US|U\.S\.)", "SR": r"(?:SR|State Route)"}.get(kind, kind)
    # or opens the sentence ('Interstate 80 closed both ways at the summit')
    return bool(re.search(rf"(?:^|\b(?:[NSEW]B|(?:north|south|east|west)bound)\s+){kind}[- ]?{num}\b", r.get("Description") or "", re.I))


END_KM = 0.5  # a point this near an end of the stretch counts even when it lies just past it


def inside(r, road, km):
    """Does one of the row's points lie on the stretch, within ON_KM of it and between its two ends (or within END_KM of an end)?
    Or do its two points lie past opposite ends, at least as far apart as the ends (a closure of the whole stretch, the case
    id_events.reach() calls 'past both ends': 'US 6 closed Spanish Fork to Price'; review 2026-12-25)?"""
    pts = [(y, x) for y, x in ((r.get("Latitude"), r.get("Longitude")), (r.get("LatitudeSecondary"), r.get("LongitudeSecondary")))
           if isinstance(y, (int, float)) and isinstance(x, (int, float))]
    (_, a1, b1), (_, a2, b2) = road[0], road[-1]
    if len(pts) == 2:
        ends = [0 if km(y, x, a1, b1) < km(y, x, a2, b2) else 1 for y, x in pts]
        if ends[0] != ends[1] and km(*pts[0], *pts[1]) >= km(a1, b1, a2, b2):
            return True
    for y, x in pts:
        if min(km(y, x, a1, b1), km(y, x, a2, b2)) <= END_KM:
            return True
        kx = 111.32 * math.cos(math.radians(y))
        for n, ((_, p1, q1), (_, p2, q2)) in enumerate(zip(road, road[1:])):  # not a1..b2: those are the stretch's ends
            ax, ay, bx, by = (q1 - x) * kx, (p1 - y) * 110.57, (q2 - x) * kx, (p2 - y) * 110.57
            dx, dy = bx - ax, by - ay
            t = -(ax * dx + ay * dy) / (dx * dx + dy * dy) if dx or dy else 0
            if (t < 0 and n == 0) or (t > 1 and n == len(road) - 2):  # past an end of the stretch
                continue
            t = max(0, min(1, t))
            if math.hypot(ax + t * dx, ay + t * dy) <= ON_KM:
                return True
    return False


def on_pass(p, data, now, road, km, tz):
    """id_events.on_pass() for one Utah pass (config udot_events: from, to, sides, anchor, names)."""
    mine = [dict(r, RoadwayName=p["route"], Description=r.get("Description") or r.get("EventCategory") or "")
            for r in data or [] if on_this_road(r, p) and inside(r, road, km)]
    found = id_events.rows(mine, now, tz)
    cats = {}
    for r in mine:  # EventCategory by sentence: id_events.rows() keeps no source row
        if r.get("EventCategory") and r.get("EventType") != "roadwork":
            cats[(r.get("Description") or "").strip()] = r["EventCategory"]
    for r in found:
        if r["msg"] in cats and r["cat"] in ("Incident", "Alert"):  # id_events' fallback words only, never 'Planned closure
            r["cat"] = cats[r["msg"]][:1].upper() + cats[r["msg"]][1:].lower()
    spec = p["udot_events"]
    got = id_events.on_pass(dict(p, idaho_road=spec), found, road, now, km, lambda a, b: True)
    return dict(got, dot="UDOT", name=spec.get("anchor") or got["name"])
