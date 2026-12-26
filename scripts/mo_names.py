"""Name MoDOT's winter road-condition lines (D54 Missouri, step 1; run by hand, not per collect).

MoDOT's own layer (mapping.modot.org .../TravelerInformation/RoadConditions/MapServer/0-3, 'WRC Level 1-4') gives each line
only DATA_ID, LEVEL_NO, ROAD_COND_CODE and geometry: no route, no place, no time. Read 2026-12-26: the four levels are
DISJOINT sets of lines (1,164 ids in all; not map-scale copies of one set), and DATA_ID is the SEGMENT_ID of Iowa DOT's
CC BY 4.0 copy of Missouri (Midwest_Winter_Road_Conditions_View, SOURCE 'Missouri DOT'), which carries ROUTE_NAME.

This script writes config/mo-segments.json once (re-run when MoDOT adds lines): per DATA_ID the level, the route
(Iowa DOT's ROUTE_NAME, a designation MoDOT's road layer lacks swapped for the one it has: 'US 5' -> 'MO 5'; for lines Iowa's copy lacks, the
MoDOT state routes under at least 2 of 3 points, concurrent ones joined 'I-70/US 40', or none), the MoDOT counties the line crosses (MoDOT's county layer) and the nearest MoDOT city label to
each end (within 12 km). No conditions are stored: the collect reads those live. Public data only, no personal fields.

    python3 scripts/mo_names.py [--out config/mo-segments.json]
"""
import argparse
import collections
import datetime
import json
import math
import time
import urllib.parse
import urllib.request

MODOT = "https://mapping.modot.org/arcgis/rest/services"
WRC = MODOT + "/TravelerInformation/RoadConditions/MapServer/{}/query"
COUNTIES = MODOT + "/BaseMap/BasePoliticalLabels/MapServer/11/query"
CITIES = MODOT + "/BaseMap/BasePoliticalLabels/MapServer/{}/query"  # City Draw 1a..9a (1 = biggest)
ROADS = MODOT + "/BaseMap/RoadsDynamic/MapServer/identify"  # layers 1 IS, 2 US, 3 MO, 4 RT
IOWA = ("https://services.arcgis.com/8lRhdTsQyJpO52F1/arcgis/rest/services/Midwest_Winter_Road_Conditions_View/"
        "FeatureServer/0/query")
UA = {"User-Agent": "conditionsnow.com (hello@conditionsnow.com)"}
CITY_KM = 12.0


def get(url, params, tries=3):
    q = url + "?" + urllib.parse.urlencode(params)
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(q, headers=UA), timeout=60) as r:
                d = json.load(r)
            if "error" in d:
                raise RuntimeError(d["error"])
            return d
        except Exception:
            if i == tries - 1:
                raise
            time.sleep(2 + 3 * i)


def route_name(raw):
    """Iowa's copy says 'I-70', 'US 61', 'MO 13', 'MO AW', 'US 60BR'; MoDOT calls lettered routes 'Route AW'."""
    raw = (raw or "").strip()
    if raw.endswith("BR") and not raw.endswith(" BR"):
        raw = raw[:-2] + " BR"
    if not raw:
        return None
    p = raw.split()
    if len(p) == 2 and p[0] == "MO" and p[1].isalpha():
        return "Route " + p[1]
    return raw


def modot_route(desg, name):
    if not name:
        return None
    return {"IS": "I-" + name, "US": "US " + name, "MO": "MO " + name}.get(desg) or ("Route " + name if desg == "RT" else None)


def km(a, b):
    return math.hypot((a[0] - b[0]) * 111.32 * math.cos(math.radians((a[1] + b[1]) / 2)), (a[1] - b[1]) * 110.57)


def inside(pt, rings):
    x, y = pt
    n = False
    for ring in rings:
        for (x1, y1), (x2, y2) in zip(ring, ring[1:] + ring[:1]):
            if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
                n = not n
    return n


def along(paths, fracs):
    pts = [p for path in paths for p in path]
    return [pts[min(len(pts) - 1, int(f * (len(pts) - 1)))] for f in fracs]


CACHE = {}
CACHE_FILE = None
ORDER = {"I-": 0, "US": 1, "MO": 2, "Ro": 3}


def joined(routes):
    """Concurrent routes in one name, interstate first: 'I-70/US 40'."""
    return "/".join(sorted(routes, key=lambda r: (ORDER.get(r[:2], 9), r))) if routes else None


def under(pt):
    """MoDOT state routes under a point (identify, 3 px at ~1:10,000)."""
    x, y = pt
    key = f"{x:.6f},{y:.6f}"
    if key in CACHE:
        return set(CACHE[key])
    time.sleep(0.25)
    d = get(ROADS, {"geometry": json.dumps({"x": x, "y": y}), "geometryType": "esriGeometryPoint", "sr": 4326,
                    "layers": "all:1,2,3,4", "tolerance": 3,
                    "mapExtent": f"{x - 0.01},{y - 0.01},{x + 0.01},{y + 0.01}", "imageDisplay": "800,800,96",
                    "returnGeometry": "false", "f": "json"})
    out = set()
    for r in d.get("results", []):
        a = r.get("attributes", {})
        n = modot_route(a.get("DESG"), a.get("NAME"))
        if n:
            out.add(n)
    CACHE[key] = sorted(out)
    if CACHE_FILE and len(CACHE) % 100 == 0:
        json.dump(CACHE, open(CACHE_FILE, "w"))
    return out


def designations():
    """MoDOT's route numbers per designation (3 calls: distinct NAME of layers IS, US, MO)."""
    out = {}
    for layer, desg in ((1, "IS"), (2, "US"), (3, "MO")):
        d = get(MODOT + f"/BaseMap/RoadsDynamic/MapServer/{layer}/query",
                {"where": "1=1", "outFields": "NAME", "returnDistinctValues": "true", "returnGeometry": "false",
                 "f": "json"})
        out[desg] = {f["attributes"]["NAME"] for f in d["features"]}
    return out


def recheck(route, known):
    """'US 5' -> 'MO 5' when MoDOT has no US 5 but has MO 5; anything else (BR, '/', lettered) unchanged."""
    parts = route.replace("I-", "IS ").split()
    if len(parts) != 2 or parts[0] not in known or parts[1] in known[parts[0]]:
        return route
    others = [d for d in known if d != parts[0] and parts[1] in known[d]]
    return modot_route(others[0], parts[1]) if len(others) == 1 else route


def title(s):
    return " ".join(w.capitalize() if not w.startswith("ST.") else "St." for w in s.split()) if s else s


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="config/mo-segments.json")
    ap.add_argument("--cache", help="JSON file of identify answers kept between runs (scratch only, not committed)")
    args = ap.parse_args()
    global CACHE_FILE
    CACHE_FILE = args.cache
    if args.cache:
        try:
            CACHE.update(json.load(open(args.cache)))
        except (OSError, ValueError):
            pass

    lines = []
    for layer in range(4):
        d = get(WRC.format(layer), {"where": "1=1", "outFields": "DATA_ID,LEVEL_NO", "returnGeometry": "true",
                                    "outSR": 4326, "f": "json"})
        lines += d["features"]
    iowa = get(IOWA, {"where": "SOURCE='Missouri DOT'", "outFields": "SEGMENT_ID,ROUTE_NAME", "returnGeometry": "false",
                      "f": "json"})["features"]
    names = {str(f["attributes"]["SEGMENT_ID"]): f["attributes"]["ROUTE_NAME"] for f in iowa}
    known = designations()
    counties = get(COUNTIES, {"where": "1=1", "outFields": "COUNTY_NAME", "returnGeometry": "true", "outSR": 4326,
                              "maxAllowableOffset": 0.002, "f": "json"})["features"]
    cities = []
    for layer in range(1, 10):
        for f in get(CITIES.format(layer), {"where": "1=1", "outFields": "CITY_NAME", "returnGeometry": "true",
                                            "outSR": 4326, "f": "json"})["features"]:
            cities.append((title(f["attributes"]["CITY_NAME"]), (f["geometry"]["x"], f["geometry"]["y"])))

    def near_city(pt):
        best = min(cities, key=lambda c: km(pt, c[1]))
        return best[0] if km(pt, best[1]) <= CITY_KM else None

    segs, stats = {}, collections.Counter()
    for f in lines:
        a, paths = f["attributes"], f["geometry"]["paths"]
        did = str(a["DATA_ID"])
        route, src = route_name(names.get(did)), "iowa"
        if route:
            # Iowa's copy has a few designations MoDOT's road layer does not have ('US 5' where Missouri has only MO 5):
            # when the number exists under exactly one other designation, take that one.
            fixed = recheck(route, known)
            stats["iowa_fixed" if fixed != route else "iowa"] += 1
            route, src = fixed, ("modot" if fixed != route else "iowa")
        else:
            # Lines Iowa's copy lacks: the routes under at least 2 of 3 points (concurrent routes joined).
            seen = collections.Counter(r for pt in along(paths, (0.2, 0.5, 0.8)) for r in under(pt))
            route = joined([r for r, n in seen.items() if n >= 2])
            src = "modot" if route else None
            stats["modot" if route else "none"] += 1
        cs = []
        for pt in along(paths, [i / 10 for i in range(11)]):
            for c in counties:
                if inside(pt, c["geometry"]["rings"]):
                    n = title(c["attributes"]["COUNTY_NAME"])
                    if n not in cs:
                        cs.append(n)
                    break
        ends = [paths[0][0], paths[-1][-1]]
        segs[did] = {"level": a["LEVEL_NO"], "route": route, "route_src": src, "counties": cs,
                     "from": near_city(ends[0]), "to": near_city(ends[1])}
    out = {"_about": ("MoDOT winter road-condition line names (scripts/mo_names.py): route from Iowa DOT's CC BY 4.0 copy "
                      "(route_src iowa) or MoDOT's road layer (modot); counties and end cities from MoDOT's map layers. "
                      "Labels for our pages, not MoDOT's own segment names."),
           "_read": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%MZ"),
           "segments": dict(sorted(segs.items(), key=lambda kv: int(kv[0])))}
    with open(args.out, "w") as fh:
        json.dump(out, fh, indent=0, sort_keys=False)
        fh.write("\n")
    if args.cache:
        json.dump(CACHE, open(args.cache, "w"))
    print(len(segs), "lines;", dict(stats))


if __name__ == "__main__":
    main()
