#!/usr/bin/env python3
"""ODOT's OHGO public API (OWNER D54, Ohio): road-weather (RWIS) sensor sites and incidents, as collect.py keeps them.

Terms (read 2026-12-25, docs/discovery/ohio-2026-12-25.md): ODOT calls the data public domain, 'freely available to anyone';
a key on every request (repo secret OHGO_KEY, sent in the Authorization header, never in a URL), rate limit at ODOT's
discretion (e.g. 25 requests/s), AS IS, revocable. We make 2 calls per collect (~every 15 min) and credit ODOT/OHGO anyway.

What the feeds hold (discovery 2026-12-25 22:18Z and 2026-12-26 00:17Z):
- weather-sensor-sites: 165 RWIS sites, `location` like 'D01 OH002F HAR SR235 16.00- SR235 @ SR309' (district, site code,
  county, route and log mile, place), surface sensors with ODOT's status word (Dry, Wet, Trace Wet, Chemically Wet,
  Snow Watch, Ice Watch, Unknown ...). `condition` was empty and `severe` false on all 165 both times. No winter road-condition
  report exists in OHGO: these are point sensor readings and pages must say so.
- Sensor times carry no zone ('2026-12-25T19:10:02'). Two reads put them 7-8 minutes before our call when read as Ohio local
  time (17:10:02 at 22:18Z, 19:10:02 at 00:17Z), 5 hours stale as UTC: they are Eastern time (OH_TZ).
- Missing numbers are -9999999 (or -1 for visibility) and missing words 'None': kept as None, never as a reading.
- incidents: category, direction, routeName, roadStatus (Closed / Open / partial), location, ODOT's description sentence and an
  optional roadClosureDetails. No start or end time. Descriptions are ODOT's own sentences ('SR-2 CLOSED in BOTH DIRECTIONS at
  Holloway Rd (MM: 9.1) ...'); any sentence with a phone number, an email or a link is dropped at collection anyway (as for
  UDOT and Idaho 511), so nothing private reaches the run files, Hugging Face or a page.
"""
import math
import re
from datetime import datetime
from zoneinfo import ZoneInfo

API = "https://publicapi.ohgo.com/api/v1/{ep}?page-all=true"
WX_FILE, INC_FILE = "ohgo_wx.json", "ohgo_incidents.json"
FILES = (WX_FILE, INC_FILE)
OH_TZ = ZoneInfo("America/New_York")  # OHGO's sensor times have no zone; Ohio local time (see above)
MISSING_NUM = (-9999999, -999999, -99999)
# 'Contact: ...' / 'Crew lead: ...' with a colon: that and everything after it goes (as ut_events._CONTACT; review 2026-12-26).
# Without a colon only a sentence that names someone after the role goes ('Crew lead Jane Doe'); 'Utility crew on scene.' stays.
_CONTACT = re.compile(r"\s*\b(?:project |field )?(?:contacts?|crew(?: lead| chief)?|supervisor|foreman|inspector)\s*:.*$", re.I | re.S)
_NAMED = re.compile(r"\b(?i:contacts?|crew lead|crew chief|supervisor|foreman|inspector)\s+(?:is\s+)?[A-Z][a-z]+\.?\s+[A-Z][a-z]+")
_PRIVATE = re.compile(r"\(?\b\d{3}\)?[-. ]*\d{3}[-. ]?\d{4}\b|\S+@\S+|\S+\s*[\[(]at[\])]\s*\S+|https?://\S+|www\.\S+", re.I)


def feeds(key):
    """{file name: (url, headers)} for collect.py's keyed feeds. The key goes only in the header."""
    hdr = {"Authorization": "APIKEY " + key, "Accept": "application/json"}
    return {WX_FILE: (API.format(ep="weather-sensor-sites"), hdr), INC_FILE: (API.format(ep="incidents"), hdr)}


def num(v, visibility=False):
    """A sensor number, or None when OHGO marks it missing."""
    if not isinstance(v, (int, float)) or isinstance(v, bool) or not math.isfinite(v) or v in MISSING_NUM or v <= -9999:
        return None
    if visibility and v < 0:
        return None
    return v


def word(v):
    """ODOT's word, or None for '', 'None' and anything not a string."""
    v = v.strip() if isinstance(v, str) else None
    return v if v and v.lower() != "none" else None


def clean(text):
    """ODOT's sentence(s) without any sentence that holds a phone number, an email or a link."""
    parts = re.split(r"(?<=[.!?])\s+|\s*\n\s*", _CONTACT.sub("", text or ""))
    return " ".join(p.strip() for p in parts if p.strip() and not _PRIVATE.search(p) and not _NAMED.search(p)) or None


def slim_wx(doc):
    """weather-sensor-sites as we keep it: the API's own update time and per site the fields a page can use."""
    sites = []
    if not isinstance(doc, dict):
        doc = {}
    for w in (doc or {}).get("results") or []:
        sites.append({
            "id": w.get("id"), "lat": w.get("latitude"), "lon": w.get("longitude"), "location": word(w.get("location")),
            "condition": word(w.get("condition")), "severe": bool(w.get("severe")),
            "air": num(_f(w.get("averageAirTemperature"))),
            "surface": [{"name": word(s.get("name")), "status": word(s.get("status")), "temp": num(s.get("surfaceTemperature")),
                         "t": word(s.get("lastUpdate"))} for s in w.get("surfaceSensors") or []],
            "atm": [{"precip": word(a.get("precipitation")), "intensity": word(a.get("precipitationintensity")),
                     "visibility": num(a.get("visibility"), visibility=True), "air": num(a.get("airTemperature")),
                     "t": word(a.get("lastUpdate"))} for a in (w.get("atmosphericSensors") or [])[:2]],
        })
    return {"lastUpdated": (doc or {}).get("lastUpdated"), "sites": sites}


def slim_incidents(doc):
    """incidents as we keep them: ODOT's fields and its sentence, nothing private (see clean())."""
    rows = []
    if not isinstance(doc, dict):
        doc = {}
    for r in (doc or {}).get("results") or []:
        det = r.get("roadClosureDetails")
        rows.append({
            "id": r.get("id"), "lat": r.get("latitude"), "lon": r.get("longitude"), "category": word(r.get("category")),
            "direction": word(r.get("direction")), "routeName": word(r.get("routeName")), "roadStatus": word(r.get("roadStatus")),
            "location": clean(r.get("location")), "description": clean(r.get("description")),
            "closure": {k: (clean(v) if isinstance(v, str) else v) for k, v in det.items() if not isinstance(v, (dict, list))}
            if isinstance(det, dict) else None,
        })
    out = {"lastUpdated": (doc or {}).get("lastUpdated"), "incidents": rows}
    if not isinstance((doc or {}).get("results"), list):  # an error body ({"message": ...}) is no answer, never 'no incidents'
        out["error"] = True
    return out


def slim(fname, doc):
    return slim_wx(doc) if fname == WX_FILE else slim_incidents(doc)


def _f(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def local_time(s):
    """An OHGO sensor time ('2026-12-25T19:10:02', Ohio local, no zone) as an aware datetime, or None."""
    try:
        t = datetime.fromisoformat(str(s).replace("Z", "+00:00"))
    except ValueError:
        try:
            t = datetime.fromisoformat(str(s)[:19])  # more than 6 decimals and no zone
        except ValueError:
            return None
    return t.replace(tzinfo=OH_TZ) if t.tzinfo is None else t


# What a usable answer looks like (reports.SHAPE): 165 sites statewide on 2026-12-25; no incident at all is an answer.
SHAPE = {WX_FILE: lambda d: len(d["sites"]) > 100, INC_FILE: lambda d: isinstance(d["incidents"], list) and not d.get("error") and bool(d.get("lastUpdated"))}
