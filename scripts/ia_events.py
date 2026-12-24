"""Iowa DOT's closures and crashes on the Iowa road pages (OWNER D48, 2026-12-24).

Source: Iowa DOT's open data, not 511ia.org's map. The owner named data.iowa.gov's 'Iowa 511' set ('Iowa Department of
Transportation 511 feature layer. Updated every 10 minutes', CC BY 4.0) and its 'event extents' set. data.iowa.gov's old
Socrata API answers 404 since that portal moved (2026-12-24); the same two layers are published by Iowa DOT itself on its
data portal data.iowadot.gov (item '511 Traveler Information Events - Iowa', same description word for word, and '511 Traveler
Information Event Lines - Iowa'), licensed CC BY 4.0, keyless ArcGIS feature services. Iowa DOT's GIS terms (iowadot.gov
terms of use, 'CC BY + Terms of Use for Data', effective 2026-06-19): copy and build upon for any purpose with credit to
Iowa DOT as the data source.

  POINTS_URL, EXTENTS_URL      what collect.py asks (two GETs per collect, ~15 min apart: never faster than the 10-minute update)
  slim_points(d), slim_extents(d)  the answers as we keep them: Iowa DOT's own event words; never Desc0/Desc1 or 'descriptions'
                               (they carry crew offices and phone numbers), and any sentence with a phone, email or contact dropped
  rows(points, extents, c, segs, now)  the closures and crashes on one road page's route, place-named from Iowa DOT's own
                               winter-segment places, in road order
  highways(points, now)        the interstate, US and Iowa routes with a full closure or crash now, for the Iowa hub's
                               statewide list (rows() per route), and how many other events there are on highways and on
                               city and county streets (counted only)

Extents: interstate, US and Iowa highways (one GET; 'Route LIKE I-%' only until 2026-12-24 12:xxZ, when the hub's list began:
US 18 was blocked east of Clear Lake in the blizzard, ~256 KB answer, kept as two ends per event).
A closure with Iowa DOT's own working hours ('Closed due to road construction. Working hours are 07:00 AM to 12:00 PM.') is
listed with those hours and never makes a headline ('closed' False): it is closed only within them.

First real one (2026-12-24 10:2xZ): 'I-35: Blocked due to winter storm.' both ways, extent 42.013 N (Ames) to 43.499 N (the
Minnesota line), while the winter report marked the same stretch 'Route impassable'.
"""
import re
from datetime import datetime, timezone
from urllib.parse import urlencode
from zoneinfo import ZoneInfo

from or_incidents import _PRIVATE

_BASE = "https://services.arcgis.com/8lRhdTsQyJpO52F1/arcgis/rest/services"
_POINT_FIELDS = "ID,Route,STYLE,Priority,phrase,cause,msg0,IssueDate,IssueTime,UpdateDate,UpdateTime,ExpireDate,ExpireTime,linktxt"
POINTS_URL = f"{_BASE}/CARS511_Iowa_View/FeatureServer/0/query?" + urlencode(
    {"where": "1=1", "outFields": _POINT_FIELDS, "returnGeometry": "true", "outSR": "4326", "geometryPrecision": "5", "f": "json"})
EXTENTS_URL = f"{_BASE}/511_IA_Event_Lines_View/FeatureServer/0/query?" + urlencode(
    {"where": "Route LIKE 'I-%' OR Route LIKE 'US %' OR Route LIKE 'IA %'", "outFields": "ID,Route,direction,STYLE", "returnGeometry": "true", "outSR": "4326",
     "geometryPrecision": "4", "f": "json"})
CREDIT_HTML = ('Iowa DOT / Iowa 511 open data (<a href="https://data.iowadot.gov/">data.iowadot.gov</a>, '
               '<a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>)')
CT = ZoneInfo("America/Chicago")  # Iowa DOT's UpdateDate/ExpireDate are Central, no offset
WAYS = {"NB": "northbound", "SB": "southbound", "EB": "eastbound", "WB": "westbound"}
_ROUTE = re.compile(r"^(?P<route>(?:I|US|IA)[- ]\d+[A-Z]?)(?:\s+(?P<way>NB|SB|EB|WB))?$")
_FULL = re.compile(r"^(?:road )?(?:closed|blocked)$", re.I)  # not 'Lane Closed', 'Both Shoulders Closed', 'Exit Ramp ... Closed'
_HOURS = re.compile(r"\bWorking hours are ([^.]+?)\s*(?:\.|$)", re.I)
_CRASH = re.compile(r"\b(?:crash|accident|collision|jackknif\w*|rollover|disabled vehicle|stalled vehicle|vehicle fire|"
                    r"debris|spun out|in the ditch|incident)\b", re.I)


def clean(text):
    """Iowa DOT's message as text, no sentence with a phone number, an email or a contact ('Closeddue to' -> 'Closed due to')."""
    t = " ".join(re.sub(r"(?<=[a-z])due to\b", " due to", str(text or "")).split())
    return " ".join(s for s in re.split(r"(?<=[.!?])\s+", t) if s and not _PRIVATE.search(s))


def _ct(date, time, fmt):
    try:
        return datetime.strptime(f"{date} {time}", fmt).replace(tzinfo=CT).astimezone(timezone.utc).isoformat()
    except (TypeError, ValueError):
        return None


def slim_points(d):
    """One row per Iowa DOT event (the layer carries each twice: the second copy's message runs words together)."""
    out, seen = [], set()
    for f in d.get("features") or []:
        a, g = f.get("attributes") or {}, f.get("geometry") or {}
        if not a.get("ID") or a["ID"] in seen:
            continue
        seen.add(a["ID"])
        out.append({"id": a["ID"], "route": " ".join(str(a.get("Route") or "").split()), "style": a.get("STYLE") or "",
                    "prio": a.get("Priority"), "phrase": " ".join(str(a.get("phrase") or "").split()),
                    "cause": re.sub(r"^due to\s+", "", " ".join(str(a.get("cause") or "").split()), flags=re.I).rstrip(". "), "msg": clean(a.get("msg0")),
                    "updated": _ct(a.get("UpdateDate"), a.get("UpdateTime"), "%m/%d/%Y %I:%M %p"),
                    "expires": _ct(a.get("ExpireDate"), a.get("ExpireTime"), "%Y%m%d %H%M%S"),
                    "link": a.get("linktxt") if str(a.get("linktxt") or "").startswith("https://") else None,
                    "lon": g.get("x"), "lat": g.get("y")})
    return {"error": d.get("error"), "events": out}


def slim_extents(d):
    """Each interstate event's extent as its two ends (the polyline itself is ~290 KB and pages need only where it starts and stops)."""
    out = []
    for f in d.get("features") or []:
        a, paths = f.get("attributes") or {}, (f.get("geometry") or {}).get("paths") or []
        pts = [p for path in paths for p in path]
        if a.get("ID") and pts:
            out.append({"id": a["ID"], "route": " ".join(str(a.get("Route") or "").split()), "dir": a.get("direction") or "",
                        "a": pts[0][:2], "b": pts[-1][:2]})
    return {"error": d.get("error"), "extents": out}


def _when(s):
    try:
        return datetime.fromisoformat(s) if s else None
    except ValueError:
        return None


def place(lo, hi, segs, tol=0.03):
    """A closure from key lo to key hi (latitude or longitude in road order) named by Iowa DOT's own winter-segment places:
    the segment that starts within tol degrees (~3 km) of lo gives its first place, the one ending near hi its last.
    ('Exit 111 (near Ames)', 'the Minnesota Border'). '' when either end is not at a segment boundary."""
    starts = [(abs(s["lo"] - lo), s["ends"][0]) for s in segs if s.get("ends")]
    stops = [(abs(s["hi"] - hi), s["ends"][1]) for s in segs if s.get("ends")]
    a, b = min(starts, default=(9, "")), min(stops, default=(9, ""))
    if a[0] > tol or b[0] > tol or not a[1] or not b[1]:
        return ""
    return a[1] if a[1] == b[1] else f"{a[1]} to {b[1]}"


def within(key, segs):
    """A point event (a stall, a crash) with no extent: 'between A and B', the Iowa DOT winter segment it lies on; '' when none."""
    for s in segs:
        if s.get("ends") and s["lo"] <= key <= s["hi"]:
            return f"between {s['ends'][0]} and {s['ends'][1]}"
    return ""


def _live(ev, now):
    exp = _when(ev.get("expires"))
    return ev.get("style") != "future_event" and not (exp and exp < now)


def _counts(ev):
    """(full closure, crash or incident) by Iowa DOT's phrase, cause and message."""
    words = f'{ev.get("phrase")} {ev.get("cause")} {ev.get("msg")}'
    return bool(_FULL.match(ev.get("phrase") or "")), bool(_CRASH.search(words))


def highways(points, now):
    """For the Iowa hub: ([route labels as Iowa DOT's winter report spells them: 'I-35', 'US 18', 'IA 92'] that have a full
    closure or a crash now, in I / US / IA and number order), other events on those highways (lane, shoulder and ramp closures,
    road work, limits), events on city and county streets ('SW 2nd St', 'Union Rd'). None when the list did not load."""
    if not points or points.get("error") or "events" not in points:
        return None
    hot, other, streets = set(), 0, 0
    for ev in points["events"]:
        if not _live(ev, now):
            continue
        m = _ROUTE.match(ev.get("route") or "")
        if not m:
            streets += 1
            continue
        full, crash = _counts(ev)
        if full or crash:
            hot.add(m["route"].replace("I ", "I-"))
        else:
            other += 1
    kinds = {"I": 0, "US": 1, "IA": 2}
    order = sorted(hot, key=lambda r: (kinds.get(re.split(r"[- ]", r)[0], 3), int(re.sub(r"\D", "", r) or 0), r))
    return order, other, streets


def rows(points, extents, c, segs, now):
    """Iowa DOT's full closures and crashes on the page's route, one row per event (both directions together), in road order:
    {what, cause, way, where, updated, link, key, closed, hours}; and how many other events (road work, lane closures). segs: build_site.iowa_segments() rows with lo/hi/ends. Events Iowa DOT
    marks 'future_event' or whose expiry has passed are left out; lane, shoulder and ramp closures and road work are counted only."""
    at = "lon" if c.get("order") == "lon" else "lat"
    ext = {}
    for x in (extents or {}).get("extents") or []:
        m = _ROUTE.match(x["route"])
        if m and m["route"].replace(" ", "-") == c["route"]:
            ext.setdefault(x["id"], []).append(x)
    out, other = {}, 0
    for ev in (points or {}).get("events") or []:
        m = _ROUTE.match(ev.get("route") or "")
        if not m or m["route"].replace(" ", "-") != c["route"]:
            continue
        if not _live(ev, now):
            continue
        closed, crash = _counts(ev)
        if not (closed or crash):
            other += 1
            continue
        base = ev["id"]
        mine = [x for k, v in ext.items() if base.startswith(k) for x in v]
        i = 0 if at == "lon" else 1
        keys = [p[i] for x in mine for p in (x["a"], x["b"])] or [ev.get(at)]
        keys = [k for k in keys if isinstance(k, (int, float))]
        if not keys:
            continue
        lo, hi = min(keys), max(keys)
        ways = {x["dir"].lower() for x in mine if x["dir"]} or ({WAYS[m["way"]]} if m["way"] else set())
        way = "both ways" if len(ways) > 1 else next(iter(ways), "")
        key = (ev.get("phrase"), ev.get("cause"), round(lo, 2), round(hi, 2))
        if key in out:
            continue
        hours = _HOURS.search(ev.get("msg") or "")
        out[key] = {"what": ev.get("phrase") or "", "cause": ev.get("cause") or "", "way": way,
                    "where": place(lo, hi, segs) if mine else within(lo, segs), "updated": _when(ev.get("updated")), "link": ev.get("link"),
                    "key": lo, "closed": closed and not hours, "hours": hours.group(1) if hours else ""}
    return sorted(out.values(), key=lambda r: r["key"]), other
