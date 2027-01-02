#!/usr/bin/env python3
"""Idaho 511 events (crashes, closures, hazards, road work) on the road over each Idaho pass.

Why: "Is it open?" on the 17 Idaho passes was answered only from Idaho 511's road condition of one segment ("Wet", "Snow Covered").
Crashes and closures are in its events (API v2 get/event, same key and terms; ~102 rows statewide, read by scripts/discover.py on
2026-12-18).

A row has a road name, one or two points, a sentence, a full-closure flag and a schedule, but no milepost field. Its place comes from
the points and config/id-roads.json: [miles from the summit, lat, lon] along each pass's stretch, measured on Idaho 511's own segments.
Config per pass: "idaho_road": {"segs": [segment Ids], "from": place, "to": place, "sides": [...], "anchor": ...}. Rows have the same keys
as WSDOT's in wa_alerts.py, so the states share its rules and the same words on the page. Never "open": only that no closure is listed.

The feed's `Comment` holds road crews' names and phone numbers: slim() drops it at collection and nothing here may read it.
"""
import math
import re
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import closures
import or_incidents
import wa_alerts

KEEP = ("ID", "RoadwayName", "DirectionOfTravel", "LastUpdated", "StartDate", "PlannedEndDate", "LanesAffected", "Latitude", "Longitude",
        "LatitudeSecondary", "LongitudeSecondary", "EventType", "EventSubType", "IsFullClosure", "Severity", "RecurrenceSchedules")
WAY = {"North": "northbound", "South": "southbound", "East": "eastbound", "West": "westbound"}
SOON_DAYS = 7     # work or a closure that starts later than this is not on the page yet
PASSING_DAYS = 3  # a crash or hazard without an end time that Idaho 511 has not touched for longer is left out
UNSURE_DAYS = 30  # a full closure without an end time, untouched for longer, is quoted but never the headline
TOP_HOURS = 48    # an older crash or hazard is listed, but not at the top of the page
FEED_TZ = ZoneInfo("America/Boise")  # the schedule's dates are Mountain wall time (always marked -07:00, in summer too); its hours are local
PACIFIC_LAT = 45.42  # Idaho north of the Salmon River near Riggins is on Pacific time
DAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
_WAYS = re.compile(r"\s+(?:(?:north|south|east|west)bound|[NSEW]B)$", re.I)


def slim(rows):
    """The feed as we keep it (collect.py): the fields the pages use. No crew comments, no geometry, no sentence with a phone number."""
    return [dict({k: r.get(k) for k in KEEP}, Description=or_incidents.plain(r.get("Description"))) for r in rows]


def _epoch(x):
    return datetime.fromtimestamp(x, timezone.utc) if isinstance(x, (int, float)) and x > 0 else None


def _wall(s):
    """'9/17/2026 8:00:00 AM-07:00' -> that Mountain wall time."""
    return datetime.strptime(re.sub(r"[-+]\d\d:\d\d$", "", s).strip(), "%m/%d/%Y %I:%M:%S %p").replace(tzinfo=FEED_TZ) if s else None


def _clock(s):
    """'21:00:00' or '21:00' -> seconds after midnight; anything else raises ValueError (the schedule is then unreadable)."""
    m = re.fullmatch(r"\s*(\d{1,2}):(\d\d)(?::(\d\d))?\s*", s)
    if not m or int(m.group(1)) > 24:
        raise ValueError(s)
    return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + int(m.group(3) or 0)


def _day_on(names, day):
    """Is weekday `day` (0 = Monday) among the schedule's day names ('Monday' or 'Mon')? Unknown names raise ValueError."""
    keys = {str(x).strip()[:3].lower() for x in names}
    if not keys <= {d[:3].lower() for d in DAYS}:
        raise ValueError(names)
    return DAYS[day][:3].lower() in keys


def running(r, now, tz, named_zone=True):
    """Is the event on at `now` by its own schedule? True, False, or None when the schedule can't be read.
    The hours are in the zone its sentence names ("8:00 PM PT"), else the pass's (named_zone=False: always `tz`; Arizona keeps
    MST all year, so an 'MT' in ADOT's words is not Boise's time). A window that ends before it starts runs past midnight."""
    start, end = _epoch(r.get("StartDate")), _epoch(r.get("PlannedEndDate"))
    if (start and now < start) or (end and now >= end):
        return False
    plans = [x for x in r.get("RecurrenceSchedules") or [] if isinstance(x, dict)]
    if not plans:
        return True
    zone = named_zone and re.search(r"\b[AP]M ([PM])T\b", r.get("Description") or "")
    here = now.astimezone({"P": ZoneInfo("America/Los_Angeles"), "M": FEED_TZ}[zone.group(1)] if zone else tz)
    sec = here.hour * 3600 + here.minute * 60 + here.second
    try:
        for x in plans:
            a, b = _wall(x.get("StartDate")), _wall(x.get("EndDate"))
            if (a and now < a) or (b and now >= b):
                continue
            days = x.get("DaysOfWeek")
            today = _day_on(days, here.weekday()) if days else None
            yday = _day_on(days, (here.weekday() - 1) % 7) if days else None
            if not x.get("Times"):
                if today is not False:
                    return True
                continue
            for t in x["Times"]:
                lo, hi = _clock(t["StartTime"]), _clock(t["EndTime"])
                if lo <= hi and today is not False and lo <= sec <= hi:
                    return True
                if lo > hi and ((sec >= lo and today is not False) or (sec <= hi and yday is not False)):  # past midnight (21:00 to 05:00)
                    return True
    except (AttributeError, KeyError, TypeError, ValueError):
        return None
    return False


def rows(data, now, tz):
    """Every event that can matter to a driver now or within SOON_DAYS, with wa_alerts' keys plus "road" and "pts"."""
    out = []
    for r in data or []:
        msg = (r.get("Description") or "").strip()
        sev = r.get("Severity") or ""
        if sev not in ("", "None") and msg.startswith(sev + " "):  # the feed glues its severity on: "Minor Animal on Roadway on US-95"
            msg = msg[len(sev) + 1:].strip()
        road, kind = _WAYS.sub("", (r.get("RoadwayName") or "").strip()), r.get("EventType") or ""
        up, start, end = (_epoch(r.get(k)) for k in ("LastUpdated", "StartDate", "PlannedEndDate"))
        pts = [(r.get(a), r.get(b)) for a, b in (("Latitude", "Longitude"), ("LatitudeSecondary", "LongitudeSecondary")) if r.get(a) and r.get(b)]
        if not msg or not road or not pts or (end and end <= now) or (start and start > now + timedelta(days=SOON_DAYS)):
            continue
        full = bool(r.get("IsFullClosure"))
        # "Road Construction on ramp from I-90 Westbound to SH-41. All lanes closed." But a full closure of the highway that names a ramp as its end stays
        if re.search(r"\bramps?\b", msg, re.I) and (not full or re.search(r"\bon (?:the )?(?:\w+[- ])?ramps?\b", msg, re.I) or wa_alerts.ramp_only(msg)):
            continue
        if wa_alerts.amenity_only(msg):  # a closed rest area or weigh station, even under the full-closure flag, is not the road
            continue
        if re.search(r"Mon, Tue, Wed, Thu, Fri, Sat, Sun: Paused all day", msg):  # a project on hold
            continue
        work = kind == "roadwork"
        if not work and not full and not end and not (up and now - up <= timedelta(days=PASSING_DAYS)):
            continue
        on = running(r, now, tz)
        m = re.match(r"(.{3,60}?)\s+on\s+" + re.escape(r["RoadwayName"].strip()), msg)
        cat = re.sub(r"\s+", " ", m.group(1)) if m else {"roadwork": "Road work", "closures": "Closure", "accidentsAndIncidents": "Incident"}.get(kind, "Alert")
        cat = cat[:1].upper() + cat[1:].lower()
        later = on is False
        out.append({"cat": ("Planned closure" if start and start > now else "Closure at set hours") if full and later else cat,
                    "type": kind, "msg": msg, "closed": full and not later,
                    # quoted, never the headline: hours we can't read, or an old closure that Idaho 511 left without an end
                    "planned": work or (full and (on is None or (not end and not (up and now - up <= timedelta(days=UNSURE_DAYS))))),
                    "later": later, "full": full, "way": wa_alerts.way_said(WAY.get(r.get("DirectionOfTravel") or "", ""), msg), "road": road, "pts": pts, "updated": up,
                    "impact": "" if not later else "not started yet" if start and start > now else "not active right now by its schedule"})
    return out


def span(pts, road, km):
    """(low, high) miles from the summit, or None when the event is not on this stretch. One end outside: up to that end of the stretch.
    Both ends outside, on opposite sides: all of it."""
    got = reach(pts, road, km)
    return got[:2] if got else None


def reach(pts, road, km):
    """span() plus the ends of the stretch the event runs on past: (low, high, past), past = (first end, second end) as booleans.
    A point counts as past an end only when that end is the nearest point of the stretch to it, not when it lies beside the road."""
    on, out = [], []
    for y, x in pts:
        d, m = min((km(y, x, a, b), m) for m, a, b in road)
        if d <= wa_alerts.POINT_KM:
            on.append(m)
        else:
            out.append((y, x))
    (m0, *a), (m1, *b) = road[0], road[-1]
    side = [m0 if km(*q, *a) < km(*q, *b) else m1 for q in out]
    if not on and (len(side) < 2 or side[0] == side[1]):
        return None
    if not on:  # past both ends, not two points beside the road: the straight line between them is longer than the stretch's own
        if km(*out[0], *out[1]) < km(*a, *b):
            return None
    near = [min(range(len(road)), key=lambda i: km(*q, *road[i][1:])) for q in out]
    past = (0 in near, len(road) - 1 in near)
    return min(on + side), max(on + side), past


def on_pass(p, found_rows, road, now, km, same):
    """The events on this pass's stretch, in the shape of wa_alerts.on_pass(): closures first, then nearest to the summit."""
    spec, name, out = p["idaho_road"], p["name"].split(" (")[0], []
    for r in found_rows:
        got = reach(r["pts"], road, km) if same(r["road"], p["route"]) else None
        if got:
            mp = got[:2]
            # where it runs on past our stretch, named by the place there ("4 mi west of the summit to past Kooskia"), not cut at our end
            # (the P3 of 2026-12-21: ODOT's US 26 closure read '4 to 17 mi east' where our stretch stopped). Idaho 511 lists Idaho only,
            # so a stretch that ends at a state line has nothing past it.
            past = tuple(end if hit and not re.search(r"\bline$", end) else "" for hit, end in zip(got[2], (spec["from"], spec["to"])))
            out.append(dict(r, mp=mp, past=past, off=max(mp[0], -mp[1], 0),
                            old=not (r["updated"] and now - r["updated"] <= timedelta(hours=TOP_HOURS))))
    out.sort(key=lambda r: (not r["closed"], not r["full"], r["planned"], r["off"]))
    return {"rows": out, "ref": 0, "sides": tuple(spec.get("sides") or ("west", "east")), "dot": "Idaho 511", "report": "road report",
            "anchor": spec.get("anchor") or "the summit", "name": name, "route": p["route"],
            "road": f'{p["route"]} between {spec["from"]} and {spec["to"]}'}


MI_KM = 1.609344
_DOT = re.compile(r"(\w*)\.(?:\s|$)")
_ABBR = {"st", "mt", "ft", "dr", "rd", "ave", "blvd", "jct", "hwy", "ln", "mi", "cr", "ck", "mtn", "pk", "n", "s", "e", "w", "m", "approx"}  # 'St. Maries', '7 p.m.' go on
_POINTS_ELSEWHERE = re.compile(r"[\s(,;-]*\b(?:detour|alternate route|alternative route|use|via|rerouted|onto|bypass)\b", re.I)
_NUM = r"\(?(\d+(?:\.\d+)?)\b(?!\.\d)\)?"
_MP = re.compile(r"\bM[MP] " + _NUM)
# a stretch's second end written as a bare number: 'MP 157 to 190', 'MP 4 - 13', 'between MP 59 and 64.5'. Only when the number ends
# the words ('.', ',', ';', ')', the end, or a direction / 'and' / 'near' ...), so never '- 2 miles', '- 3 days', '- 10 mph', '- 1/2 mile',
# '170th', and never farther than BARE_MI from the first milepost ('through 2027').
# 'MP 140 to 142: Road closed' and 'MP 140 - 150 due to rockslide' end too ('5:30' is a time, not an end).
_END_OK = r"(?=\s*(?:$|[,;.)(]|:(?!\d)|(?i:(?:north|south|east|west)bound|both|and|near|from|between|due)\b))"
_BARE_END = re.compile(r"\bM[MP] \(?(\d+(?:\.\d+)?)\)?\s*(?:(?i:to|through|thru)\s|[-\u2013]\s*)(?:M[MP] )?" + _NUM + _END_OK)
_BETWEEN_END = re.compile(r"\b(?i:between) M[MP] \(?(\d+(?:\.\d+)?)\)? (?i:and) (?:M[MP] )?" + _NUM + _END_OK)
BARE_MI = 120
# a milepost that is one end of a 'from A to B' / 'between A and B' stretch ('from MP 157 to Main St', 'from Riggins (MP 195) to ...')
_AT_MP = r"(?:M[MP] \(?\d[\d.]*\)?|[^.]*?\(M[MP] [^)]*\))"
_TIME = r"(?:\d{1,2}(?::\d\d)?\s*(?i:[ap]\.?m\b\.?)|(?i:noon|midnight))"
_DAY = (r"(?i:(?:mon|tues?|wed(?:nes)?|thu(?:rs?)?|fri|sat(?:ur)?|sun)(?:day)?\b\.?(?!\s*(?-i:[A-Z]))|(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may"
        r"|june?|july?|aug(?:ust)?|sept?(?:ember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\b\.?(?:\s+\d{1,2}(?:st|nd|rd|th)?\b)?)|\d{1,2}/\d{1,2}(?:/\d{2,4})?\b")
_WHEN = r"(?:" + _TIME + "|" + _DAY + ")"
# night work 'from 7 PM to 6 AM (MP 140)', days 'from Monday through Friday (MP 140)', dates 'from Jan 5 to Jan 9 (MP 140)'
_HOURS = re.compile(r"\b(?i:from|between)\s+" + _WHEN + r"\s+(?i:to|through|thru|until|and)\s+" + _WHEN)
_STRETCH = re.compile(r"\b(?i:from|between)\s+(?:" + _AT_MP + r"\s+(?:(?i:to|through|thru|and)\s+\S|[-\u2013]\s*[A-Z])|[^.]*?\s(?i:to|through|thru|and)\s+" + _AT_MP + ")")


def mileposts(where):
    """Idaho 511's mileposts in the event's own location words, as sorted numbers, and whether they name a stretch whose other end
    has no milepost ('from MP 157 to Main St'): then the one milepost is where it starts, not where it is."""
    found = [m[1] for m in _MP.finditer(where)] + [m[2] for rx in (_BARE_END, _BETWEEN_END) for m in rx.finditer(where)
                                                    if abs(float(m[2]) - float(m[1])) <= BARE_MI]
    mps = sorted({float(x) for x in found})
    # the hours or days keep their 'from': 'from Jan 5 to Jan 9 at Lucile (MP 203) to Riggins' is still a stretch
    return mps, len(mps) == 1 and bool(_STRETCH.search(_HOURS.sub(" from ", where)))


_GOES_ON = {"mon", "monday", "tue", "tues", "tuesday", "wed", "wednesday", "thu", "thur", "thurs", "thursday", "fri", "friday", "sat",
            "saturday", "sun", "sunday", "jan", "january", "feb", "february", "mar", "march", "apr", "april", "may", "jun", "june", "jul",
            "july", "aug", "august", "sep", "sept", "september", "oct", "october", "nov", "november", "dec", "december", "mp", "mm",
            "northbound", "southbound", "eastbound", "westbound", "both", "to", "at", "from", "until", "through", "and"}


def _time_ends(msg, m):
    """'7 p.m.' goes on ('until 7 p.m. Monday', '7 p.m. (MP 140)') but ends the sentence before a new capitalised one ('until 7 p.m. Also
    on SH-55 ...'), so another road's mileposts never join this event's."""
    if m[1].lower() != "m":
        return False
    nxt = re.match(r"\s*([A-Z][A-Za-z]*)", msg[m.end(1) + 1:])
    return bool(nxt) and nxt[1].lower() not in _GOES_ON


def located(msg):
    """The part of Idaho 511's sentence that says where the event is: its first sentence ('... (MP 67)', not 'All lanes closed.' or a
    second sentence about another road) and before any detour or other road it points to ('Detour via SH-55 (MP 5)' is not on the
    closed road). A word that opens the sentence ('Detour on US-95 ...') is its kind, not a pointer elsewhere."""
    msg = msg or ""
    end = next((m.end(1) for m in _DOT.finditer(msg) if m[1].lower() not in _ABBR or _time_ends(msg, m)), len(msg))
    cut = next((m.start() for m in _POINTS_ELSEWHERE.finditer(msg, 0, end) if msg[:m.start()].strip()), end)
    return msg[:cut]


def on_road(c, data, now, km, near, same):
    """Every event on a road page's route (corridors.json), matched by road name, in the page's order. near(points): 'near Caldwell',
    'Caldwell to Tuttle' or ''. US 95 crosses into Pacific time, so each event without a zone in its sentence gets the one of its place."""
    i, out = 0 if c.get("order") == "south-north" else 1, []
    for one in data or []:
        north = isinstance(one.get("Latitude"), (int, float)) and one["Latitude"] > PACIFIC_LAT
        for r in rows([one], now, ZoneInfo("America/Los_Angeles") if north else FEED_TZ):
            if same(r["road"], c["route"]):
                where = located(r["msg"])
                mp = _MP.search(where)
                mps, open_end = mileposts(where)
                stretch = f"mileposts {math.floor(mps[0])} to {math.ceil(mps[-1])}" if len(mps) > 1 and round(mps[0]) != round(mps[-1]) else ""
                # no page place: the mileposts Idaho 511's sentence gives, both ends of a stretch ('mileposts 334 to 340'), never the first
                # alone. An event with only its first point but a long stretch in its sentence is named by the stretch, not that point.
                one_end = len(r["pts"]) < 2 and len(mps) > 1 and (mps[-1] - mps[0]) * MI_KM > closures.LONG_KM
                # a stretch with one milepost ('from MP 157 to Main St') is not 'at milepost 157': no place, the agency's sentence says where
                spot = (stretch if one_end else near(r["pts"])) or stretch or (f"at milepost {mp[1]}" if mp and not open_end else "")
                out.append(dict(r, spot=spot, at_words=spot if not spot.startswith(("at milepost", "mileposts ")) else "",  # its sentence names the direction and mileposts
                                old=not (r["updated"] and now - r["updated"] <= timedelta(hours=TOP_HOURS))))
    return sorted(out, key=lambda r: min(q[i] for q in r["pts"]))
