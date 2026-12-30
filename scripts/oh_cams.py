#!/usr/bin/env python3
"""Every ODOT (Ohio) camera, for the full Ohio camera page (Q48 step 2, OWNER D66, docs/plan/full-camera-pages.md).

Source: ODOT's OHGO public API `cameras` list (publicapi.ohgo.com/api/v1/cameras?page-all=true; 1,123 sites with one view each on
2026-12-25). Terms (docs/discovery/ohio-2026-12-25.md, read 2026-12-25): public domain, "freely available to anyone", a key on
every request (repo secret OHGO_KEY, in the Authorization header only, never in a URL or a page). The images sit on
itscameras.dot.state.oh.us with no key and no referrer check (read 2026-12-30), so a visitor's browser may load one ODOT image
when they tap a row, as on the Caltrans page.

We copy no image here and read none: each camera is one text row; its image loads from ODOT only on tap. The list hardly
changes, so the build asks for it at most every EVERY (reports.Reports.oh_cameras) and keeps the last answer in
keep/reports/oh_cams.json for up to KEEP_MAX. OHGO gives no in-service flag: a camera ODOT lists is shown; a dead image says so
on tap.

OHGO gives no town or county either. `town()` names the nearest large Ohio city within NEAR_KM of the camera's position
(CITIES: city and county-seat centres, rounded), shown as 'near Columbus'; a camera farther from all of them names none.
"""
import json
import math
import re
from datetime import datetime, timedelta

URL = "https://publicapi.ohgo.com/api/v1/cameras?page-all=true"
NAME = "oh_cams.json"
EVERY = timedelta(hours=6)       # ask ODOT again after this (one call, ~555 KB)
KEEP_MAX = timedelta(days=7)     # our copy older than this is dropped, never shown as current
IMG = re.compile(r"https://itscameras\.dot\.state\.oh\.us(?::443)?/images/[A-Za-z0-9_\-./% ]+\.jpe?g", re.I)
MIN_ROWS = 500  # ODOT listed 1,123 cameras on 2026-12-25: a much shorter answer is a broken one, not fewer cameras
LOCAL = "Other roads and streets"  # cameras whose name starts with no I-, US- or SR- route (city streets, rest areas)
NEAR_KM = 30

# Ohio cities and county seats, centre to about 0.01 degree (for 'near X' only; never shown as a camera's exact place)
CITIES = (
    ("Columbus", 39.96, -83.00), ("Cleveland", 41.50, -81.69), ("Cincinnati", 39.10, -84.51), ("Toledo", 41.65, -83.54),
    ("Akron", 41.08, -81.52), ("Dayton", 39.76, -84.19), ("Youngstown", 41.10, -80.65), ("Canton", 40.80, -81.38),
    ("Lorain", 41.45, -82.18), ("Springfield", 39.92, -83.81), ("Mansfield", 40.76, -82.52), ("Lima", 40.74, -84.11),
    ("Zanesville", 39.94, -82.01), ("Sandusky", 41.45, -82.71), ("Findlay", 41.04, -83.65), ("Marion", 40.59, -83.13),
    ("Newark", 40.06, -82.40), ("Chillicothe", 39.33, -82.98), ("Portsmouth", 38.73, -83.00), ("Athens", 39.33, -82.10),
    ("Cambridge", 40.03, -81.59), ("Steubenville", 40.37, -80.63), ("Wooster", 40.80, -81.94), ("Lancaster", 39.71, -82.60),
    ("Hamilton", 39.40, -84.56), ("Middletown", 39.52, -84.40), ("Mentor", 41.67, -81.34), ("Ashtabula", 41.87, -80.79),
    ("Bowling Green", 41.37, -83.65), ("Defiance", 41.28, -84.36), ("Sidney", 40.28, -84.16), ("Marietta", 39.42, -81.45),
    ("Gallipolis", 38.81, -82.20), ("Delaware", 40.30, -83.07), ("Norwalk", 41.24, -82.62), ("Ashland", 40.87, -82.32),
    ("Wilmington", 39.45, -83.83), ("Washington Court House", 39.54, -83.44), ("Ironton", 38.54, -82.68),
    ("St. Clairsville", 40.08, -80.90), ("Bellefontaine", 40.36, -83.76), ("Van Wert", 40.87, -84.58),
    ("Fremont", 41.35, -83.12), ("Tiffin", 41.11, -83.18), ("New Philadelphia", 40.49, -81.45), ("Mount Vernon", 40.39, -82.49),
    ("Eaton", 39.74, -84.64), ("Troy", 40.04, -84.20), ("London", 39.89, -83.45), ("Marysville", 40.24, -83.37),
    ("Coshocton", 40.27, -81.86), ("Medina", 41.14, -81.86), ("Ravenna", 41.16, -81.24), ("Warren", 41.24, -80.82),
    ("Painesville", 41.72, -81.25), ("Lebanon", 39.44, -84.21), ("Xenia", 39.68, -83.93), ("Circleville", 39.60, -82.95),
    ("Jackson", 39.05, -82.64), ("Hillsboro", 39.20, -83.61), ("Bucyrus", 40.81, -82.98), ("Kenton", 40.65, -83.61),
    ("Wapakoneta", 40.57, -84.19), ("Napoleon", 41.39, -84.13), ("Bryan", 41.47, -84.55), ("Urbana", 40.11, -83.75),
    ("Piqua", 40.14, -84.24), ("Greenville", 40.10, -84.63), ("Celina", 40.55, -84.57), ("Logan", 39.54, -82.41),
    ("McArthur", 39.25, -82.48), ("Pomeroy", 39.03, -82.03), ("Georgetown", 38.86, -83.90), ("West Union", 38.79, -83.55),
    ("Waverly", 39.13, -82.99), ("Caldwell", 39.75, -81.52), ("Woodsfield", 39.76, -81.12), ("Cadiz", 40.27, -80.99),
    ("Carrollton", 40.57, -81.09), ("Lisbon", 40.77, -80.77), ("Millersburg", 40.55, -81.92), ("Mount Gilead", 40.55, -82.83),
    ("Elyria", 41.37, -82.11),
)

# Q48 P3 (2026-12-30): suburbs, so a camera in Mason reads 'near Mason, Cincinnati area' (was 'near Lebanon', a county seat
# 14 km off) and a search for the big city still finds it. Positions: the US Census 2023 Gazetteer place file's internal
# points (www2.census.gov, read 2026-12-30), rounded; the area is the metro by county, said only for these.
SUBURBS = (
    ("Mason", 39.35, -84.30, "Cincinnati"), ("Fairfield", 39.33, -84.54, "Cincinnati"),
    ("Sharonville", 39.28, -84.41, "Cincinnati"), ("Blue Ash", 39.25, -84.39, "Cincinnati"),
    ("Springdale", 39.29, -84.48, "Cincinnati"), ("Forest Park", 39.29, -84.53, "Cincinnati"),
    ("Loveland", 39.27, -84.27, "Cincinnati"), ("Milford", 39.17, -84.28, "Cincinnati"),
    ("Norwood", 39.16, -84.45, "Cincinnati"), ("Montgomery", 39.25, -84.35, "Cincinnati"),
    ("Reading", 39.22, -84.43, "Cincinnati"), ("Monroe", 39.45, -84.37, "Cincinnati"),
    ("Harrison", 39.26, -84.79, "Cincinnati"),
    ("Dublin", 40.11, -83.15, "Columbus"), ("Westerville", 40.12, -82.91, "Columbus"),
    ("Grove City", 39.89, -83.10, "Columbus"), ("Hilliard", 40.03, -83.16, "Columbus"), ("Gahanna", 40.04, -82.88, "Columbus"),
    ("Reynoldsburg", 39.96, -82.79, "Columbus"), ("Upper Arlington", 40.03, -83.07, "Columbus"),
    ("Worthington", 40.10, -83.02, "Columbus"), ("Pickerington", 39.89, -82.76, "Columbus"),
    ("Groveport", 39.86, -82.89, "Columbus"), ("Whitehall", 39.97, -82.88, "Columbus"),
    ("Canal Winchester", 39.85, -82.82, "Columbus"), ("Powell", 40.17, -83.08, "Columbus"),
    ("New Albany", 40.09, -82.78, "Columbus"), ("Pataskala", 40.02, -82.72, "Columbus"), ("Bexley", 39.97, -82.93, "Columbus"),
    ("Parma", 41.38, -81.73, "Cleveland"), ("Strongsville", 41.31, -81.83, "Cleveland"),
    ("Lakewood", 41.48, -81.80, "Cleveland"), ("Euclid", 41.59, -81.52, "Cleveland"), ("Westlake", 41.45, -81.93, "Cleveland"),
    ("North Olmsted", 41.41, -81.92, "Cleveland"), ("Brook Park", 41.40, -81.82, "Cleveland"),
    ("Independence", 41.38, -81.63, "Cleveland"), ("Beachwood", 41.48, -81.50, "Cleveland"),
    ("Mayfield Heights", 41.52, -81.45, "Cleveland"), ("Solon", 41.39, -81.44, "Cleveland"),
    ("Brunswick", 41.25, -81.82, "Cleveland"), ("Avon", 41.45, -82.01, "Cleveland"),
    ("North Royalton", 41.32, -81.75, "Cleveland"), ("Berea", 41.37, -81.86, "Cleveland"),
    ("Middleburg Heights", 41.37, -81.81, "Cleveland"), ("Seven Hills", 41.38, -81.68, "Cleveland"),
    ("Broadview Heights", 41.32, -81.68, "Cleveland"), ("Willoughby", 41.65, -81.41, "Cleveland"),
    ("Wickliffe", 41.61, -81.47, "Cleveland"), ("Bedford", 41.39, -81.53, "Cleveland"),
    ("Garfield Heights", 41.42, -81.61, "Cleveland"), ("Maple Heights", 41.41, -81.56, "Cleveland"),
    ("Shaker Heights", 41.48, -81.55, "Cleveland"), ("Cleveland Heights", 41.51, -81.56, "Cleveland"),
    ("Rocky River", 41.47, -81.85, "Cleveland"), ("Bay Village", 41.49, -81.93, "Cleveland"),
    ("Avon Lake", 41.49, -82.02, "Cleveland"), ("North Ridgeville", 41.39, -82.02, "Cleveland"),
    ("Valley View", 41.38, -81.61, "Cleveland"),
    ("Cuyahoga Falls", 41.18, -81.55, "Akron"), ("Stow", 41.18, -81.44, "Akron"), ("Kent", 41.15, -81.36, "Akron"),
    ("Hudson", 41.24, -81.44, "Akron"), ("Barberton", 41.01, -81.60, "Akron"), ("Tallmadge", 41.11, -81.42, "Akron"),
    ("Fairlawn", 41.13, -81.62, "Akron"), ("Norton", 41.03, -81.65, "Akron"), ("Macedonia", 41.31, -81.50, "Akron"),
    ("Twinsburg", 41.32, -81.44, "Akron"), ("Richfield", 41.23, -81.64, "Akron"), ("Streetsboro", 41.24, -81.35, "Akron"),
    ("Aurora", 41.31, -81.34, "Akron"),
    ("Kettering", 39.70, -84.15, "Dayton"), ("Huber Heights", 39.86, -84.11, "Dayton"), ("Fairborn", 39.80, -84.01, "Dayton"),
    ("Beavercreek", 39.73, -84.06, "Dayton"), ("Miamisburg", 39.63, -84.27, "Dayton"),
    ("Centerville", 39.63, -84.15, "Dayton"), ("Vandalia", 39.88, -84.19, "Dayton"), ("Englewood", 39.87, -84.31, "Dayton"),
    ("Moraine", 39.70, -84.24, "Dayton"), ("West Carrollton", 39.67, -84.26, "Dayton"),
    ("Perrysburg", 41.54, -83.64, "Toledo"), ("Maumee", 41.57, -83.67, "Toledo"), ("Sylvania", 41.71, -83.71, "Toledo"),
    ("Oregon", 41.66, -83.44, "Toledo"), ("Rossford", 41.58, -83.57, "Toledo"), ("Northwood", 41.61, -83.48, "Toledo"),
    ("Massillon", 40.78, -81.53, "Canton"), ("North Canton", 40.87, -81.40, "Canton"),
    ("Niles", 41.19, -80.75, "Youngstown"), ("Austintown", 41.09, -80.74, "Youngstown"),
    ("Girard", 41.17, -80.70, "Youngstown"), ("Struthers", 41.05, -80.59, "Youngstown"),
)
AREA = {nm: metro for nm, _la, _lo, metro in SUBURBS}
CORE = {nm: (la, lo) for nm, la, lo in CITIES if nm in AREA.values()}
# Q48 P3 (review 12-30): cities and county seats on CITIES whose county lies in a big city's metro (US Census metropolitan
# areas, by county: Lorain, Lake, Medina = Cleveland; Butler, Warren = Cincinnati; Portage = Akron; Greene, Miami = Dayton;
# Delaware, Licking, Fairfield = Columbus; Wood = Toledo; Trumbull = Youngstown) say the area too, so 'cleveland' finds
# 'near Elyria, Cleveland area'. Only within SUBURB_KM of that city, as for suburbs: farther out the camera may sit in
# another county. Not the metros' own cores. Left out on purpose: county seats of outer metro counties (Marysville, London,
# Circleville, Logan, Mount Gilead: Columbus; Georgetown: Cincinnati; Carrollton: Canton), which readers name for themselves.
METRO = {
    "Elyria": "Cleveland", "Lorain": "Cleveland", "Mentor": "Cleveland", "Painesville": "Cleveland", "Medina": "Cleveland",
    "Hamilton": "Cincinnati", "Middletown": "Cincinnati", "Lebanon": "Cincinnati",
    "Ravenna": "Akron", "Xenia": "Dayton", "Troy": "Dayton", "Piqua": "Dayton",
    "Delaware": "Columbus", "Newark": "Columbus", "Lancaster": "Columbus",
    "Bowling Green": "Toledo", "Warren": "Youngstown",
}
CITY = {nm: (la, lo) for nm, la, lo in CITIES}
SUBURB_KM = 10  # review 12-30: past this a suburb's 'X area' reached cameras outside that metro (Enon, Wayne County)
CORE_KM = 8  # a camera this close to the big city's centre is named for the big city, not the suburb
# ODOT tags some city and county cameras with their owner in front of the name: '(City of Columbus) 4th St at Long St'.
OWNER = re.compile(r"\(\s*((?:City of [^()]+)|(?:[^()]+ County))\s*\)\s*", re.I)

WAYS = {"N": "north", "S": "south", "E": "east", "W": "west"}


def route_name(t):
    """The route a camera name starts with: 'I-70 at US-68, 1234' -> 'I-70'; 'US-33 at ...' -> 'US 33'; 'SR-2 at ...' ->
    'SR 2'; 'IR-71' -> 'I-71'; a name without one -> LOCAL."""
    m = re.match(r"\s*(I|IR|US|SR)[\s-]?(\d+)\b", t or "", re.I)
    if not m:
        return LOCAL
    k = m.group(1).upper()
    return f"I-{m.group(2)}" if k in ("I", "IR") else f"{k} {m.group(2)}"


def _clean(name):
    """ODOT's camera name without its trailing camera number ('I-270 at SR-315, 2081' -> 'I-270 at SR-315')."""
    t = re.sub(r"(?:,\s*(?:D\d{2}-\d+(?:\.\d+)?|\d+(?:\.\d+)?))+\s*$", "", (name or "").strip())  # ', 2081', ', D03-010', ', D05-027.1'
    return re.sub(r"\s+", " ", t).strip(" ,")


def place(name, route):
    """The camera's place under its route heading: the route it is listed under is cut ('I-270 at SR-315' -> 'At SR-315'),
    'W of' / 'N/O' spelled out ('US-33 at W of Avery Rd' -> 'West of Avery Rd'). Other words stay as ODOT wrote them."""
    t = owner(_clean(name))[1].strip()  # the owner tag goes to the place line (where())
    t = re.sub(r"^@\s*", "At ", re.sub(r"\s@\s", " at ", t))  # '@ MM 210.5 Belmont EB Rest Area'
    if route != LOCAL:
        m = re.match(r"\s*(?:I|IR|US|SR)[\s-]?\d+\b\s*", t, re.I)
        if m and route_name(t) == route:
            rest = t[m.end():].strip(" ,:-")
            if rest and not rest.startswith("/"):  # 'US-22/3 at ...', 'US-27/Colerain Ave at ...': two routes, name kept whole
                t = rest
                if re.match(r"(?i)at\s+", t):
                    t = "At " + t[2:].lstrip()
    t = re.sub(r"\b([NSEW])\s*/\s*O\b", lambda m: WAYS[m.group(1)] + " of", t)
    t = re.sub(r"\b([NSEW])\s+of\b", lambda m: WAYS[m.group(1)] + " of", t)
    t = re.sub(r"^At\s+((?:north|south|east|west) of)\b", lambda m: m.group(1), t, flags=re.I)  # 'At W of Avery Rd' -> 'West of Avery Rd'
    return (t[:1].upper() + t[1:]) if t else _clean(name)


def _km(la, lo, cla, clo):
    return 6371 * math.hypot(math.radians(lo - clo) * math.cos(math.radians((la + cla) / 2)), math.radians(la - cla))


def town(c):
    """'near <city>' source: the nearest CITIES or SUBURBS entry within NEAR_KM of the camera, or ''. A camera within CORE_KM
    of its suburb's big city names the big city (I-70 at Kelton Ave is Columbus to a reader, not Bexley)."""
    la, lo = c.get("lat"), c.get("lon")
    if la is None or lo is None:
        return ""
    best, bd = "", NEAR_KM
    for nm, cla, clo, *_ in CITIES + SUBURBS:
        d = _km(la, lo, cla, clo)
        if d < bd and (nm not in AREA or d <= SUBURB_KM):  # a suburb (and its 'area') only close by
            best, bd = nm, d
    core = AREA.get(best)
    if core and _km(la, lo, *CORE[core]) <= CORE_KM:
        return core
    return best


def county(_c):
    """OHGO lists no county."""
    return ""


def owner(name):
    """ODOT's owner tag in front of a name -> ('City of Columbus', '4th St at Long St'); ('', name) when there is none."""
    m = OWNER.match((name or "").strip())
    return (re.sub(r"\s+", " ", m.group(1)).strip(), (name or "").strip()[m.end():]) if m else ("", name or "")


def area(c, t):
    """The big city whose area the camera's 'near' town is in: a suburb's metro, or a METRO city's within SUBURB_KM of it."""
    if t in AREA:
        return AREA[t]
    if t in METRO and _km(c["lat"], c["lon"], *CITY[t]) <= SUBURB_KM:
        return METRO[t]
    return ""


def where(c):
    """The grey place line under a row: 'near Columbus', 'near Mason, Cincinnati area' for a suburb on our list (or a METRO
    city close by: 'near Elyria, Cleveland area'), or ''.
    A camera ODOT tags 'City of X' says so instead ('City of Columbus camera': the city is ODOT's word, so no guess
    beside it); a county tag goes in front of our 'near' ('Franklin County camera, near Columbus')."""
    tag = owner(c.get("n"))[0]
    if tag.lower().startswith("city of "):
        return f"{tag} camera"
    t = town(c)
    a = area(c, t) if t else ""
    near = (f"near {t}" + (f", {a} area" if a else "")) if t else ""
    return ", ".join(x for x in (f"{tag} camera" if tag else "", near) if x)


def _num(v):
    try:
        v = round(float(v), 5)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) and v != 0 else None


def slim(d):
    """OHGO's `cameras` answer -> [{n, r, lat, lon, i}], one row per view with an image on ODOT's camera server (Ohio
    positions only). Raises on an answer without the 'results' list (the caller then keeps our older copy)."""
    rows, seen = [], set()
    for c in d["results"]:
        if not isinstance(c, dict):
            continue
        la, lo = _num(c.get("latitude")), _num(c.get("longitude"))
        if la is not None and lo is not None and not (38.2 < la < 42.4 and -85.0 < lo < -80.3):
            la = lo = None  # outside Ohio: no position rather than a wrong one
        for v in c.get("cameraViews") or []:
            if not isinstance(v, dict):
                continue
            img = str(v.get("largeUrl") or v.get("smallUrl") or "").strip()
            if not IMG.fullmatch(img):
                continue
            img = img.replace(" ", "%20")  # 'CMH/I-70 at MM 88.jpg': a link must not hold a raw space
            if img in seen:
                continue
            seen.add(img)
            n = _clean(str(c.get("location") or c.get("description") or v.get("mainRoute") or ""))[:90]
            if not n:
                continue
            rows.append({"n": n, "r": route_name(n), "lat": la, "lon": lo, "i": img})
    return rows


def read(body):
    """The answer's bytes -> slim() rows, or None for an answer we cannot use."""
    try:
        rows = slim(json.loads(body))
        return rows if len(rows) >= MIN_ROWS else None
    except (ValueError, KeyError, TypeError, AttributeError):
        return None


def merge(rows, old, now, tried=False):
    """This build's rows (or None) over our copy {"t", "cams", "asked"}: new rows replace it; else ours stays while younger
    than KEEP_MAX. tried: we asked ODOT this build and got nothing usable, so the 6-hour wait counts from now (a refused key
    is not asked again every 15 minutes). Returns the copy (n = 0 when there is nothing to show)."""
    if rows:
        return {"t": now.isoformat(), "asked": now.isoformat(), "cams": rows, "n": len(rows)}
    t = oldest(old)
    if t and now - t <= KEEP_MAX and (old or {}).get("cams"):
        out = {"t": old["t"], "cams": old["cams"], "n": len(old["cams"])}
        if tried or old.get("asked"):
            out["asked"] = now.isoformat() if tried else old["asked"]
        return out
    return {"cams": [], "n": 0}


def oldest(copy):
    try:
        return datetime.fromisoformat(copy["t"])
    except (KeyError, TypeError, ValueError):
        return None


def asked(copy):
    try:
        return datetime.fromisoformat(copy["asked"])
    except (KeyError, TypeError, ValueError):
        return oldest(copy)


def cameras(copy):
    """Every camera once (by image address), from our copy."""
    seen, out = set(), []
    for c in (copy or {}).get("cams") or []:
        if c.get("i") and c["i"] not in seen:
            seen.add(c["i"])
            out.append(dict(c))
    return out


def route_key(r):
    """Interstates first, then US routes, then state routes, each by number; other roads last."""
    if r == LOCAL:
        return (3, 0)
    kind, num = (r.split("-") if r.startswith("I-") else r.split(" "))
    return ({"I": 0, "US": 1, "SR": 2}.get(kind, 3), int(num) if num.isdigit() else 0)


def by_route(cams):
    """As ca_cams.by_route (order along the main line through the positions); other roads by nearest city, then name."""
    import ca_cams
    local = [c for c in cams if c["r"] == LOCAL]
    out = [g for g in ca_cams.by_route([c for c in cams if c["r"] != LOCAL]) if g[0] != LOCAL]
    out.sort(key=lambda g: route_key(g[0]))
    for i, (r, way, cs) in enumerate(out):  # Ohio's road pages run north-south roads from the south (Cincinnati) up
        if way == "north to south":
            placed = [c for c in cs if c["lat"] is not None and c["lon"] is not None]
            out[i] = (r, "south to north", placed[::-1] + [c for c in cs if c not in placed])  # no position: still last
    if local:
        out.append((LOCAL, "", sorted(local, key=lambda c: (where(c) or "~", place(c["n"], LOCAL)))))
    return out
