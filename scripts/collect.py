#!/usr/bin/env python3
"""Fetch the current camera image for every ready pass, plus official pass reports.

Writes to out/<UTC date>/<UTC time>/:
  <pass-slug>/<cam-index>.jpg   camera images (skipped if the camera is down)
  manifest.json                 what was fetched, sizes, hashes, HTTP status
  wsdot_pass_reports.json       WSDOT's official road/weather/restriction text
  idaho_winterroads.json        Idaho 511 road-condition segments (needs IDAHO511_KEY)
  idaho_events.json             Idaho 511 events: crashes, closures, road work (needs IDAHO511_KEY; slimmed by id_events.slim: no crew comments)
  odot_rw_reports.json          ODOT TripCheck road & weather reports (needs ODOT_KEY)
  odot_rw_metadata.json         ODOT code lists for those reports
  odot_incidents.json           ODOT TripCheck incidents: crashes, closures, road work (needs ODOT_KEY; slimmed by or_incidents.slim)
  udot_roadconditions.json      UDOT road-condition segments, polylines dropped (needs UDOT_KEY)
  udot_mountainpasses.json      UDOT mountain passes with their road-weather (RWIS) sensor reading (needs UDOT_KEY)
  udot_events.json              UDOT events: crashes, closures, road work (needs UDOT_KEY; slimmed by ut_events.slim: no comments, contacts, phones)
  ohgo_wx.json, ohgo_incidents.json  ODOT OHGO road-weather sensor sites and incidents, Ohio (needs OHGO_KEY; slimmed by oh_ohgo.slim)
  mdt_road_conditions.json      MDT (511MT) road-condition code per highway segment (public, no key)
  iowa_winter_driving.json      Iowa DOT (511ia.org) winter driving segments for the corridors' routes (public, no key; D13)
  mn_winter_driving.json        MnDOT (511mn.org) winter driving segments statewide (public, no key; OWNER D46)
  ia_events.json                Iowa DOT 511 events statewide, Iowa DOT open data (data.iowadot.gov, CC BY 4.0; OWNER D48; ia_events.slim_points)
  ia_event_extents.json         their interstate extents, two ends each (ia_events.slim_extents)
  midwest_roads.json            state road conditions (KS) from Iowa DOT's Midwest winter road conditions (CC BY 4.0; OWNER D51; midwest.slim)
  midwest_{wi,sd,ne}.json       the same for Wisconsin, South Dakota, Nebraska (OWNER D52), one GET each (midwest.STATES)
  midwest_il.json, midwest_il_layer.json  Illinois from IDOT's own public ArcGIS layer and its last-edit time (OWNER D53)
  midwest_mo.json, midwest_mo_closed.json  Missouri from MoDOT's own map service: line conditions + closures (OWNER D54)
  mn_events.json                MnDOT (511mn.org) closures and crashes statewide (same endpoint; slimmed by mn_events.slim)
  wsdot_road_alerts.json        WSDOT road reports, incidents, construction and closures (public ArcGIS layer, no key)
  nd_roads.json, nd_alerts.json NDDOT road-condition segments and alerts (published GeoJSON, no key; D23; geometry and other routes dropped)

Standard library only, so it runs on a bare GitHub Actions runner.
"""
import hashlib
import json
import os
import signal
import sys
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from urllib.parse import urlparse
from zoneinfo import ZoneInfo

import id_events
import ia_events
import midwest
import mn_events
import oh_ohgo
import az511
import or_incidents
import ut_events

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
IDAHO_EVENTS = "https://511.idaho.gov/api/v2/get/event?key={key}&format=json"
ODOT_API = "https://api.odot.state.or.us/tripcheck/{path}"
# UDOT Traffic (OWNER D54): 10 calls per 60 s allowed; we make 2 per collect. Terms are a disclaimer only (shown on Utah pages).
UDOT_API = "https://www.udottraffic.utah.gov/api/v2/get/{ep}?key={key}&format=json"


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
SLIM = {*ND_FEEDS, "udot_roadconditions.json", "udot_events.json", "odot_incidents.json", "idaho_events.json", "mn_events.json", "ia_events.json", "ia_event_extents.json", *midwest.FILES, *midwest.META_FILES, *midwest.CLOSURE_FILES, *oh_ohgo.FILES, *az511.FILES}  # drop geometry; roads: corridor routes in full + statewide summary (see slim)
IOWA_GRAPHQL = "https://511ia.org/api/graphql"  # what 511ia.org's map reads (CARS); D13 consent covers road-condition wording
IOWA_QUERY = ("query MapFeatures($input: MapFeaturesArgs!) { mapFeaturesQuery(input: $input) { mapFeatures "
              "{ bbox tooltip uri ... on Event { title description priority color } } error { message type } } }")


def iowa_body():
    """One POST for every winter-driving segment in Iowa (about 600; filtered by route at build time)."""
    return json.dumps({"query": IOWA_QUERY, "variables": {"input": {
        "north": 43.6, "south": 40.3, "east": -90.1, "west": -96.7, "zoom": 8,
        "layerSlugs": ["winterDriving"], "nonClusterableUris": ["dashboard"]}}}).encode()


MN_GRAPHQL = "https://classic.511mn.org/api/graphql"  # what classic.511mn.org's map reads (same CARS platform as Iowa; OWNER D46)


def mn_body():
    """One POST for every MnDOT winter-driving segment in Minnesota (about 430, ~200 KB; filtered by route at build time)."""
    return json.dumps({"query": IOWA_QUERY, "variables": {"input": {
        "north": 49.4, "south": 43.4, "east": -89.4, "west": -97.3, "zoom": 8,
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
        feeds["ia_events.json"] = (ia_events.POINTS_URL, {})  # OWNER D48: Iowa DOT open data (CC BY 4.0), not 511ia.org's map
        feeds["ia_event_extents.json"] = (ia_events.EXTENTS_URL, {})
    if any(p.get("source") == "mn-511" for p in passes):
        feeds["mn_winter_driving.json"] = (MN_GRAPHQL, {"Content-Type": "application/json"}, mn_body())
        feeds["mn_events.json"] = (mn_events.URL, {"Content-Type": "application/json"}, mn_events.body())
    # OWNER D51/D52: state hubs from Iowa DOT's Midwest winter road conditions (CC BY 4.0), one GET per state in midwest.STATES
    feeds.update({cfg["file"]: (midwest.url(st), {}) for st, cfg in midwest.STATES.items()})
    feeds.update({f: (midwest.STATES[st]["meta_url"], {}) for f, st in midwest.META_FILES.items()})  # D53: IDOT's layer time
    feeds.update({f: (midwest.STATES[st]["closures_url"], {}) for f, st in midwest.CLOSURE_FILES.items()})  # D54: MoDOT closures
    if any(p.get("source") == "nd-rcrs" for p in passes):
        feeds.update({k: (u, {}) for k, u in ND_FEEDS.items()})
    return feeds


def nd_calm(r):
    """NDDOT's green "Seasonal / Good" segment with nothing else said (the usual state of most of the 749 segments)."""
    return (r.get("ConditionCategory") == "Green" and "seasonal" in str(r.get("CondDesc") or "").lower()
            and not any(r.get(k) not in (None, "", "None") for k in ("CondSecDesc", "Comment", "VisiDesc", "PrecipDesc"))
            and str(r.get("TravelSpeeds") or "Normal") in ("Normal", "None"))  # reduced speeds count on the ND hub


ND_KEEP = ("HwyDesc", "PublicFrom", "PublicTo", "MPFrom", "MPTo", "SegmentName", "CondDesc", "ConditionDesc", "CondExtent",
           "CondSecDesc", "VisiDesc", "PrecipDesc", "TravelSpeeds", "Comment", "Direction", "BidirectionalPair", "ConditionCategory",
           "EditTime")
ND_TZ = ZoneInfo("America/Chicago")  # NDDOT times are Central, no offset
ND_OLD_H = 18  # same as build_site.ND_STALE_H: NDDOT updates 5 a.m. to 10 p.m. Central


def slim(fname, body, routes):
    """NDDOT GeoJSON without geometry (roads.json is ~860 KB statewide, ~620 KB without geometry). roads: every segment on
    the corridors' routes, plus, for the statewide summary on /states/north-dakota/, every other segment that is not calm
    (fields the page uses only) and a count of all segments in "cn_statewide" (ours, not NDDOT's). alerts: all routes."""
    d = json.loads(body)
    if fname == "udot_roadconditions.json":  # ~460 KB statewide, ~40 KB without the polylines (pages pick segments by Id)
        return json.dumps([{k: v for k, v in r.items() if k != "EncodedPolyline"} for r in d], separators=(",", ":")).encode()
    if fname == "odot_incidents.json":
        return json.dumps(or_incidents.slim(d), separators=(",", ":")).encode()
    if fname == "idaho_events.json":
        return json.dumps(id_events.slim(d), separators=(",", ":")).encode()
    if fname == "udot_events.json":  # Descriptions can end with a project contact's name, phone and email: never kept
        return json.dumps(ut_events.slim(d), separators=(",", ":")).encode()
    if fname == "mn_events.json":
        return json.dumps(mn_events.slim(d), separators=(",", ":")).encode()
    if fname == "ia_events.json":
        return json.dumps(ia_events.slim_points(d), separators=(",", ":")).encode()
    if fname == "ia_event_extents.json":
        return json.dumps(ia_events.slim_extents(d), separators=(",", ":")).encode()
    if fname in midwest.FILES:
        return json.dumps(midwest.slim(d), separators=(",", ":")).encode()
    if fname in oh_ohgo.FILES:  # OWNER D54 Ohio: no links, no missing-value codes, no private sentences
        return json.dumps(oh_ohgo.slim(fname, d), separators=(",", ":")).encode()
    if fname in az511.FILES:  # OWNER D62a Arizona: our routes only, no detour/detail text, no private sentences
        return json.dumps(az511.slim(fname, d), separators=(",", ":")).encode()
    if fname in midwest.META_FILES:
        return json.dumps(midwest.slim_meta(d), separators=(",", ":")).encode()
    if fname in midwest.CLOSURE_FILES:  # D54 Missouri: no staff ids, no private sentences
        return json.dumps(midwest.slim_closures(d), separators=(",", ":")).encode()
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
        feeds["idaho_events.json"] = (IDAHO_EVENTS.format(key=os.environ["IDAHO511_KEY"]), {})
    if os.environ.get("UDOT_KEY"):
        for ep in ("roadconditions", "mountainpasses", "event"):  # 3 keyed calls per collect (UDOT allows 10 per 60 s)
            feeds[f"udot_{ep}s.json" if ep == "event" else f"udot_{ep}.json"] = (UDOT_API.format(ep=ep, key=os.environ["UDOT_KEY"]), {})
    if os.environ.get("OHGO_KEY"):  # ODOT Ohio (OWNER D54): 2 keyed calls per collect, key in the Authorization header
        feeds.update(oh_ohgo.feeds(os.environ["OHGO_KEY"]))
    if os.environ.get("AZ511_KEY"):  # ADOT az511 (OWNER D62a): 3 keyed calls per collect (az511 allows 10 per 60 s)
        feeds.update(az511.feeds(os.environ["AZ511_KEY"]))
    if os.environ.get("ODOT_KEY"):
        hdr = {"Ocp-Apim-Subscription-Key": os.environ["ODOT_KEY"]}
        feeds["odot_rw_reports.json"] = (ODOT_API.format(path="RW/Reports"), hdr)
        feeds["odot_rw_metadata.json"] = (ODOT_API.format(path="RW/Metadata"), hdr)
        feeds["odot_incidents.json"] = (ODOT_API.format(path="Incidents"), hdr)
    return feeds


LAST_MOD = {}  # url -> the image's Last-Modified time from the agency's server (Q38: age on every image)


class Deadline:
    """Hard limit on one request. urlopen's timeout restarts with every packet, so a server that trickles bytes can hold a
    request for ever; this raises TimeoutError after `seconds` whatever the server does (main thread only, else no-op)."""
    def __init__(self, seconds):
        self.seconds = seconds
        self.on = hasattr(signal, "SIGALRM") and threading.current_thread() is threading.main_thread()

    def _stop(self, *_):
        raise TimeoutError(f"no full answer in {self.seconds} s")

    def __enter__(self):
        if self.on:
            self.old = signal.signal(signal.SIGALRM, self._stop)
            signal.setitimer(signal.ITIMER_REAL, self.seconds)

    def __exit__(self, *_):
        if self.on:
            signal.setitimer(signal.ITIMER_REAL, 0)
            signal.signal(signal.SIGALRM, self.old)


def fetch(url, timeout=20, headers=None, data=None):
    req = urllib.request.Request(url, data=data, headers={"User-Agent": UA, **(headers or {})})
    with Deadline(timeout + 10), urllib.request.urlopen(req, timeout=timeout) as r:
        lm = r.headers.get("Last-Modified")
        if lm:
            LAST_MOD[url] = lm
        return r.status, r.read(), r.headers.get("Content-Type", "")


# One agency's silent server must not stop every page. 387 cameras are fetched one at a time, so ~80 Caltrans timeouts would pass
# the job's 18 minutes and nothing would deploy (2026-12-16 05:07Z: this step hung until the job was killed). Normal: ~1-2 min.
HOST_MISSES = 3      # this many requests in a row without an answer: leave that server alone until the others are done
HOST_SECONDS = 180   # most time spent waiting on one server per run (normal: under 40 s)
CAMS_SECONDS = 480   # most time for all cameras
FEEDS_AGAIN_S = 60   # a report feed that gave no answer is asked for once more if the feeds have taken less than this
HOST_GAP = 0.5       # seconds between two requests to the same server (be polite to DOT servers)
# Q34/D37 (2026-12-24): Idaho 511's CloudFront refuses (HTTP 403) every image request from GitHub's runners in most runs, and
# ITD's 511 team asked us to poll less. Their keyed cameras API gives only these same /map/Cctv/{Id} image URLs (discovery
# 9d6878c: 940 views, all one shape). After this many 403s in a row from one of these servers, its other cameras are not asked
# this run; they keep the 403 (pages: 'refusing our requests', D37b copies as before). A run where Idaho serves is unchanged.
REFUSED_STOP = 3
REFUSED_HOSTS = ("511.idaho.gov", "az511.com")  # az511 (D62): same 511 platform, same CloudFront refusal


class Hosts:
    """Per-server wait time and misses in a row, so a server that stops answering is left alone (kind to it, too)."""
    def __init__(self, clock=time.monotonic):
        self.clock, self.t0, self.s = clock, clock(), {}

    def of(self, url):
        return self.s.setdefault(urlparse(url).netloc, {"n": 0, "sec": 0.0, "row": 0, "max_row": HOST_MISSES, "miss": 0, "skip": 0,
                                                            "r403": 0})

    def blocked(self, url):
        """Why not to ask this server now, or None."""
        h = self.of(url)
        if self.clock() - self.t0 > CAMS_SECONDS:
            return "camera time for this run used up"
        if h["row"] >= h["max_row"]:
            return "server not answering"
        if h["sec"] > HOST_SECONDS:
            return "server too slow"
        return None

    def refusing(self, url):
        """True when this server refused (403) the last REFUSED_STOP images in a row this run (REFUSED_HOSTS only)."""
        return urlparse(url).netloc in REFUSED_HOSTS and self.of(url)["r403"] >= REFUSED_STOP

    def note(self, url, seconds, answered, code=None):
        h = self.of(url)
        h["r403"] = h["r403"] + 1 if code == 403 else 0
        h["n"] += 1
        h["sec"] += seconds
        h["row"] = 0 if answered else h["row"] + 1
        h["miss"] += not answered

    def second_chance(self):
        """After every other server is done: ask a silent one again, and stop at its first miss."""
        for h in self.s.values():
            if h["row"] >= h["max_row"]:
                h["row"], h["max_row"] = 0, 1

    def report(self):
        for host, h in sorted(self.s.items(), key=lambda x: -x[1]["sec"]):
            print(f"  {host}: {h['n']} asked, {h['sec']:.0f} s, {h['miss']} without an answer, {h['skip']} not asked")


def last_modified(url):
    """ISO time of the agency's Last-Modified header for this image, or None (missing or unparseable)."""
    from email.utils import parsedate_to_datetime
    try:
        t = parsedate_to_datetime(LAST_MOD.get(url) or "")
        return t.astimezone(timezone.utc).isoformat() if t and t.tzinfo else None
    except (TypeError, ValueError):
        return None


# Servers whose Last-Modified is the photo's own time: it matches the time printed on the image to within a few minutes (read
# on all 387 images 2026-12-16). Idaho 511 stamps every answer with the moment we ask, Iowa DOT re-stamps its files: Monida
# Pass sent its 4:42 AM photo all morning as brand new. Those two get no "lm"; same_since (keep.py seen) covers them.
# MnDOT's images on public.carsprogram.org (2026-12-22, 37 images): Last-Modified within 0-6 minutes after the time printed on them.
# ODOT Ohio (itscameras.dot.state.oh.us, 2026-12-26, 3 images): within 1-2 s of the printed time (23:19:52 EST = 04:19:53Z); a
# dead camera keeps its old Last-Modified (CMH081: Nov 6, 8 KB), so it is greyed, never shown as new.
TIMED_HOSTS = ("cwwp2.dot.ca.gov", "tripcheck.com", "images.wsdot.wa.gov", "mt.cdn.iteris-atis.com", "www.dot.nd.gov",
               "public.carsprogram.org", "itscameras.dot.state.oh.us")
RESTAMP = timedelta(minutes=10)  # an image time this much later than our first copy of the same photo is a new stamp, not a new photo
OLD_IMG_MIN = 30  # an image older than this is greyed, marked "Old image" and never read (pages, read_cams)
IDAHO_BAR = 0.09  # Idaho 511 adds a black bar with its own clock (9% of the height, under the photo): not part of the photo


def photo_hash(body, url):
    """What stays the same while a camera sends the same photo: the file's hash, or for Idaho 511 (which may redraw its
    clock bar under an unchanged photo) the hash of the pixels above that bar, which include the camera's own clock."""
    if "511.idaho.gov" in url:
        try:
            import io
            from PIL import Image
            im = Image.open(io.BytesIO(body)).convert("RGB")
            w, h = im.size
            return "px:" + hashlib.sha1(im.crop((0, 0, w, h - int(h * IDAHO_BAR))).tobytes()).hexdigest()
        except Exception:  # noqa: BLE001 (no Pillow, odd file): the file's own hash still catches an identical answer
            pass
    return hashlib.sha1(body).hexdigest()


def image_time(c):
    """Latest time this manifest image can have been taken, as (time, exact): the agency's own image time, or earlier when
    we already had the same photo then ("since", from keep.py seen). (None, False) when neither is known."""
    t = {}
    for k in ("lm", "since"):
        try:
            t[k] = datetime.fromisoformat(c[k])
        except (KeyError, TypeError, ValueError):
            pass
    if "lm" in t and ("since" not in t or t["lm"] - t["since"] < RESTAMP):
        return t["lm"], True
    return t.get("since"), False


def old_image(c, now):
    """True when the image is known to be more than OLD_IMG_MIN old at `now`."""
    t, _ = image_time(c)
    return bool(t) and now - t > timedelta(minutes=OLD_IMG_MIN + 1)  # the pages count whole minutes


def pixels(im):
    """An RGB image's pixels as a list of (r, g, b) tuples (callers convert to RGB first). Pillow 12.1 deprecated Image.getdata() (removed in Pillow 14, 2027-10-15) for
    get_flattened_data(); the workflows install Pillow unpinned, and the placeholder checks below swallow any error, so a
    removed getdata() would have silently turned all three card checks off. Older Pillow has only getdata()."""
    flat = getattr(im, "get_flattened_data", None)
    return list(flat() if flat else im.getdata())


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
        px = pixels(im.convert("RGB").crop((0, 0, 320, 225)).reduce(2))
    except Exception:  # noqa: BLE001 (no Pillow, odd file): keep the image, as before
        return False
    white = sum(r > 235 and g > 235 and b > 235 for r, g, b in px) / len(px)
    navy = sum(b > 90 and r < 70 and g < 70 for r, g, b in px) / len(px)
    return white >= 0.85 and 0.01 <= navy <= 0.2


def odot_placeholder(body):
    """True when ODOT TripCheck sends its text card ('This image is currently unavailable.') instead of a photo: the usual
    328-px-wide frame with a pure white panel and black words. ODOT re-stamps the file every ~10 min (new Last-Modified)
    while the printed 'Updated:' time stays at the last real photo, so the page called a dead camera minutes old (Ochoco
    Summit and Cape Horn S, 2026-12-16). A photo, even a whiteout, has mid-greys; the card has almost none. Needs Pillow."""
    try:
        import io
        from PIL import Image
        im = Image.open(io.BytesIO(body))
        if im.size[0] != 328 or not 280 <= im.size[1] <= 380:
            return False
        px = pixels(im.convert("RGB").crop((8, 60, 320, 260)))
    except Exception:  # noqa: BLE001 (no Pillow, odd file): keep the image, as before
        return False
    white = sum(min(p) >= 245 for p in px) / len(px)
    black = sum(max(p) <= 60 for p in px) / len(px)
    return white >= 0.88 and 0.01 <= black <= 0.1 and white + black >= 0.95


def wsdot_placeholder(body):
    """True when WSDOT sends its 'This image is currently unavailable. We apologize ...' card instead of a photo: white, with a
    steel-blue panel and a navy crossed-out camera. WSDOT prints the camera's name on it and a new time every 15 minutes, so
    20 of our 57 WSDOT cameras (17 of 21 at Snoqualmie) stood on the pages as pictures minutes old (2026-12-21). It comes as
    320x239, 320x284 and 335x249, so the colours are counted at one width. Checked 2026-12-21: 20 cards 38-47% white, 16-22%
    panel blue, 6-9% navy; no other of 382 live pictures of all agencies and 198 review frames has two of the three. Needs Pillow."""
    try:
        import io
        from PIL import Image
        im = Image.open(io.BytesIO(body)).convert("RGB")
        px = pixels(im.resize((160, max(115, round(160 * im.size[1] / im.size[0]))), Image.BILINEAR).crop((0, 0, 160, 115)))
    except Exception:  # noqa: BLE001 (no Pillow, odd file): keep the image, as before
        return False
    white = sum(min(p) >= 240 for p in px) / len(px)
    panel = sum(abs(r - 62) <= 20 and abs(g - 102) <= 20 and abs(b - 146) <= 22 for r, g, b in px) / len(px)
    navy = sum(r <= 35 and 25 <= g <= 80 and 75 <= b <= 135 for r, g, b in px) / len(px)
    return white >= 0.3 and panel >= 0.12 and navy >= 0.04


def card_file(path, url):
    """True when a saved image file is an agency's 'unavailable' card (runs archived before we detected it)."""
    try:
        with open(path, "rb") as f:
            return image_problem(f.read(), url) == "placeholder"
    except OSError:
        return False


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
    if "tripcheck.com" in url and odot_placeholder(body):
        return "placeholder"
    if "wsdot.wa.gov" in url and wsdot_placeholder(body):
        return "placeholder"
    return None


def camera(rec, out, hosts):
    """Fetch one camera into out/ and fill its manifest record. False when its server was left alone (see Hosts); None when
    its server refused the ones before it (REFUSED_STOP: not asked, keeps the 403)."""
    url = rec["url"]
    why = hosts.blocked(url)
    if why:
        rec.update(saved=False, no_answer=True, error=f"not asked: {why}")
        return False
    for k in ("no_answer", "error"):
        rec.pop(k, None)
    if hosts.refusing(url):
        rec.update(saved=False, error=f"HTTP Error 403: Forbidden (not asked this run: {REFUSED_STOP} refused in a row)")
        hosts.of(url)["skip"] += 1
        return None  # settled for this run: not asked, and not asked again in the second round
    t0, answered, code = time.monotonic(), True, None
    try:
        status, body, ctype = fetch(url)
        rec.update(status=status, bytes=len(body), sha1=hashlib.sha1(body).hexdigest())
        problem = image_problem(body, url) if status == 200 and ctype.startswith("image") else "not_image"
        if problem is None:
            with open(os.path.join(out, rec["pass"], f'{rec["cam"]}.jpg'), "wb") as f:
                f.write(body)
            rec.update(saved=True, photo=photo_hash(body, url), got=datetime.now(timezone.utc).isoformat(timespec="seconds"))
            if any(h in url for h in TIMED_HOSTS) and last_modified(url):
                rec["lm"] = last_modified(url)
        else:
            rec.update(saved=False, problem=problem)
    except Exception as e:  # camera offline, timeout, DNS
        answered = isinstance(e, urllib.error.HTTPError)  # an HTTP error (403, 404, 503) is an answer
        code = e.code if answered else None
        rec.update(saved=False, error=str(e)[:200])
        if not answered:
            rec["no_answer"] = True
    hosts.note(url, time.monotonic() - t0, answered, code)
    return True


def in_turn(recs, ask, gap=HOST_GAP, clock=time.monotonic, sleep=time.sleep):
    """Ask for every camera, one request at a time, taking turns between servers: each server still gets its cameras in
    order with at least `gap` seconds between our requests, but we no longer stand still for one agency's pause while the
    six others are free (that was 3.2 of this step's 4.5 minutes). The server with the most cameras left goes first.
    ask(rec) returns False when it did not contact the server (no pause needed; returned to ask again later), None when it did
    not contact it and the record is settled (no pause, not returned). Returns the False records."""
    todo, ready, not_asked = {}, {}, []
    for rec in recs:
        todo.setdefault(urlparse(rec["url"]).netloc, []).append(rec)
    for q in todo.values():
        q.reverse()  # pop() from the end = original order
    while todo:
        now = clock()
        free = [h for h in todo if ready.get(h, now) <= now]
        if not free:
            sleep(min(ready[h] for h in todo) - now)
            continue
        host = max(free, key=lambda h: len(todo[h]))
        rec = todo[host].pop()
        if not todo[host]:
            del todo[host]
        asked = ask(rec)
        if asked:
            ready[host] = clock() + gap
        elif asked is False:
            not_asked.append(rec)
    return not_asked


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
    hosts = Hosts()
    for p in passes:
        os.makedirs(os.path.join(out, p["slug"]), exist_ok=True)
        for i, cam in enumerate(p["cams"]):
            manifest["cams"].append({"pass": p["slug"], "cam": i, "title": cam["title"], "url": cam["image"]})
    later = in_turn(manifest["cams"], lambda rec: camera(rec, out, hosts))
    if later:
        print(f"{len(later)} cameras not asked in the first round; asking again", flush=True)
        hosts.second_chance()
        for rec in in_turn(later, lambda rec: camera(rec, out, hosts)):
            hosts.of(rec["url"])["skip"] += 1
    hosts.report()
    print("cameras done", flush=True)

    def wsdot():
        manifest.pop("wsdot_reports_error", None)
        try:
            source, rows = wsdot_reports()
            manifest["wsdot_reports_source"] = source
            with open(os.path.join(out, "wsdot_pass_reports.json"), "w") as f:
                json.dump(rows, f, indent=1)
        except Exception as e:
            manifest["wsdot_reports_error"] = str(e)[:200]
            return refused(e)
        return True

    def feed(fname, url, hdr, *data):
        try:
            status, body, _ = fetch(url, timeout=40, headers=hdr, data=data[0] if data else None)
            json.loads(body)  # only keep valid JSON
            if fname in SLIM:
                body = slim(fname, body, {p["route"] for p in passes if p.get("source") == "nd-rcrs"})
            with open(os.path.join(out, fname), "wb") as f:
                f.write(body)
            manifest["feeds"][fname] = {"status": status, "bytes": len(body)}
        except Exception as e:  # keep going; the build uses our copy of the last answer (reports.py) and says so
            manifest["feeds"][fname] = {"error": type(e).__name__}
            return refused(e)
        return True

    def refused(e):
        """An answer we must accept (403, 404, 429...) is not asked for again; silence, a reset or a server error is."""
        return isinstance(e, urllib.error.HTTPError) and e.code < 500

    manifest["feeds"], t0 = {}, time.monotonic()
    asks = [wsdot] + [lambda k=k, v=v: feed(k, *v) for k, v in {**public_feeds(passes), **keyed_feeds()}.items()]
    failed = [ask for ask in asks if not ask()]
    if failed and time.monotonic() - t0 < FEEDS_AGAIN_S:
        time.sleep(3)
        print(f"{len(failed)} report feeds asked again; still missing: {sum(not ask() for ask in failed)}")

    with open(os.path.join(out, "manifest.json"), "w") as f:
        json.dump(manifest, f, indent=1)
    ok = sum(c.get("saved", False) for c in manifest["cams"])
    print(f"saved {ok}/{len(manifest['cams'])} images to {out}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
