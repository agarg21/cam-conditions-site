#!/usr/bin/env python3
"""ADOT's az511.com developer API (OWNER D62a, Arizona): events (closures, crashes, road work), road-weather stations and
ADOT's statewide alerts, as collect.py keeps them, and what an Arizona road page (/roads/i-17-arizona/, /roads/i-40-arizona/)
says from them.

Terms and shapes (discovery 2026-12-28, docs/discovery/arizona-2026-12-28.md; config/SOURCES.md AZ row): a key from a
registered account (repo secret AZ511_KEY, sent as the 'key' query parameter the API asks for; never printed or saved);
'Ten calls every 60 seconds': we make 3 per collect (~every 15 min). Times are Unix seconds (UTC).
- event: ~2,200 rows statewide (~1,750 'road construction'); RoadwayName ('I-17', 'I-40', 'I-40-BL'), DirectionOfTravel,
  ADOT's Description sentence, EventType ('closures', 'accidentsAndIncidents', 'roadwork', ...), IsFullClosure, Severity,
  LanesAffected, StartDate, PlannedEndDate, LastUpdated. We keep only rows on our routes, and no 'Details', detour or
  restriction text; a sentence with a phone number, an email, a link or a named person is dropped (oh_ohgo.clean).
- weatherstations: 17 RWIS stations with no names; air and surface temperature (degrees F), wind, 'LevelOfGrip' ('Good' on
  16 of 17 at 19:25Z). Point readings, not a road report. Each of the 10 on I-40 stands at an ADOT camera (same coordinates).
- alerts: ADOT's statewide notes ('I-17 northbound closed near Camp Verde'), StartTime/EndTime.
- roadconditions, winterroads, mountainpasses: 404. Arizona's 511 has NO road-conditions report, so a page never says a road
  is clear or snowy from ADOT: it says what ADOT's closure list and sensors say, and 'unknown' otherwise.
"""
import re
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import id_events
import wa_alerts
from oh_ohgo import clean

API = "https://az511.com/api/v2/get/{ep}?key={key}&format=json"
EV_FILE, WX_FILE, AL_FILE = "az511_events.json", "az511_wx.json", "az511_alerts.json"
FILES = (EV_FILE, WX_FILE, AL_FILE)
ROUTES = ("I-17", "I-40")  # our Arizona road pages; events elsewhere are counted, not kept
AZ_TZ = ZoneInfo("America/Phoenix")  # no daylight saving
SENSOR_MAX = timedelta(hours=3)  # an older station reading is no current reading (3 of 17 were 4 h old on 2026-12-28)
EARLY = timedelta(minutes=10)    # an event that starts this soon counts as on now
LATER = timedelta(days=7)        # closures that start within a week are listed as coming
FREEZE_F = 32.0


def feeds(key):
    """{file name: (url, headers)} for collect.py's keyed feeds (3 calls)."""
    return {f: (API.format(ep=ep, key=key), {}) for f, ep in ((EV_FILE, "event"), (WX_FILE, "weatherstations"), (AL_FILE, "alerts"))}


def _t(v):
    """Unix seconds -> aware UTC datetime, or None."""
    if isinstance(v, bool) or not isinstance(v, (int, float)) or v <= 0:
        return None
    try:
        return datetime.fromtimestamp(v, timezone.utc)
    except (OverflowError, OSError, ValueError):
        return None


def _num(v):
    """A temperature in degrees F: az511 sends numbers as text ('51.8', maybe '51.8 °F'; live 2026-12-28 every reading was
    dropped when only numbers were read). Anything else is no reading."""
    if isinstance(v, str):
        m = re.fullmatch(r"\s*(-?\d+(?:\.\d+)?)\s*(?:°?\s*F)?\s*", v)
        v = float(m.group(1)) if m else None
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) and -80 < v < 200 else None


def _word(v):
    v = " ".join(str(v).split()) if isinstance(v, str) else ""
    return v if v and v.lower() not in ("none", "no data", "null", "n/a") else None


def slim_events(doc):
    """event as we keep it: our routes only, ADOT's fields and sentence, nothing private; 'n' = rows statewide."""
    if not isinstance(doc, list):
        return {"error": True, "n": 0, "events": []}
    rows = []
    for r in doc:
        if not isinstance(r, dict) or r.get("RoadwayName") not in ROUTES:
            continue
        rows.append({"id": r.get("ID"), "route": r.get("RoadwayName"), "way": _word(r.get("DirectionOfTravel")),
                     "desc": clean(r.get("Description") or "") or None, "type": _word(r.get("EventType")),
                     "sub": _word(r.get("EventSubType")), "full": r.get("IsFullClosure") is True,
                     "severity": _word(r.get("Severity")), "lanes": _word(r.get("LanesAffected")),
                     "start": r.get("StartDate"), "end": r.get("PlannedEndDate"), "updated": r.get("LastUpdated"),
                     "lat": r.get("Latitude"), "lon": r.get("Longitude"),
                     # ADOT's own schedule (nights only, weekdays...): hours and days, no free text
                     "sched": [{k: x.get(k) for k in ("StartDate", "EndDate", "DaysOfWeek", "Times")} for x in r.get("RecurrenceSchedules") or []
                               if isinstance(x, dict)] or None})
    return {"n": len(doc), "events": rows}


def slim_wx(doc):
    if not isinstance(doc, list):
        return {"error": True, "stations": []}
    return {"stations": [{"id": w.get("Id"), "lat": w.get("Latitude"), "lon": w.get("Longitude"), "air": _num(w.get("AirTemperature")),
                          "surface": _num(w.get("SurfaceTemperature")), "grip": _word(w.get("LevelOfGrip")),
                          "wind": _num(w.get("WindSpeed")), "t": w.get("LastUpdated")} for w in doc if isinstance(w, dict)]}


def slim_alerts(doc):
    if not isinstance(doc, list):
        return {"error": True, "alerts": []}
    return {"alerts": [{"id": a.get("Id"), "msg": clean(a.get("Message") or "") or None, "start": a.get("StartTime"),
                        "end": a.get("EndTime")} for a in doc if isinstance(a, dict)]}


def slim(fname, doc):
    return {EV_FILE: slim_events, WX_FILE: slim_wx, AL_FILE: slim_alerts}[fname](doc)


# What a usable answer looks like (reports.SHAPE): ~2,200 events statewide (road work all year): none is a broken answer;
# 17 stations; no ADOT alert at all is an answer.
SHAPE = {EV_FILE: lambda d: not d.get("error") and d["n"] > 100,
         WX_FILE: lambda d: not d.get("error") and len(d["stations"]) > 5,
         AL_FILE: lambda d: not d.get("error") and isinstance(d["alerts"], list)}

_RAMP = re.compile(r"ramp|exit\b|\bentrance\b", re.I)
_CRASH = re.compile(r"crash|accident|collision|rollover", re.I)
# 'I-40 between ...', 'I-40 both directions' are I-40; 'I-40 BL' / 'I-40 Business' (Flagstaff's loop) is not (review 2026-12-28)
_ROUTE_WORD = {r: re.compile(rf"\b(?:I|Interstate)[- ]?{r[2:]}\b(?![- ]?(?:BL|Bus(?:iness)?|Loop)\b)", re.I) for r in ROUTES}
_WAY = {"north": "northbound", "south": "southbound", "east": "eastbound", "west": "westbound",
        "both": "both directions", "both directions": "both directions", "nb": "northbound", "sb": "southbound",
        "eb": "eastbound", "wb": "westbound", **{f"{w}bound": f"{w}bound" for w in ("north", "south", "east", "west")}}


def way_word(w):
    return _WAY.get((w or "").lower().strip(), "")


def on_page(r, c):
    """True when this event is on the road page's stretch (config min_lat: I-17 north of the Phoenix area)."""
    if r.get("route") != c["route"]:
        return False
    lat = r.get("lat")
    return not (c.get("min_lat") and isinstance(lat, (int, float)) and lat < c["min_lat"])


def kind(r):
    """'closed' (the road shut in one direction or both), 'ramp' (a ramp or exit shut), 'crash', 'incident', 'work'."""
    text, msg = f'{r.get("sub") or ""} {r.get("desc") or ""}', r.get("desc") or ""
    if r.get("full"):
        # A full closure of the road that names a ramp as its end or place stays a road closure (review 2026-12-28): 'Road closed
        # on I-40 Eastbound from Exit 190 on ramp to Exit 195 off ramp.' Only a sentence that closes a ramp, or ADOT's ramp
        # subtype without words that shut the road, is a ramp.
        # ADOT's template adds 'All lanes closed.' to ramp closures too ('Off ramp closed on I-40 Westbound at Exit 195 . All
        # lanes closed.'): a sentence that starts with a ramp closure is a ramp first.
        if re.match(r"\s*(?:exit \w+ )?(?:(?:on|off|entrance|exit)[- ])?ramps?\b[^.]{0,40}?\bclosed\b", msg, re.I):
            return "ramp"
        if re.match(r"\s*(?:the\s+)?road\s+(?:is\s+)?closed\b", msg, re.I):
            return "closed"
        ramp = (re.search(r"ramp", r.get("sub") or "", re.I) and not re.search(r"\broad\s+(?:is\s+)?closed\b", msg, re.I)
                or not re.search(r"\ball lanes (?:are )?closed\b", msg, re.I) and wa_alerts.ramp_only(msg))
        return "ramp" if ramp else "closed"
    if r.get("type") == "accidentsAndIncidents":
        return "crash" if _CRASH.search(text) else "incident"
    return "work"


def alert_shut(msg):
    """An ADOT notice whose words close the road, not only a ramp, a lane, a shoulder or a rest area. ADOT writes
    'I-17 northbound closed near Camp Verde' (no 'is'), which wa_alerts.says_shut() does not take (review 2026-12-29)."""
    if wa_alerts.says_shut(msg):
        return True
    if wa_alerts.amenity_only(msg) or wa_alerts.ramp_only(msg):
        return False
    return any(re.search(r"\bclos(?:ed|ures?)\b", x, re.I) and not re.search(r"\breopen", x, re.I)
               and not re.search(r"\b(?:ramps?|lanes?|shoulders?|rest areas?|exits?)\b[^.;]{0,30}?\bclos", x, re.I)
               for x in re.split(r"(?<=[.;])\s+", msg))


def road(ev, wx, al, now, c):
    """What one Arizona road page says (any of the three files may be None): its events on now and closures coming within a
    week, its stations' current readings, ADOT's alerts that name the route. None when no file is there."""
    if not ev and not wx and not al:
        return None
    rows = {"closed": [], "ramp": [], "crash": [], "incident": [], "work": [], "later": [], "hours": []}
    for r in (ev or {}).get("events") or []:
        if not on_page(r, c):
            continue
        start, end = _t(r.get("start")), _t(r.get("end"))
        if end and end <= now or wa_alerts.amenity_only(r.get("desc")):  # a closed rest area is not the road (Sunset Point)
            continue
        k = kind(r)
        off = (not start or start <= now) and id_events.running({"StartDate": r.get("start"), "PlannedEndDate": r.get("end"),
                                                                "RecurrenceSchedules": r.get("sched"), "Description": r.get("desc")},
                                                               now, AZ_TZ, named_zone=False) is False
        row = dict(r, kind=k, way_words=way_word(r.get("way")), t_start=start, t_end=end, t_upd=_t(r.get("updated")))
        if off:
            # off now by ADOT's own schedule (a nights-only closure at noon). A full closure is never dropped for it: our reading
            # of the hours could be wrong, so it is listed as a closure at set hours (review 2026-12-29). Unreadable schedule: on.
            if k == "closed":
                rows["hours"].append(row)
            continue
        if start and start > now + EARLY:
            if k == "closed" and start <= now + LATER:
                rows["later"].append(row)
            continue
        rows[k].append(row)
    for k in rows:
        rows[k].sort(key=lambda x: (x.get("lat") or 0) if c.get("order") == "south-north" else (x.get("lon") or 0))
    places = {int(x["id"]): x["where"] for x in c.get("wx") or []}
    stations, none = [], 0
    for s in (wx or {}).get("stations") or []:
        if not isinstance(s.get("id"), int) or s["id"] not in places:
            continue
        t = _t(s.get("t"))
        if not t or not timedelta(minutes=-10) <= now - t <= SENSOR_MAX or (s.get("surface") is None and not s.get("grip")):
            none += 1
            continue
        stations.append(dict(s, where=places[s["id"]], t=t, order=list(places).index(s["id"]),
                             cold=s.get("surface") is not None and s["surface"] <= FREEZE_F,
                             odd=bool(s.get("grip")) and s["grip"].lower() != "good"))
    stations.sort(key=lambda s: s["order"])
    word = _ROUTE_WORD.get(c["route"])
    alerts = [dict(a, shut=alert_shut(a["msg"])) for a in (al or {}).get("alerts") or [] if a.get("msg") and word and word.search(a["msg"])
              and (not _t(a.get("end")) or _t(a["end"]) > now) and (not _t(a.get("start")) or _t(a["start"]) <= now + EARLY)]
    return {"rows": rows, "stations": stations, "none": none, "of": len(places), "alerts": alerts,
            "ev": bool(ev) and not (ev or {}).get("error"), "wx": bool(wx) and not (wx or {}).get("error"),
            "al": bool(al) and not (al or {}).get("error")}


def headline(sw, route):
    """(level, label, said) for a road page and its board row. Never 'clear': ADOT publishes no road-conditions report."""
    if not sw or not sw["ev"]:
        return "unknown", "ADOT closure list not loaded", ""
    rows = sw["rows"]
    closed, crash, inc = rows["closed"], rows["crash"], rows["incident"]
    # a direction only when every closure names the same one (review 2026-12-29: 'northbound' + ADOT's 'All Directions')
    ways = list(dict.fromkeys(r["way_words"] for r in closed))
    way = ways[0] if len(ways) == 1 and ways[0] else ""
    way = "in both directions" if way == "both directions" else way
    hours = rows.get("hours") or []
    shut = [a for a in sw.get("alerts") or [] if a.get("shut")]
    if closed:
        n = len(closed)
        lv = "closed"
        label = f"Closed{' ' + way if way else ''}" + (" in 1 place" if n == 1 and way != "in both directions" else
                                                       "" if n == 1 else f" in {n} places")
    elif crash:
        lv, label = "caution", f"{len(crash)} crash{'es' if len(crash) != 1 else ''} on ADOT’s list"
    elif hours:
        lv, label = "caution", "Closure at set hours on ADOT’s list (see its times below)"
    elif shut:
        lv, label = "caution", "An ADOT notice speaks of a closure: check where (see below)"
    else:
        lv, label = "unknown", "No road closure or crash on ADOT’s list"
    if crash and hours and not closed:
        label += "; closure at set hours"
    if shut and not closed and (crash or hours):
        label += "; ADOT notice speaks of a closure"
    cold = [s for s in sw["stations"] if s["cold"]]
    odd = [s for s in sw["stations"] if s["odd"]]
    if odd:
        label += f"; a road sensor reads grip “{odd[0]['grip']}”"
        lv = "caution" if lv == "unknown" else lv
    elif cold:
        label += f"; pavement at or below 32°F at {len(cold)} sensor{'s' if len(cold) != 1 else ''}"
        lv = "caution" if lv == "unknown" else lv
    parts = []
    if closed:
        parts.append(f"{len(closed)} closure{'s' if len(closed) != 1 else ''}")
    if crash:
        parts.append(f"{len(crash)} crash{'es' if len(crash) != 1 else ''}")
    said = "ADOT: " + ", ".join(parts) if parts else "ADOT closure list"
    if sw["stations"]:
        said += f"; {len(sw['stations'])} road sensor{'s' if len(sw['stations']) != 1 else ''}"
    return lv, label, said
