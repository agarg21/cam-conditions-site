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
  level(words)           a state's words -> ('closed' | 'notravel' | 'heavy' | 'light' | 'slick' | 'normal' | 'unknown')
  statewide(d, state)    one state's hub summary: classes, rows worst first, counts of rows with no current report
"""
import re
from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode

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
FILES = {cfg["file"]: st for st, cfg in STATES.items()}  # one GET per state: Iowa DOT's service sends at most 2,000 rows
_BASE = ("https://services.arcgis.com/8lRhdTsQyJpO52F1/arcgis/rest/services/Midwest_Winter_Road_Conditions_View/"
         "FeatureServer/0/query?")
_FIELDS = "ROUTE_NAME,SEGMENT_NAME,HEADLINE,DESCRIPTION,REPORT_UPDATED,FMEDATA_READ,STATUS,SOURCE,ROUTE_RANK"


def url(st):
    """One state's rows (Wisconsin ~1,300, the most; the service's cap is 2,000)."""
    return _BASE + urlencode({"where": f"SOURCE = '{STATES[st]['source']}'", "outFields": _FIELDS,
                              "returnGeometry": "false", "resultRecordCount": "2000", "f": "json"})


URL = url("KS")
ITEM = "https://www.arcgis.com/home/item.html?id=c8475c490fd24aee8bdbbe5b2c0392c4"
CREDIT_HTML = ('Iowa DOT’s <a href="' + ITEM + '">Winter Road Conditions - Midwest Region</a> open data '
               '(<a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>)')
COPY_GAP = timedelta(hours=2)  # Iowa DOT re-reads every row about every 10 minutes; 2 h behind the newest = dropped out

CLASSES = [("closed", "closed", "closed"), ("notravel", "travel not advised", "closed"),
           ("heavy", "snow or ice covering the road", "snowice"),
           ("light", "partly covered or icy spots", "snowice"),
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


def statewide(d, state, now=None):
    """One state's hub: {"total", "reports", "dropped", "routes", "cls", "rows" (not normal, worst first), "read", "oldest"};
    None when the copy has nothing for the state."""
    now = now or datetime.now(timezone.utc)
    per = ((d or {}).get("per_state") or {}).get(state)
    if not per or not per.get("total"):
        return None
    newest = per.get("read")
    cls, rows, dropped, routes, oldest = {}, [], [], {}, None
    for c in (d.get("calm") or []):  # normal rows, counted per route and read time by slim()
        if c.get("st") != state:
            continue
        if not c.get("read") or (newest and datetime.fromisoformat(newest) - datetime.fromisoformat(c["read"]) > COPY_GAP):
            dropped += [{"route": c["route"], "read": c.get("read"), "head": "", "seg": ""}] * c["n"]
            continue
        cls["normal"] = cls.get("normal", 0) + c["n"]
        if c.get("upd") and (not oldest or c["upd"] < oldest):
            oldest = c["upd"]
        routes[c["route"]] = routes.get(c["route"], 0) + c["n"]
    for r in (d.get("rows") or []):
        if r.get("st") != state:
            continue
        if not r.get("read") or (newest and datetime.fromisoformat(newest) - datetime.fromisoformat(r["read"]) > COPY_GAP):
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
    rows.sort(key=lambda r: (ORDER.index(r["cls"]), _route_key(r["route"]), r["seg"]))
    reports = sum(cls.values())
    return {"total": per["total"], "reports": reports, "none": per["total"] - reports, "dropped": dropped, "routes": routes,
            "cls": cls, "rows": rows, "read": newest, "oldest": oldest}
