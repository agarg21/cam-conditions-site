#!/usr/bin/env python3
"""Every Caltrans camera in service, for the full California camera page (Q48 step 1, OWNER D66, docs/plan/full-camera-pages.md).

Source: Caltrans CWWP2 camera lists, one public file per district (cwwp2.dot.ca.gov/data/dN/cctv/cctvStatusDNN.json, no key;
3,458 of 3,644 cameras in service on 2026-12-30). Conditions of use: public domain, CWWP is meant for commercial and media
information service providers (config/SOURCES.md CA row). The image server answers with Access-Control-Allow-Origin: * and no
referrer check (read 2026-12-30), so a visitor's browser may load one Caltrans image when they tap a row.

We copy no image here and read none: the page lists each camera as one text row; its image loads from Caltrans only on tap.
The list hardly changes, so the build asks for it at most every EVERY (reports.Reports.ca_cameras) and keeps the last answer
of each district in keep/reports/ca_cctv.json for up to KEEP_MAX.
"""
import json
import math
import re
from datetime import datetime, timedelta

URL = "https://cwwp2.dot.ca.gov/data/d{d}/cctv/cctvStatusD{d:02d}.json"
NAME = "ca_cctv.json"
DISTRICTS = range(1, 13)
EVERY = timedelta(hours=6)       # ask Caltrans again after this (12 files, ~8 MB)
KEEP_MAX = timedelta(days=7)     # a district's list older than this is dropped, never shown as current
IMG = re.compile(r"https://cwwp2\.dot\.ca\.gov/data/d\d{1,2}/cctv/image/[A-Za-z0-9_\-/]+\.jpg")


def route_name(r):
    """Caltrans 'SR-99' -> 'SR 99', 'US-101' -> 'US 101', 'I-5' stays (the names the rest of the site uses)."""
    r = (r or "").strip()
    m = re.fullmatch(r"(I|US|SR)-?(\d+)", r)
    if not m:
        return None
    return f"I-{m.group(2)}" if m.group(1) == "I" else f"{m.group(1)} {m.group(2)}"


ROUTE_AT = re.compile(r"^(?:I|US|SR|Rte|Route)[\s-]*\d+\b")  # a name that starts with a cross route (Q48 1b review)


def place(name, route, d=None):
    """Caltrans's camera name without its district's codes and the route the row is listed under:
    'TV176 -- I-80 : AT LEISURE TOWN RD' -> 'At Leisure Town Rd', 'I-5 : (17) South of I-10' -> 'South of I-10',
    '(C002) SR-163 : Just South Of I-8' -> 'Just South Of I-8', '137 - SB I-5 N/O Lathrop Rd' stays but for '137 - '.
    Other words stay as Caltrans wrote them; a name that would be empty stays whole."""
    t = (name or "").strip()
    t = re.sub(r"^(TV?\s*[A-Z]?\d+\w*\s*--\s*|\(C\s*\d+\w*\s*\)\s*|\d+\s+-\s+)", "", t)
    m = re.match(r"^((?:I|US|SR)-?\d+)\s*:\s*", t)
    cut = False
    if m and (route_name(m.group(1)) == route or _num_of(m.group(1)) == _num_of(route)):  # Caltrans's 'I-905' is our SR 905
        t, cut = t[m.end():], True
    t = re.sub(r"^\(\d+\)\s*", "", t).strip(" -:")
    if t and not re.search(r"[a-z]", t) and len(t) > 3:  # 'AT LEISURE TOWN RD' -> 'At Leisure Town Rd'; 'SR-4' kept
        t = " ".join(w.capitalize() if re.fullmatch(r"[A-Z]{2,}", w) and w not in ("NB", "SB", "EB", "WB", "SR", "US", "NO", "SO", "EO", "WO") and w not in KEEP_CAPS else w for w in t.split())
    if re.fullmatch(r"(I|US|SR)-?\d+\w*", t) and t != (name or "").strip():  # 'I-8' left alone under SR 163 -> 'At I-8'
        t = f"At {t}"
    return plain(t, route, d, cut) or t or (name or "").strip()


WAYS = {"N": "north", "S": "south", "E": "east", "W": "west"}
# Caltrans's own words for parts of a road, spelled out ('OC' = overcrossing on its structure lists)
WORDS = {"OC": "overcrossing", "Oc": "overcrossing", "UC": "undercrossing", "POC": "pedestrian overcrossing",
         "Ic": "interchange", "IC": "interchange", "Ofr": "off-ramp", "Onr": "on-ramp", "Av": "Ave", "Bl": "Blvd",
         "OFR": "off-ramp", "CMS": "message sign", "TO": "to", "RD": "Rd", "ST": "St", "DR": "Dr", "AV": "Ave", "RWIS": "road weather station"}
KEEP_CAPS = {"RWIS", "SFOBB", "CXXX", "PCH", "CHP", "HOV", "MLK", "PTZ", "SLO", "YBI", "CMS", "POC", "UCLA", "USC", "LAX", "SFO"}


def _num_of(route):
    m = re.search(r"\d+", route or "")
    return m.group(0) if m else None


D4_WAY = re.compile(r"^(?:At\s+|AT\s+)?([NSEW])(\d{1,3})\b\s*")


def d4_codes(t, n, d):
    """District 4 writes the direction of travel and a route as one code: 'N101' = northbound 101, 'E80' = eastbound 80
    (Q48 1b P3, live 2026-12-30: 'S101 just south of Jct-84', 'At N17 At Jct 35', 'E237 Lawrence Expwy OR'). The row's own
    route's code at the start becomes the direction: 'NB just south of ...', 'NB at Jct 35', 'Lawrence Expwy on-ramp, EB';
    a named other route keeps its name ('US-101 : S101 at Jct 880' -> 'US-101 SB at Jct 880'); in District 4 a code inside
    the name gets a space ('Jct N160' -> 'Jct NB 160', 'EB80' -> 'EB 80') and its 'OR' at the end of a name is the on-ramp
    ('Loop OR' beside 'Diagonal OR'). Words in between stay as Caltrans wrote them; nothing added."""
    m = re.match(r"^((?:I|US|SR)-?(\d+))\s*:\s*([NSEW])(\d+)\b", t)
    if m and m.group(2) == m.group(4):  # another route named first, then its own code
        t = f"{m.group(1)} {m.group(3)}B" + t[m.end():]
    m = D4_WAY.match(t)
    if m and m.group(2) == n and d in (4, None):  # outside District 4 a leading 'N5' is not sure to be a direction
        way, rest = f"{m.group(1)}B", t[m.end():]
        if d == 4:
            rest = re.sub(r"\s+(?:OR|Or)$", " on-ramp", rest)
        if re.match(r"(?:at|AT|At)\b|(?:just |Just |JUST )?(?:north|south|east|west|North|South|East|West|NORTH|SOUTH|EAST|WEST) "
                    r"(?:of|Of|OF)\b|(?:J?[NSEW]O|J?[NSEWnsew](?:of|OF|Of)|[NSEWnsew]/[Oo]|J[NSEWnsew][Oo])\b", rest):
            t = f"{way} {re.sub(r'^(?:AT|At)\b', 'at', rest)}"  # 'NB just south of Anza Blvd', 'NB at Jct 35'
        elif re.search(r"\b[NSEW]B\b", rest):
            t = f"{way} at {rest}"  # 'N280 Hickey BD NB Loop OnRamp' -> 'NB at Hickey BD NB loop on-ramp'
        elif rest:
            t = f"{rest} {way}"  # 'E12 Before County Line' -> 'Before County Line, EB' (the comma comes at the end of plain())
        else:
            t = way
    if d == 4:
        t = re.sub(r"\b([NSEW])B?(\d{1,3})\b(?!\.)", lambda x: f"{x.group(1)}B {x.group(2)}", t)
        t = re.sub(r"\s+(?:OR|Or)$", " on-ramp", t)
    return t


def plain(t, route, d=None, cut=False):
    """Caltrans's shorthand in a camera name in plain words (Q48 step 1b): 'N/O', 'Nof', 'N of' -> 'north of', 'JSO' -> 'just
    south of', 'At Wof X' -> 'West of X'; district codes for the row's own route and county gone ('FRE-5-AT Manning Ave',
    'Hwy 50 at Folsom_Blvd_SAC50_WB_1', 'NB 15 : JNO Mesa Rock Rd', 'E80 at ...' = eastbound 80); 'OC', 'UC', 'Ic', 'Ofr'
    spelled out; District 11's pairs 'X_T' / 'X B' as 'X Top' / 'X Bottom' (its own spelling on other rows); words in capitals
    in normal case. A name left starting with another route once the row's own is cut ('NB 5 : SR-163') says 'at' ('NB at
    SR-163'), so it never reads as that other highway. Never adds a place, direction or number Caltrans did not write.
    d: the Caltrans district (Top/Bottom only for District 11; District 12's 'A'/'B' are camera letters). cut: place()
    already cut the row's own route."""
    n = _num_of(route)
    if not n:
        return t
    t = t.replace("_", " ")
    t = re.sub(r"\(CXXX\)", "", t)
    t = re.sub(r"\b(?:SAC|YOL|ED|BUT|PLA|NEV|SUT|YUB|COL|GLE)\d+\b", "", t)  # District 3's county+route codes ('SAC50')
    t = re.sub(r"\bJCT(\d+)\b", r"Jct \1", t)
    t = re.sub(r"\bRTE(\d+)\b", r"Rte \1", t)  # 'At RTE505 Jct'
    t = re.sub(r"\bOnRamp\b", "on-ramp", t, flags=re.I)  # 'Powell Street Onramp' (every district, as 'Onr')
    t = re.sub(r"\bUc$", "undercrossing", t)  # 'At Grapevine Uc' (only last: 'Uc Berkeley' is not one)
    t = re.sub(r"\s+", " ", t).strip(" -:")
    r = rf"(?:I|US|SR|Hwy|Rte|RTE)?\s*-?\s*{n}\b"
    t0 = t
    t = re.sub(rf"^(?!NB|SB|EB|WB)[A-Z]{{2,3}}[- ]{n}\s*[-:]\s*", "", t)         # 'FRE-5-', 'LA-5-', 'DN-101:', 'LAK 53:'
    t = re.sub(rf"^(?:I|US|SR)\s*-?\s*{n}\s*(?:\(\d+\)\s*:\s*|:\s*|(?=\(\d+\)))", "", t)  # 'I- 5:', 'I -10 :', 'I 10:', 'SR-60 (490)'
    cut = cut or t != t0
    t = re.sub(r"^\(\d+\)\s*", "", t)                               # 'I 10: (507) ...'
    t = re.sub(rf"^(?:Hwy|Rte|RTE)\s*{n}\s+(?=at\b|At\b)", "", t)     # 'Hwy 50 at X' -> 'at X'
    t1 = t
    t = re.sub(rf"^(NB|SB|EB|WB)\s+{r}(?:\s*:\s*|\s+(?=[A-Za-z(]))", r"\1 ", t)
    if t != t1 and ROUTE_AT.match(t[3:]):  # 'NB 5 : SR-163' -> 'NB at SR-163'
        t = t[:3] + "at " + t[3:]
    elif cut and ROUTE_AT.match(t) and not re.search(r"\bat\b", t, re.I):  # 'I-905 : SR-11 1' -> 'At SR-11 1'
        t = "At " + t  # 'SB I-5 S/O ...', 'NB 15 : JNO ...'; 'SB 405 / WB 105' stays
    t = re.sub(rf"^([NSEW]){n}\s+(?:at|AT|At)\b", r"\1B at", t)       # District 4's 'E80 at ...'
    t = d4_codes(t, n, d)
    t = re.sub(r"^(?:At\s+)?(\d{1,3}\.\d{3})\s*:\s*", r"Postmile \1, ", t)  # District 1's '0.280: Looking South' (its URL: lak1750280)
    # 'X JEO EB 1' (District 3: the camera is just east of X) -> 'Just east of X, EB 1'
    # 'X EO EB 2' -> 'East of X, EB 2'; a bare 'X WO 1' stays (no direction of travel: its meaning is not sure)
    m = re.fullmatch(r"(?:[Aa]t\s+)?(.+?)\s+(J?)([NSEW])O((?:\s+(?:NB|SB|EB|WB))?(?:\s*\d)?)", t)
    if m and (m.group(2) or re.search(r"[NSEW]B", m.group(4))) and not re.search(r"\bJ?[NSEW]O\b|/O|\bof\b", m.group(1), re.I):
        t = f"{'Just ' + WAYS[m.group(3)] if m.group(2) else WAYS[m.group(3)].capitalize()} of {m.group(1)}" + (f",{m.group(4)}" if m.group(4) else "")
    t = re.sub(r"\bJ([NSEWnsew])[Oo]\b", lambda x: f"just {WAYS[x.group(1).upper()]} of", t)
    t = re.sub(r"\b([NSEWnsew])\s?/\s?[Oo]\b", lambda x: f"{WAYS[x.group(1).upper()]} of", t)
    t = re.sub(r"\b([NSEW])of\b|\b([NSEW])OF\b|\b([NSEWnsew]) (?:of|OF|Of)\b",
               lambda x: f"{WAYS[(x.group(1) or x.group(2) or x.group(3)).upper()]} of", t)
    t = re.sub(r"\b([NSEW])O(?= (?!NB\b|SB\b|EB\b|WB\b)[A-Z][A-Za-z]| (?:I|SR|US)-\d)", lambda x: f"{WAYS[x.group(1)]} of", t)  # 'SO Colorado Blvd'; 'WO 1' stays
    t = re.sub(r"^(?:At|at|AT)\s+(just |Just )?(north|south|east|west) of\b", lambda x: f"{x.group(1) or ''}{x.group(2)} of", t)
    t = re.sub(r"^(?:At|AT) At\b", "At", t)
    t = re.sub(r"\b(north|south|east|west) of (?:of|Of|OF)\b", r"\1 of", t)  # 'At Jwo Of Clawiter Rd'
    t = re.sub(r"^AT\b", "At", t)
    t = re.sub(r"(?<=\S )AT\b", "at", t)
    t = re.sub(r"\b(\d+)(ST|ND|RD|TH)\b", lambda x: x.group(1) + x.group(2).lower(), t)
    t = re.sub(r"\b(North|South|East|West) Of\b", r"\1 of", t)
    t = re.sub(r"\b(Just|just) (North|South|East|West) of\b", lambda x: f"{x.group(1)} {x.group(2).lower()} of", t)
    t = re.sub(r"^(NB|SB|EB|WB) (?:(Just|just) )?(North|South|East|West|north|south|east|west) of\b",
               lambda x: f"{x.group(1)} {'just ' if x.group(2) else ''}{x.group(3).lower()} of", t)
    t = re.sub(r"\b(\w+)\b", lambda x: WORDS.get(x.group(1), x.group(1)) if x.start() > 0 else x.group(1), t)
    t = re.sub(r"\b[A-Z]{3,}\b", lambda x: x.group(0) if x.group(0) in KEEP_CAPS or (len(x.group(0)) == 3 and x.group(0) not in
               ("AVE", "HWY", "OUT", "JCT", "RTE", "END", "THE", "AND")) else x.group(0).capitalize(), t)
    if d == 11:  # District 11 writes 'Top'/'Bottom' on other rows of the same pairs
        t = re.sub(r"(?<=[A-Za-z0-9\.\)])(?: -)? T$", " Top", t)
        t = re.sub(r"(?<=[A-Za-z0-9\.\)])(?: -)? B$", " Bottom", t)
    t = re.sub(r"\s+", " ", t).strip(" -:,")
    t = re.sub(r"(?<=[a-z0-9\.\)])\s+(NB|SB|EB|WB) ?(\d)?$", lambda x: f", {x.group(1)}" + (f" {x.group(2)}" if x.group(2) else ""), t)  # 'Jct 80 WB 1' -> 'Jct 80, WB 1'
    t = re.sub(r",,", ",", t)
    return t[:1].upper() + t[1:] if t else t


# Caltrans districts and their counties (dot.ca.gov district pages; matches the counties each district's camera list gives on
# 2026-12-30), and the counties next to each district: a camera near a district line can sit just over it. A county outside
# both is a wrong field ('Alameda County' under Anaheim or Long Beach) and is not shown.
DISTRICT_COUNTIES = {
    1: {"Del Norte", "Humboldt", "Lake", "Mendocino"},
    2: {"Lassen", "Modoc", "Plumas", "Shasta", "Siskiyou", "Tehama", "Trinity"},
    3: {"Butte", "Colusa", "El Dorado", "Glenn", "Nevada", "Placer", "Sacramento", "Sierra", "Sutter", "Yolo", "Yuba"},
    4: {"Alameda", "Contra Costa", "Marin", "Napa", "San Francisco", "San Mateo", "Santa Clara", "Solano", "Sonoma"},
    5: {"Monterey", "San Benito", "San Luis Obispo", "Santa Barbara", "Santa Cruz"},
    6: {"Fresno", "Kern", "Kings", "Madera", "Tulare"},
    7: {"Los Angeles", "Ventura"},
    8: {"Riverside", "San Bernardino"},
    9: {"Inyo", "Mono", "Kern"},
    10: {"Alpine", "Amador", "Calaveras", "Mariposa", "Merced", "San Joaquin", "Stanislaus", "Tuolumne"},
    11: {"Imperial", "San Diego"},
    12: {"Orange"},
}
NEXT_TO = {
    1: {"Siskiyou", "Trinity", "Tehama", "Glenn", "Colusa", "Yolo", "Napa", "Sonoma"},
    2: {"Del Norte", "Humboldt", "Mendocino", "Glenn", "Butte", "Sierra", "Yuba"},
    3: {"Tehama", "Plumas", "Lassen", "Mendocino", "Lake", "Napa", "Solano", "Contra Costa", "San Joaquin", "Amador", "Alpine"},
    4: {"Mendocino", "Lake", "Yolo", "Sacramento", "San Joaquin", "Stanislaus", "Merced", "San Benito", "Santa Cruz"},
    5: {"San Mateo", "Santa Clara", "Merced", "Fresno", "Kings", "Kern", "Ventura"},
    6: {"Merced", "Mariposa", "Mono", "Inyo", "San Benito", "Monterey", "San Luis Obispo", "Santa Barbara", "Ventura",
        "Los Angeles", "San Bernardino"},
    7: {"Kern", "Santa Barbara", "San Bernardino", "Orange"},
    8: {"Inyo", "Kern", "Los Angeles", "Orange", "San Diego", "Imperial"},
    9: {"Alpine", "Tuolumne", "Mariposa", "Madera", "Fresno", "Tulare", "San Bernardino", "Los Angeles"},
    10: {"Sacramento", "El Dorado", "Mono", "Madera", "Fresno", "San Benito", "Santa Clara", "Alameda", "Contra Costa"},
    11: {"Orange", "Riverside"},
    12: {"Los Angeles", "Riverside", "San Bernardino", "San Diego"},
}
ROADLIKE = re.compile(r"\b(St|Ave|Av|Rd|Road|Blvd|Pkwy|Dr|Street|Onramp|Ramp)\.?$|/O\b|\b(SR|US|I)-?\d|\b(WB|EB|NB|SB)\b", re.I)


PLACEHOLDER = re.compile(r"^(not reported|x+|n/?a|unknown)$|^Route \d|^SBD\b", re.I)


def county(c):
    """The row's county, or '' when it lies outside the camera's district and the counties next to it (a wrong field)."""
    k, d = (c.get("c") or "").strip(), c.get("d")
    if not k or d not in DISTRICT_COUNTIES:
        return k
    return k if k in DISTRICT_COUNTIES[d] or k in NEXT_TO[d] else ""


def town(c):
    """Caltrans's nearby place, or '' when it is a street or ramp rather than a town ('Metro Air Pkwy', 'W/O 16th St')."""
    p = (c.get("p") or "").strip()
    if (c.get("c") or "").strip() and not county(c):  # the county field is wrong: the record's town was too (review 12-30)
        return ""
    return "" if ROADLIKE.search(p) or PLACEHOLDER.search(p) else p


def _num(v):
    try:
        return round(float(v), 5)
    except (TypeError, ValueError):
        return None


def slim(d):
    """One district file -> [{n, p, c, r, lat, lon, i}] for cameras Caltrans marks in service with a still image on its own
    server. Raises on a file without the 'data' list (the caller then keeps our older copy)."""
    rows = []
    for x in d["data"]:
        if not isinstance(x, dict) or not isinstance(x.get("cctv"), dict):
            continue
        c = x["cctv"]
        if str(c.get("inService")).lower() != "true":
            continue
        loc = c.get("location") or {}
        img = ((c.get("imageData") or {}).get("static") or {}).get("currentImageURL") or ""
        r = route_name(loc.get("route"))
        if not r or not IMG.fullmatch(img):
            continue
        rows.append({"n": str(loc.get("locationName") or "").strip()[:80], "p": str(loc.get("nearbyPlace") or "").strip()[:60],
                     "c": str(loc.get("county") or "").strip()[:40], "r": r,
                     "lat": _num(loc.get("latitude")), "lon": _num(loc.get("longitude")), "i": img})
    return rows


def read(body):
    """A district file's bytes -> slim() rows, or None for an answer we cannot use (an answer all the same: the server spoke)."""
    try:
        return slim(json.loads(body)) or None
    except (ValueError, KeyError, TypeError, AttributeError):
        return None


def merge(got, old, now):
    """This build's answers {district: rows or None} over our copy {"d": {"3": {"t": iso, "cams": [...]}}}: a district that
    answered replaces its rows, one that did not keeps ours while younger than KEEP_MAX. Returns the new copy."""
    out = {"d": {}}
    old_d = (old or {}).get("d") or {}
    for d in DISTRICTS:
        k = str(d)
        if got.get(d):
            out["d"][k] = {"t": now.isoformat(), "cams": got[d]}
        elif k in old_d:
            try:
                t = datetime.fromisoformat(old_d[k]["t"])
            except (KeyError, TypeError, ValueError):
                continue
            if now - t <= KEEP_MAX:
                out["d"][k] = old_d[k]
    out["n"] = sum(len(v["cams"]) for v in out["d"].values())
    asked = [now.isoformat()] if any(got.values()) else [(old or {}).get("asked")]
    if asked[0]:
        out["asked"] = asked[0]  # when Caltrans last answered with a list: the 6-hour rule counts from here
    return out


def asked(copy):
    """When Caltrans last answered with a list (merge), or our oldest district list for a copy written before 'asked'."""
    try:
        return datetime.fromisoformat(copy["asked"])
    except (KeyError, TypeError, ValueError):
        return oldest(copy)


def oldest(copy):
    """Time of the oldest district list in our copy, or None."""
    ts = []
    for v in ((copy or {}).get("d") or {}).values():
        try:
            ts.append(datetime.fromisoformat(v["t"]))
        except (KeyError, TypeError, ValueError):
            return None
    return min(ts) if ts else None


def cameras(copy):
    """Every camera once (by image address), from our copy."""
    seen, out = set(), []
    for k in sorted((copy or {}).get("d") or {}, key=int):
        for c in copy["d"][k]["cams"]:
            if c["i"] not in seen:
                seen.add(c["i"])
                out.append({**c, "d": int(k)})
    return out


def route_key(r):
    """Interstates first, then US routes, then state routes, each by number."""
    kind, num = (r.split("-") if r.startswith("I-") else r.split(" "))
    return ({"I": 0, "US": 1, "SR": 2}.get(kind, 3), int(num) if num.isdigit() else 0)


def by_route(cams):
    """[(route, way, [cams in order along the road])]: cameras sorted along the main line through their positions (the
    first principal axis of latitude and longitude, longitude scaled by cos(latitude), so a diagonal road such as I-405 keeps
    its order), from its north end when that line runs more north-south than east-west, else from its west end; `way` says
    which, roughly ('north to south'). Mileposts are not used: District 7 lists county postmiles in its 'milepost' field.
    A camera without a position goes last on its route."""
    groups = {}
    for c in cams:
        groups.setdefault(c["r"], []).append(c)
    out = []
    for r in sorted(groups, key=route_key):
        cs = groups[r]
        pts = [c for c in cs if c["lat"] is not None and c["lon"] is not None]
        if len(pts) < 2:
            out.append((r, "", sorted(cs, key=lambda c: c["n"])))
            continue
        mlat = sum(c["lat"] for c in pts) / len(pts)
        mlon = sum(c["lon"] for c in pts) / len(pts)
        k = math.cos(math.radians(mlat))
        xs = [(c["lon"] - mlon) * k for c in pts]
        ys = [c["lat"] - mlat for c in pts]
        sxx, syy, sxy = sum(x * x for x in xs), sum(y * y for y in ys), sum(x * y for x, y in zip(xs, ys))
        ang = 0.5 * math.atan2(2 * sxy, sxx - syy)  # direction of the largest spread
        ux, uy = math.cos(ang), math.sin(ang)
        ns = abs(uy) > abs(ux)
        if (ns and uy > 0) or (not ns and ux < 0):  # start north (north-south roads) or west (east-west roads)
            ux, uy = -ux, -uy
        along = lambda c: (c["lon"] - mlon) * k * ux + (c["lat"] - mlat) * uy if c["lat"] is not None and c["lon"] is not None else None
        cs = sorted(cs, key=lambda c: (along(c) is None, along(c) or 0, c["n"]))
        out.append((r, "north to south" if ns else "west to east", cs))
    return out
