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


def place(name, route):
    """Caltrans's camera name without its district's codes and the route the row is listed under:
    'TV176 -- I-80 : AT LEISURE TOWN RD' -> 'At Leisure Town Rd', 'I-5 : (17) South of I-10' -> 'South of I-10',
    '(C002) SR-163 : Just South Of I-8' -> 'Just South Of I-8', '137 - SB I-5 N/O Lathrop Rd' stays but for '137 - '.
    Other words stay as Caltrans wrote them; a name that would be empty stays whole."""
    t = (name or "").strip()
    t = re.sub(r"^(TV\s*[A-Z]?\d+\w*\s*--\s*|\(C\s*\d+\w*\)\s*|\d+\s+-\s+)", "", t)
    m = re.match(r"^((?:I|US|SR)-?\d+)\s*:\s*", t)
    if m and route_name(m.group(1)) == route:
        t = t[m.end():]
    t = re.sub(r"^\(\d+\)\s*", "", t).strip(" -:")
    if t and not re.search(r"[a-z]", t) and len(t) > 3:  # 'AT LEISURE TOWN RD' -> 'At Leisure Town Rd'; 'SR-4' kept
        t = " ".join(w.capitalize() if re.fullmatch(r"[A-Z]{2,}", w) and w not in ("NB", "SB", "EB", "WB") else w for w in t.split())
    if re.fullmatch(r"(I|US|SR)-?\d+\w*", t) and t != (name or "").strip():  # 'I-8' left alone under SR 163 -> 'At I-8'
        t = f"At {t}"
    return t or (name or "").strip()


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
