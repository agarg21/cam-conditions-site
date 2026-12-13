#!/usr/bin/env python3
"""Fetch the current camera image for every ready pass, plus official pass reports.

Writes to out/<UTC date>/<UTC time>/:
  <pass-slug>/<cam-index>.jpg   camera images (skipped if the camera is down)
  manifest.json                 what was fetched, sizes, hashes, HTTP status
  wsdot_pass_reports.json       WSDOT's official road/weather/restriction text
  idaho_winterroads.json        Idaho 511 road-condition segments (needs IDAHO511_KEY)
  odot_rw_reports.json          ODOT TripCheck road & weather reports (needs ODOT_KEY)
  odot_rw_metadata.json         ODOT code lists for those reports
  mdt_road_conditions.json      MDT (511MT) road-condition code per highway segment (public, no key)
  iowa_winter_driving.json      Iowa DOT (511ia.org) winter driving segments for the corridors' routes (public, no key; D13)
  wsdot_road_alerts.json        WSDOT road reports, incidents, construction and closures (public ArcGIS layer, no key)
  nd_roads.json, nd_alerts.json NDDOT road-condition segments and alerts (published GeoJSON, no key; D23; geometry and other routes dropped)

Standard library only, so it runs on a bare GitHub Actions runner.
"""
import hashlib
import json
import os
import sys
import time
import urllib.request
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UA = "ConditionsNow/0.1 (+https://conditionsnow.com; hello@conditionsnow.com)"
WSDOT_REPORTS_PUBLIC = (
    "https://data.wsdot.wa.gov/arcgis/rest/services/TravelInformation/"
    "TravelInfoMtPassReports/FeatureServer/0/query?where=1%3D1&outFields=*&f=json"
)
WSDOT_REPORTS_API = (
    "https://wsdot.wa.gov/Traffic/api/MountainPassConditions/"
    "MountainPassConditionsREST.svc/GetMountainPassConditionsAsJson?AccessCode={code}"
)


def wsdot_reports():
    """Official pass reports: Traveler API when we have an access code, public layer otherwise."""
    code = os.environ.get("WSDOT_ACCESS_CODE")
    if code:
        _, body, _ = fetch(WSDOT_REPORTS_API.format(code=code), timeout=30)
        return "traveler-api", json.loads(body)
    _, body, _ = fetch(WSDOT_REPORTS_PUBLIC, timeout=30)
    return "arcgis", [f["attributes"] for f in json.loads(body).get("features", [])]


IDAHO_ROADS = "https://511.idaho.gov/api/v3/get/winterroads?key={key}&format=json"
ODOT_API = "https://api.odot.state.or.us/tripcheck/{path}"


# WSDOT Travel Center alerts: "Road Report" rows ("I-90 FROM RITZVILLE TO SR 904: The road is bare and wet."), incidents,
# construction and closures, statewide (~55 rows, ~30 KB). Public layer, same terms as the camera layer (D3).
WSDOT_ALERTS = (
    "https://data.wsdot.wa.gov/arcgis/rest/services/TravelInformation/"
    "TravelInfoRoadAlerts/FeatureServer/0/query?where=1%3D1&outFields=*&outSR=4326&f=json"
)


MDT_ROADS = "https://mt.cdn.iteris-atis.com/mt3/road_conditions.json"  # what 511mt.net's map reads (D7a)


# NDDOT's published GeoJSON feeds (Web Map Services page): ETL use only (we copy them and build our own pages; browsers never
# call them), no faster than every 5 minutes (we run every ~15). Geometry is dropped: pages need only the attributes.
ND_FEEDS = {"nd_roads.json": "https://travelfiles.dot.nd.gov/geojson_nc/roads.json",
            "nd_alerts.json": "https://travelfiles.dot.nd.gov/geojson_nc/alerts.json"}
SLIM = set(ND_FEEDS)  # drop geometry; roads: corridor routes in full + statewide summary (see slim)
IOWA_GRAPHQL = "https://511ia.org/api/graphql"  # what 511ia.org's map reads (CARS); D13 consent covers road-condition wording
IOWA_QUERY = ("query MapFeatures($input: MapFeaturesArgs!) { mapFeaturesQuery(input: $input) { mapFeatures "
              "{ bbox tooltip uri ... on Event { title description priority color } } error { message type } } }")


def iowa_body():
    """One POST for every winter-driving segment in Iowa (about 600; filtered by route at build time)."""
    return json.dumps({"query": IOWA_QUERY, "variables": {"input": {
        "north": 43.6, "south": 40.3, "east": -90.1, "west": -96.7, "zoom": 8,
        "layerSlugs": ["winterDriving"], "nonClusterableUris": ["dashboard"]}}}).encode()


def public_feeds(passes):
    """Keyless official condition feeds, fetched only when a ready pass or corridor uses them."""
    feeds = {}
    if any(p.get("source") == "mdt-rwis" for p in passes):
        feeds["mdt_road_conditions.json"] = (MDT_ROADS, {})
    if any(p.get("source") == "wsdot-alerts" for p in passes):
        feeds["wsdot_road_alerts.json"] = (WSDOT_ALERTS, {})
    if any(p.get("source") == "iowa-511" for p in passes):
        feeds["iowa_winter_driving.json"] = (IOWA_GRAPHQL, {"Content-Type": "application/json"}, iowa_body())
    if any(p.get("source") == "nd-rcrs" for p in passes):
        feeds.update({k: (u, {}) for k, u in ND_FEEDS.items()})
    return feeds


def nd_calm(r):
    """NDDOT's green "Seasonal / Good" segment with nothing else said (the usual state of most of the 749 segments)."""
    return (r.get("ConditionCategory") == "Green" and "seasonal" in str(r.get("CondDesc") or "").lower()
            and not any(r.get(k) not in (None, "", "None") for k in ("CondSecDesc", "Comment", "VisiDesc", "PrecipDesc"))
            and str(r.get("TravelSpeeds") or "Normal") in ("Normal", "None"))  # reduced speeds count on the ND hub


ND_KEEP = ("HwyDesc", "PublicFrom", "PublicTo", "MPFrom", "MPTo", "SegmentName", "CondDesc", "ConditionDesc", "CondExtent",
           "CondSecDesc", "VisiDesc", "PrecipDesc", "TravelSpeeds", "Comment", "Direction", "ConditionCategory", "EditTime")
ND_TZ = ZoneInfo("America/Chicago")  # NDDOT times are Central, no offset
ND_OLD_H = 18  # same as build_site.ND_STALE_H: NDDOT updates 5 a.m. to 10 p.m. Central


def slim(fname, body, routes):
    """NDDOT GeoJSON without geometry (roads.json is ~860 KB statewide, ~620 KB without geometry). roads: every segment on
    the corridors' routes, plus, for the statewide summary on /states/north-dakota/, every other segment that is not calm
    (fields the page uses only) and a count of all segments in "cn_statewide" (ours, not NDDOT's). alerts: all routes."""
    d = json.loads(body)
    feats = d.get("features") or []
    for f in feats:
        f.pop("geometry", None)
    if fname == "nd_roads.json":
        keep = {r.replace("-", " ") for r in routes}  # "I-94" -> NDDOT's HwyDesc "I 94"
        now = datetime.now(timezone.utc)
        old, newest = 0, None
        for f in feats:
            p = f.get("properties") or {}
            try:
                t = datetime.fromisoformat(str(p.get("EditTime"))[:19]).replace(tzinfo=ND_TZ)
                old += (now - t).total_seconds() > ND_OLD_H * 3600
                if t <= now + timedelta(hours=1):  # a mistyped future edit time never counts as the newest
                    newest = max(newest, t) if newest else t
            except ValueError:
                old += 1
        d["cn_statewide"] = {"segments": len(feats), "routes": len({(f.get("properties") or {}).get("HwyDesc") for f in feats}),
                             "old": old, "old_h": ND_OLD_H,  # newest: NDDOT's latest segment edit (Central, as published)
                             "newest": newest.isoformat() if newest else None}
        out = []
        for f in feats:
            p = f.get("properties") or {}
            if p.get("HwyDesc") in keep:
                out.append(f)
            elif not nd_calm(p):
                out.append({"type": "Feature", "properties": {k: p.get(k) for k in ND_KEEP if p.get(k) not in (None, "None")}})
        d["features"] = out
    return json.dumps(d, separators=(",", ":")).encode()


def keyed_feeds():
    """Official condition feeds that need a developer key. Keys come from env and are never saved."""
    feeds = {}
    if os.environ.get("IDAHO511_KEY"):
        feeds["idaho_winterroads.json"] = (IDAHO_ROADS.format(key=os.environ["IDAHO511_KEY"]), {})
    if os.environ.get("ODOT_KEY"):
        hdr = {"Ocp-Apim-Subscription-Key": os.environ["ODOT_KEY"]}
        feeds["odot_rw_reports.json"] = (ODOT_API.format(path="RW/Reports"), hdr)
        feeds["odot_rw_metadata.json"] = (ODOT_API.format(path="RW/Metadata"), hdr)
    return feeds


LAST_MOD = {}  # url -> the image's Last-Modified time from the agency's server (Q38: age on every image)


def fetch(url, timeout=20, headers=None, data=None):
    req = urllib.request.Request(url, data=data, headers={"User-Agent": UA, **(headers or {})})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        lm = r.headers.get("Last-Modified")
        if lm:
            LAST_MOD[url] = lm
        return r.status, r.read(), r.headers.get("Content-Type", "")


def last_modified(url):
    """ISO time of the agency's Last-Modified header for this image, or None (missing or unparseable)."""
    from email.utils import parsedate_to_datetime
    try:
        t = parsedate_to_datetime(LAST_MOD.get(url) or "")
        return t.astimezone(timezone.utc).isoformat() if t and t.tzinfo else None
    except (TypeError, ValueError):
        return None


def caltrans_placeholder(body):
    """True when a Caltrans camera sends its text card instead of a photo ('Temporarily Unavailable', 'Down for
    Construction'): a valid 320x260 JPEG, white with dark-blue words above Caltrans' usual grey time bar, re-stamped
    every few minutes, so neither bytes nor hash repeat (Q38 roll 5). Checked 2026-12-10: 5 cards 0.90-0.92 white with
    4.6-5.1% navy; 0 hits on 85 live Caltrans photos and 198 storm review frames (white up to 0.88 in a whiteout, but
    never with navy at the same time). Needs Pillow; without it, no check."""
    try:
        import io
        from PIL import Image
        im = Image.open(io.BytesIO(body))
        if im.size != (320, 260):
            return False
        px = list(im.convert("RGB").crop((0, 0, 320, 225)).reduce(2).getdata())
    except Exception:  # noqa: BLE001 (no Pillow, odd file): keep the image, as before
        return False
    white = sum(r > 235 and g > 235 and b > 235 for r, g, b in px) / len(px)
    navy = sum(b > 90 and r < 70 and g < 70 for r, g, b in px) / len(px)
    return white >= 0.85 and 0.01 <= navy <= 0.2


def image_problem(body, url=""):
    """Why this body is not a complete camera photo (None if it is). DOTs sometimes send an HTML/placeholder body
    or a cut-off file with an image Content-Type; the 2026-11-28 label job hit one (Blewett 00:02Z)."""
    if len(body) <= 2000:
        return "too_small"
    if not body.startswith(b"\xff\xd8\xff"):
        return "not_jpeg"
    if b"\xff\xd9" not in body[-64:]:  # end-of-image marker; a few cameras pad a few bytes after it
        return "truncated"
    if "cwwp2.dot.ca.gov" in url and caltrans_placeholder(body):
        return "placeholder"
    return None


def main():
    now = datetime.now(timezone.utc)
    out = os.path.join(ROOT, "out", now.strftime("%Y-%m-%d"), now.strftime("%H%M"))
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(ROOT, "config", "passes.json")) as f:
        passes = json.load(f)["ready"]
    corridors = os.path.join(ROOT, "config", "corridors.json")  # road corridors (Iowa I-80/I-35); same camera loop
    if os.path.exists(corridors):
        with open(corridors) as f:
            passes = passes + json.load(f)["ready"]

    manifest = {"fetched_at": now.isoformat(), "cams": []}
    for p in passes:
        os.makedirs(os.path.join(out, p["slug"]), exist_ok=True)
        for i, cam in enumerate(p["cams"]):
            rec = {"pass": p["slug"], "cam": i, "title": cam["title"], "url": cam["image"]}
            try:
                status, body, ctype = fetch(cam["image"])
                rec.update(status=status, bytes=len(body), sha1=hashlib.sha1(body).hexdigest())
                problem = image_problem(body, cam["image"]) if status == 200 and ctype.startswith("image") else "not_image"
                if problem is None:
                    with open(os.path.join(out, p["slug"], f"{i}.jpg"), "wb") as f:
                        f.write(body)
                    rec["saved"] = True
                    if last_modified(cam["image"]):
                        rec["lm"] = last_modified(cam["image"])
                else:
                    rec.update(saved=False, problem=problem)
            except Exception as e:  # camera offline, timeout, DNS
                rec.update(saved=False, error=str(e)[:200])
            manifest["cams"].append(rec)
            time.sleep(0.5)  # be polite to DOT servers

    try:
        source, rows = wsdot_reports()
        manifest["wsdot_reports_source"] = source
        with open(os.path.join(out, "wsdot_pass_reports.json"), "w") as f:
            json.dump(rows, f, indent=1)
    except Exception as e:
        manifest["wsdot_reports_error"] = str(e)[:200]

    manifest["feeds"] = {}
    for fname, (url, hdr, *data) in {**public_feeds(passes), **keyed_feeds()}.items():
        try:
            status, body, _ = fetch(url, timeout=40, headers=hdr, data=data[0] if data else None)
            json.loads(body)  # only keep valid JSON
            if fname in SLIM:
                body = slim(fname, body, {p["route"] for p in passes if p.get("source") == "nd-rcrs"})
            with open(os.path.join(out, fname), "wb") as f:
                f.write(body)
            manifest["feeds"][fname] = {"status": status, "bytes": len(body)}
        except Exception as e:  # keep going; the page falls back to "no current report"
            manifest["feeds"][fname] = {"error": type(e).__name__}

    with open(os.path.join(out, "manifest.json"), "w") as f:
        json.dump(manifest, f, indent=1)
    ok = sum(c.get("saved", False) for c in manifest["cams"])
    print(f"saved {ok}/{len(manifest['cams'])} images to {out}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
