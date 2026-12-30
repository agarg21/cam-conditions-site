#!/usr/bin/env python3
"""One-off discovery for keyed feeds (Idaho 511, ODOT TripCheck, WSDOT Traveler API).

Writes to docs/discovery/feeds.txt (committed by the workflow), what each feed returns near the passes we plan to
add: pass records, nearby cameras with their image URLs, and the shape of the
road-condition records. Keys come from env vars and are never printed (GitHub
also masks secrets in logs). Run by .github/workflows/discover.yml.
"""
import json
import math
import os
import re
import urllib.error
import urllib.request
import builtins
import sys

UA = "ConditionsNow/0.1 (+https://conditionsnow.com; hello@conditionsnow.com)"

# Oregon passes to check (Q16 batch 2026-11-28): name, lat, lon = USGS GNIS gap point
OREGON = [
    ("Sexton Summit I-5 (GNIS Sexton Mountain Pass)", 42.60123, -123.38313),
    ("Smith Hill Summit I-5", 42.66512, -123.37897),
    ("Stage Road Pass I-5", 42.73040, -123.36925),
    ("Canyon Creek Pass I-5", 42.82790, -123.26008),
    ("Bennett Pass OR 35", 45.31068, -121.64287),
    ("Ochoco Pass US 26", 44.50153, -120.38670),
    ("Dixie Summit US 26", 44.53683, -118.59774),
    ("Blue Mountain Summit US 26", 44.54822, -118.35023),
    ("Battle Mountain Summit US 395", 45.27097, -118.97584),
    ("Ritter Butte Summit US 395", 44.83655, -119.06499),
    ("Beech Creek Summit US 395", 44.57127, -119.12470),
    ("Tombstone Pass US 20", 44.39568, -122.14119),
    ("Stinkingwater Pass US 20", 43.69155, -118.53994),
    ("Drinkwater Pass US 20", 43.78461, -118.27854),
    ("Hayes Hill Summit US 199", 42.33262, -123.58536),
]


GOT = {}  # url -> answer: several listings read the same feed, and Idaho 511 allows 10 calls a minute


def get(url, headers=None, timeout=40):
    if url in GOT:
        return GOT[url]
    h = {"User-Agent": UA, "Accept": "application/json"}
    h.update(headers or {})
    req = urllib.request.Request(url, headers=h)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            got = r.status, r.read()
            if "/api" in url:
                GOT[url] = got
            return got
    except urllib.error.HTTPError as e:
        return e.code, e.read()[:300]


def km(lat1, lon1, lat2, lon2):
    p = math.pi / 180
    a = (math.sin((lat2 - lat1) * p / 2) ** 2
         + math.cos(lat1 * p) * math.cos(lat2 * p) * math.sin((lon2 - lon1) * p / 2) ** 2)
    return 12742 * math.asin(math.sqrt(a))


def shape(obj, depth=0):
    """Key structure of a JSON value, for reading an undocumented feed."""
    if isinstance(obj, dict):
        return {k: shape(v, depth + 1) if depth < 3 else type(v).__name__ for k, v in obj.items()}
    if isinstance(obj, list):
        return [shape(obj[0], depth + 1)] if obj else []
    return type(obj).__name__


def idaho():
    key = os.environ.get("IDAHO511_KEY")
    if not key:
        print("IDAHO511_KEY not set; skipping Idaho")
        return
    base = "https://511.idaho.gov/api/v2/get/{}?key=" + key + "&format=json"
    st, body = get(base.format("mountainpasses"))
    print(f"\n=== Idaho mountainpasses: HTTP {st}")
    passes = json.loads(body) if st == 200 else []
    for p in passes:
        print(f"  {p['Id']} | {p['Name']} | {p['Roadway']} | {p['Latitude']},{p['Longitude']}"
              f" | elev {p['MaxElevation']} | cam {p['CameraSource']} {p['CameraSourceId']}")
    st, body = get(base.format("cameras"))
    print(f"\n=== Idaho cameras: HTTP {st}")
    cams = json.loads(body) if st == 200 else []
    print(f"  {len(cams)} cameras")
    for p in passes:
        near = sorted(((km(p["Latitude"], p["Longitude"], c["Latitude"], c["Longitude"]), c)
                       for c in cams), key=lambda x: x[0])
        near = [(d, c) for d, c in near if d < 6][:6]
        print(f"\n  -- near {p['Name']} ({p['Roadway']})")
        for d, c in near:
            for v in c.get("Views", []):
                print(f"     {d:4.1f} km | cam {c['Id']} {c['Source']} {c['SourceId']} | {c['Location']}"
                      f" | {c['Direction']} | view {v['Id']} {v['Status']} {v['Url']} | {v['Description']}")
    st, body = get("https://511.idaho.gov/api/v3/get/winterroads?key=" + key + "&format=json")
    print(f"\n=== Idaho winterroads: HTTP {st}")
    if st == 200:
        rows = json.loads(body)
        print(f"  {len(rows)} segments; statuses:",
              sorted({r.get("Overall Status") for r in rows if r.get("Overall Status")}))
        for r in rows[:3]:
            print("  ", {k: v for k, v in r.items() if k != "EncodedPolyline"})
        # Which pass has an official winter-road segment on its own highway near the summit (build_site uses <= 3 km).
        from build_site import decode_polyline, norm_route, seg_km
        print("\n=== Idaho winterroads nearest each mountain pass (same route; build_site uses <= 3 km)")
        for p in passes:
            best = None
            for r in rows:
                if norm_route(r.get("RoadwayName")) != norm_route(p["Roadway"]):
                    continue
                for line in r.get("EncodedPolyline") or []:
                    pts = decode_polyline(line)
                    for a, b in zip(pts, pts[1:]):
                        d = seg_km(p["Latitude"], p["Longitude"], a, b)
                        if best is None or d < best[0]:
                            best = (d, r)
            if not best:
                print(f"  {p['Name']} ({p['Roadway']}): no segment on this route")
                continue
            d, r = best
            print(f"  {p['Name']} ({p['Roadway']}): {d:.1f} km | {r.get('RoadwayName')} | {r.get('LocationDescription')}"
                  f" | {r.get('Overall Status')} | updated {r.get('LastUpdated')}")


def oregon():
    key = os.environ.get("ODOT_KEY")
    if not key:
        print("ODOT_KEY not set; skipping Oregon")
        return
    hdr = {"Ocp-Apim-Subscription-Key": key, "Cache-Control": "no-cache"}
    st, body = get("https://api.odot.state.or.us/tripcheck/Cctv/Inventory", hdr)
    print(f"\n=== ODOT Cctv/Inventory: HTTP {st}")
    cams = []
    if st == 200:
        cams = json.loads(body).get("CCTVInventoryRequest", [])
        print(f"  {len(cams)} cameras; first: {cams[0] if cams else None}")
    for name, lat, lon in OREGON:
        near = sorted(((km(lat, lon, c["latitude"], c["longitude"]), c) for c in cams
                       if c.get("latitude") and c.get("longitude")), key=lambda x: x[0])
        print(f"\n  -- near {name}")
        for d, c in [x for x in near if x[0] < 8][:8]:
            print(f"     {d:4.1f} km | {c['device-id']} | {c['device-name']} | {c['latitude']:.5f},{c['longitude']:.5f} | {c['route-id']}"
                  f" MP {c.get('milepoint')} | {c['cctv-url']} | {c.get('cctv-other')}")
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from build_site import seg_km
    st, body = get("https://api.odot.state.or.us/tripcheck/RW/Reports", hdr)
    reports = json.loads(body).get("road-weather-reports", []) if st == 200 else []
    print(f"\n=== ODOT RW/Reports nearest each pass above (build_site uses same route <= 10 km)")
    for name, lat, lon in OREGON:
        near = []
        for r in reports:
            loc = r.get("location", {})
            a = (loc.get("start-location", {}).get("start-lat"), loc.get("start-location", {}).get("start-long"))
            b = (loc.get("end-location", {}).get("end-lat"), loc.get("end-location", {}).get("end-long"))
            if None in a + b:
                continue
            near.append((seg_km(lat, lon, a, b), r))
        near.sort(key=lambda x: x[0])
        for d, r in near[:2]:
            loc = r["location"]
            print(f"  {name}: {d:.1f} km | {loc.get('location-name')} | {loc.get('route-id')} MP {loc['start-location'].get('start-milepost')}"
                  f"-{loc['end-location'].get('end-milepost')} | road {r.get('road-conditions', {}).get('road-cond-id')}"
                  f" | entry {r.get('entry-time')}")
    for path in ["RW/Reports", "RW/Metadata"]:
        st, body = get("https://api.odot.state.or.us/tripcheck/" + path, hdr)
        print(f"\n=== ODOT {path}: HTTP {st}")
        if st == 200:
            try:
                data = json.loads(body)
            except ValueError:
                print("  not JSON:", body[:200])
                continue
            print("  shape:", json.dumps(shape(data))[:1500])
            items = next((v for v in data.values() if isinstance(v, list)), []) \
                if isinstance(data, dict) else data
            print(f"  {len(items)} items")
            for it in items[:2]:
                print("  ", json.dumps(it)[:1200])
        else:
            print("  ", body[:200])


def wsdot():
    """WSDOT Traveler API: every mountain pass report (coordinates, elevation) and the cameras near each one.

    The public ArcGIS camera layer lacks cameras near several reported passes (Q16, 2026-11-28); the Traveler
    API camera list is WSDOT's full inventory. Image URLs carry no access code."""
    code = os.environ.get("WSDOT_ACCESS_CODE")
    if not code:
        print("WSDOT_ACCESS_CODE not set; skipping WSDOT")
        return
    base = "https://wsdot.wa.gov/Traffic/api/"
    st, body = get(base + "MountainPassConditions/MountainPassConditionsREST.svc/GetMountainPassConditionsAsJson?AccessCode=" + code)
    print(f"\n=== WSDOT MountainPassConditions: HTTP {st}")
    passes = json.loads(body) if st == 200 else []
    for p in passes:
        print(f"  {p.get('MountainPassId')} | {p.get('MountainPassName')} | {p.get('Latitude')},{p.get('Longitude')}"
              f" | elev {p.get('ElevationInFeet')} | road {p.get('RoadCondition')} | {p.get('DateUpdated')}")
    st, body = get(base + "HighwayCameras/HighwayCamerasREST.svc/GetCamerasAsJson?AccessCode=" + code, timeout=60)
    print(f"\n=== WSDOT HighwayCameras: HTTP {st}")
    cams = json.loads(body) if st == 200 else []
    print(f"  {len(cams)} cameras; active {sum(1 for c in cams if c.get('IsActive'))}")
    if cams:
        print("  shape:", json.dumps(shape(cams[0]))[:600])
    for p in passes:
        lat, lon = p.get("Latitude"), p.get("Longitude")
        if not lat or not lon:
            continue
        near = []
        for c in cams:
            loc = c.get("CameraLocation") or {}
            if loc.get("Latitude") and loc.get("Longitude"):
                near.append((km(lat, lon, loc["Latitude"], loc["Longitude"]), c))
        near.sort(key=lambda x: x[0])
        print(f"\n  -- near {p.get('MountainPassName')} (elev {p.get('ElevationInFeet')})")
        for d, c in [x for x in near if x[0] < 12][:8]:
            loc = c["CameraLocation"]
            print(f"     {d:4.1f} km | {c.get('CameraID')} | active {c.get('IsActive')} | {c.get('Title')} | {loc.get('RoadName')}"
                  f" MP {loc.get('MilePost')} | {loc.get('Latitude'):.5f},{loc.get('Longitude'):.5f} | {c.get('ImageURL')}"
                  f" | owner {c.get('CameraOwner')}")


# Q20a corridor pages (2026-11-30): every official report and camera on a whole route, to pick the corridor page layer.
# Q20 (2026-12-08 02:20Z): Highway 58 Oregon (Eugene to US 97 over Willamette Pass)
CORRIDOR_ROUTES = {"I84": "I-84", "US26": "US 26", "I5": "I-5", "OR58": "OR 58",
                   "US20": "US 20", "OR22": "OR 22",  # Q38 (2026-12-10): Santiam Pass webcam page needs US 20 + OR 22 cams
                   "OR204": "OR 204", "US395": "US 395",  # Q38 roll 9 (2026-12-10): Tollgate + Battle Mountain webcam pages
                   "OR35": "OR 35"}  # Q38 (2026-12-18): Bennett Pass, for the sections that join it (odot_next)
# Q20 (2026-12-08): Idaho road pages after I-84: US 95 (Oregon line to Canada), then I-15
IDAHO_CORRIDOR_ROUTES = {"I84": "I-84", "US95": "US 95", "I15": "I-15"}


def corridors():
    """ODOT RW reports and CCTV on I-84, US 26, I-5 and OR 58 (Oregon), Idaho winterroads and cameras on I-84, ordered by milepost."""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from build_site import norm_route
    key = os.environ.get("ODOT_KEY")
    if key:
        hdr = {"Ocp-Apim-Subscription-Key": key, "Cache-Control": "no-cache"}
        st, body = get("https://api.odot.state.or.us/tripcheck/RW/Metadata", hdr)
        meta = json.loads(body).get("road-weather-items", {}) if st == 200 else {}

        def lookup(lst, k, val):
            for x in meta.get(lst, []):
                if str(x.get(k)) == str(val).split(".")[0]:
                    return next((v for kk, v in x.items() if kk.endswith("desc")), "")
            return ""
        st, body = get("https://api.odot.state.or.us/tripcheck/RW/Reports", hdr)
        reports = json.loads(body).get("road-weather-reports", []) if st == 200 else []
        print(f"\n=== CORRIDOR ODOT RW/Reports: HTTP {st}, {len(reports)} reports; route ids seen:",
              sorted({str(r.get('location', {}).get('route-id')) for r in reports})[:80])
        for lst in ("road-condition-list", "driving-restriction-list"):  # every wording a report can carry
            print(f"\n  -- ODOT {lst}:", "; ".join(next((str(v) for k, v in x.items() if k.endswith("desc")), "") for x in meta.get(lst, [])))
        for rid, name in CORRIDOR_ROUTES.items():
            rows = [r for r in reports if norm_route(r.get("location", {}).get("route-id")) == rid]
            rows.sort(key=lambda r: float(r["location"].get("start-location", {}).get("start-milepost") or 0))
            print(f"\n  -- ODOT reports on {name}: {len(rows)}")
            for r in rows:
                loc = r["location"]
                a, b = loc.get("start-location", {}), loc.get("end-location", {})
                print(f"     {loc.get('location-name')} | hwy {loc.get('hwy-id')} | MP {a.get('start-milepost')}-{b.get('end-milepost')}"
                      f" | {a.get('start-lat')},{a.get('start-long')} to {b.get('end-lat')},{b.get('end-long')}"
                      f" | road {lookup('road-condition-list', 'road-cond-id', r.get('road-conditions', {}).get('road-cond-id'))}"
                      f" | weather {lookup('weather-condition-list', 'weather-id', r.get('weather-conditions', {}).get('weather-id'))}"
                      f" | chains {lookup('driving-restriction-list', 'restriction-id', r.get('driving-restriction', {}).get('restriction-id'))}"
                      f" | entry {r.get('entry-time')} | expiry {r.get('expiry-time')}")
        st, body = get("https://api.odot.state.or.us/tripcheck/Cctv/Inventory", hdr)
        cams = json.loads(body).get("CCTVInventoryRequest", []) if st == 200 else []
        print(f"\n=== CORRIDOR ODOT Cctv/Inventory: HTTP {st}, {len(cams)} cameras")
        for rid, name in CORRIDOR_ROUTES.items():
            rows = [c for c in cams if norm_route(c.get("route-id")) == rid]
            rows.sort(key=lambda c: float(c.get("milepoint") or 0))
            print(f"\n  -- ODOT cameras on {name}: {len(rows)}")
            for c in rows:
                print(f"     MP {c.get('milepoint')} | {c['device-id']} | {c['device-name']} | {c.get('latitude')},{c.get('longitude')}"
                      f" | {c.get('cctv-url')} | {c.get('cctv-other')}")
    else:
        print("ODOT_KEY not set; skipping corridor Oregon")
    key = os.environ.get("IDAHO511_KEY")
    if not key:
        print("IDAHO511_KEY not set; skipping corridor Idaho")
        return
    st, body = get("https://511.idaho.gov/api/v3/get/winterroads?key=" + key + "&format=json")
    segs = json.loads(body) if st == 200 else []
    st2, body2 = get("https://511.idaho.gov/api/v2/get/cameras?key=" + key + "&format=json")
    cams = json.loads(body2) if st2 == 200 else []
    for rid, name in IDAHO_CORRIDOR_ROUTES.items():
        rows = [r for r in segs if norm_route(r.get("RoadwayName")) == rid]
        print(f"\n=== CORRIDOR Idaho winterroads on {name}: HTTP {st}, {len(rows)} segments")
        for r in rows:
            print(f"     {r.get('RoadwayName')} | {r.get('LocationDescription')} | {r.get('Overall Status')}"
                  f" | special {r.get('Special Conditions')} | updated {r.get('LastUpdated')}")
        dash = name.replace(" ", "-")
        rows = [c for c in cams if norm_route(c.get("Roadway")) == rid or dash in (c.get("Location") or "")]
        # I-84 runs west to east; US 95 and I-15 run south to north
        rows.sort(key=lambda c: (c.get("Longitude") or 0) if rid == "I84" else (c.get("Latitude") or 0))
        print(f"\n=== CORRIDOR Idaho cameras on {name} ({'west to east' if rid == 'I84' else 'south to north'}): {len(rows)}")
        for c in rows:
            for v in c.get("Views", []):
                print(f"     cam {c['Id']} {c.get('Source')} | {c.get('Location')} | {c.get('Latitude')},{c.get('Longitude')}"
                      f" | view {v['Id']} {v['Status']} {v['Url']} | {v.get('Description')}")

def idaho_joins():
    """2026-12-18 (Q38): which Idaho 511 segments join the one a pass page shows. Prints, for every pass that uses Idaho 511,
    its own segment and each end point (with the distance to the summit), then every segment of any route with an end within
    0.6 km of that end. build_site reads the picked Ids from config/passes.json (idaho_next)."""
    key = os.environ.get("IDAHO511_KEY")
    if not key:
        print("IDAHO511_KEY not set; skipping Idaho joins")
        return
    from build_site import decode_polyline, norm_route, seg_km
    st, body = get("https://511.idaho.gov/api/v3/get/winterroads?key=" + key + "&format=json")
    rows = json.loads(body) if st == 200 else []
    print(f"\n=== Idaho winterroads that join a pass's own segment: HTTP {st}, {len(rows)} segments")
    lines = {r["Id"]: [pts for pts in map(decode_polyline, r.get("EncodedPolyline") or []) if pts] for r in rows}

    def ends(i):
        """Loose ends of a segment: an end point of one of its lines that no other line of it touches."""
        pts = [x for ln in lines[i] for x in (ln[0], ln[-1])]
        loose = [p for n, p in enumerate(pts) if not any(m // 2 != n // 2 and km(*p, *q) < 0.05 for m, q in enumerate(pts))]
        return loose or pts
    here = os.path.dirname(os.path.abspath(__file__))
    with open(os.path.join(here, "..", "config", "passes.json")) as f:
        passes = [p for p in json.load(f)["ready"] if p["source"] == "idaho-511" or p["slug"] == "raynolds-pass"]
    for p in passes:
        near = sorted((min(seg_km(p["lat"], p["lon"], a, b) for ln in lines[r["Id"]] for a, b in zip(ln, ln[1:])), r["Id"])
                      for r in rows if norm_route(r.get("RoadwayName")) == norm_route(p["route"]) and any(len(x) > 1 for x in lines[r["Id"]]))
        by = {r["Id"]: r for r in rows}
        say = lambda r: f"{r['Id']} | {r.get('RoadwayName')} | {r.get('LocationDescription')} | {r.get('Overall Status')} | {r.get('Special Conditions')}"
        if not near:
            print(f"\n  -- {p['slug']} ({p['route']}): no segment on this route; any segment with an end within 15 km of the summit:")
            for r in rows:
                for q in ends(r["Id"]):
                    if km(p["lat"], p["lon"], *q) < 15:
                        print(f"     {say(r)} | end {q[0]:.5f},{q[1]:.5f} | {km(p['lat'], p['lon'], *q):.1f} km")
            continue
        d, own = near[0]
        print(f"\n  -- {p['slug']} ({p['route']}): {d:.2f} km | own {say(by[own])} | {len(lines[own])} lines")
        for d2, i in near[1:]:
            if d2 < 35:
                print(f"     also on the route: {d2:.2f} km | {say(by[i])} | ends " + "; ".join(f"{q[0]:.5f},{q[1]:.5f}" for q in ends(i)))
        for q in ends(own):
            print(f"     end {q[0]:.5f},{q[1]:.5f} | {km(p['lat'], p['lon'], *q):.1f} km from the summit")
            for r in rows:
                gap = min((km(*q, *x) for x in ends(r["Id"])), default=99)
                if r["Id"] != own and gap < 0.6:
                    print(f"        joins {say(r)} | gap {gap:.2f} km")


def idaho_cctv_probe():
    """2026-12-08: every 511.idaho.gov/map/Cctv image has failed from GitHub runners since 2026-12-06 ~18:20Z (fine from
    elsewhere). One plain request each to two cameras, to record what the runner gets back (status, type, size or error)."""
    for v in (460, 388):
        url = f"https://511.idaho.gov/map/Cctv/{v}"
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                body = r.read()
                print(f"  CCTV probe {v}: HTTP {r.status} | {r.headers.get('Content-Type')} | {len(body)} bytes | starts {body[:4]!r}")
        except urllib.error.HTTPError as e:
            print(f"  CCTV probe {v}: HTTP {e.code} | {e.headers.get('Content-Type')} | server {e.headers.get('Server')} | {e.read()[:160]!r}")
        except Exception as e:
            print(f"  CCTV probe {v}: {type(e).__name__}: {e}")


# OWNER D50 (2026-12-24): before building pages for the states on Idaho's 511 platform, check that their camera images load
# from GitHub runners (Idaho's CloudFront has refused runners since 2026-12-06). Camera Ids are the samples printed on each
# state's own API help page (/help/endpoint/cameras); /map/Cctv/{Id} is allowed by every robots.txt (only /map/map*/ is not).
# Ids that answer with the 15,136-byte PNG are the platform's 'no image' card: still a test of the path, not of a live camera.
D50_CCTV = [
    ("Wisconsin", "https://511wi.gov/map/Cctv/", (1450, 1451)),
    ("Nevada", "https://www.nvroads.com/map/Cctv/", (2362, 2363)),
    ("Utah", "https://udottraffic.utah.gov/map/Cctv/", (15160, 15161)),
    ("Arizona", "https://az511.com/map/Cctv/", (960, 961)),
    ("Alaska", "https://511.alaska.gov/map/Cctv/", (459, 467)),
    ("Idaho (control)", "https://511.idaho.gov/map/Cctv/", (460,)),
]


def d50_cctv_probe(rounds=2, gap=90):
    """One plain request per camera per round, rounds `gap` s apart (Idaho's refusals came and went)."""
    import time
    for n in range(rounds):
        if n:
            time.sleep(gap)
        print(f"  round {n + 1} at {time.strftime('%H:%M:%SZ', time.gmtime())}")
        for state, base, ids in D50_CCTV:
            for v in ids:
                req = urllib.request.Request(f"{base}{v}", headers={"User-Agent": UA})
                try:
                    with urllib.request.urlopen(req, timeout=20) as r:
                        body = r.read()
                        card = " (no-image card)" if len(body) == 15136 and body[:4] == b"\x89PNG" else ""
                        print(f"    {state} {v}: HTTP {r.status} | {r.headers.get('Content-Type')} | {len(body)} bytes{card} | "
                              f"x-cache {r.headers.get('X-Cache')} | last-modified {r.headers.get('Last-Modified')}")
                except urllib.error.HTTPError as e:
                    print(f"    {state} {v}: HTTP {e.code} | {e.headers.get('Content-Type')} | server {e.headers.get('Server')} | "
                          f"x-cache {e.headers.get('X-Cache')} | {e.read()[:120]!r}")
                except Exception as e:
                    print(f"    {state} {v}: {type(e).__name__}: {e}")


def idaho_keyed_views():
    """2026-12-24 (Q34, OWNER D37 reply): ITD's 511 team says an approved image endpoint exists for API key holders. Its docs
    (help/endpoint/cameras, help/subendpoint/cameras) list only View Id, Url, Status, Description, sample Url /map/Cctv/{Id}.
    One keyed call to api/v2/get/cameras: for the 54 views on our pages, print what the API itself hands back (every field
    name, Url shapes with digits as N and the key masked, statuses). Only if the API gives a Url other than /map/Cctv/{Id}
    (the refused one) fetch one such image once, as given. Guess no other endpoint."""
    key = os.environ.get("IDAHO511_KEY")
    if not key:
        print("IDAHO511_KEY not set; skipping keyed views")
        return
    here = os.path.dirname(os.path.abspath(__file__))
    ours = set()
    for name in ("passes.json", "corridors.json"):
        with open(os.path.join(here, "..", "config", name)) as f:
            ours |= {int(m) for m in re.findall(r"511\.idaho\.gov/map/Cctv/(\d+)", f.read())}
    st, body = get("https://511.idaho.gov/api/v2/get/cameras?key=" + key + "&format=json")
    print(f"\n=== Idaho keyed cameras API: HTTP {st}, {len(body)} bytes; our views {len(ours)}")
    if st != 200:
        print(f"  {body[:200]!r}")
        return
    cams = json.loads(body)
    mask = lambda u: re.sub(r"(?<=[/=])\d+", "N", (u or "").replace(key, "KEY"))
    cam_keys, view_keys, shapes, status, other = {}, {}, {}, {}, []
    for c in cams:
        for k in c:
            cam_keys[k] = cam_keys.get(k, 0) + 1
        for v in c.get("Views") or []:
            for k in v:
                view_keys[k] = view_keys.get(k, 0) + 1
            s = mask(v.get("Url"))
            shapes[s] = shapes.get(s, 0) + 1
            if v.get("Id") in ours:
                status[v.get("Status")] = status.get(v.get("Status"), 0) + 1
                if (v.get("Url") or "") != f"https://511.idaho.gov/map/Cctv/{v.get('Id')}":
                    other.append(v)
    print(f"  {len(cams)} cameras; camera fields {cam_keys}")
    print(f"  view fields {view_keys}")
    print(f"  view Url shapes (all cameras) {shapes}")
    print(f"  our views: statuses {status}; {len(other)} with a Url other than /map/Cctv/{{Id}}")
    for v in other[:5]:
        print(f"    view {v.get('Id')}: {mask(v.get('Url'))} | {v.get('Status')}")
    if other:
        req = urllib.request.Request(other[0]["Url"], headers={"User-Agent": UA})
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                b = r.read()
                print(f"  fetched view {other[0]['Id']} as given: HTTP {r.status} | {r.headers.get('Content-Type')} | {len(b)} bytes | starts {b[:4]!r}")
        except urllib.error.HTTPError as e:
            print(f"  fetched view {other[0]['Id']} as given: HTTP {e.code} | {e.headers.get('Content-Type')} | server {e.headers.get('Server')}")
        except Exception as e:  # noqa: BLE001
            print(f"  fetched view {other[0]['Id']} as given: {type(e).__name__}")


def open_feeds():
    """2026-12-18 (Q38): ODOT incidents and Idaho 511 events, for "Is it open?" on the Oregon and Idaho passes (as scripts/wa_alerts.py does
    for Washington). Prints each feed's fields, the values its coded fields take, and every row on a pass's own highway within 80 km."""
    from build_site import norm_route
    here = os.path.dirname(os.path.abspath(__file__))
    with open(os.path.join(here, "..", "config", "passes.json")) as f:
        ready = json.load(f)["ready"]

    def clean(r):
        """The repo is public and this listing is committed: road crews' names and phone numbers sit in the free-text fields
        (Idaho's 'Comment'), so those fields are listed by length only, and any phone number or email elsewhere is blanked."""
        if isinstance(r, dict):
            return {k: f"({len(v or '')} characters, not listed)" if k.lower() in ("comment", "comments") else clean(v) for k, v in r.items()}
        if isinstance(r, list):
            return [clean(v) for v in r]
        if isinstance(r, str):
            return re.sub(r"\(?\d{3}\)?[-. ]*\d{3}[-. ]\d{4}|\S+@\S+", "(removed)", r)
        return r

    def flat(o, pre=""):
        if isinstance(o, dict):
            for k, v in o.items():
                yield from flat(v, f"{pre}.{k}" if pre else k)
        elif isinstance(o, list):
            if not o:
                yield pre + "[]", None
            for v in o:
                yield from flat(v, pre + "[]")
        else:
            yield pre, o

    def tell(name, rows):
        seen = {}
        for r in rows:
            for k, v in flat(r):
                if "olyline" not in k:
                    seen.setdefault(k, {}).setdefault(str(v)[:90], 0)
                    seen[k][str(v)[:90]] += 1
        print(f"\n  -- {name}: fields (filled rows, different values, the commonest)")
        for k, vals in seen.items():
            top = sorted(vals.items(), key=lambda x: -x[1])[:25 if len(vals) <= 25 else 4]
            print(f"     {k}: {sum(vals.values())}, {len(vals)}: " + " ; ".join(f"{v} ({n})" for v, n in top))

    def near(name, rows, sources, at, route):
        for p in [p for p in ready if p["source"] in sources]:
            hits = []
            for r in rows:
                pts = [x for x in at(r) if x[0] and x[1]]
                d = min((km(p["lat"], p["lon"], *x) for x in pts), default=999)
                if d < 80 and norm_route(route(r)) == norm_route(p["route"]):
                    hits.append((d, r))
            print(f"\n  -- {name} on {p['route']} within 80 km of {p['slug']}: {len(hits)}")
            for d, r in sorted(hits, key=lambda x: x[0])[:12]:
                print(f"     {d:.0f} km | " + json.dumps({k: v for k, v in r.items() if "olyline" not in k and v not in (None, "", [])})[:1800])

    key = os.environ.get("ODOT_KEY")
    if key:
        hdr = {"Ocp-Apim-Subscription-Key": key, "Cache-Control": "no-cache"}
        for path in ("Incidents", "Incidents/Metadata"):
            st, body = get("https://api.odot.state.or.us/tripcheck/" + path, hdr)
            print(f"\n=== OPEN ODOT {path}: HTTP {st}, {len(body)} bytes")
            if st != 200:
                print("  ", body[:200])
                continue
            data = json.loads(body)
            print("  shape:", json.dumps(shape(data))[:3000])
            if path == "Incidents":
                rows = [clean(r) for r in next((v for v in data.values() if isinstance(v, list)), [])]
                tell("ODOT incidents", rows)
                loc = lambda r: r.get("location") or {}
                ll = lambda x: (x.get("start-lat") or x.get("end-lat"), x.get("start-long") or x.get("end-long"))
                near("ODOT incidents", rows, ("odot-tripcheck",),
                     lambda r: [ll(loc(r).get("start-location") or {}), ll(loc(r).get("end-location") or {})], lambda r: loc(r).get("route-id"))
                print("\n  -- ODOT incidents: every different headline")
                for h in sorted({str(r.get("headline")) for r in rows}):
                    print("    ", h[:300])
                print("\n  -- ODOT incidents that are closures, long delays, crashes or weather")
                for r in rows:
                    if r.get("impact-id") not in ("0", "1", "7") or r.get("event-type-id") not in ("RW", "LE", "MS"):
                        print("     " + json.dumps({k: v for k, v in r.items() if v not in ("", [])})[:1800])
            else:
                print("  ", json.dumps(clean(data))[:6000])
    else:
        print("ODOT_KEY not set; skipping ODOT incidents")
    key = os.environ.get("IDAHO511_KEY")
    if not key:
        print("IDAHO511_KEY not set; skipping Idaho events")
        return
    for what in ("event", "alerts"):
        st, body = get(f"https://511.idaho.gov/api/v2/get/{what}?key={key}&format=json")
        print(f"\n=== OPEN Idaho {what}: HTTP {st}, {len(body)} bytes")
        if st != 200:
            print("  ", body[:200])
            continue
        rows = [clean(r) for r in json.loads(body)]
        tell(f"Idaho {what}", rows)
        if what == "event":
            near("Idaho events", rows, ("idaho-511",), lambda r: [(r.get("Latitude"), r.get("Longitude")), (r.get("LatitudeSecondary"), r.get("LongitudeSecondary"))],
                 lambda r: r.get("RoadwayName"))
        for r in rows[:4]:
            print("   row:", json.dumps(r)[:2500])


def idaho_road_points():
    """2026-12-18 (Q38): where each Idaho pass's stretch of road runs, for "Is it open?" from Idaho 511's events (scripts/id_events.py).
    An event has points, not a milepost field, so this turns the stretch's own Idaho 511 segments (config idaho_road "segs") into
    [miles from the summit, lat, lon] about every mile, for config/id-roads.json (one JSON line per pass here). Miles are measured along
    the segments, negative on the first of the pass's two sides: some mileposts are not a mile apart (ID 55, US 95 over Lewiston Hill).
    Then every event within 3 km of a stretch, with the mileposts in its own text beside ours, and every full closure in the state."""
    key = os.environ.get("IDAHO511_KEY")
    if not key:
        print("IDAHO511_KEY not set; skipping Idaho road points")
        return
    from build_site import decode_polyline, idaho_place, norm_route
    here = os.path.dirname(os.path.abspath(__file__))
    with open(os.path.join(here, "..", "config", "passes.json")) as f:
        # idaho_up: the Idaho side of a pass in another state (Teton: ID 33, Raynolds: ID 87), miles from the state line or the pass
        passes = [dict(p, route=p["idaho_up"]["route"], idaho_road=p["idaho_up"]) if p.get("idaho_up") else p
                  for p in json.load(f)["ready"] if p.get("idaho_road") or p.get("idaho_up")]
    st, body = get("https://511.idaho.gov/api/v3/get/winterroads?key=" + key + "&format=json")
    by = {str(r["Id"]): r for r in json.loads(body)} if st == 200 else {}
    st2, body2 = get("https://511.idaho.gov/api/v2/get/event?key=" + key + "&format=json")
    events = json.loads(body2) if st2 == 200 else []
    print(f"\n=== IDAHO ROAD POINTS: winterroads HTTP {st}, {len(by)} segments; events HTTP {st2}, {len(events)}")
    table = {}
    for p in passes:
        spec, pts, east = p["idaho_road"], [], (p["idaho_road"].get("sides") or ["west"])[0] in ("west", "northwest", "southwest")
        for i in spec["segs"]:
            r = by.get(i)
            lines = [ln for ln in map(decode_polyline, (r or {}).get("EncodedPolyline") or []) if len(ln) > 1]
            if not lines:
                print(f"  !! {p['slug']}: segment {i} gone")
                continue
            size = lambda ln: sum(km(*a, *b) for a, b in zip(ln, ln[1:]))
            ln = max(lines, key=size)
            if (ln[0][1] > ln[-1][1]) if east else (ln[0][0] > ln[-1][0]):
                ln = ln[::-1]
            mp, total, run = idaho_place(r.get("LocationDescription"))[1], size(ln), 0.0
            a, b = pts[-1][0] if pts else 0.0, total / 1.609344
            print(f"  {p['slug']}: segment {i} {r.get('LocationDescription')}: {len(lines)} lines {[round(size(x) / 1.609344, 1) for x in lines]} mi, mileposts {mp}")
            part, last = [], -9
            for n, q in enumerate(ln):
                run += km(*ln[n - 1], *q) if n else 0
                m = a + b * run / total
                if m - last >= 0.9 or n == len(ln) - 1:
                    part.append([m, round(q[0], 4), round(q[1], 4)])
                    last = m
            pts += part
        if not pts:
            continue
        at = min(pts, key=lambda x: km(p["lat"], p["lon"], x[1], x[2]))
        pts = [[round(m - at[0], 1), y, x] for m, y, x in pts]
        table[p["slug"]] = pts
        print(f"  {p['slug']}: {len(pts)} points, {pts[0][0]} to {pts[-1][0]}; summit ({km(p['lat'], p['lon'], at[1], at[2]):.2f} km away)")
        for r in events:
            if norm_route(r.get("RoadwayName")) != norm_route(p["route"]):
                continue
            ms = []
            for y, x in ((r.get("Latitude"), r.get("Longitude")), (r.get("LatitudeSecondary"), r.get("LongitudeSecondary"))):
                if y and x:
                    d, m = min((km(y, x, q[1], q[2]), q[0]) for q in pts)
                    ms.append(f"{m} ({d:.1f} km off)")
            if any(float(re.search(r"\(([\d.]+) km", m).group(1)) < 3 for m in ms):
                print(f"     event {r['ID']} {r.get('EventType')} {r.get('DirectionOfTravel')} full={r.get('IsFullClosure')}: ours {' / '.join(ms)} | "
                      + re.sub(r"\(?\d{3}\)?[-. ]*\d{3}[-. ]\d{4}|\S+@\S+", "(removed)", str(r.get("Description")))[:260])
    for slug, pts in table.items():
        print(f"POINTS {slug} " + json.dumps(pts, separators=(",", ":")))
    print("\n  -- every full closure in the state")
    for r in events:
        if r.get("IsFullClosure") or r.get("EventType") not in ("roadwork",):
            print("     " + re.sub(r"\(?\d{3}\)?[-. ]*\d{3}[-. ]\d{4}|\S+@\S+", "(removed)", json.dumps(
                {k: r.get(k) for k in ("ID", "RoadwayName", "DirectionOfTravel", "Description", "EventType", "EventSubType", "LanesAffected", "StartDate",
                                       "PlannedEndDate", "LastUpdated", "Recurrence", "RecurrenceSchedules")})))


def road_page_alerts():
    """2026-12-18 (Q38): which ODOT incidents and Idaho 511 events belong to the 4 Oregon and 2 Idaho road pages when matched by route name,
    and which rows lie on the same ODOT highway numbers under another route name. Place fields, headline and impact only: no comments."""
    from build_site import norm_route
    from or_incidents import plain
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "config", "corridors.json")) as f:
        roads = [c for c in json.load(f)["ready"] if c["source"] in ("odot-rw", "idaho-511")]
    ours = {norm_route(c["route"]): c["slug"] for c in roads}
    key = os.environ.get("ODOT_KEY")
    st, body = get("https://api.odot.state.or.us/tripcheck/Incidents", {"Ocp-Apim-Subscription-Key": key}) if key else (0, "{}")
    rows = json.loads(body).get("incidents", []) if st == 200 else []
    nums = {"001", "002", "006", "018", "047", "026", "053", "041", "005", "004"}
    print(f"\n=== ROAD PAGE ALERTS: ODOT Incidents HTTP {st}, {len(rows)} rows; route names {sorted({str((r.get('location') or {}).get('route-id')) for r in rows})}")
    for r in rows:
        loc = r.get("location") or {}
        a, b = loc.get("start-location") or {}, loc.get("end-location") or {}
        slug = ours.get(norm_route(loc.get("route-id")))
        if slug or loc.get("hwy-id") in nums:
            print(f"     {slug or '-'} | {loc.get('route-id')} hwy {loc.get('hwy-id')} {loc.get('direction')!r} MP {a.get('start-milepost')} to {b.get('end-milepost')} | "
                  f"{a.get('start-lat')},{a.get('start-long')} to {b.get('end-lat')},{b.get('end-long')} | {a.get('location-desc')} -> {b.get('location-desc')} | "
                  f"{r.get('event-type-id')}/{r.get('event-subtype-id')} impact {r.get('impact-id')} | updated {r.get('update-time')} | {plain(r.get('headline'))[:200]}")
    key = os.environ.get("IDAHO511_KEY")
    st, body = get("https://511.idaho.gov/api/v2/get/event?key=" + key + "&format=json") if key else (0, "[]")
    rows = json.loads(body) if st == 200 else []
    print(f"\n  -- Idaho 511 events HTTP {st}, {len(rows)} rows; road names {sorted({str(r.get('RoadwayName')) for r in rows if re.match(r'(I|US|SH)-', str(r.get('RoadwayName')))})}")
    for r in rows:
        if norm_route(r.get("RoadwayName")) in ours or re.match(r"(I-84|US-95)", str(r.get("RoadwayName"))):
            print(f"     {r.get('RoadwayName')} {r.get('DirectionOfTravel')} {r.get('EventType')}/{r.get('EventSubType')} full={r.get('IsFullClosure')} | "
                  f"{r.get('Latitude')},{r.get('Longitude')} to {r.get('LatitudeSecondary')},{r.get('LongitudeSecondary')} | {r.get('StartDate')}-{r.get('PlannedEndDate')} upd {r.get('LastUpdated')} | {plain(r.get('Description'))[:260]}")


# OWNER line 161 (2026-12-25): Utah then Alaska from the owner's new keys (UDOT_KEY, AK511_KEY). Terms read 12-25: UDOT
# publishes only a disclaimer (no reuse limit); Alaska DOT&PF's copyright notice asks prior written authorization to republish
# its images, so Alaska cameras stay off pages (OWNER question). Three keyed Utah calls (10 per 60 s allowed), two Alaska calls.
UT_ROADS = re.compile(r"^(SR-210|SR-190|I-80|US-40|US-189|US-6|SR-92|SR-35|SR-39|SR-14|SR-143|SR-12|US-89|SR-150|SR-224|SR-248|US-191|SR-24|I-70|I-15|SR-20|SR-21|SR-153|SR-31|SR-65|SR-158)\b")


def img_probe(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            b = r.read()
            card = " (no-image card)" if len(b) == 15136 and b[:4] == b"\x89PNG" else ""
            return f"HTTP {r.status} | {r.headers.get('Content-Type')} | {len(b)} bytes{card} | last-modified {r.headers.get('Last-Modified')}"
    except urllib.error.HTTPError as e:
        return f"HTTP {e.code} | {e.headers.get('Content-Type')} | server {e.headers.get('Server')}"
    except Exception as e:  # noqa: BLE001
        return f"{type(e).__name__}"


def utah():
    key = os.environ.get("UDOT_KEY")
    if not key:
        print("UDOT_KEY not set; skipping Utah")
        return
    api = "https://www.udottraffic.utah.gov/api/v2/get/{}?key=" + key + "&format=json"
    out = {}
    for ep in ("mountainpasses", "cameras", "roadconditions"):
        st, body = get(api.format(ep))
        print(f"\n=== Utah {ep}: HTTP {st}, {len(body)} bytes")
        out[ep] = json.loads(body) if st == 200 else []
        if st != 200:
            print(f"  {body[:160]!r}".replace(key, "KEY"))
        elif out[ep]:
            print(f"  fields {sorted(out[ep][0].keys())}")
    passes, cams, roads = out["mountainpasses"], out["cameras"], out["roadconditions"]
    srcs = {}
    for c in cams:
        srcs[c.get("Source")] = srcs.get(c.get("Source"), 0) + 1
    print(f"\n  {len(cams)} cameras by Source {srcs}")
    probe = []
    for p in sorted(passes, key=lambda x: str(x.get("Roadway"))):
        upd = p.get("LastUpdated")
        print(f"\n  PASS {p.get('MountainPassId')} | {p.get('Name')} | {p.get('Roadway')} | max elev {p.get('MaxElevation')} | "
              f"{p.get('Latitude')},{p.get('Longitude')} | RWIS {p.get('StationName')} | surface {p.get('SurfaceStatus')!r} "
              f"{p.get('SurfaceTemp')} | air {p.get('AirTemperature')} | precip {p.get('Precipitation')} rate {p.get('SnowfallRate')} | "
              f"vis {p.get('Visibility')} | updated {upd}")
        near = []
        for c in cams:
            try:
                d = km(float(p["Latitude"]), float(p["Longitude"]), float(c["Latitude"]), float(c["Longitude"]))
            except (TypeError, ValueError, KeyError):
                continue
            if d <= 6:
                near.append((d, c))
        for d, c in sorted(near, key=lambda x: x[0])[:6]:
            views = c.get("Views") or []
            vs = "; ".join(f"view {v.get('Id')} {v.get('Status')} {v.get('Description')!r} {str(v.get('Url')).replace(key, 'KEY')}" for v in views)
            print(f"     cam {c.get('Id')} {c.get('Source')} | {d:.1f} km | {c.get('Roadway')} {c.get('Direction')} | {c.get('Location')} | {vs}")
            for v in views:
                if v.get("Status") == "Enabled" and len(probe) < 8 and v.get("Url") and not any(v["Url"] == u for _, u in probe):
                    probe.append((p.get("Name"), v["Url"]))
                    break
    print("\n  -- canyon cameras (Location names a canyon, summit or pass)")
    for c in sorted(cams, key=lambda x: (str(x.get("Roadway")), str(x.get("Location")))):
        loc = str(c.get("Location"))
        if re.search(r"canyon|summit|pass\b|cyn|parleys|alta|snowbird|brighton|solitude", loc, re.I):
            views = c.get("Views") or []
            print(f"     cam {c.get('Id')} {c.get('Source')} | {c.get('Roadway')} {c.get('Direction')} | {loc} | "
                  f"{c.get('Latitude')},{c.get('Longitude')} | " + "; ".join(f"view {v.get('Id')} {v.get('Status')} {v.get('Description')!r}" for v in views))
    print("\n  -- road conditions on canyon and pass routes")
    words = {}
    for r in roads:
        words[(r.get("RoadCondition"), r.get("WeatherCondition"), r.get("Restriction"))] = words.get((r.get("RoadCondition"), r.get("WeatherCondition"), r.get("Restriction")), 0) + 1
    print(f"  {len(roads)} segments; (road, weather, restriction) counts {sorted(words.items(), key=lambda x: -x[1])[:25]}")
    newest = max((r.get("LastUpdated") or 0 for r in roads), default=0)
    print(f"  newest LastUpdated {newest}")
    for r in sorted(roads, key=lambda x: str(x.get("RoadwayName"))):
        if UT_ROADS.match(str(r.get("RoadwayName"))):
            print(f"     {r.get('Id')} | {r.get('RoadwayName')} | {r.get('RoadCondition')} | {r.get('WeatherCondition')} | {r.get('Restriction')} | upd {r.get('LastUpdated')}")
    print("\n  -- image probe from this runner (one request each)")
    for name, u in probe:
        print(f"     {name} | {u.replace(key, 'KEY')} | {img_probe(u)}")


# 2026-12-25 (Q5, Utah NEXT 1): UDOT's event list (same 511 software and key as Idaho's: api/v2/get/event) for "Is it open?" on the
# 7 Utah passes. Like Idaho, an event has points and no milepost field, so each pass's stretch is turned into [miles from the summit,
# lat, lon] from UDOT's own road-condition segments (one direction each, in road order) for config/ut-roads.json.
UT_STRETCH = {"little-cottonwood-canyon": ["542", "670"], "big-cottonwood-canyon": ["609", "629"], "parleys-canyon": ["667", "628"],
              "provo-canyon": ["490"], "daniels-summit": ["702"], "soldier-summit": ["654", "509"], "logan-canyon": ["643"]}


def utah_events():
    key = os.environ.get("UDOT_KEY")
    if not key:
        print("UDOT_KEY not set; skipping Utah events")
        return
    from build_site import decode_polyline, norm_route
    api = "https://www.udottraffic.utah.gov/api/v2/get/{}?key=" + key + "&format=json"
    st, body = get(api.format("roadconditions"))
    by = {str(r["Id"]): r for r in json.loads(body)} if st == 200 else {}
    st2, body2 = get(api.format("event"))
    events = json.loads(body2) if st2 == 200 else []
    print(f"\n=== UTAH EVENTS: roadconditions HTTP {st}, {len(by)} segments; event HTTP {st2}, {len(events)} rows")
    if st2 != 200:
        print(f"  {body2[:160]!r}".replace(key, "KEY"))
    if events:
        print(f"  fields {sorted(events[0].keys())}")
        cnt = {}
        for r in events:
            k = (r.get("EventType"), r.get("EventSubType"), bool(r.get("IsFullClosure")))
            cnt[k] = cnt.get(k, 0) + 1
        print(f"  (type, subtype, full) counts {sorted(cnt.items(), key=lambda x: -x[1])[:30]}")
        print(f"  road names {sorted({str(r.get('RoadwayName')) for r in events})}")
        for r in events[:4]:
            print("  sample " + re.sub(r"\(?\d{3}\)?[-. ]*\d{3}[-. ]\d{4}|\S+@\S+", "(removed)",
                  json.dumps({k: v for k, v in r.items() if k not in ("Comment", "EncodedPolyline", "DetourPolyline")}))[:900])
    here = os.path.dirname(os.path.abspath(__file__))
    with open(os.path.join(here, "..", "config", "passes.json")) as f:
        passes = {p["slug"]: p for p in json.load(f)["ready"] if p.get("source") == "udot-api"}
    size = lambda ln: sum(km(*a, *b) for a, b in zip(ln, ln[1:]))
    table = {}
    for slug, segs in UT_STRETCH.items():
        p, pts = passes.get(slug), []
        if not p:
            print(f"  !! {slug} not in config")
            continue
        for i in segs:
            r = by.get(i)
            raw = (r or {}).get("EncodedPolyline") or []
            raw = [raw] if isinstance(raw, str) else raw  # UDOT sends one string (Idaho a list)
            lines = [ln for ln in map(decode_polyline, raw) if len(ln) > 1]
            if not lines:
                print(f"  !! {slug}: segment {i} gone")
                continue
            # join the pieces end to end, nearest end first, starting from the piece farthest from the summit
            lines.sort(key=lambda ln: -min(km(p["lat"], p["lon"], *q) for q in (ln[0], ln[-1])))
            ln = list(lines.pop(0))
            while lines:
                j = min(range(len(lines)), key=lambda n: min(km(*ln[-1], *lines[n][0]), km(*ln[-1], *lines[n][-1])))
                nxt = lines.pop(j)
                ln += nxt if km(*ln[-1], *nxt[0]) <= km(*ln[-1], *nxt[-1]) else nxt[::-1]
            if pts:  # continue from where the previous segment ended
                last = (pts[-1][1], pts[-1][2])
                if km(*last, *ln[-1]) < km(*last, *ln[0]):
                    ln = ln[::-1]
            elif km(p["lat"], p["lon"], *ln[0]) < km(p["lat"], p["lon"], *ln[-1]) and len(segs) > 1:
                ln = ln[::-1]
            total, run, a, last = size(ln), 0.0, pts[-1][0] if pts else 0.0, -9
            print(f"  {slug}: segment {i} {r.get('RoadwayName')}: {len(raw)} lines, {total / 1.609344:.1f} mi, "
                  f"ends {ln[0][0]:.4f},{ln[0][1]:.4f} to {ln[-1][0]:.4f},{ln[-1][1]:.4f}")
            for n, q in enumerate(ln):
                run += km(*ln[n - 1], *q) if n else 0
                m = a + run / 1.609344
                if m - last >= 0.9 or n == len(ln) - 1:
                    pts.append([m, round(q[0], 4), round(q[1], 4)])
                    last = m
        if not pts:
            continue
        at = min(pts, key=lambda x: km(p["lat"], p["lon"], x[1], x[2]))
        pts = [[round(m - at[0], 1), y, x] for m, y, x in pts]
        table[slug] = pts
        print(f"  {slug}: {len(pts)} points, {pts[0][0]} to {pts[-1][0]}; summit {km(p['lat'], p['lon'], at[1], at[2]):.2f} km away; "
              f"first {pts[0][1:]}, last {pts[-1][1:]}")
        for r in events:
            if norm_route(r.get("RoadwayName")) != norm_route(p["route"]):
                continue
            ms = []
            for y, x in ((r.get("Latitude"), r.get("Longitude")), (r.get("LatitudeSecondary"), r.get("LongitudeSecondary"))):
                if y and x:
                    d, m = min((km(y, x, q[1], q[2]), q[0]) for q in pts)
                    ms.append(f"{m} ({d:.1f} km off)")
            print(f"     event {r.get('ID')} {r.get('RoadwayName')} {r.get('DirectionOfTravel')} {r.get('EventType')}/{r.get('EventSubType')} "
                  f"full={r.get('IsFullClosure')} sev={r.get('Severity')} | ours {' / '.join(ms)} | {r.get('StartDate')}-{r.get('PlannedEndDate')} "
                  f"upd {r.get('LastUpdated')} | sched {json.dumps(r.get('RecurrenceSchedules'))[:200]} | "
                  + re.sub(r"\(?\d{3}\)?[-. ]*\d{3}[-. ]\d{4}|\S+@\S+", "(removed)", str(r.get("Description")))[:300])
    for slug, pts in table.items():
        print(f"POINTS {slug} " + json.dumps(pts, separators=(",", ":")))
    print("\n  -- every full closure and incident in Utah (no comments)")
    for r in events:
        if r.get("IsFullClosure") or r.get("EventType") not in ("roadwork",):
            print("     " + re.sub(r"\(?\d{3}\)?[-. ]*\d{3}[-. ]\d{4}|\S+@\S+", "(removed)", json.dumps(
                {k: r.get(k) for k in ("ID", "RoadwayName", "DirectionOfTravel", "Description", "EventType", "EventSubType", "IsFullClosure",
                                       "Severity", "Name", "Location", "MPStart", "MPEnd", "EventCategory", "LanesAffected", "StartDate", "PlannedEndDate", "LastUpdated", "Latitude", "Longitude",
                                       "LatitudeSecondary", "LongitudeSecondary", "RecurrenceSchedules")}))[:700])


def alaska():
    key = os.environ.get("AK511_KEY")
    if not key:
        print("AK511_KEY not set; skipping Alaska")
        return
    api = "https://511.alaska.gov/api/v2/get/{}?key=" + key + "&format=json"
    st, body = get(api.format("winterroads"))
    print(f"\n=== Alaska winterroads: HTTP {st}, {len(body)} bytes")
    rows = json.loads(body) if st == 200 else []
    if rows:
        print(f"  fields {sorted(rows[0].keys())}")
        cnt = {}
        for r in rows:
            cnt[r.get("Overall Status")] = cnt.get(r.get("Overall Status"), 0) + 1
        print(f"  {len(rows)} rows; Overall Status counts {cnt}; newest {max((r.get('LastUpdated') or 0) for r in rows)}")
        for r in sorted(rows, key=lambda x: (str(x.get('RoadwayName')), str(x.get('LocationDescription'))))[:120]:
            print(f"     {r.get('RoadwayName')} | {r.get('AreaName')} | {r.get('LocationDescription')} | {r.get('Overall Status')} | "
                  f"{r.get('Surface Conditions')} | {r.get('Warnings')} | upd {r.get('LastUpdated')}")
    st, body = get(api.format("cameras"))
    print(f"\n=== Alaska cameras: HTTP {st}, {len(body)} bytes")
    cams = json.loads(body) if st == 200 else []
    if cams:
        srcs = {}
        for c in cams:
            srcs[c.get("Source")] = srcs.get(c.get("Source"), 0) + 1
        print(f"  {len(cams)} cameras by Source {srcs}; fields {sorted(cams[0].keys())}")
        n = 0
        for c in cams:
            for v in c.get("Views") or []:
                if v.get("Status") == "Enabled" and n < 2:
                    n += 1
                    print(f"     probe cam {c.get('Id')} {c.get('Roadway')} | {c.get('Location')} | {str(v.get('Url')).replace(key, 'KEY')} | {img_probe(v['Url'])}")


# OWNER D54 (2026-12-25): Ohio from OHGO_KEY. Terms read 12-25 22:2xZ (publicapi.ohgo.com: ODOT data "considered public domain and
# therefore freely available to anyone"; terms of use: a key on every request, a rate limit "for example 25 requests per second",
# AS IS, ODOT may revoke access; no attribution or image rule). The key rides in the Authorization header, never the URL. Four calls.
OH_ROUTES = re.compile(r"^(I|US|SR)-?\s?\d+", re.I)


def ohio():
    key = os.environ.get("OHGO_KEY")
    if not key:
        print("OHGO_KEY not set; skipping Ohio")
        return
    hdr = {"Authorization": "APIKEY " + key}
    out = {}
    for ep in ("cameras", "weather-sensor-sites", "incidents", "travel-delays"):
        st, body = get(f"https://publicapi.ohgo.com/api/v1/{ep}?page-all=true", headers=hdr)
        print(f"\n=== Ohio {ep}: HTTP {st}, {len(body)} bytes")
        if st != 200:
            print(f"  {body[:200]!r}".replace(key, "KEY"))
            out[ep] = []
            continue
        doc = json.loads(body)
        print(f"  top-level {sorted(doc.keys()) if isinstance(doc, dict) else type(doc).__name__}; "
              + "; ".join(f"{k}={doc.get(k)}" for k in ("lastUpdated", "totalPageCount", "totalResultCount", "currentResultCount") if isinstance(doc, dict)))
        rows = doc.get("results", []) if isinstance(doc, dict) else doc
        out[ep] = rows
        if rows:
            print(f"  fields {sorted(rows[0].keys())}")
            print(f"  shape {shape(rows[0])}"[:900].replace(key, "KEY"))
    cams = out["cameras"]
    routes, hosts, dirs = {}, {}, {}
    for c in cams:
        for v in c.get("cameraViews") or c.get("CameraViews") or []:
            r = str(v.get("mainRoute") or v.get("MainRoute"))
            m = OH_ROUTES.match(r)
            routes[m.group(0).upper().replace(" ", "") if m else "other"] = routes.get(m.group(0).upper().replace(" ", "") if m else "other", 0) + 1
            u = str(v.get("largeUrl") or v.get("LargeUrl") or "")
            h = u.split("/")[2] if u.count("/") >= 2 else "?"
            hosts[h] = hosts.get(h, 0) + 1
            d = v.get("direction") or v.get("Direction")
            dirs[d] = dirs.get(d, 0) + 1
    print(f"\n  {len(cams)} camera sites; views by route (top 30) {sorted(routes.items(), key=lambda x: -x[1])[:30]}")
    print(f"  image hosts {hosts}; directions {dirs}")
    for c in cams[:3]:
        print(f"  sample {json.dumps(c)[:700]}".replace(key, "KEY"))
    print("\n  -- image probe from this runner (one request each; spread over routes)")
    seen, n = set(), 0
    for c in cams:
        vs = c.get("cameraViews") or c.get("CameraViews") or []
        if not vs:
            continue
        r = str(vs[0].get("mainRoute") or vs[0].get("MainRoute"))
        if r in seen or n >= 8:
            continue
        seen.add(r)
        n += 1
        for size in ("smallUrl", "largeUrl"):
            u = vs[0].get(size) or vs[0].get(size[0].upper() + size[1:])
            if u:
                print(f"     {c.get('location') or c.get('Location')} | {r} | {size} {str(u).replace(key, 'KEY')} | {img_probe(u)}")
    wx = out["weather-sensor-sites"]
    st_words, cond, newest = {}, {}, ""
    for w in wx:
        cond[w.get("condition")] = cond.get(w.get("condition"), 0) + 1
        for s in w.get("surfaceSensors") or []:
            st_words[s.get("status")] = st_words.get(s.get("status"), 0) + 1
            newest = max(newest, str(s.get("lastUpdate") or ""))
    print(f"\n  {len(wx)} weather sites; severe {sum(1 for w in wx if w.get('severe'))}; condition counts {cond}; "
          f"surface status counts {sorted(st_words.items(), key=lambda x: -(x[1]))[:25]}; newest surface lastUpdate {newest}")
    for w in [w for w in wx if w.get("severe")][:10] + wx[:3]:
        print(f"     {w.get('location')} | {w.get('description')} | cond {w.get('condition')} | air {w.get('averageAirTemperature')} | "
              f"surface {[(s.get('name'), s.get('status'), s.get('surfaceTemperature'), s.get('lastUpdate')) for s in (w.get('surfaceSensors') or [])][:3]} | "
              f"atm {[(a.get('precipitation'), a.get('visibility'), a.get('lastUpdate')) for a in (w.get('atmosphericSensors') or [])][:2]}")
    phone = re.compile(r"\(?\d{3}\)?[-. ]?\d{3}[-. ]\d{4}")
    for ep in ("incidents", "travel-delays"):
        rows = out[ep]
        cats, stat = {}, {}
        for r in rows:
            cats[r.get("category")] = cats.get(r.get("category"), 0) + 1
            stat[r.get("roadStatus")] = stat.get(r.get("roadStatus"), 0) + 1
        print(f"\n  {ep}: {len(rows)} rows; category {cats}; roadStatus {stat}; with closure details {sum(1 for r in rows if r.get('roadClosureDetails'))}")
        for r in sorted(rows, key=lambda x: str(x.get("roadStatus")))[:25]:
            print(f"     {r.get('routeName')} {r.get('direction')} | {r.get('category')} | {r.get('roadStatus')} | {r.get('location')} | "
                  f"{phone.sub('[phone]', str(r.get('description')))[:220]}")


def ohio_cams():
    """2026-12-26: every OHGO camera on an interstate or US route (public metadata only) + RWIS sites, to pick Ohio build 1."""
    key = os.environ.get("OHGO_KEY")
    if not key:
        print("OHGO_KEY not set; skipping Ohio cams")
        return
    hdr = {"Authorization": "APIKEY " + key}
    st, body = get("https://publicapi.ohgo.com/api/v1/cameras?page-all=true", headers=hdr)
    print(f"\n=== Ohio camera list: HTTP {st}")
    if st != 200:
        return
    rows = []
    for c in json.loads(body).get("results", []):
        for v in c.get("cameraViews") or []:
            r = str(v.get("mainRoute") or "")
            m = re.match(r"^(I|US)-\d+", r)
            if m:
                rows.append((m.group(0), c.get("latitude"), c.get("longitude"), c.get("id"), r, v.get("largeUrl")))
    rows.sort(key=lambda x: (x[0], -(x[1] or 0)))
    print(f"  {len(rows)} views on I-/US- routes (route | id | lat,lon | mainRoute | url)")
    for rt, la, lo, i, r, u in rows:
        print(f"  CAM {rt} | {i} | {la:.4f},{lo:.4f} | {r} | {u}".replace(key, "KEY"))
    st, body = get("https://publicapi.ohgo.com/api/v1/weather-sensor-sites?page-all=true", headers=hdr)
    print(f"\n=== Ohio weather sites: HTTP {st}")
    if st == 200:
        for w in json.loads(body).get("results", []):
            ss = [(s.get("name"), s.get("status"), s.get("lastUpdate")) for s in (w.get("surfaceSensors") or [])]
            print(f"  WX {w.get('id')} | {w.get('latitude'):.4f},{w.get('longitude'):.4f} | {w.get('description')} | {ss[:4]}".replace(key, "KEY"))
    st, body = get("https://publicapi.ohgo.com/api/v1/incidents?page-all=true", headers=hdr)
    print(f"\n=== Ohio incidents: HTTP {st}; " + (f"{len(json.loads(body).get('results', []))} rows; first {json.dumps(json.loads(body).get('results', [])[:1])[:600]}" if st == 200 else ""))


# OWNER D50/D54 + reply 2026-12-28 18:26Z: ADOT approved the az511.com developer key (repo secret AZ511_KEY, added by the owner).
# Terms read 2026-12-28 19:2xZ (az511.com/developers/doc, /about/disclaimer, robots.txt): API 'enables developers to create mobile
# traffic apps for Arizona', 'Ten calls every 60 seconds'; resources Cameras, Weather Stations, Message Boards, Events, Alerts, Rest
# Areas, WZDx (no road-conditions resource listed); az511's disclaimer is only about suggested alternate routes and truck bans;
# robots.txt does not disallow /map/Cctv. ADOT's own site disclaimer (azdot.gov, read 11-30): 'Permission to reproduce may be required'.
# Keyless part first: does a GitHub runner get az511 images (Idaho and Alaska 403 there)? Then <= 7 keyed calls, 8 s apart.
AZ_ROUTES = re.compile(r"^(I-17|I-40|US-180|US-89A?|SR-89A?|SR-260|SR-87|SR-64|US-60|US-191|SR-77|SR-273|SR-373|US-160|SR-264|SR-188|SR-288)\b")
AZ_NORTH = 33.95  # north of the Phoenix metro: the snow country (Flagstaff 35.2, Payson 34.2, Show Low 34.25)


def arizona():
    import time
    print("\n=== Arizona: keyless image probe from this runner (az511 docs' sample views 960, 961)")
    for vid in (960, 961):
        print(f"     view {vid} | {img_probe(f'https://az511.com/map/Cctv/{vid}')}")
    key = os.environ.get("AZ511_KEY")
    if not key:
        print("AZ511_KEY not set; skipping keyed Arizona calls")
        return
    api = "https://az511.com/api/v2/get/{}?key=" + key + "&format=json"
    out = {}
    for n, ep in enumerate(("cameras", "weatherstations", "event", "alerts", "roadconditions", "winterroads", "mountainpasses")):
        if n:
            time.sleep(8)
        st, body = get(api.format(ep))
        print(f"\n=== Arizona {ep}: HTTP {st}, {len(body)} bytes")
        try:
            out[ep] = json.loads(body) if st == 200 else []
        except ValueError:
            out[ep] = []
            print("  not JSON")
        if st != 200:
            print(f"  {body[:160]!r}".replace(key, "KEY"))
        elif out[ep] and isinstance(out[ep], list):
            print(f"  {len(out[ep])} rows; fields {sorted(out[ep][0].keys())}")
    scrub = lambda t: re.sub(r"\(?\d{3}\)?[-. ]*\d{3}[-. ]\d{4}|\S+@\S+", "(removed)", re.sub(r"<[^>]+>", " ", str(t)))
    cams = out.get("cameras") or []
    srcs = {}
    for c in cams:
        srcs[c.get("Source")] = srcs.get(c.get("Source"), 0) + 1
    print(f"\n  {len(cams)} cameras by Source {srcs}")
    print(f"  -- cameras on snow-country routes north of {AZ_NORTH} (route | id | lat,lon | dir | location | views)")
    probe = []
    for c in sorted(cams, key=lambda x: (str(x.get("Roadway")), -(x.get("Latitude") or 0))):
        if not AZ_ROUTES.match(str(c.get("Roadway"))) or (c.get("Latitude") or 0) < AZ_NORTH:
            continue
        views = c.get("Views") or []
        print(f"  CAM {c.get('Roadway')} | {c.get('Id')} | {c.get('Latitude'):.4f},{c.get('Longitude'):.4f} | {c.get('Direction')} | "
              f"{c.get('Location')} | " + "; ".join(f"view {v.get('Id')} {v.get('Status')} {v.get('Description')!r}" for v in views))
        if str(c.get("Roadway")) in ("I-17", "I-40", "US-180") and len(probe) < 8:
            for v in views:
                if v.get("Status") == "Enabled" and v.get("Url"):
                    probe.append((f"{c.get('Roadway')} {c.get('Location')}", v["Url"]))
                    break
    wx = out.get("weatherstations") or []
    print(f"\n  -- {len(wx)} weather stations; north of {AZ_NORTH}: (id | lat,lon | air | surface | grip | updated)")
    grips = {}
    for w in wx:
        grips[w.get("LevelOfGrip")] = grips.get(w.get("LevelOfGrip"), 0) + 1
        if (w.get("Latitude") or 0) >= AZ_NORTH:
            print(f"  WX {w.get('Id')} | {w.get('Latitude'):.4f},{w.get('Longitude'):.4f} | {w.get('AirTemperature')} | "
                  f"{w.get('SurfaceTemperature')} | {w.get('LevelOfGrip')} | {w.get('LastUpdated')}")
    print(f"  LevelOfGrip counts {grips}")
    ev = out.get("event") or []
    cnt = {}
    for r in ev:
        k = (r.get("EventType"), r.get("EventSubType"), bool(r.get("IsFullClosure")))
        cnt[k] = cnt.get(k, 0) + 1
    print(f"\n  -- {len(ev)} events; (type, subtype, full) counts {sorted(cnt.items(), key=lambda x: -x[1])[:30]}")
    for r in ev:
        if AZ_ROUTES.match(str(r.get("RoadwayName"))) and (r.get("Latitude") or 0) >= AZ_NORTH:
            print("  EV " + scrub(json.dumps({k: r.get(k) for k in ("ID", "Organization", "RoadwayName", "DirectionOfTravel", "Description", "EventType",
                  "EventSubType", "IsFullClosure", "Severity", "LanesAffected", "StartDate", "PlannedEndDate", "LastUpdated", "Latitude",
                  "Longitude", "LatitudeSecondary", "LongitudeSecondary", "Recurrence")}))[:700])
    al = out.get("alerts") or []
    print(f"\n  -- {len(al)} alerts (message only)")
    for a in al[:20]:
        print(f"  AL {a.get('Id')} | high {a.get('HighImportance')} | {a.get('StartTime')}-{a.get('EndTime')} | {a.get('Regions')} | {scrub(a.get('Message'))[:240]}")
    print("\n  -- image probe from this runner (one request each)")
    for name, u in probe:
        print(f"     {name} | {u.replace(key, 'KEY')} | {img_probe(u)}")


def utah_cams():
    """2026-12-30 (Q48 step 4, OWNER D66): every UDOT camera in the keyed `cameras` list (public metadata only: no comments or
    contacts in it), one line each, for the full Utah camera page's tests and route names. One keyed call."""
    key = os.environ.get("UDOT_KEY")
    if not key:
        print("UDOT_KEY not set; skipping Utah cams")
        return
    st, body = get("https://www.udottraffic.utah.gov/api/v2/get/cameras?key=" + key + "&format=json")
    print(f"\n=== Utah camera list: HTTP {st}, {len(body)} bytes")
    if st != 200:
        return
    cams = json.loads(body)
    keys = sorted({k for c in cams for k in c})
    vkeys = sorted({k for c in cams for v in (c.get("Views") or []) for k in v})
    print(f"  {len(cams)} cameras; fields {keys}; view fields {vkeys}")
    stat = {}
    for c in cams:
        for v in c.get("Views") or []:
            stat[v.get("Status")] = stat.get(v.get("Status"), 0) + 1
    print(f"  view Status counts {stat}")
    print("  (id | Roadway | Direction | lat,lon | Location | views: id status url description)")
    for c in sorted(cams, key=lambda x: (str(x.get("Roadway")), str(x.get("Location")))):
        vs = "; ".join(f"{v.get('Id')} {v.get('Status')} {v.get('Url')} {v.get('Description')!r}" for v in (c.get("Views") or []))
        print(f"  UCAM {c.get('Id')} | {c.get('Roadway')} | {c.get('Direction')} | {c.get('Latitude')},{c.get('Longitude')} | "
              f"{c.get('Location')} | {vs}".replace(key, "KEY"))


OUT = open(sys.argv[1], "w") if len(sys.argv) > 1 else sys.stdout


def print(*a, **k):  # noqa: A001 - route all output to the discovery file
    builtins.print(*a, **k, file=OUT)


if __name__ == "__main__":
    # 2026-12-30 07Z: utah_cams only (2026-12-28 19Z: arizona; 2026-12-26 00Z: ohio_cams; 2026-12-25 22Z: ohio; the others: utah_events, utah, alaska, idaho_keyed_views, road_page_alerts, idaho_road_points, open_feeds,
    # wsdot, idaho, idaho_joins, oregon, corridors)
    for fn in (utah_cams,):
        try:
            fn()
        except Exception as e:
            print(f"!! {fn.__name__} failed: {type(e).__name__}: {e}")
