"""State road-condition hubs from Iowa DOT's Midwest winter road conditions (OWNER D51, 2026-12-25).

Source: Iowa DOT's ArcGIS item 'Winter Road Conditions - Midwest Region' (c8475c490fd24aee8bdbbe5b2c0392c4), licensed CC BY 4.0
plus Iowa DOT's GIS Data Terms of Use; it credits each state DOT, says it is "for reference only" and points to each state's own
511 site (docs/discovery/midwest-road-conditions-2026-12-25.md). One keyless GET per collect, only the states in STATES, no
geometry (Kansas: ~1,030 rows, ~300 KB as Iowa DOT sends it, ~40 KB as we keep it).

What the copy holds, and how a page must read it:
  - HEADLINE / DESCRIPTION are the state's own words; ROAD_CONDITION is Iowa DOT's 0-3 remap (it puts Kansas 'Icy Spots' with
    the normal roads and 'Road Closed' with the blanks), so the class comes from the words (level()), never from the number.
  - STATUS 'ACTIVE-CURRENT' only is a report; 'INACTIVE-STALE', 'ACTIVE-STALE' and blank rows are 'no current report', never clear.
  - FMEDATA_READ is when Iowa DOT's copy last read the row. A row read much earlier than the state's newest read (COPY_GAP) has
    dropped out of Iowa DOT's reading: on 2026-12-25 04:1xZ three Kansas I-70 rows still said 'Road Closed' from 12-23 16:12Z,
    last read 12-23, while the other 167 were read minutes before. Such rows are 'no current report', never a closure.
  - REPORT_UPDATED is the state's report time for Kansas (and Nebraska); for WI, SD, MO and IL it is Iowa DOT's read time, so a
    page names it only where STATES says it is the agency's.
  - One GET per state (url(st), our file STATES[st]["file"]): the service sends at most 2,000 rows and KS+WI+SD+NE are ~4,100.

  url(st)                what collect.py asks for one state (URL: Kansas)
  slim(d)                the answer as we keep it: {"rows": [not normal], "calm": [normal, counted], "per_state": {state: {...}}}
  level(words)           a state's words -> ('closed' | 'notravel' | 'heavy' | 'light' | 'mostly' | 'slick' | 'normal' | 'unknown')
  statewide(d, state, now)  one state's hub summary: classes, rows worst first, counts of rows with no current report;
                         "stalled" when Iowa DOT's newest read of the state is older than COPY_STALE (never for "via" states)
"""
import json
import os
import re
from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode
from zoneinfo import ZoneInfo

import oh_ohgo  # its clean(): the private-sentence filter reviewed for Ohio (D54)

STATES = {  # state code -> Iowa DOT's SOURCE value, the state's own site, whether REPORT_UPDATED is the agency's time, our file,
    # and the state's own disclaimer (OWNER D52: WI, SD, NE from Iowa DOT's copy; credit Iowa DOT and the state DOT, link its 511 site)
    "KS": {"source": "Kansas DOT", "agency": "KDOT", "full": "Kansas Department of Transportation",
           "link": "https://www.kandrive.gov/", "site": "kandrive.gov", "own_time": True, "file": "midwest_roads.json"},
    "WI": {"source": "Wisconsin DOT", "agency": "WisDOT", "full": "Wisconsin Department of Transportation",
           "link": "https://511wi.gov/", "site": "511wi.gov", "own_time": False, "file": "midwest_wi.json",
           # WisDOT Legal notices, 'Warranties and accuracy of data' (read 2026-12-25)
           "disclaimer": ('WisDOT provides its information on an “as is” basis: “no warranty, expressed or implied, is made '
                          'regarding accuracy, adequacy, completeness, legality, reliability or usefulness” '
                          '(<a href="https://www.wisconsindot.gov/Pages/global-footer/Legal-notices.aspx">WisDOT legal notices</a>).')},
    "SD": {"source": "South Dakota DOT", "agency": "SDDOT", "full": "South Dakota Department of Transportation",
           "link": "https://www.sd511.org/", "site": "sd511.org", "own_time": False, "file": "midwest_sd.json",
           # no SD511 terms or disclaimer found (docs/research/state-terms-2026-11-27.md; searched again 2026-12-25)
           "disclaimer": "SD511 publishes no terms of use or disclaimer that we could find; SDDOT’s own sd511.org is the authority."},
    "NE": {"source": "Nebraska DOT", "agency": "NDOT", "full": "Nebraska Department of Transportation",
           "link": "https://511.nebraska.gov/", "site": "511.nebraska.gov", "own_time": True, "file": "midwest_ne.json",
           # NDOT Policies and Disclaimers, 'File Download and Use Disclaimer' (read 2026-12-25)
           "disclaimer": ('NDOT “expressly disclaims warranty of any type for such information” '
                          '(<a href="https://dot.nebraska.gov/policies-and-disclaimers/">NDOT policies and disclaimers</a>).')},
}
# OWNER D53 (2026-12-25): Illinois from IDOT's own public ArcGIS layer, not Iowa DOT's copy (6 h late with one word; see
# docs/discovery/il-mo-road-conditions-2026-12-25.md). 410 rows, one per maintenance section or route-in-county, IDOT's 4 words
# (Clear; Partly / Mostly Covered with ice or snow; Covered with ice or snow). No time per row: the layer's lastEditDate (IDOT
# rewrites the whole layer: 06:13Z, 10:13Z and 10:21Z on 2026-12-25) is every row's time, from a second small GET (META_FILES).
_IDOT = "https://services2.arcgis.com/aIrBD8yn1TDTEXoz/arcgis/rest/services/IL_DOT_Winter_Road_Conditions_/FeatureServer/2"
STATES["IL"] = {"source": "IDOT", "agency": "IDOT", "full": "Illinois Department of Transportation",
                "link": "https://www.gettingaroundillinois.com/", "site": "gettingaroundillinois.com", "own_time": False,
                "file": "midwest_il.json", "meta_file": "midwest_il_layer.json", "via": "idot", "unit": "road section",
                "words": {"normal": "clear"},  # IDOT's own word for its best class
                "url": _IDOT + "/query?" + urlencode({"where": "1=1", "outFields": "DIST,WrcMntSectionName,COUNTY_NAM,Condition",
                                                       "returnGeometry": "false", "resultRecordCount": "2000", "f": "json"}),
                "meta_url": _IDOT + "?f=json",
                "stale": timedelta(hours=3),  # IDOT rewrites it every few minutes: 3 h without one = stalled, no current report
                "item": "https://www.arcgis.com/home/item.html?id=4120fe1943d9414bba20756391aa13d9",
                # the item's own licence field: IDOT's no-warranty disclaimer, read 2026-12-25
                "disclaimer": ('IDOT says its GIS data “lack the accuracy required for site-specific uses” and that it makes '
                               '“no representation, guarantee, or warrant” about them.')}
# OWNER D54 Missouri (build 1, 2026-12-26): MoDOT's own public map service, not Iowa DOT's copy (955 of 987 MO rows stale on
# 12-25). 'Winter Road Conditions' (MapServer/26) = the 4 disjoint WRC levels, 1,164 lines, DATA_ID + MoDOT's code, no names and
# no time (hasLastEditTime false): names come from config/mo-segments.json (scripts/mo_names.py), the time is our read.
# Closures: one MapServer 'find' over 'Traffic Impact Closed Line' (13), 'Flood Closed Line' (14) and 'Winter Weather Closed
# Line' (17); its dates are Central time without a zone. LAST_CHANGED_USER / LOC_LAST_CHANGED_USER (staff ids) are never kept.
# Terms: Missouri data policy (mo.gov/data-policy, read 2026-12-25/26): reuse with its disclaimer. Codes: modot.org/winter-road-conditions.
_MODOT = "https://mapping.modot.org/arcgis/rest/services/TravelerInformation/TravelerInformationMod/MapServer"
MO_TZ = ZoneInfo("America/Chicago")
MO_SEV = {"MOSTLY CLEAR": 1}  # safeguard only: 'mostly clear' has its own class (after 'partly covered') since 2026-12-27
# Q5 Missouri P3 (2026-12-27): MoDOT's 'mostly clear' (a small ribbon of snow, 50-75% clear) is its own class, amber like
# 'wet or slippery', never the red snow/ice of 'partly covered' (50-75% covered) and 'covered'.
MO_LEVEL = {"CLEAR": "normal", "MOSTLY CLEAR": "mostly", "PARTLY COVERED": "light", "COVERED": "heavy", "CLOSED": "closed"}
STATES["MO"] = {"source": "MoDOT", "agency": "MoDOT", "full": "Missouri Department of Transportation",
                "link": "https://traveler.modot.org/map/", "site": "traveler.modot.org", "own_time": False,
                "file": "midwest_mo.json", "closures_file": "midwest_mo_closed.json", "via": "modot", "unit": "road section",
                "no_time": True,  # MoDOT's map data carries no report time: pages give our read time and say so
                "words": {"normal": "clear", "mostly": "mostly clear", "light": "partly covered", "heavy": "covered"},
                "labels": {"light": "Snow or ice on parts of some roads",
                           "mostly": "Mostly clear, a small ribbon of snow on some roads"},  # MoDOT's own definition
                "url": _MODOT + "/26/query?" + urlencode({"where": "1=1", "outFields": "DATA_ID,ROAD_COND_CODE",
                                                          "returnGeometry": "false", "resultRecordCount": "2000", "f": "json"}),
                "closures_url": _MODOT + "/find?" + urlencode({"searchText": "CLOSED", "searchFields": "LEVEL_OF_IMPACT_CODE",
                                                               "contains": "false", "layers": "13,14,17",
                                                               "returnGeometry": "false", "f": "json"}),
                "item": _MODOT + "/26",
                # review: 937 of the 1,164 route names come from Iowa DOT's CC BY 4.0 copy (config/mo-segments.json)
                "names": ('Road and place names are our labels: routes matched from Iowa DOT’s <a href="'
                          'https://www.arcgis.com/home/item.html?id=c8475c490fd24aee8bdbbe5b2c0392c4">Winter Road Conditions - '
                          'Midwest Region</a> open data (<a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>) '
                          'and MoDOT’s road layer, towns and counties from MoDOT’s map layers.'),
                # MoDOT's own definitions (modot.org/winter-road-conditions, read 2026-12-26)
                "legend": ("MoDOT’s words: <strong>mostly clear</strong> = lanes mostly clear with a small ribbon of snow (50–75% "
                           "clear); <strong>partly covered</strong> = 50–75% covered, snow or ice on significant portions; "
                           "<strong>covered</strong> = 75–100% covered (<a href=\"https://www.modot.org/winter-road-conditions\">"
                           "MoDOT winter road conditions</a>)."),
                # Missouri data policy, 'Source Data' (mo.gov/data-policy): the first sentence verbatim, the rest in short
                "disclaimer": ('This data “has been modified for use from its original source, which is the State of Missouri.” '
                               'The State of Missouri makes no representations or warranties about its completeness, accuracy, '
                               'timeliness or content; it may change as updates are made, and anyone relying on it does so at '
                               'their own risk (<a href="https://mo.gov/data-policy">Missouri data policy</a>).')}
_MO_NAMES = None
_MO_CASE = {"Dekalb": "DeKalb", "Mcdonald": "McDonald", "St. Francois": "St. Francois", "Ste. Genevieve": "Ste. Genevieve"}


def mo_names():
    """config/mo-segments.json's segments (DATA_ID -> level, route, counties, from, to), read once."""
    global _MO_NAMES
    if _MO_NAMES is None:
        here = os.path.dirname(os.path.abspath(__file__))
        with open(os.path.join(here, "..", "config", "mo-segments.json")) as f:
            _MO_NAMES = json.load(f)["segments"]
    return _MO_NAMES


def _counties(cs):
    """['Newton', 'Jasper'] -> 'Newton and Jasper counties'; 'St. Louis City' is a city, not a county."""
    city = [c for c in cs if c == "St. Louis City"]
    cty = [_MO_CASE.get(c, c) for c in cs if c != "St. Louis City"]
    out = []
    if cty:
        out.append((", ".join(cty[:-1]) + " and " + cty[-1] if len(cty) > 1 else cty[0])
                   + (" counties" if len(cty) > 1 else " County"))
    if city:
        out.append("City of St. Louis")
    return " and ".join(out)


def mo_place(seg):
    """One MoDOT line as a page says where it is: 'Loma Linda to Sarcoxie (Newton and Jasper counties)'; 'near Rolla (Phelps
    County)' with one end named; the counties alone with none."""
    a, b = seg.get("from"), seg.get("to")
    cty = _counties(seg.get("counties") or [])
    if a and b and a != b:
        at = f"{a} to {b}"
    elif a or b:
        at = f"near {a or b}"
    else:
        return cty or "Missouri"
    return f"{at} ({cty})" if cty else at


def slim_modot(d, now=None):
    """MoDOT's lines as slim() keeps Iowa DOT's: lines that are not CLEAR in full (named from config/mo-segments.json), CLEAR
    lines counted per route. MoDOT gives no time: "read" is our read (now), said as such on the page."""
    now = (now or datetime.now(timezone.utc)).replace(microsecond=0).isoformat()
    names, rows, calm, n = mo_names(), [], {}, 0
    for f in d.get("features") or []:
        a = f.get("attributes") or {}
        code = " ".join(str(a.get("ROAD_COND_CODE") or "").upper().split())
        n += 1
        seg = names.get(str(a.get("DATA_ID"))) or {}
        route = seg.get("route") or "Road we could not name"
        head = code.capitalize() if code else ""
        if MO_LEVEL.get(code) == "normal":
            calm[route] = calm.get(route, 0) + 1
            continue
        rows.append({"st": "MO", "route": route, "seg": mo_place(seg) if seg else "Missouri", "head": head, "desc": "",
                     "upd": None, "read": now, "rank": seg.get("level"), "code": code})
    return {"rows": rows, "per_state": {"MO": {"total": n, "current": n, "read": now}},
            "calm": [{"st": "MO", "route": r, "read": now, "n": k, "upd": None} for r, k in calm.items()]}


_MO_DESG = {"IS": "I-{}", "US": "US {}", "MO": "MO {}", "RT": "Route {}"}
_MO_STATE = {*_MO_DESG, "RV"}  # RV: the I-70 express lanes in St. Louis are a state highway
_MO_WAY = {"N": "northbound", "S": "southbound", "E": "eastbound", "W": "westbound"}
_MO_TYPE = {"FLOODING": "flooding", "BRIDGE DAMAGE": "bridge damage", "BRIDGE CLOSED": "bridge closed",
            "UTILITY DAMAGE": "utility damage", "CRASH": "crash", "WINTER WEATHER": "winter weather"}


def _mo_title(w):
    """MoDOT's upper-case street words: 'SE BLUE PKWY' -> 'SE Blue Pkwy', 'BROADWAY TO IS44E' -> 'Broadway to IS44E'."""
    def one(x):
        m = re.fullmatch(r"IS(\d+)([NSEW])?", x)  # MoDOT's 'IS44E' -> 'I-44 E'
        if m:
            return f"I-{m.group(1)}" + (f" {m.group(2)}" if m.group(2) else "")
        if re.search(r"\d", x) or x in ("N", "S", "E", "W", "NE", "NW", "SE", "SW", "US", "MO", "IS"):
            return x
        return x.lower() if x in ("TO", "AT", "OF", "AND") else x.capitalize()
    return " ".join(one(x) for x in str(w or "").split())


def mo_road(desg, name):
    """('RT', 'N') -> 'Route N'; ('IS', '70') -> 'I-70'; a ramp, city street or county road in plain words."""
    name = " ".join(str(name or "").split())
    if desg in _MO_DESG:
        return _MO_DESG[desg].format(name)
    if desg == "CRD":
        return f"County Road {name}" if re.fullmatch(r"\d+[A-Z]?", name) else _mo_title(name)
    if desg == "RP":
        return f"Ramp, {_mo_title(name)}"
    if desg == "RV":
        return f"Express lanes, I-{name}" if re.fullmatch(r"\d+", name) else _mo_title(name)
    return _mo_title(name)


def _mo_time(s):
    """'12/7/2026 1:21:19 PM' (Central, no zone, as the find answer writes dates) -> ISO UTC; epoch ms too."""
    if isinstance(s, (int, float)):
        return _iso(s)
    try:
        return datetime.strptime(str(s).strip(), "%m/%d/%Y %I:%M:%S %p").replace(tzinfo=MO_TZ).astimezone(timezone.utc).isoformat()
    except ValueError:
        return None


_MO_PRIVATE = re.compile(r"\b\d{3}[-. ]\d{4}\b|\b[\w-]+(?:\.[\w-]+)*\.(?:org|com|gov|net|us|info)\b", re.I)  # 7-digit, bare domains


def _mo_sentence(t):
    """MoDOT's EXT_COMMENT without any sentence that holds a phone number, email or link."""
    parts = re.split(r"(?<=[.!?])\s+", oh_ohgo.clean(" ".join(str(t or "").split())) or "")
    return " ".join(p.strip() for p in parts if p.strip() and not _MO_PRIVATE.search(p)) or None  # as MoDOT wrote it (some all upper case): quoted, never re-cased


def slim_closures(d):
    """MoDOT's closed lines as we keep them: road, direction, county, MoDOT's type and sentence, since when; the two directions
    of one closure (MoDOT's OPPOSING_DATA_ID) as one row. No staff ids, no geometry."""
    if not isinstance(d, dict) or d.get("error") or not isinstance(d.get("results"), list):
        return {"error": str((d or {}).get("error") or "no results list")[:200]}
    rows, by_id = [], {}
    layer = {13: "traffic", 14: "flood", 17: "winter"}
    for x in d["results"]:
        a = x.get("attributes") or {}
        if str(a.get("LEVEL_OF_IMPACT_CODE") or "").upper() != "CLOSED" or str(a.get("STATUS_CODE") or "ACTIVE").upper() != "ACTIVE":
            continue
        desg = str(a.get("DESIGNATION") or "").upper()
        road = mo_road(desg, a.get("TRAVELWAY_NAME"))
        cty = _mo_title(a.get("COUNTY_NAME"))
        cty = "City of St. Louis" if cty == "St. Louis City" else _MO_CASE.get(cty, cty)
        typ = str(a.get("TYPE_CODE") or "").upper()
        way = _MO_WAY.get(str(a.get("DIRECTION") or "").upper())
        twin = by_id.get(a.get("OPPOSING_DATA_ID")) if a.get("OPPOSING_DATA_ID") else None
        if twin is not None:  # MoDOT's other direction of the same closure (review: never pair by road and county alone)
            if way and way not in twin["ways"]:
                twin["ways"].append(way)
            if a.get("DATA_ID") is not None:
                by_id[a["DATA_ID"]] = twin
            continue
        r = {"road": road, "state_road": desg in _MO_STATE, "county": cty, "kind": layer.get(x.get("layerId"), "traffic"),
             "type": _MO_TYPE.get(typ, " ".join(typ.lower().split()) or None), "ways": [way] if way else [],
             "text": _mo_sentence(a.get("EXT_COMMENT")), "since": _mo_time(a.get("START_DATE"))}
        if a.get("DATA_ID") is not None:
            by_id[a["DATA_ID"]] = r
        rows.append(r)
    return {"closures": rows}


FILES = {cfg["file"]: st for st, cfg in STATES.items()}  # one GET per state: Iowa DOT's service sends at most 2,000 rows
META_FILES = {cfg["meta_file"]: st for st, cfg in STATES.items() if cfg.get("meta_file")}
CLOSURE_FILES = {cfg["closures_file"]: st for st, cfg in STATES.items() if cfg.get("closures_file")}  # D54 Missouri
_BASE = ("https://services.arcgis.com/8lRhdTsQyJpO52F1/arcgis/rest/services/Midwest_Winter_Road_Conditions_View/"
         "FeatureServer/0/query?")
_FIELDS = "ROUTE_NAME,SEGMENT_NAME,HEADLINE,DESCRIPTION,REPORT_UPDATED,FMEDATA_READ,STATUS,SOURCE,ROUTE_RANK"


def url(st):
    """One state's rows (Wisconsin ~1,300, the most; the service's cap is 2,000); Illinois from IDOT's own layer."""
    if STATES[st].get("url"):
        return STATES[st]["url"]
    return _BASE + urlencode({"where": f"SOURCE = '{STATES[st]['source']}'", "outFields": _FIELDS,
                              "returnGeometry": "false", "resultRecordCount": "2000", "f": "json"})


URL = url("KS")
ITEM = "https://www.arcgis.com/home/item.html?id=c8475c490fd24aee8bdbbe5b2c0392c4"
CREDIT_HTML = ('Iowa DOT’s <a href="' + ITEM + '">Winter Road Conditions - Midwest Region</a> open data '
               '(<a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>)')
COPY_GAP = timedelta(hours=2)  # Iowa DOT re-reads every row about every 10 minutes; 2 h behind the newest = dropped out
# Iowa DOT's newest read of a state 3 h before our check = its copy of that state stalled: every row 'no current report'. Live
# 2026-12-27 22:1xZ: the Kansas copy's newest read was 12-23 19:31Z, so /states/kansas/ headed 'Closed roads reported' from a
# four-day-old I-70 'Road Closed' (KDOT's 12-23 report). COPY_GAP alone never caught it: the row was the newest read itself.
COPY_STALE = timedelta(hours=3)

CLASSES = [("closed", "closed", "closed"), ("notravel", "travel not advised", "closed"),
           ("heavy", "snow or ice covering the road", "snowice"),
           ("light", "partly covered or icy spots", "snowice"),
           ("mostly", "mostly clear", "caution"),  # MoDOT only: lanes mostly clear with a small ribbon of snow
           ("slick", "wet or slippery", "caution"), ("normal", "normal or dry", "clear")]
ORDER = [k for k, *_ in CLASSES[:-1]] + ["unknown", "normal"]
LEVEL_OF = {k: lv for k, _, lv in CLASSES}


def level(words):
    """A state's road words -> class key. Kansas (CARS) words seen 2026-12-25: 'Icy Spots', 'Partially Covered With Snow',
    'Partially Covered With Slush', 'Partially Covered With Mixed Snow Ice Or Slush', 'Partially Covered With Ice', 'Road
    Closed'. Words we can't place are 'unknown', never normal."""
    t = " ".join(str(words or "").lower().split())
    if not t:
        return "unknown"
    if re.search(r"\b(?:road|roads|highway|route) (?:is )?closed\b|^closed\.?$|\bimpassable\b", t):
        return "closed"
    if re.search(r"travel (?:is )?not advised|no travel", t):
        return "notravel"
    if re.search(r"\b(?:completely|fully|totally) covered\b|\bsnow ?packed\b|\bpacked snow\b|\bcompacted\b"
                 r"|\b(?:snow|ice) covered\b|\bcovered with (?:snow|ice)\b|\bdrifting\b|\bblowing snow\b", t):
        return "light" if re.search(r"\bpartially|\bpartly", t) else "heavy"
    if re.search(r"\bpartially covered\b|\bpartly covered\b|\bicy spots?\b|\bspots of ice\b|\bscattered (?:snow|ice|slush)\b"
                 r"|\bslush\b|\bpatch(?:es|y)\b", t):
        return "light"
    if re.search(r"\bwet\b|\bslippery\b|\bfrost\b|\bdamp\b|\bslick\b", t):
        return "slick"
    if t == "covered":  # MoDOT's code: 75-100% covered (modot.org/winter-road-conditions)
        return "heavy"
    if t == "mostly clear":  # MoDOT's code: lanes mostly clear with a small ribbon of snow, never normal; amber, not red
        return "mostly"
    if re.fullmatch(r"(?:seasonal(?: roadway)? conditions|seasonal|dry|clear|normal|good|bare(?: and dry)?|dry pavement)\.?", t):
        return "normal"
    return "unknown"


def _iso(ms):
    try:
        return datetime.fromtimestamp(ms / 1000, timezone.utc).isoformat() if ms else None
    except (TypeError, ValueError, OverflowError, OSError):
        return None


def _words(v):
    """SDDOT's descriptions are codes ('scattered_wet'): shown as words ('scattered wet')."""
    return " ".join(str(v or "").replace("_", " ").split())


def slim(d):
    """Every row of the asked states without geometry; rows that are not reports kept as counts only, and normal rows as
    counts per route and read time in "calm" (Wisconsin has ~1,100 'Normal' rows: ~25 KB instead of ~250 KB)."""
    rows, per, calm = [], {}, {}
    if d.get("error"):
        return {"error": str(d["error"])[:200]}
    if any("WrcMntSectionName" in (f.get("attributes") or {}) for f in (d.get("features") or [])[:5]):
        return slim_idot(d)
    if any("ROAD_COND_CODE" in (f.get("attributes") or {}) for f in (d.get("features") or [])[:5]):
        return slim_modot(d)
    for f in d.get("features") or []:
        a = f.get("attributes") or {}
        st = next((k for k, s in STATES.items() if s["source"] == a.get("SOURCE")), None)
        if not st:
            continue
        p = per.setdefault(st, {"total": 0, "current": 0, "read": None})
        p["total"] += 1
        read = _iso(a.get("FMEDATA_READ"))
        if read and (not p["read"] or read > p["read"]):
            p["read"] = read
        if a.get("STATUS") != "ACTIVE-CURRENT":
            continue
        p["current"] += 1
        head, desc = _words(a.get("HEADLINE")), _words(a.get("DESCRIPTION"))
        upd = _iso(a.get("REPORT_UPDATED"))
        if level(head or desc) == "normal":
            k = (st, _words(a.get("ROUTE_NAME")), read[:16] + ":00+00:00" if read else None)  # read to the minute: rows group
            n, old = calm.get(k, (0, None))
            calm[k] = (n + 1, min(x for x in (old, upd) if x) if old or upd else None)  # the oldest report time among them
            continue
        rows.append({"st": st, "route": _words(a.get("ROUTE_NAME")), "seg": _words(a.get("SEGMENT_NAME")),
                     "head": head, "desc": desc,
                     "upd": upd, "read": read, "rank": a.get("ROUTE_RANK")})
    return {"rows": rows, "per_state": per,
            "calm": [{"st": st, "route": r, "read": t, "n": n, "upd": u} for (st, r, t), (n, u) in calm.items()]}


_IL_CASE = {"DEKALB": "DeKalb", "DUPAGE": "DuPage", "LASALLE": "LaSalle", "DEWITT": "DeWitt", "OFALLON": "O'Fallon"}


def _il_name(w):
    """IDOT's upper-case place -> 'Mt. Vernon', 'McLean', 'DeKalb', 'Mercer/Rock Island Co. Line', 'US 34 to IL 96 Lomax'."""
    def piece(z):
        if z.upper() in _IL_CASE:
            return _IL_CASE[z.upper()]
        if z.upper() in ("US", "IL", "I"):
            return z.upper()
        if re.fullmatch(r"MC[A-Z]+", z.upper()):
            return "Mc" + z[2:].capitalize()
        return z.capitalize()

    def one(x):
        if x.lower() in ("to", "of", "and", "at"):
            return x.lower()
        return "-".join("/".join(piece(z) for z in y.split("/")) for y in x.split("-"))
    return " ".join(one(x) for x in w.split())


def il_row(name, county=None):
    """IDOT's WrcMntSectionName -> (route, where): 'I 57 - EFFINGHAM (EFFINGHAM)' -> ('I-57', 'Effingham (Effingham County)');
    a numbered maintenance section '011 - ARLINGTON HEIGHTS (COOK) (I)' -> ('Maintenance section', 'Arlington Heights, no. 011
    (I) (Cook County)'): IDOT does not say which roads a section's row covers (its 'E' sections are Chicago expressways), so we
    name no highway class, and keep IDOT's (I) / (A) as written."""
    t = " ".join(str(name or "").split())
    kind = None
    m = re.search(r"\s*\((I|A)\)$", t)
    if m:
        kind, t = m.group(1), t[:m.start()]
    head, _, rest = t.partition(" - ")
    cm = re.search(r"\(([^()]+)\)$", rest or head)
    cty = (cm.group(1) if cm else county) or ""
    place = re.sub(r"\s*\([^()]+\)$", "", rest or "").strip()
    cty_w = f" ({_il_name(cty)} {'Counties' if '/' in cty else 'County'})" if cty else ""
    if re.fullmatch(r"[A-Z]?\d+[A-Z]?", head):  # a maintenance section number ('011', '211A', 'E14')
        return ("Maintenance section", f"{_il_name(place) or 'IDOT'}, no. {head}{f' ({kind})' if kind else ''}{cty_w}")
    head = re.sub(r"\s*\([^()]+\)$", "", head)  # 'IL 251 (WINNEBAGO)'
    r = re.match(r"^(I|US|IL)\s+(\d+(?:/\d+)?)\s*([A-Z])?$", head)
    route = f"{r.group(1)}-{r.group(2)}{r.group(3) or ''}" if r else _il_name(head)  # 'I 55 B' and 'I 55B': 'I-55B', as IDOT writes it
    return route, ((_il_name(place) + cty_w) if place else cty_w.strip(" ()") or "Illinois")


def slim_idot(d):
    """IDOT's layer as slim() keeps Iowa DOT's: rows that are not 'Clear' in full, 'Clear' rows counted per route. No row has a
    time ("read" None): statewide() takes IDOT's lastEditDate from the second file (edited=)."""
    rows, calm, n = [], {}, 0
    for f in d.get("features") or []:
        a = f.get("attributes") or {}
        n += 1
        route, where_ = il_row(a.get("WrcMntSectionName"), a.get("COUNTY_NAM"))
        head = _words(a.get("Condition"))
        if level(head) == "normal":
            calm[route] = calm.get(route, 0) + 1
            continue
        rows.append({"st": "IL", "route": route, "seg": where_, "head": head, "desc": "", "upd": None, "read": None,
                     "rank": None, "dist": a.get("DIST")})
    return {"rows": rows, "per_state": {"IL": {"total": n, "current": n, "read": None}},
            "calm": [{"st": "IL", "route": r, "read": None, "n": k, "upd": None} for r, k in calm.items()]}


def slim_meta(d):
    """IDOT's layer description -> {"edited": its lastEditDate}: when IDOT last rewrote the layer (every row's time)."""
    if d.get("error"):
        return {"error": str(d["error"])[:200]}
    ed = d.get("editingInfo") or {}
    return {"edited": _iso(ed.get("dataLastEditDate") or ed.get("lastEditDate"))}


_KIND = {"I": 0, "US": 1}
KEEP_UPPER = {"KS", "MO", "NE", "CO", "OK", "IA", "KTA", "US", "I", "K"}  # state codes and the Kansas Turnpike (KTA)
_LEAD = re.compile(r"^(?:[A-Z]{1,4}[- ]?\d+[A-Z]?)\s*[:,]\s*")  # 'STH 35, ' (WisDOT), 'SD46: ' (SDDOT), 'I-129, ' (NDOT)


def _route_key(route):
    """I- first, then US, then state routes; by number."""
    head = re.split(r"[- ]", route)[0]
    num = re.search(r"\d+", route)
    return (_KIND.get(head, 2), int(num.group()) if num else 9999, route)


def where(seg, route):
    """Iowa DOT's 'I-70, between LOGAN-GOVE CO. LINE and JCT.I70/CAMPUS RD.' -> 'Logan-Gove Co. Line to Jct. I70/Campus Rd.'
    A state that writes its places in mixed case (WisDOT, SDDOT, NDOT) keeps its own words, only the route in front taken off:
    NDOT's 'between Exit 401C: US 34; I 80 west and US 34; ...' has 'and' inside a place, so it is never split there."""
    t = re.sub(r"^" + re.escape(route) + r"\s*,\s*", "", seg).strip()
    t = _LEAD.sub("", t).strip()
    # a doubled 'to' is a typing slip in the place name (SDDOT 2026-12-28: 'Jct US385 at Wind Cave National Park to to Jct US16A');
    # other doubled words are real ('Jct US85 south south of Buffalo', NDOT's 'Z Z Road') and stay
    t = re.sub(r"(?<![\w-])(to)\s+to(?![\w-])", r"\1", t, flags=re.I)  # the source's own case (KDOT writes in capitals)
    if re.search(r"[a-z]", re.sub(r"\b(?:between|and)\b", "", t)):
        return t[:1].upper() + t[1:]
    m = re.match(r"between\s+(.+?)\s+and\s+(.+)$", t, re.I)
    ends = [m.group(1), m.group(2)] if m else [t]

    def one(y):
        if re.search(r"\d", y):  # route numbers as KDOT writes them ('I135', 'K260'); '61ST' -> '61st'
            return re.sub(r"(?<=\d)(ST|ND|RD|TH)\b", lambda m: m.group(1).lower(), y)
        if y.lower() in ("of", "and", "at", "to", "the"):
            return y.lower()
        if y.upper() in KEEP_UPPER:
            return y.upper()
        return re.sub(r"[a-z]", lambda c: c.group().upper(), y.lower(), count=1)  # '(tonganoxie)' -> '(Tonganoxie)'

    def word(w):
        return "/".join("-".join(one(y) for y in x.split("-")) for x in w.split("/"))

    def tidy(x):
        x = re.sub(r"\b([EWNS])\.\s*(?=JCT\.)", r"\1. ", x.strip().rstrip("."), flags=re.I)  # 'E.JCT.' -> 'E. Jct.'
        x = re.sub(r"\bJCT\.\s*", "JCT. ", x, flags=re.I)
        return " ".join(word(w) for w in x.split())
    return " to ".join(tidy(x) for x in ends)


def statewide(d, state, now=None, edited=None):
    """One state's hub: {"total", "reports", "dropped", "routes", "cls", "rows" (not normal, worst first), "read", "oldest",
    "stalled" (Iowa DOT's copy of the state not read for COPY_STALE: every row dropped)};
    None when the copy has nothing for the state. edited: for a layer with no time per row (Illinois, OWNER D53), when the
    agency last rewrote it: every row's time; none, or older than STATES[state]["stale"], makes every row 'no current report'."""
    now = now or datetime.now(timezone.utc)
    per = ((d or {}).get("per_state") or {}).get(state)
    if not per or not per.get("total"):
        return None
    if STATES.get(state, {}).get("meta_file"):
        stale = STATES[state].get("stale")
        old = not edited or (stale and now - datetime.fromisoformat(edited) > stale)
        t = None if old else edited
        d = {**d, "rows": [{**r, "read": t} for r in d.get("rows") or []],
             "calm": [{**c, "read": t} for c in d.get("calm") or []]}
        per = {**per, "read": edited}
    newest = per.get("read")
    stalled = bool(not STATES.get(state, {}).get("via") and newest
                   and now - datetime.fromisoformat(newest) > COPY_STALE)  # Iowa DOT's copy of this state stopped
    cls, rows, dropped, routes, oldest = {}, [], [], {}, None
    for c in (d.get("calm") or []):  # normal rows, counted per route and read time by slim()
        if c.get("st") != state:
            continue
        if stalled or not c.get("read") or (newest and datetime.fromisoformat(newest) - datetime.fromisoformat(c["read"]) > COPY_GAP):
            dropped += [{"route": c["route"], "read": c.get("read"), "head": "", "seg": ""}] * c["n"]
            continue
        cls["normal"] = cls.get("normal", 0) + c["n"]
        if c.get("upd") and (not oldest or c["upd"] < oldest):
            oldest = c["upd"]
        routes[c["route"]] = routes.get(c["route"], 0) + c["n"]
    for r in (d.get("rows") or []):
        if r.get("st") != state:
            continue
        if stalled or not r.get("read") or (newest and datetime.fromisoformat(newest) - datetime.fromisoformat(r["read"]) > COPY_GAP):
            dropped.append(r)  # Iowa DOT's copy stopped reading it: no current report, whatever it last said
            continue
        k = level(r["head"] or r["desc"])
        cls[k] = cls.get(k, 0) + 1
        routes[r["route"]] = routes.get(r["route"], 0) + 1
        if r.get("upd") and (not oldest or r["upd"] < oldest):
            oldest = r["upd"]
        if k == "normal":
            continue
        extra = [x.strip() for x in r["desc"].split(",") if x.strip() and x.strip().lower() != r["head"].lower()]
        rows.append({**r, "cls": k, "lv": LEVEL_OF.get(k, "unknown"), "where": where(r["seg"], r["route"]),
                     "also": [x[:1].upper() + x[1:].lower() for x in extra]})
    rows.sort(key=lambda r: (ORDER.index(r["cls"]), MO_SEV.get(r.get("code"), 0), _route_key(r["route"]), r["seg"]))
    reports = sum(cls.values())
    return {"total": per["total"], "reports": reports, "none": per["total"] - reports, "dropped": dropped, "routes": routes,
            "cls": cls, "rows": rows, "read": newest, "oldest": oldest, "stalled": stalled}
