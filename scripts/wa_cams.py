#!/usr/bin/env python3
"""Every WSDOT camera, for the full Washington camera page (Q48 step 3, OWNER D66, docs/plan/full-camera-pages.md).

Source: WSDOT's public ArcGIS layer TravelInfoCamerasWeather (no key; 1,710 cameras on 2026-12-30, 1,635 of them on WSDOT's
own image server images.wsdot.wa.gov,
1,634 different images). Terms (read 2026-12-28 and 2026-12-30; docs/research/ads-terms-2026-12-28.md,
config/SOURCES.md): the layer is for "low volume" use by partners, "private businesses, and the general public"; WSDOT's
'Use of travel information' policy (2026-12-09) lets third parties display its data with the credit "Camera image provided by
WSDOT", unaltered. One call at most every EVERY is low volume; a visitor's browser loads one WSDOT image only when they tap a
row (images.wsdot.wa.gov answers without a referrer check, read 2026-12-30).

Only WSDOT's own image server counts: the layer also lists ODOT TripCheck images (Interstate Bridge, Oregon roads: ODOT says
mirror, never hotlink) and a few airports', cities' and parks' own webcams; none of those is shown.

We copy no image here and read none: each camera is one text row. WSDOT camera titles carry the route and milepost
('I-90 at MP 52: Snoqualmie Summit'), so cameras run in milepost order along each route. WSDOT gives no town:
`town()` names the nearest city on our own list within NEAR_KM, shown as 'near Seattle'.
"""
import json
import math
import re
from datetime import datetime, timedelta

URL = ("https://data.wsdot.wa.gov/arcgis/rest/services/TravelInformation/TravelInfoCamerasWeather/FeatureServer/0/query"
       "?where=1%3D1&outFields=CameraTitle,ImageURL&outSR=4326&f=json")
NAME = "wa_cams.json"
EVERY = timedelta(hours=6)       # ask WSDOT again after this (one call, ~390 KB)
KEEP_MAX = timedelta(days=7)     # our copy older than this is dropped, never shown as current
IMG = re.compile(r"https://images\.wsdot\.wa\.gov/[A-Za-z0-9_\-./@]+\.jpe?g", re.I)  # 'Medium_Delaney@us12.jpg'
MIN_ROWS = 1000  # WSDOT listed 1,635 of its own cameras on 2026-12-30: a much shorter answer is a broken one
LOCAL = "Other WSDOT cameras"
FERRY = "Ferry terminals (WSF)"
AIRPORT = "Airports"
OTHER = (FERRY, AIRPORT, LOCAL)
KINDS = {3: "Ferry terminals", 4: "Airports", 5: "Other cameras"}  # headings past interstates, US highways and state routes
US_ROUTES = {"2", "12", "97", "97A", "101", "195", "197", "395", "730"}  # WSDOT titles sometimes write 'SR 101'
NEAR_KM = 25

# Washington cities and towns, centre to about 0.01 degree (for 'near X' only; never shown as a camera's exact place)
CITIES = (
    ("Seattle", 47.61, -122.33), ("Spokane", 47.66, -117.43), ("Tacoma", 47.25, -122.44), ("Vancouver", 45.64, -122.66),
    ("Bellevue", 47.61, -122.20), ("Kent", 47.38, -122.23), ("Everett", 47.98, -122.20), ("Renton", 47.48, -122.21),
    ("Spokane Valley", 47.67, -117.24), ("Federal Way", 47.32, -122.31), ("Yakima", 46.60, -120.51),
    ("Kirkland", 47.68, -122.21), ("Bellingham", 48.75, -122.48), ("Kennewick", 46.21, -119.14), ("Auburn", 47.31, -122.23),
    ("Pasco", 46.24, -119.10), ("Marysville", 48.05, -122.18), ("Lakewood", 47.17, -122.52), ("Redmond", 47.67, -122.12),
    ("Shoreline", 47.76, -122.34), ("Richland", 46.29, -119.28), ("Olympia", 47.04, -122.90), ("Lacey", 47.03, -122.82),
    ("Bremerton", 47.57, -122.63), ("Lynnwood", 47.82, -122.32), ("Puyallup", 47.19, -122.29), ("Burien", 47.47, -122.35),
    ("Issaquah", 47.53, -122.03), ("Wenatchee", 47.42, -120.31), ("Mount Vernon", 48.42, -122.33),
    ("Walla Walla", 46.06, -118.34), ("Longview", 46.14, -122.94), ("Ellensburg", 47.00, -120.55),
    ("Moses Lake", 47.13, -119.28), ("Pullman", 46.73, -117.18), ("Port Angeles", 48.12, -123.43),
    ("Aberdeen", 46.98, -123.82), ("Centralia", 46.72, -122.95), ("Chehalis", 46.66, -122.96),
    ("Port Orchard", 47.54, -122.64), ("Gig Harbor", 47.33, -122.58), ("Anacortes", 48.51, -122.61),
    ("Oak Harbor", 48.29, -122.64), ("Sunnyside", 46.32, -120.01), ("Ritzville", 47.13, -118.38), ("Colfax", 46.88, -117.36),
    ("Clarkston", 46.42, -117.05), ("Ephrata", 47.32, -119.55), ("Omak", 48.41, -119.53), ("Colville", 48.55, -117.91),
    ("Goldendale", 45.82, -120.82), ("Stevenson", 45.70, -121.88), ("Shelton", 47.22, -123.10),
    ("Port Townsend", 48.12, -122.76), ("Leavenworth", 47.60, -120.66), ("Cle Elum", 47.20, -120.94),
    ("North Bend", 47.50, -121.79), ("Monroe", 47.86, -121.97), ("Arlington", 48.20, -122.13), ("Ferndale", 48.85, -122.59),
    ("Blaine", 48.99, -122.75), ("Burlington", 48.48, -122.33), ("Tumwater", 47.01, -122.91), ("Toppenish", 46.38, -120.31),
    ("Prosser", 46.21, -119.77), ("Othello", 46.83, -119.18), ("Chelan", 47.84, -120.02), ("Winthrop", 48.48, -120.19),
    ("Packwood", 46.61, -121.67), ("Morton", 46.56, -122.27), ("Forks", 47.95, -124.39), ("Long Beach", 46.35, -124.05),
    ("White Salmon", 45.73, -121.49), ("Camas", 45.59, -122.40), ("Battle Ground", 45.78, -122.53),
    ("Woodland", 45.90, -122.74), ("Kelso", 46.15, -122.91), ("Tukwila", 47.47, -122.26), ("Edmonds", 47.81, -122.38),
    ("Mukilteo", 47.94, -122.30), ("Bothell", 47.76, -122.21), ("Snohomish", 47.91, -122.10), ("Enumclaw", 47.20, -121.99),
    ("Silverdale", 47.64, -122.69), ("Poulsbo", 47.74, -122.65), ("Cheney", 47.49, -117.58), ("Deer Park", 47.95, -117.48),
    ("Quincy", 47.23, -119.85), ("Vantage", 46.95, -119.99), ("Selah", 46.65, -120.53), ("Davenport", 47.65, -118.15),
    ("Newport", 48.18, -117.04), ("Republic", 48.65, -118.74), ("Sedro-Woolley", 48.50, -122.24), ("Lynden", 48.95, -122.45),
    ("Mercer Island", 47.57, -122.22), ("SeaTac", 47.44, -122.30), ("Dayton", 46.32, -117.98), ("Easton", 47.24, -121.18),
    ("Skykomish", 47.71, -121.36), ("Concrete", 48.54, -121.75), ("Grand Coulee", 47.94, -119.00),
)

MP = re.compile(r"^(?P<pre>.*?)\s*(?:(?:\bat\b|@)?\s*\bMP\.?\s*|(?:\bat\b|@)\s*(?=[\d.]+:))(?P<mp>\d*\.?\d+[A-Z]?)\b(?P<post>[^:]*):?\s*(?P<rest>.*)$",
                re.I)  # 'at MP 3.2: X', '@ MP 127: X', 'MP 251.5: X', 'at MP .7: X', 'at 133.7: X' (no 'MP')
VIEW = re.compile(r"\s*\((\d{1,2})\)$")  # 'Tyler Interchange (1)': WSDOT numbers several cameras at one site
ROUTE = re.compile(r"\s*(I|SR|US)[\s-]?(\d+[A-Z]?)\b", re.I)


def route_name(title, img=""):
    """The route a WSDOT camera title starts with: 'I-90 at MP 52: ...' -> 'I-90'; 'SR 167 at ...' -> 'SR 167'; 'SR 101
    MP ...' -> 'US 101' (a US route by number); else a ferry, airport or other group (by title or image folder)."""
    m = ROUTE.match(title or "")
    if m:
        k, n = m.group(1).upper(), m.group(2).upper()
        if k == "I":
            return f"I-{n}"
        return f"US {n}" if (k == "US" or n in US_ROUTES) else f"SR {n}"
    if re.match(r"\s*WSF\b", title or "") or "/wsf/" in (img or "").lower():
        return FERRY
    if "/airports/" in (img or "").lower() or re.search(r"\b(airport|airfield)\b", title or "", re.I):
        return AIRPORT
    return LOCAL


def mp_of(title):
    """The milepost in a WSDOT title ('I-5 at MP 3.2: Main St' -> 3.2), or None."""
    m = ROUTE.match(title or "")
    t = (title or "")[m.end():] if m else ""
    x = MP.match(t) if m else None
    return float(x.group("mp").rstrip("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz")) if x else None  # 'MP 4.3B' -> 4.3


def place(title, route):
    """The camera's place under its route heading: 'I-5 at MP 3.2: Main St' -> 'Main St (MP 3.2)'; 'I-5 SB at MP 132.4: SR 16
    Interchange' -> 'SR 16 Interchange, SB (MP 132.4)'; 'SR 169 at MP 11.2' -> 'Milepost 11.2'. Ferry, airport and other
    titles stay as WSDOT wrote them ('WSF ' cut under the ferry heading)."""
    t = re.sub(r"\s+", " ", (title or "").replace("\xa0", " ")).strip()
    if route in OTHER:
        return (t[4:] if route == FERRY and t.startswith("WSF ") else t) or t
    m = ROUTE.match(t)
    if not m or route_name(t) != route:
        return t
    rest = t[m.end():].strip()
    x = MP.match(rest)
    if not x:
        rest = re.sub(r"^(?:at|@)\s+", "", rest, flags=re.I).strip(" :,-")
        return (rest[:1].upper() + rest[1:]) if rest else t
    extra = " ".join(w for w in (x.group("pre").strip(" :,-"), x.group("post").strip(" :,-")) if w)
    extra = re.sub(r"\bNSC\b", "North Spokane Corridor", extra)
    name = VIEW.sub(lambda v: f", view {v.group(1)}", x.group("rest").strip(" :,-"))
    mp = x.group("mp")
    mp = "0" + mp if mp.startswith(".") else mp
    if not name:
        return f"Milepost {mp}" + (f", {extra}" if extra else "")
    return f"{name[:1].upper() + name[1:]}{', ' + extra if extra else ''} (MP {mp})"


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
    """WSDOT's layer lists no county."""
    return ""


def where(c):
    """The grey place line under a row: 'near Seattle', or '' (also when the row's own name already says the city)."""
    t = town(c)
    return f"near {t}" if t and t.lower() not in (c.get("n") or "").lower() else ""


def _num(v):
    try:
        v = round(float(v), 5)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) and v != 0 else None


def slim(d):
    """The layer's answer -> [{n, r, mp, lat, lon, i}], one row per image on WSDOT's own server (Washington positions only).
    Raises on an answer without the 'features' list (the caller then keeps our older copy)."""
    rows, seen = [], set()
    for f in d["features"]:
        a = (f or {}).get("attributes") or {}
        img = str(a.get("ImageURL") or "").strip()
        if not IMG.fullmatch(img) or img.lower() in seen:
            continue
        n = re.sub(r"\s+", " ", str(a.get("CameraTitle") or "").replace("\xa0", " ")).strip()[:90]
        if not n:
            continue
        seen.add(img.lower())
        g = f.get("geometry") or {}
        la, lo = _num(g.get("y")), _num(g.get("x"))
        if la is not None and lo is not None and not (45.4 < la < 49.1 and -124.9 < lo < -116.8):
            la = lo = None  # outside Washington: no position rather than a wrong one
        r = route_name(n, img)
        rows.append({"n": n, "r": r, "mp": mp_of(n) if r not in OTHER else None, "lat": la, "lon": lo, "i": img})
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
    """Every camera once (by image address), from our copy."""
    seen, out = set(), []
    for c in (copy or {}).get("cams") or []:
        if c.get("i") and c["i"].lower() not in seen:
            seen.add(c["i"].lower())
            out.append(dict(c))
    return out


def route_key(r):
    """Interstates, US routes, state routes (each by number), then ferry terminals, airports, other cameras."""
    if r in OTHER:
        return (3 + OTHER.index(r), 0)
    kind, num = (r.split("-", 1) if r.startswith("I-") else r.split(" ", 1))
    m = re.match(r"\d+", num)
    return ({"I": 0, "US": 1, "SR": 2}.get(kind, 5), int(m.group()) if m else 0, num)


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
    """[(route, way, [cams in milepost order])]; a camera without a milepost goes last on its route; ferry terminals,
    airports and other cameras last, each by nearest city, then name."""
    groups = {}
    for c in cams:
        groups.setdefault(c["r"], []).append(c)
    out = []
    for r in sorted(groups, key=route_key):
        cs = groups[r]
        if r in OTHER:
            out.append((r, "", sorted(cs, key=lambda c: (c["n"].lower(),))))
            continue
        cs = sorted(cs, key=lambda c: (c.get("mp") is None, c.get("mp") or 0, c["n"]))
        way = _way(cs)
        out.append((r, way, cs))
    return out
