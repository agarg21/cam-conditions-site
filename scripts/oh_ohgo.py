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
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

API = "https://publicapi.ohgo.com/api/v1/{ep}?page-all=true"
WX_FILE, INC_FILE = "ohgo_wx.json", "ohgo_incidents.json"
FILES = (WX_FILE, INC_FILE)
OH_TZ = ZoneInfo("America/New_York")  # OHGO's sensor times have no zone; Ohio local time (see above)
MISSING_NUM = (-9999999, -999999, -99999)
# 'Contact: ...' / 'Crew lead: ...' with a colon: that and everything after it goes (as ut_events._CONTACT; review 2026-12-26).
# Without a colon only a sentence that names someone after the role goes ('Crew lead Jane Doe'); 'Utility crew on scene.' stays.
_CONTACT = re.compile(r"\s*\b(?:project |field )?(?:contacts?|crew(?: lead| chief)?|supervisor|foreman|inspector)\s*:.*$", re.I | re.S)
# capital words after a role word in all-caps text that are not a name
_PLAIN = ("ON", "AT", "IN", "IS", "THE", "AND", "TO", "FOR", "OF", "WILL", "HAS", "WAS", "ARE", "NEAR", "SITE", "SCENE", "ONSITE",
          "PRESENT", "NEEDED", "REQUIRED", "WORKING", "DIRECTING", "ASSISTING", "CLOSED", "OPEN", "TRAFFIC", "LANE", "LANES", "ROAD",
          "BRIDGE", "WORK", "CREW", "CREWS", "WITH", "FROM", "BY", "AS", "A", "AN", "NO", "NOT", "OR", "UNTIL", "DUE", "ALL",
          "REPORTS", "REPORTED", "REPORTING", "INVESTIGATING", "ADVISES", "ADVISED", "SAYS", "STATES", "REQUESTS", "EXPECTS", "ROUTE", "US", "HWY", "MM", "SR", "IR", "CR",
          "OFFICE", "DEPARTMENT", "DIVISION", "DISTRICT", "TEAM", "STAFF", "UNIT", "PATROL", "SERVICES", "DISPATCH", "DETOUR", "EN",
          "SHERIFF", "SHERIFFS", "POLICE", "FIRE", "EMS", "HERE", "STATE", "COUNTY", "CITY", "HIGHWAY")
# A name is 2+ capitalised words, titles ('Mr.') and initials ('J.'), checked on a whole sentence after 'St.'/'Mr.' pieces rejoin
# (Q5 P3 2026-12-26: 'Supervisor Mr. John Smith on site.' split at 'Mr.' passed piece by piece). A word: 'John', 'McDonald',
# "O'Brien", 'Mary-Ann'; in all-caps text 'JOHN', "O'BRIEN".
_ROLES = r"contacts?|crew lead|crew chief|supervisor|foreman|inspector|engineer|superintendent|coordinator|technician|manager|trooper|deputy|sergeant|officer"
_W = r"[A-Z][a-z]*['’]?[A-Z]?[a-z]+(?:-[A-Z][a-z]+)?"
_WW = r"[A-Z](?:['’-]?[A-Z])+"
_NOT_PLAIN = r"(?!(?:" + "|".join(_PLAIN) + r")\b)"
# in Title Case text a word after a role word is no name when it is a plain word ('Officer Directing Traffic', 'Engineer Office');
# a lone word also not when it is a verb form ('Engineer Notified'); a short '-ed' name ('Reed', 'Ted') still counts, and an initial
# 'A.' is no plain word (Q5 P3 2026-12-27)
_NOT_WORD = r"(?!(?i:" + "|".join(w for w in _PLAIN if len(w) > 1) + r")\b)(?!(?i:A)\b(?!\.))"
# what may follow a lone surname: a lower-case word, a plain word ('Smith Directing traffic', 'Doe And crew'), punctuation
# ('Smith (OSP)', 'Lee/OSP', 'Lee - OSP') or the end
_AFTER_NAME = r"(?=\s+[a-z]|\s+(?i:" + "|".join(_PLAIN) + r")\b|\s*[.,;:!?()/–-]|\s*$)"
# place words that are never the name after a title or initials ('T.R. Bridge', 'D.C. Ave.')
_PLACE = r"(?:Park|St|Street|Rd|Road|Ave|Avenue|Dr|Drive|Blvd|Ln|Lane|Way|Pkwy|Parkway|Bridge|Creek|School|Elementary|Ohio|County|Jr|Sr|Memorial)"
_NOT_VERB = r"(?![A-Za-z]{3,}(?:ing|ed)\b)"
# a place named after someone is no person ('Mr. Rogers Park')
_NOT_PLACE = r"(?!\s+" + _PLACE + r"\b)"
_NAMED = re.compile(r"\b(?i:" + _ROLES + r")\s+(?:is\s+)?" + _NOT_WORD +
                    r"(?:(?:(?:Mrs?|Ms|Dr|[A-Z])\.?\s+|" + _W + r"\s+)+(?:" + _NOT_WORD + _W + r"|[A-Z]\.)"
                    # a role word and one surname ('Trooper Doe on scene.', 'Officer Smith.'): Title Case only, never all caps
                    r"|" + _NOT_VERB + r"(?!(?:Dr|St|Rd|Ave|Ln|Blvd|Ct|Pl|Pkwy|Hwy|Way|Road|Street|Drive|Avenue|Lane)\b)" + _W
                    + _AFTER_NAME + r")"
                    # a title is a name without a role word ('Mr. John Smith on site.'); 'Dr.' alone may be a Drive, so only Mr/Mrs/Ms
                    r"|\b(?:Mrs?|Ms)\.?\s+" + _W + r"\b" + _NOT_PLACE + r"|\b(?:MRS?\.?|MS\.)\s+" + _WW +
                    # two initials and a lone name ('J.R. Smith on site'), never U.S., S.R., C.R., I.R., compass pairs (N.B., S.E.), A.M./P.M., D.C.,
                    # nor a place word or a longer name ('M.L. King Jr. Blvd.', 'J.F. Kennedy Memorial Pkwy.')
                    r"|\b(?!(?:U\.S|S\.R|C\.R|I\.R|[NSEW]\.[NSEWB]|A\.M|P\.M|P\.O|D\.C)\.)[A-Z]\.[A-Z]\.\s*(?!" + _PLACE + r"\b)"
                    + _W + r"\b" + _AFTER_NAME +
                    # all-caps text (MoDOT writes some so): a role word, then two capital words that are not plain words ('ON SITE')
                    r"|\b(?:" + _ROLES.upper() + r")\s+(?:IS\s+)?" + _NOT_PLAIN + r"(?:" + _WW + r"\s+|[A-Z](?:\.\s*|\s+))"
                    + _NOT_PLAIN + _WW + r"\b")
# 10-digit and 7-digit phones (a NANP exchange starts 2-9), emails, '[at]' addresses, links and bare domains ('ohgo.com'; never '.us',
# which all-caps road text can hold: 'I-70.US 40'; 'info'/'edu' lower case only: 'CLOSED.INFO TO FOLLOW'). A 7-digit number is not a
# phone after MM/MP/mile, 'from', 'between', 'hours', 'closed' or 'open', or before 'daily', 'nightly', 'hours', a weekday or am/pm
# ('Lane closed 900-1500 daily'); with a space or no separator only after a phone word ('Call 555 0100').
_PRIVATE = re.compile(r"\(?\b\d{3}\)?[-. ]*\d{3}[-. ]?\d{4}\b"
                      # work hours on the quarter hour ('Work zone 900-1500.') are no phone
                      r"|(?<!mm )(?<!mp )(?<!mile )(?<!milepost )(?<!marker )(?<!from )(?<!between )(?<!hours )(?<!closed )(?<!open )"
                      r"\b(?![1-9](?:00|15|30|45)[-–](?:[01]\d|2[0-3])(?:00|15|30|45)\b)[2-9]\d{2}[-.–]\d{4}\b"
                      r"(?!\s*(?:daily|nightly|hours|hrs|weekdays|weekends|each|every|mon|tue|wed|thu|fri|sat|sun|am|pm|a\.m|p\.m)\b)"
                      # a phone word up to 3 small words before ('Call ODOT at 555 0100', 'Hotline open 555-0100')
                      r"|\b(?:call|phone|tel|dial|text|info|information|questions|number|contact|hotline)"
                      r"(?:\W{1,3}(?:at|us|the|our|odot|osp|modot|district|office|dispatch|desk|line|hotline|open|toll-free|free|is|on)\b){0,3}"
                      r"\W{0,3}[2-9]\d{2}[-.–\s]?\d{4}\b"
                      r"|\S+@\S+|\S+\s*[\[(]at[\])]\s*\S+|https?://\S+|www\.\S+"
                      r"|\b[\w-]+(?:\.[\w-]+)*\.(?:com|org|gov|net|(?-i:info|edu))\b", re.I)
# a phone number split by a line break at a hyphen or after ')' ('614-\n555-0100', '(614)\n555-0100', '555-\n0100'): joined before the
# sentences split, so _PRIVATE sees it whole; never at a period ('Closed on I-270.\n2026 bridge work.' stays two sentences)
_SPLIT_PHONE = re.compile(r"\(?\b\d{3}(?:\)|-)[ \t]*\n\s*\d{3}[-.]\d{4}\b|\b\d{3}-[ \t]*\n\s*\d{4}\b")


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


_ABBR_END = re.compile(r"(?:^|\s)(?:[A-Za-z]{1,3}|[A-Za-z]\.[A-Za-z])\.$")  # 'St.', 'Mr.', 'J.R.', 'U.S.'
_ASK_END = re.compile(r"\b(?:call|phone|questions|info|information|hotline|number|contact)\W?$", re.I)  # 'Questions?' | '555 0100.'
_TITLE_END = re.compile(r"(?:^|\s)(?:Mr|Mrs|Ms)\.$")


def clean(text):
    """ODOT's sentence(s) without any sentence that holds a phone number, an email, a link or a named person; a sentence ODOT
    repeats word for word (case and spacing aside) is kept once, in its first place."""
    text = _SPLIT_PHONE.sub(lambda m: re.sub(r"\s+", "", m.group(0)), _CONTACT.sub("", text or ""))
    parts = [p.strip() for p in re.split(r"(?<=[.!?])\s+|\s*\n\s*", text)]
    groups = []  # pieces after a short abbreviation ('St.', 'Mr.') joined to it, so 'St. Clairsville.' stays whole
    for p in filter(None, parts):
        if groups and (_ABBR_END.search(groups[-1][-1]) or (_ASK_END.search(groups[-1][-1]) and p[:1] in "0123456789(")):
            groups[-1].append(p)
        else:
            groups.append([p])
    units = []
    for g in groups:
        # The checks run on the joined group, so a name or number split at 'Mr.' or 'J.' is caught; only the pieces a match
        # touches go, and the pieces around them stay as their own units ('Main St.' before 'Supervisor Mr. ...' is kept).
        joined, starts, at = " ".join(g), [], 0
        for p in g:
            starts.append(at)
            at += len(p) + 1
        spans = [m.span() for rx in (_PRIVATE, _NAMED) for m in rx.finditer(joined)]
        drop = {i for i, a in enumerate(starts) if any(a < e and s0 < a + len(g[i]) for s0, e in spans)}
        grown = True
        while grown:  # the same sentence's other pieces: one before ending in 'Mr.'/'Mrs.'/'Ms.' ('Call Mr.' | 'Smith 614-...'),
            # one after that starts in lower case ('Supervisor John S.' | 'on site.'); never 'W.', 'Exit A.' or 'Oak Dr.' (review 12-26)
            more = {j for i in drop for j in (i - 1, i + 1) if 0 <= j < len(g) and j not in drop
                    and (_TITLE_END.search(g[j]) if j < i else g[j][:1].islower())}
            grown = bool(more)
            drop |= more
        run = []
        for i, p in enumerate(g):
            if i in drop:
                if run:
                    units.append(" ".join(run))
                run = []
            else:
                run.append(p)
        if run:
            units.append(" ".join(run))
    kept, seen = [], set()
    for u in units:
        key = " ".join(u.lower().split())
        if key not in seen:
            seen.add(key)
            kept.append(u)
    return " ".join(kept) or None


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


# ---------------------------------------------------------------- /states/ohio/ (Ohio build 1b)
# ODOT's three-letter county codes as they open an RWIS site's location ('D01 OH002F HAR SR235 ...' = Hardin County).
COUNTIES = dict(x.replace("_", " ").split(":") for x in (
    "ADA:Adams ALL:Allen ASD:Ashland ATB:Ashtabula ATH:Athens AUG:Auglaize BEL:Belmont BRO:Brown BUT:Butler CAR:Carroll "
    "CHP:Champaign CLA:Clark CLE:Clermont CLI:Clinton COL:Columbiana COS:Coshocton CRA:Crawford CUY:Cuyahoga DAR:Darke "
    "DEF:Defiance DEL:Delaware ERI:Erie FAI:Fairfield FAY:Fayette FRA:Franklin FUL:Fulton GAL:Gallia GEA:Geauga GRE:Greene "
    "GUE:Guernsey HAM:Hamilton HAN:Hancock HAR:Hardin HAS:Harrison HEN:Henry HIG:Highland HOC:Hocking HOL:Holmes HUR:Huron "
    "JAC:Jackson JEF:Jefferson KNO:Knox LAK:Lake LAW:Lawrence LIC:Licking LOG:Logan LOR:Lorain LUC:Lucas MAD:Madison "
    "MAH:Mahoning MAR:Marion MED:Medina MEG:Meigs MER:Mercer MIA:Miami MOE:Monroe MOT:Montgomery MRG:Morgan MRW:Morrow "
    "MUS:Muskingum NOB:Noble OTT:Ottawa PAU:Paulding PER:Perry PIC:Pickaway PIK:Pike POR:Portage PRE:Preble PUT:Putnam "
    "RIC:Richland ROS:Ross SAN:Sandusky SCI:Scioto SEN:Seneca SHE:Shelby STA:Stark SUM:Summit TRU:Trumbull TUS:Tuscarawas "
    "UNI:Union VAN:Van_Wert VIN:Vinton WAR:Warren WAS:Washington WAY:Wayne WIL:Williams WOO:Wood WYA:Wyandot").split())
SENSOR_MAX = timedelta(hours=3)  # an older surface reading is no current reading (ODOT stamps sites in batches)
_LOC = re.compile(r"^D\d+\s+\S+\s+([A-Z]{3})\s+(\S+)\s+[\d.]+\s*-\s*(.*)$")
_ROUTE = re.compile(r"\b(SR|US|IR|I)[- ]?(\d+[A-Z]?)\b")
NO_NAME = {"no description available", "surface sensor location", ""}  # ODOT's placeholder sensor names: not shown


def route_words(s):
    """'SR235 @ SR309' -> 'SR-235 at SR-309'; ODOT's 'IR75' -> 'I-75'."""
    s = _ROUTE.sub(lambda m: f"{'I' if m.group(1) in ('IR', 'I') else m.group(1)}-{m.group(2)}", s or "")
    s = re.sub(r"\b((?:I|SR|US)-\d+)[NSEW]\b", r"\1", s)  # 'IR270N' -> 'I-270' (review: a direction letter left on)
    return re.sub(r"\s*@\s*", " at ", s).strip()


def place(loc):
    """(route, 'SR-235 at SR-309', 'Hardin County') from an RWIS site's location; a location in another shape is kept whole."""
    m = _LOC.match(loc or "")
    if not m:
        return other_place(loc)
    county = COUNTIES.get(m.group(1))
    # ODOT's '12.30 - - IR76 WB @ IR77 Ramp': the second dash is no part of the place (it read '- I-76 WB at ...', 2026-12-27)
    return (route_words(m.group(2)), route_words(re.sub(r"^[-\u2013\s]+", "", m.group(3))) or None,
            f"{county} County" if county else None)


_LOC2 = re.compile(r"^D\d+\s+\S+\s+([A-Z]{3})(?:\s+(.*))?$")
_HEAD = re.compile(r"^((?:I|US|SR)-\d+[A-Z]?)\b")
# a milepost right after the route, only before a dash, 'at'/'on'/'over'/'near'/'under' or a route (review: '2.5 miles N of' is a distance)
_MILE = re.compile(r"^((?:I|US|SR)-\d+[A-Z]?)(?:\s+[NSEW]B)?\s+\d+\.\d+(?:\s*[-\u2013]\s*|\s+(?=(?:at|on|over|near|under)\b|(?:I|US|SR)-\d))(?=\S)")


def other_place(loc):
    """place() for ODOT's other location shapes: 11 of 165 sites on 2026-12-27 showed whole on the hub as
    'D06 OH104F DEL I-71 130.70 at US-36' or 'D10 OH221G HOC' (no dash after the milepost, a spaced route 'SR 2', no route).
    District and site code dropped, the county read, the route read before the milepost (the place text after it can name another road), a milepost dropped
    ('I-71 at US-36', 'SR-2 on Bay Bridge'); a place we still cannot read is kept whole as ODOT wrote it."""
    m = _LOC2.match(re.sub(r"\s+", " ", (loc or "").strip()))
    if not m:
        return None, route_words(loc) or None, None
    county = COUNTIES.get(m.group(1))
    if not county:
        return None, route_words(loc) or None, None
    rest = route_words(m.group(2) or "")
    h = _HEAD.match(rest)
    route = h.group(1) if h else None  # the route before the milepost, as _LOC does (review: 'SR-13 12.5 I-71 ramp' is SR-13)
    if (mm := _MILE.match(rest)) and not re.match(r"[-\u2013\s]*\d", rest[mm.end():]):  # '2.5 - 3 mi' is a range: kept whole
        tail = re.sub(r"^[-\u2013\s]+", "", rest[mm.end():])  # ODOT's second dash (review: 'I-270 - I-270 at US-23')
        rest = tail if _HEAD.match(tail) else f"{mm.group(1)} {tail}"
    return route, (rest or None), f"{county} County"


_KIND = {"I": 0, "US": 1, "SR": 2}


def route_key(r):
    """Natural order of Ohio routes: interstates, then US, then state routes, each by number ('I-70' before 'I-270');
    a route we cannot read last."""
    m = re.fullmatch(r"(I|US|SR)-(\d+)([A-Z]?)", r or "")
    return (_KIND[m.group(1)], int(m.group(2)), m.group(3)) if m else (3, 0, r or "~")


def sensor_level(w):
    """Colour of one ODOT surface-sensor word. 'Watch' words are the sensor's own alert that ice or snow may form: amber, never
    'ice on the road'. Words we have not met are never dry."""
    t = (w or "").lower()
    if not t or t in ("unknown", "error", "no report", "not available"):
        return "unknown"
    if t == "dry":
        return "clear"
    if re.search(r"\bwatch\b", t) and re.search(r"\b(?:ice|snow|frost)\b", t):
        return "watch"
    if re.search(r"\b(?:ice|icy|snow|frost|slush)\b", t):  # whole words: 'Device Error' or 'Service' is never ice (review)
        return "snowice"
    if re.search(r"\b(?:wet|damp|moist\w*|water|chemical\w*)\b", t):
        return "caution"
    return "unknown"


RANK = {"snowice": 0, "watch": 1, "caution": 2, "unknown": 3, "clear": 4}


def statewide(wx, inc, now, route=None):
    """What /states/ohio/ says, from ohgo_wx.json and ohgo_incidents.json (either may be None):
    sites with a current surface reading (worst sensor first; a reading older than SENSOR_MAX or 'Unknown' is no current
    reading, never dry), closures and partial closures in ODOT's words, and counts. None when neither file is there.
    route ('I-70'): only the sensor sites and incidents ODOT places on that route (an Ohio road page, build 1c); 'total' is
    then the sites on it. A site or incident whose route we cannot read is on no road page (the hub still lists it)."""
    if not wx and not inc:
        return None
    road, sites, none, no_sensor, total = route, [], 0, 0, 0  # 'route' is reused for each site's own route below
    for s in (wx or {}).get("sites") or []:
        if road and place(s.get("location"))[0] != road:
            continue
        total += 1
        cur = []
        for x in s.get("surface") or []:
            t = local_time(x.get("t")) if x.get("t") else None
            lv = sensor_level(x.get("status"))
            if t and timedelta(minutes=-10) <= now - t <= SENSOR_MAX and lv != "unknown":
                cur.append({"name": x.get("name"), "status": x["status"], "lv": lv, "t": t})
        if not s.get("surface"):
            no_sensor += 1
            continue
        if not cur:
            none += 1
            continue
        cur.sort(key=lambda x: RANK[x["lv"]])
        route, where, county = place(s.get("location"))
        sites.append({"id": s.get("id"), "lat": s.get("lat"), "lon": s.get("lon"), "route": route, "where": where,
                      "county": county, "lv": cur[0]["lv"], "word": cur[0]["status"], "sensors": cur,
                      "t": max(x["t"] for x in cur)})
    sites.sort(key=lambda s: (RANK[s["lv"]], s["route"] or "~", s["where"] or ""))
    cls = {}
    for s in sites:
        cls[s["lv"]] = cls.get(s["lv"], 0) + 1
    closed, partial, other = [], [], []
    for r in (inc or {}).get("incidents") or []:
        st = (r.get("roadStatus") or "").lower()
        row = {k: r.get(k) for k in ("routeName", "direction", "category", "roadStatus", "location", "description")}
        row["route"] = route_words(re.split(r"\s+(?:North|South|East|West|Both)\b", r.get("routeName") or "")[0]) or None
        if road and row["route"] != road:
            continue
        (partial if re.search(r"partial|lane|ramp|restrict", st) else closed if "clos" in st else other).append(row)
    return {"sites": sites, "cls": cls, "none": none, "no_sensor": no_sensor, "total": total,
            "wx": bool(wx), "inc": bool(inc) and not (inc or {}).get("error"), "closed": closed, "partial": partial, "other": other}


def nothing():
    """statewide()'s answer when neither OHGO file loaded: the hub still stands (its road pages link to it) and says so."""
    return {"sites": [], "cls": {}, "none": 0, "no_sensor": 0, "total": 0, "wx": False, "inc": False,
            "closed": [], "partial": [], "other": []}
