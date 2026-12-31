#!/usr/bin/env python3
"""Every UDOT (Utah) camera, for the full Utah camera page (Q48 step 4, OWNER D66, docs/plan/full-camera-pages.md).

Source: UDOT's traffic API `cameras` list (udottraffic.utah.gov/api/v2/get/cameras; 2,097 cameras with one view each, all
'Enabled', on 2026-12-30). Key: repo secret UDOT_KEY, which UDOT's API takes only in the URL query, so the URL is built here
at call time and never printed, saved or put in a page; the call never follows a redirect. Ten calls per 60 s are allowed:
the collect makes 3 a run, this list one at most every EVERY.

Terms (re-read 2026-12-30: udottraffic.utah.gov/about/disclaimer and /developers/doc): the API is offered so developers can
build traffic apps; the only text is UDOT's disclaimer (published automatically, no guarantee of accuracy or timeliness, use
at own risk), shown on every Utah page. No reuse limit is stated. Images at udottraffic.utah.gov/map/Cctv/{view} answer any
referrer with 'Access-Control-Allow-Origin: *' (read 2026-12-30), so a visitor's browser may load one UDOT image when they
tap a row, as on the Caltrans, Ohio and Washington pages. We copy no image here and read none.

UDOT renumbered its camera views between 2026-12-25 and 12-30 (Alta: 178136 -> 183003); the old numbers still answer with
the same image for now. Our pass pages moved to the new numbers (config/passes.json, 2026-12-30), so a list row names our
page only when its image URL is exactly one we copy: never matched by route and milepost (a reused or nearby view would
name our page unchecked).

UDOT's `Location` reads '<road> [direction] @ <cross street or place> [/ MP <n>], <city or county code>'
('Little Cottonwood Rd / SR-210 WB @ Alta / MP 12.16, ALT'). The route is the first I-, US- or SR- number before the '@';
a camera with none is listed under city streets. The trailing code is dropped: `town()` names the nearest city on our own
list within NEAR_KM instead, shown as 'near Sandy'.
"""
import json
import math
import re
from datetime import datetime, timedelta

API = "https://www.udottraffic.utah.gov/api/v2/get/cameras?key={key}&format=json"
NAME = "ut_cams.json"
EVERY = timedelta(hours=6)       # ask UDOT again after this (one call, ~660 KB)
KEEP_MAX = timedelta(days=7)     # our copy older than this is dropped, never shown as current
IMG = re.compile(r"https://(?:www\.)?udottraffic\.utah\.gov/map/Cctv/\d+", re.I)
MIN_ROWS = 1000  # UDOT listed 2,097 cameras on 2026-12-30: a much shorter answer is a broken one, not fewer cameras
LOCAL = "City streets and other roads"
KINDS = {3: "City streets and other roads"}
NEAR_KM = 20
# Canyon roads: a straight line crosses the ridge ('Alta ... near Park City', review 12-30), so their cameras name no city
NO_NEAR = {"SR 210", "SR 190", "SR 92", "SR 144", "SR 65", "SR 35", "SR 39", "SR 158"}  # not SR 224: Park City streets

# Utah cities and towns ("Washington, UT": "near Washington" read as the state, Q48 P3), centre to about 0.01 degree (for 'near X' only; never shown as a camera's exact place). No ski towns
# such as Alta: 'near Alta' read as Little Cottonwood for a camera over the ridge in American Fork Canyon (review 12-30).
CITIES = (
    ("Salt Lake City", 40.76, -111.89), ("West Valley City", 40.69, -112.00), ("West Jordan", 40.61, -111.94),
    ("Provo", 40.23, -111.66), ("Orem", 40.30, -111.69), ("Sandy", 40.57, -111.86), ("Ogden", 41.22, -111.97),
    ("St. George", 37.10, -113.58), ("Layton", 41.06, -111.97), ("South Jordan", 40.56, -111.93), ("Lehi", 40.39, -111.85),
    ("Taylorsville", 40.67, -111.94), ("Logan", 41.74, -111.83), ("Murray", 40.67, -111.89), ("Draper", 40.52, -111.86),
    ("Bountiful", 40.89, -111.88), ("Riverton", 40.52, -111.94), ("Herriman", 40.51, -112.03), ("Spanish Fork", 40.11, -111.65),
    ("Roy", 41.16, -112.03), ("Pleasant Grove", 40.36, -111.74), ("Tooele", 40.53, -112.30), ("Cottonwood Heights", 40.62, -111.81),
    ("Springville", 40.17, -111.61), ("Cedar City", 37.68, -113.06), ("Kaysville", 41.04, -111.94), ("Clearfield", 41.11, -112.03),
    ("Syracuse", 41.09, -112.06), ("Holladay", 40.67, -111.82), ("American Fork", 40.38, -111.80), ("Saratoga Springs", 40.35, -111.90),
    ("Eagle Mountain", 40.31, -112.01), ("Washington, UT", 37.13, -113.51), ("Hurricane", 37.18, -113.29), ("Heber City", 40.51, -111.41),
    ("Park City", 40.65, -111.50), ("Brigham City", 41.51, -112.02), ("Payson", 40.04, -111.73), ("Nephi", 39.71, -111.84),
    ("Price", 39.60, -110.81), ("Vernal", 40.46, -109.53), ("Roosevelt", 40.30, -109.99), ("Moab", 38.57, -109.55),
    ("Richfield", 38.77, -112.08), ("Fillmore", 38.97, -112.32), ("Beaver", 38.28, -112.64), ("Kanab", 37.05, -112.53),
    ("Panguitch", 37.82, -112.44), ("Green River", 38.99, -110.16), ("Monticello", 37.87, -109.34), ("Blanding", 37.62, -109.48),
    ("Manti", 39.27, -111.64), ("Ephraim", 39.36, -111.59), ("Delta", 39.35, -112.58), ("Wendover", 40.74, -114.04),
    ("Tremonton", 41.71, -112.17), ("Morgan", 41.04, -111.68), ("Coalville", 40.92, -111.40), ("Duchesne", 40.16, -110.40),
    ("Castle Dale", 39.21, -111.02), ("Huntington", 39.33, -110.96), ("Loa", 38.40, -111.64), ("Escalante", 37.77, -111.60),
    ("Torrey", 38.30, -111.42), ("Kamas", 40.64, -111.28), ("Midway", 40.51, -111.47),
    ("Snowville", 41.97, -112.71), ("Garden City", 41.95, -111.39), ("Bluff", 37.28, -109.55), ("Ivins", 37.17, -113.68),
    ("Santa Clara", 37.13, -113.65), ("La Verkin", 37.20, -113.27), ("Springdale", 37.19, -113.00), ("Mount Pleasant", 39.55, -111.46),
    ("Gunnison", 39.16, -111.82), ("Salina", 38.96, -111.86), ("Scipio", 39.24, -112.10), ("Parowan", 37.84, -112.83),
    ("Helper", 39.68, -110.85), ("Wellington", 39.54, -110.74), ("Grantsville", 40.60, -112.46), ("North Salt Lake", 40.85, -111.91),
    ("Farmington", 40.98, -111.89), ("Centerville", 40.92, -111.87), ("Midvale", 40.61, -111.90), ("South Salt Lake", 40.72, -111.89),
    ("Lindon", 40.34, -111.72), ("Highland", 40.43, -111.79), ("Mapleton", 40.13, -111.58), ("Magna", 40.71, -112.10),
    ("Kearns", 40.66, -111.99), ("Millcreek", 40.69, -111.875), ("Bluffdale", 40.49, -111.94), ("Vineyard", 40.30, -111.75),
    ("Santaquin", 39.98, -111.79), ("Perry", 41.47, -112.03), ("Smithfield", 41.84, -111.83), ("Hyrum", 41.63, -111.85),
    ("Huntsville", 41.26, -111.77), ("Eden", 41.30, -111.82), ("Fruit Heights", 41.03, -111.90),
)

ROUTE = re.compile(r"\b(I|US|SR|UT)[\s-]?(\d+)\b", re.I)
DIRS = {"NB": "NB", "SB": "SB", "EB": "EB", "WB": "WB"}
MP = re.compile(r"\s*/\s*(?:MP|Milepost)\s*(\d*\.?\d+)\s*$|^\s*(?:MP|Milepost)\s*(\d*\.?\d+)\s*$", re.I)
MP_HEAD = re.compile(r"^\s*(?:MP|Milepost)\s*(\d*\.?\d+)\s*/\s*(\S.*)$", re.I)  # '@ MP 338.28 / 5600 S' (6 rows, I-15 Davis/Weber)
RAMP = re.compile(r"\s*\b(Off|On)-?ramp\b\s*", re.I)  # 'I-15 Off-ramp NB @ 10600 S': the row's own route's ramp
CODE = re.compile(r"\s+(?!(?:NB|SB|EB|WB)\b)[A-Z]{2,3}\s*$")  # UDOT's trailing city or county code (', SLC'; '... Ramp TRE')
DUAL = re.compile(r"\b(I|US|SR)-(\d+)/(\d+)\b")  # 'US-89/91': two routes on one road -> 'US-89/US-91'
TAIL = re.compile(r"\s+(?:[NSEW]|NB|SB|EB|WB|RWIS|Ramps?)\b.*$")  # 'I-215 S EB', 'SR-210 WB', 'I-70 RWIS WB' -> the route alone


def _route(m):
    k = m.group(1).upper()
    return f"I-{m.group(2)}" if k == "I" else f"{'US' if k == 'US' else 'SR'} {m.group(2)}"


def _split(loc):
    """'Little Cottonwood Rd / SR-210 WB @ Alta / MP 12.16, ALT' -> ('Little Cottonwood Rd / SR-210 WB', 'Alta / MP 12.16',
    ''); a trailing note after the code is the third part ('... / MP 126.82, SLC (Tunnel)' -> 'Tunnel'); no '@' -> b ''."""
    t = re.sub(r"\s+", " ", (loc or "").replace("\xa0", " ")).strip()
    note = ""
    m = re.search(r"\s*\(([^()]{1,20})\)\s*$", t)
    if m and re.search(r",\s*[A-Z]{2,3}\s*$", t[:m.start()]):  # '..., SND (Tunnel)': UDOT's note after its code
        note, t = m.group(1).strip(), t[:m.start()]
    t = re.sub(r",\s*[A-Z]{2,3}\s*$", "", t)  # ', SLC', ', WB' (Weber County): after a comma always a code
    t = CODE.sub("", t).strip(" ,")
    t = re.sub(r",\s*[A-Z]{2,3}(?=\s*/)", "", t)  # '@ 1600 S,SPV / 2700 N,SPF': codes inside the name
    t = DUAL.sub(lambda m: f"{m.group(1)}-{m.group(2)}/{m.group(1)}-{m.group(3)}", t)
    a, _, b = t.partition("@")
    return a.strip(" /,"), b.strip(" /,"), note


def route_name(loc):
    """The route of a camera: the first I-, US- or SR- number before the '@' ('Bangerter Hwy / SR-154 NB @ 7000 S' ->
    'SR 154'; 'I-80 WB @ ...' -> 'I-80'); none -> LOCAL (city streets, 'Traverse Mtn Blvd @ Fox Canyon Rd'). Two routes on one
    road ('US-89/91', Cache Valley) -> the second: UDOT's mileposts there are US 91's (review 12-30)."""
    raw = re.sub(r"\s+", " ", (loc or "")).partition("@")[0]
    d = DUAL.search(raw)
    if d:
        return _route(ROUTE.match(f"{d.group(1)}-{d.group(3)}"))
    m = ROUTE.search(_split(loc)[0])
    return _route(m) if m else LOCAL


def mp_of(loc):
    """The milepost UDOT writes after the '@' ('... @ Alta / MP 12.16' -> 12.16; '@ Milepost 205' -> 205.0), or None."""
    m = MP.search(_split(loc)[1])
    if not m:
        return None  # a milepost written first ('@ MP 338.28 / 5600 S') is shown, not sorted by: 338.28 puts 5600 S south of 5800 S
    v = m.group(1) or m.group(2)
    return float(v)


def place(loc, route):
    """The camera's place under its route heading: 'I-80 WB @ 1900 W / MP 117.47' -> '1900 W, WB (MP 117.47)';
    'I-15 SB @ Milepost 105.7' -> 'Milepost 105.7, SB'; 'Bangerter Hwy / SR-154 NB @ 7000 S' -> 'Bangerter Hwy at 7000 S, NB';
    'I-70 RWIS WB @ Ghost Rocks / MP 123.11' -> 'Ghost Rocks weather station, WB (MP 123.11)'; a city-street camera keeps its
    names ('100 S at Flood St / 400 E'). The trailing city or county code is dropped."""
    a, b, note = _split(loc)
    if route == LOCAL:
        return plain((f"{a} at {b}" if b else a) + (f", {note.lower() if note.istitle() else note}" if note else ""), True)
    words = [w.strip() for w in a.split("/")]
    others, way, rwis, ramp = [], "", False, ""
    ramps = bool(re.search(r"(?<!-)\bRamps?\b", a, re.I))  # 'NB Ramps', not 'Off-ramp'
    for w in words:
        tags = re.findall(r"\b(NB|SB|EB|WB|RWIS)\b", w)
        way = way or next((t for t in tags if t in DIRS), "")
        rwis = rwis or "RWIS" in tags
        if ROUTE.match(w):
            own = ROUTE.fullmatch(TAIL.sub("", RAMP.sub(" ", w)).strip() or "-")
            if (rm := RAMP.search(w)) and own and _route(own) == route and len(words) == 1 and b:
                ramp = ramp or f"{rm.group(1).title()}-ramp"  # 'I-15 Off-ramp NB' / 'I-215 N Off-ramp WB' on its own route
                w = RAMP.sub(" ", w).strip()
            base = TAIL.sub("", w).strip()
            m = ROUTE.fullmatch(base)
            if m and _route(m) == route:
                continue
            others.append(base)  # another route on the same road ('US-89/US-91', 'SR-85'): kept as written
            continue
        w = re.sub(r"(?:^|\s+)\b(?:NB|SB|EB|WB|RWIS|Ramps?)\b", "", w).strip()  # a road name ('Bangerter Hwy', 'Main St')
        w = re.sub(r"^\((.*)\)$", r"\1", w).strip()  # 'SB Ramp (Black Mountain Dr)' -> 'Black Mountain Dr'
        if w:
            others.append(w)
    m = MP.search(b)
    mp = (m.group(1) or m.group(2)) if m else None
    cross = MP.sub("", b).strip(" /,") if mp else b
    if not mp and (h := MP_HEAD.match(b)):  # milepost first: '@ MP 338.28 / 5600 S' -> '5600 S, NB (MP 338.28)'
        mp, cross = h.group(1), h.group(2).strip(" /,")
    mp = ("0" + mp if mp and mp.startswith(".") else mp)
    if cross and ramp and not others:
        name = f"{ramp} at {cross}"  # 'Off-ramp at 10600 S / SR-151, NB (MP 293.62)'
    elif cross:
        name = f"{' / '.join(others)} at {cross}" if others else cross
        if rwis:
            name += " weather station"
    elif rwis and mp:
        name = (" / ".join(others) + ", " if others else "") + f"weather station at milepost {mp}"
    else:
        name = (" / ".join(others) + ", " if others else "") + (f"Milepost {mp}" if mp else (a or route))
    if way:
        name += f", {way}{' ramps' if ramps else ''}"
    elif ramps:
        name += ", ramps"
    if note:  # UDOT's note after its code: 'Tunnel', 'Upper', 'Local', 'HUB'
        name += f", {note.lower() if note.istitle() else note}"
    if mp and cross:
        name += f" (MP {mp})"
    name = plain(name)
    return name[:1].upper() + name[1:]


def plain(t, local=False):
    """UDOT's shorthand in a shown name, in words (Q48 P3 12-30): 'POE' = port of entry ('North of POE' -> 'North of the port
    of entry'); 'Off-ramp' inside a name in lower case; on city streets and other roads 'RWIS' = weather station ('Portable
    RWIS 4' -> 'Portable weather station 4')."""
    t = re.sub(r"\b(of|at|to|near) POE\b", r"\1 the port of entry", t)
    t = re.sub(r"\bPOEs?\b", "port of entry", t)
    t = re.sub(r"(?<=\S )\b(Off|On)-?ramp\b", lambda m: m.group(1).lower() + "-ramp", t)
    if local:
        t = re.sub(r"\bRWIS\b", "weather station", t)
    return t


def town(c):
    """'near <city>' source: the nearest CITIES entry within NEAR_KM of the camera, or ''."""
    la, lo = c.get("lat"), c.get("lon")
    if la is None or lo is None:
        return ""
    best, bd = "", NEAR_KM
    for nm, cla, clo in CITIES:
        d = 6371 * math.hypot(math.radians(lo - clo) * math.cos(math.radians((la + cla) / 2)), math.radians(la - cla))
        if d < bd:
            best, bd = nm, d
    return best


def county(_c):
    """UDOT's code is dropped (some are cities, some counties)."""
    return ""


def where(c):
    """The grey place line under a row: 'near Sandy', or '' (also when the row's shown name already says the city)."""
    if c.get("r") in NO_NEAR or (c.get("r") != LOCAL and re.search(r"\b(Canyon|Cyn)\b", c.get("n") or "", re.I)):
        return ""
    t = town(c)
    return f"near {t}" if t and t.lower() not in place(c.get("n") or "", c.get("r") or LOCAL).lower() else ""


def _num(v):
    try:
        v = round(float(v), 5)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) and v != 0 else None


def slim(d):
    """UDOT's `cameras` answer (a list) -> [{n, r, mp, lat, lon, i}], one row per enabled view on UDOT's image server (Utah
    positions only). Raises on an answer that is not a list (the caller then keeps our older copy)."""
    if not isinstance(d, list):
        raise TypeError("not a list")
    rows, seen = [], set()
    for c in d:
        if not isinstance(c, dict):
            continue
        n = re.sub(r"\s+", " ", str(c.get("Location") or "").replace("\xa0", " ")).strip()[:110]
        if not n:
            continue
        la, lo = _num(c.get("Latitude")), _num(c.get("Longitude"))
        if la is not None and lo is not None and not (36.9 < la < 42.1 and -114.1 < lo < -108.9):
            la = lo = None  # outside Utah: no position rather than a wrong one
        for v in c.get("Views") or []:
            if not isinstance(v, dict) or str(v.get("Status") or "Enabled") != "Enabled":
                continue
            img = str(v.get("Url") or "").strip()
            if not IMG.fullmatch(img) or img.lower() in seen:
                continue
            seen.add(img.lower())
            r = route_name(n)
            rows.append({"n": n, "r": r, "mp": mp_of(n) if r != LOCAL else None, "lat": la, "lon": lo, "i": img})
    return rows


def read(body):
    """The answer's bytes -> slim() rows, or None for an answer we cannot use."""
    try:
        rows = slim(json.loads(body))
        return rows if len(rows) >= MIN_ROWS else None
    except (ValueError, KeyError, TypeError, AttributeError):
        return None


def merge(rows, old, now, tried=False):
    """As oh_cams.merge: new rows replace our copy; else ours stays while younger than KEEP_MAX; tried = we asked this build
    and got nothing usable, so the next ask waits EVERY from now."""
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
    """Every camera once (by image address), from our copy; route and milepost worked out again from UDOT's words, so a
    copy saved by an older build follows today's rules (review 12-30)."""
    seen, out = set(), []
    for c in (copy or {}).get("cams") or []:
        if c.get("i") and c["i"].lower() not in seen and c.get("n"):
            seen.add(c["i"].lower())
            r = route_name(c["n"])
            out.append(dict(c, r=r, mp=mp_of(c["n"]) if r != LOCAL else None))
    return out


def by_mp(cs):
    """True when a route runs in milepost order: at least two cameras, and two thirds of them, carry a UDOT milepost."""
    n = sum(1 for c in cs if c.get("mp") is not None)
    return n >= 2 and n * 3 >= len(cs) * 2


def route_key(r):
    """Interstates, US routes, state routes (each by number), then city streets."""
    if r == LOCAL:
        return (3, 0)
    kind, num = (r.split("-", 1) if r.startswith("I-") else r.split(" ", 1))
    return ({"I": 0, "US": 1, "SR": 2}.get(kind, 3), int(num) if num.isdigit() else 0)


def _km(a, b):
    return 6371 * math.hypot(math.radians(a["lon"] - b["lon"]) * math.cos(math.radians((a["lat"] + b["lat"]) / 2)),
                             math.radians(a["lat"] - b["lat"]))


def _way(cs):
    """Which way mileposts run on this route, from the positions of its lowest and highest milepost cameras."""
    pts = [c for c in cs if c.get("mp") is not None and c["lat"] is not None and c["lon"] is not None]
    if len(pts) < 2:
        return ""
    lo, hi = min(pts, key=lambda c: c["mp"]), max(pts, key=lambda c: c["mp"])
    dy = hi["lat"] - lo["lat"]
    dx = (hi["lon"] - lo["lon"]) * math.cos(math.radians(lo["lat"]))
    if abs(dy) >= abs(dx):
        return "south to north" if dy > 0 else "north to south"
    return "west to east" if dx > 0 else "east to west"


def by_route(cams):
    """[(route, way, [cams in order])]: a route where two thirds of the cameras (at least two) carry a UDOT milepost (by_mp) runs in milepost order, each
    camera without one placed next to the nearest camera that has one; other routes in order along the main line through
    their positions (ca_cams.by_route). City streets last, by nearest city, then name."""
    import ca_cams
    groups = {}
    for c in cams:
        groups.setdefault(c["r"], []).append(c)
    out = []
    for r in sorted(groups, key=route_key):
        cs = groups[r]
        if r == LOCAL:
            out.append((r, "", sorted(cs, key=lambda c: (town(c) or "~", c["n"]))))
            continue
        with_mp = [c for c in cs if c.get("mp") is not None]
        if not by_mp(cs):  # under two thirds with a milepost: order by position
            out.extend(ca_cams.by_route(cs))
            continue
        placed = sorted((c for c in with_mp if c["lat"] is not None and c["lon"] is not None), key=lambda c: c["mp"])
        pos = {id(c): i for i, c in enumerate(next(g[2] for g in ca_cams.by_route(cs)))}  # along the road, for ties
        lo, hi = (placed[0], placed[-1]) if placed else (None, None)
        flip = bool(lo and hi and pos[id(lo)] > pos[id(hi)])  # position order runs against the mileposts

        def key(c):
            """A camera without a milepost goes beside its nearest milepost camera N: on the side of N's neighbour along
            the road when it is nearer that neighbour than N is (between them), else beyond N (past the first or last);
            several there run in their order along the road (review 12-30: they were by name)."""
            along = (-pos[id(c)] if flip else pos[id(c)])
            if c.get("mp") is not None:
                return (0, c["mp"], along)
            if c["lat"] is None or c["lon"] is None or not placed:
                return (1, 0, along)
            j = min(range(len(placed)), key=lambda k: _km(c, placed[k]))
            near, prev, nxt = placed[j], placed[j - 1] if j else None, placed[j + 1] if j + 1 < len(placed) else None
            if prev and _km(c, prev) < _km(near, prev):
                return (0, near["mp"] - 0.001, along)
            if nxt and _km(c, nxt) < _km(near, nxt):
                return (0, near["mp"] + 0.001, along)
            return (0, near["mp"] + (0.001 if prev or not nxt else -0.001), along)
        out.append((r, _way(cs), sorted(cs, key=key)))
    return out

