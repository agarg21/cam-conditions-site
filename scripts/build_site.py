#!/usr/bin/env python3
"""Build the static site from the latest collector run.

Reads config/passes.json and the newest out/<date>/<time>/ folder, adds official
DOT status (WSDOT pass reports, Caltrans chain controls, Idaho 511 road conditions,
ODOT TripCheck road & weather reports) and an NWS forecast, and writes _site/ for
GitHub Pages. Camera images are served from our own copies (ODOT requires mirroring).
"""
import glob
import html
import json
from urllib.parse import quote
import math
import os
import re
from decimal import Decimal, ROUND_DOWN
import shutil
import sys
import time
from datetime import datetime, timedelta, timezone
from collections import Counter
from zoneinfo import ZoneInfo

import ca_cams
import ca_roads
import camalias
import closures
import id_events
import lastmod
import ia_events
import midwest
import mn_events
import oh_ohgo
import oh_cams
import wa_cams
import ut_cams
import pilots
import reports_page  # Q47: /reports/ only with CN_REPORTS=1
import az511
import or_incidents
import ut_events
import indexnow  # Q51: the key file only; pings go out after the deploy (collect.yml)
import wa_alerts
import history as hist
import keep
import nws as weather
import read_cams
import reports
import signs
from collect import OLD_IMG_MIN, card_file, image_time, old_image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = os.path.join(ROOT, "_site")
BASE = "https://conditionsnow.com"
UA = "ConditionsNow/0.1 (+https://conditionsnow.com; hello@conditionsnow.com)"
TZ = ZoneInfo("America/Los_Angeles")
HUB_PHRASE = {"WA": "pass report"}  # state hub wording by search demand (Q37 (4)); default "pass conditions"
STATE_NAMES = {"WA": "Washington", "OR": "Oregon", "CA": "California", "ID": "Idaho", "MT": "Montana", "WY": "Wyoming", "UT": "Utah",
               "IA": "Iowa", "ND": "North Dakota", "MN": "Minnesota", "KS": "Kansas",
               "WI": "Wisconsin", "SD": "South Dakota", "NE": "Nebraska", "IL": "Illinois", "MO": "Missouri", "OH": "Ohio",
               "AZ": "Arizona"}  # AZ: road pages only, no hub (OWNER D62a)
STATE_ORDER = list(STATE_NAMES)
NO_HUB = {"AZ"}  # states with road pages and no /states/ hub of ours
DOT_NAMES = {"WA": ("WSDOT", "https://wsdot.com/travel/real-time/mountainpasses"),
             "CA": ("Caltrans QuickMap", "https://quickmap.dot.ca.gov/"),
             "OR": ("ODOT TripCheck", "https://www.tripcheck.com/"),
             "ID": ("Idaho 511", "https://511.idaho.gov/"),
             "MT": ("MDT", "https://www.511mt.net/"),
             "WY": ("WYDOT", "https://www.wyoroad.info/"),
             "UT": ("UDOT", "https://www.udottraffic.utah.gov/"),
             "IA": ("Iowa DOT", "https://511ia.org"),
             "ND": ("NDDOT", "https://travel.dot.nd.gov/"),
             "MN": ("MnDOT", "https://511mn.org/"),
             "KS": ("KDOT", "https://www.kandrive.gov/"),
             "WI": ("WisDOT", "https://511wi.gov/"), "SD": ("SDDOT", "https://www.sd511.org/"),
             "NE": ("NDOT", "https://511.nebraska.gov/"),
             "IL": ("IDOT", "https://www.gettingaroundillinois.com/"),
             "MO": ("MoDOT", "https://traveler.modot.org/map/"),
             "OH": ("ODOT (OHGO)", "https://www.ohgo.com/"),
             "AZ": ("ADOT (AZ511)", "https://az511.com/")}  # D13: credit "Iowa DOT", direct link to 511ia.org, no redirects
# Credit lines in an agency's own words, where its terms name them (WSDOT "Use of travel information" policy, 2026-12-09:
# third parties credit "Camera image provided by WSDOT" or "Data provided by WSDOT"; docs/research/ads-terms-2026-12-28.md).
OWN_CREDIT = {"WSDOT": ("Camera image provided by WSDOT", "Data provided by WSDOT")}


def cam_credit(credit: str, copied: bool = False) -> str:
    """The camera credit sentence under a grid: the agency's own words where it names them ('Camera image provided by WSDOT.'),
    else 'Camera images from <agency>.'; copied adds how often we copy them. Escaped."""
    if credit in OWN_CREDIT:
        return f"{e(OWN_CREDIT[credit][0])}.{' We copy each camera about every 15 minutes.' if copied else ''}"
    return f"Camera images from {e(credit)}{', copied about every 15 minutes' if copied else ''}."


def road_cam_credit(cams: str, link: str, site: str) -> str:
    """Start of a road page's camera note, up to its order words: 'Camera image provided by WSDOT (wsdot.com). In road order, '."""
    if cams in OWN_CREDIT:
        return f'{e(OWN_CREDIT[cams][0])} (<a href="{link}">{site}</a>). In road order, '
    return f'Camera images from {cams} (<a href="{link}">{site}</a>), '


def data_credit(dot: str) -> str:
    """' Data provided by WSDOT.' after the agency's report, where its terms name the words; else ''."""
    return f" {e(OWN_CREDIT[dot][1])}." if dot in OWN_CREDIT else ""


# Who publishes the camera images, for the credit line under each camera grid.
CAM_CREDIT = {"wsdot-arcgis": "WSDOT", "caltrans-cwwp2-d2": "Caltrans", "caltrans-cwwp2-d3": "Caltrans", "caltrans-cwwp2-d7": "Caltrans", "caltrans-cwwp2-d9": "Caltrans",
              "odot-tripcheck": "Oregon Department of Transportation (TripCheck)",
              "idaho-511": "Idaho Transportation Department (Idaho 511)",
              "mdt-rwis": "Montana Department of Transportation (MDT)",
              "udot-api": "Utah Department of Transportation (UDOT Traffic)"}
SHORT_CREDIT = {"odot-tripcheck": "ODOT", "idaho-511": "Idaho 511", "mdt-rwis": "MDT", "udot-api": "UDOT"}


def publishers(p, cams=None):
    """Who publishes a pass's cameras, the pass's own source first: [(credit, short name)]. A camera with "by" in config is
    another agency's (Lookout Pass: MDT's weather-station cameras on the Montana side of the summit, next to Idaho 511's
    two; Q46 webcam pages 2026-12-29). cams: only the publishers of these manifest records (what the page shows)."""
    src, cfg = p.get("source", ""), p.get("cams", [])
    shown = None if cams is None else {c["cam"] for c in cams}  # nothing shown: the pass's own agency, as before
    bys = ([src] if not shown or any(i < len(cfg) and not cfg[i].get("by") for i in shown) else []) + [
        q["by"] for i, q in enumerate(cfg) if q.get("by") and (shown is None or i in shown)]
    return [(CAM_CREDIT.get(b, DOT_NAMES[p["state"]][0]), SHORT_CREDIT.get(b, CAM_CREDIT.get(b, DOT_NAMES[p["state"]][0])))
            for b in dict.fromkeys(bys)]


def shown_pubs(short_credit, shown):
    """Short names of the agencies whose images these records are, the pass's own agency first (only if one is its own)."""
    return list(dict.fromkeys(([short_credit] if not shown or any(not c.get("by_short") for c in shown) else [])
                              + [c["by_short"] for c in shown if c.get("by_short")]))


def theirs(credit):
    """'not <agency>’s' for one agency; several (Lookout: Idaho 511 and MDT) are 'the agencies’'."""
    return "the agencies’" if " and " in credit else f"{e(credit)}’s"


def missed_by(p, missed, short_credit, place, cards):
    """missed_cams() per agency: a camera with "by" (Lookout's MDT views) links and names its own agency."""
    groups = {}
    for q in missed:
        groups.setdefault(q.get("by"), []).append(q)
    return " ".join(x for by, qs in groups.items()
                    if (x := missed_cams(qs, SHORT_CREDIT.get(by, CAM_CREDIT.get(by, by)) if by else short_credit, place, cards)))


def image_time_words(pubs, cams):
    """The image-time sentence for a camera list: one publisher as before; several: each its own clause."""
    if len(pubs) == 1:
        s = pubs[0]
        return (f"Each image shows {e(s)}’s own time" if any(c.get("lm") for c in cams) else
                f"{e(s)} sends no image time, so the time under each image is when we got it")
    own = lambda s: any(c.get("lm") for c in cams if (c.get("by_short") or pubs[0]) == s)
    return "; ".join(f"{e(s)}’s images show {e(s)}’s own time" if own(s) else f"{e(s)} sends no image time, so the times under its images are when we got them"
                     for s in pubs)


# UDOT Traffic's disclaimer (udottraffic.utah.gov/about/disclaimer, read 2026-12-25): its only terms text, shown on every Utah
# page and /sources/ (OWNER D54; docs/discovery/utah-alaska-2026-12-25.md).
UDOT_DISCLAIMER = [
    "Traveler information is provided by UDOT as a public service. Information is published automatically; accuracy or "
    "timeliness cannot be guaranteed. Availability of information is dependent upon several factors that are beyond the "
    "control of UDOT, such as Internet service, communications networks, and computer equipment. While information is designed "
    "to be delivered in real-time, the website is only monitored Monday-Friday, 7 am to 6 pm, excluding state holidays.",
    "Information listings of roadway snow and ice conditions are not a guarantee that UDOT has plowed or salted those areas. "
    "Plowing and salting is done based on a priority system, and is determined by local road maintenance officials according "
    "to conditions at a given time. Weather and road conditions change swiftly; therefore, drivers are in the best position to "
    "analyze conditions and adjust their driving accordingly. Those relying on the abovementioned information do so at their "
    "own risk. The state of Utah, UDOT or any of their employees are not liable for the accuracy of this information or any "
    "actions taken in reliance thereon.",
]
# ODOT's terms require republishers to repeat this disclaimer (Disclaimer of Warranty; Limitation of Liability).
ODOT_DISCLAIMER = [
    "ODOT and public agencies providing the data on this portal attempt to provide the best service reasonably "
    "available, but situations will occur that disrupt service. The updating and dissemination of this information "
    "depends on a number of available resources, including Internet availability, communications networks, and "
    "interconnected computer systems which may be beyond the immediate control of ODOT. Availability at any given "
    "time is not guaranteed.",
    "Those relying on information presented on this site do so at their own risk, and the State of Oregon, ODOT, "
    "and the public agencies providing the data, and any of their officers, employees or agents shall be held "
    "harmless and released from liability for the accuracy or completeness of this information and from any "
    "actions taken based on the information.",
    "All information is provided \"as is\" without warranty of any kind, either express or implied, including, but "
    "not limited to, the implied warranties of merchantability, fitness for a particular purpose, or non-infringement.",
    "ODOT assumes no responsibility for errors or omissions in the information or software or other documents which "
    "are referenced by or linked to this portal. Under no circumstances, including, but not limited to, negligence, "
    "shall ODOT or any public agency contributing data to this portal be liable for any direct, indirect, incidental, "
    "special or consequential damages that result from the use of, or the inability to use, this portal or its content.",
]
e = html.escape


def latest_run():
    runs = sorted(glob.glob(os.path.join(ROOT, "out", "*", "*", "manifest.json")))
    if not runs:
        return None, {}
    with open(runs[-1]) as f:
        return os.path.dirname(runs[-1]), json.load(f)


STALE_MAX = timedelta(hours=3)        # D37b: show our last copy of a camera we could not fetch only while it is this fresh
STALE_HOSTS = {"511.idaho.gov": "Idaho", "az511.com": "Arizona"}  # D37b: the servers that refuse our runners (Q34; az511 D62)
STALE_BUDGET_S = 75


def refused_host(m):
    return any(h in (m.get("url") or "") for h in STALE_HOSTS)


def unanswered(m):
    """The agency's server did not answer, failed (HTTP 5xx) or sent half an image: says nothing about the camera. A 404, a 403
    outside Idaho or the agency's own 'unavailable' card is an answer: no old copy may stand in for it."""
    return bool(m.get("no_answer") or m.get("problem") == "truncated" or re.match(r"HTTP Error 5\d\d", m.get("error") or ""))


def stale_fill(run_dir, manifest, fetched):
    """Fill the cameras we could not fetch with our last copy (D37b): first from the copy the run before left in keep/
    (scripts/keep.py), then from our HF archive, then, when the archive has none or can't be reached, from an older keep/.
    From 2026-12-19 for every agency: at 06:09Z Caltrans's and NDDOT's servers were silent for one run, and 92 + 12 cameras
    were missing from their pages for 15 minutes although we had copied them 15 minutes before."""
    need = {(m["pass"], m["cam"]): m for m in manifest.get("cams", []) if not m.get("saved") and (refused_host(m) or unanswered(m))}
    if not need or not run_dir:
        return 0
    kept, fresh = keep.cam_copies(need, fetched)

    def use_kept():
        n = 0
        for k, (path, t, own) in kept.items():
            if not need[k].get("saved"):
                need[k].update(saved=True, stale_src=path, stale_t=t, **own)
                n += 1
        return n

    n = use_kept() if fresh else 0
    if n:
        print(f"D37b: {n} of {len(need)} missed cameras shown from the last run's copy (< 3 h old)")
    # a copy kept by the run before this one already holds our newest image of every camera: a camera it lacks has none under 3 h
    n += stale_fill_hf(run_dir, {k: m for k, m in need.items() if not m.get("saved") and (refused_host(m) or not fresh)}, fetched)
    if not fresh:
        m = use_kept()
        if m:
            print(f"D37b: {m} of {len(need)} missed cameras shown from an earlier run's copy (< 3 h old)")
        n += m
    return n


def stale_fill_hf(run_dir, need, fetched):
    """D37b (owner 2026-12-09): a camera we could not fetch this run shows the last image we did fetch, from our
    own HF archive (raw/<date>/<HHMM>/<pass>/<cam>.jpg), when it is under 3 h old. No request goes to the agency. The copy
    is kept outside out/ (so hf_push never re-archives it as new) and is never read: read_cams ran before the build on
    this run's own files. Marks the manifest entries in memory only (saved, stale_src, stale_t); returns how many."""
    if not need or not run_dir or not os.environ.get("HF_TOKEN"):
        return 0
    import time as _time
    import tempfile
    import concurrent.futures as cf
    import hfraw
    t0 = _time.monotonic()
    try:
        from huggingface_hub import HfApi
        api = HfApi(token=os.environ["HF_TOKEN"])
        folders = []
        for d in sorted({(fetched - STALE_MAX).date(), fetched.date()}):
            try:
                names = [x.path.rsplit("/", 1)[-1] for x in api.list_repo_tree(hfraw.REPO, f"raw/{d.isoformat()}",
                                                                                 repo_type="dataset")]
            except Exception:  # noqa: BLE001 (day folder missing)
                continue
            for n in names:
                if re.fullmatch(r"\d{4}", n):
                    t = datetime(d.year, d.month, d.day, int(n[:2]), int(n[2:]), tzinfo=timezone.utc)
                    if fetched - STALE_MAX < t < fetched - timedelta(minutes=1):
                        folders.append((t, f"raw/{d.isoformat()}/{n}"))
        found = {}
        for t, folder in sorted(folders, reverse=True):
            if len(found) == len(need) or _time.monotonic() - t0 > STALE_BUDGET_S / 2:
                break
            try:
                with open(hfraw.local(f"{folder}/manifest.json")) as f:
                    old = json.load(f)
                ot = datetime.fromisoformat(old["fetched_at"])
            except Exception:  # noqa: BLE001
                continue
            if not fetched - STALE_MAX < ot <= fetched:
                continue
            for m in old.get("cams", []):
                k = (m.get("pass"), m.get("cam"))
                if k in need and k not in found and m.get("saved") and camalias.same(m.get("url"), need[k].get("url")):
                    try:  # the run that first got this photo: a camera stuck for over 3 h is not "under 3 h old"
                        first = datetime.fromisoformat(m["since"])
                    except (KeyError, TypeError, ValueError):
                        first = ot
                    if first > fetched - STALE_MAX:
                        found[k] = (f'{folder}/{k[0]}/{k[1]}.jpg', first, {a: m[a] for a in ("lm", "since") if m.get(a)} if m.get("lm") else {})
        tmp = tempfile.mkdtemp(prefix="stale-")

        def get(item):
            k, (path, ot, own) = item
            dst = os.path.join(tmp, k[0], f"{k[1]}.jpg")
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy(hfraw.local(path), dst)
            return k, dst, ot, own

        n = 0
        with cf.ThreadPoolExecutor(6) as ex:
            for fut in cf.as_completed([ex.submit(get, it) for it in found.items()], timeout=max(5, STALE_BUDGET_S - (_time.monotonic() - t0))):
                try:
                    k, dst, ot, own = fut.result()
                except Exception:  # noqa: BLE001
                    continue
                need[k].update(saved=True, stale_src=dst, stale_t=ot, **own)
                n += 1
        print(f"D37b: {n} of {len(need)} missed cameras shown from our own copy (< 3 h old)")
        return n
    except Exception as ex:  # anything odd: the cameras stay 'offline', as before D37b
        print("D37b stale_fill failed:", type(ex).__name__, str(ex)[:150])
        return 0


# Q38 run 3b: summit cam, last 3 h. Slack = half a step, so every saved run falls in a slot: with 10 min, runs 19 and 70 min
# old were both left out and the strip ended 90 min before the page (2026-12-16 05:57Z).
STRIP_N, STRIP_STEP, STRIP_SLACK = 6, timedelta(minutes=30), timedelta(minutes=15)
STRIP_W, STRIP_BUDGET_S = 240, 45
# Sources whose terms say images must stay "not modified in any respect" (MDT terms of use §4, OWNER D7a): no strip for
# them (resizing would modify, and 6 full 1280x720 copies are ~1 MB a page) and their daylight copy is the original file.
UNMODIFIED_SOURCES = {"mdt-rwis"}


def strip_time(c, run_t):
    """(time, exact) for an archived frame (strip, last daylight view): the agency's image time, else the run that first got
    this same photo (keep.py 'since': collect.image_time), else the run that copied it. Before 2026-12-29 a camera without
    an image time that kept sending one photo (Lolo Pass, both Idaho 511 views, one 8:54 AM photo for 16 h) showed it as
    'copied 11:18 PM' and 'copied 12:12 AM' in the 3-hour strip and as a 'last daylight view' copied 3:32 PM.
    The first run of a photo has no 'since': its own 'got' is the time later runs carry (reviewer P2)."""
    t, exact = image_time(c)
    if t:
        return t, exact
    try:  # the time this camera's image came in: what keep.py gives the later runs as 'since', so the copies match
        return datetime.fromisoformat(c["got"]), False
    except (KeyError, TypeError, ValueError):
        return run_t, False


def pick_strip_folders(folders, fetched):
    """For each of the STRIP_N targets (30, 60, ... 180 min before this run) the raw folder whose time is closest,
    within STRIP_SLACK; folders = [(t, path)]. Returns [(t, path)] oldest first, without repeats."""
    out = {}
    for k in range(1, STRIP_N + 1):
        target = fetched - k * STRIP_STEP
        near = [f for f in folders if abs(f[0] - target) <= STRIP_SLACK and f[0] < fetched - timedelta(minutes=1)]
        if near:
            f = min(near, key=lambda f: abs(f[0] - target))
            out[f[1]] = f
    return sorted(out.values())


def summit_strips(passes, fetched):
    """Q38 run 3b (docs/plan/webcam-pages.md item 5): for each webcam-first pass, up to STRIP_N small copies of its summit
    camera about every 30 min over the last 3 h, from our own HF archive (raw/<date>/<HHMM>/<pass>/<cam>.jpg); no
    request goes to any agency. Written as STRIP_W-px JPEGs into the site. Image time = the agency's Last-Modified
    recorded by collect ('lm'), else the run that first got the same photo (strip_time). A frame whose image time or photo
    repeats (camera not updating) is dropped, and so is one older than the window. Returns {slug: [(url, w, h, t, has_lm)]} oldest first; {} without HF_TOKEN or on any failure."""
    if not os.environ.get("HF_TOKEN"):
        return {}
    import time as _time
    import concurrent.futures as cf
    import hfraw
    t0 = _time.monotonic()
    try:
        want = {p["slug"]: (p["webcam"].get("lead", 0), p["cams"][p["webcam"].get("lead", 0)].get("image"))
                for p in passes if p.get("webcam") and p.get("cams") and p.get("source") not in UNMODIFIED_SOURCES}
        if not want:
            return {}
        from huggingface_hub import HfApi
        api = HfApi(token=os.environ["HF_TOKEN"])
        back = STRIP_N * STRIP_STEP + STRIP_SLACK
        folders = []
        for d in sorted({(fetched - back).date(), fetched.date()}):
            try:
                names = [x.path.rsplit("/", 1)[-1] for x in api.list_repo_tree(hfraw.REPO, f"raw/{d.isoformat()}",
                                                                                 repo_type="dataset")]
            except Exception:  # noqa: BLE001 (day folder missing)
                continue
            for n in names:
                if re.fullmatch(r"\d{4}", n):
                    folders.append((datetime(d.year, d.month, d.day, int(n[:2]), int(n[2:]), tzinfo=timezone.utc),
                                    f"raw/{d.isoformat()}/{n}"))
        # Every run in the window, then the picks per pass (2026-12-22): Idaho 511 refuses most runs, and a global pick
        # took the run nearest each target even when only a run 6 min further off had that pass's image, so the 18 Idaho
        # pages showed no strip although our archive held 2 Idaho frames in the 3 h (15:55Z and 18:21Z).
        window = [f for f in folders if fetched - back <= f[0] < fetched - timedelta(minutes=1)]

        def manifest(f):
            with open(hfraw.local(f"{f[1]}/manifest.json")) as fh:
                return f, json.load(fh)
        seen_in = {}  # slug -> {folder: (folder time, job)}
        photo_of = {}  # strip file -> collect's photo hash: one photo copied twice is one frame (an agency re-stamping it too)
        with cf.ThreadPoolExecutor(6) as ex:
            for fut in cf.as_completed([ex.submit(manifest, f) for f in window], timeout=STRIP_BUDGET_S / 2):
                try:
                    (ft, folder), m = fut.result()
                    run_t = datetime.fromisoformat(m["fetched_at"])
                except Exception:  # noqa: BLE001 (that run's push failed or HF hiccup: one frame fewer)
                    continue
                for c in m.get("cams", []):
                    w = want.get(c.get("pass"))
                    if w and c.get("cam") == w[0] and c.get("saved") and camalias.same(c.get("url"), w[1]):
                        t, exact = strip_time(c, run_t)
                        if t < fetched - back:  # the same photo since before the window (Lolo 2026-12-29): not one of the last 3 h
                            continue
                        seen_in.setdefault(c["pass"], {})[folder] = (
                            ft, (c["pass"], f'{folder}/{c["pass"]}/{c["cam"]}.jpg', t, exact, run_t, w[1]))
                        if c.get("photo"):
                            photo_of[f'/cams/{c["pass"]}/strip/{run_t:%Y%m%d-%H%M}.jpg'] = c["photo"]
        jobs, used = [], set()
        for slug, have in seen_in.items():
            for ft, folder in pick_strip_folders([(v[0], k) for k, v in have.items()], fetched):
                jobs.append(have[folder][1])
                used.add(folder)
        picked = used

        def get(job):
            slug, path, t, has_lm, run_t, url = job
            rel = f'/cams/{slug}/strip/{run_t:%Y%m%d-%H%M}.jpg'
            dst = os.path.join(SITE, rel.lstrip("/"))
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            src = hfraw.local(path)
            if card_file(src, url):  # archived before collect.py knew this card
                raise ValueError("agency card, not a photo")
            if not shrink_jpeg(src, dst, STRIP_W, quality=75):
                shutil.copy(src, dst)
            w, h = jpeg_size(dst)
            return slug, (rel, w, h, t, has_lm)
        out = {}
        left = max(5, STRIP_BUDGET_S - (_time.monotonic() - t0))
        with cf.ThreadPoolExecutor(8) as ex:
            for fut in cf.as_completed([ex.submit(get, j) for j in jobs], timeout=left):
                try:
                    slug, item = fut.result()
                except Exception:  # noqa: BLE001
                    continue
                out.setdefault(slug, []).append(item)
        for slug in out:
            seen, keep = set(), []
            for it in sorted(out[slug], key=lambda x: x[3]):
                if it[3] not in seen and photo_of.get(it[0], it[0]) not in seen:
                    seen.update({it[3], photo_of.get(it[0], it[0])})
                    keep.append(it)
            out[slug] = keep
        print(f"strip: {sum(len(v) for v in out.values())} summit frames for {len(out)} of {len(want)} webcam passes "
              f"({len(picked)} runs, {_time.monotonic() - t0:.0f} s)")
        return out
    except Exception as ex:  # anything odd: pages build without the strip
        print("strip failed:", type(ex).__name__, str(ex)[:150])
        return {}


DAYLIGHT_SUN, DAYLIGHT_BACK, DAYLIGHT_W, DAYLIGHT_BUDGET_S = 0.0, timedelta(hours=18), 480, 40


def daylight_folder_order(folders, p, fetched, sun=None):
    """Raw run folders [(t, path)] newest first whose run time had the sun at or above DAYLIGHT_SUN at pass p,
    within DAYLIGHT_BACK before this run."""
    if sun is None:
        import bakeoff
        sun = bakeoff.sun_elevation
    return sorted((f for f in folders if fetched - DAYLIGHT_BACK <= f[0] < fetched - timedelta(minutes=1)
                   and sun(p["lat"], p["lon"], f[0]) >= DAYLIGHT_SUN), reverse=True)


DAYLIGHT_SCAN, NOPHOTO_SCAN = 4, 24  # daylight run folders read per pass: a refused camera's last copy can be hours back


def no_photo_slugs(passes, manifest):
    """Webcam passes whose summit (lead) camera has no image this run, not even our D37b copy (< 3 h), because the agency's
    server refused us (Idaho 511 403s) or did not answer. Their pages had no photo at all, day or night (Q46, Lolo, Lost
    Trail, Fourth of July while ITD refuses): last_daylight() then also looks for them in daylight, further back."""
    by = {(m.get("pass"), m.get("cam")): m for m in (manifest or {}).get("cams", [])}
    out = set()
    for p in passes:
        if not p.get("webcam") or not p.get("cams"):
            continue
        m = by.get((p["slug"], p["webcam"].get("lead", 0)))
        if m and not m.get("saved") and (refused_host(m) or unanswered(m)):
            out.add(p["slug"])
    return out


def last_daylight(passes, fetched, nophoto=()):
    """Q38 (docs/plan/webcam-pages.md item 2): after dark at a webcam-first pass, its lead camera's last image taken
    in daylight (sun >= DAYLIGHT_SUN at the agency's image time) within DAYLIGHT_BACK, from our own HF archive; no
    request goes to any agency. Written as a DAYLIGHT_W-px JPEG into the site. Returns {slug: (url, w, h, t, has_lm)};
    {} without HF_TOKEN or on any failure (pages then show only the live image, as before).
    nophoto (no_photo_slugs): passes whose summit camera has no image this run; looked up in daylight too, NOPHOTO_SCAN
    daylight runs back instead of DAYLIGHT_SCAN, so a refused page shows our last copy with its time (labelled old)."""
    if not os.environ.get("HF_TOKEN"):
        return {}
    import time as _time
    import concurrent.futures as cf
    import bakeoff
    import hfraw
    t0 = _time.monotonic()
    try:
        want = [p for p in passes if p.get("webcam") and p.get("cams") and (not sun_up(p, fetched) or p["slug"] in nophoto)]
        want.sort(key=lambda p: p["slug"] in nophoto)  # their longer scan last, so it never eats the others' time budget
        if not want:
            return {}
        from huggingface_hub import HfApi
        api = HfApi(token=os.environ["HF_TOKEN"])
        folders = []
        for d in sorted({(fetched - DAYLIGHT_BACK).date(), fetched.date()}):
            try:
                names = [x.path.rsplit("/", 1)[-1] for x in api.list_repo_tree(hfraw.REPO, f"raw/{d.isoformat()}",
                                                                                 repo_type="dataset")]
            except Exception:  # noqa: BLE001 (day folder missing)
                names = [f.rsplit("/", 1)[-1] for f in hfraw.run_folders(d.isoformat())]
            for n in names:
                if re.fullmatch(r"\d{4}", n):
                    folders.append((datetime(d.year, d.month, d.day, int(n[:2]), int(n[2:]), tzinfo=timezone.utc),
                                    f"raw/{d.isoformat()}/{n}"))
        manifests = {}

        def manifest(folder):
            if folder not in manifests:
                try:
                    with open(hfraw.local(f"{folder}/manifest.json")) as fh:
                        manifests[folder] = json.load(fh)
                except Exception:  # noqa: BLE001 (that run's push failed: try the next older one)
                    manifests[folder] = None
            return manifests[folder]

        def find(p):
            lead_i = p["webcam"].get("lead", 0)
            url = p["cams"][lead_i].get("image")
            for ft, folder in daylight_folder_order(folders, p, fetched)[:NOPHOTO_SCAN if p["slug"] in nophoto else DAYLIGHT_SCAN]:
                if _time.monotonic() - t0 > DAYLIGHT_BUDGET_S / 2:
                    return None
                m = manifest(folder)
                if not m:
                    continue
                run_t = datetime.fromisoformat(m["fetched_at"])
                for c in m.get("cams", []):
                    if c.get("pass") == p["slug"] and c.get("cam") == lead_i and c.get("saved") and camalias.same(c.get("url"), url):
                        t, exact = strip_time(c, run_t)
                        if bakeoff.sun_elevation(p["lat"], p["lon"], t) >= DAYLIGHT_SUN and t >= fetched - DAYLIGHT_BACK:
                            return p["slug"], f'{folder}/{p["slug"]}/{lead_i}.jpg', t, exact, run_t, url
            return None
        jobs = [j for j in (find(p) for p in want) if j]
        as_is = {p["slug"] for p in want if p.get("source") in UNMODIFIED_SOURCES}

        def get(job):
            slug, path, t, has_lm, run_t, url = job
            rel = f'/cams/{slug}/daylight/{run_t:%Y%m%d-%H%M}.jpg'
            dst = os.path.join(SITE, rel.lstrip("/"))
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            src = hfraw.local(path)
            if card_file(src, url):  # archived before collect.py knew this card
                raise ValueError("agency card, not a photo")
            if slug in as_is or not shrink_jpeg(src, dst, DAYLIGHT_W, quality=75):
                shutil.copy(src, dst)
            w, h = jpeg_size(dst)
            return slug, (rel, w, h, t, has_lm)
        out = {}
        left = max(5, DAYLIGHT_BUDGET_S - (_time.monotonic() - t0))
        with cf.ThreadPoolExecutor(8) as ex:
            for fut in cf.as_completed([ex.submit(get, j) for j in jobs], timeout=left):
                try:
                    slug, item = fut.result()
                except Exception:  # noqa: BLE001
                    continue
                out[slug] = item
        print(f"daylight: last daylight view for {len(out)} of {len(want)} dark or no-photo webcam passes "
              f"({len(manifests)} runs read, {_time.monotonic() - t0:.0f} s)")
        return out
    except Exception as ex:  # anything odd: pages build without it
        print("daylight failed:", type(ex).__name__, str(ex)[:150])
        return {}


def daylight_ago(item, tz, fetched):
    """'8:25 AM PST yesterday (17 h ago)' for a last_daylight item: its time, a day word when not today, and its age."""
    url, w, h, t, lm = item
    lt, ln = t.astimezone(tz), fetched.astimezone(tz)
    day = "" if lt.date() == ln.date() else " yesterday" if (ln.date() - lt.date()).days == 1 else f" {lt:%a}"
    mins = max(0, int((fetched - t).total_seconds() // 60))
    return f'{lt.strftime("%-I:%M %p %Z")}{day} ({f"{mins} min ago" if mins < 60 else f"{mins // 60} h ago"})'


def daylight_html(item, name, credit, tz, fetched, where="summit", dark=True):
    """'Dark now: last daylight view' under the lead camera at night (Q38): our saved copy, its agency image time,
    day word when it is from yesterday, and how old it is. dark=False (daytime, no image from the camera this run, Q46):
    'Our last photo' with the same caption facts."""
    if not item:
        return ""
    url, w, h, t, lm = item
    lt, ln = t.astimezone(tz), fetched.astimezone(tz)
    day = "" if lt.date() == ln.date() else " yesterday" if (ln.date() - lt.date()).days == 1 else f" {lt:%a}"
    mins = max(0, int((fetched - t).total_seconds() // 60))
    ago = f"{mins} min ago" if mins < 60 else f"{mins // 60} h ago"
    return (f'<section class="daylight" aria-labelledby="daylight-h" data-nosnippet>'
            f'<h2 id="daylight-h">{"Dark now: last daylight view" if dark else f"Our last photo from this {e(where)} camera"}</h2>'
            f'<figure class="cam"><img src="{url}" alt="{e(name)} {e(where)} webcam in daylight at {lt.strftime("%-I:%M %p")}{e(day)}" '
            f'width="{w or DAYLIGHT_W}" height="{h or 360}" {LAZY}decoding="async">'
            f'<figcaption><time datetime="{t.isoformat()}">{"Copied " if not lm else "Image "}{lt.strftime("%-I:%M %p %Z")}{e(day)} ({ago})</time>'
            f'<span>Our saved copy of {e(credit)}’s {e(where)} camera{" before dark" if dark else ""}. It shows the road then, not now.</span>'
            f'</figcaption></figure></section>')


def strip_kept(items, current=None):
    """The strip's frames: older than the image shown above; fewer than 2 = none (no section)."""
    items = [it for it in items if current is None or it[3] < current]
    return items if len(items) >= 2 else []


def strip_hours(items, current=None, now=None):
    """The hours the strip covers, counted back from now (the build) to its oldest frame, less STRIP_SLACK, rounded up, as its heading says them
    ('Summit camera, last 2 hours'); None when no strip shows. Counting from the image above (or the newest frame) said 'last 1
    hour' over frames 2-3 h old when the summit camera was stuck, an old copy or missing (reviewer P2, 2026-12-31)."""
    items = strip_kept(items, current)
    if not items:
        return None
    end = now or current or items[-1][3]
    # less STRIP_SLACK: frames are picked within 15 min of 30..180 min back and their image times run a few minutes older, so a
    # full strip (oldest ~182 min) is 'last 3 hours', not 4; each caption gives the exact time (reviewer P3, 2026-12-31)
    return max(1, math.ceil(((end - items[0][3]) - STRIP_SLACK).total_seconds() / 3600 - 1e-9))


def hours_words(hrs):
    """'the last hour' / 'the last 3 hours'."""
    return "the last hour" if hrs == 1 else f"the last {hrs} hours"


def photos_fold_title(dl, dark, hrs):
    """The pass page's 'photos' fold, titled for what it holds (Q46 P3: it said 'Photos from the last 3 hours' over a strip headed
    'Summit camera, last 2 hours', and over a last daylight photo taken 5 or 14 hours before). dl: our last (daylight) photo shows
    in the fold; hrs: strip_hours() of its strip, or None."""
    first = ("Last daylight photo" if dark else "Our last photo") if dl else ""
    span = f"photos from {hours_words(hrs)}" if hrs else ""
    if first and span:
        return f"{first} and {span}"
    return first or (span[:1].upper() + span[1:]) or "Earlier photos"


def strip_html(items, name, credit, tz, current=None, where="summit", now=None):
    """'Summit camera, last 3 hours': the archived frames oldest first, each with the agency's image time. Frames as
    new as the image shown above (same time) are left out; fewer than 2 frames = no section."""
    items = strip_kept(items, current)
    if not items:
        return ""
    lis = "".join(
        f'<li><figure><img src="{url}" alt="{e(name)} {e(where)} webcam at {it_t.astimezone(tz).strftime("%-I:%M %p")}" '
        f'width="{w or STRIP_W}" height="{h or 180}" {LAZY}decoding="async">'
        f'<figcaption><time datetime="{it_t.isoformat()}">{"" if lm else "copied "}{it_t.astimezone(tz).strftime("%-I:%M %p")}</time></figcaption>'
        f'</figure></li>'
        for url, w, h, it_t, lm in items)
    hrs = strip_hours(items, current, now)
    ts = [it[3] for it in items] + ([current] if current else [])
    # Idaho 511 sends no image time: its frames carry the time we copied them ('copied 6:05 PM')
    times = (f"Times are {e(credit)}’s own image times." if any(it[4] for it in items) else
             f"{e(credit)} sends no image time, so times are when we copied them.")
    gap = " More than an hour between two pictures means we have none to show from that time." if any(
        b - a > timedelta(hours=1) for a, b in zip(ts, ts[1:])) else ""
    return (f'<section class="strip" aria-labelledby="strip-h" data-nosnippet><h2 id="strip-h">{e(where[:1].upper() + where[1:])} camera, {hours_words(hrs)[4:]}</h2>'
            f'<ol class="strip__list">{lis}</ol>'
            f'<p class="note">Our saved copies of {e(credit)}’s {e(where)} camera, about every 30 minutes, oldest first, '
            f'so you can see if it is getting worse. {times} At night some pictures are dark.{gap}</p></section>')


CAM_HOSTS = {"511.idaho.gov": "Idaho 511", "az511.com": "AZ511", "dot.ca.gov": "Caltrans", "tripcheck.com": "ODOT", "wsdot.wa.gov": "WSDOT",
             "iteris-atis.com": "MDT", "dot.nd.gov": "NDDOT", "iowadot.gov": "Iowa DOT",
             "carsprogram.org/cameras/MN": "MnDOT"}


def card_words(cams, credit):
    """Why there is no photo when the agency itself sends an 'unavailable' card for every one of these cameras, else ''."""
    if not cams or not all(m.get("problem") == "placeholder" for m in cams):
        return ""
    return f"{credit} says {'this camera’s image is' if len(cams) == 1 else 'these cameras’ images are'} currently unavailable."


def no_cams_html(manifest, slug):
    """What a page says when it has no camera image to show. 'Offline' only when that may be true: when the agency's server
    refused our requests (HTTP 403, Q34) and our own copy is too old (D37b), the cameras may be working, so say that and
    link each camera's newest image at the agency. Same when its server did not answer at all (collect.Hosts)."""
    miss = [m for m in manifest.get("cams", []) if m.get("pass") == slug and not m.get("saved")]
    items = "".join(f'<li><a href="{html.escape(m["url"])}" rel="noopener">{html.escape(m["title"])}</a></li>' for m in miss)
    agency = {next((v for h, v in CAM_HOSTS.items() if h in (m.get("url") or "")), None) for m in miss}
    if miss and len(agency) == 1 and None not in agency and all(m.get("no_answer") for m in miss):
        name = agency.pop()
        return (f'<div><p class="note">No images this check: {name}’s camera server did not answer us. '
                f'The cameras may still be working. Try the newest image{"" if len(miss) == 1 else "s"} from {name}:</p>'
                f'<ul class="checklist">{items}</ul></div>')
    if len(agency) == 1 and None not in agency and (said := card_words(miss, *agency)):  # the agency's word, not 'offline'
        links = " ".join(f'<a href="{html.escape(m["url"])}" rel="noopener">{html.escape(m["title"])}</a>.' for m in miss[:4])
        return f'<div><p class="note">{html.escape(said)} See {html.escape(*agency)}’s newest: {links}</p></div>'
    who = {next((v for h, v in STALE_HOSTS.items() if h in (m.get("url") or "")), None) for m in miss}
    if not miss or None in who or not all("HTTP Error 403" in (m.get("error") or "") for m in miss):
        return '<p class="note">These cameras are offline right now.</p>'
    name = {"Arizona": "AZ511"}.get(w := who.pop(), f"{w} 511")
    return (f'<div><p class="note">We can’t show these cameras right now: {name}’s camera server is refusing our requests. '
            f'The cameras may still be working. See the newest image{"" if len(miss) == 1 else "s"} on {name}:</p>'
            f'<ul class="checklist">{items}</ul></div>')


def road_cards(manifest, slug, credit):
    """Road pages: the cameras left out because the agency sent its 'unavailable' card (I-90 lost 3 of 10 without a word,
    2026-12-21). '' when no camera is left: no_cams_html() says it then."""
    cams = [m for m in (manifest or {}).get("cams", []) if m.get("pass") == slug]
    dark = [dict(m, image=m["url"]) for m in cams if not m.get("saved") and m.get("problem") == "placeholder"]
    if not dark or not any(m.get("saved") for m in cams):
        return ""
    return " " + missed_cams(dark, credit, lambda m: m["title"], {m["image"] for m in dark})


def missed_cams(cams, credit, place, cards=()):
    """Webcam pages: name the cameras whose image we did not get this check and link the agency's newest image. One miss
    is usually a single bad fetch (Blewett 2026-12-15: WSDOT's next image was fine), so never call the camera 'offline'.
    cards = the image URLs that gave the agency's own 'unavailable' card this check: that is the agency's word, so say whose
    (WSDOT at 17 of Snoqualmie's 21 cameras, 2026-12-21)."""
    dark = [c for c in cams if c["image"] in cards]
    if dark:
        rest = missed_cams([c for c in cams if c["image"] not in cards], credit, place)
        if len(dark) > 4:
            said = f"{html.escape(credit)} says the images of {len(dark)} more cameras here are currently unavailable."
        else:
            links = [f'<a href="{html.escape(c["image"])}" rel="noopener">{html.escape(place(c))}</a>' for c in dark]
            sep = "; " if any("," in place(c) for c in dark) else ", "
            names = links[0] if len(links) == 1 else sep.join(links[:-1]) + (sep if sep == "; " else " ") + "and " + links[-1]
            said = f"{html.escape(credit)} says {'this camera’s image is' if len(dark) == 1 else 'these cameras’ images are'} currently unavailable: {names}."
        return said + (" " + rest if rest else "")
    if not cams:
        return ""
    if len(cams) > 4:
        return f"We got no usable image from {len(cams)} cameras this check."
    links = [f'<a href="{html.escape(c["image"])}" rel="noopener">{html.escape(place(c))}</a>' for c in cams]
    sep = "; " if any("," in place(c) for c in cams) else ", "  # 'Spout Springs, looking east; Elgin'
    names = links[0] if len(links) == 1 else sep.join(links[:-1]) + (sep if sep == "; " else " ") + "and " + links[-1]
    opens = "The link opens" if len(links) == 1 else "The links open"
    return f"We got no usable image this check from {names}. {opens} {html.escape(credit)}’s newest image{'' if len(links) == 1 else 's'}."


def old_cls(m, fetched):
    """' cam--old' for a camera card whose image is over OLD_IMG_MIN old (a D37b copy without an image time says its age itself)."""
    return " cam--old" if (m.get("lm") or not m.get("stale_t")) and old_image(m, fetched) else ""


def copy_why(m):
    """Why the card shows our copy and not this check's image (stale_fill)."""
    who = next((v for h, v in CAM_HOSTS.items() if h in (m.get("url") or "")), "The agency")
    if m.get("no_answer"):
        why = f"{who}’s camera server did not answer this check."
    elif m.get("problem") == "truncated":
        why = f"The image {who} sent this check was cut off."
    elif unanswered(m):
        why = f"{who}’s camera server had an error this check."
    else:
        who = next((v for h, v in STALE_HOSTS.items() if h in (m.get("url") or "")), "The agency")
        who = {"Arizona": "AZ511"}.get(who, who)  # the server's own name, as no_cams_html says it
        why = f"{who}’s camera server is refusing our newer requests."
    return f'<span class="cam__stale">{"Our last copy. " if m.get("lm") else ""}{why}</span>'  # without an image time the line above says 'Our copy from'


def cam_when(m, fetched, checked, tz):
    """Caption time for one camera, on every page: 'Image 6:15 AM PST (2 min old)' when the agency gives the image's own
    time; 'Same image since 5:02 AM MST' when it does not but keeps sending a photo we first got over OLD_IMG_MIN ago
    (Monida Pass, 2026-12-16); a D37b copy says why it is one, with the image's own time or else when we copied it; else 'checked <run time>'. Over OLD_IMG_MIN the
    card is greyed (old_cls, and the page script while it stays open) and says 'Old image'."""
    st = m.get("stale_t")
    if not st or m.get("lm"):
        copied = copy_why(m) if st else ""
        t, exact = image_time(m)
        if not t or not (exact or old_image(m, fetched)):
            return f'<time datetime="{fetched.isoformat()}">checked {checked}</time>'
        mins = max(0, int((fetched - t).total_seconds() // 60))
        ago = f"{mins} min old" if mins < 60 else f"{mins // 60} h {mins % 60} min old"
        at = t.astimezone(tz)
        day = "" if at.date() == fetched.astimezone(tz).date() else at.strftime(", %b %-d")
        age = f'<span data-img="{t.isoformat()}">{ago}</span>'
        if not exact:
            return (f'<time datetime="{t.isoformat()}">Same image since {at.strftime("%-I:%M %p %Z")}{day}</time>'
                    f'<span class="cam__old">At least {age}: it may not show the road now</span>{copied}')
        return (f'<time datetime="{t.isoformat()}">Image {at.strftime("%-I:%M %p %Z")}{day} ({age})</time>'
                f'<span class="cam__old">Old image: it may not show the road now</span>{copied}')
    mins = max(0, int((fetched - st).total_seconds() // 60))
    ago = f"{mins}m ago" if mins < 60 else f"{mins // 60}h {mins % 60}m ago" if mins % 60 else f"{mins // 60}h ago"
    return (f'<time datetime="{st.isoformat()}">Our copy from {st.astimezone(tz).strftime("%-I:%M %p")} ({ago})</time>'
            f'{copy_why(m)}')


def local(ts, tz=TZ):
    return ts.astimezone(tz).strftime("%-I:%M %p %Z, %b %-d")


def km(lat1, lon1, lat2, lon2):
    r = math.pi / 180
    a = (math.sin((lat2 - lat1) * r / 2) ** 2
         + math.cos(lat1 * r) * math.cos(lat2 * r) * math.sin((lon2 - lon1) * r / 2) ** 2)
    return 12742 * math.asin(math.sqrt(a))


def seg_km(lat, lon, a, b):
    """Distance from a point to the segment a-b (lat/lon pairs), flat-earth approximation."""
    kx = 111.32 * math.cos(lat * math.pi / 180)
    ax, ay = (a[1] - lon) * kx, (a[0] - lat) * 110.57
    bx, by = (b[1] - lon) * kx, (b[0] - lat) * 110.57
    dx, dy = bx - ax, by - ay
    t = 0 if dx == dy == 0 else max(0, min(1, -(ax * dx + ay * dy) / (dx * dx + dy * dy)))
    return math.hypot(ax + t * dx, ay + t * dy)


def decode_polyline(s):
    pts, i, lat, lon = [], 0, 0, 0
    while i < len(s):
        for which in (0, 1):
            shift = result = 0
            while True:
                b = ord(s[i]) - 63
                i += 1
                result |= (b & 0x1F) << shift
                shift += 5
                if b < 0x20:
                    break
            d = ~(result >> 1) if result & 1 else result >> 1
            if which == 0:
                lat += d
            else:
                lon += d
        pts.append((lat / 1e5, lon / 1e5))
    return pts


def norm_route(r):
    return re.sub(r"[^A-Z0-9]", "", (r or "").upper()).replace("SH", "ID").replace("HWY", "")


REPORTS = None  # this build's official feeds (reports.Reports), set by build()
AGENCY = {"WA": "WSDOT", "OR": "ODOT", "CA": "Caltrans", "ID": "Idaho 511", "MT": "MDT", "UT": "UDOT", "IA": "Iowa DOT", "ND": "NDDOT", "MN": "MnDOT"}


NOT_LOADED = ("Report not loaded", "Report only partly loaded", "Reports only partly loaded")  # status words for such a feed


class NotLoaded(dict):
    """A pass status when the agency's feed did not reach us and our copy is too old: empty and false like None, but the pages
    must say the report did not load, not that there is none."""


class NoReport(dict):
    """A pass without a current official report, but with the agency's list of crashes and closures: empty and false like None. The list
    sits in .alerts (also on a NotLoaded status), so a crash is still said when the road report is missing (alerts_of)."""


def alerts_of(st):
    """The agency's crashes and closures on this pass's road (on_pass() of wa_alerts, or_incidents or id_events), with or without a report."""
    return getattr(st, "alerts", None) or (st or {}).get("alerts")


def ends_of(st):
    """Closures on the road that this pass's road ends at, a sentence each (ends_shut), with or without a report."""
    return getattr(st, "ends", None) or (st or {}).get("ends") or []


def pass_feeds(p):
    """The official feed files a pass's status is read from ([] when we carry none)."""
    src = p.get("source", "")
    if p["state"] == "WA":
        return ["wsdot_pass_reports.json"]
    if p["state"] == "CA":
        return [reports.cc_name(src.rsplit("-d", 1)[1])]
    if src == "odot-tripcheck":
        return ["odot_rw_reports.json", "odot_rw_metadata.json"]
    if src == "idaho-511" and p["state"] == "ID":
        return ["idaho_winterroads.json"]
    if src == "udot-api":
        return ["udot_roadconditions.json"]
    return ["mdt_road_conditions.json"] if src == "mdt-rwis" else []


def road_feeds(c):
    """(feeds with the road page's reports, feeds with its alerts)."""
    if c.get("source") == "caltrans-cc":
        return [reports.cc_name(d) for d in sorted({int(d) for x in c["cc_routes"] for d in cc_dists(x, c)})], []
    return {"odot-rw": (["odot_rw_reports.json", "odot_rw_metadata.json"], ["odot_incidents.json"]),
            "idaho-511": (["idaho_winterroads.json"], ["idaho_events.json"]),
            "wsdot-alerts": ((["wsdot_pass_reports.json"] if c.get("wsdot_passes") else []) + ["wsdot_road_alerts.json"],
                             ["wsdot_road_alerts.json"]),
            "nd-rcrs": (["nd_roads.json"], ["nd_alerts.json"]), "mdt-rwis": (["mdt_road_conditions.json"], []),
            "iowa-511": (["iowa_winter_driving.json"], []), "mn-511": (["mn_winter_driving.json"], ["mn_events.json"])}[c["source"]]


def feed_late(names):
    """reports.Reports.late() for these feeds; None when all of them arrived this run."""
    return REPORTS.late(names) if REPORTS and names else None


def hm(t, tz, zone=False):
    """'5:04 PM', with the weekday when it is not the day of this run."""
    lt, now = t.astimezone(tz), REPORTS.fetched.astimezone(tz)
    return (lt.strftime("%a ") if lt.date() != now.date() else "") + lt.strftime("%-I:%M %p %Z" if zone else "%-I:%M %p")


def right_now(late, tz):
    """'Right now', or the check our copy of the report is from."""
    return f'At our {hm(late["t"], tz)} check' if late and late["shown"] else "Right now"


def report_time(late, checked, tz):
    """The check time to print beside report wording: this run's, or the one our copy is from."""
    return hm(late["t"], tz, True) if late and late["shown"] else checked


def late_html(late, agency, link, site, tz, what="report", cls="verdict__stale"):
    """One sentence when an agency's feed did not arrive: what the page shows instead, from when, and where to look."""
    if not late:
        return ""
    now = f"{agency}\u2019s {what} did not load at our {hm(REPORTS.fetched, tz)} check"
    if late["shown"]:
        text = f"{now}. This is what it said at {hm(late['t'], tz)}; it may have changed since"
    else:
        text = now + ", so we can\u2019t say what it is now" + (f" (last loaded {hm(late['t'], tz)})" if late["t"] else "")
    return f'<p class="{cls}">{e(text)}. Check <a href="{link}">{e(site)}</a>.</p>'


def late_tag(late, agency, tz, zone=False, what="report"):
    """The same for a board row. zone: road rows outside Pacific time name theirs (pass rows get it from zoned()). what:
    'data' for ODOT Ohio, which publishes no report."""
    if not late:
        return ""
    text = (f"As of our {hm(late['t'], tz, zone)} check; {agency}\u2019s {what} has not loaded since" if late["shown"] else
            f"{agency}\u2019s {what} did not load at this check")
    return f'<span class="pass-row__stale">{e(text)}</span>'


def load_run_json(run_dir, name):
    if REPORTS and run_dir == REPORTS.run_dir and name in reports.SHAPE:
        return REPORTS.get(name)
    try:
        with open(os.path.join(run_dir, name)) as f:
            return json.load(f)
    except Exception:
        return None


def parse_ms_date(s):
    """WSDOT '/Date(1764100000000-0800)/' -> aware datetime."""
    m = re.search(r"(\d{10,13})", str(s or ""))
    return datetime.fromtimestamp(int(m.group(1)) / 1000, timezone.utc) if m else None


def wsdot_status(run_dir, name, route):
    for r in load_run_json(run_dir, "wsdot_pass_reports.json") or []:
        if " ".join((r.get("MountainPassName") or r.get("PassName") or "").split()).lower() != name.lower():
            continue
        restr = []
        for k in ("RestrictionOne", "RestrictionTwo"):  # Traveler API shape
            if isinstance(r.get(k), dict) and r[k].get("RestrictionText"):
                restr.append((r[k].get("TravelDirection", ""), r[k]["RestrictionText"]))
        for d, m in (("TravelDirection1", "PublicMessage1"), ("TravelDirection2", "PublicMessage2")):  # public layer
            if r.get(m):
                restr.append((r.get(d, ""), r[m]))
        temp = r.get("TemperatureInFahrenheit")
        said = wa_alerts.pass_report(r.get("RoadCondition"), restr, route)
        if said["closed"] and not said["shut"]:  # the closure is in the restrictions only: "Pass Closed" for one direction or both
            said["shut"] = "; ".join(dict.fromkeys(t.strip(" .") for _, t in restr if re.search(r"\bclos", t, re.I)))
        return {
            "road": said["road"], "said": said, "label": f'Closed {said["way"]}' if said["closed"] and said["way"] else None,
            "weather": (r.get("WeatherCondition") or r.get("Weather") or "").strip(),
            "temp": f"{temp}°F" if isinstance(temp, (int, float)) and temp < 200 else "",
            "restrictions": restr,
            "updated": parse_ms_date(r.get("DateUpdated")),
        }
    return None


def cc_places(rows):
    """Where each chain control on a pass page's highway is, strictest first: "R-2 at 12 places, from Nyack to Floriston; R-1 at Colfax
    and Alta". Places, not checkpoints: the road pages count each direction. A rule for one direction only says so: at the first controls on Donner
    (2026-12-20 18:13 PST) R-3 was eastbound from Kingvale to Truckee and R-2 westbound over the same stretch. The page read I-80 from Applegate to Reno and quoted R-1's and R-2's sentences one after the other, without a place."""
    out, seen = [], set()
    for code in reversed(CC_RULES):
        on = {(_num(r[4].get("milepost")) or 0, cc_short(cc_where(r[4])), r[4].get("direction")) for r in rows if r[0] == code and r[2] != "closed"} - seen
        seen |= on  # a sign Caltrans lists twice, with two rules: the stricter one
        ways = {x[2] for x in on}
        on = sorted({x[:2] for x in on})
        names = list(dict.fromkeys(n for _, n in on))
        if not names:
            continue
        way = cc_way(DIRS.get(d) for d in ways)
        out.append(("R-1 for trucks and trailers" if code == "R-1 MODIFIED" else code) + (f" {way}" if way else "") + (
            cc_at(names) if len(names) < 3 else f" at {len(names)} places, from {names[0]} to {names[-1]}" if on[0][0] else f" at {len(names)} places"))
    return "; ".join(out)


def cc_truck_at(locs):
    """Where a truck rule stands, for a pass page: "Eastbound at Applegate", "At Eagle Lakes (westbound) and Mogul (eastbound)",
    "At 10 places, from Drum to Truckee (both directions)". On 2026-12-22 Donner's page listed "Truck chain requirements are maximum ..."
    and "... minimum ..." one under the other with no place: MAX stood at the summit signs, MIN only westbound at Eagle Lakes."""
    on = sorted({(_num(l.get("milepost")) or 0, cc_short(cc_where(l)), DIRS.get(l.get("direction", ""), "")) for l in locs})
    names = list(dict.fromkeys(n for _, n, _ in on))
    names = [n.title() if n.isupper() else n for n in names]
    dirs = {d for _, _, d in on}
    way = cc_way(dirs)
    if way:
        at = cc_at([cc_where(l) for l in sorted(locs, key=lambda l: _num(l.get("milepost")) or 0)]) if len(names) < 3 else (
            f" at {len(names)} places, from {names[0]} to {names[-1]}" if on[0][0] else f" at {len(names)} places")
        return way[:1].upper() + way[1:] + at
    if len(names) < 3:
        each = {}
        for _, n, d in on:
            each.setdefault(n.title() if n.isupper() else n, []).append(d)
        spots = [n + (f" ({cc_way(ds)})" if cc_way(ds) else " (both directions)" if len({d for d in ds if d}) > 1 else "") for n, ds in each.items()]
        return "At " + " and ".join(spots)
    span = f", from {names[0]} to {names[-1]}" if on[0][0] else ""
    return f"At {len(names)} places{span}" + (" (both directions)" if len({d for d in dirs if d}) > 1 else "")


def cc_rule_ways(rows):
    """A pass page's headline when its two directions have different strictest chain controls: "Chain controls R-3 eastbound, R-2
    westbound", or "Chain controls R-2 westbound" when the other direction's checkpoints have none. At Donner's first controls
    (2026-12-20 18:13 PST: R-3 eastbound, R-2 westbound over the same stretch) a headline "Chain controls R-3" read as both ways.
    None when both directions have the same rule, or a rule row names no single direction ('*' or empty), or the list does not
    have checkpoints in exactly two directions (a checkpoint Caltrans lists one way only says nothing of the other)."""
    present, strict = set(), {}
    for code, _, lv, _, loc in rows:
        way = DIRS.get(loc.get("direction"))
        if code in CC_RULES and lv != "closed":
            if not way:
                return None
            strict[way] = max(strict.get(way, code), code, key=CC_RULES.index)
        if way:
            present.add(way)
    if len(present) != 2 or not strict or (len(strict) == 2 and len(set(strict.values())) == 1):
        return None
    parts = sorted(strict.items(), key=lambda x: (-CC_RULES.index(x[1]), x[0]))
    return "Chain controls " + ", ".join(f'{CC_KIND[k].removeprefix("Chain controls ")} {way}' for way, k in parts)


def caltrans_status(route, cc_rows, near=None):
    """near = (lat, lon, km): only chain-control points within km of the summit (passes on long routes like I-5)."""
    def close(c):
        if not near:
            return True
        try:
            la, lo = float(c["location"]["latitude"]), float(c["location"]["longitude"])
        except (KeyError, ValueError):
            return False
        return km(near[0], near[1], la, lo) <= near[2]
    pts = [c["cc"] for c in cc_rows if c["cc"]["location"]["route"] == route and c["cc"]["inService"] == "true"
           and close(c["cc"])]
    if not pts:
        return None
    rows = [(*cc_read(p), p["location"]) for p in pts]
    active = [r for r in rows if r[2] in ("closed", "snowice", "caution")]
    none = [r for r in rows if r[0] == "R-0"]
    rules = [r[0] for r in rows if r[0] in CC_RULES and r[2] != "closed"]
    cc_top = max(rules, key=CC_RULES.index, default="")
    pick = [w for _, w in sorted({(CC_LEVELS.index(r[2]), r[1]) for r in active if r[0] not in rules or r[0] == cc_top})] or [r[1] for r in none[:1]]  # "Closed to traffic." first; anything else (a garbled row) says nothing we can repeat
    # Caltrans names the control, not the road surface: say "Chain controls R-2", never "Snow or ice on the road"
    top = max((r for r in active if r[2] == min((x[2] for x in active), key=CC_LEVELS.index)), key=lambda r: CC_CODES.get(r[0], (0, 0, 2))[2], default=None)
    label = (top[3] if top and top[2] != "closed" else None if top else "No chain controls now" if none else None)
    if top and top[0] in CC_RULES and top[2] != "closed":
        label = cc_rule_ways(rows) or label
    if top and (top[3] in CC_STOP or (top[2] == "caution" and top[0] != "W")):
        held = [r[4] for r in active if r[3] == top[3]]
        label = cc_held(label, cc_way(DIRS.get(x.get("direction")) for x in held)) + cc_at([cc_where(x) for x in held])
    # where traffic is closed, held, escorted or metered: a checkpoint 40 miles from the summit counts, so the page must name it
    stops = {}
    for code, words, lv, kind, loc in active:
        if lv == "closed" or kind in CC_STOP or (lv == "caution" and code != "W"):
            spot = cc_where(loc)
            spot = (spot.title() if spot.isupper() else spot) + (f" ({d})" if (d := DIRS.get(loc.get("direction", ""))) else "")
            stops.setdefault((CC_LEVELS.index(lv), -CC_CODES.get(code, (0, 0, 2))[2], kind, words), []).append(spot)
    # rules for trucks only (screening, held, turned around): their own line, as on the road pages, and they never colour the pass
    trucks = {}
    for r in rows:
        if r[0] in CC_TRUCKS and r[1]:
            trucks.setdefault(r[1], []).append(r[4])
    return {"road": " ".join(pick), "weather": "", "temp": "", "restrictions": [("Trucks", f"{cc_truck_at(locs)}: {cc_truck_words(t, route)}")
                                                                               for t, locs in sorted(trucks.items())],
            "updated": None, "chain_points": sum(r[0] != "W" for r in active), "label": label,
            "cc_top": cc_top, "cc_watch": next((r[1] for r in active if r[0] == "W"), ""),
            "cc_rule": next((r[1] for r in rows if cc_top and r[0] == cc_top and r[2] != "closed"), ""), "cc_places": cc_places(rows), "cc_none": none[0][1] if none else "",
            "cc_stops": [(cc_held(k[2], cc_way(next((d for d in DIRS.values() if x.endswith(f"({d})")), "") for x in v)), k[3], list(dict.fromkeys(v)))
                         for k, v in sorted(stops.items())],
            "level": top[2] if top else "clear" if none else "unknown"}


CC_LEVELS = ["closed", "snowice", "caution"]  # worst first


def count_of(n, noun, plural=None):
    """'1 more route', '3 more routes': a count with its noun in the right number (hubs said '1 more routes', 'all 1 segment')."""
    return f"{n} {noun if n == 1 else plural or noun + 's'}"


def txt(v):
    """Feed fields are sometimes a string, sometimes a list of strings."""
    if isinstance(v, list):
        return ", ".join(str(x).strip() for x in v if x)
    return str(v or "").strip()


OTHER_HAZARD = re.compile(r"(animals on roadway|rock ?fall|falling rocks?|slides?|high winds?|fog)", re.I)


def split_special(special):
    """Idaho 511 puts every special condition in one comma list ("Animals on Roadway, Snow Chains Recommended"), so the
    answer to "Do I need chains?" quoted the animals too. Chain wording and the hazards we know become two entries, both as
    published; a list with any other words stays whole, so a chain rule never loses a condition attached to it."""
    parts = [t.strip() for t in special.split(",") if t.strip()]
    hazards = [t for t in parts if OTHER_HAZARD.fullmatch(t)]
    rest = [t for t in parts if t not in hazards]
    if not hazards or not any(re.search(r"chain|traction", t, re.I) for t in rest):
        return [special] if special else []
    return [", ".join(rest), ", ".join(hazards)]


def idaho_status(run_dir, p):
    """Nearest Idaho 511 road-condition segment on the pass's highway, within 3 km of the summit."""
    rows = load_run_json(run_dir, "idaho_winterroads.json")
    if not rows:
        return None
    best = None
    for r in rows:
        if norm_route(r.get("RoadwayName")) != norm_route(p["route"]):
            continue
        for line in r.get("EncodedPolyline") or []:
            pts = decode_polyline(line)
            for a, b in zip(pts, pts[1:]):
                d = seg_km(p["lat"], p["lon"], a, b)
                if best is None or d < best[0]:
                    best = (d, r)
    if not best or best[0] > 3:
        return None
    r = best[1]
    road = txt(r.get("Overall Status"))
    if road.lower() in ("", "no report"):
        return None
    special = txt(r.get("Special Conditions"))
    restr = [("Special conditions", t) for t in split_special(special)]
    where = r.get("LocationDescription", "")
    seg = re.split(r"\s+from\s+MP\b", where, maxsplit=1)[0].strip()
    return {"road": road, "weather": txt(r.get("Weather Conditions")), "temp": "",
            # Idaho 511 has no page per pass; its road-conditions list filtered to this segment is the closest (owner 2026-11-30)
            "link": "https://511.idaho.gov/roadconditions?search=" + quote(seg) if seg else None,
            "restrictions": restr, "where": where,
            "updated": datetime.fromtimestamp(r["LastUpdated"], timezone.utc) if r.get("LastUpdated") else None}


def odot_lookup(meta, lst, key, val, out="desc"):
    """ODOT RW/Metadata code list lookup (e.g. road-cond-id -> 'Bare Pavement')."""
    for x in meta.get(lst, []):
        if str(x.get(key)) == str(val).split(".")[0]:
            return next((v for k, v in x.items() if k.endswith(out)), "")
    return ""


SNOW_DEPTH_MAX = 150  # inches: more than 12 feet beside the road is far likelier a slip of the keyboard


def dot_typo(depth):
    """ODOT's crews type these numbers: Tollgate went from 32 in to 236 in overnight (2026-12-19), and we showed it as a fact."""
    return f"Not clear: ODOT\u2019s report says {depth}, which may be a typing mistake"


def odot_report(r, meta):
    """One ODOT road & weather report -> status dict (None when it says nothing: no report and no restriction)."""
    road = odot_lookup(meta, "road-condition-list", "road-cond-id", r.get("road-conditions", {}).get("road-cond-id"))
    weather = odot_lookup(meta, "weather-condition-list", "weather-id", r.get("weather-conditions", {}).get("weather-id"))
    restr = []
    drive = odot_lookup(meta, "driving-restriction-list", "restriction-id", r.get("driving-restriction", {}).get("restriction-id"))
    if drive and not re.search(r"no restriction", drive, re.I):
        restr.append(("Chains and tires", drive))
    cv = r.get("commercial-vehicle-restriction", {}).get("restriction-type") or ""
    if cv and not re.search(r"no restriction", cv, re.I):
        restr.append(("Trucks", cv))
    if txt(r.get("comments")):
        restr.append(("Notes", txt(r.get("comments"))))
    if isinstance(r.get("adjacent-snow-depth"), (int, float)) and r["adjacent-snow-depth"] > 0:
        depth = f'{r["adjacent-snow-depth"]:g} in'
        restr.append(("Snow beside the road", dot_typo(depth) if r["adjacent-snow-depth"] > SNOW_DEPTH_MAX else depth))
    try:
        updated = datetime.fromisoformat(r["entry-time"])
    except Exception:
        updated = None
    try:
        expired = datetime.fromisoformat(r["expiry-time"]) < datetime.now(timezone.utc)
    except Exception:
        expired = False
    if not road or re.fullmatch(r"(no report|none|n/?a)", road.strip(), re.I):
        if not restr:
            return None
    return {"road": road, "weather": "" if re.match(r"no report", weather or "", re.I) else weather,
            "temp": "", "restrictions": restr, "where": r.get("location", {}).get("location-name", "").title(),
            "updated": updated, "expired": expired}


def odot_ends(r):
    loc = r.get("location", {})
    a = (loc.get("start-location", {}).get("start-lat"), loc.get("start-location", {}).get("start-long"))
    b = (loc.get("end-location", {}).get("end-lat"), loc.get("end-location", {}).get("end-long"))
    return a, b


ODOT_DIRS = {"EB": "eastbound", "WB": "westbound", "NB": "northbound", "SB": "southbound"}


def odot_name(r):
    """('SISKIYOU SUMMIT', 'northbound') for 'SISKIYOU SUMMIT NB'; the second is '' for a report on both directions."""
    name = (r.get("location", {}).get("location-name") or "").strip()
    m = re.search(r"\s+(EB|WB|NB|SB)$", name)
    return (name[:m.start()], ODOT_DIRS[m.group(1)]) if m else (name, "")


def odot_place(name):
    """ODOT's capitals in readable case: 'TROUTDALE - CASCADE LOCKS' -> 'Troutdale to Cascade Locks'."""
    return name.title().replace(" - ", " to ").replace(" To ", " to ")


def odot_both(rows, meta):
    """One status from ODOT's report on a section, or from its two when it writes one per direction (Siskiyou, Meacham, Tollgate,
    Sexton to Stage Pass). Until 2026-12-18 a pass page showed only one of the two. Same words: said once, with the older of
    the two update times. Different words: both, the worse first, each with its direction."""
    got = []
    for r in rows:
        st, (name, dirn) = odot_report(r, meta), odot_name(r)
        if st:
            got.append(dict(st, where=odot_place(name), dir=dirn))
    if not got:
        return None
    got.sort(key=lambda s: LEVEL_ORDER.index(classify(s)))
    if len(got) == 1:  # the other direction has no report (or ODOT writes only one): name the direction this one is for
        one = got[0]
        return dict(one, where=one["where"] + (f" ({one['dir']})" if one["dir"] else ""))

    def both(vals):
        """'A' when every direction says the same, else 'A (eastbound); B (westbound)'; a direction that says nothing is left out."""
        if len(set(vals)) == 1:
            return vals[0]
        return "; ".join(f"{v.rstrip('.')} ({s['dir']})" for v, s in zip(vals, got) if v)
    said = [dict(s["restrictions"]) for s in got]
    keys = list(dict.fromkeys(k for s in got for k, _ in s["restrictions"]))
    roads = ["" if re.fullmatch(r"(no report|none|n/?a)", s["road"].strip(), re.I) else s["road"] for s in got]
    ups = [s["updated"] for s in got if s["updated"]]
    return dict(got[0], road=both(roads) if any(roads) else got[0]["road"], weather=both([s["weather"] for s in got]),
                restrictions=[(k, both([d.get(k, "") for d in said])) for k in keys],
                updated=min(ups) if len(ups) == len(got) else None, expired=any(s["expired"] for s in got))


def odot_status(run_dir, p):
    """Nearest ODOT TripCheck road & weather report on the pass's highway, within 10 km (both directions of it)."""
    data = load_run_json(run_dir, "odot_rw_reports.json") or {}
    meta = (load_run_json(run_dir, "odot_rw_metadata.json") or {}).get("road-weather-items", {})
    best, on_route = None, []
    for r in data.get("road-weather-reports", []):
        loc = r.get("location", {})
        if norm_route(loc.get("route-id")) != norm_route(p.get("odot_route") or p["route"]):
            continue
        a, b = odot_ends(r)
        if None in a + b:
            continue
        on_route.append(r)
        d = seg_km(p["lat"], p["lon"], a, b)
        if best is None or d < best[0]:
            best = (d, r)
    if not best or best[0] > 10:
        return None
    name, dirn = odot_name(best[1])
    return odot_both([best[1]] + [r for r in on_route if r is not best[1] and dirn and odot_name(r)[0] == name and odot_name(r)[1]], meta)


def odot_segments(run_dir, c):
    """Every ODOT road & weather report on the corridor's route (Q20a), in milepost order, eastbound (northbound) first.
    Wording as ODOT publishes it: road condition, then the chain/tire restriction."""
    data = load_run_json(run_dir, "odot_rw_reports.json") or {}
    meta = (load_run_json(run_dir, "odot_rw_metadata.json") or {}).get("road-weather-items", {})
    rows = []
    for r in data.get("road-weather-reports", []):
        loc = r.get("location", {})
        if norm_route(loc.get("route-id")) != norm_route(c["route"]):
            continue
        try:
            m1 = float(loc.get("start-location", {}).get("start-milepost"))
            m2 = float(loc.get("end-location", {}).get("end-milepost"))
        except (TypeError, ValueError):
            continue
        name, dirn = odot_name(r)
        st = odot_report(r, meta)
        lv = classify(st)
        road = (st or {}).get("road") or ""
        if re.fullmatch(r"(no report|none|n/?a)", road.strip(), re.I):
            road = ""
        chains = next((t for k, t in (st or {}).get("restrictions", []) if k == "Chains and tires"), "")
        cond = "; ".join(x for x in (road, chains) if x) or "No report"
        # the road surface alone, so the tally can count surface and chain rule separately (one report can carry both)
        surface = classify({"road": road, "restrictions": []}) if road else "unknown"
        road_kind = (road[:1].upper() + road[1:].lower()) if road else "No report"
        kind = rule_kind(chains) if chains and (lv == "caution" or lv != surface) else road_kind
        lons = [x for x in (odot_ends(r)[0][1], odot_ends(r)[1][1]) if isinstance(x, (int, float))]
        rows.append({"mp": min(m1, m2), "mp2": max(m1, m2), "dir": dirn, "where": odot_place(name),
                     "lon": min(lons) if lons else 0.0,
                     "cond": cond, "kind": kind, "lv": lv, "surface": (surface, road_kind), "chains": chains, "expired": bool((st or {}).get("expired")),
                     "updated": (st or {}).get("updated")})
    if c.get("order") == "west-east":  # ODOT mileposts restart on each state highway along the route (US 26)
        return sorted(rows, key=lambda r: (r["lon"], r["dir"] != "eastbound"))
    return sorted(rows, key=lambda r: (r["mp"], r["dir"] not in ("eastbound", "northbound")))


STALE_HOURS = 12  # an official report older than this is flagged "old report" (DOTs can leave one up for days)
IDAHO_STALE_H = 12  # an Idaho 511 segment report older than this is flagged on corridor pages


def idaho_place(desc):
    """Idaho 511's segment description -> (its own words with "/" as "to", (first, last milepost) or None)."""
    desc = (desc or "").strip()
    mm = re.search(r"(?:\bfrom\s+)?\bMP\s*([\d.]+)\s+to\s+MP\s*([\d.]+)", desc, re.I)
    return (re.sub(r"\s*/\s*", " to ", desc[:mm.start() if mm else None].strip(" ,")),
            (float(mm.group(1)), float(mm.group(2))) if mm else None)


def idaho_segments(run_dir, c):
    """Every Idaho 511 road-condition segment on the corridor's route (Q20a, e.g. I-84), in milepost order.
    Wording as published: overall status, then special conditions. Segment names keep ITD's own words ("/" -> "to")."""
    rows = []
    for r in load_run_json(run_dir, "idaho_winterroads.json") or []:
        if norm_route(r.get("RoadwayName")) != norm_route(c["route"]):
            continue
        name, mp = idaho_place(r.get("LocationDescription"))
        if not mp:
            continue
        m1, m2 = mp
        road = txt(r.get("Overall Status"))
        if re.fullmatch(r"(no report|none|n/?a)?", road.strip(), re.I):
            road = ""
        special = txt(r.get("Special Conditions"))
        st = {"road": road, "restrictions": [("Special conditions", special)] if special else []}
        lv = classify(st) if (road or special) else "unknown"
        cond = "; ".join(x for x in (road, special) if x) or "No report"
        updated = datetime.fromtimestamp(r["LastUpdated"], timezone.utc) if r.get("LastUpdated") else None
        rows.append({"mp": min(m1, m2), "mp2": max(m1, m2), "dir": "", "where": name, "lon": 0.0,
                     "cond": cond, "kind": kind_words(road, [special] if special else [], lv) or special or "No report",
                     "lv": lv, "updated": updated,
                     "expired": bool(updated and (datetime.now(timezone.utc) - updated).total_seconds() > IDAHO_STALE_H * 3600)})
    return sorted(rows, key=lambda r: (r["mp"], r["mp2"]))


def wsdot_alert_rows(run_dir, c):
    """WSDOT Travel Center alerts on the corridor's route (public TravelInfoRoadAlerts layer), west to east."""
    data = load_run_json(run_dir, "wsdot_road_alerts.json") or {}
    rows = []
    for f in data.get("features") or []:
        a, g = f.get("attributes") or {}, f.get("geometry") or {}
        if norm_route(a.get("Road")) != norm_route(c["route"]):
            continue
        ms, way = a.get("LastModifiedDate"), txt(a.get("RoadDirection"))
        msg, closed = wa_alerts.plain(txt(a.get("HeadlineMessage"))), a.get("RoadClosedFlag") == 1
        if (not closed and txt(a.get("EventCategoryTypeDescription")) == "Incident" and txt(a.get("EventCategoryDescription")) not in wa_alerts.REPORT_CATS + wa_alerts.SKIP_CATS
                and isinstance(ms, (int, float)) and (REPORTS.fetched - datetime.fromtimestamp(ms / 1000, timezone.utc)).total_seconds() <= wa_alerts.TOP_HOURS * 3600
                and (says := wa_alerts.closed_words(msg, c["route"]))):  # WSDOT's words close the road, its flag does not
            closed, way = True, "Both Directions" if re.search(r"\bboth directions\b", says, re.I) else way
        rows.append({"cat": txt(a.get("EventCategoryDescription")), "type": txt(a.get("EventCategoryTypeDescription")), "dir": way,
                     "msg": msg, "closed": closed,
                     "lon": g.get("x") if isinstance(g.get("x"), (int, float)) else 0.0,
                     "lat": g.get("y") if isinstance(g.get("y"), (int, float)) else 0.0,
                     "updated": datetime.fromtimestamp(ms / 1000, timezone.utc) if isinstance(ms, (int, float)) else None})
    return sorted(rows, key=lambda r: route_pos(c, r))


def route_pos(c, r):
    """Sort key along the corridor. Default west to east by longitude (I-90). A route that bends (I-82 runs north-west to
    south-east, then south) lists "route_mp": [[mp, lat, lon], ...] taken from WSDOT's own camera and pass positions; a row
    then sorts by the milepost of the nearest of those points (then longitude). WSDOT rows carry no mileposts themselves."""
    pts = c.get("route_mp")
    if not pts or not r.get("lat"):
        return (r["lon"], 0)
    mp = min(pts, key=lambda p: (p[1] - r["lat"]) ** 2 + ((p[2] - r["lon"]) * 0.69) ** 2)[0]  # 0.69 ~ cos(46 deg)
    return (mp, r["lon"])


WSDOT_REPORT_CATS = ("Road Report", "Pass Report")  # condition reports; every other category is listed as an alert


def wsdot_old(t):
    """True for a WSDOT report a pass page would call old (Satus, 22 hours on 2026-12-17): the road pages say so too."""
    return bool(t and (datetime.now(timezone.utc) - t).total_seconds() >= STALE_HOURS * 3600)


def end_marks(t):
    """WSDOT's hand-typed road report without a stray mark at its end: "The road is bare and wet/" and "... wet," (I-90, 2026-12-20)
    stood in the counts as two more kinds of road beside "bare and wet". A full stop stays."""
    return re.sub(r"[\s,;:/\\-]+$", "", t)


def wsdot_segments(run_dir, c):
    """WSDOT's own condition reports on the corridor (Q20a, /roads/i-90-washington/): the mountain pass report for each pass
    on the route (c["wsdot_passes"]: [{name, where, lon}]) plus every "Road Report" alert on the route, west to east.
    Wording as WSDOT publishes it ("I-90 FROM RITZVILLE TO SR 904: The road is bare and wet.")."""
    rows = []
    for wp in c.get("wsdot_passes", []):
        st = wsdot_status(run_dir, wp["name"], c["route"])
        if not st:
            continue
        pairs = [(d, t) for d, t in st.get("restrictions", []) if t]
        if len(pairs) == 2 and pairs[0][0] and pairs[1][0] and pairs[0][0] != pairs[1][0] and pairs[0][1].strip() == pairs[1][1].strip():
            pairs = [("Both directions", pairs[0][1])]  # said once, as on the pass page
        restr = [f"{d}: {t}" if d else t for d, t in pairs]
        road = (st.get("road") or "").strip()
        bare = road[:-1] if road.endswith(".") else road  # WSDOT ends some reports with a full stop: no "places.; Eastbound"
        cond = re.sub(r"\.(?=; )", "", "; ".join(x for x in [bare if restr else road] + restr if x)) or "No report"
        lv, said = classify(st), st["said"]
        texts = [t.strip().rstrip(".") for _, t in st.get("restrictions", []) if t and t.strip()]
        # counted on its own, as ODOT's is: I-90's row and counts said only "Compact snow and ice" while Snoqualmie required chains
        chains = "" if said["closed"] or not chain_answer(texts) else texts[0] if len(set(texts)) == 1 else "; ".join(restr)
        road_said = said["surface"] or bare
        kind = (f'{st["label"] or "Closed"} at {wp["where"].split(" (")[0]}' if said["closed"] else  # not WSDOT's whole paragraph
                kind_words(road_said, [rule_kind(chains)] if chains else texts, lv) or (rule_kind(chains) if chains else "No report"))
        surface = (classify({"road": road_said, "restrictions": [], "said": said}),
                   road_said[:1].upper() + road_said[1:].lower() or "No report") if chains else (lv, kind)
        rows.append({"mp": None, "mp2": None, "dir": "", "where": wp["where"], "lon": wp["lon"], "lat": wp.get("lat", 0.0), "cond": cond,
                     "kind": kind, "lv": lv, "chains": chains, "surface": surface, "note": "" if said["quiet"] else said["note"],
                     "updated": st.get("updated"), "expired": wsdot_old(st.get("updated"))})
    for r in wsdot_alert_rows(run_dir, c):
        if r["cat"] not in WSDOT_REPORT_CATS:
            continue
        m = re.match(r"\s*\S+\s+\S+\s+(FROM\s+.+?|[A-Z][^:]*?)\s*:\s*(.+)$", r["msg"])
        where, cond = (m.group(1), m.group(2)) if m else ("", r["msg"])
        cond = end_marks(cond)
        where = re.sub(r"\b([A-Z][A-Z ]+)\b", lambda x: x.group(1).title(), where)
        where = re.sub(r"\b(SR|US|I)[ -]?(\d+)\b", lambda x: {"sr": "SR ", "us": "US ", "i": "I-"}[x.group(1).lower()] + x.group(2),
                       where, flags=re.I)
        where = re.sub(r"\b(From|To|The)\b", lambda x: x.group(1).lower(), where)
        where = where[:1].upper() + where[1:]
        st = {"road": cond, "restrictions": [], "said": wa_alerts.pass_report(cond, [], c["route"])}
        lv = classify(st)
        kind = re.sub(r"^the (?:road|roads|roadway) (?:is|are)\s+", "", cond.rstrip(". "), flags=re.I)
        rows.append({"mp": None, "mp2": None, "dir": "" if r["dir"] == "Both Directions" else r["dir"].lower(),
                     "where": where or c["route"], "lon": r["lon"], "cond": cond,
                     "kind": (kind[:1].upper() + kind[1:]) if kind else "No report", "lv": lv, "chains": "",
                     "surface": (lv, (kind[:1].upper() + kind[1:]) if kind else "No report"),
                     "updated": r["updated"], "expired": wsdot_old(r["updated"]), "lat": r["lat"]})
    return sorted(rows, key=lambda r: route_pos(c, r))


ND_STALE_H = 18  # NDDOT updates segments 5 a.m. to 10 p.m. Central; older than this means a report was missed
ND_TZ = ZoneInfo("America/Chicago")  # NDDOT EditTime/ModifyTime carry no zone; they track Central time (11-30 check)
# NDDOT requires this in the description of any map or app built on its feeds (Web Map Services page).
ND_ASIS = "NDDOT data is provided as-is and without liability from the NDDOT."
# OWNER D46: MnDOT's disclaimer on every Minnesota page and /sources/ (dot.state.mn.us/information/disclaimer.html, read
# 2026-12-22: "The user accepts the data “as is” and assumes all risks associated with its use", "MnDOT does not warrant the
# information against errors, omissions or deficiencies of any kind"). Its linking terms: never imply MnDOT endorses us.
MN_ASIS = ("MnDOT makes its road-condition and camera information available “as is” and does not warrant it against errors, "
           "omissions or deficiencies of any kind; you use it at your own risk. Conditions Now is not affiliated with or "
           "endorsed by MnDOT, and takes down Minnesota pages at once if MnDOT asks.")
# Served-copy width per source: NDDOT stills are 1920x1080 (~300 KB each, 9 on /roads/i-94-north-dakota/ = ~2.7 MB) and
# its terms allow ETL use; pages show them at 640 px. Not for sources whose terms say "unmodified" (MDT) or not read yet.
MIRROR_MAX_W = {"nd-rcrs": 960, "ohgo": 960, "az511": 960}  # az511: 1920x1080, ~425 KB  # ODOT Ohio: up to 2560x1920, public domain (OHGO terms)


def shrink_jpeg(src, dst, max_w, quality=80):
    """Write src to dst scaled to max_w wide when it is wider. False (caller copies as-is) when narrower, when Pillow
    is missing or the file can't be read, so a resize problem never costs a camera."""
    try:
        from PIL import Image
        with Image.open(src) as im:
            if im.width <= max_w:
                return False
            h = round(im.height * max_w / im.width)
            im.convert("RGB").resize((max_w, h), Image.LANCZOS).save(dst, "JPEG", quality=quality, optimize=True,
                                                                     progressive=True)
        return True
    except Exception as ex:
        print(f"resize failed for {src}: {type(ex).__name__}: {ex}")
        return False


def nd_time(v):
    try:
        return datetime.fromisoformat(str(v)[:19]).replace(tzinfo=ND_TZ)
    except Exception:
        return None


def nd_level(text, category):
    """NDDOT condition wording (legend: Closed / Blocked, No Travel Advised, Ice / Compacted Snow, Snow Covered,
    Scattered Snow Drifts, Frost, Wet / Slush, Seasonal / Good) -> status level. Green = NDDOT's "Seasonal / Good"."""
    t = text.lower()
    if re.search(r"\bclosed\b|blocked|no travel advised|travel (is )?not advised", t):
        return "closed"  # the hub already counts No Travel Advised with closures, and so does Iowa's Travel Not Advised
    if re.search(r"travel advised|snow|\bice\b|icy|frost|drift|slush", t):
        return "snowice"
    if re.search(r"\bwet\b", t) or WATER_WORDS.search(t):
        return "caution"
    if category == "Green" or "seasonal" in t:
        return "clear"
    return "unknown"


# Q40: NDDOT's map legend, most severe first (Closed / Blocked, No Travel Advised, Ice / Compacted Snow, Snow Covered,
# Scattered Snow Drifts, Frost, Wet / Slush, Seasonal / Good). Key, words on the hub, pattern on NDDOT's main condition.
ND_CLASSES = [("closed", "closed or blocked", r"closed|blocked"), ("notravel", "no travel advised", r"no travel"),
              ("ice", "ice or compacted snow", r"\bice\b|icy|compacted"),
              ("snow", "snow, drifts, frost or slush", r"snow|drift|frost|slush"), ("wet", "wet", r"\bwet\b"),
              ("normal", "seasonal / good", r"seasonal|good")]


# The same legend as a worst-first order for lists (hot_rank: 0 closed, 1 no travel advised, from 2 the agency's snow and ice).
ND_RANK = [r"\bice\b|icy|compacted", r"\bsnow\b(?!.*drift)", r"drift", r"frost", r"slush|\bwet\b"]


def nd_rank(main):
    """NDDOT's main condition -> its place in the legend, 2 (ice) to 6 (slush, wet); 7 when it says nothing we can place."""
    return next((2 + i for i, pat in enumerate(ND_RANK) if re.search(pat, main or "", re.I)), 7)


def nd_mp(v):
    """NDDOT milepost as a float; 0 when missing or not a number (a bad value never stops the build)."""
    try:
        return float(v or 0)
    except (TypeError, ValueError):
        return 0.0


def nd_class(main):
    """NDDOT's main condition for one segment -> ND_CLASSES key ('unknown' when it says nothing we can place)."""
    return next((k for k, _, pat in ND_CLASSES if re.search(pat, main or "", re.I)), "unknown")


def nd_cond(r):
    """One NDDOT segment's wording as published (condition, extent, second condition, visibility, precipitation, speeds,
    comment) -> (text, main condition, level)."""
    main = txt(r.get("CondDesc") or r.get("ConditionDesc"))
    ext = txt(r.get("CondExtent"))
    parts = [main + (f" ({ext.lower()})" if ext and ext != "None" else "")] if main else []
    sec = txt(r.get("CondSecDesc"))
    if sec and sec != main and sec != "None":
        parts.append(f"also {sec[:1].lower() + sec[1:]}")
    for lab, k in (("Visibility", "VisiDesc"), ("Precipitation", "PrecipDesc")):
        v = txt(r.get(k))
        if v and v != "None":
            parts.append(f"{lab}: {v}")
    speeds = txt(r.get("TravelSpeeds"))
    if speeds and speeds != "Normal":
        parts.append(f"Travel speeds: {speeds}")
    if txt(r.get("Comment")) and txt(r.get("Comment")) != "None":
        parts.append(txt(r.get("Comment")))
    cond = "; ".join(parts) or "No report"
    return cond, main, (nd_level(cond, r.get("ConditionCategory")) if parts else "unknown")


def nd_statewide(run_dir, corridor_routes):
    """North Dakota hub: NDDOT's statewide picture from our slim copy of roads.json (collect.py keeps every segment that is
    not NDDOT's green "Seasonal / Good", plus a count of all segments in "cn_statewide") and alerts.json (all routes).
    Returns None when the copy predates the statewide summary."""
    d = load_run_json(run_dir, "nd_roads.json") or {}
    sw = d.get("cn_statewide")
    if not sw:
        return None
    now = datetime.now(timezone.utc)
    names = {"E": "eastbound", "W": "westbound", "N": "northbound", "S": "southbound"}
    rows, seen, counts = [], {}, {}
    cls, vis, slow, newest = {}, {}, 0, nd_time(sw.get("newest"))
    # Old segments per interstate, counted as its road page and board row count them (nd_segments: one row where both
    # directions say the same), so the hub's line and the board row under it give the same "N of M" (was per direction:
    # "I-94 (40 segments not updated since Dec 22)" over the board's "20 of 33").
    stale = {}
    for sh in corridor_routes or []:
        segs = nd_segments(run_dir, {"route": sh})
        if segs:
            stale[sh] = (sum(1 for x in segs if x["expired"]), len(segs))
    for f in d.get("features") or []:  # Q40 tally by NDDOT's own main condition (each direction counts, as NDDOT's total)
        r = f.get("properties") or {}
        k = nd_class(txt(r.get("CondDesc") or r.get("ConditionDesc")))
        cls[k] = cls.get(k, 0) + 1
        v = txt(r.get("VisiDesc"))
        if v and v != "None":
            vis[v] = vis.get(v, 0) + 1
        slow += txt(r.get("TravelSpeeds")) not in ("", "Normal", "None")
        t = nd_time(r.get("EditTime"))
        if t and not sw.get("newest") and t <= now + timedelta(hours=1):
            newest = max(newest, t) if newest else t
    total = int(sw.get("segments") or 0)
    cls["normal"] = max(0, total - sum(n for k, n in cls.items() if k != "normal"))  # collect.py drops calm segments
    for f in d.get("features") or []:
        r = f.get("properties") or {}
        cond, main, lv = nd_cond(r)
        if lv == "clear":
            continue
        counts[lv] = counts.get(lv, 0) + 1  # segments (each direction counts, as in NDDOT's total)
        route = re.sub(r"^(I|US|ND) (\w+)$", r"\1-\2", txt(r.get("HwyDesc"))) or "NDDOT route"
        # An undivided highway has one record (filed as E or N) for the whole road: "(eastbound)" would leave half of it out.
        # I-29 has a pair that NDDOT doesn't mark as one (its mileposts differ), so an interstate keeps its label.
        one_record = (r.get("BidirectionalPair") is False and txt(r.get("Direction")) in ("E", "N")
                      and not re.match(r"I-\d+$", route))
        a, b = txt(r.get("PublicFrom")), txt(r.get("PublicTo"))
        where = f"{a} to {b}" if a and b else re.sub(r"^\s*\S+\s*-\s*", "", txt(r.get("SegmentName")))
        key = (route, round(nd_mp(r.get("MPFrom")), 1), round(nd_mp(r.get("MPTo")), 1), cond)
        if key in seen:  # divided highways have a record per direction: one row, without a direction, when both say the same
            seen[key]["dir"] = ""
            continue
        rows.append({"route": route, "where": where, "cond": cond, "lv": lv, "updated": nd_time(r.get("EditTime")),
                     "dir": "" if one_record else names.get(txt(r.get("Direction")), ""), "mp": nd_mp(r.get("MPFrom")),
                     "mp2": nd_mp(r.get("MPTo")), "cls": nd_class(main), "rank": nd_rank(main)})
        seen[key] = rows[-1]
    order = ["closed", "snowice", "caution", "unknown", "clear"]
    num = lambda x: int(re.sub(r"\D", "", x) or 0)
    kind = {"I": 0, "US": 1, "ND": 2}
    rows.sort(key=lambda x: (order.index(x["lv"]), "no travel" in x["cond"].lower(), x["cls"] == "normal", x["rank"],
                             "also ice" not in x["cond"], kind.get(x["route"].split("-")[0], 3), "Travel speeds" not in x["cond"],
                             num(x["route"]), x["route"], x["mp"]))
    alerts = []
    for f in (load_run_json(run_dir, "nd_alerts.json") or {}).get("features") or []:
        a = f.get("properties") or {}
        until = nd_time(a.get("EffectiveUntil"))
        msg = " ".join(txt(a.get("Comment")).split())
        held = until and until < now and nd_still_closed(a, d.get("features"))
        if (until and until < now and not held) or re.search(r"rest area", msg, re.I):
            continue
        cat = txt(a.get("ConditionDesc")) or "Alert"
        route = re.sub(r"^(I|US|ND) (\w+)$", r"\1-\2", txt(a.get("HwyDesc")))
        where = txt(a.get("PublicFrom"))
        alerts.append({"route": route, "cat": cat, "dir": names.get(txt(a.get("Direction")), ""),
                       "closed": bool(re.search(r"closed|blocked", cat + " " + txt(a.get("MapIconID")), re.I)),
                       "msg": (f"{route}, {where}: " if where else f"{route}: " if route else "") + msg
                              + (f" ({nd_lapsed_words(until, ZoneInfo('America/Chicago'))}.)" if held else ""),
                       "updated": nd_time(a.get("ModifyTime"))})
    alerts.sort(key=lambda x: (not x["closed"], x["route"]))
    return {"total": total, "routes": int(sw.get("routes") or 0), "old": int(sw.get("old") or 0),
            "old_h": int(sw.get("old_h") or ND_STALE_H), "rows": rows, "alerts": alerts, "counts": counts,
            "cls": cls, "vis": vis, "slow": slow, "newest": newest, "stale": stale}


def nd_segments(run_dir, c):
    """Every NDDOT road-condition segment on the corridor's route (nd_roads.json, NDDOT's published GeoJSON), in milepost
    order. NDDOT publishes each segment once per direction; when both directions say the same, one row is shown."""
    now = datetime.now(timezone.utc)
    rows = []
    for f in (load_run_json(run_dir, "nd_roads.json") or {}).get("features") or []:
        r = f.get("properties") or {}
        if norm_route(r.get("HwyDesc")) != norm_route(c["route"]):
            continue
        cond, main, lv = nd_cond(r)
        name = re.sub(r"^\s*I-?\s?\d+\s*-\s*", "", txt(r.get("SegmentName"))) or c["route"]
        updated = nd_time(r.get("EditTime"))
        row = {"mp": float(r.get("MPFrom") or 0), "mp2": float(r.get("MPTo") or 0), "dir": txt(r.get("Direction")),
               "where": name, "lon": 0.0, "cond": cond, "kind": (main[:1].upper() + main[1:].lower()) if main else "No report",
               "lv": lv, "updated": updated, "hot": nd_rank(main),
               "expired": bool(updated and (now - updated).total_seconds() > ND_STALE_H * 3600)}
        rows.append(row)
    # NDDOT publishes most segments once per direction (sometimes with different names). Show the eastbound/northbound
    # row; show the other direction too, both labelled, only where its wording differs from the overlapping row.
    names = {"E": "eastbound", "W": "westbound", "N": "northbound", "S": "southbound"}
    prim = [r for r in rows if r["dir"] in ("E", "N")] or rows
    sec = [r for r in rows if r not in prim]
    out = [dict(r, dir="") for r in prim]
    for r in sec:
        ov = [(min(r["mp2"], p["mp2"]) - max(r["mp"], p["mp"]), i) for i, p in enumerate(prim)]
        best = max(ov, default=(0, None))
        if best[1] is not None and best[0] > 0 and prim[best[1]]["cond"] == r["cond"]:
            continue
        out.append(dict(r, dir=names.get(r["dir"], r["dir"].lower())))
        if best[1] is not None and best[0] > 0:
            p = prim[best[1]]
            out[best[1]]["dir"] = names.get(p["dir"], p["dir"].lower())
    rows = out
    return sorted(rows, key=lambda r: (r["mp"], r["mp2"], r["dir"]))


def nd_still_closed(a, roads):
    """An NDDOT closure alert past its own EffectiveUntil while NDDOT's road report still marks the same road and direction closed over
    its mileposts -> that segment's properties, else None. Such an alert is kept, so the page says why the road is closed
    (2026-12-21: 'I94 WB is closed due to a traffic incident', MP 87 to 88, ran to 6:15 PM CST by its own time; at 8:10 PM the
    Richardton to Antelope segment, MP 84 to 91 westbound, still said 'Closed', and the page's alert list said NDDOT listed none)."""
    if not re.search(r"closed|blocked", " ".join(txt(a.get(k)) for k in ("ConditionDesc", "MapIconID", "TravelSpeedsDesc")), re.I):
        return None
    lo, hi = sorted((nd_mp(a.get("MPFrom")), nd_mp(a.get("MPTo"))))
    for f in roads or []:
        r = f.get("properties") or {}
        if (txt(r.get("HwyName")) and txt(r.get("HwyName")) == txt(a.get("HwyName"))
                and re.match(r"closed\b", txt(r.get("CondDesc") or r.get("ConditionDesc")), re.I)
                and nd_mp(r.get("MPFrom")) - 0.5 <= hi and lo <= nd_mp(r.get("MPTo")) + 0.5):
            return r
    return None


def nd_lapsed_words(until, tz):
    """What a kept NDDOT closure alert past its own end time says of that (nd_still_closed)."""
    return f"NDDOT gave this alert an end time of {hm(until, tz, True)}; its road report still says closed here"


def nd_alert_rows(run_dir, c):
    """NDDOT alerts (incidents, warnings, closures) on the route, in the page's order (I-29 runs south to north), dropping any past NDDOT's own
    EffectiveUntil (the feed keeps some for months) and rest-area notices."""
    now = datetime.now(timezone.utc)
    at = "CenterLat" if c.get("order") == "south-north" else "CenterLong"
    rows = []
    roads = (load_run_json(run_dir, "nd_roads.json") or {}).get("features") or []
    tz = ZoneInfo(c.get("tz", "America/Chicago"))
    for f in (load_run_json(run_dir, "nd_alerts.json") or {}).get("features") or []:
        a = f.get("properties") or {}
        if norm_route(a.get("HwyDesc")) != norm_route(c["route"]):
            continue
        until = nd_time(a.get("EffectiveUntil"))
        msg = " ".join(txt(a.get("Comment")).split())
        held = until and until < now and nd_still_closed(a, roads)
        if (until and until < now and not held) or re.search(r"rest area", msg, re.I):
            continue
        cat = txt(a.get("ConditionDesc")) or "Alert"
        where, start, delay = txt(a.get("PublicFrom")), nd_time(a.get("EventStartDateTime")), txt(a.get("DelayTimeDesc"))
        full = bool(re.search(r"closed|blocked", cat + " " + txt(a.get("MapIconID")), re.I))
        later = bool(start and start > now)
        names = {"E": "eastbound", "W": "westbound", "N": "northbound", "S": "southbound"}
        rows.append({"cat": cat, "way": names.get(txt(a.get("Direction")), ""), "closed": full and not later and not held, "full": full, "later": later,
                     "lapsed": bool(held),
                     "planned": bool(re.search(r"construction|road ?work|maintenance", cat + " " + txt(a.get("MapIconID")), re.I)) or (full and wa_alerts.ramp_only(msg)),
                     "impact": "; ".join(t for t in ("not started yet" if later else "",
                                                     nd_lapsed_words(until, tz) if held else
                                                     f"NDDOT lists delays as \u201c{delay}\u201d" if delay and not re.match(r"no\b", delay, re.I) else "") if t),
                     "msg": (f"{where}: " if where else "") + msg,
                     "ends": [(nd_mp(a.get(m)) if a.get(m) is not None else None, a.get(y), a.get(x))
                              for m, y, x in (("MPFrom", "FromLat", "FromLong"), ("MPTo", "ToLat", "ToLong"))],
                     "pos": a.get(at) if isinstance(a.get(at), (int, float)) else 0.0,
                     "updated": nd_time(a.get("ModifyTime"))})
    return sorted(rows, key=lambda r: r["pos"])


# Agency wording for report-list road pages (build_report_corridor). ODOT's expiry is its own field; Idaho's "expired"
# is our flag for a segment report older than IDAHO_STALE_H hours.
CORRIDOR_AGENCY = {
    "odot-rw": {"state": "OR", "agency": "ODOT", "reports": "ODOT TripCheck road &amp; weather report", "site": "TripCheck",
                "meta": "ODOT crews write these reports, so some are hours old",
                "expired": "are past ODOT’s expiry time", "expired_one": "ODOT marks it as past its expiry time",
                "cams": "ODOT", "wording": "Chain and tire wording here is ODOT’s own and can change within the hour once snow falls.",
                "desc": "every ODOT TripCheck road report and alert on {route}, chain advisories"},
    "idaho-511": {"state": "ID", "agency": "Idaho 511", "reports": "Idaho 511 road-condition segment", "site": "511.idaho.gov",
                  "meta": "Each segment shows when ITD last updated it",
                  "expired": f"were last updated more than {IDAHO_STALE_H} hours ago",
                  "expired_one": "",
                  "cams": "the Idaho Transportation Department",
                  "wording": "Road wording here is the Idaho Transportation Department’s own and can change within the hour once snow falls.",
                  "desc": "every Idaho 511 road-condition segment and alert on {route}"},
    "wsdot-alerts": {"state": "WA", "agency": "WSDOT", "reports": "WSDOT pass report and road report", "site": "wsdot.com",
                     "meta": "WSDOT writes these reports by hand and covers only some sections, so check the cameras for the rest",
                     "expired": f"were last updated more than {STALE_HOURS} hours ago", "expired_one": "",
                     "cams": "WSDOT",
                     "wording": "Road and traction wording here is WSDOT’s own and can change within the hour once snow falls.",
                     "desc": "the WSDOT {passes} report, WSDOT road reports and alerts on {route}"},
    "nd-rcrs": {"state": "ND", "agency": "NDDOT", "reports": "NDDOT road-condition segment", "site": "travel.dot.nd.gov",
                "meta": "“Seasonal conditions” is the green level NDDOT’s map calls “Seasonal / Good”. NDDOT updates segments "
                        "from 5 a.m. to 10 p.m. Central, and each shows when it was last updated",
                "expired": f"were last updated more than {ND_STALE_H} hours ago", "expired_one": "",
                "cams": "the North Dakota Department of Transportation (NDDOT)",
                "wording": "Road wording here is NDDOT’s own; open interstate can drift shut or ice over within the hour in wind and snow.",
                "desc": "every NDDOT road-condition segment and alert on {route}"},
}
CORRIDOR_AGENCY["mdt-rwis"] = {
    "state": "MT", "agency": "MDT", "reports": "MDT road-condition section", "site": "511mt.net",
    "meta": "MDT’s feed carries no update time for a section, so check the cameras too",
    "expired": "", "expired_one": "",
    "cams": "the Montana Department of Transportation (MDT)",
    "wording": "Road wording here is MDT’s own 511MT map legend and can change within the hour once snow falls.",
    "desc": "every MDT road-condition section on {route}"}
CORRIDOR_AGENCY["mn-511"] = {
    "state": "MN", "agency": "MnDOT", "reports": "MnDOT winter-driving segment", "site": "511mn.org",
    "meta": "MnDOT’s 511 map carries no update time for a segment and draws long stretches as one segment, so check the cameras too",
    "expired": "", "expired_one": "",
    "cams": "the Minnesota Department of Transportation (MnDOT)",
    "wording": "Road wording here is MnDOT’s own 511 winter-driving wording and can change within the hour in snow and wind.",
    "desc": "every MnDOT winter-driving segment on {route}"}
SEGMENT_SOURCES = ("idaho-511", "nd-rcrs", "mdt-rwis", "iowa-dot", "mn-511")  # corridor sources whose rows are road sections, not reports


def mdt_segments(run_dir, c):
    """Every MDT road-condition section on the corridor (/roads/i-90-montana/), in the order of config "mdt_sections"
    ([id one direction, id other direction, start, end, name]; names from MDT's road_condition_segments.geojson).
    Conditions each run from mt3/road_conditions.json in 511MT legend wording; MDT keeps one record per direction, and
    a row lists the conditions of both (as the pass pages do). MDT's linear distances are not signed mileposts, so rows
    carry none."""
    data = load_run_json(run_dir, "mdt_road_conditions.json")
    if not data:
        return []
    order = ["closed", "snowice", "caution", "clear", "unknown"]
    rows = []
    for ids_a, ids_b, _start, _end, name in c.get("mdt_sections", []):
        words, vis = [], False
        for sid in (ids_a, ids_b):
            for code in str((data.get(sid) or {}).get("road_condition") or "").split(","):
                code = code.strip().lower()
                if code == "reduced_vis":
                    vis = True
                elif code and code != "unknown":
                    w = mdt_word(code)
                    if w not in words:
                        words.append(w)
        if words:
            lv, top = min(((mdt_level(w), w) for w in words), key=lambda x: (order.index(x[0]), mdt_rank(x[1])))
            kind = top[:1] + top[1:].lower()  # "Icy patches" in the tally and label
            cond = "; ".join(words) + ("; reduced visibility" if vis else "")
        else:
            lv, kind, cond = "unknown", "No report", "No report" + ("; reduced visibility" if vis else "")
        rows.append({"mp": None, "mp2": None, "dir": "", "where": name, "lon": 0.0, "cond": cond, "kind": kind,
                     "lv": lv, "updated": None, "expired": False,
                     "hot": 2 + min((MDT_RANK.index(w) for w in words if w in MDT_RANK), default=len(MDT_RANK))})
    return rows


def mn_level(t):
    """MnDOT 511 winter-driving wording -> status level (wording seen 2026-12-22: "Normal driving conditions", "Very light
    snow on roadway", "Light slush on roadway", "Light ice on roadway", "Ice on roadway", "Light compacted snow on roadway",
    "Some risk of frost on the roadway", "Damp pavement", "Damp pavement with slick spots"). Anything else: unknown."""
    t = t.lower()
    if re.search(r"\bclosed\b|closure|impassable|travel (is )?not advised|no travel", t):
        return "closed"
    if re.search(r"snow|slush|\bice\b|\bicy\b|covered|blizzard", t):
        return "snowice"
    if re.search(r"normal driving|driving conditions are normal", t):
        return "clear"
    if re.search(r"damp|\bwet\b|frost|slick|water", t):
        return "caution"
    return "unknown"


def mn_rank(kind):
    """Verdict order among MnDOT's snow and ice wordings (hot_rank): 3 ice, covered or snow (not light), 4 light or partial."""
    k = kind.lower()
    return 4 if re.search(r"\blight\b|partly|partial|patch|spots|very", k) else 3


def mn_where(t):
    """MnDOT's "Between the start of I-94 (near Moorhead) and MN 34 (Barnesville)" -> "Moorhead to MN 34 (Barnesville)", the
    form closed_label() and the other road pages use ('Richardton to Antelope'). Anything else is kept as MnDOT wrote it."""
    t = re.sub(r"\bthe (?:start|end) of [^()]*?\(near ([^)]+)\)", r"\1", t)
    m = re.fullmatch(r"Between (.+) and (.+)", t)
    return f"{m[1][:1].upper()}{m[1][1:]} to {m[2]}" if m else t


def mn_segments(run_dir, c):
    """Every MnDOT winter-driving segment on the corridor's route (mn_winter_driving.json: classic.511mn.org's map answer,
    the same CARS platform as Iowa's), in road order by the middle of its box: west to east, or south to north for
    "order": "south-north" (I-35). MnDOT's title wording ("Light snow on roadway") is the condition; its "Between ..."
    sentence is the place. No update time and no mileposts in the feed. "mn_routes" adds branches MnDOT titles apart
    (I-35E through Saint Paul and I-35W through Minneapolis on the I-35 page); their rows name the branch first."""
    data = load_run_json(run_dir, "mn_winter_driving.json")
    feats = (((data or {}).get("data") or {}).get("mapFeaturesQuery") or {}).get("mapFeatures") or []
    routes = c.get("mn_routes") or [c["route"]]
    rows = []
    for f in feats:
        title = f.get("title") or f.get("tooltip") or ""
        route = next((r for r in routes if title.startswith(r + ":")), None)
        if not route:
            continue
        kind = title.split(":", 1)[1].strip().rstrip(".") or "No report"
        d = f.get("description") or ""
        first = re.search(r"<p>(.*?)<span", d, re.S)
        where = mn_where(strip_tags(first.group(1)).rstrip(". ")) if first else route
        if route != c["route"]:
            where = f"{route}: {where}"
        bb = f.get("bbox") or [0, 0, 0, 0]
        lv = mn_level(kind)
        rows.append({"mp": None, "mp2": None, "dir": "", "where": where, "lon": (bb[0] + bb[2]) / 2, "lat": (bb[1] + bb[3]) / 2,
                     "cond": kind, "kind": kind, "lv": lv, "updated": None, "expired": False, "hot": mn_rank(kind)})
    if c.get("order") == "south-north":
        return sorted(rows, key=lambda r: (r["lat"], r["where"]))
    return sorted(rows, key=lambda r: r["lon"])


# Q42 run 3: classes for the Minnesota hub, worst first. MnDOT's 511 categories since 2014 are Normal, Partially covered,
# Completely covered, Travel not advised and Closed (MPR News, 2014-10-09), but its winter-driving feed sends only a
# wording per segment ("Light snow on roadway"), so the hub groups that wording by what it says (mn_level, mn_rank) and
# shows MnDOT's own words on every row. Key, words on the hub, level.
MN_CLASSES = [("closed", "closed", "closed"), ("notravel", "travel not advised", "closed"),
              ("heavy", "snow, slush or ice on the road", "snowice"),
              ("light", "light or patchy snow, slush or ice", "snowice"),
              ("slick", "damp, wet or frost", "caution"), ("normal", "normal driving conditions", "clear")]
MN_ORDER = [k for k, *_ in MN_CLASSES[:-1]] + ["unknown", "normal"]


def mn_class(kind):
    """MnDOT's segment wording -> MN_CLASSES key ('unknown' for wording we can't place)."""
    t = (kind or "").lower()
    if re.search(r"travel (is )?not advised|no travel", t):
        return "notravel"
    lv = mn_level(t)
    if lv == "closed":
        return "closed"
    if lv == "snowice":
        return "heavy" if mn_rank(t) == 3 else "light"
    return {"caution": "slick", "clear": "normal"}.get(lv, "unknown")


def mn_statewide(run_dir):
    """Minnesota hub (Q42): every MnDOT winter-driving segment statewide (mn_winter_driving.json already holds all ~450),
    tallied by class, not-normal segments listed worst first; MnDOT's other sentences on a segment ("Snow is currently
    reported in the area", "There is fog and visibility is half a mile or less") counted as it words them.
    None when the copy is missing."""
    data = load_run_json(run_dir, "mn_winter_driving.json")
    feats = (((data or {}).get("data") or {}).get("mapFeaturesQuery") or {}).get("mapFeatures")
    if not feats:
        return None
    cls, rows, also, per_route = {}, [], {}, {}
    for f in feats:
        title = txt(f.get("title") or f.get("tooltip"))
        if ":" not in title:
            continue
        route, kind = (x.strip() for x in title.split(":", 1))
        kind = kind.rstrip(".") or "No report"
        per_route[route] = per_route.get(route, 0) + 1
        k = mn_class(kind)
        cls[k] = cls.get(k, 0) + 1
        d = f.get("description") or ""
        first = re.search(r"<p>(.*?)<span", d, re.S)
        where = mn_where(strip_tags(first.group(1)).rstrip(". ")) if first else ""
        said = [strip_tags(s).strip().rstrip(".") for s in re.findall(r"<span data-test-desc-phrase=[^>]*>(.*?)</span>", d, re.S)]
        for s in said[1:]:  # "Snow is currently reported in the area. Watch for changing driving conditions": first sentence
            s = s.split(". ")[0]
            if s:
                also[s] = also.get(s, 0) + 1
        if k == "normal":
            continue
        rows.append({"route": route, "kind": kind, "where": where or route, "cls": k, "bbox": f.get("bbox") or [0, 0, 0, 0],
                     "lv": next((lv for kk, _, lv in MN_CLASSES if kk == k), "unknown"), "also": said[1:]})
    num = lambda x: int(re.sub(r"\D", "", x) or 0)
    kinds = {"I": 0, "US": 1, "MN": 2}
    rows.sort(key=lambda r: (MN_ORDER.index(r["cls"]), kinds.get(re.split(r"[- ]", r["route"])[0], 3), num(r["route"]),
                             r["route"], r["bbox"][0]))
    return {"total": sum(cls.values()), "routes": len(per_route), "per_route": per_route, "cls": cls, "rows": rows, "also": also}


def mn_statewide_html(sw, link, cams=(), fetched=None, interstates=(), nws_card="", shut=None):
    """Minnesota hub first screen (Q42, 'minnesota road conditions' 49.5K/mo, 301K peak): can I drive across Minnesota
    right now? Verdict from MnDOT's winter driving report, one line per interstate page, MnDOT's other sentences, then the
    worst segments with our copies of the I-94 / I-35 / I-90 cameras on them. Returns (top, rest).
    cams: [(routes, lat, lon, manifest cam)]; interstates: [(name, path, routes)]; shut: {path: headline} of the interstate pages
    whose MnDOT closure list closes the road now (mn_events; 2026-12-23 the hub said I-35 'Normal' with I-35 closed in a blizzard)."""
    shut = shut or {}
    tz = CORRIDOR_TZ
    n, cls, rows = sw["total"], sw["cls"], sw["rows"]
    words = {k: w for k, w, _ in MN_CLASSES}
    lvl = {k: lv for k, _, lv in MN_CLASSES}
    host = e(link.split("//")[1].rstrip("/"))
    if not n:
        lv, label, ks = "unknown", "MnDOT’s winter driving report is unavailable", ()
    elif cls.get("closed"):
        lv, label, ks = "closed", "Closed roads reported", ("closed", "notravel")
    elif cls.get("notravel"):
        lv, label, ks = "closed", "Travel not advised on some roads", ("notravel",)
    elif cls.get("heavy"):
        lv, label, ks = "snowice", "Snow, slush or ice on the road in places", ("heavy", "light")
    elif cls.get("light"):
        lv, label, ks = "snowice", "Light snow, slush or ice in places", ("light",)
    elif cls.get("slick"):
        lv, label, ks = "caution", "Damp or wet roads in places", ("slick",)
    elif cls.get("normal") and not cls.get("unknown"):
        lv, label, ks = "clear", "Normal driving conditions on every segment", ()
    elif cls.get("normal"):
        lv, label, ks = "unknown", "Normal where reported", ("unknown",)
    else:
        lv, label, ks = "unknown", "MnDOT wording we can’t place", ("unknown",)
    if shut and lv != "closed":  # a closure on an interstate comes before any surface wording
        lv, label = "closed", next(iter(shut.values())) if len(shut) == 1 else f"Closures on {len(shut)} interstates"
    parts = []
    for k in ks:
        if not cls.get(k):
            continue
        on = list(dict.fromkeys(r["route"] for r in rows if r["cls"] == k))
        named = (", ".join(f'<span class="route-name">{e(x)}</span>' for x in on[:4])
                 + (f" and {count_of(len(on) - 4, 'more route')}" if len(on) > 4 else ""))
        parts.append(f'{e(words.get(k, "wording we can’t place"))} on {cls[k]} of {n} segment{"s" if n != 1 else ""} ({named})')
    focus = f'<p class="verdict__official">MnDOT reports {"; ".join(parts)}.</p>' if parts else ""
    inter = []  # one line per interstate page: its worst class, in MnDOT's own wording, and how many segments say it
    for name, path, rts in interstates if n else ():
        on = [r for r in rows if r["route"] in rts]
        k = next((k for k in MN_ORDER[:-1] if any(r["cls"] == k for r in on)), None)
        said = list(dict.fromkeys(r["kind"] for r in on if r["cls"] == k))
        c_k = sum(r["cls"] == k for r in on)
        tot = sum(sw.get("per_route", {}).get(r, 0) for r in rts)  # review: a route missing from the feed is never 'normal'
        inter.append(f'<dt><a href="{path}">{e(name)}</a></dt><dd>'
                     + (f'<strong>{e(shut[path])}</strong> (MnDOT closure list); road surface: ' if path in shut else "")
                     + (f'{e(" or ".join(said[:2]).capitalize())} on {c_k} of {tot} segment{"s" if tot != 1 else ""}' if k
                        else f'{"normal" if path in shut else "Normal"} driving conditions on {"its only segment" if tot == 1 else f"all {tot} segments"}' if tot
                        else "Not in MnDOT’s winter driving report") + '</dd>')
    focus += f'<dl>{"".join(inter)}</dl>' if inter else ""
    chips = [(k, cls.get(k, 0)) for k in ("closed", "notravel")] + [
        (k, cls.get(k, 0)) for k in ("heavy", "light", "slick", "unknown", "normal") if cls.get(k)]
    chip_w = {**words, "closed": "closed in the winter driving report" if shut else "closed for snow or ice"}  # review: crash and construction closures are not in this feed
    tally = "".join(f'<li class="{LEVELS[lvl.get(k, "unknown") if c else "unknown"][0]}"><span class="status-mark">{c} '
                    f'{chip_w.get(k, "without wording we can place")}</span></li>' for k, c in (chips if n else []))
    also = sorted(sw["also"].items(), key=lambda x: -x[1])
    also_html = (f'<p class="verdict__stale">MnDOT also says: '
                 + "; ".join(f'“{e(s)}” on {c} segment{"s" if c != 1 else ""}' for s, c in also[:3]) + ".</p>"
                 if also and n else "")
    late = feed_late(["mn_winter_driving.json"])
    checked = fetched.astimezone(tz).strftime("%-I:%M %p %Z") if fetched else ""
    verdict = (f'<section data-nosnippet class="verdict {LEVELS[lv][0]}" aria-label="Minnesota road status now">'
               f'<p class="verdict__source">{right_now(late, tz)} across Minnesota, from MnDOT’s '
               f'{"511 map: closures and winter driving report" if shut else "winter driving report"}</p>'
               f'<h2 class="verdict__label">{e(label)}</h2>{focus}'
               f'<ul class="tally">{tally}</ul>{also_html}'
               f'<p class="verdict__meta">Wording as published by MnDOT for its {n} winter-driving segments on '
               f'{sw["routes"]} interstate, US and Minnesota highway routes, checked {report_time(late, checked, tz)}; MnDOT gives '
               f'no update time per segment. This report covers the road surface only. MnDOT’s road closures and crash reports '
               f'on {"the interstates" if interstates else "our road pages"} are on their pages; on other roads, and for construction, '
               f'see <a href="{link}">{host}</a>. Check it right before you drive.</p></section>')

    def li(r):
        return (f'<li class="{LEVELS[r["lv"]][0]}"><span class="status-mark">{e(r["kind"])}</span>'
                f'<span class="segments__where">{e(r["route"])}: {e(r["where"])}</span>'
                + (f'<span class="segments__fc">MnDOT: {e("; ".join(r["also"]))}.</span>' if r["also"] else "") + '</li>')
    first, rest = rows[:8], rows[8:]
    seg_html = cam_html = ""
    if rows:
        seg_html = (f'<h2>Worst roads first</h2><ul class="segments">{"".join(li(r) for r in first)}</ul>'
                    + (f'<details class="segments-more"><summary>{count_of(len(rest), "more segment")}, worst first</summary>'
                       f'<ul class="segments">{"".join(li(r) for r in rest)}</ul></details>' if rest else ""))
    shown, figs, pad = set(), [], 0.03  # a camera inside (or ~2 miles beyond) a not-normal segment's box, worst first
    for r in rows:
        w, s, ea, nn = (r["bbox"] + [0, 0, 0, 0])[:4]
        for rts, lat, lon, m in cams:
            key = (m["pass"], m["cam"])
            if (r["route"] in rts and w - pad <= lon <= ea + pad and s - pad <= lat <= nn + pad
                    and key not in shown and len(figs) < 4):
                shown.add(key)
                figs.append(f'<figure class="cam{old_cls(m, fetched)}"><img src="{m["site_url"]}" alt="{e(r["route"])} Minnesota '
                            f'webcam: {e(m["title"])}" width="640" height="360" {LAZY if figs else ""}decoding="async">'
                            f'<figcaption data-nosnippet><span>{e(m["title"])}</span>'
                            f'<span>Near this camera: {e(r["kind"].lower())}, {e(r["route"])} {e(r["where"])}</span>'
                            f'{cam_when(m, fetched, checked, tz)}</figcaption></figure>')
    if cams and n:
        nm = [x for x, *_ in interstates] or ["I-94", "I-35", "I-90"]
        names = ", ".join(nm[:-1]) + (" and " if len(nm) > 1 else "") + nm[-1]
        cam_html = ((f'<h3>Cameras on these roads</h3><div class="cams">{"".join(figs)}</div>' if figs else "")
                    + f'<p class="note">We copy MnDOT’s cameras on {e(names)} only'
                    + ("" if figs else ", and none of them sits on a segment above")
                    + f'; for cameras on other highways, see <a href="{link}">{host}</a>.</p>')
    return verdict + nws_card + seg_html + cam_html, ""


HUB_STATUS = {}  # hub path -> [level, label] of hubs with their own statewide verdict (midwest hubs), for the sitemap dates


def midwest_sw(run_dir, st, fetched):
    """midwest.statewide() for one hub state; Illinois (OWNER D53) with IDOT's layer time from its second file."""
    cfg = midwest.STATES[st]
    meta = (load_run_json(run_dir, cfg["meta_file"]) or {}) if run_dir and cfg.get("meta_file") else {}
    return midwest.statewide(load_run_json(run_dir, cfg["file"]) if run_dir else None, st, fetched, meta.get("edited"))


def midwest_home_note(sw, st, fetched):
    """What the home board's line for a Midwest hub adds after its link: '' while the hub has any current report; else that it
    has none, and whose copy stopped since when, as the hub says it: Iowa DOT's copy (Kansas from 2026-12-23; never 'KDOT
    stopped': kandrive.gov may be current) or, for a layer with the agency's own edit time (Illinois, meta_file), that layer.
    A time that is ours (Missouri's read time) is never a 'since'. The link alone read as live conditions while the hub said
    'No current KDOT report' (live 01-01; review P2: name the copy)."""
    if not sw or sw.get("reports"):
        return ""
    cfg = midwest.STATES[st]
    try:
        t = datetime.fromisoformat(sw["read"]) if sw.get("read") else None
    except (TypeError, ValueError):
        t = None
    if t and sw.get("stalled") and not cfg.get("via"):
        return f": no current report (Iowa DOT’s copy not updated since {old_time(t, fetched, CORRIDOR_TZ)})"
    if t and cfg.get("via") and cfg.get("meta_file"):
        return f": no current report ({cfg['agency']}’s map data not updated since {old_time(t, fetched, CORRIDOR_TZ)})"
    return ": no current report"


def midwest_copy(st):
    """Whose data a midwest hub shows: Iowa DOT's CC BY copy of the state's report, or the state DOT's own layer (Illinois)."""
    cfg = midwest.STATES[st]
    return f"{cfg['agency']}’s road-conditions map data" if cfg.get("via") else "Iowa DOT’s copy"


def midwest_source_html(st, short=False):
    """The credit of a midwest hub's data, on the hub ('Where this comes from') and on /sources/ (short)."""
    cfg = midwest.STATES[st]
    tail = (" " + cfg["names"] if cfg.get("names") else "") + (" " + cfg["disclaimer"] if cfg.get("disclaimer") else "")
    if cfg.get("via"):  # Illinois (OWNER D53): the agency's own public layer
        return (("winter road-condition wording" if short else "Road-condition wording")
                + (" and road closures" if cfg.get("closures_file") else "")
                + f', as published, from the {e(cfg["full"])} ({e(cfg["agency"])}), from its public <a href="{cfg["item"]}">winter '
                f'road conditions map data</a>; {e(cfg["agency"])}’s own map is <a href="{cfg["link"]}">{e(cfg["site"])}</a>.{tail}')
    if short:
        return (f'winter road-condition wording, as published, from the {e(cfg["full"])} (<a href="{cfg["link"]}">{e(cfg["site"])}</a>), '
                f'via {midwest.CREDIT_HTML}, which Iowa DOT publishes for reference only.{tail}')
    return (f'Road-condition wording from the {e(cfg["full"])} ({e(cfg["agency"])}), as published, via {midwest.CREDIT_HTML}, which credits each\n'
            f'state DOT. Iowa DOT publishes that copy for reference only; for the most accurate information use {e(cfg["agency"])}’s own\n'
            f'<a href="{cfg["link"]}">{e(cfg["site"])}</a>.{tail}')


def mo_closures_html(c, cfg, fetched, tz, late=None):
    """MoDOT's closed lines (OWNER D54 Missouri): state highways in full, ramps, city streets and county roads folded away; each
    row MoDOT's type, since when, and its own sentence. A closure list that did not load says so, never 'no closures'."""
    ag, link, site = cfg["agency"], cfg["link"], cfg["site"]
    if not c or c.get("error") or not isinstance(c.get("closures"), list):
        return (f'<h2>{e(ag)} closures</h2><p class="note">{e(ag)}’s closure list did not load at our check, so we can’t say '
                f'which roads are closed. Check <a href="{link}">{e(site)}</a>.</p>')
    rows = c["closures"]
    tag = late_html(late, ag, link, site, tz, what="closure list", cls="note") if late else ""

    def li(r):
        ways = r.get("ways") or []
        way = "both directions" if len(ways) == 2 and {*ways} in ({"northbound", "southbound"}, {"eastbound", "westbound"}) \
            else (", ".join(ways) + " only" if ways else "")
        since = datetime.fromisoformat(r["since"]).astimezone(midwest.MO_TZ) if r.get("since") else None
        fc = ((r["type"].capitalize() if r.get("type") else "Closed") + (f", since {since.strftime('%b %-d, %Y')}" if since else "")
              + ". " + (f'{ag}: “{r["text"]}”' if r.get("text") else ""))
        cty = r["county"] if r.get("county", "").startswith("City of") else (f'{r["county"]} County' if r.get("county") else "")
        return (f'<li class="{LEVELS["closed"][0]}"><span class="status-mark">Closed{", " + e(way) if way else ""}</span>'
                f'<span class="segments__where">{e(r["road"])}{f" ({e(cty)})" if cty else ""}</span>'
                f'<span class="segments__fc">{e(fc.strip())}</span></li>')
    state = [r for r in rows if r.get("state_road")]
    other = [r for r in rows if not r.get("state_road")]
    winter = [r for r in rows if r.get("kind") == "winter"]
    lead = (f'{e(ag)} lists {len(state)} closure{"s" if len(state) != 1 else ""} on state highways'
            + (f" and {len(other)} on ramps, city streets and county roads" if other else "")
            + (f"; {len(winter)} {'are' if len(winter) != 1 else 'is'} for winter weather." if winter
               else "; none is for winter weather.") if rows else
            f"{e(ag)} lists no road closed for crashes, flooding or winter weather.")
    return (f'<h2>{e(ag)} closures</h2>{tag}<p>{lead} Planned road-work closures are on <a href="{link}">{e(site)}</a>.</p>'
            + (f'<ul class="segments">{"".join(li(r) for r in state)}</ul>' if state else "")
            + (f'<details class="segments-more"><summary>{len(other)} on ramps, city streets and county roads</summary>'
               f'<ul class="segments">{"".join(li(r) for r in other)}</ul></details>' if other else ""))


def route_parts(route):
    """A shared stretch's route name, one route each: Iowa DOT's copy names WisDOT's concurrent interstates 'I-39, I-90' and
    'I-90, I-94', so the WI hub's focus line read 'I-39, I-90, I-41, I-43, I-90, I-94, I-94' (live 2026-12-28). Split only when
    every part is a route designation ('US-10, WI-441'); any other name stays whole."""
    parts = [p.strip() for p in (route or "").split(",")]
    if len(parts) > 1 and all(re.fullmatch(r"[A-Z]{1,4}[- ]\d+[A-Z]?(-[A-Z]+| BR)?", p) for p in parts):
        return parts
    return [route]


def midwest_hub_html(sw, st, fetched, nws_card="", closures=None, closures_late=None):
    """A state hub built only from Iowa DOT's Midwest winter road conditions (OWNER D51; Kansas first): verdict from the
    state's own words, worst segments first, and how many segments have no current report (never 'clear').
    Returns (verdict html, label, level)."""
    cfg, tz = midwest.STATES[st], CORRIDOR_TZ
    sname, ag, link, site = STATE_NAMES[st], cfg["agency"], cfg["link"], cfg["site"]
    n, cls, rows, total = sw["reports"], sw["cls"], sw["rows"], sw["total"]
    words = {**{k: w for k, w, _ in midwest.CLASSES}, **cfg.get("words", {})}  # IDOT's 'Clear' stays 'clear' (D53)
    unit = cfg.get("unit", "segment")
    labels = cfg.get("labels", {})  # MoDOT's own headline words per class (D54; 'mostly' amber since 2026-12-27)
    winter = ([r for r in ((closures or {}).get("closures") or []) if r.get("kind") == "winter"]
              if cfg.get("closures_file") and not closures_late else [])  # review: an older copy never heads the verdict
    late = feed_late([cfg["file"], *([cfg["meta_file"]] if cfg.get("meta_file") else [])])
    if not n:
        lv, label = "unknown", f"No current {ag} report" + ("" if cfg.get("via") else " in Iowa DOT’s copy")
    elif cls.get("closed"):
        lv, label = "closed", "Closed roads reported"
    elif winter:
        lv, label = "closed", "Roads closed for winter weather"
    elif cls.get("notravel"):
        lv, label = "closed", "Travel not advised on some roads"
    elif cls.get("heavy"):
        lv, label = "snowice", labels.get("heavy", "Snow or ice covering roads in places")
    elif cls.get("light"):
        lv, label = "snowice", labels.get("light", "Icy spots or partly covered roads in places")
    elif cls.get("mostly"):  # MoDOT's 'mostly clear' alone (Q5 P3 2026-12-27): amber, never the red snow/ice box
        lv, label = "caution", labels.get("mostly", "Mostly clear in places")  # review: no MoDOT meaning for another agency
    elif cls.get("slick"):
        lv, label = "caution", "Wet or slippery roads in places"
    elif cls.get("unknown"):
        lv, label = "unknown", f"{ag} wording we can’t place"
    else:
        lv, label = "clear", f"{words['normal'].capitalize()} where reported"
    parts = []
    for k in midwest.ORDER:
        if k == "normal" or not cls.get(k):
            continue
        on = list(dict.fromkeys(x for r in rows if r["cls"] == k for x in route_parts(r["route"])))
        named = (", ".join(f'<span class="route-name">{e(x)}</span>' for x in on[:5])
                 + (f" and {count_of(len(on) - 5, 'more route')}" if len(on) > 5 else ""))
        cnt = {}
        for r in rows:
            if r["cls"] == k:
                cnt[r["head"]] = cnt.get(r["head"], 0) + 1
        said = [h.lower() for h, _ in sorted(cnt.items(), key=lambda x: -x[1])][:3]
        said_w = ", ".join(said[:-1]) + " or " + said[-1] if len(said) > 1 else "".join(said)
        parts.append(f'{e(said_w if k in ("light", "mostly", "heavy", "slick", "unknown") else words[k])} on '
                     f'{cls[k]} {unit}{"s" if cls[k] != 1 else ""} ({named})')
    focus = f'<p class="verdict__official">{e(ag)} reports {"; ".join(parts)}.</p>' if parts else ""
    chips = [(k, cls.get(k, 0)) for k in midwest.ORDER if cls.get(k)] + [("none", sw["none"])]
    if cfg.get("legend"):  # MoDOT (D54, persona review): one chip per MoDOT word, 'partly covered' apart from 'mostly clear'
        heads = {}
        for r in rows:
            heads.setdefault(r["cls"], {}).setdefault(r["head"].lower(), 0)
            heads[r["cls"]][r["head"].lower()] += 1
        chips = [x for k, c in chips for x in ([(k, c)] if k not in heads else
                 [((k, h), m) for h, m in sorted(heads[k].items(), key=lambda y: (midwest.MO_SEV.get(y[0].upper(), 0), -y[1]))])]
    tally = "".join(f'<li class="{LEVELS["unknown" if k == "none" else midwest.LEVEL_OF.get(k[0] if isinstance(k, tuple) else k, "unknown")][0]}"><span class="status-mark">'
                    f'{c:,} {"with no current report" if k == "none" else (e(k[1]) or "with wording we can’t place") if isinstance(k, tuple) else words.get(k, "with wording we can’t place")}</span></li>'
                    for k, c in chips if c)
    clear_i = ""
    if cfg.get("legend") and n:  # persona review: say which interstates are clear on every section, not only the worst roads
        bad_r = {x for r in rows for x in route_parts(r["route"])}  # 'I-39, I-90' is on both
        shut_r = {c.get("road", "") for c in ((closures or {}).get("closures") or [])}  # review: no 'clear' beside a closure
        ok = sorted({x for x in sw["routes"] if re.fullmatch(r"I-\d+", x) and x not in bad_r
                     and not any(x in y.split("/") for y in bad_r)
                     and not any(y == x or y.endswith(", " + x) for y in shut_r)}, key=lambda x: int(x[2:]))
        main, more = [x for x in ok if int(x[2:]) < 100], [x for x in ok if int(x[2:]) >= 100]  # persona: short on a phone
        main, more = (main, more) if main else (ok[:4], ok[4:])
        if ok:
            clear_i = (f'<p class="verdict__official">{e(ag)} says clear on every {unit} we could name on '
                       + ", ".join(f'<span class="route-name">{e(x)}</span>' for x in main)
                       + (f' and {len(more)} more interstate{"s" if len(more) != 1 else ""} (loops and spurs)' if more else "")
                       + '.</p>')
    read = datetime.fromisoformat(sw["read"]) if sw.get("read") else None
    when = (f'; {ag}’s report times go back to {old_time(datetime.fromisoformat(sw["oldest"]), fetched, tz)}'
            if sw.get("oldest") and cfg.get("own_time") else "")
    drop = ""
    if sw["dropped"] and cfg.get("via"):  # one time for the whole layer (Illinois): all rows are old together
        drop = (f'<p class="verdict__stale">{e(ag)} has not updated its road-conditions map data since '
                f'{old_time(read, fetched, tz) if read else "a time we could not read"}, so we can’t say what its '
                f'{len(sw["dropped"]):,} {unit}s say now. Check <a href="{link}">{e(site)}</a>.</p>')
    elif sw.get("stalled"):  # Iowa DOT's whole copy of the state stopped (Kansas from 12-23): never its last words as now
        drop = (f'<p class="verdict__stale">Iowa DOT’s copy of {e(ag)}’s report has not been updated since '
                f'{old_time(read, fetched, tz) if read else "an unknown time"}, so we can’t say what any {e(ag)} segment says now. '
                f'Check <a href="{link}">{e(site)}</a>.</p>')
    elif sw["dropped"]:
        d = sw["dropped"]
        last = [r for r in d if midwest.level(r["head"]) in ("closed", "notravel")]
        rts = list(dict.fromkeys(x for r in (last or d) for x in route_parts(r["route"])))
        drop = (f'<p class="verdict__stale">{len(d)} segment{"s" if len(d) != 1 else ""} on {e(", ".join(rts[:4]))} '
                + (f'last said “{e(last[0]["head"])}” but ' if last else "")
                + f'{"have" if len(d) != 1 else "has"} not been read by Iowa DOT’s copy since '
                f'{old_time(datetime.fromisoformat(max(r["read"] for r in d if r.get("read"))), fetched, tz) if any(r.get("read") for r in d) else "an unknown time"}, '
                f'so we can’t say what {"they say" if len(d) != 1 else "it says"} now. Check <a href="{link}">{e(site)}</a>.</p>')
    checked = report_time(late, fetched.astimezone(tz).strftime("%-I:%M %p %Z"), tz)
    verdict = (f'<section data-nosnippet class="verdict {LEVELS[lv][0]}" aria-label="{e(sname)} road status now">'
               f'<p class="verdict__source">{right_now(late, tz)} across {e(sname)}, from {e(ag)}’s road conditions</p>'
               f'<h2 class="verdict__label">{e(label)}</h2>{focus}{clear_i}<ul class="tally">{tally}</ul>{drop}'
               + (f'<p class="verdict__meta">{e(ag)}’s own words for {n:,} of its {total:,} {unit}s in its road-conditions map '
                  f'data, read by us {old_time(read, fetched, tz) if read else "at a time we could not read"}. {e(ag)}’s map data '
                  f'gives no report time, so a {unit} can say what {e(ag)} last reported some time before that'
                  if cfg.get("no_time") else
                  f'<p class="verdict__meta">{e(ag)}’s own words for {n:,} of its {total:,} {unit}s (routes and maintenance '
                  f'sections, by county) in its road-conditions map data, last updated by {e(ag)} '
                  f'{old_time(read, fetched, tz) if read else "at a time we could not read"}'
                  if cfg.get("via") else
                  f'<p class="verdict__meta">None of the {total:,} highway segments in Iowa DOT’s copy of {e(ag)}’s report has a '
                  f'current report' + ("" if sw.get("stalled") or not read else f' (Iowa DOT’s copy read {old_time(read, fetched, tz)})')
                  if not n else
                  f'<p class="verdict__meta">{e(ag)}’s own words for {n:,} of the {total:,} highway segments in Iowa DOT’s copy of its '
                  f'report, read by Iowa DOT {old_time(read, fetched, tz) if read else "at an unknown time"}')
               + f'{f", our copy from {checked}" if late and late.get("shown") else ""}{when}. '
               + (f'The other {sw["none"]:,} {"have" if sw["none"] != 1 else "has"} no current report, which is not the same as clear. '
                  if sw["none"] and (n or cfg.get("via")) else "No current report is not the same as clear. " if not n else "")
               + 'This covers the road surface; '
               f'for crashes, construction and the latest, see <a href="{link}">{e(site)}</a> right before you drive.</p></section>')

    def li(r):
        t = datetime.fromisoformat(r["upd"]) if r.get("upd") and cfg.get("own_time") else None
        also = "; ".join(r["also"])
        fc = ((f"{r['n']} {unit}s here. " if r.get("n", 1) > 1 and cfg.get("no_time") else
               f"{r['n']} segments here (lanes or directions). " if r.get("n", 1) > 1 else "")
              + (f"Also: {also}. " if also else "") + (f"{ag}, {old_time(t, fetched, tz)}" if t else ""))
        return (f'<li class="{LEVELS[r["lv"]][0]}"><span class="status-mark">{e(r["head"] or r["desc"])}</span>'
                f'<span class="segments__where">{e(r["route"])}: {e(r["where"])}</span>'
                + (f'<span class="segments__fc">{e(fc)}</span>' if fc else "") + '</li>')
    same = {}  # SDDOT and WisDOT list one stretch several times (each direction or lane): one line, with how many
    for r in rows:
        k = (r["head"] or r["desc"], r["route"], r["where"], tuple(r["also"]),
             r.get("upd") if cfg.get("own_time") else None)
        same.setdefault(k, {**r, "n": 0})["n"] += 1
    rows = list(same.values())
    first, rest = rows[:8], rows[8:]
    seg = ""
    if rows:
        seg = (f'<h2>Worst roads first</h2><ul class="segments">{"".join(li(r) for r in first)}</ul>'
               + (f'<details class="segments-more"><summary>{count_of(sum(r["n"] for r in rest), "more " + unit)}, worst first</summary>'
                  f'<ul class="segments">{"".join(li(r) for r in rest)}</ul></details>' if rest else ""))
    if cfg.get("legend") and (rows or cfg.get("closures_file")):
        seg += f'<p class="note">{cfg["legend"]}</p>'
    if cfg.get("closures_file"):  # D54 Missouri: MoDOT's closed lines after the conditions
        seg += mo_closures_html(closures, cfg, fetched, tz, closures_late)
    return verdict + nws_card + seg, label, lv


OH_LINK, OH_SITE = "https://www.ohgo.com/", "ohgo.com"
OH_WORDS = {"snowice": "reading snow or ice", "watch": "with an ice or snow watch", "caution": "reading wet",
            "clear": "reading dry"}  # our words for the tally chips; each row quotes ODOT's own sensor word


def ohio_hub_html(sw, fetched, nws_card="", road=None, roads_html="", road_pages=None, split=False):
    """/states/ohio/ (OWNER D54, Ohio build 1b): ODOT publishes no statewide road-conditions report, so the page says so and
    shows what ODOT does publish through OHGO: road closures in ODOT's own sentences, then its road-weather (RWIS) sensor
    readings, worst first, as point readings with ODOT's time ('Unknown' or older than 3 h = no current reading, never dry).
    road ('I-70', Ohio build 1c): the same for one road page, from oh_ohgo.statewide(..., route=road). roads_html: the hub's
    list of our Ohio road pages, right under the alerts. split (Q46 road page): html is (status box, closures, sensors).
    Returns (html, label, level)."""
    tz, sites, cls = oh_ohgo.OH_TZ, sw["sites"], sw["cls"]
    late = feed_late(list(oh_ohgo.FILES))
    closed, partial = sw["closed"], sw["partial"]
    on = lambda rows: list(dict.fromkeys(r["route"] for r in rows if r["route"]))
    scope = f" on {road}" if road else ""
    if closed:
        rts = on(closed)
        way = (closed[0].get("direction") or "").lower()
        way = way if "bound" in way else "both directions" if "both" in way else ""
        # review: never 'I-71 northbound closed' (reads as the whole road); where it is, ODOT's sentence says below
        lv, label = "closed", (f"1 closure{scope}, {way}" if road and len(closed) == 1 and way else
                               f"1 road closure{scope}" if road and len(closed) == 1 else
                               f"1 road closure: {rts[0]}" if len(closed) == 1 and rts else
                               f"{len(closed)} road closure{'s' if len(closed) != 1 else ''}{scope} reported by ODOT")
        if cls.get("snowice"):  # review: a closure leads, but ice under a sensor is in the headline too
            label += "; sensors read snow or ice in places"
    elif cls.get("snowice"):
        lv, label = "snowice", "Road sensors read snow or ice in places"
    elif cls.get("watch"):
        lv, label = "caution", "Road sensors flag an ice or snow watch in places"
    elif cls.get("caution"):
        lv, label = "caution", "Road sensors read wet roads in places"
    elif cls.get("clear"):
        lv, label = "clear", "Dry at every road sensor reporting now"
    else:
        lv, label = "unknown", "No current road-sensor readings from ODOT"
    if not sw["wx"] and not sw["inc"]:
        label = "ODOT data not loaded"  # never 'no readings' when nothing came
    elif not sw["wx"] and lv == "unknown":  # Q46 P3: the sensor list failed, not the sensors: never 'no current readings'
        label = "ODOT road-sensor list not loaded"
    if road and partial and not closed:  # review: a lane or ramp closure under 'Dry' was only in the list below
        label += f"; {len(partial)} partial closure{'s' if len(partial) != 1 else ''}"
        lv = "caution" if lv in ("clear", "unknown") else lv
    parts = []
    for k in ("snowice", "watch", "caution"):
        if cls.get(k):
            rts = list(dict.fromkeys(s["route"] for s in sites if s["lv"] == k and s["route"]))
            named = (", ".join(f'<span class="route-name">{e(x)}</span>' for x in rts[:5])
                     + (f" and {len(rts) - 5} more route{'s' if len(rts) > 6 else ''}" if len(rts) > 5 else ""))
            said = list(dict.fromkeys(f"“{e(s['word'])}”" for s in sites if s["lv"] == k))[:3]
            parts.append(f'{", ".join(said[:-1]) + " or " + said[-1] if len(said) > 1 else said[0]} at {cls[k]} site{"s" if cls[k] != 1 else ""}' + (f" ({named})" if rts and not road else ""))
    focus = f'<p class="verdict__official">ODOT’s road-weather sensors: {"; ".join(parts)}.</p>' if parts else ""
    chips = ([("closed", len(closed))] if closed else []) + ([("partial", len(partial))] if partial else [])
    chips += [(k, cls.get(k, 0)) for k in ("snowice", "watch", "caution", "clear") if cls.get(k)]
    tally = "".join(f'<li class="{LEVELS["closed" if k == "closed" else "caution" if k in ("watch", "partial") else k][0]}"><span class="status-mark">'
                    f'{c} {"closure" + ("s" if c != 1 else "") if k == "closed" else "partial closure" + ("s" if c != 1 else "") if k == "partial" else ("sensor site" + ("s" if c != 1 else "") + " " + OH_WORDS[k])}'
                    f'</span></li>' for k, c in chips)
    if sw["none"]:
        tally += (f'<li class="{LEVELS["unknown"][0]}"><span class="status-mark">{sw["none"]} sensor site'
                  f'{"s" if sw["none"] != 1 else ""} with no current reading</span></li>')
    newest = max((s["t"] for s in sites), default=None)
    checked = report_time(late, fetched.astimezone(tz).strftime("%-I:%M %p %Z"), tz)
    n_cur = len(sites)
    meta = (f'ODOT publishes no road-conditions report{" for " + road if road else " statewide"}. These are ODOT’s road-weather sensors{scope}: '
            f'{n_cur} of its {sw["total"]} sensor site{"s" if sw["total"] != 1 else ""}{scope} gave a surface reading in the last 3 hours'
            + (f' (newest {old_time(newest, fetched, tz)}, ODOT’s time)' if newest else "")
            + (f'; {sw["none"]} more gave none or “Unknown”, which is not the same as dry' if sw["none"] else "")
            + f'. Each reads one spot of pavement, often a bridge deck. '
            + (f'Closures are ODOT’s incident list{scope}, checked {checked}. ' if sw["inc"] else
               f'ODOT’s incident list did not load at our {checked} check. ')
            + f'For crashes, construction and the latest, see <a href="{OH_LINK}">{OH_SITE}</a> right before you drive.')
    if road and sw["wx"] and not sw["total"]:
        meta = (f'ODOT publishes no road-conditions report for {road}, and lists no road-weather sensor on it. '
                + (f'Closures are ODOT’s incident list on {road}, checked {checked}. ' if sw["inc"] else
                   f'ODOT’s incident list did not load at our {checked} check. ')
                + f'See <a href="{OH_LINK}">{OH_SITE}</a> right before you drive.')
    if not sw["wx"]:
        meta = (f'ODOT publishes no road-conditions report{" for " + road if road else " statewide"}, and its road-sensor list did not load at our {checked} check. '
                + ('Closures are ODOT’s incident list. ' if sw["inc"] else 'Its incident list did not load either. ')
                + f'See <a href="{OH_LINK}">{OH_SITE}</a> right before you drive.')
    verdict = (f'<section data-nosnippet class="verdict {LEVELS[lv][0]}" aria-label="{e(road + " in Ohio" if road else "Ohio")} road status now">'
               f'<p class="verdict__source">{right_now(late, tz)} {"on " + e(road) + " in Ohio" if road else "across Ohio"}, from ODOT’s closures and road sensors '
               f'(ODOT has no {"" if road else "statewide "}road report)</p>'
               f'<h2 class="verdict__label">{e(label)}</h2>{focus}<ul class="tally">{tally}</ul>'
               f'<p class="verdict__meta">{meta}</p></section>')

    def inc_li(r, lv_):
        head = r["roadStatus"] or r["category"] or "Incident"
        way = (r.get("direction") or "").lower()
        where = ", ".join(x for x in (r["route"] or r["routeName"], way if "direction" in way or "bound" in way else "") if x)
        return (f'<li class="{LEVELS[lv_][0]}"><span class="status-mark">{e(head)}</span>'
                f'<span class="segments__where">{e(where or "Ohio")}</span>'
                + (f'<span class="segments__fc">ODOT: “{e(r["description"])}”</span>' if r.get("description") else "") + '</li>')
    rows = [inc_li(r, "closed") for r in closed] + [inc_li(r, "caution") for r in partial]
    inc_html = ""
    if sw["inc"]:
        inc_html = (f'<h2>Closures{e(scope)}</h2>' + (f'<ul class="segments">{"".join(rows[:8])}</ul>' if rows else
                    f'<p class="note">No road closures{scope} in ODOT’s incident list at our {checked} check.</p>')
                    + (f'<details class="segments-more"><summary>{len(rows) - 8} more</summary><ul class="segments">'
                       f'{"".join(rows[8:])}</ul></details>' if len(rows) > 8 else ""))
    elif sw["wx"]:
        inc_html = f'<h2>Closures{e(scope)}</h2><p class="note">ODOT’s incident list did not load at our {checked} check. See <a href="{OH_LINK}">{OH_SITE}</a>.</p>'

    def li(s):
        lv_ = "caution" if s["lv"] == "watch" else s["lv"]
        where = s["where"] or s["route"] or f'Sensor site {s["id"]}'
        said = "; ".join(f'{x["name"]}: {x["status"]}' if (x["name"] or "").strip().lower() not in oh_ohgo.NO_NAME else x["status"]
                         for x in s["sensors"][:4])
        return (f'<li class="{LEVELS[lv_][0]}"><span class="status-mark">{e(s["word"])}</span>'
                f'<span class="segments__where">{e(where)}{f", {e(s["county"])}" if s["county"] else ""}</span>'
                f'<span class="segments__fc">ODOT sensor{"s" if len(s["sensors"]) > 1 else ""}: {e(said)}. '
                f'{e(old_time(s["t"], fetched, tz))}</span></li>')
    bad = [s for s in sites if s["lv"] != "clear"]
    dry = [s for s in sites if s["lv"] == "clear"]
    seg = ""
    if sites:
        first = bad[:8]
        rest = bad[8:] + dry
        seg = (f'<h2>Road sensors{e(scope)}, worst first</h2>'
               + (f'<ul class="segments">{"".join(li(s) for s in first)}</ul>' if first else
                  f'<p class="note">Every ODOT sensor{e(scope)} reporting now reads dry ({len(dry)} site{"s" if len(dry) != 1 else ""}).</p>')
               + (f'<details class="segments-more"><summary>{len(rest)}{" more" if first else ""} sensor site{"s" if len(rest) != 1 else ""}'
                  f'{(", all dry" if len(rest) > 1 else ", dry") if not bad[8:] else ""}</summary><ul class="segments">{"".join(li(s) for s in rest)}</ul></details>'
                  if rest else ""))
    if sites and not road:  # persona usefulness 3 (Ohio build 1b): a driver on I-77 finds its sites without reading all of them
        seg = (f'<h2>Road sensors, worst first</h2>'
               + (f'<ul class="segments">{"".join(li(s) for s in bad[:8])}</ul>' if bad else
                  f'<p class="note">Every ODOT sensor reporting now reads dry ({len(dry)} site{"s" if len(dry) != 1 else ""}).</p>')
               + (f'<p class="note">{len(bad) - 8} more site{"s" if len(bad) > 9 else ""} that {"are" if len(bad) > 9 else "is"} not dry: '
                  f'in the route folds below.</p>' if len(bad) > 8 else "")
               + ohio_by_route(sites, li, road_pages or {}))
    if road and not sw["total"] and sw["wx"]:
        seg = f'<h2>Road sensors{e(scope)}</h2><p class="note">ODOT lists no road-weather sensor{e(scope)}.</p>'
    if split:  # Q46 road page: a short box (where a closure is, first; review 2026-12-29), the long sensor caveat in its fold
        inc_s = (f'No road closures on {e(road)} in ODOT’s incident list, checked {checked}.' if sw["inc"] and not (closed or partial) else
                 f'Closures from ODOT’s incident list, checked {checked}.' if sw["inc"] else
                 f'ODOT’s incident list did not load at our {checked} check.')
        sens_s = ("its road-sensor list did not load" if not sw["wx"] else f"it lists no road-weather sensor on {e(road)}" if not sw["total"] else
                  f'its road sensors: {n_cur} of {sw["total"]} site{"s" if sw["total"] != 1 else ""} gave a surface reading in the last 3 hours'
                  + (f' (newest {old_time(newest, fetched, tz)}, ODOT’s time)' if newest else "")
                  + (f'; {sw["none"]} more gave none or “Unknown”, which is not the same as dry' if sw["none"] else ""))
        shut = closed + partial
        box_list = ('<ul class="checklist">' + "".join(
            f'<li><strong>{e(r["roadStatus"] or r["category"] or "Closure")}</strong>'
            + (f', {e(w.lower())}' if "bound" in (w := r.get("direction") or "").lower() or "both" in w.lower() else "")
            + (f'. ODOT: “{e(r["description"])}”' if r.get("description") else "") + "</li>" for r in shut[:2])
            + (f'<li><a href="#closures">{len(shut) - 2} more</a> in the closures list below</li>' if len(shut) > 2 else "") + "</ul>") if shut else ""
        verdict = (f'<section data-nosnippet class="verdict {LEVELS[lv][0]}" aria-label="{e(road)} in Ohio road status now">'
                   f'<p class="verdict__source">{right_now(late, tz)} on {e(road)} in Ohio, from ODOT’s closures and road sensors (ODOT has no road report)</p>'
                   f'<h2 class="verdict__label">{e(label)}</h2>{box_list}<ul class="tally">{tally}</ul>'
                   f'<p class="verdict__meta">ODOT publishes no road-conditions report for {e(road)}; {sens_s}. {inc_s} '
                   f'See <a href="{OH_LINK}">{OH_SITE}</a> right before you drive.</p></section>')
        if sites:
            seg += ('<p class="note">Each sensor reads one spot of pavement, often a bridge deck; it is not a report on the whole road. '
                    'ODOT’s words and times.</p>')
        return (verdict, inc_html, seg), label, lv
    return verdict + nws_card + roads_html + inc_html + seg, label, lv


OH_SHORT = {"snowice": "snow or ice", "watch": "ice or snow watch", "caution": "wet", "clear": "dry"}
OH_ONE = {"snowice": "reads snow or ice", "watch": "flags an ice or snow watch", "caution": "reads wet", "clear": "reads dry"}


def ohio_by_route(sites, li, road_pages):
    """The Ohio hub's sensor sites grouped by route: one fold per interstate (I-70, I-71, ... I-270, I-480), then US routes
    and state routes in one fold each, by route number; worst first inside a route. Counts in our words, rows in ODOT's."""
    groups = {}
    nat = lambda t: [int(x) if x.isdigit() else x.lower() for x in re.split(r"(\d+)", t or "")]  # 'CR9' before 'CR40'
    for s in sorted(sites, key=lambda s: (oh_ohgo.route_key(s["route"]), oh_ohgo.RANK[s["lv"]], nat(s["where"]))):
        k = oh_ohgo.route_key(s["route"])[0]
        groups.setdefault(s["route"] if k == 0 else ("US routes", "State routes", "Other roads and sites")[k - 1], []).append(s)

    def tally(rs):
        n = {}
        for s in rs:
            n[s["lv"]] = n.get(s["lv"], 0) + 1
        # persona P2: 'all dry' read as a verdict on the whole route; these are spot sensors and say so
        if len(rs) == 1:
            return f'1 sensor site, {OH_ONE[rs[0]["lv"]]}'
        if list(n) == ["clear"]:
            return f'{len(rs)} sensor sites, all read dry'
        return (f'{len(rs)} sensor sites: '
                + ", ".join(f"{n[k]} {OH_SHORT[k]}" for k in ("snowice", "watch", "caution", "clear") if n.get(k)))
    blocks = []
    for g, rs in groups.items():
        rp = road_pages.get(g)
        blocks.append(f'<details class="segments-more" id="{e(re.sub(r"[^a-z0-9]+", "-", g.lower()))}"><summary>{e(g)}: {tally(rs)}</summary>'
                      f'<ul class="segments">{"".join(li(s) for s in rs)}</ul>'
                      + (f'<p class="note"><a href="{rp}">{e(g)} in Ohio: its sensors, closures and ODOT cameras</a></p>' if rp else "")
                      + '</details>')
    return (f'<h2 id="by-route">Road sensors by route</h2><p class="note">Every ODOT sensor site with a reading in the last 3 hours, '
            f'interstates first. Each reads one spot of pavement, not the whole route. Place names from ODOT’s site list, '
            f'with its district and site codes left out; sensor names and readings are ODOT’s own.</p>{"".join(blocks)}')


def ohgo_road_page(c, sw, cams, fetched, manifest):
    """An Ohio road page (/roads/i-70-ohio/, OWNER D54 Ohio build 1c): ODOT's closures and road-weather sensors on the route
    (ohio_hub_html with road=), NWS alerts along it, then ODOT's cameras in road order. ODOT publishes no road-conditions
    report, so the page never says a road is clear: 'Dry' is what the sensors read. Returns (html, worst, label, said)."""
    tz, short, route = oh_ohgo.OH_TZ, c["short"], c["route"]
    checked = fetched.astimezone(tz).strftime("%-I:%M %p %Z")
    late = feed_late(list(oh_ohgo.FILES))
    nws = road_alerts_html(c, f"{short} in Ohio", fetched, tz, spots="our cameras", above="ODOT closures and sensor readings")
    if sw:
        top, label, lv = ohio_hub_html(sw, fetched, nws, road=route)
        n = len(sw["sites"])
        said = "; ".join(x for x in (
            "ODOT closure list" if sw["inc"] else "",
            (f"{n} ODOT road-sensor site{'s' if n != 1 else ''}" if n else "no ODOT road-sensor reading now") if sw["wx"] else "") if x)
    else:
        lv, label, said = "unknown", "ODOT data not loaded", ""
        top = (f'<section data-nosnippet class="verdict {LEVELS[lv][0]}" aria-label="{e(short)} in Ohio road status now">'
               f'<p class="verdict__source">On {e(short)} in Ohio, from ODOT’s closures and road sensors (ODOT has no road report)</p>'
               f'<h2 class="verdict__label">{e(label)}</h2><p class="verdict__meta">ODOT’s closures and road-sensor readings did not load '
               f'at our {checked} check, so we can’t say what they are now. See <a href="{OH_LINK}">{OH_SITE}</a> right before you drive.</p>'
               f'</section>')
        none_box, top = top, top + nws
    path = f"/roads/{c['slug']}/"
    title = f"{short} Ohio Road Conditions & Webcams | Conditions Now"
    desc = (f"{short} road conditions across Ohio, {c['between']}: ODOT's closures and road-weather sensor readings on {route} "
            f"and {len(c['cams'])} live cameras. Updated about every 15 minutes; open for the latest.")
    along = "south to north" if c.get("order") == "south-north" else "west to east"
    cam_html = "".join(
        f'<figure class="cam{old_cls(m, fetched)}"><img src="{m["site_url"]}" alt="{e(short)} Ohio webcam: {e(m["title"])}" '
        f'width="640" height="480" {LAZY if i else ""}decoding="async">'
        f'<figcaption data-nosnippet><span>{e(m["title"])}</span>{cam_when(m, fetched, checked, tz)}'
        f'</figcaption></figure>' for i, m in enumerate(cams)) or no_cams_html(manifest or {}, c["slug"])
    trail = [(HOME_CRUMB, "/"), ("Ohio", "/states/ohio/"), (short, None)]
    body = f"""
{crumbs_html(trail)}
<h1 class="page-title">{e(short)} Ohio road conditions</h1>
<p class="route-line">{shield(route)}<span>{e(route)} across Ohio, {e(c['between'])}</span></p>
{late_html(late, "ODOT’s OHGO", OH_LINK, OH_SITE, tz, what="data")}
{top}
<h2>{e(short)} Ohio webcams</h2>
<div class="cams">{cam_html}</div>
<p class="note">Camera images from the Ohio Department of Transportation (<a href="{OH_LINK}">{OH_SITE}</a>), {along}. {e(c.get("cam_note", ""))}{road_cards(manifest, c["slug"], "ODOT")}</p>
<!--ROADS-->
<h2>Before you go</h2>
<ul class="checklist"><li>Check crashes, closures and road work on <a href="{OH_LINK}">{OH_SITE}</a> right before you leave.</li>
<li>ODOT publishes no road-conditions report: its sensors read single spots, often bridge decks, so look at the cameras too. Open interstate can ice over within the hour.</li></ul>
<p class="note">Road closures, sensor readings and camera images from the Ohio Department of Transportation via the
<a href="https://publicapi.ohgo.com/">OHGO public API</a>, as published (ODOT: public domain). Forecasts and alerts from the
<a href="https://www.weather.gov/">National Weather Service</a>.</p>
"""
    if SIMPLE:  # Q46 road pages step 2b (OWNER D64): same facts, pass-page order; a failure keeps the old layout
        try:
            if sw:
                (box, inc, seg), _, _ = ohio_hub_html(sw, fetched, road=route, split=True)
            else:
                box, inc, seg = none_box, "", ""
            n_inc, n_site = len(sw["closed"]) + len(sw["partial"]) if sw else 0, (sw or {}).get("total", 0)
            body = simple_road_body(
                trail=trail, h1=f"{e(short)} Ohio road conditions",
                route_line=f'<p class="route-line">{shield(route)}<span>{e(route)} across Ohio, {e(c["between"])}</span></p>',
                status=(late_html(late, "ODOT’s OHGO", OH_LINK, OH_SITE, tz, what="data") if sw else "") + box, cams=cams,  # no data: the box says so once
                none_html="" if cams else cam_html + (f'<p class="note">{e(c["cam_note"])}</p>' if c.get("cam_note") else ""), name=f"{short} Ohio", route=route, order=along, fetched=fetched, tz=tz,
                credit_line=cam_credit("the Ohio Department of Transportation", copied=True), weather=nws,
                folds=[("closures", f"Closures on {e(route)}" + (f" ({n_inc})" if n_inc else "" if sw and sw["inc"] else ": list not loaded"),
                        drop_h2(inc), n_inc > 2),  # the box quotes up to 2; open when it lists more
                       ("sensors", f"ODOT road sensors on {e(route)}, worst first" + (f" ({n_site} sites)" if n_site > 1 else ""), drop_h2(seg),
                        bool(sw and (sw["cls"].get("snowice") or sw["cls"].get("watch")))),  # review: where the ice is, open
                       ("cams", (f"All {len(cams)} cameras" if len(cams) > 1 else "The camera") if cams else "", (
                           f'<div class="cams">{cam_html}</div><p class="note">Camera images from the Ohio Department of Transportation '
                           f'(<a href="{OH_LINK}">{OH_SITE}</a>), {along}. {e(c.get("cam_note", ""))}{road_cards(manifest, c["slug"], "ODOT")}</p>') if cams else ""),
                       ("about", "Before you go",
                        f'<ul class="checklist"><li>Check crashes, closures and road work on <a href="{OH_LINK}">{OH_SITE}</a> right before you leave.</li>'
                        f'<li>ODOT publishes no road-conditions report: its sensors read single spots, often bridge decks, so look at the cameras too. '
                        f'Open interstate can ice over within the hour.</li></ul>')],
                related="",
                tail='<p class="note">Road closures, sensor readings and camera images from the Ohio Department of Transportation via the '
                     '<a href="https://publicapi.ohgo.com/">OHGO public API</a>, as published (ODOT: public domain). Forecasts and alerts from the '
                     '<a href="https://www.weather.gov/">National Weather Service</a>.</p>')
        except Exception as ex:
            print(f"simple road layout failed for {c['slug']}: {type(ex).__name__}: {ex}")
    img = f'{BASE}/cams/{cams[0]["pass"]}/{cams[0]["cam"]}.jpg' if cams else None
    ld = {"@context": "https://schema.org", "@type": "WebPage", "@id": f"{BASE}{path}", "url": f"{BASE}{path}",
          "name": title, "description": desc, "inLanguage": "en-US",
          "isPartOf": {"@type": "WebSite", "name": "Conditions Now", "url": f"{BASE}/"},
          "breadcrumb": crumbs_ld([(n_, f"{BASE}{u or path}") for n_, u in trail])}
    page = head(title, desc, path, social(title, desc, path, img, f"{short} Ohio webcam") + json_ld(ld)) + body + FOOT
    return page, lv, label, said



AZ_LINK, AZ_SITE = "https://az511.com/", "az511.com"


def az_said(r):
    """ADOT's sentence for one event as shown: its words unchanged, only the space ADOT leaves before . , ; ! or ?
    dropped ('from MP 269 to MP 271 . Width Restriction', live 2027-01-01) and runs of spaces made one."""
    said = r.get("desc") or " ".join(x for x in (r.get("sub"), r.get("way_words")) if x) or "ADOT event"
    return re.sub(r"\s+([.,;!?])(?=\s|$)", r"\1", " ".join(said.split()))


def az_event_li(r, tz, now):
    """One ADOT event in ADOT's own sentence, with its direction when the sentence lacks it, and ADOT's update time."""
    said = az_said(r)
    tag = {"closed": "Closed", "ramp": "Ramp closed", "crash": "Crash", "incident": "Incident", "work": "Road work",
           "hours": "Closure at set hours"}.get(r["kind"], "")
    when = []
    if r.get("t_start") and r["t_start"] > now:
        when.append(f"starts {old_time(r['t_start'], now, tz)}")
    if r.get("t_end"):
        when.append(f"ADOT’s planned end {old_time(r['t_end'], now, tz)}")
    if r.get("t_upd"):
        when.append(f"updated {old_time(r['t_upd'], now, tz)}")
    cls = LEVELS["closed" if r["kind"] == "closed" else "caution" if r["kind"] in ("crash", "ramp", "incident", "hours") else "unknown"][0]
    meta = "; ".join(when)
    return (f'<li class="{cls}"><span class="status-mark">{e(tag)}</span>'
            f'<span class="segments__where">{e(said)}</span>'
            + (f'<span class="segments__fc">{e(meta[:1].upper() + meta[1:])}</span>' if meta else "") + "</li>")


def az_road_page(c, sw, cams, fetched, manifest):
    """An Arizona road page (/roads/i-17-arizona/, OWNER D62a): ADOT's closures and crashes on the route (az511 events), its
    road-weather stations' point readings, ADOT's alerts that name the route, NWS alerts, then ADOT's cameras (our copies only
    when az511 lets an image through; never worked around). ADOT publishes no road-conditions report, so the page never says
    a road is clear, snowy or dry. Returns (html, level, label, said)."""
    tz, short, route = az511.AZ_TZ, c["short"], c["route"]
    checked = fetched.astimezone(tz).strftime("%-I:%M %p %Z")
    late = feed_late([az511.EV_FILE])
    lv, label, said = az511.headline(sw, route)
    when = report_time(late, checked, tz)
    nws = road_alerts_html(c, f"{short} in Arizona", fetched, tz, spots="our cameras", above="ADOT closures and sensor readings")
    rows = (sw or {}).get("rows") or {}
    top_rows = rows.get("closed", []) + rows.get("crash", []) + rows.get("incident", []) + rows.get("ramp", [])
    if sw and sw["ev"]:
        meta = (f'ADOT publishes no road-conditions report for {e(route)} (no snow, ice or chain wording). This is ADOT’s list of '
                f'closures and crashes on {e(short)} in Arizona, checked {when}.')
    else:
        meta = (f'ADOT publishes no road-conditions report for {e(route)}, and its closure and crash list did not load at our {checked} check, '
                f'so we can’t say what it is now.')
    meta += f' See <a href="{AZ_LINK}">{AZ_SITE}</a> right before you drive.'
    verdict = (f'<section data-nosnippet class="verdict {LEVELS[lv][0]}" aria-label="{e(short)} in Arizona road status now">'
               f'<p class="verdict__source">On {e(short)} in Arizona, from ADOT’s closure list{" and road sensors" if c.get("wx") else ""}</p>'
               f'<h2 class="verdict__label">{e(label)}</h2><p class="verdict__meta">{meta}</p></section>')
    ev_html = ""
    if sw and sw["ev"]:
        later = "".join(az_event_li(r, tz, fetched) for r in rows.get("later", []))
        hours = "".join(az_event_li(dict(r, kind="hours"), tz, fetched) for r in rows.get("hours", []))
        work = rows.get("work", [])
        ev_html = (f'<h2 id="alerts">ADOT closures and crashes on {e(short)}</h2>'
                   + (f'<ul class="segments">{"".join(az_event_li(r, tz, fetched) for r in top_rows)}</ul>' if top_rows else
                      f'<p class="note">No {"other closure" if hours else "closure"}, crash or other incident on ADOT’s list for {e(short)} now.</p>')
                   + (f'<p class="note">Closures at set hours (ADOT’s schedule, which we read as off at our check; ADOT’s own times '
                      f'are in its sentence):</p><ul class="segments">{hours}</ul>' if hours else "")
                   + (f'<p class="note">Closures ADOT has planned in the next 7 days:</p><ul class="segments">{later}</ul>' if later else "")
                   + (f'<details class="segments-more"><summary>{len(work)} road work notice{"s" if len(work) != 1 else ""}</summary>'
                      f'<ul class="segments">{"".join(az_event_li(r, tz, fetched) for r in work)}</ul></details>' if work else "")
                   + f'<p class="note">ADOT’s own sentences, {"south to north" if c.get("order") == "south-north" else "west to east"}, '
                     f'checked {when}.{" " + e(c["scope_note"]) if c.get("scope_note") else ""}</p>')
    al = (sw or {}).get("alerts") or []
    al_html = (f'<h2>ADOT notices naming {e(short)}</h2><ul class="checklist">'
               + "".join(f'<li>{e(a["msg"])}</li>' for a in al) + "</ul>") if al else (
        f'<p class="note">ADOT’s statewide notices did not load at our {checked} check.</p>' if sw and not sw["al"] else "")
    st_html = ""
    if c.get("wx"):
        st = (sw or {}).get("stations") or []
        if not sw or not sw["wx"]:
            st_html = f'<h2>ADOT road sensors on {e(short)}</h2><p class="note">ADOT’s road-weather readings did not load at our {checked} check.</p>'
        else:
            lis = "".join(
                f'<li class="{LEVELS["caution" if s["cold"] or s["odd"] else "unknown"][0]}"><span class="status-mark">{e(s["where"][:1].upper() + s["where"][1:])}</span>'
                f'<span class="segments__where">' + "; ".join(x for x in (
                    f'pavement {s["surface"]:.0f}°F' if s.get("surface") is not None else "",
                    f'air {s["air"]:.0f}°F' if s.get("air") is not None else "",
                    f'grip “{e(s["grip"])}” (ADOT’s word)' if s.get("grip") else "") if x)
                + f'</span><span class="segments__fc">ADOT’s reading {e(old_time(s["t"], fetched, tz))}</span></li>' for s in st)
            gap = (f' {sw["none"]} more gave no reading in the last 3 hours, which is not the same as a dry road.' if sw["none"] else "")
            st_html = (f'<h2>ADOT road sensors on {e(short)}</h2>'
                       + (f'<ul class="segments">{lis}</ul>' if lis else f'<p class="note">No current reading from ADOT’s road-weather stations on {e(short)}.</p>')
                       + f'<p class="note">Point readings at {sw["of"]} ADOT road-weather stations on {e(short)}, west to east, ADOT’s time. '
                         f'Each reads one spot of pavement; it is not a report on the whole road.{gap}</p>')
    along = "south to north" if c.get("order") == "south-north" else "west to east"
    cam_html = "".join(
        f'<figure class="cam{old_cls(m, fetched)}"><img src="{m["site_url"]}" alt="{e(short)} Arizona webcam: {e(m["title"])}" '
        f'width="640" height="360" {LAZY if i else ""}decoding="async">'
        f'<figcaption data-nosnippet><span>{e(m["title"])}</span>{cam_when(m, fetched, checked, tz)}'
        f'</figcaption></figure>' for i, m in enumerate(cams)) or no_cams_html(manifest or {}, c["slug"])
    path = f"/roads/{c['slug']}/"
    title = c.get("title") or f"{short} Arizona Road Conditions & Webcams | Conditions Now"
    desc = (f"{short} road conditions in Arizona, {c['between']}: ADOT's closures and crashes"
            + (", road-sensor readings" if c.get("wx") else "") + f" and {len(c['cams'])} ADOT cameras. "
            "Updated about every 15 minutes; open for the latest.")
    trail = [(HOME_CRUMB, "/"), (short, None)]
    body = f"""
{crumbs_html(trail)}
<h1 class="page-title">{e(short)} Arizona road conditions</h1>
<p class="route-line">{shield(route)}<span>{e(route)} in Arizona, {e(c['between'])}</span></p>
{late_html(late, "ADOT’s AZ511", AZ_LINK, AZ_SITE, tz, what="closure list")}
{verdict}
{nws}
{ev_html}
{al_html}
{st_html}
<h2>{e(short)} Arizona webcams</h2>
<div class="cams">{cam_html}</div>
<p class="note">Camera images from the Arizona Department of Transportation (<a href="{AZ_LINK}">{AZ_SITE}</a>), {along}. {e(c.get("cam_note", ""))}{road_cards(manifest, c["slug"], "ADOT")}</p>
<!--ROADS-->
<h2>Before you go</h2>
<ul class="checklist"><li>Check closures, crashes and road work on <a href="{AZ_LINK}">{AZ_SITE}</a> right before you leave.</li>
<li>ADOT publishes no road-conditions report, so this page can’t tell you whether {e(short)} is snowy or icy: look at the cameras and the weather alerts too.</li></ul>
<p class="note">Closures, crashes, road-weather readings and camera images from the Arizona Department of Transportation via the
<a href="https://az511.com/developers/doc">AZ511 developer API</a>, as published. Forecasts and alerts from the
<a href="https://www.weather.gov/">National Weather Service</a>.</p>
"""
    if SIMPLE:  # Q46 road pages step 2b (OWNER D64): same facts, pass-page order; a failure keeps the old layout
        try:
            n_top, n_st = len(top_rows), len((sw or {}).get("stations") or [])
            if top_rows:  # review 2026-12-29: where the closure or crash is, in ADOT's sentence, in the box
                box_list = ('<ul class="checklist">' + "".join(f'<li>ADOT: “{e(az_said(r))}”</li>' for r in top_rows[:2])
                            + (f'<li><a href="#alerts">{n_top - 2} more</a> in ADOT’s list below</li>' if n_top > 2 else "") + "</ul>")
                verdict = verdict.replace('<p class="verdict__meta">', box_list + '<p class="verdict__meta">', 1)
            body = simple_road_body(
                trail=trail, h1=f"{e(short)} Arizona road conditions",
                route_line=f'<p class="route-line">{shield(route)}<span>{e(route)} in Arizona, {e(c["between"])}</span></p>',
                status=(late_html(late, "ADOT’s AZ511", AZ_LINK, AZ_SITE, tz, what="closure list") if sw and sw["ev"] else "") + verdict, cams=cams,
                none_html="" if cams else cam_html + (f'<p class="note">{e(c["cam_note"])}</p>' if c.get("cam_note") else ""), name=f"{short} Arizona", route=route, order=along, fetched=fetched, tz=tz,
                credit_line=cam_credit("the Arizona Department of Transportation", copied=True), weather=nws,
                folds=[("alerts", f"ADOT closures and crashes on {e(short)}" + (f" ({n_top})" if n_top else ""), drop_h2(ev_html), bool(n_top)),
                       ("notices", f"ADOT notices naming {e(short)}" + (f" ({len(al)})" if len(al) > 1 else ""), drop_h2(al_html), bool(al)),
                       ("sensors", f"ADOT road sensors on {e(short)}" + (f" ({n_st})" if n_st > 1 else ""), drop_h2(st_html),
                        any(x["cold"] or x["odd"] for x in (sw or {}).get("stations") or [])),  # as Ohio's ice: where the cold pavement is, open
                       ("cams", (f"All {len(cams)} cameras" if len(cams) > 1 else "The camera") if cams else "", (
                           f'<div class="cams">{cam_html}</div><p class="note">Camera images from the Arizona Department of Transportation '
                           f'(<a href="{AZ_LINK}">{AZ_SITE}</a>), {along}. {e(c.get("cam_note", ""))}{road_cards(manifest, c["slug"], "ADOT")}</p>') if cams else ""),
                       ("about", "Before you go",
                        f'<ul class="checklist"><li>Check closures, crashes and road work on <a href="{AZ_LINK}">{AZ_SITE}</a> right before you leave.</li>'
                        f'<li>ADOT publishes no road-conditions report, so this page can’t tell you whether {e(short)} is snowy or icy: look at the '
                        f'cameras and the weather alerts too.</li></ul>')],
                related="",
                tail='<p class="note">Closures, crashes, road-weather readings and camera images from the Arizona Department of Transportation via the '
                     '<a href="https://az511.com/developers/doc">AZ511 developer API</a>, as published. Forecasts and alerts from the '
                     '<a href="https://www.weather.gov/">National Weather Service</a>.</p>')
        except Exception as ex:
            print(f"simple road layout failed for {c['slug']}: {type(ex).__name__}: {ex}")
    img = f'{BASE}/cams/{cams[0]["pass"]}/{cams[0]["cam"]}.jpg' if cams else None
    ld = {"@context": "https://schema.org", "@type": "WebPage", "@id": f"{BASE}{path}", "url": f"{BASE}{path}",
          "name": title, "description": desc, "inLanguage": "en-US",
          "isPartOf": {"@type": "WebSite", "name": "Conditions Now", "url": f"{BASE}/"},
          "breadcrumb": crumbs_ld([(n_, f"{BASE}{u or path}") for n_, u in trail])}
    page = head(title, desc, path, social(title, desc, path, img, f"{short} Arizona webcam") + json_ld(ld)) + body + FOOT
    return page, lv, label, said

CORRIDOR_SEGMENTS = {"odot-rw": odot_segments, "idaho-511": idaho_segments, "wsdot-alerts": wsdot_segments,
                     "nd-rcrs": nd_segments, "mdt-rwis": mdt_segments, "mn-511": mn_segments}
# Road pages with the agency's alert list: each row has a place and a closure flag we read (wa_alerts.road_label, road_top)
ALERTS = {"wsdot-alerts": lambda run_dir, c: wsdot_road_rows(run_dir, c), "nd-rcrs": lambda run_dir, c: nd_road_rows(run_dir, c),
          "odot-rw": lambda run_dir, c: odot_road_rows(run_dir, c), "idaho-511": lambda run_dir, c: idaho_road_rows(run_dir, c),
          "mn-511": lambda run_dir, c: mn_road_rows(run_dir, c)}


# 511MT map legend wording for each road-condition code (511mt.net legend, read 2026-11-28).
MDT_WORDS = {"dry": "Dry", "dry_normal": "Dry", "wet": "Wet", "slush": "Slush", "icy_patches": "Icy Patches", "icy": "Icy",
             "packed_snow_patches": "Packed Snow Patches", "packed_snow": "Packed Snow", "snow_covered": "Snow Covered",
             "severe_driving_conditions": "Severe Driving Conditions",  # what the feed really sends (first seen 2026-12-20, Bozeman Pass)
             "road_closed": "Road Closed", "roadclosed": "Road Closed", "season_closed": "Closed for the season"}


def mdt_word(code):
    """MDT's legend words for one code of its feed; a code we have not met keeps its own words. Until 2026-12-20 the pass pages
    dropped such a code: Bozeman Pass said "No current report" while MDT had "severe_driving_conditions" on it."""
    if code in MDT_WORDS:
        return MDT_WORDS[code]
    print(f"MDT: a road-condition code we don't know: {code[:60]}")
    if code.startswith("severe"):
        return "Severe Driving Conditions"
    if "clos" in code:
        return "Closed for the season" if "season" in code else "Road Closed"
    return code.replace("_", " ").capitalize()


def mdt_rank(w):
    """Place in MDT's legend, worst first; words that are not in it come after the closed and severe ones."""
    return MDT_RANK.index(w) if w in MDT_RANK else 1.5


def mdt_level(w):
    """Colour of one MDT word. Severe driving conditions stand above snow in MDT's legend, so they are never amber; words that are
    not in the legend are never an all-clear."""
    if w == "Severe Driving Conditions":
        return "snowice"
    lv = classify({"road": w})
    return "caution" if w not in MDT_RANK and lv in ("clear", "unknown") else lv


def mdt_status(run_dir, p):
    """MDT road condition for the highway segments over the pass (segment ids in passes.json, mdt_segments).
    Each segment's value is a comma list of codes, e.g. "snow_covered,reduced_vis"; "unknown" means no report."""
    data = load_run_json(run_dir, "mdt_road_conditions.json")
    if not data:
        return None
    road, vis = [], False
    for sid in p.get("mdt_segments", []):
        for code in str((data.get(sid) or {}).get("road_condition") or "").split(","):
            code = code.strip().lower()
            if code == "reduced_vis":
                vis = True
            elif code and code != "unknown" and mdt_word(code) not in road:
                road.append(mdt_word(code))
    if not road:
        return None
    st = {"road": "; ".join(road), "weather": "Reduced visibility" if vis else "", "temp": "", "restrictions": [],
          "where": p.get("mdt_where", ""), "updated": None}
    if "Severe Driving Conditions" in road and not any(w in road for w in ("Road Closed", "Closed for the season")):
        st.update(level="snowice", label="Severe driving conditions")
    elif (odd := [w for w in road if w not in MDT_RANK]) and classify(st) in ("clear", "caution"):
        st.update(level="caution", label=odd[0])
    return st


UDOT_WAYS = {"EB": "eastbound", "WB": "westbound", "NB": "northbound", "SB": "southbound"}
UDOT_NONE = re.compile(r"(no report|none|unknown|n/?a)?", re.I)  # words that say nothing about the road
UDOT_SHUT = re.compile(r"\s*closed\.?\s*", re.I)  # UDOT's RoadCondition word for a closed direction
UDOT_RWIS_MAX = timedelta(hours=2)  # a sensor reading older than this is left out (Soldier Summit's was weeks old on 2026-12-25)
# UDOT stamps all ~280 segments at once and watches its site only on weekdays 7 am-6 pm (its disclaimer): on 2026-12-25 every
# segment said "Dry" from one 08:09Z stamp while the Alta camera showed snow. An older stamp is no current report, never clear.
UDOT_MAX_AGE = timedelta(hours=3)


def udot_ways(rows, field):
    """[(UDOT's word, our direction word)] for one field, one per row (one row per direction of the segment)."""
    return [(txt(r.get(field)), UDOT_WAYS.get((re.search(r"\((EB|WB|NB|SB)\)\s*$", str(r.get("RoadwayName"))) or [None, ""])[1], ""))
            for r in rows]


def udot_parts(rows, field):
    """The directions that say something: [(word, "")] once when every direction says the same word, else [(word, direction)]."""
    said = udot_ways(rows, field)
    some = [(w, d) for w, d in said if not UDOT_NONE.fullmatch(w)]
    if some and len({w for w, _ in some}) == 1 and len(some) == len(said):  # every direction says the same
        return [(some[0][0], "")]
    return some


def udot_said(rows, field):
    """One UDOT field over a segment's rows (one row per direction): the word once when every direction says it, else each
    direction's word with its direction ('Snowy (eastbound); Wet (westbound)'). Words as UDOT published them."""
    return "; ".join(f"{w} ({d})" if d else w for w, d in dict.fromkeys(udot_parts(rows, field)))  # two segments one way: once


def udot_quoted(parts):
    """UDOT's words in quotes and our direction words outside them: 'eastbound \u201cDry\u201d; westbound \u201cSnowy\u201d'."""
    return "; ".join(f"{d} \u201c{w.strip().rstrip('.')}\u201d" if d else f"\u201c{w.strip().rstrip('.')}\u201d"
                     for w, d in dict.fromkeys(parts))  # two segments one way saying the same: named once


def udot_rwis(run_dir, p, now=None):
    """UDOT's road-weather sensor on the pass (udot_rwis = UDOT's MountainPassId): its own surface word and temperatures, as a
    sentence, or "" when it has no reading within UDOT_RWIS_MAX. A measurement, not UDOT's road report: shown, never coloured."""
    if not p.get("udot_rwis"):
        return ""
    now = now or datetime.now(timezone.utc)
    for r in load_run_json(run_dir, "udot_mountainpasses.json") or []:
        if str(r.get("MountainPassId")) != str(p["udot_rwis"]) or not r.get("LastUpdated"):
            continue
        t = datetime.fromtimestamp(r["LastUpdated"], timezone.utc)
        if not timedelta(minutes=-10) <= now - t <= UDOT_RWIS_MAX:
            return ""
        parts = []
        surf = txt(r.get("SurfaceStatus"))
        if surf and not UDOT_NONE.fullmatch(surf):
            parts.append(f"road surface \u201c{surf}\u201d")
        for k, what in (("SurfaceTemp", "road"), ("AirTemperature", "air")):
            try:
                v = float(r.get(k))
            except (TypeError, ValueError):
                continue
            if -60 < v < 140:
                parts.append(f"{what} {round(v)}\u00b0F")
        if not parts:
            return ""
        where = re.sub(r"^\S+\s*@\s*", "", txt(r.get("StationName"))).strip() or "the pass"
        return f"{', '.join(parts)} at {where}, {local(t, ZoneInfo(p.get('tz', 'America/Denver')))}"
    return ""


def udot_stale(run_dir, p, now=None):
    """Q44 sampler: UDOT's rows for this pass are in this run's feed but older than UDOT_MAX_AGE (UDOT restamps only on
    weekdays 7 am-6 pm, so every evening the Utah passes say 'No current report'). That is UDOT's routine answer, not a
    missing signal; a failed feed, a missing segment or a blank row are not this."""
    data = load_run_json(run_dir, "udot_roadconditions.json")
    if not data:
        return False
    segs = {str(x) for x in p["udot_road"]["segs"]}
    rows = [r for r in data if str(r.get("Id")) in segs]
    stamps = [r["LastUpdated"] for r in rows if isinstance(r.get("LastUpdated"), (int, float))]
    return bool(rows) and len(stamps) == len(rows) and (now or datetime.now(timezone.utc)) - datetime.fromtimestamp(
        min(stamps), timezone.utc) > UDOT_MAX_AGE


def udot_status(run_dir, p, now=None):
    """UDOT's road-condition report for the segment over the pass (udot_road.segs: UDOT segment Ids, both directions), its
    restriction, and UDOT's road sensor there. None when UDOT says nothing about the road (an empty or 'No Report' row)."""
    data = load_run_json(run_dir, "udot_roadconditions.json")
    if not data:
        return None
    segs = {str(x) for x in p["udot_road"]["segs"]}
    rows = [r for r in data if str(r.get("Id")) in segs]
    if not rows:
        print(f"UDOT: none of {p['slug']}'s segments {sorted(segs)} in the feed")
    stamps = [r["LastUpdated"] for r in rows if isinstance(r.get("LastUpdated"), (int, float))]
    if not stamps or (now or datetime.now(timezone.utc)) - datetime.fromtimestamp(min(stamps), timezone.utc) > UDOT_MAX_AGE:
        return None
    road = udot_said(rows, "RoadCondition")
    if not road:
        return None
    restr = []
    if limit := udot_said(rows, "Restriction"):
        restr.append(("Chains and tires", limit))
    elif rows and all(txt(r.get("Restriction")).lower() == "none" for r in rows):
        restr.append(("Restrictions", "None"))  # UDOT's word in its Restriction field
    try:
        sensor = udot_rwis(run_dir, p, now)
    except (TypeError, ValueError, OverflowError, OSError) as ex:  # an odd sensor row never takes the road report with it
        print(f"UDOT sensor failed for {p['slug']}: {type(ex).__name__}: {ex}")
        sensor = ""
    if sensor:
        restr.append(("UDOT road sensor", sensor))
    limits = udot_parts(rows, "Restriction")
    every = [(w, d) for w, d in udot_ways(rows, "Restriction") if w]
    ways = [d for _, d in limits if d]
    restr_q = udot_quoted(every if ways else limits) if limits else ""
    quoted = {"road": udot_quoted(udot_parts(rows, "RoadCondition")),
              # the board row's chain line: UDOT's words with our direction words outside, no "UDOT: Restriction" field name
              "restr": restr_q,
              # every direction's restriction, the ones saying "None" too, so a one-way rule reads as one way; "" when UDOT left it blank
              "chains": ("UDOT: Restriction " + restr_q) if limits else
                        "UDOT: Restriction \u201cNone\u201d" if restr and restr[0] == ("Restrictions", "None") else "",
              # the rule holds in only some directions: the answer says which ("Required, westbound only")
              # only when every other direction says "None": a blank or "No Report" direction is not a direction without a rule
              "way": " and ".join(dict.fromkeys(ways)) if ways and len(ways) < len(rows) and all(
                  txt(r.get("Restriction")).lower() == "none" for r, (w, _) in zip(rows, udot_ways(rows, "Restriction"))
                  if UDOT_NONE.fullmatch(w)) else ""}
    # closed in some directions while every other direction reports a road: say which ("Closed eastbound"), as for ODOT's one_way()
    parts = udot_parts(rows, "RoadCondition")
    shut = list(dict.fromkeys(d for w, d in parts if d and UDOT_SHUT.fullmatch(w)))
    label = f"Closed {' and '.join(shut)}" if shut and len(parts) == len(rows) and len(shut) < len(parts) else None
    return {"road": road, "weather": udot_said(rows, "WeatherCondition"), "temp": "", "restrictions": restr, "udot_q": quoted, "label": label,
            "where": p["udot_road"].get("search", ""),
            # UDOT's text report filtered to this segment's name, as for Idaho 511 (same 511 software)
            "link": "https://www.udottraffic.utah.gov/roadconditions?search=" + quote(p["udot_road"]["search"]) if p["udot_road"].get("search") else None,
            "updated": datetime.fromtimestamp(min(stamps), timezone.utc)}


def road_next(run_dir, p, fetched, roads=None):
    """Official sections of the road up to the pass (config mdt_next, idaho_next, odot_next), and Idaho 511's events there (idaho_up): the ones that join the pass's own at either
    end, checked 2026-12-18 against the end points in each agency's own map. MacDonald Pass read "Wet" and "Snow on the road?
    None reported" while MDT had both sides of it Snow Covered; Monida said "Wet" (Idaho 511) while MDT had Icy Patches on the
    Montana side. Words are the agency's own; never part of the pass's own status or history."""
    out = []
    for key, name, dot, read in (("idaho_next", "idaho_winterroads.json", "Idaho 511", idaho_next),
                                 ("mdt_next", "mdt_road_conditions.json", "MDT", mdt_next),
                                 ("odot_next", "odot_rw_reports.json", "ODOT", lambda d, p: odot_next(run_dir, d, p))):
        if not p.get(key):
            continue
        data, own = load_run_json(run_dir, name), dot == AGENCY.get(p["state"])
        lt = feed_late([name])
        if not data:  # the page already says so of its own agency's feed; of the other one it must be said here
            out += [] if own else [{"where": "", "dot": dot, "own": own, "lost": True, "words": [], "also": "", "lv": "unknown", "word": ""}]
            continue
        for x in read(data, p):
            h = (fetched - x["updated"]).total_seconds() / 3600 if x.get("updated") else 0
            out.append(dict(x, dot=dot, own=own, old_h=h if h >= STALE_HOURS else None, late_t=lt["t"] if lt and not own else None))
    return out + (idaho_up(run_dir, p, roads or {}) if p.get("idaho_up") else [])


def idaho_up(run_dir, p, roads):
    """Crashes, closures and work that Idaho 511 lists on the Idaho side of a pass in another state (config idaho_up: Teton's ID 33 from
    Driggs, Raynolds' ID 87), as more lines of road_next(). Until 2026-12-19 both pages had only the road surface there, so a closed
    ID 33 would not have been on the Teton page. Never part of the pass's own status: that road is in Wyoming or Montana."""
    spec = p["idaho_up"]
    road = f'{spec["route"]} between {spec["from"]} and {spec["to"]}'
    base = {"dot": "Idaho 511", "own": False, "lv": "unknown", "word": "", "surface": ""}
    try:
        found = idaho_road_events(run_dir, dict(p, route=spec["route"], idaho_road=spec), roads)
    except Exception as ex:
        print(f"Idaho 511 alerts failed for {p['slug']} ({spec['route']}): {type(ex).__name__}: {ex}")
        found = None
    if found is None:
        return [dict(base, line=f"Crashes and closures on {road}: Idaho 511\u2019s list did not load at this check")]
    shut, maybe, out = wa_alerts.shut(found), wa_alerts.maybe_shut(found), []
    new = [r for r in found["rows"] if not r["old"] and not r["later"]]
    hot = [] if shut else [r for r in new if r in maybe] + [r for r in new if not r["planned"] and r["off"] <= wa_alerts.SUMMIT_MI
                                                            and r["type"] in ("accidentsAndIncidents", "closures")]
    for r in found["rows"][:CLOSURES_MAX]:
        at = wa_alerts.where(r, found)
        if at.startswith("over "):  # this road ends at the state line: nothing here is "over" the pass
            at = f"the last {-r['mp'][0]:.0f} mi to {found['anchor']}"
        place = spec["route"] + (" " if at.startswith("at ") else ", ") + at
        x = dict(base, short=place, where=place, words=[r["cat"]], also=f'{alert_quote(r)} ({alert_meta(r, found, False)})')
        if r in shut:
            x.update(lv="closed", word=f'Closed {r["way"]}'.strip())
            x["words"] = [x["word"]]
            print(f"Idaho 511 alerts: {p['slug']}: {x['word']}, {place}")
        elif hot and r is hot[0]:  # one at the top of the page; the others are in the list
            x.update(hot=True, word=r["cat"])
        out.append(x)
    if len(found["rows"]) > CLOSURES_MAX:
        out.append(dict(base, line=f'{count_of(len(found["rows"]) - CLOSURES_MAX, "more event")} on {road}: see Idaho 511'))
    if not shut and not maybe:
        out.append(dict(base, line=f"No closure listed: Idaho 511\u2019s event list, checked {hm(found['t'], found['tz'], True)}, has none on {road}"
                        + (" right now; one is listed for other hours or days" if any(r["later"] and r["full"] for r in found["rows"]) else "")
                        + (f". It doesn\u2019t cover {p['route']} over the pass" if p["state"] in NOT_CARRIED else "")))
    return out


def mdt_next(data, p):
    """MDT's joining sections, worst word first."""
    try:
        with open(os.path.join(ROOT, "config", "mdt_sections.json")) as f:
            names = json.load(f)["sections"]
    except Exception:
        names = {}
    out = []
    for x in p["mdt_next"]:
        codes = {c.strip().lower() for i in x["ids"] for c in str((data.get(i) or {}).get("road_condition") or "").split(",")}
        words = sorted({mdt_word(c) for c in codes - {"", "unknown", "reduced_vis"}}, key=mdt_rank)
        where = x.get("name") or (mdt_place(names[x["ids"][0]][1]) if x["ids"][0] in names else "")
        if where:
            lvs = [(mdt_level(w), w) for w in words if w in MDT_RANK]
            lv, word = min(lvs, key=lambda x: LEVEL_ORDER.index(x[0])) if lvs else ("unknown", "")
            out.append({"where": where, "words": words, "also": "reduced visibility" if "reduced_vis" in codes else "", "lv": lv, "word": word,
                        "surface": word})
    return out


def idaho_next(rows, p):
    """Idaho 511's joining segments, by their Id in its feed; the name shown is the feed's own of this run. An Id that is gone,
    or now lies elsewhere, is left out and logged, never guessed."""
    by, out = {str(r.get("Id")): r for r in rows}, []
    for i in p["idaho_next"]:
        r = by.get(i)
        pts = [pts for ln in (r or {}).get("EncodedPolyline") or [] for pts in [decode_polyline(ln)]]
        if not any(seg_km(p["lat"], p["lon"], a, b) <= IDAHO_NEXT_KM for ln in pts for a, b in zip(ln, ln[1:])):
            print(f"idaho_next: {p['slug']}: segment {i} is {'elsewhere' if r else 'gone'}; left out (re-run scripts/discover.py)")
            continue
        where, mp = idaho_place(r.get("LocationDescription"))
        road, special = txt(r.get("Overall Status")), txt(r.get("Special Conditions"))
        if re.fullmatch(r"(no report|none|n/?a)?", road, re.I):
            road = ""
        parts = split_special(special)
        rule = next((t for t in parts if re.search(r"chain|traction", t, re.I)), "")
        lv = classify({"road": road, "restrictions": [("Special conditions", special)] if special else []})
        out.append({"short": where, "where": where + (f", mileposts {mp[0]:g} to {mp[1]:g}" if mp else ""), "words": [road] if road else [],
                    "also": special, "special": special, "lv": lv, "surface": road, "chains": rule,
                    "word": road if road and classify({"road": road}) == lv else rule or special or road,
                    "updated": datetime.fromtimestamp(r["LastUpdated"], timezone.utc) if r.get("LastUpdated") else None})
    return out


def odot_next(run_dir, data, p):
    """ODOT's reports on the joining sections, by highway and the name ODOT gives them (config odot_next: [highway, name]),
    both directions in one line. Willamette Pass said "Snow on the road? None reported" (its own report: bare pavement) while ODOT
    had "Snow Pack Breaking Up" on Willamette Pass East, 7 miles of the same climb (2026-12-18). ODOT drops a report when it
    expires, often overnight: then the line says there is none; when all are gone the list goes too."""
    meta = (load_run_json(run_dir, "odot_rw_metadata.json") or {}).get("road-weather-items", {})
    out = []
    for route, name in p["odot_next"]:
        rows = [r for r in data.get("road-weather-reports", []) if norm_route(r.get("location", {}).get("route-id")) == norm_route(route)
                and odot_name(r)[0] == name and None not in sum(odot_ends(r), ()) and seg_km(p["lat"], p["lon"], *odot_ends(r)) <= IDAHO_NEXT_KM]
        st = odot_both(rows, meta)
        short = ("" if norm_route(route) == norm_route(p["odot_route"]) else re.sub(r"(?<=[A-Z])(?=\d)", " ", route) + ", ") + odot_place(name)
        if not st or st["expired"]:
            out.append({"short": short, "where": short, "words": [], "also": "", "lv": "unknown", "surface": "", "word": "", "gone": True})
            continue
        loc = rows[0]["location"]
        mp = sorted(x for x in (loc["start-location"].get("start-milepost"), loc["end-location"].get("end-milepost")) if isinstance(x, (int, float)))
        road = "" if re.fullmatch(r"(no report|none|n/?a)?", st["road"].strip(), re.I) else st["road"]
        said = dict(st["restrictions"])
        chains, lv = said.get("Chains and tires", ""), classify(st)
        rule = chain_answer([chains]) if chains else None
        out.append({"short": short, "where": short + (f", mileposts {mp[0]:.0f} to {mp[1]:.0f}" if len(mp) == 2 and mp[1] - mp[0] >= 1 else ""),
                    "words": [road] if road else [], "also": "; ".join(x for x in (chains, said.get("Notes", "")) if x), "lv": lv, "surface": road,
                    "chains": chains, "updated": st["updated"],
                    "word": road.split("; ")[0] if road and classify({"road": road}) == lv else chain_words(rule)[:1].upper() + chain_words(rule)[1:] if rule else road})  # worst direction first
    if any(x.get("gone") for x in out):
        print(f"odot_next: {p['slug']}: no report now for {', '.join(x['short'] for x in out if x.get('gone'))}")
    return [] if all(x.get("gone") for x in out) else out


IDAHO_NEXT_KM = 35  # a joining segment starts at most about 20 miles from the summit; farther ones are another trip's news
LEVEL_ORDER = ["closed", "snowice", "caution", "clear", "unknown"]  # worst first


def next_worse(nxt, st, level):
    """[(the agency's word, [sections])], worst first, for the joining sections with snow, ice or a closure that the pass
    itself does not have, and a new crash near the pass ("hot"); else []."""
    severe = "Severe Driving Conditions"  # red like snow, but above it in MDT's legend
    worse = [x for x in nxt or [] if x.get("hot") or (x["lv"] in ("closed", "snowice")
             and LEVEL_ORDER.index(x["lv"]) < LEVEL_ORDER.index(level))
             or (x["word"] == severe and level == "snowice" and severe not in ((st or {}).get("road") or ""))]
    by = {}
    for x in sorted(worse, key=lambda x: 0.5 if x.get("hot") else LEVEL_ORDER.index(x["lv"])):
        by.setdefault(x["word"], []).append(next_place(x))
    return list(by.items())


def next_place(x):
    """A joining section's name, with the agency when it is not the pass's own, and its age when the report is old."""
    return ", ".join([x.get("short") or x["where"]] + ([] if x["own"] else [x["dot"]]) + ([f"reported {age_words(x['old_h'])} ago"] if x.get("old_h") else []))


def next_rule(nxt, st, level, ans):
    """(the rule in plain words, [sections]) when a joining section requires chains or traction tires and the pass's own rule (ans) is
    weaker, else None. next_worse() compares only the colour, so Bennett Pass ("Spots of Ice", carry chains) did not say at the top or
    on the boards that ODOT required chains on White River, the way up from US 26 (2026-12-19). Advice alone stays in the answers."""
    if level == "closed":
        return None
    own = 0 if not ans or ans.startswith("Check ") else chain_rank(ans)
    shown = {w for w, _ in next_worse(nxt, st, level)}
    more = [(chain_rank(a), chain_words(a), next_place(x)) for x in nxt or [] if x.get("chains") and (a := chain_answer([x["chains"]]))
            and not (x["word"] in shown and not (x["surface"] and x["surface"].startswith(x["word"])))]  # its rule is already the word shown
    more = [m for m in more if m[0] >= 3 and m[0] > own]
    if not more:
        return None
    top = max(more, key=lambda m: m[0])
    return top[1], [place for _, words, place in more if words == top[1]]


def next_rule_words(nxt, st, level, ans, short=False):
    """'Stricter on the road up to the pass: chains or traction tires required, White River'; '' without one."""
    rule = next_rule(nxt, st, level, ans)
    if not rule:
        return ""
    up = "n the road up" if short else "n the road up to the pass"
    head = ("O" if not ans or ans in NO_CHAIN_RULE or ans.startswith("Check ") else "Stricter o") + up
    return f"{head}: {rule[0]}" + ("" if short else f", {' and '.join(rule[1])}")


def next_head(level, short=False):
    """What stands before those words. With no report for the pass itself there is nothing to be worse than."""
    road = "n the road up" if short else "n the road up to the pass"
    return ("O" if level == "unknown" else "Worse o") + road


def next_words(worse):
    """'Snow Covered, Avon to MacDonald Pass and MacDonald Pass to Helena; Wet, ...'."""
    return "; ".join(f"{w}, {' and '.join(places)}" for w, places in worse)


def next_tag(nxt, st, level, state):
    """Board row: the same warnings, short."""
    worse, own = next_worse(nxt, st, level), chain_rule(st, level, state)
    rule = next_rule_words(nxt, st, level, own and own[0], True)
    return ((f'<span class="pass-row__chains">{next_head(level, True)}: {e("; ".join(w for w, _ in worse))}</span>' if worse else "")
            + (f'<span class="pass-row__chains">{e(rule)}</span>' if rule else ""))


def next_html(nxt, tz):
    """The answers row that lists every joining section, with the agency when it is not the pass's own."""
    def words(x):
        said = f'<strong>{e("; ".join(x["words"]))}</strong>' if x["words"] else f"no road report from {e(x['dot'])}"
        return (said + (f"; {e(x['also'])}" if x["also"] else "")
                + (f" (old report: {age_words(x['old_h'])} old)" if x.get("old_h") else "")
                + (f" (as of our {hm(x['late_t'], tz)} check; not loaded since)" if x.get("late_t") else ""))
    links = dict(DOT_NAMES.values())

    def other(dot):
        return f'<a href="{links[dot]}">{e(dot)}</a>'
    li = "".join(f"<li>{other(x['dot'])}\u2019s report for the other side did not load at this check</li>" if x.get("lost") else f"<li>{e(x['line'])}</li>" if x.get("line") else
                 f"<li>{e(x['where'])}{'' if x['own'] else ', ' + other(x['dot'])}: {words(x)}</li>" for x in nxt or [])
    return f'<dt>Road up to the pass</dt><dd><ul class="answers__list">{li}</ul></dd>' if li else ""


def next_answers(nxt, rows):
    """"Snow on the road? None reported" is about the agency's section at the pass only. When a joining section has snow, ice,
    a chain rule or a closure, the shown answer says so; the stored answers (history, board changes) stay the pass's own."""
    nxt = nxt or []

    def said(xs, key):
        by = {}
        for x in xs:
            by.setdefault(x["dot"], dict())[x[key]] = 1
        return " and ".join(f"{dot} has " + " and ".join(f"\u201c{w}\u201d" for w in ws) for dot, ws in by.items())
    shut = [x for x in nxt if x["lv"] == "closed"]
    snow = [x for x in nxt if x["lv"] == "snowice" and SNOW_WORDS.search(NO_SNOW.sub("", x["surface"]))]
    chains = [x for x in nxt if x.get("chains")]
    out = []
    for q, a, d in rows:
        if q == "Open?" and shut and a == "No closure reported":
            a, d = "Closed on the road up", f"{said(shut, 'word')} on the road up to the pass, below."
        elif q == "Open?" and shut and a.startswith("Check "):  # Teton: we carry no report for the pass itself
            d = f"{d} {said(shut, 'word')} on the road up to the pass, below."
        elif q == "Chains?" and chains and a in ("Not reported", "None reported"):
            a, d = "On the road up", f"{said(chains, 'chains')} on the road up to the pass, below."
        elif q == "Chains?" and a not in NO_CHAIN_RULE and (more := [x for x in chains if chain_rank(chain_answer([x["chains"]])) > chain_rank(a)]):
            a, d = f"{a} at the pass; stricter on the road up", f"{d.rstrip('.')} at the pass. {said(more, 'chains')} on the road up to it, below."
        elif q == "Snow on the road?" and snow and a in ("None reported", "Not reported"):
            # the agency's own words at the pass, then the road up; a sentence of ours ('This feed doesn't describe ...') is not repeated
            a, d = "On the road up", (f"{d} at the pass. {said(snow, 'surface')} on the road up to it, below." if "\u201c" in d
                                      else f"{said(snow, 'surface')} on the road up to the pass, below.")
        elif q == "Snow on the road?" and snow and a not in ("Yes", "In places", "Not reported", "Unknown", "Possible") and not a.startswith("Check "):
            d = f"{d} at the pass. {said(snow, 'surface')} on the road up to it, below."  # special_snow()
        out.append((q, a, d))
    return out


def chain_rank(a):
    """How strict a chain answer is, so that a stricter rule on the road up is not hidden behind the pass's own."""
    a = ONE_WAY.sub("", a) if a else a
    return (0 if a in NO_CHAIN_RULE else 1 if a in ("Advised", "Traction tires advised") else 2 if a.startswith("Carry") else
            3 if a.startswith(("Required for some", "Traction tires required", "Traction devices required for some")) else 4 if a.startswith(("Chains or traction", "Traction devices required")) else
            5 if a.startswith("Required, except") else 6)


# Worst first, by the 511MT legend; "Closed for the season" goes last (planned winter closures, not today's hazard).
MDT_RANK = ["Road Closed", "Severe Driving Conditions", "Snow Covered", "Packed Snow", "Icy", "Packed Snow Patches",
            "Icy Patches", "Slush", "Wet", "Closed for the season", "Dry"]
MDT_SMALL = {"to", "with", "of", "the", "over", "through", "thru", "near", "and", "at", "in", "on", "from", "continuing"}


def mdt_place(desc):
    """MDT section description (published in capitals) -> readable case, keeping route names (US-2, MT-200, S-209, I-90),
    state codes (MT/ID) and compass letters as written."""
    out = []
    for i, w in enumerate(str(desc).split()):
        core = w.strip("(),")
        if re.match(r"^(US|MT|I|S)-?\d", core) or re.match(r"^[A-Z]{2}/[A-Z]{2}$", core) or core in ("US", "MT", "MM", "MP", "N", "S", "E", "W", "NW", "NE", "SW", "SE"):
            out.append(w)
        elif i and core.lower() in MDT_SMALL:
            out.append(w.lower())
        else:
            t = w.lower().capitalize() if not w[:1] in "(" else "(" + w[1:].lower().capitalize()
            t = re.sub(r"\bMc([a-z])", lambda m: "Mc" + m.group(1).upper(), t)
            t = t.replace("Macdonald", "MacDonald")
            t = re.sub(r"([/-])([a-z])", lambda m: m.group(1) + m.group(2).upper(), t)
            t = re.sub(r"^(\(?)Jct\b", r"\1Jct", t)
            out.append(t)
    return " ".join(out)


def mt_statewide(run_dir):
    """Montana hub: MDT's statewide picture from mt3/road_conditions.json (all ~1,100 sections on the 511MT map) named by
    config/mdt_sections.json. Interstate sections (one record per direction) count once, listing both directions'
    conditions, as /roads/i-90-montana/ does. Returns None when the run has no MDT feed."""
    data = load_run_json(run_dir, "mdt_road_conditions.json")
    try:
        with open(os.path.join(ROOT, "config", "mdt_sections.json")) as f:
            meta = json.load(f)
    except Exception:
        return None
    if not data:
        return None
    secs, inter = meta.get("sections", {}), meta.get("interstates", {})
    groups = {}
    for sid, v in data.items():
        route, desc, start = secs.get(sid) or ["", "", 0.0]
        base = route[:7] if route[:7] in inter else None
        key = (base, desc.upper()) if base else ("id", sid)
        g = groups.setdefault(key, {"route": inter.get(base, ""), "where": mdt_place(desc) if desc else "Section not named in MDT's list",
                                    "start": start, "rc": route, "words": [], "vis": False, "ids": []})
        g["ids"].append(sid)
        for code in str((v or {}).get("road_condition") or "").split(","):
            code = code.strip().lower()
            if code == "reduced_vis":
                g["vis"] = True
            elif code and code != "unknown":
                w = mdt_word(code)
                if w not in g["words"]:
                    g["words"].append(w)
    counts, rows, worsts, inter_w, vis, inter_rows = {}, [], {}, {}, 0, {}
    for g in groups.values():
        words = sorted(g["words"], key=lambda w: MDT_RANK.index(w) if w in MDT_RANK else len(MDT_RANK))
        vis += 1 if g["vis"] else 0
        if not words:
            counts["none"] = counts.get("none", 0) + 1
            if g["route"]:  # Q40 P3: every interstate section in road order, a no-report one included
                inter_rows.setdefault(g["route"], []).append(
                    {"where": g["where"], "lv": "unknown", "start": g["start"],
                     "cond": "No report from MDT" + ("; reduced visibility" if g["vis"] else "")})
            continue
        worst = words[0]
        worsts[worst] = worsts.get(worst, 0) + 1
        if g["route"]:  # Q40: per interstate, how many sections carry each worst word
            iw = inter_w.setdefault(g["route"], {"n": 0})
            iw["n"] += 1
            iw[worst] = iw.get(worst, 0) + 1
        bucket = ("season" if worst == "Closed for the season" else "dry" if worst == "Dry"
                  else "unknown" if worst not in MDT_RANK  # a code we can't place is never an all-clear
                  else mdt_level(worst))
        counts[bucket] = counts.get(bucket, 0) + 1
        if g["route"]:
            inter_rows.setdefault(g["route"], []).append(
                {"where": g["where"], "start": g["start"], "lv": {"season": "closed", "dry": "clear"}.get(bucket, bucket),
                 "cond": "; ".join(words) + ("; reduced visibility" if g["vis"] else "")})
        if bucket == "dry":
            continue
        rows.append({"route": g["route"], "where": g["where"], "lv": "closed" if bucket == "season" else bucket,
                     "cond": "; ".join(words) + ("; reduced visibility" if g["vis"] else ""), "worst": worst,
                     "ids": g["ids"],
                     "key": (MDT_RANK.index(worst) if worst in MDT_RANK else 0, 0 if g["route"] else 1, g["route"], g["rc"],
                             g["start"])})
    rows.sort(key=lambda r: r["key"])
    for sh in inter.values():  # an interstate with no report at all still gets a line
        inter_w.setdefault(sh, {"n": 0})
    on_map = len({(r[:7], d.upper()) if r[:7] in inter else ("id", k) for k, (r, d, *_) in secs.items()})
    seen = {k for k in groups if k[0] != "id"}  # Q40 P3: an interstate section the feed leaves out still gets a row
    for sid, (route, desc, start, *_) in secs.items():
        base = route[:7]
        if base in inter and (base, desc.upper()) not in seen:
            seen.add((base, desc.upper()))
            inter_rows.setdefault(inter[base], []).append(
                {"where": mdt_place(desc), "lv": "unknown", "start": start, "cond": "No report from MDT"})
    for v in inter_rows.values():
        v.sort(key=lambda r: r["start"])  # MDT's linear order (I-15 Idaho line north, I-90/I-94 west to east)
    return {"total": len(groups), "rows": rows, "counts": counts, "worsts": worsts, "inter": inter_w, "vis": vis,
            "on_map": on_map, "inter_rows": inter_rows}


# Q40 Montana verdict chips: MDT's own legend words, grouped only where the legend repeats a word (Snow ..., Icy ...).
MT_CHIPS = [("closed", "Road Closed", ("Road Closed",)),
            ("closed", "Severe Driving Conditions", ("Severe Driving Conditions",)),
            ("snowice", "Snow Covered or Packed Snow", ("Snow Covered", "Packed Snow")),
            ("snowice", "Icy", ("Icy",)),
            ("snowice", "Packed Snow Patches or Icy Patches", ("Packed Snow Patches", "Icy Patches")),
            ("snowice", "Slush", ("Slush",)),
            ("caution", "Wet", ("Wet",)),
            ("clear", "Dry", ("Dry",)),
            ("closed", "Closed for the season", ("Closed for the season",))]


def mt_verdict_html(sw, link, cams=(), fetched=None, cams_page=None, road_pages=None, nws_card=""):
    """Montana hub first screen (Q40, 'montana road conditions' 27.1K/mo): can I drive across Montana right now? Verdict
    from MDT's 511MT section report in its legend words, one line per interstate, then the worst sections first with our
    copies of the MDT cameras on them (cams: {section id: [(pass slug, manifest cam)]}, from passes.json mdt_segments).
    MDT's feed has no update time and no crash or event closures, so the page says so and points to 511mt.net."""
    tz = ZoneInfo("America/Denver")
    n, rows, wc, c = sw["total"], sw["rows"], sw["worsts"], sw["counts"]
    host = e(link.split("//")[1].rstrip("/"))
    snowy = sum(wc.get(w, 0) for w in ("Snow Covered", "Packed Snow", "Icy", "Packed Snow Patches", "Icy Patches", "Slush"))
    reported = n - c.get("none", 0)
    odd = sum(k for w, k in wc.items() if w not in MDT_RANK)  # MDT wording we can't place
    if not reported:
        lv, label = "unknown", "MDT’s road report is unavailable"
    elif wc.get("Road Closed"):
        lv, label = "closed", "Road closures reported"
    elif wc.get("Severe Driving Conditions"):
        lv, label = "closed", "Severe driving conditions in places"
    elif snowy:
        lv = "snowice"
        label = f"No section marked Road Closed; snow, ice or slush on {snowy} of {n} sections"
    elif odd:
        lv, label = "unknown", f"MDT wording we can’t place on {odd} section{'s' if odd != 1 else ''}"
    elif wc.get("Wet"):
        lv, label = "caution", "No section marked Road Closed; wet in places, no snow or ice"
    elif wc.get("Dry"):
        lv, label = "clear", "No section marked Road Closed; dry where MDT reports"
    else:
        lv, label = "unknown", "No current report on open roads"
    parts = [f'{e(w.lower() if w not in ("Road Closed",) else "road closed")} on {wc[w]}' for w in
             ("Road Closed", "Severe Driving Conditions") if wc.get(w)]
    if snowy and lv == "closed":  # a snow verdict already says it in the label
        parts.append(f"snow, ice or slush on {snowy}")
    focus = (f'<p class="verdict__official">MDT reports {", and ".join(parts)} of its {n} road sections.</p>'
             if parts else "")
    inter = []
    snow_words = ("Snow Covered", "Packed Snow", "Icy", "Packed Snow Patches", "Icy Patches", "Slush")
    for sh, iw in sorted(sw["inter"].items()):
        k_n = iw["n"]
        worst = next((w for w in MDT_RANK if iw.get(w)), None)
        bad = sum(iw.get(w, 0) for w in snow_words)
        odd_i = sum(v for w, v in iw.items() if w != "n" and w not in MDT_RANK)
        if not k_n:
            dd = "no report from MDT right now"
        elif worst in ("Road Closed", "Severe Driving Conditions"):
            dd = "; ".join(f'{e(w)} on {iw[w]} of {count_of(k_n, "section")}' for w in ("Road Closed", "Severe Driving Conditions")
                           if iw.get(w)) + (f'; snow, ice or slush on {bad} more' if bad else "")
        elif bad:
            dd = f'Snow, ice or slush on {bad} of {count_of(k_n, "section")} (worst: {e(worst)})'
        elif odd_i:
            dd = f'wording we can’t place on {odd_i} of {count_of(k_n, "section")}'
        elif worst in ("Wet", "Closed for the season"):
            dd = f'{e(worst)} on {iw[worst]} of {count_of(k_n, "section")}, no snow or ice'
        else:
            dd = f'Dry on {"the only section" if k_n == 1 else f"all {k_n} sections"} MDT reports'
        rp = (road_pages or {}).get(sh)
        anchor = (f'#{sh.lower()}' if sw.get("inter_rows", {}).get(sh) else None)
        dt = f'<a href="{rp or anchor}">{e(sh)}</a>' if rp or anchor else e(sh)
        inter.append(f'<dt>{dt}</dt><dd>{dd}</dd>')
    focus += f'<dl>{"".join(inter)}</dl>' if inter else ""
    chips = [(lvl, words, sum(wc.get(w, 0) for w in ws)) for lvl, words, ws in MT_CHIPS]
    chips = [(lvl, words, k) for i, (lvl, words, k) in enumerate(chips) if k or i < 2] if reported else []
    if odd and reported:
        chips.append(("unknown", "wording we can’t place", odd))
    if c.get("none") and reported:
        chips.append(("unknown", "no report from MDT", c["none"]))
    tally = "".join(f'<li class="{LEVELS[lvl if k else "clear"][0]}"><span class="status-mark">{k} {e(words)}</span></li>'
                    for lvl, words, k in chips)
    extra = (f'<p class="verdict__stale">MDT also marks reduced visibility on {sw["vis"]} section'
             f'{"s" if sw["vis"] != 1 else ""}.</p>' if sw["vis"] else "")
    checked = fetched.astimezone(tz).strftime("%-I:%M %p %Z") if fetched else ""
    late = feed_late(["mdt_road_conditions.json"])
    asked = report_time(late, checked, tz)
    verdict = (f'<section data-nosnippet class="verdict {LEVELS[lv][0]}" aria-label="Montana road status now">'
               f'<p class="verdict__source">{right_now(late, tz)} across Montana, from MDT’s 511MT road report</p>'
               f'<h2 class="verdict__label">{e(label)}</h2>{focus}'
               f'<ul class="tally">{tally}</ul>{extra}'
               f'<p class="verdict__meta">Counts in MDT’s own 511MT map words for the {n} road-condition sections its feed '
               f'rates right now' + (f' (its map lists {sw["on_map"]:,}; the rest carry no report)' if sw.get("on_map", 0) > n else "")
               + f'; an interstate section counts once for both directions. Checked {asked}. MDT gives no update time for a section, and crashes, road work and other closures are not in '
               f'this report: check <a href="{link}">{host}</a> right before you drive.</p></section>')

    def li(r):
        where = f'{r["route"]}: {r["where"]}' if r["route"] else r["where"]
        return (f'<li class="{LEVELS[r["lv"]][0]}"><span class="status-mark">{e(r["cond"])}</span>'
                f'<span class="segments__where">{e(where)}</span></li>')
    live = [r for r in rows if r["worst"] != "Closed for the season"]
    season = [r for r in rows if r["worst"] == "Closed for the season"]
    first, rest = live[:8], live[8:] + season
    seg_html, cam_html, figs = "", "", []
    if rows:
        seg_html = (f'<h2>Worst roads first</h2><ul class="segments">{"".join(li(r) for r in first)}</ul>'
                    + (f'<details class="segments-more"><summary>{count_of(len(rest), "more section")} that {"is" if len(rest) == 1 else "are"} not dry, worst first'
                       f'</summary><ul class="segments">{"".join(li(r) for r in rest)}</ul></details>' if rest else "")
                    + '<p class="note">Section names as MDT publishes them; route numbers shown for interstates only.</p>')
        figs, shown = [], set()
        for r in [r for r in live if r["lv"] in ("closed", "snowice")]:  # worst first: pass cameras on snow/ice/closed sections
            for slug, m in [x for sid in r["ids"] for x in cams.get(sid, [])]:
                if slug in shown or len(figs) >= 4:
                    continue
                shown.add(slug)
                where = f'{r["route"]}: {r["where"]}' if r["route"] else r["where"]
                figs.append(f'<figure class="cam{old_cls(m, fetched)}"><img src="{m["site_url"]}" alt="Montana webcam: {e(m["title"])}" '
                            f'width="640" height="360" {LAZY if figs else ""}decoding="async">'
                            f'<figcaption data-nosnippet><span>{e(m["title"])} (<a href="/passes/{slug}/">pass page</a>)</span>'
                            f'<span>MDT on {e(where)}: {e(r["cond"])}</span>'
                            f'{cam_when(m, fetched, checked, tz)}</figcaption></figure>')
        if figs:
            cam_html = (f'<h3>Cameras on roads with snow or ice</h3><div class="cams">{"".join(figs)}</div>'
                        + '<p class="note">' + (f'<a href="{cams_page}">All our MDT cameras on one page, by highway</a>; '
                                                if cams_page else "")
                        + f'MDT’s other cameras are on <a href="{link}">{host}</a>.</p>')
    if cams_page and not figs:
        cam_html += f'<p class="board-intro__cams"><a href="{cams_page}">All our MDT cameras on one page, by highway</a></p>'
    # Q40 P3 (persona: a family on I-15): every section of each interstate in road order, in MDT's words. An interstate
    # with its own road page (I-90) links there instead of repeating it.
    ir, blocks = sw.get("inter_rows", {}), []
    for sh in sorted(ir):
        rs = ir[sh]
        if not rs:
            continue
        rp = (road_pages or {}).get(sh)
        way = {"I-15": ", Idaho line north to Canada", "I-90": ", Idaho line east to Wyoming",
               "I-94": ", Billings east to North Dakota"}.get(sh, "")  # MDT's linear order (config/mdt_sections.json note)
        if rp:
            blocks.append(f'<p id="{sh.lower()}"><a href="{rp}">{e(sh)} in Montana: all {len(rs)} sections, plus cameras</a></p>')
            continue
        nr = sum(1 for r in rs if r["lv"] == "unknown")
        way += f' ({nr} with no report from MDT)' if nr else ""
        lis = "".join(f'<li class="{LEVELS[r["lv"]][0]}"><span class="status-mark">{e(r["cond"])}</span>'
                      f'<span class="segments__where">{e(r["where"])}</span></li>' for r in rs)
        blocks.append(f'<details class="segments-more" id="{sh.lower()}"><summary>{e(sh)}: all {len(rs)} sections{way}'
                      f'</summary><ul class="segments">{lis}</ul></details>')
    inter_html = (f'<h2 id="interstates">Interstates, section by section</h2>{"".join(blocks)}'
                  f'<p class="note">Each interstate section counts once for both directions and lists both directions’ '
                  f'conditions; section names as MDT publishes them. ' + (f'Checked {asked}; c' if asked else 'C')
                  + f'rashes, road work and other closures are not in this report: check <a href="{link}">{host}</a>.</p>' if blocks else "")
    return verdict + nws_card + seg_html + cam_html + inter_html


def mt_statewide_html(sw, link):
    """Montana hub section from mt_statewide(): tally of every 511MT section and the ones that are not dry, worst first."""
    n, rows, c = sw["total"], sw["rows"], sw["counts"]
    parts = [("closed", "closed", c.get("closed", 0)), ("snowice", "snow, ice or slush", c.get("snowice", 0)),
             ("caution", "wet", c.get("caution", 0)), ("clear", "dry", c.get("dry", 0)),
             ("closed", "closed for the season", c.get("season", 0)), ("unknown", "no report from MDT right now", c.get("none", 0))]
    tally = "".join(f'<li class="{LEVELS[lv][0]}"><span class="status-mark">{k:,} of {n:,} sections: {words}</span></li>'
                    for lv, words, k in parts if k)

    def li(r):
        where = f'{r["route"]}: {r["where"]}' if r["route"] else r["where"]
        return (f'<li class="{LEVELS[r["lv"]][0]}"><span class="status-mark">{e(r["cond"])}</span>'
                f'<span class="segments__where">{e(where)}</span></li>')
    first, rest = rows[:10], rows[10:]
    seg_html = ""
    if rows:
        seg_html = (f'<h3>Sections that are not dry, worst first</h3><ul class="segments">{"".join(li(r) for r in first)}</ul>'
                    + (f'<details class="segments-more"><summary>{count_of(len(rest), "more section")}</summary>'
                       f'<ul class="segments">{"".join(li(r) for r in rest)}</ul></details>' if rest else ""))
    return (f'<h2 id="statewide">Montana road conditions statewide</h2>'
            f'<p>MDT’s 511MT map splits Montana’s highways and many local roads into {n:,} road-condition sections '
            f'(interstate sections counted once for both directions). Its feed gives no update time for a section, so check '
            f'the cameras and the map before you rely on one.</p>'
            f'<ul class="tally">{tally}</ul>{seg_html}'
            f'<p class="note">Condition wording is MDT’s own 511MT map legend; section names as MDT publishes them, with '
            f'route numbers shown for interstates only. Closures, crashes and road work are not listed here: check '
            f'<a href="{link}">{e(link.split("//")[1].rstrip("/"))}</a> right before you drive.</p>')


def strip_tags(h):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", h or ""))).strip()


def iowa_level(cond):
    """Iowa DOT winter-driving wording -> status level. Only wording we can map with confidence; else unknown."""
    t = cond.lower()
    if re.search(r"impassable|\bclosed\b|closure|travel not advised|travel is not advised", t):
        return "closed"  # Q40: Iowa DOT's purple "Travel Not Advised" sits next to Impassable, above covered roads
    if "generally clear" in t and not WATER_WORDS.search(t):
        return "clear"
    if re.search(r"travel not advised|covered|snow|\bice\b|icy|slush|frozen|slippery", t):
        return "snowice"
    if re.search(r"\bwet\b", t) or WATER_WORDS.search(t):
        return "caution"
    return "unknown"


def iowa_segments(run_dir, c):
    """Iowa DOT winter-driving segments on the corridor's route, in road order (west-east or south-north)."""
    data = load_run_json(run_dir, "iowa_winter_driving.json")
    feats = (((data or {}).get("data") or {}).get("mapFeaturesQuery") or {}).get("mapFeatures") or []
    rows = []
    for f in feats:
        title = f.get("title") or f.get("tooltip") or ""
        if not title.startswith(c["route"] + ":"):
            continue
        d = f.get("description") or ""
        m = re.search(r"<span data-test-desc-phrase=[^>]*>(.*?)</span>", d, re.S)
        cond = strip_tags(m.group(1)) if m else title.split(":", 1)[1].strip().rstrip(".")
        first = re.search(r"<p>(.*?)<span", d, re.S)
        where = strip_tags(first.group(1)).rstrip(". ") if first else ""
        fc = re.search(r"<p data-test-desc-ndfd>(.*?)</p>", d, re.S)
        fc = strip_tags(fc.group(1)) if fc else ""
        fc = re.sub(r"^Forecast Weather \(next 6 hours\):\s*", "", fc)
        bb = f.get("bbox") or [0, 0, 0, 0]
        key = (bb[0] + bb[2]) / 2 if c.get("order") == "lon" else (bb[1] + bb[3]) / 2
        i = 0 if c.get("order") == "lon" else 1  # ia_events.place(): Iowa DOT's 'Between A and B' runs in road order (A at lo)
        rows.append({"key": key, "kind": title.split(":", 1)[1].strip().rstrip("."), "cond": cond.rstrip("."),
                     "lo": min(bb[i], bb[i + 2]), "hi": max(bb[i], bb[i + 2]), "ends": ia_ends(where),
                     "where": where, "fc": fc, "lv": iowa_level(cond + " " + title),
                     "hot": 2 + next((i for i, x in enumerate(IA_CLASSES) if x[0] == ia_class(title)), len(IA_CLASSES))})
    return sorted(rows, key=lambda r: r["key"])


# Q40: Iowa DOT's 511 winter map legend, most severe first (iowadot.gov/511/road-condition-definitions, read 2026-12-13):
# Impassable or Closed, Travel Not Advised, Completely covered with ice, Completely Covered, Partially covered with ice,
# Partially Covered, Seasonal. Key, words on the hub, pattern on the segment's title wording, level.
IA_CLASSES = [("closed", "impassable or closed", r"impassable|\bclosed\b", "closed"),
              ("notravel", "travel not advised", r"travel (?:is )?not advised", "closed"),  # feed: 'Travel is not advised.'
              ("iceall", "completely covered with ice", r"completely covered with ice", "snowice"),
              ("covered", "completely covered", r"completely covered", "snowice"),
              ("icepart", "partially covered with ice", r"partially covered with ice", "snowice"),
              ("partial", "partially covered", r"partially covered", "snowice"),
              ("normal", "seasonal", r"seasonal", "clear")]
IA_FC_BAD = r"(?<!no )(?:snow|sleet|freezing|\bice\b|icy|blizzard|flurr|wintry)"
SNOW_ALERT = re.compile(r"blizzard|winter storm|winter weather|ice storm|snow squall|lake effect snow|freezing (?:rain|drizzle)", re.I)


def snow_alerts(got, now, hours=6):
    """NWS's snow and ice alerts ('Blizzard Warning', 'Winter Storm Warning', ...; no watches) that hold within the next
    `hours` in a ROAD_NWS / STATE_NWS entry, worst first, each name once; [] when none or NWS's alerts did not load.
    Iowa DOT's 6-hour forecast said 'Mostly cloudy. Wind gusts of up to 14 mph' on I-35 segments it reported impassable with
    white-outs, under an NWS Blizzard Warning with gusts to 50 mph (2026-12-23); our hub summed it up as 'mentions no snow,
    sleet or ice on any segment'. (Since 20:2xZ that day ia_fc_shown() drops such forecasts with or without alerts.)"""
    out = []
    for f, *_ in (got or {}).get("alerts") or ():
        pr = f["properties"]
        ev = pr.get("event") or ""
        if (pr.get("status") != "Actual" or pr.get("messageType") == "Cancel" or ev.endswith(("Watch", "Outlook"))
                or not SNOW_ALERT.search(ev)):
            continue
        try:
            onset = datetime.fromisoformat(pr["onset"]) if pr.get("onset") else None
        except (TypeError, ValueError):
            onset = None
        if onset and onset > now + timedelta(hours=hours):
            continue
        out.append((SEVERITY.index(pr["severity"]) if pr.get("severity") in SEVERITY else len(SEVERITY), ev))
    return list(dict.fromkeys(ev for _, ev in sorted(out)))


def ia_fc_shown(fc, snow=()):
    """Iowa DOT's 6-hour forecast for a segment only when it names snow, sleet or ice; otherwise "".
    Read 2026-12-23 20:2xZ in the blizzard: all 699 of Iowa DOT's winter-driving segments said only 'Mostly cloudy' or
    'Partly cloudy' plus 'Wind gusts of up to N mph' (11 mph on I-35 at Dows, 25 mph at most statewide) while NWS's grid at
    Dows had snow and blowing snow, gusts 35-39 mph, under a Blizzard Warning. A forecast that names no precipitation and
    understates the wind is not shown at all, with or without NWS alerts (snow kept for the callers; unused)."""
    return fc if fc and re.search(IA_FC_BAD, fc, re.I) else ""


def lower1(s):
    """'Between Exit 17 ...' -> 'between Exit 17 ...' (first letter only, so place names keep their capitals)."""
    return s[:1].lower() + s[1:]


def ia_class(kind):
    return next((k for k, _, pat, _ in IA_CLASSES if re.search(pat, kind or "", re.I)), "unknown")


def ia_statewide(run_dir):
    """Iowa hub (Q40): every Iowa DOT winter-driving segment statewide (iowa_winter_driving.json already holds all ~600),
    tallied by Iowa DOT's own legend wording, not-seasonal segments listed worst first. None when the copy is missing."""
    data = load_run_json(run_dir, "iowa_winter_driving.json")
    feats = (((data or {}).get("data") or {}).get("mapFeaturesQuery") or {}).get("mapFeatures")
    if not feats:
        return None
    lvl = {k: lv for k, _, _, lv in IA_CLASSES}
    cls, rows, fc_bad, gust, calm = {}, [], {}, 0, {}
    for f in feats:
        title = txt(f.get("title") or f.get("tooltip"))
        if ":" not in title:
            continue
        route, kind = (x.strip() for x in title.split(":", 1))
        kind = kind.rstrip(".")
        k = ia_class(kind)
        cls[k] = cls.get(k, 0) + 1
        d = f.get("description") or ""
        m = re.search(r"<span data-test-desc-phrase=[^>]*>(.*?)</span>", d, re.S)
        cond = strip_tags(m.group(1)).rstrip(".") if m else kind
        first = re.search(r"<p>(.*?)<span", d, re.S)
        where = strip_tags(first.group(1)).rstrip(". ") if first else ""
        seg = re.search(r"data-test-desc-segments='([^']*)'", d)
        seg = html.unescape(seg.group(1)).split(" -- ", 1)[-1].strip() if seg else ""
        fc = re.search(r"<p data-test-desc-ndfd>(.*?)</p>", d, re.S)
        fc = re.sub(r"^Forecast Weather \(next 6 hours\):\s*", "", strip_tags(fc.group(1))) if fc else ""
        if fc and re.search(IA_FC_BAD, fc, re.I):
            fc_bad[route] = fc_bad.get(route, 0) + 1
        g = re.search(r"gusts of up to (\d+) mph", fc, re.I)
        gust = max(gust, int(g.group(1))) if g else gust
        if k == "normal":
            if cond:
                calm[cond] = calm.get(cond, 0) + 1
            continue
        lv = lvl.get(k) or iowa_level(kind + " " + cond)
        bb = f.get("bbox") or [0, 0, 0, 0]
        rows.append({"route": route, "kind": kind, "cond": cond, "seg": seg, "where": where, "fc": fc, "lv": lv, "cls": k,
                     "bbox": bb})
    order = ["closed", "notravel", "iceall", "covered", "icepart", "partial", "unknown", "normal"]
    num = lambda x: int(re.sub(r"\D", "", x) or 0)
    kinds = {"I": 0, "US": 1, "IA": 2}
    rows.sort(key=lambda r: (order.index(r["cls"]), kinds.get(re.split(r"[- ]", r["route"])[0], 3), num(r["route"]),
                             r["route"], r["bbox"][0]))
    return {"total": sum(cls.values()), "routes": len({r for r in (txt(f.get("title")).split(":")[0] for f in feats) if r}),
            "cls": cls, "rows": rows, "fc_bad": fc_bad, "gust": gust,
            "calm": max(calm, key=calm.get) if calm else ""}  # Iowa DOT's own sentence for 'Seasonal'


def ia_statewide_html(sw, link, cams=(), fetched=None, interstates=("I-80", "I-35"), nws_card="", snow=(), events=None):
    """Iowa hub first screen (Q40, 'iowa road conditions' 40.5K/mo): can I drive across Iowa right now? Verdict from Iowa
    DOT's winter driving report in its legend words, its 6-hour forecast only where it names snow or ice, then the worst segments
    with our copies of the I-80 / I-35 cameras on them. Returns (top, rest). cams: [(route, lat, lon, manifest cam)].
    events: ia_hub_events_html()'s (html, shut): Iowa DOT's closures and crashes on every highway (D48 follow-up, 2026-12-24);
    a closure makes the headline red when the winter report has none, and an interstate's line names its own."""
    tz = CORRIDOR_TZ
    ev_html, shut = events or ("", [])
    n, cls, rows = sw["total"], sw["cls"], sw["rows"]
    words = {k: w for k, w, _, _ in IA_CLASSES}
    lvl = {k: lv for k, _, _, lv in IA_CLASSES}
    host = e(link.split("//")[1].rstrip("/"))
    snowy = [k for k in ("iceall", "covered", "icepart", "partial") if cls.get(k)]
    if not n:
        lv, label, ks = "unknown", "Iowa DOT’s winter driving report is unavailable", ()
    elif cls.get("closed"):
        lv, label, ks = "closed", "Impassable or closed roads reported", ("closed", "notravel")
    elif cls.get("notravel"):
        lv, label, ks = "closed", "Travel not advised on some roads", ("notravel",)
    elif snowy:
        lv = "snowice"
        label = ("Roads completely covered in places" if any(k in snowy for k in ("iceall", "covered"))
                 else "Roads partially covered in places")
        ks = tuple(snowy)
    elif cls.get("normal") and not cls.get("unknown"):
        lv, label, ks = "clear", "Seasonal conditions on every segment", ()
    elif cls.get("normal"):
        lv, label, ks = "unknown", "Seasonal where reported", ("unknown",)
    else:
        lv, label, ks = "unknown", "Iowa DOT wording we can’t place", ("unknown",)
    if shut and lv != "closed":  # a closure on Iowa DOT's list comes before any surface wording
        lv = "closed"
        on = list(dict.fromkeys(route for route, _ in shut))
        label = (ia_shut_label(*shut[0]) if len(shut) == 1 else
                 "Closures on " + (" and ".join(on) if len(on) <= 3 else f"{len(on)} highways"))
    focus = ""
    rts = list(dict.fromkeys(r["route"] for r in rows if r["cls"] in ks))
    if rts:
        parts = []
        for k in ks:
            if not cls.get(k):
                continue
            on = list(dict.fromkeys(r["route"] for r in rows if r["cls"] == k))
            named = (", ".join(f'<span class="route-name">{e(x)}</span>' for x in on[:4])
                     + (f" and {count_of(len(on) - 4, 'more route')}" if len(on) > 4 else ""))
            parts.append(f'{e(words.get(k, "wording we can’t place"))} on {cls[k]} of {n} segment'
                         f'{"s" if n != 1 else ""} ({named})')
        focus = (f'<p class="verdict__official">Iowa DOT reports {"; ".join(parts)}.</p>' if ks != ("unknown",) else
                 f'<p class="verdict__official">We can’t place Iowa DOT’s wording on {cls.get("unknown", 0)} of '
                 f'{n} segments; see the rows below for its own words.</p>')
    chips = [(k, cls.get(k, 0)) for k in ("closed", "notravel")] + [
        (k, cls.get(k, 0)) for k in ("iceall", "covered", "icepart", "partial", "unknown", "normal") if cls.get(k)]
    tally = "".join(f'<li class="{LEVELS[lvl.get(k, "unknown") if c else "clear"][0]}"><span class="status-mark">{c} '
                    f'{words.get(k, "without wording we can place")}</span></li>' for k, c in (chips if n else []))
    fcb = sw["fc_bad"]
    if n and fcb:  # 12-23: Iowa DOT's forecast never named precipitation and its gusts ran far under NWS's: no 'no snow' line, no gusts
        fc_html = ('<p class="verdict__stale">Iowa DOT’s 6-hour forecast mentions snow, sleet or ice on '
                   f'{sum(fcb.values())} segment{"s" if sum(fcb.values()) != 1 else ""} ('
                   + ", ".join(e(r) for r in sorted(fcb, key=lambda r: -fcb[r])[:4])
                   + (f" and {count_of(len(fcb) - 4, 'more route')}" if len(fcb) > 4 else "") + ").</p>")
    else:
        fc_html = ""
    inter = []  # Q40 review: one line per interstate we have a page for, its worst wording and how many segments say it
    for sh in interstates if n else ():
        on = [r for r in rows if r["route"] == sh]
        k = next((k for k in ("closed", "notravel", "iceall", "covered", "icepart", "partial", "unknown")
                  if any(r["cls"] == k for r in on)), None)
        c_k = sum(r["cls"] == k for r in on)
        mine = [ia_shut_label(route, r) for route, r in shut if route == sh]
        inter.append(f'<dt>{e(sh)}</dt><dd>' + (f'<strong>{e("; ".join(mine))}</strong> (Iowa DOT closure list); road surface: '
                                                 if mine else "")
                     + (f'{e(words.get(k, "wording we can’t place"))} on {c_k} segment'
                        f'{"s" if c_k != 1 else ""}' if k else "seasonal on every segment")
                     + '</dd>')
    focus += f'<dl>{"".join(inter)}</dl>' if inter else ""
    checked = fetched.astimezone(tz).strftime("%-I:%M %p %Z") if fetched else ""
    gloss = (f'<p class="verdict__stale">Seasonal, in Iowa DOT’s words: “{e(sw["calm"])}.”</p>'
             if sw.get("calm") and cls.get("normal") and lv == "clear" else "")
    late = feed_late(["iowa_winter_driving.json"])
    verdict = (f'<section data-nosnippet class="verdict {LEVELS[lv][0]}" aria-label="Iowa road status now">'
               f'<p class="verdict__source">{right_now(late, tz)} across Iowa, from Iowa DOT’s winter driving report'
               f'{" and closure list" if ev_html else ""}</p>'
               f'<h2 class="verdict__label">{e(label)}</h2>{focus}'
               f'<ul class="tally">{tally}</ul>{ev_html}{gloss}{fc_html}'
               f'<p class="verdict__meta">Counts and wording as published by Iowa DOT for its {n} winter-driving segments on '
               f'{sw["routes"]} interstate, US and Iowa highway routes, checked {report_time(late, checked, tz)}. This report covers the road '
               + ('surface only; full closures and crashes are in Iowa DOT’s list above, lane closures and road work on '
                  f'<a href="{link}">{host}</a>. ' if ev_html else
                  f'surface only: crashes, construction and other closures are on <a href="{link}">{host}</a>. ')
               + 'Check it right before you drive.</p></section>')

    def li(r):
        say = r["cond"] or r["kind"]  # Iowa DOT's own sentence ("The roadway is completely covered with snow")
        where = f'{r["route"]}: {r["where"] or r["seg"]}'
        return (f'<li class="{LEVELS[r["lv"]][0]}"><span class="status-mark">{e(say)}</span>'
                f'<span class="segments__where">{e(where)}</span>'
                + (f'<span class="segments__fc">Iowa DOT forecast, next 6 hours: {e(fc)}</span>'
                   if (fc := ia_fc_shown(r["fc"], snow)) else "")
                + '</li>')
    first, rest = rows[:8], rows[8:]
    seg_html = cam_html = ""
    if rows:
        seg_html = (f'<h2>Worst roads first</h2><ul class="segments">{"".join(li(r) for r in first)}</ul>'
                    + (f'<details class="segments-more"><summary>{count_of(len(rest), "more segment")}, worst first</summary>'
                       f'<ul class="segments">{"".join(li(r) for r in rest)}</ul></details>' if rest else ""))
        shown, figs, pad = set(), [], 0.03  # a camera inside (or ~2 miles beyond) the segment's bounding box
        for r in first:
            w, s, ea, nn = (r["bbox"] + [0, 0, 0, 0])[:4]
            for route, lat, lon, m in cams:
                key = (m["pass"], m["cam"])
                if (route == r["route"] and w - pad <= lon <= ea + pad and s - pad <= lat <= nn + pad
                        and key not in shown and len(figs) < 4):
                    shown.add(key)
                    figs.append(f'<figure class="cam{old_cls(m, fetched)}"><img src="{m["site_url"]}" alt="{e(route)} Iowa webcam: '
                                f'{e(m["title"])}" width="640" height="360" {LAZY if figs else ""}decoding="async">'
                                f'<figcaption data-nosnippet><span>{e(m["title"])}</span>'
                                f'<span>Near this camera: {e(r["kind"].lower())}, {e(r["route"])} '
                                f'{e(lower1(r["where"] or r["seg"]))}</span>'
                                f'{cam_when(m, fetched, checked, tz)}</figcaption></figure>')
        on = sorted({route for route, *_ in cams})
        cam_html = ((f'<h3>Cameras on these roads</h3><div class="cams">{"".join(figs)}</div>' if figs else "")
                    + f'<p class="note">We copy Iowa DOT’s cameras on {" and ".join(on) or "I-80 and I-35"} only; '
                    f'for cameras on other highways, see <a href="{link}">{host}</a>.</p>')
    top = verdict + nws_card + seg_html + cam_html
    return top, ""


def iso_dur(s):
    m = re.fullmatch(r"P(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?)?", s)
    if not m:
        raise ValueError(s)
    d, h, mi = (int(x or 0) for x in m.groups())
    return timedelta(days=d, hours=h, minutes=mi)


def grid_series(grid, key):
    """[(start, end, value)] for one NWS gridpoint layer; values keep NWS's units (mm, degC, m, percent)."""
    out = []
    for v in (grid.get(key) or {}).get("values", []):
        if v.get("value") is None:
            continue
        a, d = v["validTime"].split("/")
        start = datetime.fromisoformat(a)
        out.append((start, start + iso_dur(d), float(v["value"])))
    return out


def window(series, t0, t1):
    return [(max(a, t0), min(b, t1), v) for a, b, v in series if b > t0 and a < t1]


def total(series, t0, t1):
    """Sum of an amount layer over [t0, t1), each interval counted by the share that falls inside."""
    s = 0.0
    for a, b, v in series:
        lo, hi = max(a, t0), min(b, t1)
        if hi > lo:
            s += v * (hi - lo) / (b - a)
    return s


def f_of(c):
    return round(c * 9 / 5 + 32)


OUTLOOK_HOURS = 12
# An older gridpoint forecast is not shown. NWS offices issue one about every 12 hours, not to the minute: at a limit of 12 four
# Montana passes lost theirs for hours while Great Falls' 11:31 PM one was still NWS's newest at 11:45 AM (2026-12-17).
OUTLOOK_MAX_AGE_H = 18


def hour_words(tz):
    """time -> '4 PM' or '4:30 PM' in tz."""
    return lambda t: t.astimezone(tz).strftime("%-I %p") if t.astimezone(tz).minute == 0 else t.astimezone(tz).strftime("%-I:%M %p")


SEVERITY = ("Extreme", "Severe", "Moderate", "Minor")  # NWS's own scale, worst first
# A storm on the road this minute, for an hour or less: named before a day-long warning of the same severity ("High Wind Warning")
SUDDEN = ("Snow Squall Warning", "Dust Storm Warning", "Flash Flood Warning", "Tornado Warning", "Severe Thunderstorm Warning")


def alert_words(nws, now, tz, elev=None, cap=3):
    """The alerts at the point, as NWS names them: (in effect now or starting within OUTLOOK_HOURS, starting later), `cap` of
    each at most (None = all), worst first, then by start: (["NWS Winter Weather Advisory until 10 PM"], ["NWS High Wind Watch
    from 4 AM Sun to 4 AM Mon"])."""
    return tuple([w for w, _ in x] for x in alerts_at(nws, now, tz, elev, cap))


HEIGHT_EDGE = 300  # ft: NWS's height is round and its warnings name passes just under it (Sexton Summit, 1,960 ft, "above 2000")
ALERT_SOON = timedelta(minutes=15)  # our check interval: an alert that starts within it is on while the page is read


def alert_height(pr, elev=None):
    """" above 2,000 ft" for an alert NWS limits to a height (nws.height()), "" for one it does not or when `elev`, the height
    of the one place the words are for, is in it. One zone can hold a warning for its mountains and an advisory for its
    valleys: until 2026-12-21 the I-5 page named the Winter Storm Warning "at Grants Pass (exit 58)", a valley town below it."""
    lo, hi = pr.get("height") or (None, None)
    if lo is None and hi is None or elev is not None and (lo is None or elev >= lo - HEIGHT_EDGE) and (hi is None or elev <= hi + HEIGHT_EDGE):
        return ""
    return f" between {lo:,} and {hi:,} ft" if lo is not None and hi is not None else f" above {lo:,} ft" if hi is None else f" below {hi:,} ft"


def alert_span(pr, now, tz, elev=None):
    """One alert as (starts after the next OUTLOOK_HOURS?, rank in SEVERITY, start, "NWS Winter Storm Warning from 4 PM Fri to
    4 PM Sun", NWS's "WHAT" paragraph or ""); None for tests and cancelled ones."""
    hm, today = hour_words(tz), now.astimezone(tz).date()

    def when(x):
        try:
            return datetime.fromisoformat(x).astimezone(tz)
        except (TypeError, ValueError):
            return None

    def day(t, named=False):  # a weekday alone names two dates from six days on
        return "" if t.date() == today and not named else t.strftime(" %a" if (t.date() - today).days < 6 else " %b %-d")
    ev = pr.get("event")
    if pr.get("status") != "Actual" or pr.get("messageType") == "Cancel" or not ev:
        return None
    start, end = when(pr.get("onset")), when(pr.get("ends"))
    if not end and not ev.endswith(("Warning", "Watch", "Advisory")):
        end = when(pr.get("expires"))  # a statement ends when it expires; a warning without an end goes on until NWS ends it
    if start and start <= now + ALERT_SOON:
        start = None  # "from 6:54 AM to 7 AM" for one NWS made again during our check (2026-12-21)
    # NWS's own words when it names no end; nothing when its text has one we can't read (until 2026-12-20 we said "no end time
    # given" of avalanche warnings whose text gives it: nws.stated_end())
    span = f" until {hm(end)}{day(end)}" if end else " until further notice" if pr.get("open_end") else ""
    if start:
        # "from 10 AM to 7 PM Sun" is all on Sunday, so a start today needs its day too: until 2026-12-18 a three-day storm
        # warning starting in two hours read "from 4 AM to 4 PM Sun", as if it were Sunday only
        span = (f" from {hm(start)}{day(start, True) if end.date() != start.date() else ''} to {hm(end)}{day(end)}" if end
                else f" from {hm(start)}{day(start)}{span}")
    sev = SEVERITY.index(pr.get("severity")) if pr.get("severity") in SEVERITY else len(SEVERITY)
    if ev in SUDDEN and not start:
        sev = -1
    if ev.endswith("Outlook") and not when(pr.get("ends")):
        # An outlook is about the days ahead, and its only time is when the message expires: on 2026-12-19 "NWS Hydrologic
        # Outlook until 12 PM" led three Oregon passes' cards while its text said Saturday morning through Monday. No time
        # from us (NWS's words name the days), after everything else, and in words a driver knows.
        return True, sev, start or now, f"NWS {ev}" + (" (rivers and flooding)" if ev.startswith("Hydrologic") else ""), pr.get("what") or ""
    if pr.get("backcountry"):
        ev += " (backcountry)"  # for skiers and snowmobilers on the slopes, not for the highway: all three of 2026-12-20 say so
    return (bool(start) and start > now + timedelta(hours=OUTLOOK_HOURS), sev, start or now, f"NWS {ev}{alert_height(pr, elev)}{span}", pr.get("what") or "")


def alerts_at(nws, now, tz, elev=None, cap=3):
    """alert_words() with what NWS says about each: ([(words, NWS's "WHAT" paragraph or ""), ...], [...]). A watch is often issued days ahead: "High Wind Watch until 4 AM Mon" under "Next 12 hours" read as
    if it were on now (2026-12-17: all 16 alerts at our points were watches still 24 to 90 hours away)."""
    found, out = ([], []), []
    for f in nws.get("alerts") or []:
        if x := alert_span(f.get("properties", {}), now, tz, elev):
            found[x[0]].append(x[1:])
    for x in found:
        one = {}
        for *_, words, said in sorted(x):
            one[words] = one.get(words) or said
        out.append(list(one.items())[:cap])
    return tuple(out)


LATER = "Later: "  # starts an outlook() line about an alert that begins after the next OUTLOOK_HOURS
AFTER = "After these 12 hours: "  # starts the line with NWS's snow amounts just past the window (snow_after()); never on the boards
AHEAD = "Looking ahead: "  # the same for an NWS outlook, which can be about today too ("Saturday morning through Monday")


def outlook(nws, elev_ft, now, tz, place="the pass", there="at the top"):
    """Q15 "Next 12 hours" for one point: (label, lines, updated) or None. An alert shows even when NWS's numbers did not load
    (updated is then None), and a missing alert answer is said: no line would read as "no alert"."""
    nws = nws or {}
    o = outlook_numbers(nws, elev_ft, now, tz, place, there)
    words, later = alert_words(nws, now, tz, elev_ft)
    later = [f"{AHEAD if ' Outlook' in w else LATER}{w}." for w in later]
    if o:
        o[1][:0] = later
        if nws.get("alerts") is None:
            o[1].append("NWS alerts for this spot did not load at this check.")
        return o
    if not words and not later:
        return None
    gap = "The NWS snow and temperature forecast for these hours did not load"
    if not words:
        return gap, later, None
    return words[0], later + [w + "." for w in words[1:]] + [f"{gap}."], None


# What NWS's hourly weather layer can name beyond plain rain and snow, worst first, with the words for it. The ice and
# blowing-snow ones can head the card when there is no alert and no measurable snow; plain fog is only a line.
HAZARDS = (("freezing_rain", "freezing rain"), ("freezing_drizzle", "freezing drizzle"), ("sleet", "sleet"),
           ("freezing_fog", "freezing fog"), ("blowing_snow", "blowing snow"), ("fog", "fog"))
# NWS weather-layer kinds that make 'Dry' wrong on the 12-hour card (Q46 P3): everything that falls, and blowing snow
NOT_DRY = frozenset({"snow", "snow_showers", "rain", "rain_showers", "drizzle", "freezing_rain", "freezing_drizzle", "sleet",
                     "thunderstorms", "hail", "ice_crystals", "freezing_spray", "blowing_snow"})
COVERAGE = ("slight_chance", "isolated", "patchy", "chance", "scattered", "areas", "likely", "numerous", "widespread", "definite")


def hourly_weather(grid, t0, t1):
    """{weather: [(start, end, coverage, intensity)]} inside [t0, t1) from nws.hourly(); None for a saved copy without it."""
    if grid.get("weather") is None:
        return None
    out = {}
    for valid, kinds in grid["weather"]:
        a, d = valid.split("/")
        a = datetime.fromisoformat(a)
        b = a + iso_dur(d)
        if b > t0 and a < t1:
            for w, cov, how in kinds:
                out.setdefault(w, []).append((max(a, t0), min(b, t1), cov, how))
    return out


def within(fog, freezing):
    """Is all of this plain fog inside the hours of freezing fog, and not dense? Then one line says it: NWS lists both for the
    same hours (Tollgate, 2026-12-19: "Patchy freezing fog from around 1 PM" and "Patchy fog from around 1 PM")."""
    for a, b, _, how in fog:
        for x in sorted(freezing or [], key=lambda x: x[:2]):
            if x[0] <= a:
                a = max(a, x[1])
        if a < b or how == "heavy":
            return False
    return True


def hazard_words(kinds, t0, t1, hm):
    """[(weather, "Areas of freezing fog until around 10 AM")] for the HAZARDS NWS forecasts in the window, worst first."""
    out = []
    for key, name in HAZARDS:
        xs = sorted(kinds.get(key) or [], key=lambda x: x[:2])
        if not xs or key == "fog" and within(xs, kinds.get("freezing_fog")):
            continue
        cov = max((x[2] for x in xs), key=lambda c: COVERAGE.index(c) if c in COVERAGE else -1)
        if key == "fog" and any(x[3] == "heavy" for x in xs):  # NWS's own word for heavy fog
            name = "dense fog" if all(x[3] == "heavy" for x in xs) else "fog, dense at times,"
        words = {"slight_chance": "slight chance of {}", "chance": "chance of {}", "areas": "areas of {}", "patchy": "patchy {}",
                 "isolated": "isolated {}", "scattered": "scattered {}", "widespread": "widespread {}",
                 "likely": "{} likely"}.get(cov, "{}").format(name)
        start, end = xs[0][0], max(x[1] for x in xs)
        gap = any(b[0] > a for a, b in zip((max(y[1] for y in xs[:i + 1]) for i in range(len(xs))), xs[1:]))
        if gap and "at times" not in words:
            words += " at times"
        early, late = start <= t0 + timedelta(minutes=30), end >= t1
        if early and late:
            span = f" for the next {OUTLOOK_HOURS} hours"
        elif early:
            span = f" until around {hm(end)}"
        elif late:
            span = f" from around {hm(start)}"
        else:
            span = f" from around {hm(start)} to {hm(end)}"
        out.append((key, words[0].upper() + words[1:] + span))
    return out


SNOW_SAID = re.compile(r"New snow accumulation of (less than |around )?(?:(\d+) to )?(\d+|one|half an)(?:-| )?inch(?:es)?( possible)?")
AFTER_HOURS = 36  # how far ahead snow_after() looks: to the end of the next day and night
PERIOD_MIN = timedelta(hours=3)  # a forecast period counts for the card when this much of it is inside the next OUTLOOK_HOURS


def period_words(name):
    """NWS's period name inside a sentence: 'This Afternoon' -> 'this afternoon', 'Friday Night' -> 'Friday night'."""
    return name.lower() if re.match(r"(This|Today|Tonight|Overnight|Rest)\b", name) else name.replace(" Night", " night")


def snow_said(nws, snow, t0, t1):
    """NWS's own words for the new snow of the periods in the window, "10 to 14 in of new snow possible Friday", or "".

    The gridpoint amounts of the same forecast run lower than its text: on 2026-12-18 at or below the low end of the worded
    range in 86 of 135 periods (White Pass: 7.5 in against '10 to 14 inches' further down the same page). NWS does not say why, so nothing is
    scaled: the words are quoted with the period they are for. "" when they name under an inch ("Under 1 in" says that), when
    the gridpoint data has more than they do (then the larger number stays), or when it has no snow in those hours."""
    out, most = [], 0.0
    for x in (nws.get("periods") or [])[:3]:
        try:
            a, b = (max(datetime.fromisoformat(x["startTime"]), t0), min(datetime.fromisoformat(x["endTime"]), t1))
        except (KeyError, TypeError, ValueError):
            continue
        m = SNOW_SAID.search(x.get("detailedForecast") or "")
        if not m or b - a < PERIOD_MIN or total(snow, a, b) <= 0:
            continue
        how, lo, hi, maybe = m.groups()
        hi = {"one": 1, "half an": 0.5}.get(hi) or int(hi)
        most += hi + (0.5 if how == "around " else 0)
        if how == "less than " and hi <= 1 or hi < 1:
            continue
        amt = f"{lo} to {hi} in" if lo else f"{(how or '').strip()} {hi} in".strip()
        out.append((amt, maybe or "", period_words(x.get("name") or "")))
    if not out or most < total(snow, t0, t1) / 25.4:
        return ""
    amt, maybe, name = out[0]
    # "and 4 to 6 in Saturday" (Lookout, the first real two-period card, 2026-12-19) reads as "in Saturday": a named day gets "on"
    words = f"{amt} of new snow{maybe} {name}" + "".join(f" and {w} {'on ' if n[:1].isupper() else ''}{n}" for w, _, n in out[1:])
    return words[0].upper() + words[1:]


def layer_timed(snow, grid):
    """NWS's snow amounts with each block starting at the first hour its weather layer puts snow in it.

    The amounts come in blocks of up to 6 hours, spread evenly by total(); NWS's hourly weather layer says when inside a block the
    snow starts (Willow Creek Summit, 2026-12-29 1 PM MST: 10 mm for 11 PM-5 AM, layer and text 'Snow likely after 4am', and
    the card said '2 to 4 in of new snow possible tonight, starting around 11 PM' over 'Dry: chance of rain or snow under 10%'
    for a window ending 1 AM). A block the layer has no snow in keeps its start (Kings Hill: 'less than half an inch'
    Wednesday by NWS's text, none in the layer); so does every block when the layer is missing (a saved copy without it).
    The block's whole amount is kept, so a short tail of snow hours can put more of it inside a window than the even spread did."""
    if not isinstance(grid, dict) or grid.get("weather") is None:
        return snow
    out = []
    for a, b, v in snow:
        if v > 0 and b - a > timedelta(hours=1):
            wx = hourly_weather(grid, a, b) or {}
            hrs = [x[0] for k in ("snow", "snow_showers") for x in wx.get(k, [])]
            if hrs and a < min(hrs) < b:
                a = min(hrs)
        out.append((a, b, v))
    return out


def snow_after(nws, snow, t0, t1):
    """NWS's own words for an inch or more of new snow in the forecast periods after the window and within AFTER_HOURS: "3 to 7 in
    of new snow possible Sunday and 16 to 22 in on Sunday night", or "". On 2026-12-19, the day before a Sierra storm, the card
    at Donner led with "No new snow forecast"; the 16 to 22 in were a screen further down. A period that has begun inside the
    window counts only when its snow there is none (Stevens: "Snow after 10pm", window to midnight) or too little of it is inside."""
    out = []
    for x in nws.get("periods") or []:
        try:
            s, f = datetime.fromisoformat(x["startTime"]), datetime.fromisoformat(x["endTime"])
        except (KeyError, TypeError, ValueError):
            continue
        a = max(s, t0)
        if f <= t1 or s >= t0 + timedelta(hours=AFTER_HOURS) or (t1 - a >= PERIOD_MIN and total(snow, a, t1) > 0):
            continue
        m = SNOW_SAID.search(x.get("detailedForecast") or "")
        if not m:
            continue
        how, lo, hi, maybe = m.groups()
        hi = {"one": 1, "half an": 0.5}.get(hi) or int(hi)
        if hi < 1 or how == "less than " and hi <= 1:
            continue
        out.append((f"{lo} to {hi} in" if lo else f"{(how or '').strip()} {hi} in".strip(), maybe or "", period_words(x.get("name") or "")))
    if not out:
        return ""
    amt, maybe, name = out[0]
    more = [f"{w} {'on ' if n[:1].isupper() else ''}{n}" for w, _, n in out[1:]]
    return f"{amt} of new snow{maybe} {name}" + "".join(f"{' and' if i == len(more) - 1 else ','} {w}" for i, w in enumerate(more))


def outlook_numbers(nws, elev_ft, now, tz, place, there):
    """Q15 "Next 12 hours" lines from NWS gridpoint data and alerts. Returns (label, lines, updated) or None.

    Only NWS numbers, converted and rounded (mm -> in, degC -> F, m -> ft to the nearest 100). Never changes the
    official answer or our camera reading; it sits below them, labelled as the NWS forecast."""
    grid = (nws or {}).get("grid")
    if not grid:
        return None
    try:
        updated = datetime.fromisoformat(grid["updateTime"])
    except (KeyError, ValueError):
        return None
    if (now - updated).total_seconds() > OUTLOOK_MAX_AGE_H * 3600:
        return None
    t0, t1 = now, now + timedelta(hours=OUTLOOK_HOURS)
    hm = hour_words(tz)
    words, _ = alert_words(nws, now, tz, elev_ft)  # alerts that start later are added by outlook()
    label, lines = (words[0] if words else None), [w + "." for w in words[1:]]
    try:
        snow = layer_timed(grid_series(grid, "snowfallAmount"), grid)
        temp = window(grid_series(grid, "temperature"), t0, t1)
        lvl = window(grid_series(grid, "snowLevel"), t0, t1)
        pop = window(grid_series(grid, "probabilityOfPrecipitation"), t0, t1)
        ice = grid_series(grid, "iceAccumulation")
        kinds = hourly_weather(grid, t0, t1)
    except (ValueError, KeyError, TypeError):
        return None
    if not temp or not pop:
        return None
    sn_in = total(snow, t0, t1) / 25.4
    said = snow_said(nws, snow, t0, t1)
    if sn_in >= 0.1 or said:
        first = min(max(a, t0) for a, b, v in snow if v > 0 and b > t0 and a < t1)
        when = "" if first <= t0 + timedelta(minutes=30) else f", starting around {hm(first)}"
        amt = said or ("Under 1 in" if sn_in < 1 else f"About {round(sn_in)} in") + " of new snow"
        if label:
            lines.append(f"{amt}{when}.")
        else:
            label = f"{amt}{when}"
    dry = not (sn_in >= 0.1 or said) and any(WINTER.search(w) for w in words)
    snow_at = len(lines)  # "no new snow in these hours" under a winter alert goes here
    if after := snow_after(nws, snow, t0, t1):
        start = ""
        if not (sn_in >= 0.1 or said):
            # Q46 P2 (persona, Lookout 2026-12-29 11 AM: "No new snow forecast" over "Tonight: ... Light Snow Likely", the
            # snow due at 4 AM): when nothing falls in the window, say when snow is possible. The amount blocks are often 6 h and
            # start late (Little Cottonwood: amounts from 11 AM, NWS 'a chance of snow after 11pm'), so the earlier of the first
            # amount and the first hour NWS's weather layer has any snow; none when that is inside the window
            # (it would contradict 'After these 12 hours') or the weather layer is missing (no way to check the amounts' start)
            end = t0 + timedelta(hours=AFTER_HOURS)
            soon = [max(a, t0) for a, b, v in snow if v > 0 and b > t0 and a < end]
            wx = hourly_weather(grid, t0, end)
            if wx is not None:
                # any coverage, 'slight chance' too: NWS's own text says 'A chance of snow after 11pm' from that layer's
                # slight_chance hour (Little Cottonwood and Daniels, 12-29), and earlier is the safe side
                soon += [a for k in ("snow", "snow_showers") for a, _, _, _ in wx.get(k, [])]
            if wx is not None and soon and min(soon) >= t1:
                first = min(soon)
                day = "" if first.astimezone(tz).date() == now.astimezone(tz).date() else first.astimezone(tz).strftime(" %A")
                start = f"snow possible from around {hm(first)}{day}; "
        lines.append(f"{AFTER}{start}{after}.")
    ice_in = total(ice, t0, t1) / 25.4
    # before the hazard loop below reuses the name 'said': which amounts the card names ('snow', 'ice', 'snow and ice' or '')
    amounts = " and ".join(w for w, on in (("snow", sn_in >= 0.1 or bool(said)), ("ice", ice_in >= 0.01)) if on)
    if ice_in >= 0.01:
        if label:
            lines.append(f"Freezing rain: about {ice_in:.2f} in of ice.")
        else:
            label = f"Freezing rain: about {ice_in:.2f} in of ice"
    for kind, said in hazard_words(kinds or {}, t0, t1, hm):
        if kind == "freezing_rain" and ice_in >= 0.01:
            continue  # said above, with the amount
        if kind == "freezing_fog":
            said += ": it can leave black ice on the road"  # weather.gov/safety/fog-freezing, read 2026-12-17
        if label or kind == "fog":
            lines.append(said + ".")
        else:
            label = said
    # What NWS's hourly forecast says falls here. Its square counts for the pass only when it is not much higher (its snow may
    # be rain at the pass) or much lower (its rain may be snow at the pass) than the road.
    # Height is no reason when the snow level is above the square too (Tombstone, 2026-12-19: snow level 5,000 ft and up, square
    # 4,573 ft, road 4,221 ft: "1 to 3 in of new snow" stood over "rain more likely than snow"), or all below it for rain.
    cell = nws.get("elev_ft") or elev_ft
    off = cell - elev_ft
    lvls = [v * 3.28084 for _, _, v in lvl]
    snows = (off < HEIGHT_GAP or bool(lvls) and min(lvls) > cell) and bool({"snow", "snow_showers"} & set(kinds or ()))
    rains = (off > -HEIGHT_GAP or bool(lvls) and max(lvls) < cell) and bool({"rain", "rain_showers", "drizzle"} & set(kinds or ()))
    falls = "rain and snow" if rains and snows else "snow" if snows else "rain"
    p_max = round(max(v for _, _, v in pop))
    lvl_above = bool(lvl) and min(v for _, _, v in lvl) * 3.28084 > elev_ft
    # Q46 P3 (Raynolds, 2026-12-29: '... new snow possible tonight, starting around 11 PM' over 'Dry: chance of rain or snow
    # under 10%'): NWS's amounts and its hourly chance can disagree. Never 'Dry' on a card that names snow, ice or freezing
    # rain, drizzle or sleet in these hours; both NWS numbers stay, the mismatch said once.
    # Q46 P3 (reviewer 2026-12-30): nor beside a slight chance of snow or rain with no amount ('Little or no new snow
    # forecast' over 'Dry'), nor beside blowing snow (not falling, but snow on the road): any of NWS's precipitation kinds or
    # blowing snow in these hours drops 'Dry'; fog alone keeps it.
    falling = bool(amounts) or bool(NOT_DRY & set(kinds or ()))
    pop_line = (f"Chance of rain or snow: up to {p_max}%." if p_max >= 10 else
                "Dry: chance of rain or snow under 10%." if not falling else
                f"Chance of rain or snow: under 10%, though NWS’s amounts show {amounts}." if amounts else
                "Chance of rain or snow: under 10%.")
    if dry:
        # A winter alert heads the card and these hours have no amount (Loup Loup, 2026-12-19: "Winter Storm Warning until 4 PM
        # Sun", "Heavy snow expected" and a 10% chance): say so, as the card does when there is no alert
        lines.insert(snow_at, f"{'Little or no' if snows else 'No'} new snow forecast in these {OUTLOOK_HOURS} hours.")
    pop_at = len(lines)  # the chance line goes here unless it becomes the label (no snow, ice or freezing headline)
    if lvl and p_max >= 30:
        lo = int(round(min(v for _, _, v in lvl) * 3.28084, -2))
        hi = int(round(max(v for _, _, v in lvl) * 3.28084, -2))
        rng = f"{lo:,} ft" if lo == hi else f"{lo:,} to {hi:,} ft"
        if (hi < elev_ft and rains) or (lo > elev_ft and snows):  # the snow level alone would say the opposite of NWS's hours
            where = f"{'below' if hi < elev_ft else 'above'} {place} ({elev_ft:,} ft), but NWS’s hourly forecast here has {falls}"
        elif hi < elev_ft:
            where = f"below {place} ({elev_ft:,} ft): any rain or snow falls as snow {there}"
        elif lo > elev_ft:
            where = f"above {place} ({elev_ft:,} ft): rain more likely than snow {there}"
        else:
            where = f"near {place} ({elev_ft:,} ft): rain or snow {there}"
        lines.append(f"Snow level {rng}, {where}.")
    # freezing line (0 C = 32 F)
    cur = temp[0][2]
    lo_f, hi_f = f_of(min(v for _, _, v in temp)), f_of(max(v for _, _, v in temp))
    if cur > 0:
        cross = next((a for a, _, v in temp if v <= 0), None)
        if cross:
            if label:
                lines.append(f"Down to 32°F or colder around {hm(cross)}: wet roads can ice.")
            else:
                label = f"32°F or colder from around {hm(cross)}: wet roads can ice"
        else:
            lines.append(f"Above freezing: {lo_f}°F to {hi_f}°F.")
    else:
        # already at or below freezing: wet roads can ice now, not only from a later crossing (Snoqualmie 2026-12-28: WSDOT
        # 'wet in places' at 31-32 F all night said nothing about ice, while Echo Summit, crossing at 7 PM, said it)
        cross = next((a for a, _, v in temp if v > 0), None)
        if cross:
            lines.append(f"32°F or colder until around {hm(cross)}: wet roads can ice. Then above freezing (up to {hi_f}°F).")
        else:
            lines.append(f"32°F or colder all {OUTLOOK_HOURS} hours ({lo_f}°F to {hi_f}°F): wet roads can ice.")
    if label or p_max < 30:
        lines.insert(pop_at, pop_line)
        label = label or ("Little or no new snow forecast" if snows else "No new snow forecast")
    elif (lvl_above or rains) and not snows:
        label = f"No new snow forecast; up to {p_max}% chance of rain"
    else:
        label = f"Little or no new snow forecast; up to {p_max}% chance of rain or snow"
    return label, lines, updated


def old_time(t, now, tz):
    """'1:49 PM PST', with the day when it is not today's."""
    t = t.astimezone(tz)
    return t.strftime("%-I:%M %p %Z") + ("" if t.date() == now.astimezone(tz).date() else t.strftime(", %b %-d"))


HEIGHT_GAP = 300  # ft (about 1 degree F): from here on the page says which height NWS's numbers are for


def height_words(nws, elev_ft, place):
    """NWS forecasts for the average height of its own square, not for the road: 6,457 ft at Echo Summit (7,382 ft). Says so
    when the two are HEIGHT_GAP or more apart; the numbers stay NWS's, only the direction of the difference is named."""
    cell = nws.get("elev_ft")
    if cell is None or abs(cell - elev_ft) < HEIGHT_GAP:
        return ""
    below = cell < elev_ft
    return (f"{cell:,} ft. {place[0].upper()}{place[1:]} is about {round(abs(cell - elev_ft), -1):,} ft "
            f"{'higher: usually colder, and rain can fall as snow there' if below else 'lower: usually a little warmer'}")


def weather_html(nws, p, what, now, tz, place="the pass"):
    """The forecast block: every NWS period and where it comes from; without one, what happened and NWS's own page."""
    fc_html = forecast_html(nws.get("periods"))
    if not fc_html:
        link = f"https://forecast.weather.gov/MapClick.php?lat={p['lat']:.4f}&lon={p['lon']:.4f}"
        return (f'<p class="note">The National Weather Service forecast did not load at our last check. '
                f'<a href="{link}">See it on weather.gov</a>.</p>')
    t = nws["old"].get("periods")
    copy = f" NWS did not answer at this check: this is the forecast it gave us at {old_time(t, now, tz)}." if t else ""
    high = height_words(nws, p["elev_ft"], place) if p.get("elev_ft") else ""
    if high:  # never "Summit forecast" for numbers that are not the summit's
        what = what.replace("Summit forecast", "Forecast", 1) + f". NWS made it for {e(high)}"
    return f'{fc_html}<p class="note">{what}.{copy}</p>'


def outlook_html(nws, p, now, tz, place="the pass", there="at the top", above="the answers above", at="", spot="for this spot"):
    o = outlook(nws, p["elev_ft"], now, tz, place, there)
    if not o:
        what = "forecast for the next 12 hours" + (" and its alerts" if nws["alerts"] is None else "")
        return (f'<p class="note">The National Weather Service {what} did not load at our last check. '
                f'<a href="https://forecast.weather.gov/MapClick.php?lat={p["lat"]:.4f}&lon={p["lon"]:.4f}">See NWS</a>.</p>')
    label, lines, updated = o
    when = f', updated {old_time(updated, now, tz)}' if updated else ""
    old = [t for k, t in nws["old"].items() if k != "periods"]
    copy = f" NWS did not answer at this check: this is what it gave us at {old_time(min(old), now, tz)}." if old else ""
    link = f"https://forecast.weather.gov/MapClick.php?lat={p['lat']:.4f}&lon={p['lon']:.4f}"
    high = height_words(nws, p["elev_ft"], place) if updated else ""  # `updated` = NWS's numbers are on the card
    # How much snow, how strong the wind: NWS's own sentence under the alert it belongs to ("Winter Storm Watch from 4 PM"
    # beside "under 1 in of new snow" hid the 1 to 3 feet NWS expects by Sunday). One text can cover two alerts: said once.
    said, texts = {}, set()
    for words, text in [x for part in alerts_at(nws, now, tz, p["elev_ft"]) for x in part]:
        if text and text not in texts:
            said[words] = text
            texts.add(text)

    def quote(x, tag):
        t = said.get(x.removeprefix(LATER).removeprefix(AHEAD).rstrip("."))
        return f'<{tag} class="outlook__said">NWS, for the whole alert area: “{e(t)}”</{tag}>' if t else ""
    body = "".join(f'<li>{e(x)}{quote(x, "span")}</li>' for x in lines + ([f"These numbers are for {high}."] if high else []))
    return (f'<section data-nosnippet class="outlook" aria-label="Next {OUTLOOK_HOURS} hours, NWS forecast">'
            f'<h2 class="outlook__ask">Next {OUTLOOK_HOURS} hours{e(at)}</h2>'
            f'<p class="outlook__label">{e(label)}</p>{quote(label, "p")}<ul class="outlook__lines">{body}</ul>'
            f'<p class="outlook__meta">National Weather Service forecast {e(spot)}{when}.{copy} A forecast, not a road report: '
            f'it doesn’t change {above}. <a href="{link}">NWS forecast</a></p></section>')



def fc_note(o):
    """Q15 home-board note from outlook(): only an NWS alert, new snow or freezing rain (the things that change a drive), as
    (what falls in the next OUTLOOK_HOURS, alerts that start later); ("", "") for "no new snow" and plain temperature
    lines, so calm days add nothing to the board."""
    if not o:
        return "", ""
    label, lines, _ = o
    win = f"in the next {OUTLOOK_HOURS} h"
    later = "; ".join(x.removeprefix(LATER).removeprefix(AHEAD).rstrip(".") for x in lines if x.startswith((LATER, AHEAD)))

    def snow_words(t):  # "About 3 in of new snow, starting around 4 PM" -> "about 3 in of new snow in the next 12 h, starting ..."
        amt, _, start = t.rstrip(".").partition(", ")
        # NWS's own words name their period ("10 to 14 in of new snow possible Friday")
        return f"{amt[0].lower()}{amt[1:]}" + (f" {win}" if amt.endswith("of new snow") else "") + (f", {start}" if start else "")

    soon = ""
    if label.startswith("NWS "):
        snow = next((x for x in lines if "of new snow" in x and not x.startswith(AFTER)), None)
        soon = label + (f"; {snow_words(snow)}" if snow else "")
    elif "of new snow" in label:
        soon = f"NWS forecast: {snow_words(label)}"
    elif label.startswith("Freezing rain: "):
        soon = f"NWS forecast: freezing rain {win}, {label.split(': ', 1)[1]}"
    elif re.search(r"freezing (rain|drizzle)|sleet", label, re.I):
        soon = f"NWS forecast: {label[0].lower()}{label[1:]}"
    return soon, later


def note_text(note):
    return "; ".join(x for x in note if x)


# road page slug -> weather.along() at its places (road_points), set by build(): a road crosses many NWS zones, so each alert
# says where it holds. The California pages also have a "Next 12 hours" card for one point: its alerts move to this card.
ROAD_NWS = {}
PASS_BY_SLUG = {}  # slug -> pass, set by build(): places to name on a road page
WA_POINTS = {}  # route -> [[milepost, lat, lon], ...], set by build() from config/wa-mileposts.json
ROAD_ALERTS_MAX, ROAD_PLACES_MAX = 8, 6  # SR 89 crosses five NWS offices: at 5 the Tahoe Winter Storm Watch was cut (2026-12-17)
WINTER = re.compile(r"snow|winter|blizzard|\bic[ey]\b|freez", re.I)  # named before wind and fog of the same severity on a road


# The few names that say too little on their own
ROAD_PLACES = {"Division #1": "Spokane", "Vantage Br.": "Vantage Bridge", "Siskiyou": "I-5 milepost 10",
               "runaway truck ramp (Laurel Hill)": "Laurel Hill", "SD State Line": "the South Dakota line", "Wye interchange": "Boise\u2019s Wye interchange",
               "Valley interchange": "the Valley interchange", "Concrete (Cottonwood)": "Cottonwood"}


def road_place(title):
    """A camera's title as a place on its road: "I-84 at Farewell Bend, eastbound, milepost 352" -> "Farewell Bend"."""
    t = re.sub(r"\s*\(I \d+ .*\)$", "", title)  # NDDOT "Beach - East (I 94 MP 0.52)", "Fargo - South (I 29 & I 94 Interchange)"
    t = re.sub(r"(\s+[NSEW]B| (North|South|East|West) Bound)?\s+-\s+(North|South|East|West)$", "", t)
    if m := re.fullmatch(r"I-\d+ at MM ([\d.]+)(?: \((.*)\))?", t):  # Iowa DOT mile markers, with a name for some
        t = m[2] or f"mile marker {m[1]}"
    t = re.sub(r",?\s*milepost [\d.]+", "", t)
    t = re.sub(r",?\s*\b(looking [a-z]+( to .*)?|(north|south|east|west)(bound)?( view)?)$", "", t, flags=re.I)
    t = re.sub(r"\s*\((between|View|near) .*\)|\s*\(\d\)$", "", t)
    if m := re.fullmatch(r"I-\d+ at MP ([\d.]+)(?: \(Looking \w+\))?", t):  # WSDOT, no name given
        return f"milepost {m[1]}"
    t = re.sub(r"^(I-|US |OR |SR )\d+[EW]?( at MP [\d.]+:?)?\s*(at (the )?|in |on )?", "", t).replace(" @ ", " at ").strip(" ,")
    t = re.sub(r" (\(I-\d+[^)]*\)|\((US|OR|SR) \d+[^)]*\))$", "", t)
    t = re.sub(r"^near (?:[^()]* \((.*)\)|(.*))$", lambda m: m[1] or m[2], t)  # "near I-5 (Goshen)" -> "Goshen"
    head_, _, tail = (t, "", "") if "(" in t else t.partition(", ")  # "Hood River, exit 64" -> "Hood River"; "Adams St, West Des Moines" -> the town
    t = re.sub(r" (road-weather station|ESS)$", "", head_ if not tail or re.match(r"exit|near", tail) else tail)
    return ROAD_PLACES.get(t, t) or title


def road_points(c, passes):
    """[(place, lat, lon)] along a road page's route: its cameras in page order, each of its passes where it fits best. The
    California pages name theirs (config "alert_places"): Highway 88 has one camera for 75 miles, but 33 Caltrans checkpoints."""
    if c.get("alert_places"):
        return [(x["name"], x["lat"], x["lon"]) for x in c["alert_places"]]
    pts = []
    for x in c["cams"]:  # two cameras at one place are one place
        if x.get("lat") is not None and (name := road_place(x["title"])) not in [n for n, *_ in pts]:
            pts.append((name, x["lat"], x["lon"]))

    def far(a, b):
        return math.hypot(a[1] - b[1], (a[2] - b[2]) * math.cos(math.radians(a[1])))
    for r in c.get("related") or []:
        if p := passes.get(r["slug"]):
            x = (r["name"].split(" (")[0], p["lat"], p["lon"])
            extra = [(far(pts[i - 1], x) if i else 0) + (far(x, pts[i]) if i < len(pts) else 0)
                     - (far(pts[i - 1], pts[i]) if 0 < i < len(pts) else 0) for i in range(len(pts) + 1)]
            pts.insert(extra.index(min(extra)), x)
    return pts


def road_alerts(slug, now, tz):
    """[(starts later?, words, what NWS says, [places])] for a road page, worst first within now and later (snow and ice
    before the rest at the same severity, then the one at more of our passes); None when NWS's alerts did not load. NWS splits one storm by zone: the same words and text at several places are one entry."""
    got = ROAD_NWS.get(slug)
    if not got or got["alerts"] is None:
        return None
    found = {}
    for f, at in got["alerts"]:
        if x := alert_span(f["properties"], now, tz):
            found.setdefault(x, []).extend(at)
    plain = lambda w: re.sub(r" (?:above|below|between) \d[\d,]*(?: and \d[\d,]*)? ft\b", "", w)  # its height doesn't move an alert up or down
    rank = lambda x: (*x[0][:2], not WINTER.search(x[0][3]), x[0][2], plain(x[0][3]), -len(got.get("passes", set()) & set(x[1])), x[0][4])
    return [(late, words, what, list(dict.fromkeys(at))) for (late, _, _, words, what), at in sorted(found.items(), key=rank)]


def some_places(at, n):
    """"Hyak, Easton and Elk Heights"; past n of them, "Hyak, Easton and 4 more places"."""
    if len(at) > n:
        at = at[:n - 1] + [f"{len(at) - n + 1} more places"]
    return " and ".join(x for x in (", ".join(at[:-1]), at[-1]) if x)


def road_alerts_html(c, road, now, tz, spots="our cameras and pass pages", above="road report", roads="this road", open_n=None):
    """The NWS alerts card of a road page: each alert, where on this road it holds, what NWS expects. open_n (Q46 Caltrans
    pages): the first open_n alerts and every warning in view (D64: never folded); 2 or more other alerts (watches, advisories,
    statements) go in one closed 'N more NWS alerts' fold."""
    got, found = ROAD_NWS.get(c["slug"]), road_alerts(c["slug"], now, tz)
    if not got:
        return ""
    road = e(road)
    all_us = '<a href="https://www.weather.gov/">weather.gov</a>'
    if found is None:
        return f'<div data-nosnippet><p class="note">National Weather Service alerts for {road} did not load at our last check. See {all_us}.</p></div>'
    when = got["old"] or now
    spots = (f'the {got["n"]} places we check on {roads} ({spots})' if got["n"] == got["of"] else
             f'{got["n"]} of the {got["of"]} places we check on {roads} ({spots}; the rest did not load)')
    copy = f" NWS did not answer at this check: this is what it gave us at {old_time(when, now, tz)}." if got["old"] else ""
    at = old_time(when, now, tz)
    if not found:
        return (f'<div data-nosnippet><p class="note">No National Weather Service alerts for {road} at {at}, at {spots}.'
                f'{copy} See {all_us}.</p></div>')
    body, texts = "", set()
    fold = len({what for _, _, what, _ in found[:ROAD_ALERTS_MAX] if what}) > 2  # I-80 and SR 89: over 1,200 px on a phone
    for _, words, what, places in found[:ROAD_ALERTS_MAX]:
        quote = f'<span class="outlook__said">NWS, for the whole alert area: “{e(what)}”</span>' if what and what not in texts else ""
        if quote and texts - {""} and fold:
            quote = f'<details class="segments-more"><summary>What NWS expects</summary>{quote}</details>'
        texts.add(what)
        where = f"all {len(places)} places we check" if len(places) == got["of"] > 2 else some_places(places, ROAD_PLACES_MAX)
        body += (f'<li><strong>{e(words)}</strong> at {e(where)}.{quote}</li>')
    n_in = min(len(found), ROAD_ALERTS_MAX)
    if open_n and n_in > open_n + 1:  # every warning stays in view (D64: never folded); only watches, advisories and statements fold
        parts = body.split("<li>")[1:]
        warn = [" Warning" in words for _, words, _, _ in found[:ROAD_ALERTS_MAX]]
        shown = [x for i, x in enumerate(parts) if i < open_n or warn[i]]
        rest = [x for i, x in enumerate(parts) if not (i < open_n or warn[i])]
        if len(rest) > 1:
            body = ("".join("<li>" + x for x in shown) + f'<li><details class="segments-more"><summary>{len(rest)} more NWS alerts on {road} '
                    f'(watches, advisories or statements)</summary><ul class="outlook__lines">{"".join("<li>" + x for x in rest)}</ul></details></li>')
    more = len(found) - ROAD_ALERTS_MAX
    return (f'<section data-nosnippet class="outlook" aria-label="NWS weather alerts on {e(c["short"])}">'
            f'<h2 class="outlook__ask">Weather alerts on {road}</h2>'
            f'<ul class="outlook__lines">{body}</ul>'
            f'<p class="outlook__meta">{f"{more} more on {all_us}. " if more > 0 else ""}National Weather Service alerts at {spots}, '
            f'{at}. Times are {now.astimezone(tz).strftime("%Z")}.{copy} A forecast, not a road report: it '
            f'doesn’t change the {above} above.</p></section>')


ROAD_FC_MAX = 4  # pass forecasts on one road page (I-5 Oregon has 4)
ROAD_FC_SKIP = ("Snow level ", "Above freezing: ", "Chance of rain or snow: ", "Dry: ")  # the pass page has them; never a hazard


def road_fc_html(c, now, tz, road):
    """Q46 follow-up (persona 'leaving tomorrow', road steps 1 and 2b): a report-list road page had no forecast at all. One row
    per pass page on the road (config "related", road order, up to ROAD_FC_MAX) from the same outlook() as the pass page: its
    headline (one shared headline when every pass has the same), every line that names a hazard (alerts, new snow, freezing rain,
    ice, fog), then what comes after the window, the height NWS's numbers are for, and a link to the pass page's 7-day forecast.
    Only the snow level, 'above freezing' and chance-of-precipitation lines stay on the pass page. When road_alerts_html() covered
    every place, the alerts are said there once and a row only points to them, as on the Caltrans pages. '' without a pass page."""
    same = re.compile(rf" \({re.escape(c.get('route', ''))}\)$")  # 'Lookout Pass (I-90)' under 'the passes on I-90'
    rel = [dict(PASS_BY_SLUG[x["slug"]], short=same.sub("", x.get("name") or PASS_BY_SLUG[x["slug"]]["name"]))  # the road page's name
           for x in c.get("related") or [] if x.get("slug") in PASS_BY_SLUG][:ROAD_FC_MAX]
    if not rel:
        return ""
    got = ROAD_NWS.get(c["slug"])
    along = bool(got) and got["alerts"] is not None and got["n"] == got["of"]
    rows, ups, old = [], [], []
    for p in rel:
        nws = weather.bundle(p["lat"], p["lon"], now)
        here = []
        if along:
            if nws.get("alerts"):  # current alerts at this pass: named in the card above, pointed to here
                now_w, _ = alert_words(nws, now, tz, p["elev_ft"])
                here = [f"{now_w[0]}{f' and {len(now_w) - 1} more' if len(now_w) > 1 else ''}: see the weather alerts above."] if now_w else []
            nws = {**nws, "alerts": [], "old": {k: v for k, v in nws["old"].items() if k != "alerts"}}
        o = outlook(nws, p["elev_ft"], now, tz)
        link = f'<a href="/passes/{e(p["slug"])}/#forecast" aria-label="{e(p["short"])} 7-day forecast">7-day forecast</a>'
        head = f'<span class="outlook__pass"><strong>{e(p["short"])}</strong>, {p["elev_ft"]:,} ft \u00b7 {link}</span>'
        if not o:
            nws_link = f"https://forecast.weather.gov/MapClick.php?lat={p['lat']:.4f}&lon={p['lon']:.4f}"
            rows.append((None, head, here, ["The NWS forecast for these hours did not load at our last check."], [], nws_link))
            continue
        label, lines, updated = o
        if updated:
            ups.append(updated)
            old += [t for k, t in nws["old"].items() if k != "periods"]
        later = [x for x in lines if x.startswith((LATER, AHEAD, AFTER))]
        now_l = [x for x in lines if x not in later and not x.startswith(ROAD_FC_SKIP)]
        high = height_words(nws, p["elev_ft"], "the pass") if updated else ""
        rows.append((label.rstrip("."), head, here, now_l, later + ([f"These numbers are for {high}."] if high else []), None))
    labels = {r[0] for r in rows}
    one = len(rel) == 1
    shared = len(labels) == 1 and None not in labels  # one headline for every pass: said once, large, as on the pass page
    all_here = not one and all(r[2] for r in rows)  # every pass has an alert the card above lists: one pointer, not one per row
    one_here = one and shared and rows[0][2]  # one pass with an alert: the pointer above its headline, as the pass page leads with it
    if one_here:
        rows[0] = rows[0][:2] + ([],) + rows[0][3:]
    body = ""
    for label, head, here, now_l, aside, nws_link in rows:
        top = "" if shared or label is None else f'<span class="outlook__row-label">{e(label)}.</span>'
        lines_h = "".join(f'<span class="outlook__row-line">{e(x)}</span>' for x in ([] if all_here else here))  # an alert first
        lines_h += top + "".join(f'<span class="outlook__row-line">{e(x)}</span>' for x in now_l)
        if nws_link:
            lines_h += f'<span class="outlook__row-line"><a href="{nws_link}">See NWS</a>.</span>'
        aside_h = "".join(f'<span class="outlook__row-aside">{e(x)}</span>' for x in aside)
        body += f"<li>{head}{lines_h}{aside_h}</li>"
    many = "" if one else ("At both passes: " if len(rows) == 2 else f"At all {len(rows)} passes: ")
    lab = next(iter(labels)) if shared else ""
    lab = lab[:1].lower() + lab[1:] if many and not lab.startswith("NWS") else lab
    lead = "".join(f'<p class="outlook__row-line">{e(x)}</p>' for x in (one_here or [])) + (
        f'<p class="outlook__label">{many}{e(lab)}</p>' if shared else "") + (
        f'<p class="outlook__row-line">NWS alerts at every pass: see the weather alerts above.</p>' if all_here else "")
    lo, hi = (old_time(min(ups), now, tz), old_time(max(ups), now, tz)) if ups else ("", "")
    when = (f", updated {lo}" if lo == hi else f", updated {lo} to {hi}") if ups else ""
    copy = f" NWS did not answer at this check: some of this is what it gave us at {old_time(min(old), now, tz)}." if old else ""
    where = "the pass" if one else "the passes"
    return (f'<section data-nosnippet class="outlook" aria-label="Next {OUTLOOK_HOURS} hours, NWS forecast at {where} on {e(road)}">'
            f'<h2 class="outlook__ask">Next {OUTLOOK_HOURS} hours at {where} on {e(road)}</h2>{lead}'
            f'<ul class="outlook__rows">{body}</ul>'
            f'<p class="outlook__meta">National Weather Service forecast for {"the pass" if one else "each pass"}{when}'
            f'. Times are {now.astimezone(tz).strftime("%Z")}.{copy} '
            f'A forecast, not a road report: it doesn’t change the road report above.</p></section>')


# state code -> weather.statewide() for the hubs that carry a statewide road report (HUB_STATES), set by build(). Until 2026-12-17
# /states/montana/ listed 459 road sections and said nothing of the Winter Storm Warning for its western passes.
STATE_NWS = {}
HUB_STATES = ("ND", "MT", "IA", "MN", "KS", "WI", "SD", "NE", "IL", "MO", "OH")
STATE_ALERTS_OPEN, STATE_ALERTS_MAX, STATE_AREAS_MAX = 4, 30, 6  # alerts in view, alerts in all, area names before they fold


def state_alerts(state, now, tz):
    """[(starts later?, words, {what NWS says: ([[zone type, name]], [passes])})], ranked like road_alerts(); None when NWS's
    alerts did not load. Two NWS offices can word one storm differently: one entry, each text with its own areas."""
    got = STATE_NWS.get(state)
    if not got or got["alerts"] is None:
        return None
    found = {}
    for f, areas, at in got["alerts"]:
        if x := alert_span(f["properties"], now, tz):
            rank = (*x[:2], not WINTER.search(x[3]), x[2])
            one = found.setdefault(x[3], [rank, {}])
            one[0] = min(one[0], rank)
            areas_, at_ = one[1].setdefault(x[4], ([], []))
            areas_ += [a for a in areas if a not in areas_]
            at_ += [p for p in at if p not in at_]
    # NWS lists its alerts in a different order from one question to the next (two builds of one run put 'Southern High
    # Plains' before and after 'Eastern Glacier' on /states/montana/, 2026-12-24): texts by their areas, places by name.
    steady = lambda texts: {t: (a, sorted(p)) for t, (a, p) in sorted(texts.items(), key=lambda x: (sorted(n for _, n in x[1][0]), x[0]))}
    return [(rank[0], words, steady(texts)) for words, (rank, texts) in sorted(found.items(), key=lambda x: (x[1][0], x[0]))]


def area_words(areas, at, state, got):
    """(where an alert holds in plain words, the full list of its areas or "" when the words already name them all)."""
    sname = STATE_NAMES[state]
    names = sorted(dict.fromkeys(n for _, n in areas))
    kinds = {t for t, _ in areas}
    passes = f', including {some_places(at, 4)}' if at else ""
    if not names:
        return f"parts of {sname}{passes}", ""
    if kinds == {"public"} and len(names) == got["zones"]:
        return f"all of {sname}{passes}", ""
    county = set(names) <= got["county_names"]
    if len(names) <= STATE_AREAS_MAX:
        # NWS's own names can hold commas: "Eastern Glacier, Western Toole, and Central Pondera"
        said = "; ".join(names) if any(re.search(r",| and ", n) for n in names) else some_places(names, STATE_AREAS_MAX) + ((" counties" if len(names) > 1 else " County") if county else "")
        return ("parts of " if kinds == {"county"} else "") + said + passes, ""
    if kinds == {"public"}:
        n = f'{len(names)} of {sname}’s {got["zones"]} {"counties" if got["counties"] else "NWS forecast areas"}'
    else:
        n = f'{"parts of " if kinds == {"county"} else ""}{len(names)} {"counties" if county else "NWS areas"}'
    return n + passes, "; ".join(names)


def state_alerts_html(state, now, tz, above="road report"):
    """(the NWS alerts card of a state hub, one line about it for the top of the page or "")."""
    got, found, sname = STATE_NWS.get(state), state_alerts(state, now, tz), STATE_NAMES[state]
    if not got:
        return "", ""
    all_us = '<a href="https://www.weather.gov/">weather.gov</a>'
    if found is None:
        return f'<div data-nosnippet><p class="note">National Weather Service alerts for {sname} did not load at our last check. See {all_us}.</p></div>', ""
    at = old_time(got["old"] or now, now, tz)
    copy = f" NWS did not answer at this check: this is what it gave us at {at}." if got["old"] else ""
    if not found:
        return f'<div data-nosnippet><p class="note">No National Weather Service alerts anywhere in {sname} at {at}.{copy} See {all_us}.</p></div>', ""
    seen = set()

    def said(quotes):
        """[(NWS's own sentence, its areas or "")]: in view for the first alert when there is one, else folded in one line."""
        new = [x for x in quotes if x[0] and x[0] not in seen]  # two alerts can share a sentence: said once
        first = not seen and len(new) == 1
        seen.update(t for t, _ in new)
        q = "".join(f'<span class="outlook__said">{f"{e(where)}: " if where else ""}“{e(t)}”</span>' for t, where in new)
        return q if first or not q else f'<details class="segments-more"><summary>What NWS expects</summary>{q}</details>'

    def li(x):
        _, words, texts = x
        areas, passes = [], []
        for a, b in texts.values():
            areas += [y for y in a if y not in areas]
            passes += [y for y in b if y not in passes]
        where, names = area_words(areas, sorted(passes), state, got)
        many = len([t for t in texts if t]) > 1
        quotes = said([(t, area_words(a, [], state, got)[0] if many else "") for t, (a, _) in texts.items()])
        full = f'<details class="segments-more"><summary>All {names.count("; ") + 1} areas</summary>{e(names)}</details>' if names else ""
        return f'<li><strong>{e(words)}</strong> in {e(where)}.{full}{quotes}</li>'
    items = [li(x) for x in found[:STATE_ALERTS_MAX]]
    first, rest, more = items[:STATE_ALERTS_OPEN], items[STATE_ALERTS_OPEN:], len(found) - len(items)
    card = (f'<section data-nosnippet class="outlook" id="nws-alerts" aria-label="NWS weather alerts in {sname}">'
            f'<h2 class="outlook__ask">Weather alerts in {sname}</h2><ul class="outlook__lines">{"".join(first)}</ul>'
            + (f'<details class="segments-more"><summary>{len(rest)} more alert{"s" if len(rest) > 1 else ""}</summary>'
               f'<ul class="outlook__lines">{"".join(rest)}</ul></details>' if rest else "")
            + f'<p class="outlook__meta">{f"{more} more on {all_us}. " if more > 0 else ""}Every National Weather Service alert for {sname}, {at}; '
            f'area names and quotes are NWS’s own. Times are {now.astimezone(tz).strftime("%Z")}.{copy} A forecast, not a road report: it '
            f'doesn’t change the {above} above.</p></section>')
    named = [next((x for x in found if x[0] == part), None) for part in (False, True)]
    words = [x[1].removeprefix("NWS ") for x in named if x]
    n = len(found) - len(words)
    line = (f'<p class="board-intro__fc"><span data-nosnippet>National Weather Service: {e("; ".join(words))}'
            f'{f", and {n} more" if n else ""}. <a href="#nws-alerts">See where</a></span></p>')
    return card, line


def road_note(slug, now, tz):
    """Board-row note for a road page, like fc_note(): (alerts in the next OUTLOOK_HOURS, later ones): the first of each kind,
    two kinds at most (one later kind when something comes sooner), and how many more alerts the page lists."""
    found, out = road_alerts(slug, now, tz) or [], []
    for part in (False, True):
        xs, kinds = [x for x in found if x[0] == part], {}
        for _, words, _, at in xs:  # "NWS Winter Storm Watch from 10 AM Sun to 4 PM Mon" -> "NWS Winter Storm Watch"
            kinds.setdefault(re.split(r" (?:from|until|above|below|between) |,", words)[0], f"{words} at {some_places(at, 2)}")
        named = list(kinds.values())[:1 if out and out[0] else 2]
        more = len(xs) - len(named)
        out.append("; ".join(named) + (f", and {more} more alert{'s' if more > 1 else ''}" if more else ""))
    return tuple(out)


# ---------------------------------------------------------------- status

LEVELS = {
    "closed":  ("is-closed",  "Closed"),
    "snowice": ("is-snowice", "Snow or ice on the road"),
    "caution": ("is-caution", "Wet road, take care"),
    "clear":   ("is-clear",   "Clear road"),
    "unknown": ("is-unknown", "No current report"),
}

# The headline when the report puts snow or ice on only part of the road ("Icy Patches", "Spots of ice", "snow and ice in places"):
# "Snow or ice on the road" read as the whole road while the answer below it said "In places" (Lost Trail, Idaho 511, 2026-12-30).
SNOW_IN_PLACES = "Snow or ice in places"


def in_places(st, level, ans, nxt=None):
    """The headline (st["in_places"], own_label()) is SNOW_IN_PLACES: snow or ice is what sets the colour, the "Snow or ice on the road?" answer is "In places"
    ("Icy Patches", "Spots of ice"), nothing else names the road (a label of its own: a closure, a chain rule, words we don't
    know), no Idaho 511 special condition names snow ("Drifting Snow" is no patch), no harsh words ("travel not advised"), and, when the
    report is old, no road-up report (nxt, road_next()) that may be newer says more (up_says_more(): a closure, snow or ice on all
    of the road, harsh words). stale_worse() swaps only for a worse colour, so an old "Icy Patches" must not head a newer "Snow Covered"
    milder. Until 2027-01-01 any old report lost the words: Lost Trail's box read "Snow or ice on the road" over its own answer "In
    places" (Idaho 511 "Icy Patches", 13 h old, MDT "Icy Patches" on the road up) and its board row said it had changed to "in places".
    An old report with no road up, or whose road-up feed is lost, keeps "in places": the box and board row still say "old report"."""
    if not (level == "snowice" and st and not st.get("label") and ans.get("Snow on the road?") == "In places"
            and not special_snow(st) and not HARSH_WORDS.search(surface_of(st))):
        return False
    # any road-up report not known to be older than the pass's own counts, an old or late one too: here it can only keep the fuller
    # headline (stale_worse() skips those, as there they would make it harsher); a crash row (hot) is no road report
    return not (st.get("stale_h") and any(up_says_more(x) for x in nxt or [] if not x.get("hot")
                                          and not (x.get("updated") and st.get("updated") and x["updated"] <= st["updated"])))


def up_says_more(x):
    """A road-up report (road_next()) that says more than snow or ice in places: a closure, harsh words ("Severe Driving Conditions"
    beside "Icy Patches" in one MDT section, Idaho 511 "Travel Not Advised", ODOT notes in "also"), a special condition that names snow ("Drifting Snow"),
    or snow or ice on all of the road ("Snow Covered"); at the snow level, words we can't read that way count as the whole road."""
    if x.get("lv") == "closed":
        return True
    texts = [w for w in [x.get("word"), x.get("surface"), x.get("special"), *(x.get("words") or [])] if w]
    if any(HARSH_WORDS.search(w) for w in texts + [x.get("also") or ""]) or special_snow({"restrictions": [("Special conditions", x["special"])]} if x.get("special") else None):
        return True
    snowy = [w for w in texts if SNOW_WORDS.search(w)]
    if x.get("lv") == "snowice":
        return not snowy or any(snow_spread(w) != "In places" for w in snowy)
    return any(snow_spread(w) == "Yes" for w in snowy)

# States whose official road report we do not carry at all (Teton Pass: WYDOT publishes no feed and no reuse terms, OWNER D25).
# "No current report" would blame the agency for our gap: on 2026-12-16 the page said it while WYDOT had chain law on WY 22.
NOT_CARRIED = {"WY"}


def status_label(st, level, state):
    """The status words for boards, lists and verdicts: the report's own label, else the level's."""
    if not st and state in NOT_CARRIED:
        return f"See {DOT_NAMES[state][0]}\u2019s report"
    if isinstance(st, NotLoaded):
        return "Report not loaded"
    return (st or {}).get("label") or own_label(st, level)


def own_label(st, level):
    """The level's headline, or SNOW_IN_PLACES for a report with snow or ice on part of the road (in_places())."""
    return SNOW_IN_PLACES if level == "snowice" and (st or {}).get("in_places") else LEVELS[level][1]


def ago_text(h):
    """A fresh report's age as the page JS words it ([data-ago]): 'under an hour ago', '1 hour ago', '4 hours ago'."""
    return "under an hour ago" if h < 1 else f"{int(h)} hour{'s' if int(h) != 1 else ''} ago"


def age_words(h):
    """Report age in plain words: 13 hours, 30 hours, 3 days."""
    return f"{int(h)} hours" if h < 48 else f"{int(h // 24)} days"


def stale_tag(st):
    """Board-row note for an old official report; empty when the report is fresh."""
    if not (st or {}).get("stale_h"):
        return ""
    if st.get("up_own"):  # the label above is the newer report on the road up; the old one is the pass's own
        return f'<span class="pass-row__stale">At the pass: {e(st["up_own"])} (old report: {age_words(st["stale_h"])} old)</span>'
    return f'<span class="pass-row__stale">Old report: {age_words(st["stale_h"])} old</span>'


def status_note(st, tz):
    """What must be said beside a status wherever it is repeated (nearby lists, camera pages): the report is old, or it is
    from an earlier check because the feed did not load. Plain text, empty when the report is fresh."""
    st = st or {}
    return "; ".join(x for x in (f"as of {hm(st['late_t'], tz, True)}" if st.get("late_t") else "",
                                 (f'at the pass: {st["up_own"]} (old report: {age_words(st["stale_h"])} old)' if st.get("up_own") else
                                  f'old report: {age_words(st["stale_h"])} old') if st.get("stale_h") else "") if x)


def udot_time_tag(p, st):
    """Board rows: the time of UDOT's report. UDOT restamps all its segments together, hours apart on holidays and weekends
    (2026-12-25: ~4 h), so a row's road word can be nearly UDOT_MAX_AGE old while every other state's is minutes old."""
    if p.get("state") != "UT" or not (st or {}).get("updated"):
        return ""
    return f'<span class="pass-row__road">UDOT report {e(hm(st["updated"], ZoneInfo(p.get("tz") or "America/Denver"), True))}</span>'


def note_tag(note):
    return f' <span class="pass-row__stale">{e(note[:1].upper() + note[1:])}</span>' if note else ""


INFO_ONLY = {"Notes", "Snow beside the road", "Trucks", "UDOT road sensor"}  # shown, but not used to pick the status colour


# Words for snow, ice or frost on the road, shared by the status colour and the "Snow on the road?" answer so the two
# cannot disagree ("bare and dry with frost in places" used to be a "Clear road"). Whole words: "ice" is also in "device".
# Not a frozen road: frost heaves (broken pavement), snow chains and snow tires (gear).
SNOW_WORDS = re.compile(r"snow(?! (?:chain|tire))|\b(?:ice|iced|icy|icing)\b|slush|frost(?! ?heav)|compact|packed", re.I)
NO_SNOW = re.compile(r"\bno (?:snow|ice)(?: (?:or|and) (?:snow|ice))?\b", re.I)
# Water standing on or running over the road. A flood watch or warning is a forecast, not a report about the road.
WATER_WORDS = re.compile(r"(?<!no )(?:standing water|high water|\bponding|\bflood(?:s|ed|ing)?\b(?!\s+(?:watch|warning|advisory|stage))|"
                         r"\bwater (?:is )?(?:flowing |running )?(?:over|across|on) (?:the |both )?(?:road|roadway|highway|lanes?|pavement)\b)", re.I)


def water_in(text):
    """The agency's own words for water on the road, or ''. On 2026-12-19 ODOT had "Standing Water / Flooding" on I-84 over Deadman Pass
    and neither the top of its page, the boards nor I-84's list said so: the chain advice was the label and hid it."""
    parts = [t.strip(" .") for t in re.split(r"(?<=[.!?])\s+|[;,]\s*", text or "")]
    return "; ".join(dict.fromkeys(t for t in parts if WATER_WORDS.search(t)))


def special_snow(st):
    """Idaho 511's special conditions that name snow or ice, as published: ["Drifting Snow"]. They set the colour with the surface
    (classify()), so the answer and the board row must name them: Malad Summit said "Snow or ice on the road" over "None reported"
    and "Wet" (2026-12-21, "Wet" with "Drifting Snow")."""
    parts = [t.strip() for k, v in (st or {}).get("restrictions", []) if k == "Special conditions" for t in v.split(",")]
    return list(dict.fromkeys(t for t in parts if SNOW_WORDS.search(NO_SNOW.sub("", t)) and not re.search(r"chain|traction", t, re.I)))


def water_said(st):
    """The same for a pass's own report: the surface and Idaho 511's special conditions. '' when closed: the closure's words say why."""
    if not st or st.get("no_report") or (st.get("said") or {}).get("closed"):
        return ""
    return water_in("; ".join([st.get("road") or ""] + [t for k, t in st.get("restrictions", []) if k == "Special conditions"]))


def water_next(nxt):
    """[(the agency's words, [sections])] for the joining sections with water on the road."""
    by = {}
    for x in nxt or []:
        w = water_in("; ".join((x.get("words") or []) + [x.get("special") or ""]))
        if w and not x.get("hot") and x["lv"] != "closed":
            by.setdefault(w, []).append(next_place(x))
    return list(by.items())


def water_lines(st, nxt, dot):
    """What the top of a pass page must say about water on the road, at the pass and on the road up to it."""
    own, up = water_said(st), next_words(water_next(nxt))
    return (([f"Water on the road, {dot}\u2019s report: {alert_quote({'msg': own})}"] if own else [])
            + ([f"Water on the road up to the pass: {up}"] if up else []))


def water_tag(st, nxt):
    """Board row: the same, short. A row without a label of its own already shows the report's words."""
    # a Utah row shows UDOT's words even with a label ('Closed eastbound'), so its water is already there (no direction inside quotes)
    own = water_said(st) if ((st or {}).get("label") and not udot_one_way(st)) or water_in((st or {}).get("road") or "") != water_said(st) else ""
    up = "; ".join(w for w, _ in water_next(nxt))
    return "".join(f'<span class="pass-row__chains">{e(t)}</span>' for t in
                   ([f"Water on the road: {alert_quote({'msg': own}, 110)}"] if own else []) + ([f"Water on the road up: {up}"] if up else []))


def road_water_tag(segs):
    """Road row: how many of its reports have water on the road, in the agency's words."""
    has = [w for s in segs if s["lv"] != "closed" and (w := water_in(s["cond"]))]
    if not has:
        return ""
    where = f"in {len(has)} of {len(segs)} reports" if len(segs) > 1 else "in this report"
    return f'<span class="pass-row__chains">Water on the road {where}: {e(alert_quote({"msg": max(has, key=has.count)}, 110))}</span>'


def kind_words(road, restrictions, lv):
    """A road page's headline wording for one report: the road surface, plus the chain rule or special condition when that is
    what sets the colour (a red "Dry" hid "Blowing Snow")."""
    road = road[:1].upper() + road[1:].lower()
    if not road or classify({"road": road, "restrictions": []}) == lv:
        return road
    extra = [t for t in dict.fromkeys(t.strip().rstrip(".") for t in restrictions) if not re.match(r"no restrictions", t, re.I)]
    return "; ".join([road] + extra)


# Surface words that mean a good road. Until 2026-12-20 ANY words we did not know made the road green: "Impassable", "Travel not advised"
# or WSDOT's "Reports have ended for this season" would have read "Clear road".
GOOD_WORDS = re.compile(r"\b(?:bare|dry|clear|good|normal|seasonal|open|no (?:restrictions?|chains?|advisories|problems?))\b", re.I)
NOT_SAID = re.compile(r"^\W*(?:(?:road )?conditions? )?(?:are |is )?(?:unknown|unavailable|not (?:available|reported|known)|n/?a|none)\b|"
                      r"\breports? (?:have|has) ended\b|\bno (?:current |road )*(?:report|information)\b", re.I)
HARSH_WORDS = re.compile(r"impass[ai]ble|\btravel (?:is )?not (?:advised|recommended)|\bno (?:unnecessary )?travel\b|\b(?:hazardous|dangerous|treacherous)\b"
                         r"(?! (?:materials?|goods|cargo))|\bsevere driving|\bblizzard|\bwhite ?-?out", re.I)


def surface_of(st):
    """The report's words about the road itself (WSDOT: without its notices and closure sentences)."""
    road = (st["said"]["surface"] or st.get("road", "")) if st.get("said") else st.get("road") or ""
    return re.sub(r"\s+", " ", road).strip().rstrip(".;, ")


def odd_label(st, level):
    """The headline for a surface we have no words of our own for: the agency's own, so never "Wet road" or "Snow or ice"; else None."""
    road = surface_of(st or {})
    if (not road or level not in ("caution", "snowice") or SNOW_WORDS.search(NO_SNOW.sub("", road)) or WATER_WORDS.search(road)
            or not HARSH_WORDS.search(road) and (GOOD_WORDS.search(road) or NOT_SAID.search(road) or re.search(CAUTION_WORDS, road, re.I))):
        return None
    if level == "snowice" and not HARSH_WORDS.search(road):  # the chain rule sets the colour, and says so
        return None
    return road[:1].upper() + road[1:] if len(road) <= 45 else "Take care: read the report"


CAUTION_WORDS = (r"wet|traction (tires|devices)|carry chains|chains? (are )?(advised|recommended)|freezing|fog|caution|"
                 r"severe driving")


PART_OF_ROAD = re.compile(r"in places|spots|areas of|patch", re.I)


def snow_spread(road):
    """"Yes" when the report puts snow or ice on the road as a whole, "In places", or "" for none. "in places" counts for its own sentence:
    WSDOT's "Compact snow and ice. Snow drifts in places" (Sherman, 2026-12-21) read "In places", and the boards said the road had got
    better. "Snow covered, compact snow and ice in places" is the whole road too; "snow, ice and slush in places" is one list."""
    found = [x for x in re.split(r"[.;]", NO_SNOW.sub("", road or "")) if SNOW_WORDS.search(x)]
    whole = [x for x in found if not PART_OF_ROAD.search(x) or any(re.search(r"\bsnow[- ]covered\b", c, re.I) and not PART_OF_ROAD.search(c) for c in x.split(","))]
    return "Yes" if whole else "In places" if found else ""


def classify(st):
    """Map official DOT wording to one of the five road-status levels."""
    if not st:
        return "unknown"
    if st.get("level"):  # Caltrans: from the chain-control code itself, not from words in its sentence
        return st["level"]
    text = " ".join([st.get("road", "")] + [t for k, t in st.get("restrictions", []) if k not in INFO_ONLY]).lower()
    text = text.replace("no chain controls", "").replace("no restrictions", "").replace("no report", "")
    if not text.strip():
        return "unknown"
    if st["said"]["closed"] if st.get("said") else re.search(r"\b(closed|closure)\b", text) and "not closed" not in text:
        return "closed"  # WSDOT writes whole sentences ("the right lane is closed"), read by wa_alerts.pass_report()
    if (SNOW_WORDS.search(NO_SNOW.sub("", text))
            or re.search(r"chains? (are )?required|\br-[123]\b|chain control|traction (tires|devices) required", text)):
        return "snowice"
    road = surface_of(st)
    if HARSH_WORDS.search(road):
        return "snowice"
    if WATER_WORDS.search(text) or re.search(CAUTION_WORDS, text):
        return "caution"
    if road and NOT_SAID.search(road):
        return "unknown"
    if GOOD_WORDS.search(road or text):
        return "clear"
    return "caution" if road else "unknown"  # words we don't know are never an all-clear


# ---------------------------------------------------------------- pieces

WORDMARK = ('<svg viewBox="0 0 26 20" aria-hidden="true"><path d="M1 19 9 5l4 6 4-7 8 15z" fill="#0f5c45"/>'
            '<path d="m9 5 2.2 3.8-1.5-.6-1 1.2-.9-1.4-1.4.6z" fill="#fff"/></svg>')


STATE_ROUTE = {"OR": "Oregon", "WA": "Washington", "CA": "California", "ID": "Idaho", "MT": "Montana", "WY": "Wyoming", "IA": "Iowa"}


def shield(route):
    """Inline SVG route marker: interstate shield for I-xx, US shield for US xx, plain oval for state routes."""
    num = route.split()[-1].replace("I-", "")
    prefix = route.split()[0]
    if route.startswith("S-"):  # Montana secondary highways, written "S-278" in MDT's feed
        num, prefix = route[2:], "S"
    if prefix in STATE_ROUTE or prefix in ("SR", "S"):
        label = (f"{STATE_ROUTE[prefix]} Route" if prefix in STATE_ROUTE
                 else "Secondary Route" if prefix == "S" else "State Route")
        return (f'<svg class="shield" viewBox="0 0 36 36" role="img" aria-label="{label} {e(num)}">'
                '<ellipse cx="18" cy="18" rx="16" ry="13" fill="#fff" stroke="#1e2328" stroke-width="2"/>'
                f'<text x="18" y="23" text-anchor="middle" font-family="Overpass,Arial" font-weight="800" '
                f'font-size="{13 if len(num) < 3 else 11}" fill="#1e2328">{e(num)}</text></svg>')
    if route.startswith("I-"):
        return (f'<svg class="shield" viewBox="0 0 36 36" role="img" aria-label="Interstate {e(num)}">'
                '<path d="M3 4c5 1.5 10 1 15-1.5C23 5 28 5.5 33 4c1.5 12-1 23-15 30C4 27 1.5 16 3 4z" fill="#fff"/>'
                '<path d="M5 6c4.3 1.2 8.7.8 13-1.3 4.3 2.1 8.7 2.5 13 1.3l.3 5H4.7z" fill="#b42318"/>'
                '<path d="M4.8 12h26.4c-.4 9.6-3.4 16.4-13.2 20.4C8.2 28.4 5.2 21.6 4.8 12z" fill="#1d4f91"/>'
                f'<text x="18" y="26" text-anchor="middle" font-family="Overpass,Arial" font-weight="800" font-size="11" fill="#fff">{e(num)}</text></svg>')
    return (f'<svg class="shield" viewBox="0 0 36 36" role="img" aria-label="US Route {e(num)}">'
            '<path d="M5 3h26c.5 4 2 6 2 10 0 9-6 15-15 20C9 28 3 22 3 13c0-4 1.5-6 2-10z" fill="#fff" stroke="#1e2328" stroke-width="2"/>'
            f'<text x="18" y="23" text-anchor="middle" font-family="Overpass,Arial" font-weight="800" font-size="13" fill="#1e2328">{e(num)}</text></svg>')


def json_ld(obj):
    """A JSON-LD script tag; '</' is escaped so feed text can never close the tag."""
    return ('<script type="application/ld+json">'
            + json.dumps(obj, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/") + "</script>")


def social(title, desc, path, image=None, image_alt=""):
    """Open Graph and Twitter card tags. image: an absolute URL with no cache-busting query."""
    tags = [("og:type", "website"), ("og:site_name", "Conditions Now"), ("og:title", title),
            ("og:description", desc), ("og:url", f"{BASE}{path}")]
    if image:
        tags += [("og:image", image), ("og:image:alt", image_alt)]
    out = "".join(f'<meta property="{k}" content="{e(v)}">' for k, v in tags)
    return out + f'<meta name="twitter:card" content="{"summary_large_image" if image else "summary"}">'


GA_ID = "G-GX6CFY3E89"  # Google Analytics 4 (owner D44, 2026-12-22); measurement IDs are public by design


def page_type(path):
    """Coarse page kind sent with every analytics hit, so reports can compare passes, roads, states and camera pages."""
    if path == "/":
        return "home"
    for prefix, kind in (("/passes/", "pass"), ("/roads/", "road"), ("/sources/", "sources"), ("/privacy/", "privacy"), ("/reports/", "report"), ("/views/", "view"), ("/blooms/", "bloom"), ("/flower-farms/", "farm")):
        if path.startswith(prefix):
            return kind
    if path.startswith("/states/"):
        return "state_cameras" if path.rstrip("/").endswith("/cameras") else "state"
    return "other"


# Coarse in-app browser tag (owner 2026-12-26, 'how can direct be 101 real?'): links opened inside these apps often reach us
# without a referrer, so GA files them as Direct. Only the app name (or 'none') is sent as the GA parameter in_app; the user
# agent itself is never stored. Order matters: Instagram's browser can also carry Facebook's FBAV token.
IN_APPS = (("instagram", "Instagram"), ("facebook", "FBAN|FBAV"), ("reddit", "Reddit"), ("line", "\\bLine\\/"),
           ("snapchat", "Snapchat"), ("google_app", "\\bGSA\\/"), ("whatsapp", "WhatsApp"))


def in_app_js():
    """JS expression giving the in_app value from navigator.userAgent (tools/ga-snapshot.mjs IN_APPS lists the same names)."""
    tests = "".join(f'/{rx}/.test(u)?"{name}":' for name, rx in IN_APPS)
    return f'(function(u){{return {tests}"none";}})(navigator.userAgent||"")'


def analytics_tag(path):
    """GA4 only on the real site and never for automated browsers (our own Playwright checks set navigator.webdriver)."""
    return (f'<script>(function(){{if(location.hostname!=="conditionsnow.com"||navigator.webdriver)return;'
            f'var s=document.createElement("script");s.async=1;s.src="https://www.googletagmanager.com/gtag/js?id={GA_ID}";'
            f'document.head.appendChild(s);window.dataLayer=window.dataLayer||[];window.gtag=function(){{dataLayer.push(arguments);}};'
            f'window.CN_PT="{page_type(path)}";window.CN_APP={in_app_js()};'
            f'gtag("js",new Date());gtag("config","{GA_ID}",{{in_app:window.CN_APP}});}})();</script>')


def head(title, desc, path, extra=None):
    extra = social(title, desc, path) if extra is None else extra
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(title)}</title><meta name="description" content="{e(desc)}">
<link rel="canonical" href="{BASE}{path}">{extra}
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Overpass:wght@700;800&family=Public+Sans:wght@400;600&display=swap">
<link rel="stylesheet" href="/styles.css">
<link rel="icon" href="/favicon.ico" sizes="48x48"><link rel="icon" href="/favicon.svg" type="image/svg+xml"><link rel="apple-touch-icon" href="/apple-touch-icon.png">
<meta name="theme-color" content="#0f5c45">{analytics_tag(path)}</head>
<body><header class="site-header"><div class="wrap"><a class="wordmark" href="/" aria-label="Conditions Now, home">{WORDMARK}<span class="wordmark__a">Conditions</span><span class="wordmark__b">Now</span></a>
<nav><a href="/#passes">{HEADER_LINK}</a></nav></div></header>
<main class="wrap">"""


FOOT = """</main><footer class="site-footer"><div class="wrap">
<p>Camera images and official reports belong to the state transportation departments that publish them.
Conditions change fast: always check official closures and chain rules before you drive.</p>
<p><a href="/sources/">Data sources and disclaimers</a> · <a href="/privacy/">Privacy</a> · Questions or corrections: <a href="mailto:hello@conditionsnow.com">hello@conditionsnow.com</a></p>
</div></footer>
<script>/* keep "x hours ago" true while the page stays open (the page itself is rebuilt every ~15 min) */
(function(){function u(){var n=Date.now();document.querySelectorAll("[data-ago]").forEach(function(el){
var h=(n-Date.parse(el.getAttribute("data-ago")))/36e5;if(!(h>=0))return;
el.textContent=h<1?"under an hour ago":Math.floor(h)+" hour"+(Math.floor(h)===1?"":"s")+" ago";});
document.querySelectorAll("[data-img]").forEach(function(el){var m=Math.floor((n-Date.parse(el.getAttribute("data-img")))/6e4);
if(!(m>=0))return;el.textContent=m<60?m+" min old":Math.floor(m/60)+" h "+(m%60)+" min old";
var f=el.closest("figure");if(f&&m>30)f.classList.add("cam--old");});}
u();setInterval(u,6e4);
function o(){var d=location.hash&&document.getElementById(location.hash.slice(1));if(d&&d.tagName==="DETAILS")d.open=true;}
addEventListener("hashchange",o);o();
document.addEventListener("click",function(ev){var a=ev.target.closest&&ev.target.closest('a[href^="#"]');if(a)setTimeout(o,0);});})();</script>
<script>/* D44 section tracker: seconds each part of the page is at least half on screen (at most 600 s per section per page view; time stops 60 s after the last scroll, touch, key or pointer move), sent when the page is hidden, with a time bucket; one page_time per page view (visible, active seconds); taps on a camera picture (camera_open), on its "Newest image from" link (camera_source) and on any outbound link. Totals only. */
(function(){if(!window.gtag||!("IntersectionObserver" in window))return;
var S=[["status",".verdict,.statusline"],["our_reading",".camread"],["summit_camera","figure.cam--lead,.daylight"],["cameras",".cams"],["last_hours",".strip"],["camera_strip",".camstrip"],["weather_now",".weather-now"],
["forecast_alerts",".outlook:not(.outlook--now)"],["history",".history"],["board",".board"]];
var acc={},on={},sent={},els=[],CAP=600,IDLE=6e4,last=Date.now(),pt=0,ptSent=0,vis=new Map();
function B(s){return s<2?"0-2":s<5?"2-5":s<10?"5-10":s<20?"10-20":s<40?"20-40":s<90?"40-90":s<180?"90-180":s<600?"180-600":"600+";}
function key(el){for(var i=0;i<S.length;i++)if(el.matches(S[i][1]))return S[i][0];return null;}
S.forEach(function(s){document.querySelectorAll(s[1]).forEach(function(el){if(!el.parentElement.closest(s[1]))els.push(el);});});
function idle(now){return now-last>IDLE;}
function stop(k,now){if(on[k]){var end=Math.min(now,last+IDLE);if(end>on[k].t)acc[k]=(acc[k]||0)+(end-on[k].t);delete on[k];}}
function sync(){var now=Date.now(),want={};if(document.visibilityState==="visible"&&!idle(now)){want._page=1;vis.forEach(function(v,el){if(v){var k=key(el);if(k)want[k]=1;}});}
Object.keys(on).forEach(function(k){if(!want[k])stop(k,now);});Object.keys(want).forEach(function(k){if(!on[k])on[k]={t:now};});}
var io=new IntersectionObserver(function(es){es.forEach(function(en){var h=innerHeight||1;
vis.set(en.target,en.isIntersecting&&(en.intersectionRatio>=.5||en.intersectionRect.height>=h*.5));});sync();},{threshold:[0,.25,.5,.75,1]});
els.forEach(function(el){io.observe(el);});sync();
["scroll","wheel","touchstart","keydown","pointerdown","pointermove"].forEach(function(t){addEventListener(t,function(){var w=idle(Date.now());last=Date.now();if(w)sync();},{passive:true,capture:true});});
setInterval(function(){if(idle(Date.now()))sync();},1e4);
function flush(){var now=Date.now();Object.keys(on).forEach(function(k){stop(k,now);});
Object.keys(acc).forEach(function(k){if(k==="_page")return;var s=Math.min(Math.round(acc[k]/1e3),CAP-(sent[k]||0));if(s>=2){sent[k]=(sent[k]||0)+s;gtag("event","section_time",{section:k,seconds:s,time_bucket:B(s),page_type:window.CN_PT,transport_type:"beacon"});}});
pt+=acc._page||0;acc={};if(!ptSent){ptSent=1;var s=Math.round(pt/1e3);gtag("event","page_time",{seconds:s,time_bucket:B(s),page_type:window.CN_PT,transport_type:"beacon"});}}
document.addEventListener("visibilitychange",function(){if(document.visibilityState==="hidden")flush();else last=Date.now();sync();});
addEventListener("pagehide",flush);
var ld=0;addEventListener("load",function(){setTimeout(function(){ld=1;},0);});document.addEventListener("toggle",function(ev){var d=ev.target;if(ld&&d&&d.classList&&d.classList.contains("fold")&&d.open)gtag("event","fold_open",{fold:d.id||"other",page_type:window.CN_PT});},true);
document.addEventListener("click",function(ev){var t=ev.target;if(!t.closest)return;var host=null;
for(var el=t;el&&el!==document.body;el=el.parentElement){var k=key(el);if(k){host=k;break;}}
var a=t.closest("a[href]"),f=t.closest("figure.cam");
if(f&&a&&a.classList.contains("cam__live"))gtag("event","camera_source",{section:host||"other",link_domain:a.hostname,page_type:window.CN_PT,transport_type:"beacon"});
else if(f&&t.closest("img"))gtag("event","camera_open",{section:host||"other",page_type:window.CN_PT});if(a&&a.hostname&&a.hostname!==location.hostname)gtag("event","outbound_link",{section:host||"other",link_domain:a.hostname,page_type:window.CN_PT,transport_type:"beacon"});});
})();</script></body></html>
"""
if reports_page.ready(STATE_NAMES):  # Q47: the footer names Reports only while the section is on and its report renders
    FOOT = FOOT.replace('<a href="/privacy/">Privacy</a>', '<a href="/reports/">Reports</a> · <a href="/privacy/">Privacy</a>', 1)


CHAIN_KEYS = {"", "Chains and tires", "Restrictions", "Special conditions", "Eastbound", "Westbound",
              "Northbound", "Southbound", "Both directions"}


def same_dirs(items):
    """[(direction, text)] -> one quoted line; directions collapse when the wording is the same."""
    texts = list(dict.fromkeys(t.strip().rstrip(".") for _, t in items if t))
    if len(texts) == 1:
        dirs = [d for d, _ in items if d and d not in ("Chains and tires", "Special conditions", "Restrictions")]
        suffix = " (both directions)" if len(dirs) == 2 else ""
        return f"\u201c{texts[0]}\u201d{suffix}"
    return "; ".join(f"{d}: \u201c{t.strip().rstrip('.')}\u201d" for d, t in items if t)


TIRES = r"traction tires?"
# UDOT's "Traction devices required for vehicles" and Caltrans's "chains or traction devices": devices are chains, cables, socks or
# studs (config/chain-rules.json), not tires. Read as tires until 2026-12-31, the Cottonwood Canyons said "traction tires required".
DEVICES = r"traction devices?"
# Caltrans chain-control levels in plain words (config/chain-rules.json, from Caltrans's own chain control page)
CC_ANSWERS = {"R-1 MODIFIED": "Required for some vehicles", "R-1": "Required, except cars with snow tires", "R-2": "Required, except all-wheel drive with snow tires", "R-3": "Required"}


def before_except(c):
    """A rule's words before its exemptions: Caltrans R-1's 'except passenger vehicles and light-duty trucks ...' names no class the rule
    is for (it read as 'Required for some vehicles' without 'all vehicles'), while 'Chains required on light trucks' does."""
    return re.split(r"\b(?:except|excluding)\b", c, maxsplit=1, flags=re.I)[0]


def chain_answer(texts):
    """The agency's chain or traction-tire wording as one plain answer, the strictest rule first; None when it has none.

    Until 2026-12-17 every advice was "Advised" and every partial rule "Required for some vehicles": White Pass ("Traction Tires
    Required, Chains required on Vehicles over 10,000 ...") read as if cars had no rule, Stevens ("Traction Tires Advised") as
    "chains advised", and Oregon's "Carry Chains or Traction Tires" (ODOT: "You must have chains or traction tires in or on
    your vehicle") as advice. Read clause by clause: "Oversize Vehicles Prohibited" next to a chain rule does not limit it.
    """
    f, wheel, tread = set(), "all-wheel", ""
    clauses = [c for t in texts for c in re.split(r"[.;]|,(?!\d)(?!\s*(?:except|excluding|unless|on|for|or|and|if)\b)", t)]
    for c in clauses:
        if re.search(r"\bno chain|\bno traction (?:(?:tires?|devices?)(?: are)? required|restrictions?)|\bnot (?:currently )?required|no longer required", c, re.I):
            continue
        if re.search(rf"{TIRES}[^.;]{{0,60}}(?<!not )\b(?:allowed|permitted|acceptable)", c, re.I):
            f.add("tires_do")
        elif re.search(rf"\bchains? or {TIRES}[^.;]{{0,60}}\brequired", c, re.I):
            f.add("either")
        elif re.search(r"\bchains? or snow tires?[^.;]{0,60}\brequired", c, re.I):
            # Caltrans's highway text says R-1 so: "Chains or snow tires are required from ..." (Fredonyer 2026-12-28); a vehicle class limits it
            some = re.search(r"towing|trailer|10,000|gvw|gross vehicle|commercial|truck|semi|vehicles over|single drive", before_except(c), re.I)
            f.add("some" if some and not re.search(r"\ball vehicles\b(?! (?:over|rated|towing|weighing|with))", c, re.I) else "not_cars")
        elif re.search(r"\bchains?\b[^.;]{0,60}\brequired|chain controls? (?:are )?in effect", c, re.I):
            every = re.search(r"\ball vehicles\b(?! (?:over|rated|towing|weighing|with))", c, re.I)
            if re.search(r"towing|10,000|gvw|gross vehicle|commercial|truck|semi|vehicles over|single drive", before_except(c), re.I) and not every:
                f.add("some")
            elif m := re.search(r"(?:except|excluding)[^.;]*?\b(?:(all|four|4)[- ]?wheel|awd|4wd)", c, re.I):
                f.add("not_awd")
                exc = c[m.start():]
                # Caltrans R-2 names both ("four wheel / all wheel drive"): say all-wheel, as CC_ANSWERS["R-2"] does on its code
                both = re.search(r"\ball[- ]?wheel|\bawd\b", exc, re.I) and re.search(r"\b(?:four|4)[- ]?wheel|\b4wd\b", exc, re.I)
                wheel = "all-wheel" if both else "four-wheel" if (m[1] or m[0][-3:]).lower() in ("four", "4", "4wd") else "all-wheel"
                # the exception holds only on those tires (Caltrans R-2 'with snow-tread tires on all four wheels', 2026-12-31 P3)
                # only tires on those same vehicles: "all wheel drive and vehicles with snow tires" is two exemptions, not one
                on = r"(?:wheel[- ]?drive|awd|4wd)(?: vehicles)? (?:equipped )?with (?:snow(?:[- ]tread)?|(traction)) tires?"
                tread = ((" with traction tires" if t[1] else " with snow tires") if (t := re.search(on, exc, re.I)) else tread)
            elif re.search(r"(?:except|excluding)[^.;]*?\b(?:passenger (?:vehicles|cars)|cars)\b[^.;]*?\bsnow tires?", c, re.I):
                f.add("not_cars")  # Caltrans R-1: 'except passenger vehicles and light-duty trucks under 6,000 pounds ... with snow tires'
            else:
                f.add("all")
        elif re.search(rf"{TIRES}[^.;]{{0,60}}\brequired", c, re.I):
            f.add("tires")
        elif re.search(rf"{DEVICES}[^.;]{{0,60}}\brequired", c, re.I):  # 'for vehicles over 10,000 lbs' limits it, as for chains
            some = re.search(r"towing|trailer|10,000|gvw|gross vehicle|commercial|(?<!light )truck|semi|vehicles over", c, re.I)
            f.add("devices_some" if some and not re.search(r"\ball vehicles\b(?! (?:over|rated|towing|weighing|with))", c, re.I) else "devices")
        elif re.search(r"\bcarry chains", c, re.I):
            f.add("carry")
        elif re.search(rf"{TIRES}[^.;]*(?:advised|recommended)|traction advisory", c, re.I):
            f.add("tires_adv")
        elif re.search(r"advised|recommended", c, re.I) and re.search(r"chain|tire|traction device", c, re.I):
            f.add("adv")
    if "all" in f and "tires_do" not in f:
        return "Required"
    if "not_awd" in f:
        return f"Required, except {wheel} drive{tread}"
    if "not_cars" in f:
        return CC_ANSWERS["R-1"]
    if f & {"either", "tires_do"}:
        return "Chains or traction tires required"
    if "tires" in f:
        return "Traction tires required" + ("; chains for some vehicles" if "some" in f else "")
    if "devices" in f:
        return "Traction devices required" + ("; chains for some vehicles" if "some" in f else "")
    if "devices_some" in f:  # UDOT can name two vehicle classes: keep both rules (2026-12-31 P3: the devices part was dropped)
        return "Traction devices required for some vehicles" + ("; chains for some vehicles" if "some" in f else "")
    rest = ("Carry chains or traction tires" if "carry" in f else "Traction tires advised" if "tires_adv" in f else
            "Advised" if "adv" in f else None)
    if "some" in f:
        return "Required for some vehicles" + (f"; {rest[0].lower() + rest[1:]}" if rest and rest != "Advised" else "")
    return rest


ONE_WAY = re.compile(r", (?:(?:east|west|north|south)bound(?: and )?)+ only$")  # answers(): a UDOT rule in some directions only


def chain_key(a):
    """The coarse answer the status history has always stored as "ch" (read_cams.py CHAIN_RULES and the archive read it)."""
    a = ONE_WAY.sub("", a) if a else a
    if a and "some vehicles" in a:
        return "Required for some vehicles"
    if a and (a.startswith(("Required", "Traction devices required")) or a == "Chains or traction tires required"):
        return "Required"
    return "Advised" if a in ("Carry chains or traction tires", "Traction tires advised") else a


CHAIN_LED_KEYS = ("Required", "Required for some vehicles", "Traction tires required")


def chain_head(a):
    """A chain answer as a headline: 'Chains or traction tires required', 'Chains required, except ...'."""
    w = chain_words(a)
    return w[:1].upper() + w[1:]


def chain_led(st, level, ans, state):
    """The headline of a snow-coloured report whose colour comes only from its chain rule: the rule ('Chains or traction tires
    required'), never 'Snow or ice on the road' over a surface the report calls bare or wet ('None reported') or does not give
    ('Not reported'): Willamette Pass 2027-01-01 11:03 PST headed 'Snow or ice on the road' while ODOT's surface was 'No Report'
    and the answer below said 'Not reported'. None when the report has a label, names snow or ice, or is Caltrans's (its labels
    are the chain controls)."""
    if (level != "snowice" or not st or st.get("label") or state == "CA"
            or ans.get("Snow on the road?") not in ("None reported", "Not reported")
            or chain_key(ans.get("Chains?")) not in CHAIN_LED_KEYS):
        return None
    return chain_head(ans["Chains?"])


def chain_words(a):
    """The chain answer inside a sentence: 'Required, except ...' -> 'chains required, except ...'."""
    low = a[:1].lower() + a[1:]
    return low if re.search(r"^(?:carry|traction|chains)", low) else f"chains {low}"


def rule_kind(text):
    """An agency's chain rule as a short line for a road page's counts and headline. ODOT's strictest rule is three sentences
    ("Chains Required. Traction tires allowed in place of chains on vehicles under 10,000 GVW ..."): put in lower case it read
    '1 of 3 reports: chains required. traction tires allowed ... 10,000 gvw' (US 26, 2026-12-19). The section list quotes it."""
    a = chain_answer([text])
    w = chain_words(a) if a else text.strip().rstrip(".").lower()
    return w[:1].upper() + w[1:]


def list_time(lcs):
    """'updated 10:13 PM PST': the time Caltrans put on its lane closure list."""
    return f'updated {hm(lcs["t"], TZ, True)}'


def closure_line(x, lcs, what=True):
    """'closed eastbound, Colfax to Dutch Flat (26 to 41 mi west of the summit), until 6 AM Sat; emergency work', as plain text."""
    say, work = closures.words(x)
    return ", ".join(t for t in (say[:1].lower() + say[1:] if what else "", closures.where(x, lcs["ref"], lcs["sides"], lcs["anchor"]),
                                 closures.until(x, REPORTS.fetched, TZ)) if t) + f"; {work}"


CLOSURES_MAX = 4


UNDATED_HEAD = "Caltrans lists a closure, start time unclear"  # ca_roads.undated(): never a bare 'no' beside it


def undated_here(hw):
    """Closures on this page's own stretch whose start stamp we cannot place (ca_roads.undated(), 'at 1530 hrs on 1/127')."""
    return [x for x in (hw or {}).get("undated") or [] if x in hw["said"]]


def hw_none(st, listed=True):
    """After 'the lane closure list has none': what Caltrans's highway text adds, or the QuickMap advice when it did not load.
    listed=False: the lane list itself did not load, so the highway text speaks alone (no 'either')."""
    hw = (st or {}).get("hw")
    either = " either" if listed else ""
    if not hw:
        return "A sudden storm or crash closure may not be on it: check QuickMap."
    if here := undated_here(hw):  # on this stretch, before one elsewhere or later (reviewer P3)
        return (f"Caltrans\u2019s highway report, {hw_time(hw)}, lists a closure here with a start time we can\u2019t read, so it may be "
                f"in effect now: {hw_said(here[0], 160)}. Check QuickMap right before you drive.")
    if hw["elsewhere"]:  # our place names could miss a closure: never say "none" while one stands on this highway
        return (f"Caltrans\u2019s highway report, {hw_time(hw)}, lists a closure elsewhere on {hw.get('route') or hw['hwy']}: {hw_said(hw['elsewhere'][0], 160)}. "
                "Check QuickMap right before you drive.")
    if hw.get("later"):  # stamped after Caltrans's own time: not "closed now", never "none" either
        return (f"Caltrans\u2019s highway report, {hw_time(hw)}, lists a closure on {hw.get('route') or hw['hwy']} that starts later: "
                f"{hw_said(hw['later'][0], 160)}. Check QuickMap right before you drive.")
    if hw.get("undated"):  # a start stamp we cannot place ('at 1530 hrs on 1/127'), off this stretch: never "none" either
        return (f"Caltrans\u2019s highway report, {hw_time(hw)}, lists a closure elsewhere on {hw.get('route') or hw['hwy']} with a start "
                f"time we can\u2019t read: {hw_said(hw['undated'][0], 160)}. Check QuickMap right before you drive.")
    if any(x in hw.get("some", ()) for x in hw["said"][:HW_MAX]):  # quoted in highway_html() below  # 'Is closed eastbound to all tractor-semitrailer combinations ...' (I-80, 2026-12-31)
        return (f"Caltrans\u2019s highway report, {hw_time(hw)}, names no closure to all traffic near this pass{either}, only to some vehicles "
                "(its words below). Check QuickMap right before you drive.")
    return f"Caltrans\u2019s highway report, {hw_time(hw)}, names no closure near this pass{either}. Check QuickMap right before you drive."


def closures_html(st):
    """Answers rows: what Caltrans has closed on this road right now besides a full closure (that is the "open?" answer), and the
    full closures it has planned for the next days. Nothing when the list did not load (the "open?" answer says so)."""
    lcs = (st or {}).get("lcs")
    if not lcs:
        return ""
    now = [x for x in lcs["now"] if x["rank"] or not lcs_shut(st)]  # a full closure miles away under the highway text's closure: listed here
    li = [f"<li><strong>{e(closures.words(x)[0])}</strong>, {e(closure_line(x, lcs, False))}</li>" for x in now[:CLOSURES_MAX]]
    if len(now) > CLOSURES_MAX:
        li.append(f'<li>{len(now) - CLOSURES_MAX} more on <a href="{DOT_NAMES["CA"][1]}">QuickMap</a></li>')
    body = f'<ul class="answers__list">{"".join(li)}</ul>' if li else (
        f'<strong>No lanes closed</strong> <span class="verdict__quote">On the same list, for the same stretch of {e(lcs["road"].split(" between ")[0])}.</span>' if lcs["ok"] and len(now) == len(lcs["now"]) else "")
    out = f"<dt>Roadwork now</dt><dd>{body}</dd>" if body else ""
    if lcs["planned"]:
        rows = "".join(f'<li><strong>{e(closures.words(x)[0])}</strong> from {e(hm(x["start"], TZ))}{"" if x["start"] > REPORTS.fetched else " (not marked as started)"}, '
                       f'{e(closure_line(x, lcs, False))}</li>' for x in lcs["planned"][:CLOSURES_MAX])
        out += f'<dt>Full closures planned</dt><dd><ul class="answers__list">{rows}</ul></dd>'
    return out


def hw_said(x, n=200):
    """One statement of Caltrans's highway text, quoted, with the direction Caltrans put it under."""
    t = x["said"] if len(x["said"]) <= n else x["said"][:n].rsplit(" ", 1)[0] + "\u2026"
    return (f'{x["way"][:1].upper()}{x["way"][1:]}: ' if x["way"] and not re.search(r"\b" + x["way"], t, re.I) else "") + f"\u201c{t}\u201d"


def hw_time(hw):
    return f'as of {hm(hw["t"], TZ)}'


def hw_chain_rule(st, route):
    """Caltrans's checkpoints near the pass say none while its highway text (st["hw"]) has a chain rule for every vehicle on the
    pass's stretch (Fredonyer, 2026-12-28 6:02 AM: "Chains or snow tires are required from 5.1 mi west of Susanville to 3 mi west of
    the Jct of US 395"; the page said "No chain controls now" and "Do I need chains? None reported"). The text names no checkpoint, so
    never "at the pass": st["hw_chains"], "Chains on part of SR 36" in the colour of a chain notice. A checkpoint's own rule, a hold,
    an escort or a closure keeps its label. True when it applies."""
    hw = (st or {}).get("hw")
    if not hw or not hw.get("chains") or st.get("cc_top") or st.get("cc_stops") or st.get("level") == "closed":
        return False
    st["hw_chains"] = hw["chains"]
    if st.get("level") in ("clear", "unknown", None) or (st.get("cc_watch") and not st.get("chain_points")):
        st.update(level="caution", label=f"Chains on part of {route}")  # a checkpoint's "watch for snow" stays in "Snow on the road?"
    return True


HW_MAX = 5


def highway_html(st):
    """Answers row: what Caltrans's highway text (ca_roads.py) says for this pass's stretch, word for word, with its time."""
    hw = (st or {}).get("hw")
    if not hw or not hw["said"]:
        return ""
    li = "".join(f"<li>{e(hw_said(x))}</li>" for x in hw["said"][:HW_MAX])
    more = (f'<li>{len(hw["said"]) - HW_MAX} more on <a href="https://roads.dot.ca.gov/roadscell.php?roadnumber={ca_roads.nums([hw["hwy"]])}">'
            f'Caltrans\u2019s page</a></li>') if len(hw["said"]) > HW_MAX else ""
    return (f'<dt>Caltrans highway report</dt><dd><ul class="answers__list">{li}{more}</ul>'
            f'<span class="verdict__quote">As of {e(hm(hw["t"], TZ))}, for {e(hw.get("route") or hw["hwy"])} near this pass; Caltrans\u2019s own words.</span></dd>')


ROAD_CLOSURES_MAX = 6


def road_closure_li(c, x, lead, start=""):
    """'<strong>US 50: one-way traffic ...</strong>, Bridal Veil Falls Rd to Alder Creek Rd, near Riverton, until 6 AM Sat; drainage work'."""
    many = len({s["route"] for s in c["lcs"]}) > 1
    lead = lead.replace(": ", ", ")  # "One-way traffic: drivers take turns" after "US 50: "
    names = x["gate"] or closures.where(x, None, None, None)
    spot = "" if x["gate"] else x["near"] if x["near"].removeprefix("near ").lower() not in names.lower() else ""
    if not x["gate"] and spot and not spot.startswith("near") and {n.lower() for n in names.split(" to ")} & {n.lower() for n in spot.split(" to ")}:
        names = ""  # near() named the ends with one of Caltrans's own names: 'Gorge Road to Bridgeport', not 'Gorge Road to Route 182, between ...'
    if names and spot and not spot.startswith("near"):
        spot = f"between {spot.replace(' to ', ' and ', 1)}"
    if closures.winter(x):
        tail = f"{closures.until(x, REPORTS.fetched, TZ)}" if x["end"] else "no reopening date given"
        lead, work = x["road"] if many else "", ""
    else:
        tail, work = closures.until(x, REPORTS.fetched, TZ), f"; {closures.words(x)[1]}"
        lead = f'{x["road"]}: {lead[:1].lower() + lead[1:]}' if many else lead
    rest = ", ".join(t for t in (names, spot, tail) if t) + work
    return f"<li>{f'<strong>{e(lead)}</strong>{start}, ' if lead else ''}{e(rest)}</li>"


def hw_road_said(x, n=200):
    """'I-80 eastbound: “Is closed from Colfax ...”': one statement of Caltrans's highway text on a road page, with its highway."""
    t = x["said"] if len(x["said"]) <= n else x["said"][:n].rsplit(" ", 1)[0] + "\u2026"
    way = x["way"] if x["way"] and not re.search(r"\b" + x["way"], t, re.I) else ""
    return f'{ca_roads.route(x["hwy"])}{" " + way if way else ""}: \u201c{t}\u201d'


def hw_road_none(hw, more, either=True):
    """After a California road page's lane-closure answer: what Caltrans's highway text adds (OWNER D41), or the QuickMap advice
    when it did not load. HTML (the QuickMap link); starts with a space."""
    if not hw:
        return f" A sudden storm or crash closure may not be on it: check {more}."
    when = f"Caltrans\u2019s highway report, {hw_time(hw)}"
    if here := undated_here(hw):  # on these roads, before one elsewhere or later (reviewer P3)
        return (f" {e(when)}, lists a closure with a start time we can\u2019t read, so it may be in effect now: "
                f"{e(hw_road_said(here[0], 160))}. Check {more} right before you drive.")
    if hw["elsewhere"]:  # our place names could miss a closure: never say "none" while one stands on these highways
        x = hw["elsewhere"][0]
        return f" {e(when)}, lists a closure elsewhere: {e(hw_road_said(x, 160))}. Check {more} right before you drive."
    if hw.get("later"):  # stamped after Caltrans's own time: not "closed now", never "none" either
        return f" {e(when)}, lists a closure that starts later: {e(hw_road_said(hw['later'][0], 160))}. Check {more} right before you drive."
    if hw.get("undated"):  # a start stamp we cannot place ('at 1530 hrs on 1/127'), off these roads: never "none" either
        return (f" {e(when)}, lists a closure elsewhere with a start time we can\u2019t read: {e(hw_road_said(hw['undated'][0], 160))}. "
                f"Check {more} right before you drive.")
    besides = f" besides the winter closure{'s' if len(hw['winter']) > 1 else ''}" if hw["winter"] else ""
    full = " full" if hw.get("some") else ""  # closed to some vehicles only: listed under 'Closed to some vehicles'
    none = f"names no{full} closure either" if either and full else "names none either" if either else f"names no{full} closure on the roads this page covers"
    return f" {e(when)}, {none}{besides}. Check {more} right before you drive."


def road_closures_html(c, found, cc_shut, hw=None):
    """A California road page's answers from Caltrans's lane closure list: full closures, winter gates, lanes closed now, full
    closures planned; and a closure Caltrans's highway text names (hw: ca_roads.on_road(), storm closures are written there first).
    cc_shut: a chain-control checkpoint on the page says ROAD CLOSED. Returns (for right under the headline, for below the chain
    controls): a running full closure is the first thing to read, roadwork is not."""
    more = f'<a href="{DOT_NAMES["CA"][1]}">QuickMap</a>'

    def ul(rows, most):
        left = f"<li>{len(rows) - most} more on {more}</li>" if len(rows) > most else ""
        return f'<ul class="answers__list">{"".join(rows[:most])}{left}</ul>'
    hw_shut = [f"<li>{e(hw_road_said(x))}</li>" for x in (hw or {}).get("shut") or []]
    hw_when = f"Caltrans\u2019s highway report, {hw_time(hw)}; Caltrans\u2019s own words." if hw else ""
    # a closure whose start stamp we cannot place (US 395 2027-01-01, 'at 1530 hrs on 1/127'): quoted beside a full closure, never dropped
    hw_undated = [f"<li>{e(hw_road_said(x))}</li>" for x in undated_here(hw)]  # this page's stretch
    undated_note = (f" We can\u2019t read when {'this closure' if len(hw_undated) == 1 else 'these closures'} started; "
                    f"{'it' if len(hw_undated) == 1 else 'they'} may be in effect now.") if hw_undated else ""
    # closed to some vehicles only (trucks towing doubles at Mogul, I-80 2026-12-27): the road is open to the rest, never 'closed'
    hw_some = [f"<li>{e(hw_road_said(x))}</li>" for x in (hw or {}).get("some") or []]

    def some_row(shut_too):
        """'Closed to some vehicles'. Under a full closure the old tail 'Caltrans names no closure to other traffic in these
        statements' read as if the road were open to cars (Lake Tahoe and I-80 CA, 2026-12-31: I-80 closed Colfax to the Nevada line
        above, the trucks-only I-80 statement here): then it points to the full closures (or closed checkpoints) above instead."""
        if not hw_some:
            return ""
        tail = ("Full closures are listed above; these statements are about those vehicles only." if shut_too == "full"
                else "Closed checkpoints are listed above; these statements are about those vehicles only." if shut_too == "checkpoints"
                else "Caltrans names no closure to other traffic in these statements.")
        return f'<dt>Closed to some vehicles</dt><dd>{ul(hw_some, HOT_MAX)}<span class="verdict__quote">{e(hw_when)} {e(tail)}</span></dd>'
    if not found:
        if hw_shut:
            return (f'<dl class="answers"><dt>Road closed?</dt><dd><strong>Yes</strong>{ul(hw_shut, HOT_MAX)}<span class="verdict__quote">'
                    f'{e(hw_when)} Caltrans\u2019s lane closure list did not load at this check.</span></dd>{some_row("full")}</dl>'), ""
        some_dt = some_row("checkpoints" if cc_shut else "")
        answer = ("Yes, see the closed checkpoints above" if cc_shut else UNDATED_HEAD if hw_undated
                  else "No closure listed" if hw else "Not reported")
        tail = hw_road_none(hw, more, either=False) if hw else f" Check {more}."
        return "", (f'<dl class="answers"><dt>Road closed?</dt><dd><strong>{answer}</strong> '
                    f'<span class="verdict__quote">Caltrans\u2019s lane closure list did not load at this check.{tail}</span></dd>{some_dt}</dl>')
    when = f"Caltrans\u2019s lane closure list, {list_time(found)}"
    full = [x for x in found["now"] if x["rank"] == 0 and not closures.winter(x)]
    gates = [x for x in found["now"] if closures.winter(x)]
    work = [x for x in found["now"] if x["rank"]]
    part = "" if found["ok"] else " Part of the list did not load at this check."
    sudden = hw_road_none(hw, more)
    extra = ""
    if full:
        body = f'<strong>Yes</strong>{ul([road_closure_li(c, x, closures.words(x)[0]) for x in full], HOT_MAX)}<span class="verdict__quote">{e(when)}.{part}</span>'
        if hw_shut or hw_undated:  # both lists name a closure: Caltrans's own words from each
            extra = f'<dt>Caltrans highway report</dt><dd>{ul(hw_shut + hw_undated, HOT_MAX)}<span class="verdict__quote">{e(hw_when)}{e(undated_note)}</span></dd>'
    elif hw_shut:
        body = (f'<strong>Yes</strong>{ul(hw_shut + hw_undated, HOT_MAX)}<span class="verdict__quote">{e(hw_when)}{e(undated_note)} {e(when)}, '
                f'has no {"other " if gates else ""}full closure on the roads this page covers.{part}</span>')
    elif cc_shut:  # before the winter gates: SR 89 read 'Only for the winter' (Monitor Pass) under 'Closed at Emerald Bay' (2026-12-28)
        besides = f" besides the winter closure{'s' if len(gates) > 1 else ''} below" if gates else ""
        body = (f'<strong>Yes, see the closed checkpoints above</strong> <span class="verdict__quote">Caltrans\u2019s chain-control checkpoints '
                f'say so, but its lane closure list, {e(list_time(found))}, has no full closure on the roads this page covers{besides}'
                f'{"" if found["ok"] else " in the part that loaded"}.{part}{sudden}</span>')
    elif gates:
        body = (f'<strong>{"Only for the winter" if found["ok"] else "For the winter"}</strong>{ul([road_closure_li(c, x, "") for x in gates], HOT_MAX)}'
                f'<span class="verdict__quote">{e(when)}{", has no other full closure on the roads this page covers" if found["ok"] else ""}.{part}{sudden}</span>')
    elif found["ok"]:
        head = UNDATED_HEAD if hw_undated else "No full closure listed"  # never a bare 'no' beside it
        body = f'<strong>{head}</strong> <span class="verdict__quote">{e(when)}, has none on the roads this page covers.{sudden}</span>'
    else:
        body = f'<strong>Not reported</strong> <span class="verdict__quote">Part of Caltrans\u2019s lane closure list did not load at this check. Check {more}.</span>'
    first, out = "", f"<dt>Road closed?</dt><dd>{body}</dd>{extra}"
    if full or hw_shut:
        first, out = f'<dl class="answers">{out}</dl>', ""
    out += some_row("full" if full or hw_shut else "checkpoints" if cc_shut else "")
    if (full or hw_shut or cc_shut) and gates:
        out += f"<dt>Closed for the winter</dt><dd>{ul([road_closure_li(c, x, '') for x in gates], HOT_MAX)}</dd>"
    if work:
        out += f"<dt>Roadwork now</dt><dd>{ul([road_closure_li(c, x, closures.words(x)[0]) for x in work], ROAD_CLOSURES_MAX)}</dd>"
    elif found["ok"]:
        out += '<dt>Roadwork now</dt><dd><strong>No lanes closed</strong> <span class="verdict__quote">On the same list, for the same roads.</span></dd>'
    if found["planned"]:
        rows = [road_closure_li(c, x, closures.words(x)[0], f' from {e(hm(x["start"], TZ))}' + ("" if x["start"] > REPORTS.fetched else " (not marked as started)"))
                for x in found["planned"]]
        out += f"<dt>Full closures planned</dt><dd>{ul(rows, CLOSURES_MAX)}</dd>"
    return first, f'<dl class="answers">{out}</dl>' if out else ""


def pass_closures(p, lists, now):
    """closures.on_pass() for one pass, with the words its page needs. None when Caltrans's list did not load or is old."""
    lcs = closures.on_pass(p, lists, now, km) if p.get("lcs") else None
    if not lcs:
        return None
    web, spec = p.get("webcam") or {}, p["lcs"]
    return dict(lcs, ref=p["cams"][web.get("lead", 0)].get("mp"), sides=tuple(web.get("sides", ("west", "east"))),
                anchor=web.get("anchor") or "the summit", road=f'{p["route"]} between {spec["from"]} and {spec["to"]}',
                route=p["route"], name=p["name"].split(" (")[0])  # closures.label(): 'US 395 closed 11 to 37 mi south of Deadman Summit'


def wsdot_road_alerts(run_dir, p, points):
    """wa_alerts.on_pass() for one Washington pass, with the time of the list. None when WSDOT's alert list did not load."""
    if not p.get("wsdot_road") or load_run_json(run_dir, "wsdot_road_alerts.json") is None:
        return None
    late = feed_late(["wsdot_road_alerts.json"])
    ref = p["cams"][(p.get("webcam") or {}).get("lead", 0)].get("mp")
    return dict(wa_alerts.on_pass(p, wsdot_alert_rows(run_dir, p), points.get(p["route"]), km, ref), t=late["t"] if late else REPORTS.fetched)


def odot_road_incidents(run_dir, p):
    """or_incidents.on_pass() for one Oregon pass, with the time of the list. None when ODOT's incident list did not load."""
    data = load_run_json(run_dir, "odot_incidents.json") if p.get("odot_road") else None
    if data is None:
        return None
    late = feed_late(["odot_incidents.json"])
    return dict(or_incidents.on_pass(p, or_incidents.rows(data, REPORTS.fetched), REPORTS.fetched), t=late["t"] if late else REPORTS.fetched)


def idaho_road_events(run_dir, p, roads):
    """id_events.on_pass() for one Idaho pass, with the time of the list. None when Idaho 511's event list did not load."""
    data = load_run_json(run_dir, "idaho_events.json") if p.get("idaho_road") else None
    if data is None:
        return None
    late, tz = feed_late(["idaho_events.json"]), ZoneInfo(p.get("tz") or "America/Boise")
    found = id_events.on_pass(p, id_events.rows(data, REPORTS.fetched, tz), roads[p["slug"]], REPORTS.fetched, km, lambda a, b: norm_route(a) == norm_route(b))
    return dict(found, t=late["t"] if late else REPORTS.fetched, tz=tz)


def udot_road_events(run_dir, p, roads):
    """ut_events.on_pass() for one Utah pass, with the time of the list. None when UDOT's event list did not load."""
    data = load_run_json(run_dir, "udot_events.json") if p.get("udot_events") else None
    if data is None or p["slug"] not in roads:
        return None
    late, tz = feed_late(["udot_events.json"]), ZoneInfo(p.get("tz") or "America/Denver")
    found = ut_events.on_pass(p, data, REPORTS.fetched, roads[p["slug"]], km, tz)
    return dict(found, t=late["t"] if late else REPORTS.fetched, tz=tz)


def road_spot(c, ends, spots):
    """Where an alert is on a road page whose mileposts run through the state, from 1 or 2 ends (milepost or None, lat, lon): 'near Easton',
    'North Bend to Easton' (a long one), 'mileposts 34 to 106', 'at milepost 10', 'between Easton and Elk Heights', or ''."""
    mps = sorted(m for m, *_ in ends if m is not None)
    at = [(y, x) for _, y, x in ends if y and x]
    if len(mps) == 2 and mps[1] - mps[0] > wa_alerts.LONG_MI:
        words = closures.near({"at": at}, spots, km) if len(at) == 2 else ""
        return words if " to " in words else f"mileposts {mps[0]:.0f} to {mps[1]:.0f}"
    if words := closures.near({"at": at}, spots, km):
        return words
    if len(mps) == 2 and round(mps[0]) != round(mps[1]):  # a stretch, not its first milepost (ends rounded outward)
        return f"mileposts {math.floor(mps[0])} to {math.ceil(mps[1])}"
    if not at or (len(at) == 2 and km(*at[0], *at[1]) > closures.LONG_KM):
        return ""  # a long one with an end we can't place: the agency's sentence says where, never one end's milepost or neighbours
    if mps:
        return f"at milepost {mps[0]:.0f}"
    here = route_pos(c, {"lat": at[0][0], "lon": at[0][1]})
    back = [n for n, y, x in spots if route_pos(c, {"lat": y, "lon": x}) <= here]
    on = [n for n, y, x in spots if route_pos(c, {"lat": y, "lon": x}) > here]
    return f"between {back[-1]} and {on[0]}" if back and on else f"west of {on[0]}" if on else f"east of {back[-1]}" if back else ""


def wsdot_road_rows(run_dir, c):
    """wa_alerts.on_road() for a Washington road page, without WSDOT's road-condition reports (listed by section) and rest areas."""
    pts, spots, rows = WA_POINTS.get(c["route"]) or [], [tuple(x) for x in c["places"]], []
    for r in wsdot_alert_rows(run_dir, c):
        if r["cat"] in wa_alerts.SKIP_CATS or (r["cat"] in WSDOT_REPORT_CATS and not r["closed"]):
            continue
        here, way = wa_alerts.nearest_mp(pts, r["lat"], r["lon"], km), r["dir"].lower()
        mp = wa_alerts.span(r["msg"], here, c["route"])
        if mp and mp[0] != mp[1]:  # the sentence names a stretch: its ends, where we have WSDOT's points for them
            ends = [(m, *min(((abs(x[0] - m), x[1], x[2]) for x in pts if abs(x[0] - m) <= 1), default=(0, None, None))[1:]) for m in mp]
        else:
            ends = [(mp[0] if mp else None, r["lat"], r["lon"])]
        rows.append(dict(r, ends=ends, way=way if way in wa_alerts.WAYS else "", impact="",
                         planned=r["type"] in wa_alerts.PLANNED or r["cat"] in wa_alerts.PLANNED or (r["closed"] and wa_alerts.ramp_only(r["msg"]))))
    return wa_alerts.on_road(rows, REPORTS.fetched, lambda ends: road_spot(c, ends, spots))


def nd_road_rows(run_dir, c):
    """wa_alerts.on_road() for a North Dakota road page."""
    spots = [tuple(x) for x in c["places"]]
    return wa_alerts.on_road(nd_alert_rows(run_dir, c), REPORTS.fetched, lambda ends: road_spot(c, ends, spots))


def mn_road_rows(run_dir, c):
    """wa_alerts.on_road() for a Minnesota road page (mn_events.rows: MnDOT's closures and crashes); [] when the list did not load
    (road_feeds says so on the page). MnDOT names each event's place itself ("Exit 11 to Iowa State Line (Albert Lea)")."""
    data = load_run_json(run_dir, "mn_events.json")
    if not data:
        return []
    rows = mn_events.rows(data, c, REPORTS.fetched)
    places = {tuple(r["ends"]): r["where"] for r in rows}
    return wa_alerts.on_road(rows, REPORTS.fetched, lambda ends: places.get(tuple(ends), ""))


def odot_road_rows(run_dir, c):
    """or_incidents.on_road() for an Oregon road page; [] when ODOT's list did not load (road_feeds says so on the page)."""
    data = load_run_json(run_dir, "odot_incidents.json")
    return or_incidents.on_road(c, or_incidents.rows(data, REPORTS.fetched), REPORTS.fetched, lambda a, b: norm_route(a) == norm_route(b)) if data else []


def idaho_road_rows(run_dir, c):
    """id_events.on_road() for an Idaho road page; [] when Idaho 511's list did not load (road_feeds says so on the page)."""
    spots = road_points(c, PASS_BY_SLUG)
    return id_events.on_road(c, load_run_json(run_dir, "idaho_events.json"), REPORTS.fetched, km, lambda pts: closures.near({"at": pts}, spots, km),
                             lambda a, b: norm_route(a) == norm_route(b))


SHUT_MAX = 3  # closures of one road that a pass page quotes at the top and in its "open?" answer
ALERT_QUOTE = 260  # characters of one agency alert on a page; the rest is a link away


def alert_quote(r, size=ALERT_QUOTE):
    """The agency's sentence in quotes, cut at a word when it is long."""
    t = r["msg"].rstrip(". ")
    return f"\u201c{t}\u201d" if len(t) <= size else f"\u201c{t[:size].rsplit(' ', 1)[0].rstrip(',;:.')}\u2026\u201d"


def alert_time(up, tz):
    """'updated 5:51 AM PST', 'updated Sat 11:26 AM PST', 'updated Nov 20, 2026': when the agency last touched an alert. Also in a
    road page's verdict: until 2026-12-21 I-84's "Right now" quoted ODOT's high water of Saturday morning on Monday, undated."""
    return f"updated {up.astimezone(tz):%b %-d, %Y}" if REPORTS.fetched - up > timedelta(days=6) else f"updated {hm(up, tz, True)}"


def alert_meta(r, found, place=True):
    """'westbound, 6 mi west of the summit, updated 5:51 AM PST': what the agency's sentence may not say (ODOT: its delay estimate too)."""
    up, tz = r["updated"], found.get("tz", TZ)
    return ", ".join(t for t in (r["way"], wa_alerts.where(r, found) if place else "", r.get("impact", ""), alert_time(up, tz) if up else "") if t)


def said_quote(text, size=ALERT_QUOTE):
    """WSDOT's sentences in quotes, as many whole ones as fit."""
    out = ""
    for x in wa_alerts.SENTENCE.split(text):
        if out and len(out) + len(x) + 2 > size:
            break
        out += (". " if out else "") + x
    return alert_quote({"msg": out}, size)


def with_ends(opened, st):
    """The "open?" answer, and a closure where this road ends."""
    return (opened[0], ". ".join(t.rstrip(".") for t in (opened[1], *ends_of(st))) + ".") if ends_of(st) else opened


def ends_shut(run_dir, p, passes):
    """Closures on the road that this pass's road ends at (config odot_road "ends"): with US 26 closed on both sides of OR 35 on
    2026-12-21, and OR 35 its detour, Bennett Pass said only 'no closure on OR 35'."""
    out = []
    for x in p.get("odot_road", {}).get("ends") or []:
        found = odot_road_incidents(run_dir, next(q for q in passes if q["slug"] == x["pass"]))
        if at := wa_alerts.shut_places(found):
            out.append(f'{found["route"]}, where {p["route"]} ends in the {x["end"]}, is closed {at} (ODOT\u2019s alert list)')
    return out


def udot_closed(st):
    """("Closed eastbound" or "Closed", 'UDOT: eastbound \u201cClosed\u201d; westbound \u201cDry\u201d') for a closed Utah pass: UDOT's words in
    its quotes and our direction words outside them (reviewer P3 2026-12-25: the answer read 'UDOT: \u201cClosed (eastbound); Dry (westbound)\u201d').
    None for any other report."""
    uq = (st or {}).get("udot_q") or {}
    if not uq.get("road"):
        return None
    lb = st.get("label") or ""
    return lb if lb.startswith("Closed") else "Closed", f"UDOT: {uq['road']}"


def udot_one_way(st):
    """A Utah pass closed in some directions only ('Closed eastbound'): its board row keeps UDOT's words for the open way."""
    return bool((st or {}).get("udot_q")) and ((st or {}).get("label") or "").startswith("Closed ")


def alerts_open(found, level, road, state, why="", said=None, uq=None):
    """The "open?" answer of a Washington, Oregon, Idaho or Utah pass: the agency's alerts first (minutes old), then its report (often hours old).
    why: in words, that there is no report; then the list alone answers. uq: the Utah status dict; its closed answer comes from udot_closed() (our directions outside UDOT's quotes)."""
    dot, report = AGENCY[state], "pass report" if state == "WA" else "road report"
    if full := wa_alerts.shut(found):
        return wa_alerts.label(found), f"{dot} alert: " + ". Also: ".join(f"{alert_quote(r)} ({alert_meta(r, found)})" for r in full[:SHUT_MAX])
    if level == "closed":
        if said:  # the closure's own sentences; the road surface is the answer further down
            return (f'Closed {said["way"]}' if said["way"] else "Closed"), f'{dot}\u2019s pass report: {said_quote(said["shut"], 420)}'
        return udot_closed(uq) or ("Closed", f"{dot}: \u201c{road.rstrip('.')}\u201d" if road else f"{dot} reports a closure.")
    note, quiet = (said or {}).get("note"), (said or {}).get("quiet") or (said or {}).get("when") == "ahead"
    gives = " gives notice" if (said or {}).get("notice") else ""
    said = why or f"{dot}'s {report} doesn't mention a closure"
    if note and not any(r["closed"] for r in wa_alerts.maybe_shut(found)):
        here = "" if not found else f' Its alert list, checked {hm(found["t"], found.get("tz", TZ), True)}, has no closure now on {found["road"]}.' if not wa_alerts.maybe_shut(found) else ""
        return "No closure reported" if quiet else f"See {dot}\u2019s report", f"{dot}\u2019s {report}{gives}: {said_quote(note)}.{here}"
    if not found:
        return "No closure reported", f"{said}. Its list of crashes and closures did not load at this check."
    if some := wa_alerts.maybe_shut(found):
        return f"See {dot}\u2019s alert", f"{alert_quote(some[0])} ({alert_meta(some[0], found)}). {said}."
    kind = {"WA": "alert", "OR": "incident", "ID": "event", "UT": "event"}[state]
    listed, t = f"its {kind} list, checked {hm(found['t'], found.get('tz', TZ), True)},", found["road"]
    if why:
        return "No closure listed", f"{why}, but {listed} has no closure on {t}" + (" right now. One is listed for other hours or days, below." if any(r.get("later") and r["full"] for r in found["rows"]) else ".")
    if any(r.get("later") and r["full"] for r in found["rows"]):  # Idaho 511 gives the hours of a closure
        return "No closure reported", f"{said}, and {listed} has none on {t} right now. One is listed for other hours or days, below."
    return "No closure reported", (f"{said}, and {listed} has none on {t}." if state == "WA" else f"{said}, and {listed} has no closure on {t}.")


def alerts_html(st):
    """Answers row: the agency's other alerts on this road (crashes, incidents, work), nearest first. Nothing when it has none."""
    found = alerts_of(st)
    told = [] if not found else wa_alerts.shut(found)[:SHUT_MAX] or wa_alerts.maybe_shut(found)[:1]
    rest = [r for r in (found or {}).get("rows", []) if not any(r is t for t in told)]
    if not rest:
        return ""
    dot, link = DOT_NAMES[{"WSDOT": "WA", "ODOT": "OR", "Idaho 511": "ID", "UDOT": "UT"}[found["dot"]]]
    li = [f'<li><strong>{e(r["cat"] or "Alert")}</strong>, {e(alert_meta(r, found))}: {e(alert_quote(r))}</li>' for r in rest[:CLOSURES_MAX]]
    if len(rest) > CLOSURES_MAX:
        li.append(f'<li>{len(rest) - CLOSURES_MAX} more on <a href="{link}">{dot}</a></li>')
    return f'<dt>{"Other " if told else ""}{found["dot"]} alerts on this road</dt><dd><ul class="answers__list">{"".join(li)}</ul></dd>'


SIGNS = []  # signs.parse() of the Caltrans districts that hold traffic, set by build()


def sign_words(stretches, ways, tz=TZ):
    """(where and when, the words, one sign or more) of the Caltrans roadside signs that say why traffic is held (signs.why()), or None."""
    if not (got := signs.why(SIGNS, stretches or [], ways)):
        return None
    words, spots, put = got
    return f"{some_places(spots, 3)}, message of {hm(put, tz, True)}", words, "signs" if len(spots) > 1 else "sign"


def alerts_top(st):
    """The alerts a driver must see at the top of the page, a line each: every closure (up to 3), or a crash or incident near the summit.
    Until 2026-12-21 only the nearest closure: Government Camp said 'Closed, 4 to 17 mi east' while US 26 was closed on the Portland side too."""
    found = alerts_of(st)
    if st and st.get("sign"):  # California: why Caltrans holds traffic
        return [f"Caltrans {st['sign'][2]} at {st['sign'][0]}: \u201c{st['sign'][1]}\u201d"]
    if not found:
        return []
    maybe = [r for r in wa_alerts.maybe_shut(found) if not r.get("old")]
    near = [r for r in found["rows"] if not r["planned"] and not r.get("old") and not r.get("later") and r["off"] <= wa_alerts.SUMMIT_MI]
    hot = wa_alerts.shut(found) or maybe or near
    if near and hot[0]["off"] > wa_alerts.SUMMIT_MI:  # the status already names a closure far down the road: say the crash at the pass here
        hot = [r for r in maybe if r in near] or near
    tell = hot[:1]
    if len(full := wa_alerts.shut(found)) > 1:  # the status names one place at most
        tell = full[:SHUT_MAX] + (tell if tell[0] not in full else [])
    return [f"{found['dot']} alert, {alert_meta(r, found)}: {alert_quote(r)}" for r in tell]


SHUT_ONLY = re.compile(r"(?:(?:pass|road) )?closed\.?", re.I)  # what WSDOT writes where the chain rule stood when it closes a pass


def answers(st, level, state):
    """Plain answers to what drivers search for: open? chains? snow on the road?

    Built only from the official wording; anything the feed does not say is "Not reported", never a guess.
    Returns (rows, remaining_restrictions) where rows = [(question, answer, detail)].
    """
    dot = DOT_NAMES[state][0]
    if not st and state in NOT_CARRIED:
        return [("Open?", f"Check {dot}", "We don\u2019t carry its closures."),
                ("Chains?", f"Check {dot}", "We don\u2019t carry its chain law notices."),
                ("Snow on the road?", f"Check {dot}", "We don\u2019t carry its road report.")], []
    if not st:
        why = f"{AGENCY[state]}\u2019s report did not load." if isinstance(st, NotLoaded) else "No current official report."
        opened = (alerts_open(found, level, "", state, why.rstrip(".") if isinstance(st, NotLoaded) else f"{AGENCY[state]} has no current road report for this pass")
                  if (found := alerts_of(st)) else ("Unknown", why))
        opened = with_ends(opened, st)
        return [("Open?",) + opened,
                ("Chains?", "Unknown", why),
                ("Snow on the road?", "Unknown", "Check the camera images on this page.")], []
    chain_feed = state == "CA"  # Caltrans chain controls: says nothing about closures or the road surface
    restr = st.get("restrictions", [])
    chains = [(d, t) for d, t in restr if d in CHAIN_KEYS and (d != "Special conditions" or re.search(r"chain|traction", t, re.I))]
    other = [(d, t) for d, t in restr if (d, t) not in chains]

    road = (st.get("road") or "").strip()
    if (lcs := st.get("lcs")) and (shut := closures.label(lcs)) and lcs_shut(st):  # Caltrans's lane closure list (closures.py), before the chain codes
        opened = (shut, "Caltrans\u2019s lane closure list, " + list_time(lcs) + ": " + shut_words(st))
    elif "alerts" in st:
        opened = alerts_open(st["alerts"], level, road, state, said=st.get("said"), uq=st)
        opened = with_ends(opened, st)
        if gone := st.get("dropped"):
            opened = (opened[0], f'{opened[1]} {dropped_words(gone)}. Its newest report no longer has it and gives no reason.')
    elif stops := st.get("cc_stops"):  # a chain-control checkpoint where traffic is closed, held, escorted or metered
        kind, words, spots = stops[0]
        at = ", ".join(spots[:3]) + (f" and {len(spots) - 3} more checkpoints" if len(spots) > 4 else f", {spots[3]}" if len(spots) == 4 else "")
        opened = (kind, f"Caltrans, {at}: \u201c{words.rstrip('.')}\u201d"
                  + (f". Its {st['sign'][2]} at {st['sign'][0]}: \u201c{st['sign'][1]}\u201d" if st.get("sign") else ""))
    elif (hw := st.get("hw")) and hw["shut"]:  # Caltrans's highway text, where it writes storm closures (ca_roads.py)
        opened = (st.get("label") or "Closed", f"Caltrans\u2019s highway report, {hw_time(hw)}: " + ". ".join(hw_said(x) for x in hw["shut"][:2]))
    elif level == "closed":
        opened = udot_closed(st) or ("Closed", f"{dot}: \u201c{road.rstrip('.')}\u201d" if road else f"{dot} reports a closure.")
    elif chain_feed and lcs and lcs["ok"]:  # never "open": a sudden storm or crash closure may not be on the list
        opened = (UNDATED_HEAD if undated_here(st.get("hw")) else "No full closure listed", f"Caltrans\u2019s lane closure list, {list_time(lcs)}, has none on {lcs['road']}. " + hw_none(st))
    elif chain_feed:  # the lane list did not load: Caltrans's highway text still speaks (a closure it can't date, one elsewhere, none)
        hw0 = st.get("hw")
        opened = (UNDATED_HEAD if undated_here(hw0) else "Not reported", "Caltrans\u2019s lane closure list did not load at this check. "
                  + (hw_none(st, listed=False) if hw0 else "Check QuickMap."))
    elif state == "UT":  # a Utah pass without config udot_events: UDOT's road report only, not its event list (closures, crashes)
        opened = ("No closure in its report", f"{dot}'s road report doesn't mention a closure. We don't carry UDOT's closures and "
                  "crash list yet (canyon avalanche-control closures go there): check UDOT before you go.")
    else:
        opened = ("No closure reported", f"{dot}'s report doesn't mention a closure.")

    ctext = " ".join(t for _, t in chains) + (" " + road if chain_feed else "")
    none_said = re.search(r"no restrictions?|no chain controls?|\br-0\b|^none$", ctext.strip(), re.I)  # UDOT: Restriction "None"
    if chain_feed and st.get("hw_chains"):  # Caltrans's highway text, its checkpoints near the pass have none (Fredonyer, 12-28)
        ans = f"On part of {st['hw'].get('route') or ca_roads.route(st['hw']['hwy'])}"
    elif chain_feed and not st.get("chain_points"):
        ans = "None reported" if level != "unknown" and not st.get("cc_lost") else "Unknown"
    elif chain_feed and st.get("cc_top") in CC_ANSWERS:
        ans = CC_ANSWERS[st["cc_top"]]
    elif rule := chain_answer([t for _, t in chains] + ([road] if chain_feed else [])):
        ans = rule
    elif none_said and not st.get("cc_stops"):  # "No Restrictions" at one checkpoint says nothing about the one where traffic is metered
        ans = "None reported"
    else:
        ans = "Not reported"
    if chain_feed and st.get("hw_chains"):
        detail = (f"Caltrans\u2019s highway report, {hw_time(st['hw'])}: " + ". ".join(hw_said(x, 160) for x in st["hw_chains"][:2])
                  + (f". Its chain-control checkpoints near this pass: \u201c{road.rstrip('.')}\u201d" if road else
                     ". Its chain-control list did not load at this check." if st.get("cc_lost") else ""))
    elif chains:
        detail = same_dirs(chains)
        if ans == "Not reported" and level == "closed" and all(SHUT_ONLY.fullmatch(t.strip()) for _, t in chains):
            detail = f"{dot} lists no chain rule while the pass is closed: {detail}"
    elif st.get("cc_rule"):  # not the sentence about held traffic beside it
        detail = f"Caltrans: \u201c{st['cc_rule'].rstrip('.')}\u201d" + (f". On this highway: {st['cc_places']}" if st.get("cc_places") else "")
    elif st.get("cc_stops"):
        detail = "Caltrans gives no chain rule at the checkpoint where it " + ("reports this" if level != "closed" else "reports the closure") + (
            f"; at others: \u201c{st['cc_none'].rstrip('.')}\u201d" if st["cc_none"] else ".")
    elif chain_feed:
        detail = (f"Caltrans: \u201c{road.rstrip('.')}\u201d" if road else "Caltrans\u2019s chain-control list did not load at this check."
                  if st.get("cc_lost") else "Caltrans chain-control points on this highway.")
    else:
        detail = f"{dot}'s report doesn't list chain rules here."
    if uq := st.get("udot_q"):  # UDOT: its words quoted, directions ours and outside the quotes (udot_status)
        detail = uq["chains"] or detail
        if uq["way"] and ans not in NO_CHAIN_RULE:
            ans = f"{ans}, {uq['way']} only"
    chain_row = ("Chains?", ans, detail)

    if st.get("said"):
        road = st["said"]["surface"] or ("" if st["said"]["shut"] else road)
    if st.get("said") and not road:
        snow = ("Not reported", f"{dot}'s report gives the closure, not the road surface." if st["said"]["shut"] else f"{dot}'s report doesn't describe the road surface.")
    elif st.get("cc_watch"):
        snow = ("Possible", f"Caltrans: \u201c{st['cc_watch'].rstrip('.')}\u201d")
    elif chain_feed or not road:
        snow = ("Not reported", "This feed doesn't describe the road surface. Check the camera images on this page.")
    else:
        q = f"{dot}: {st['udot_q']['road']}" if st.get("udot_q", {}).get("road") else f"{dot}: \u201c{road.rstrip('.')}\u201d"
        if more := special_snow(st):
            q += f" and, under special conditions, \u201c{', '.join(more)}\u201d"
            other = [(d, t) for d, t in other if [x.strip() for x in t.split(",")] != more]
        if spread := snow_spread(road):
            snow = (spread, q)
        elif more:
            snow = (", ".join(more).capitalize(), q)
        elif re.search(r"bare|dry|wet", road, re.I):
            snow = ("None reported", q)
        else:
            snow = ("Not reported", q)
    rows = [("Open?",) + opened, chain_row, ("Snow on the road?",) + snow]
    if st.get("no_report"):  # the closure comes from the agency's alerts; its report is missing
        rows[1:] = [(q, "Unknown", st["no_report"] + ".") for q in ("Chains?", "Snow on the road?")]
    return rows, other


def alert_chains(found):
    """The chain or traction rule in a Utah or Idaho 511 event at the summit, for a pass without a current road report: (answer, rows)
    or None. Daniels Summit 2026-12-31 18:04 MST: UDOT's road report was past UDOT_MAX_AGE, so 'Do I need chains?' said 'Unknown'
    while UDOT's event list, checked that minute, had 'Road Restrictions, Traction Devices Required [All Vehicles] Both Directions
    US-40 MP 27-35' at the summit. Only events now (not later or planned), not closures (the "open?" answer has those), whose
    stretch reaches within a mile of the summit (wa_alerts.where()'s 'at/over/around'), by its map points or, for UDOT, by the
    mileposts in its own sentence (said_mp); the strictest rule of them, as for a report. An 'old' row (untouched past TOP_HOURS)
    counts too: the agency still lists it at our check, and its 'updated' time is quoted (Little Cottonwood 2027-01-02 07:03 MST,
    10 to 16 in of snow forecast: UDOT still listed 'Traction Devices Required [For All Vehicles] SR-210 MP 4 - 13', updated Thu
    2:42 AM, 52 h before, under 'UDOT alerts on this road', while 'Do I need chains?' said 'Unknown'). id_events.rows() already
    drops a row past its own end, and a row without an end that the agency has not touched for PASSING_DAYS; a row with an end still
    ahead stays as long as the agency lists it, its update date quoted."""
    rows = []
    for r in (found or {}).get("rows", []):
        if r.get("later") or r.get("planned") or r.get("closed") or r.get("place"):
            continue
        a, b = r.get("reach") or r.get("mp") or (None, None)
        # UDOT: or its sentence's own mileposts take in the summit camera's (ut_events.on_pass said_mp: 'SR-210 MP 4 - 13' mapped
        # at MP 4, Alta camera MP 12.16: Little Cottonwood 2026-12-31 20:02 MST)
        if not r.get("said_mp") and (a is None or not (a - found["ref"] <= 1 and b - found["ref"] >= -1)):
            continue
        if chain_answer([r["msg"]]):
            rows.append(r)
    ans = chain_answer([r["msg"] for r in rows]) if rows else None
    return (ans, rows) if ans else None


def alert_chain_rows(rows, st, state):
    """Display answers of a pass without a current road report (verdict()): 'Do I need chains?' gives the agency's event at the summit
    instead of 'Unknown'. The stored history rows keep 'Unknown' (answers() is unchanged), so no board note reads it as a change of report."""
    if st or state not in ("UT", "ID") or not (got := alert_chains(found := alerts_of(st))):
        return rows
    ans, hits = got
    # UDOT files 'Both Directions' rules under one direction: that row's direction would contradict its words (review P2 2027-01-01)
    hits = [dict(r, way="") if wa_alerts._BOTH.search(r["msg"]) else r for r in hits]
    if len(ways := {r["way"] for r in hits}) == 1 and (one := ways.pop()):
        ans += f" ({one})"  # the rule is listed for one direction; no 'only': a missing event is no report that the other way has none
    gone = isinstance(st, NotLoaded)
    listed = f"{'its' if gone else AGENCY[state] + chr(0x2019) + 's'} event list, checked {hm(found['t'], found.get('tz', TZ), True)}"
    said = ". Also: ".join(f"{alert_quote(r)} ({alert_meta(r, found)})" for r in hits[:2])
    why = f"{AGENCY[state]}\u2019s road report did not load" if gone else "No current road report"
    return [(q, ans, f"{why}, but {listed}, has: {said}.") if q == "Chains?" and a == "Unknown" else (q, a, d)
            for q, a, d in rows]


SHOWN_Q = {"Chains?": "Do I need chains?",
           "Snow on the road?": "Snow or ice on the road?"}  # display wording; history keys keep the short form


def verdict(st, level, state, tz=TZ, name="", official=None, last=None, find="", late=None, nxt=None, top=False):
    """top: the page has no status_line() above it (Idaho, Teton), so the worse road up to the pass is named under the label."""
    cls, label = LEVELS[level][0], status_label(st, level, state)
    dot, link = DOT_NAMES[state]
    link = official or (st or {}).get("link") or link  # the agency's page for this pass or segment when it has one (owner)
    rows, other = answers(st, level, state)
    def shown(q):
        if q == "Open?" and name:
            return f"Is {e(name)} open?"
        return SHOWN_Q.get(q, q)
    worse = next_worse(nxt, st, level) if top else []
    up = f'<p class="statusline__next">{next_head(level)}: {e(next_words(worse))}</p>' if worse else ""
    if top and (rule := next_rule_words(nxt, st, level, next((a for q, a, _ in rows if q == "Chains?"), None))):
        up += f'<p class="statusline__next">{e(rule)}</p>'
    if top:
        up += "".join(f'<p class="statusline__next">{e(t)}</p>' for t in water_lines(st, nxt, dot))
    rows = next_answers(nxt, alert_chain_rows(rows, st, state))
    if top:
        up = "".join(f'<p class="statusline__next">{e(t)}</p>' for t in alerts_top(st)) + up
    qa = "".join(f'<dt>{shown(q)}</dt><dd><strong>{e(a)}</strong> <span class="verdict__quote">{e(d)}</span></dd>'
                 for q, a, d in rows)
    if not st and state in NOT_CARRIED:
        return (f'<section data-nosnippet class="verdict {cls}" aria-label="Current road status">'
                f'<p class="verdict__source">This page doesn\u2019t carry the official road report</p>'
                f'<h2 class="verdict__label">{e(label)}</h2>{up}'
                f'<p class="verdict__official">{dot} publishes closures, chain law and road conditions for this pass on its own site, '
                f'and we don\u2019t have them here. <a href="{link}">Open {dot}\u2019s road report</a> before you drive.{" " + e(find) if find else ""}</p>'
                f'<dl class="answers">{qa}{next_html(nxt, tz)}</dl></section>')
    if not st:
        return (f'<section data-nosnippet class="verdict {cls}" aria-label="Current road status">'
                f'<p class="verdict__source">{right_now(late, tz)}, from {dot}</p>'
                f'<h2 class="verdict__label">{label}</h2>{up}{late_html(late, AGENCY[state], link, dot, tz)}{last_report_html(last, dot, tz)}'
                f'<dl class="answers">{qa}{next_html(nxt, tz)}{alerts_html(st)}</dl>'
                f'<p class="verdict__meta">Check the camera images on this page and <a href="{link}">{dot}</a>.</p></section>')
    extra = [next_html(nxt, tz), closures_html(st), highway_html(st), alerts_html(st)]
    if water := water_said(st):
        some = re.search(r"in places|spots|areas of|patch", water, re.I)
        extra.insert(0, f'<dt>Water on the road?</dt><dd><strong>{"In places" if some else "Yes"}</strong> '
                        f'<span class="verdict__quote">{dot}: {e(alert_quote({"msg": water}))}</span></dd>')
    if st.get("weather"):
        extra.append(f"<dt>Weather</dt><dd>{e(st['weather'])}</dd>")
    if st.get("temp"):
        extra.append(f"<dt>Temperature</dt><dd>{e(st['temp'])}</dd>")
    for d, t in other:
        extra.append(f"<dt>{e(d or 'Restrictions')}</dt><dd>{e(t)}</dd>")
    when = f", updated {local(st['updated'], tz)}" if st.get("updated") else ""
    if st.get("updated") and st.get("age_h") is not None and not st.get("stale_h"):
        when += f' (<span data-ago="{st["updated"].isoformat()}">{ago_text(st["age_h"])}</span>)'
    stale = (f'<p class="verdict__stale">Old report: {dot} last updated it {age_words(st["stale_h"])} ago. '
             f'Conditions may have changed; check the camera images on this page and <a href="{link}">{dot}</a>.</p>'
             if st.get("stale_h") else "")
    where = f" for {e(st['where'])}" if st.get("where") else ""
    return (f'<section data-nosnippet class="verdict {cls}" aria-label="Current road status">'
            f'<p class="verdict__source">{right_now(late, tz)}, from {f"{AGENCY[state]}’s list of crashes and closures" if st.get("no_report") else f"the official {dot} report{where}{when}"}</p>'
            f'<h2 class="verdict__label">{label}</h2>{up}{late_html(late, AGENCY[state], link, dot, tz, "chain-control report" if state == "CA" else "report")}{stale}'
            f'<dl class="answers">{qa}{"".join(extra)}</dl>'
            f'<p class="verdict__meta">Answers repeat {dot}\'s wording; anything it doesn\'t cover says \u201cnot reported\u201d. '
            f'Full report: <a href="{link}">{dot}</a>.{data_credit(dot)}'
            f'{" ODOT marks this report as past its expiry time, so trust the cameras more." if st.get("expired") else ""}</p></section>')


FC_CELLS = 4  # periods shown as big cells: now through tomorrow; every later period NWS gives is a row below


def fc_temp(x):
    t = x.get("temperature")
    return "" if t is None else f'<div class="forecast__temp">{t}°{e(x.get("temperatureUnit") or "")}</div>'


def snow_note(x):
    m = re.search(r"New snow accumulation[^.]*\.", x.get("detailedForecast") or "")
    return f'<div class="forecast__snow">{e(m.group(0))}</div>' if m else ""


def snow_short(x):
    """NWS's amount for a one-line row: 'New snow accumulation of 9 to 13 inches possible.' -> 'New snow: 9 to 13 inches'."""
    m = re.search(r"New snow accumulation of ([^.]*?)(?: possible)?\.", x.get("detailedForecast") or "")
    return f'<span class="forecast__snow">New snow: {e(m.group(1))}</span>' if m else ""


def snow_range(x):
    """(low, high) inches when NWS gives this period's new snow in whole inches ('9 to 13 inches'), else None ('around one inch',
    'less than half an inch' and 'little or no' are all smaller than any range)."""
    m = re.search(r"New snow accumulation of (?:around )?(\d+)(?: to (\d+))? inches", x.get("detailedForecast") or "")
    return (int(m.group(1)), int(m.group(2) or m.group(1))) if m else None


def fc_day(x, first, always=False):
    """A period's name with its date when the name alone could mean the wrong day: NWS's 7-day list read on a Sunday night ends
    'Sunday', a week out (live 2026-12-28 at Little Cottonwood: 'Most new snow in this forecast: 7 to 11 inches Saturday' read
    in a list whose last row was 'Sunday'). Rows get the date from 6 days out, where a weekday comes round again; the peak line,
    which stands apart from the list, gets it from 2 days out (always=True). No start time = name alone."""
    name = x.get("name") or ""
    try:
        d = datetime.fromisoformat(x["startTime"]).date()
        d0 = datetime.fromisoformat(first["startTime"]).date()
    except (KeyError, TypeError, ValueError):
        return name
    days = (d - d0).days
    return f"{name}, {d:%b} {d.day}" if days >= 6 or (always and days >= 2) else name


def forecast_html(periods):
    """Every NWS period in order, none left out: until 2026-12-16 only daytime Saturday and Sunday followed tomorrow, which hid
    Friday and every later night, often the heaviest snow of a storm. Four big cells, then one row per later period."""
    if not periods:
        return ""
    cells = "".join(
        f'<div class="forecast__period"><div class="forecast__name">{e(x["name"])}</div>{fc_temp(x)}'
        f'<div class="forecast__text">{e(x["shortForecast"])}</div>{snow_note(x)}</div>' for x in periods[:FC_CELLS])
    amounts = [(r, fc_day(x, periods[0], always=True)) for x in periods if (r := snow_range(x))]
    peak = ""
    if amounts:
        top = max((r for r, _ in amounts), key=lambda r: (r[1], r[0]))
        names = [n for r, n in amounts if r == top]
        inches = f"{top[0]} to {top[1]} inches" if top[0] != top[1] else f"about {top[0]} inches"
        when = (f"{inches} {names[0]}" if len(names) == 1 else (f"{inches} each: {names[0]}, and {names[1]}" if "," in names[0] else f"{inches} each, {names[0]} and {names[1]}") if len(names) == 2 else
                f"{inches} in each of {len(names)} periods, first {names[0]}")
        peak = f'<p class="forecast__peak">Most new snow in this forecast: {e(when)}.</p>'
    rows = "".join(
        f'<li><span class="forecast__name">{e(fc_day(x, periods[0]))}</span>'
        f'<span class="forecast__deg">{"" if x.get("temperature") is None else str(x["temperature"]) + "°" + e(x.get("temperatureUnit") or "")}</span>'
        f'<span class="forecast__what"><span class="forecast__text">{e(x["shortForecast"])}</span>{snow_short(x)}</span></li>'
        for x in periods[FC_CELLS:])
    return (f'{peak}<div class="forecast">{cells}</div>'
            + (f'<h3 class="forecast__next">After that</h3><ul class="forecast-later">{rows}</ul>' if rows else ""))


# ---------------------------------------------------------------- build

THUMBS_MAX = 6  # Q17: camera pictures per pass page in "Last 24 hours"
GAP = 50 * 60  # seconds between checks before we call it a gap in our history


def history_html(rows, tz, dot, reads=None, thumb=None, official=True, now=None):
    """Last 24 hours of the official report for one pass: a colour strip plus the changes, newest first.

    rows: this pass's history rows, oldest first, ending with the current run. Each span is a run of checks
    where the status, label and the three answers stayed the same. Gaps (no check for 50+ min) are left blank.
    thumb(reading row) -> (url, width, height, alt) or None: the image a camera item was read from (Q17); at most
    THUMBS_MAX of the shown camera items get one.
    now: this run's time, given when its report did not load: the last row is then from an earlier check, so the strip ends
    in a gap and the newest item says until when we saw it instead of "Since".
    official=False (NOT_CARRIED): only our camera readings; a row saying the agency had no report would be untrue.
    """
    if len(rows) < 2:
        return ""
    spans = []  # [key, first row, last row]
    for r in rows:
        key = hist_key(r)
        if spans and spans[-1][0] == key and (r["_t"] - spans[-1][2]["_t"]).total_seconds() <= GAP:
            spans[-1][2] = r
        else:
            spans.append([key, r, r])
    t0, t1 = rows[0]["_t"], now or rows[-1]["_t"]
    total = max((t1 - t0).total_seconds(), 1)
    segs, prev_end = [], t0
    for i, (key, a, b) in enumerate(spans):
        end = spans[i + 1][1]["_t"] if i + 1 < len(spans) and (spans[i + 1][1]["_t"] - b["_t"]).total_seconds() <= GAP else b["_t"]
        if (a["_t"] - prev_end).total_seconds() > 0:
            segs.append(f'<span class="history__gap" style="flex-grow:{(a["_t"] - prev_end).total_seconds() / total:.4f}"></span>')
        segs.append(f'<span class="{LEVELS[key[0]][0]}" style="flex-grow:{max((end - a["_t"]).total_seconds(), 60) / total:.4f}"></span>')
        prev_end = end
    if now and (t1 - prev_end).total_seconds() > 0:
        segs.append(f'<span class="history__gap" style="flex-grow:{(t1 - prev_end).total_seconds() / total:.4f}"></span>')
    def r30(t):  # owner 2026-11-29: times on the half hour are easier to read (our checks are ~15 min apart anyway)
        t = t.astimezone(tz)
        m = (t.hour * 60 + t.minute + 15) // 30 * 30
        return t.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(minutes=m)
    hm = lambda t: r30(t).strftime("%-I:%M %p")
    day = lambda t: r30(t).strftime("%a ")
    today = r30(t1).date()
    at = lambda t: (day(t) if r30(t).date() != today else "") + hm(t)
    cam_row, cam_note = ("", "") if reads is None else cam_strip_html(reads, t0, t1)
    if not official and not cam_row:
        return ""
    # A stretch without checks is blank in the strip, but the list must not start a new "Since ..." after it when the
    # report says the same as before: that reads as a change (2026-12-16, all 59 pages after a 50 min gap).
    told = []  # [key, first row, last row, [(last check before a gap, first check after it)]]
    for key, a, b in spans:
        if told and told[-1][0] == key:
            told[-1][3].append((told[-1][2]["_t"], a["_t"]))
            told[-1][2] = b
        else:
            told.append([key, a, b, []])
    items = []  # (time, html), newest first after sorting: official report spans and our camera reading runs together
    for i, (key, a, b, gaps) in enumerate(reversed(told if official else [])):
        lv, lb, op, ch, sn, wa = key
        # hist_key() files it with "Snow or ice on the road" (or "I-80 closed" as "Closed"; a chain rule as the headline, chain_led_row()): show its own words
        lb = b["lb"] if b.get("lb") == SNOW_IN_PLACES or lv == "closed" or chain_led_row(b) else lb
        when = f"Since {at(a['_t'])}" if i == 0 and not now else (
            at(a["_t"]) if hm(a["_t"]) == hm(b["_t"]) and r30(a["_t"]).date() == r30(b["_t"]).date()
            else f"{at(a['_t'])} to {hm(b['_t'])}")
        bits = [f"{q}: {x}" for q, x in (("Chains", ch), ("Snow or ice on the road", sn), ("Water on the road", wa))
                if x and x not in ("Not reported", "Not in this feed", "Unknown")]  # the label already says closed
        if i == 0 and now:
            bits.append("Report not loaded since")
        if len(gaps) == 1:
            bits.append(f"No check between {at(gaps[0][0])} and {hm(gaps[0][1])}")
        elif gaps:
            bits.append(f"{len(gaps)} stretches without a check")
        items.append((a["_t"], f'<li><span class="history__when">{when}</span>'
                     f'<span class="status-mark {LEVELS[lv][0]}">{e(dot)}: {e(lb)}</span>'
                     f'<span class="history__answers">{e(" · ".join(bits))}</span></li>'))
    for a, b, cls, words, rep in cam_runs(reads or [], t0, t1):
        when = at(a) if hm(a) == hm(b) else f"{at(a)} to {hm(b)}"
        items.append((a, (when, cls, words, rep)))
    items = sorted(items, key=lambda x: x[0], reverse=True)
    shown, more, n_thumbs = [], len(items) - 12, 0
    for _, it in items[:12]:
        if isinstance(it, str):
            shown.append(it)
            continue
        when, cls, words, rep = it
        tb = thumb(rep) if thumb and n_thumbs < THUMBS_MAX else None
        side = f'<span class="history__when">{when}</span>'
        if tb:
            n_thumbs += 1
            url, w, h, alt = tb
            dims = f' width="{w}" height="{h}"' if w else ""
            side += (f'<a class="history__thumb" href="{url}">'
                     f'<img src="{url}" alt="{e(alt)}"{dims} loading="lazy" decoding="async"></a>')
        shown.append(f'<li class="history__cam{" has-thumb" if tb else ""}">{side}'
                     f'<span class="status-mark {cls}">Cameras: {e(words)}</span>'
                     f'<span class="history__answers">Our reading of the camera images, not an official report</span></li>')
    start_note = (f" Our history for this pass starts {day(t0)}{hm(t0)}." if (t1 - t0).total_seconds() < 23 * 3600 else "")
    kept = without_gaps(rows)
    changes = sum(differs(a, b) for (a, _), (b, _) in zip(kept, kept[1:]))
    lead = "No change in the official report." if changes == 0 else f"{changes} change{'s' if changes > 1 else ''} in the official report."
    if len(kept) < len(rows):
        lead += f" For part of that time {e(dot)} had no current report."
    strip = f'<div class="history__strip" aria-hidden="true">{"".join(segs)}</div>'
    if not official:
        strip = cam_row
        lead = f"What our camera readings showed. {dot}\u2019s official report is not on this page."
    elif cam_row:
        strip = f'<p class="history__row-label" aria-hidden="true">Official report</p>{strip}{cam_row}'
    label = ("Our camera readings, last 24 hours" if not official else
             "Official report and our camera readings, last 24 hours" if cam_row else "Official report, last 24 hours")
    ticks = [t0 + (t1 - t0) * k / 4 for k in range(5)]
    axis = "".join(f"<span>{'Now' if k == 4 else at(t)}</span>" for k, t in enumerate(ticks))
    return (f'<h2>Last 24 hours</h2><section data-nosnippet class="history" aria-label="{label}">'
            f'<p class="history__lead">{lead}</p>'
            f'{strip}'
            f'<p class="history__axis" aria-hidden="true">{axis}</p>'
            f'<ol class="history__list">{"".join(shown)}</ol>'
            + (f'<p class="note">{more} earlier change{"s" if more > 1 else ""} not shown.</p>' if more > 0 else "")
            + (f'<p class="note">What {e(dot)}\'s report said at our checks (about every 15 minutes), with times rounded to the half hour. '
               f'Blank stretches are times we have no check.{start_note}</p>' if official else "")
            + f'{cam_note}</section>')


# A closure headline that names its road ("I-80 closed", "US 50 closed eastbound", ca_roads) says no more than "Closed" ("Closed
# eastbound") at one pass: Donner's board read 'Changed 2:35 PM from "Closed" to "I-80 closed"' on 2026-12-31 when only our
# wording had changed (the 22:34Z release read Caltrans's highway text), hiding that I-80 had been closed since 1:32 PM.
ROUTE_CLOSED = re.compile(r"(?:I|US|SR|CA|Hwy|OR|WA|ID|MT|UT|WY)[- ]?\d+[A-Z]? (closed(?: (?:east|west|north|south)bound(?: only)?)?)")


def closed_key(lb):
    """'I-80 closed eastbound' -> 'Closed eastbound', 'US 50 closed' -> 'Closed'; any other label unchanged."""
    m = ROUTE_CLOSED.fullmatch(lb or "")
    return m.group(1).capitalize() if m else lb


def hist_key(r):
    """What has to differ for a change. On a fully closed road ("Closed eastbound" is another label) the chain rule and the surface don't
    count: WSDOT takes them off its report some time after it closes a pass, and White Pass's row then said "Chains changed ... to Not
    reported" instead of when it closed (2026-12-19). A label naming the road counts as the plain one (closed_key)."""
    if r["lv"] == "closed" and closed_key(r["lb"]) == LEVELS["closed"][1]:
        return (r["lv"], LEVELS["closed"][1], r.get("op"), None, None, None)
    # its own "sn" ("In places") carries the change; so do "sn" and "ch" for a chain rule as the headline (chain_led())
    lb = (LEVELS["snowice"][1] if r["lb"] == SNOW_IN_PLACES or chain_led_row(r) else closed_key(r["lb"]) if r["lv"] == "closed"
          else r["lb"])
    return (r["lv"], lb, r.get("op"), r.get("ch"), r.get("sn"), row_water(r))


def chain_led_row(r):
    """A snow-coloured history row headed by its own chain answer (chain_led()): the same report as 'Snow or ice on the road', so the
    release that gave 'No Report' surfaces that headline (2027-01-01) is no change, and a real one shows in its snow or chain answer."""
    return (r["lv"] == "snowice" and bool(r.get("cx")) and r.get("sn") in ("None reported", "Not reported")
            and chain_key(r["cx"]) in CHAIN_LED_KEYS and r["lb"] == chain_head(r["cx"]))


def row_water(r):
    """"Yes" when the report of a history row had water on the road; rows from before 2026-12-19 carry only the surface wording."""
    return "Yes" if (r["wa"] if "wa" in r else water_in(r.get("road"))) else "Not reported"


def differs(a, b):
    """A change in the official report? "None reported" against "Not reported" is none: ODOT often leaves the surface out of its next
    report, and the boards said 'Snow on the road changed 4:24 AM from "None reported" to "Not reported"' (Ochoco, 2026-12-19)."""
    def key(r):
        return tuple("" if i > 2 and x in NO_CHAIN_RULE else x for i, x in enumerate(hist_key(r)))
    return key(a) != key(b)


NO_REPORT_WORDS = re.compile(r"(no report|none|n/?a)?", re.I)


def no_report(r):
    """This check found no report at all (a report whose wording we can't place is also "unknown", but it has wording)."""
    return r["lv"] == "unknown" and bool(NO_REPORT_WORDS.fullmatch((r.get("road") or "").strip().rstrip(".")))


def without_gaps(rows):
    """[(row, the agency had no report just before it?)], oldest first, without the checks that found none between two reports.

    ODOT and Idaho 511 drop a report when it expires and post the next one minutes or hours later. The road did not change
    twice: on 2026-12-19 Lolo's row said "was No current report" when the report before it was "Wet" and the new one "Slush",
    and Lost Trail counted 5 changes for 1. A missing report at either end of the rows stays: nothing to compare it with.
    """
    real = [i for i, r in enumerate(rows) if not no_report(r)]
    if not real:
        return [(r, False) for r in rows]
    return [(r, i > real[0] and not no_report(r) and no_report(rows[i - 1])) for i, r in enumerate(rows)
            if not (no_report(r) and real[0] < i < real[-1])]


def last_change(rows):
    """The newest change in the official report among this pass's last 24 hours of rows (oldest first).

    Returns (time, what changed, what it was, what it is now or None, after a stretch without a report?) or None when nothing
    changed. An answer (chains, snow) carries its new value too, because the board row shows no answers of its own. So does a new
    headline: Santiam's row read 'Chains and tires: "Carry Chains or Traction Tires" Changed Sat 9:11 PM, was "Carry chains or
    traction tires"', as if nothing had changed, when the headline had gone from chain advice to snow on the road (2026-12-20).
    Same test (differs) and same rows (without_gaps) as history_html's count, so the board and the pass page always agree.
    """
    rows = without_gaps(rows)
    for i in range(len(rows) - 1, 0, -1):
        (a, _), (b, gap) = rows[i - 1], rows[i]
        if differs(a, b):
            if hist_key(a)[1] != hist_key(b)[1] or (closed_key(a["lb"]) != closed_key(b["lb"]) and a.get("sn") != b.get("sn")):  # SNOW_IN_PLACES: see hist_key()
                return b["_t"], None, a["lb"], b["lb"], gap
            for q, k in (("Open", "op"), ("Chains", "ch"), ("Snow or ice on the road", "sn")):
                if a.get(k) != b.get(k) and not (k != "op" and {a.get(k), b.get(k)} <= NO_CHAIN_RULE):
                    return b["_t"], q, a.get(k) or "Not reported", b.get(k) or "Not reported", gap
            if row_water(a) != row_water(b):
                return b["_t"], "Water on the road", row_water(a), row_water(b), gap
            return b["_t"], None, a["lb"], None, gap
    return None


def last_report(rows):
    """The newest official report in this pass's last 24 hours when the current check found none, else None.

    ODOT and Idaho 511 drop a report when it expires, often overnight, and the page then said only "Unknown" (Ochoco and
    Stinkingwater, 2026-12-16 4 AM: spots of ice and chain advice until the check before). It never sets the colour or the answers.
    """
    if not rows or rows[-1]["lv"] != "unknown":
        return None
    return next((r for r in reversed(rows[:-1]) if r["lv"] != "unknown"), None)


NO_CHAIN_RULE = {None, "", "None reported", "Not reported", "Unknown"}  # any other chain answer is a rule or advice


def last_report_words(r):
    """'\u201cSpots of Ice\u201d, chains advised': the agency's road wording (our label when it gave none) plus our plain chain answer."""
    road = (r.get("road") or "").strip().rstrip(".")
    road = "" if re.fullmatch(r"(no report|none|n/?a)", road, re.I) else road
    if len(road) > 140:
        road = road[:140].rsplit(" ", 1)[0] + "\u2026"
    label = r.get("lb") or LEVELS[r["lv"]][1]
    rq = (r.get("rq") or "").strip()  # UDOT: its words quoted, our directions outside (udot_quoted); kept only whole (<= 200)
    out = rq or (f"\u201c{road}\u201d" if road else label.lower())
    if r["lv"] == "closed" and "clos" not in out.lower():
        out = f"closed, {out}"
    ch = r.get("cx") or r.get("ch")
    return out + (f", {chain_words(ch)}" if ch not in NO_CHAIN_RULE and "chain" not in out.lower() else "")


def last_seen(r, now, tz):
    lt = r["_t"].astimezone(tz)
    return (lt.strftime("%a ") if lt.date() != now.astimezone(tz).date() else "") + lt.strftime("%-I:%M %p")


def last_report_html(last, dot, tz):
    """Verdict note under 'No current report': what the dropped report said, its own time and when we last saw it."""
    if not last:
        return ""
    r, now = last
    try:
        up = f" {dot} had updated it at {local(datetime.fromisoformat(r['up']), tz)}." if r.get("up") else ""
    except ValueError:
        up = ""
    return (f'<p class="verdict__stale">Last report, seen until our {last_seen(r, now, tz)} check: {e(last_report_words(r))}.{up} '
            f'Conditions may have changed since.</p>')


# last_change() answers said as reported / not reported. "No ... reported" only where the report says so: water is "Yes" or
# "Not reported" (row_water()), but a snow answer "Not reported" can mean the report left the surface out, so only "None
# reported" (bare, dry, wet) gets it; snow's other values ("In places", "Not reported", ...) keep the from/to wording.
YES_NO_ANSWERS = {"Water on the road": (("Not reported",), "Not reported"), "Snow or ice on the road": (("Not reported", "None reported"), "None reported")}


DEVICES_FROM = datetime(2027, 1, 1, 12, 0, tzinfo=timezone.utc)  # Utah rows stored before this read UDOT's devices rule as tires; drop after 01-02 (24 h window)


def devices_then(r, ut):
    """A Utah pass's history row from before DEVICES_FROM with 'Traction tires required' (answer or label) as 'Traction devices required':
    until 2026-12-31 chain_answer() read UDOT's "Traction devices required for vehicles" as tires, so the same UDOT report would
    have shown on the board as a change ('Since ...: traction devices required (was traction tires required)'). UDOT's restrictions
    seen so far use 'traction devices', never 'traction tires'; rows of other states and newer rows are left as stored."""
    if r.get("p") not in ut or r["_t"] >= DEVICES_FROM:
        return r
    old = "Traction tires required"
    fix = lambda v: "Traction devices required" + v[len(old):] if isinstance(v, str) and v.startswith(old) else v
    return dict(r, ch=fix(r.get("ch")), cx=fix(r.get("cx")), lb=fix(r.get("lb")))


def chain_change_words(when, was, now_is, gap):
    """'Since 8:58 AM: chains advised', 'Since 9:11 PM: chains required (was advised)', 'Since 9:11 PM: no chain or traction-tire rule
    or advice reported (was carry chains or traction tires)'. The time leads: the answers can end in a clause ('required, except all-wheel
    drive', UDOT's 'westbound only'), so a trailing 'since' would read as part of it."""
    words = lambda a: ("chain rule unknown" if a == "Unknown" else "no chain or traction-tire rule or advice reported"
                       if a in NO_CHAIN_RULE else chain_words(a))
    now_w, was_w = words(now_is), "unknown" if was == "Unknown" else words(was)
    if now_w.startswith("chains ") and re.match(r"chains (?:required|advised)\b", was_w):  # never 'was or traction tires required'
        was_w = was_w[len("chains "):]
    notes = ("" if was in NO_CHAIN_RULE - {"Unknown"} else f" (was {was_w})") + (" (after a stretch with no report)" if gap else "")
    return f"Since {when}: {now_w}{notes}"


def changed_tag(ch, now, tz):
    """Board-row note for a change in the official report in the last 24 hours; empty when none."""
    if not ch:
        return ""
    t, what, was, now_is, gap = ch
    lt = t.astimezone(tz)
    when = (lt.strftime("%a ") if lt.date() != now.astimezone(tz).date() else "") + lt.strftime("%-I:%M %p")
    head = f"{what} changed" if what else "Changed"
    tail = " (no report in between)" if gap else ""
    if what in YES_NO_ANSWERS:  # 'Water on the road changed 7:22 AM from "Not reported" to "Yes"' read like a form (2026-12-31)
        off_was, off_now = YES_NO_ANSWERS[what]
        said = (f"{what} reported" if now_is == "Yes" and was in off_was else
                f"No {what[0].lower()}{what[1:]} reported" if was == "Yes" and now_is == off_now else None)
        if said:
            tail = " (after a stretch with no report)" if gap else ""
            return f'<span class="pass-row__changed">{said} since {when}{tail}</span>'
    if what == "Chains" and now_is:  # 'Chains changed 8:58 AM from "Not reported" to "Advised"' read like a form too (2026-12-31)
        return f'<span class="pass-row__changed">{e(chain_change_words(when, was, now_is, gap))}</span>'
    if now_is:
        return (f'<span class="pass-row__changed">{head} {when} from \u201c{e(was)}\u201d '
                f'to \u201c{e(now_is)}\u201d{tail}</span>')
    return f'<span class="pass-row__changed">{head} {when}, was \u201c{e(was)}\u201d{tail}</span>'


def zoned(html, tz, board_tz, now):
    """Add the zone to a board row's times when it is not the board's own ("Last check 5:49 AM PST" stood above Idaho's
    "changed 6:49 AM", which is Mountain time and read as the future). Agency wording in quotes is left as published."""
    if now.astimezone(tz).utcoffset() == now.astimezone(board_tz).utcoffset():
        return html
    z = now.astimezone(tz).strftime("%Z")
    return re.sub(r"\u201c[^\u201d]*\u201d|\b\d{1,2}(?::\d\d)? [AP]M\b(?! [A-Z]{2,4}T\b)",
                  lambda m: m[0] if m[0][0] == "\u201c" else f"{m[0]} {z}", html)


def board_zone(items):
    """The zone most passes on a board use (Idaho: Mountain; its four northern passes are Pacific)."""
    zs = [q.get("tz", "America/Los_Angeles") for q, *_ in items]
    return ZoneInfo(max(dict.fromkeys(zs), key=zs.count))


def chain_rule(st, level, state):
    """(our plain answer, the agency's quoted wording) when this pass's official report carries a chain or traction-tire
    rule or advice, else None. Same answer as "Do I need chains?" on the pass page."""
    if not st:
        return None
    _, ans, detail = next(r for r in answers(st, level, state)[0] if r[0] == "Chains?")
    return (ans, detail) if ans not in NO_CHAIN_RULE and not ans.startswith("Check ") else None


def chain_tag(st, level, state):
    """Board-row line with the official chain wording, when the row does not already say it. The status mark names only the
    worst thing in the report, so "Snow or ice on the road" hid "Chains Required" (found 2026-12-16 on 11 rows)."""
    rule = chain_rule(st, level, state)
    if not rule or state == "CA":  # Caltrans: the row's road wording is the chain control itself
        return ""
    ans, detail = rule
    if chain_words(ans) == (st.get("label") or "").lower() and "required" not in ans.lower():  # a rule keeps its full wording
        return ""
    # UDOT: the plain answer carries the direction ("chains required, westbound only"); its quoted detail repeats both ways
    # UDOT both ways: its words as other agencies' rows show them ('\u201cChains Required\u201d'), not 'UDOT: Restriction \u201c...\u201d'
    uq = st.get("udot_q") or {}
    said = (chain_words(ans) if uq.get("way") else uq["restr"] if uq.get("restr") and len(uq["restr"]) <= 110
            else detail if len(detail) <= 110 else ans.lower())
    if said.lower() == (st.get("label") or "").lower():  # the headline is the rule (chain_led()): not said twice
        return ""
    return f'<span class="pass-row__chains">Chains and tires: {e(said)}</span>'


def chain_line(items):
    """Board intro: how many passes' official reports carry a chain or traction-tire rule, and where chains are required."""
    rules = [(q, chain_rule(st, lv, q["state"])) for q, st, lv in items]
    rules = [(q, r[0]) for q, r in rules if r]
    if not rules:
        return ""
    n = len(rules)
    short = lambda q: q["name"].split(" (")[0]
    note = lambda a: (" (some vehicles)" if "some vehicles" in a else " (traction tires allowed)" if a.startswith("Chains or") else
                      f" ({m[1]})" if (m := re.match(r"Required, (except .*)", a)) else "")
    way = lambda a: f" ({m[0][2:]})" if (m := ONE_WAY.search(a)) else ""  # UDOT: "Parleys Canyon (westbound only)"
    devices = [short(q) + (" (some vehicles)" if a.startswith("Traction devices required for some") else "") + way(a)
               for q, a in rules if a.startswith("Traction devices required")]  # UDOT; never 'chains required'
    must = [short(q) + note(ONE_WAY.sub("", a)) + way(a) for q, a in rules if chain_key(a) in ("Required", "Required for some vehicles")
            and (not a.startswith("Traction devices required") or "; chains for some vehicles" in a)]
    tires = [short(q) + way(a) for q, a in rules if a.startswith("Traction tires required")]  # UDOT: "(westbound only)" here too
    out = f'Chain or traction-tire rules or advice at {n} pass{"es" if n > 1 else ""}'
    for what, at in (("chains", must), ("traction devices", devices), ("traction tires", tires)):
        if at:
            out += (f"; {what} required at " + (f"{len(at)} of them" if len(at) > 4 else
                    ", ".join(at[:-1]) + (" and " if len(at) > 1 else "") + at[-1]))
    return f'<p class="board-intro__chains">{e(out)}.</p>'


def road_chain_tag(segs):
    """Road row: how many of its official reports carry a chain rule (ODOT), with the strictest one quoted."""
    has = [s["chains"] for s in segs if s.get("chains")]
    if not has:
        return ""
    worst = max(has, key=lambda t: (chain_rank(chain_answer([t])), has.count(t)))
    where = f"in {len(has)} of {len(segs)} reports" if len(segs) > 1 else "in this report"
    strict = "strictest: " if len(set(has)) > 1 else ""
    said = worst.strip().rstrip(".")
    said = f"\u201c{said}\u201d" if len(said) <= 110 else chain_words(chain_answer([said]) or said)  # as on a pass row (chain_tag)
    return f'<span class="pass-row__chains">Chain or tire rules {where}, {strict}{e(said)}</span>'


def pass_fact(p, name):
    """Q37 (1): one plain sentence for bare pass-name searches (what road, which state, which towns, how high).

    Only config/passes.json facts already shown on the page (route, between, elev_ft); the state is named unless
    'between' already names it as ', <State>' (e.g. 'Wallace, Idaho and Superior, Montana').
    """
    st = STATE_NAMES[p["state"]]
    where = "" if f", {st}" in p["between"] else f" in {st},"  # ', Idaho' names it; 'Idaho City' does not
    high = (f"summit elevation {p['elev_ft']:,} ft" if p.get("summit", True) else f"elevation {p['elev_ft']:,} ft")
    return f"{name} is on {p['route']}{where} between {p['between']}; {high}."


def pass_meta(p, name, title, desc, path, cams, fetched, trail):
    """Social tags plus JSON-LD (WebPage, BreadcrumbList, Place) for one pass page.

    Every value comes from config/passes.json or the run itself; the image is the first camera we saved this run,
    at its stable URL (no ?t=), so search engines and link previews see one URL per camera.
    """
    url = f"{BASE}{path}"
    img = f'{BASE}/cams/{cams[0]["pass"]}/{cams[0]["cam"]}.jpg' if cams else None
    alt = f'{name} webcam: {cams[0]["title"]}' if cams else ""
    place = {"@type": "Place", "name": name, "description": pass_fact(p, name),
             "address": {"@type": "PostalAddress", "addressRegion": p["state"], "addressCountry": "US"},
             "geo": {"@type": "GeoCoordinates", "latitude": p["lat"], "longitude": p["lon"]}}
    page = {"@type": "WebPage", "@id": url, "url": url, "name": title, "description": desc, "inLanguage": "en-US",
            "about": place,
            "isPartOf": {"@type": "WebSite", "name": "Conditions Now", "url": f"{BASE}/"},
            "breadcrumb": crumbs_ld(trail)}
    if img:
        page["primaryImageOfPage"] = {"@type": "ImageObject", "contentUrl": img, "caption": alt}
    return social(title, desc, path, img, alt) + json_ld({"@context": "https://schema.org", **page})


LAZY = 'loading="lazy" '
NEARBY_KM = 300  # "Nearby passes" lists up to 3 other passes within this straight-line distance


def udot_disclaimer():
    """UDOT's disclaimer on Utah pass pages and the Utah hub (OWNER D54). Conditions Now is not affiliated with UDOT."""
    return ('<details class="disclaimer"><summary>UDOT data disclaimer</summary>'
            + "".join(f"<p>{e(t)}</p>" for t in UDOT_DISCLAIMER)
            + "<p>Conditions Now is not affiliated with or endorsed by UDOT.</p></details>")


def odot_disclaimer():
    """ODOT's terms: repeat its disclaimer wherever its data appears (pass pages, related lists, the Oregon hub)."""
    return ('<details class="disclaimer"><summary>Oregon DOT (ODOT) data disclaimer</summary>'
            + "".join(f"<p>{e(t)}</p>" for t in ODOT_DISCLAIMER) + "</details>")


def hub_slug(state):
    return STATE_NAMES[state].lower().replace(" ", "-")


def hub_states(passes):
    """States with at least two ready passes get a hub page /states/<state>/; one pass is too thin for a page."""
    n = {}
    for p in passes:
        n[p["state"]] = n.get(p["state"], 0) + 1
    return {s for s, k in n.items() if k >= 2}


# Breadcrumb root and header link (Q46 P3, 2026-12-31): the home board lists road pages and state hubs too, so
# 'All passes' misnamed it on Ohio, Iowa, Arizona and other road-only pages (and in Google's breadcrumb).
HOME_CRUMB = "Home"
HEADER_LINK = "Passes and roads"


def crumbs_ld(items):
    """[(name, absolute url)] -> schema.org BreadcrumbList."""
    return {"@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": i, "name": n, "item": u} for i, (n, u) in enumerate(items, 1)]}


def crumbs_html(items):
    """[(name, path or None)] -> visible breadcrumb; the last item is the current page."""
    parts = [f'<a href="{u}">{e(n)}</a>' if u else f'<span aria-current="page">{e(n)}</span>' for n, u in items]
    return ('<nav class="crumbs" aria-label="Breadcrumb">'
            + ' <span aria-hidden="true">›</span> '.join(parts) + '</nav>')


def related_html(p, summary):
    """'Other passes on <route>' and 'Nearby passes' blocks: links with each pass's current official status."""
    def item(q, st, lv):
        return (f'<li><a href="/passes/{q["slug"]}/">{e(q["name"].split(" (")[0])}</a> '
                f'<span class="related__route">{e(q["route"])}, {STATE_NAMES[q["state"]]}</span> '
                f'<span class="{LEVELS[lv][0]}"><span class="status-mark">{e(status_label(st, lv, q["state"]))}</span>'
                f'{note_tag(status_note(st, ZoneInfo(q.get("tz", "America/Los_Angeles"))))}</span></li>')
    others = sorted(((km(p["lat"], p["lon"], q["lat"], q["lon"]), q, st, lv) for q, st, lv in summary
                     if q["slug"] != p["slug"]), key=lambda x: x[0])
    same = [x for x in others if x[1]["route"] == p["route"]]
    near = [x for x in others if x[1]["route"] != p["route"] and x[0] <= NEARBY_KM][:3]
    out = ""
    if same:
        out += (f'<h2>Other passes on {e(p["route"])}</h2><ul class="related">'
                + "".join(item(q, st, lv) for _, q, st, lv in same) + "</ul>")
    if near:
        out += ('<h2>Nearby passes</h2><ul class="related">'
                + "".join(item(q, st, lv) for _, q, st, lv in near) + "</ul>")
    return out


def page_dates(urls, summary, rows, roads, cam_pages, fetched):
    """{url path: time of its last real change} for the sitemap (lastmod.py says what counts). {} on any error: the
    sitemap then carries no dates, which is better than wrong ones."""
    try:
        html_of = {}
        for u in urls:
            with open(os.path.join(SITE, u.strip("/"), "index.html")) as f:
                html_of[u] = f.read()
        status = {f'/passes/{r["p"]}/': [r["lv"], r["lb"], r["op"], r["cx"], r["sn"]] for r in rows if r["lv"] != "unknown"}
        status.update({f"/roads/{slug}/": [lv, label] for slug, (lv, label, *_) in ROAD_STATUS.items() if lv != "unknown"})
        status.update({u: v for u, v in HUB_STATUS.items() if v[0] != "unknown"})
        by_state = {}
        for path, st in [(f'/passes/{p["slug"]}/', p["state"]) for p, *_ in summary] + [(f'/roads/{c["slug"]}/', c["state"]) for c in roads]:
            by_state.setdefault(st, []).append(path)
        members = {"/": [u for v in by_state.values() for u in v]}
        for st, v in by_state.items():
            members[f"/states/{hub_slug(st)}/"] = v
            if st in cam_pages:
                members[cam_pages[st][0]] = v
        out = lastmod.update(html_of, status, members, fetched)
        print(f"sitemap: {sum(1 for t in out.values() if fetched - datetime.fromisoformat(t) < timedelta(minutes=1))} of {len(out)} pages changed at this check")
        return out
    except Exception as ex:  # dates must never stop the deploy
        print(f"sitemap dates failed: {type(ex).__name__}: {ex}")
        return {}


def road_title(c):
    """A road page's name in links, as on the boards: "I-90 in Washington", "Lake Tahoe roads"."""
    return f'{c["short"]} roads' if c.get("source") == "caltrans-cc" else f'{c["short"]} in {STATE_NAMES[c["state"]]}'


def road_li(c):
    """One road page in a related list, with its current official status (ROAD_STATUS, so only after build_corridors)."""
    lv, label, note, of = ROAD_STATUS.get(c["slug"], ("unknown", LEVELS["unknown"][1], "", ""))
    return (f'<li><a href="/roads/{c["slug"]}/">{e(road_title(c))}</a> '
            + (f'<span class="related__route">{e(of)}</span> ' if of else "") +
            f'<span class="{LEVELS[lv][0]}"><span class="status-mark">{e(label)}</span>{note_tag(note)}</span></li>')


def wider_html(p, name, roads, cams_page):
    """Pass pages: the road pages that list this pass (corridors.json `related`) and the state's camera page. Until 2026-12-20
    neither was linked from any pass page."""
    items = [road_li(c) for c in roads if any(x["slug"] == p["slug"] for x in c.get("related") or [])]
    if cams_page:
        path, n, agency = cams_page
        items.append(f'<li><a href="{path}">All our {e(agency)} cameras</a> <span class="related__route">{STATE_NAMES[p["state"]]}</span> '
                     f'<span class="related__route">{n} cameras on one page, by highway</span></li>')
    if not items:
        return ""
    return f'<h2>More road reports and cameras near {e(name)}</h2><ul class="related">{"".join(items)}</ul>'


def other_roads_html(c, roads):
    """Road pages: our other road pages in the same state."""
    items = [road_li(x) for x in roads if x["state"] == c["state"] and x["slug"] != c["slug"]]
    return f'<h2>Other {STATE_NAMES[c["state"]]} roads</h2><ul class="related">{"".join(items)}</ul>' if items else ""


def rules_html(state, chain_rules, slug=None):
    """State chain and traction rules for passenger vehicles, from config/chain-rules.json (official pages only). A pass with
    its own entry under "passes" (the Cottonwood Canyons' Class 3 traction law) shows that instead, under its own title."""
    own = chain_rules.get("passes", {})
    r = own.get(slug) if slug else None
    r = own.get(r) if isinstance(r, str) else r  # "big-cottonwood-canyon": "little-cottonwood-canyon" (one copy)
    r = r or chain_rules.get(state)
    if not r:
        return ""
    checked = datetime.fromisoformat(r["checked"]).strftime("%b %-d, %Y")
    src = ", ".join(f'<a href="{e(u)}">{e(n)}</a>' for n, u in r["sources"])
    today = r.get("today", "The signs on the road and the official report decide what applies today.")
    return (f'<h2>{e(r.get("title") or STATE_NAMES[state] + " chain and traction tire rules")}</h2>'
            f'<ul class="checklist">{"".join(rule_li(t) for t in r["rules"])}</ul>'
            f'<p class="note">Rules for cars and light trucks, summarised from {src} (read {checked}). {e(today)}</p>')


def rule_li(t):
    """One rule line; {"lead": ..., "items": [...]} is a line with its short list ('need one of these:')."""
    if isinstance(t, dict):
        return f'<li>{e(t["lead"])}<ul>{"".join(f"<li>{e(x)}</li>" for x in t["items"])}</ul></li>'
    return f"<li>{e(t)}</li>"


def ski_html(slug, name, ski):
    """'<Pass> snow report': link out to the ski area's own page (config/ski-areas.json); we never report ski conditions."""
    areas = ski.get("passes", {}).get(slug)
    if not areas:
        return ""
    links = [f'<a href="{e(u)}" rel="noopener">{e(n)}</a>' for n, u in areas]
    joined = links[0] if len(links) == 1 else ", ".join(links[:-1]) + " or " + links[-1]
    return (f'<h2>{e(name)} snow report</h2>'
            f'<p>We cover the road, not the ski runs. For the snow report and lift status, see {joined}.</p>')


# ------------------------------------------------------------------ our camera readings (Q13, D9)

SEV = {"bare": 0, "partly": 1, "snow": 1, "covered": 2, "ice": 2}
LANE_WORDS = {"bare": "bare lanes", "partly": "some snow or slush on the lanes", "covered": "snow-covered lanes",
              "ice": "ice on the lanes", "snow": "snow on the lanes"}  # "snow": Sonnet unsure + Opus agree (Q22)
CL_WORDS = {"vis": "Center line visible", "part": "Center line partly covered by snow",
            "hid": "Center line buried under snow"}
CURRENT = 75 * 60  # a reading older than this (seconds) is not "now"
CALM = 200 * 60    # calm passes are read about every 3 h (D11): show such a reading with its time, never as "now"


def confident(r):
    return ((r.get("k", 0) >= read_cams.SHOW_K or r.get("_two")) and r.get("s") in SEV
            and r.get("u") in ("ok", None))


def two_readers(r):
    """Q22 (owner D22): Sonnet unsure (k < SHOW_K) but Sonnet and Opus both see snow on the lanes -> shown as the milder
    of the two answers (some snow vs snow-covered), marked _two. Bare never comes from this rule."""
    if float(r.get("k") or 0) < read_cams.SHOW_K and read_cams.two_say_snow(r):
        r["s"], r["_two"] = min((r["s"], r["o"]), key=lambda x: SEV[x]), True
    return r


def sun_up(p, when):
    import bakeoff
    return bakeoff.sun_elevation(p["lat"], p["lon"], when) >= read_cams.MIN_SUN


def camread_html(p, rows, cams, fetched, tz, credit):
    """Pass-level "What the cameras show" block and a caption line per camera. rows: this pass's readings, oldest first."""
    hm = lambda t: t.astimezone(tz).strftime("%-I:%M %p")
    titles = {c["cam"]: c["title"] for c in cams}
    latest = {}
    for r in rows:
        latest[r["c"]] = r
    now_rows = [r for r in latest.values() if (fetched - r["_t"]).total_seconds() <= CURRENT]
    dark = not sun_up(p, fetched)
    caps = {}
    for c in cams:
        r = latest.get(c["cam"])
        if r and (fetched - r["_t"]).total_seconds() <= CALM and confident(r):  # an unsure reading gets no caption: 'can't tell'
            caps[c["cam"]] = f"Our reading at {hm(r['_t'])}: {LANE_WORDS[r['s']]}"  # under a clear daylight photo read as broken (12-29)
        elif dark and c["cam"] in p.get("read_cams", read_cams.READ_CAMS) and not old_cls(c, fetched):  # Q38: cameras we never read get no caption
            caps[c["cam"]] = "Too dark for our reading"  # an old image is not read because it is old: its age line says so
            # (Lolo Pass 2026-12-29: a photo stuck since 8:25 AM, daylight, captioned 'Too dark' at midnight)
    sure = [r for r in now_rows if confident(r)]
    lines = []
    if sure:
        worst = max(sure, key=lambda r: SEV[r["s"]])
        best = min(sure, key=lambda r: SEV[r["s"]])
        cls = "is-snowice" if SEV[worst["s"]] else "is-clear"
        head = f"Cameras show {LANE_WORDS[worst['s']]}"
        if SEV[worst["s"]] != SEV[best["s"]]:
            lines.append(f"{titles.get(worst['c'], 'One camera')}: {LANE_WORDS[worst['s']]}; "
                         f"{titles.get(best['c'], 'the other')}: {LANE_WORDS[best['s']]}.")
        cl = [r.get("cl") for r in sure if r.get("cl") in CL_WORDS and not r.get("_two")]
        if cl:
            lines.append(CL_WORDS[max(cl, key=["vis", "part", "hid"].index)] + ".")
        if worst.get("_two"):
            lines.append("Two of our readers agree on snow.")
        if worst.get("ms"):  # D33: the student's own snow call
            lines.append("From our own image model, without a second check. On snow it is right about 4 times in 5.")
        one = {r["c"] for r in sure}
        src = (f"from the {titles[next(iter(one))].split(': ', 1)[-1]} camera" if len(one) == 1 and len(cams) > 1
               and next(iter(one)) in titles else "from the latest images")  # Q21c: calm passes read one camera
        read_at = f"Read at {hm(max(r['_t'] for r in sure))} {src}. "
    else:
        read_at = ""
        cls = "is-unknown"
        read_set = [c for c in cams if c["cam"] in p.get("read_cams", read_cams.READ_CAMS)]
        stuck = bool(read_set) and all(old_cls(c, fetched) for c in read_set)  # day or night: old images are why we don't read
        head = ("No camera image to read right now" if not cams else
                "Too dark for a camera reading" if dark and not stuck else "Can’t tell from cameras right now")
        clear = [r for r in rows if confident(r)]
        recent = [r for r in latest.values() if confident(r) and (fetched - r["_t"]).total_seconds() <= CALM]
        if recent and not dark:
            w = max(recent, key=lambda r: SEV[r["s"]])
            t = max(r["_t"] for r in recent)
            cls = "is-snowice" if SEV[w["s"]] else "is-clear"
            head = f"Cameras at {hm(t)}: {LANE_WORDS[w['s']]}"
            if w.get("_two"):
                lines.append("Two of our readers agree on snow.")
            if w.get("ms"):
                lines.append("From our own image model, without a second check. On snow it is right about 4 times in 5.")
            if len({r["c"] for r in recent}) == 1 and len(cams) > 1 and recent[0]["c"] in titles:
                lines.append(f"From the {titles[recent[0]['c']].split(': ', 1)[-1]} camera.")
            lines.append("When it’s calm we read one camera about every 3 hours; both hourly when snow is forecast or seen."
                         if len(cams) > 1 else
                         "When it’s calm we read the camera about every 3 hours; hourly when snow is forecast or seen.")
        elif clear:
            r = clear[-1]
            lines.append(f"Last clear look: {hm(r['_t'])}{'' if r['_t'].astimezone(tz).date() == fetched.astimezone(tz).date() else ' yesterday'}, "
                         f"{LANE_WORDS[r['s']]}.")
        if stuck:  # read_cams never reads an old image: say why there is no reading
            lines.append(f"The newest image we get is more than {OLD_IMG_MIN} minutes old, so we don’t read it."
                         if len(read_set) == 1 else
                         f"The newest images we get are more than {OLD_IMG_MIN} minutes old, so we don’t read them.")
        if dark and cams and not stuck:  # old images: no promise of a reading at first light (reviewer P3 2026-12-29)
            lines.append("Next reading after first light.")
    # trend, for drivers arriving later
    groups = {}
    for r in rows:
        groups.setdefault(r["t"], []).append(r)
    order = sorted(groups.values(), key=lambda g: g[0]["_t"])
    if order and any(r.get("f") == "y" for r in order[-1]) and (fetched - order[-1][0]["_t"]).total_seconds() <= CURRENT:
        start = order[-1][0]["_t"]
        for g in reversed(order[:-1]):
            if any(r.get("f") == "y" for r in g):
                start = g[0]["_t"]
            else:
                break
        lines.append(f"Snow seen falling {'since' if start < order[-1][0]['_t'] else 'at'} {hm(start)}.")
    recent = [(g[0]["_t"], max(SEV[r["s"]] for r in g if confident(r))) for g in order
              if any(confident(r) for r in g) and (fetched - g[0]["_t"]).total_seconds() <= 3 * 3600]
    if len(recent) >= 2 and sure:
        (t0, a), (t1, z) = recent[0], recent[-1]
        names = {0: "bare", 1: "some snow", 2: "snow-covered"}
        if z > a:
            lines.append(f"Getting worse: {names[a]} at {hm(t0)}, {names[z]} now.")
        elif z < a:
            lines.append(f"Improving: {names[a]} at {hm(t0)}, {names[z]} now.")
        else:
            lines.append(f"No change in the lanes since {hm(t0)}.")
    if not rows and not dark:
        return "", caps
    body = "".join(f"<li>{e(x)}</li>" for x in lines)
    ul = f'<ul class="camread__lines">{body}</ul>' if body else ""
    block = (f'<section data-nosnippet class="camread {cls}" aria-label="What the cameras show"><h2 class="camread__ask">What the cameras show</h2>'
             f'<p class="camread__label">{e(head)}</p>{ul}'
             f'<p class="camread__meta">{read_at}Our reading of the {e(credit)} camera images, checked every 1 to 3 hours in '
             f'daylight. Not an official report. We only give an answer when the reading is clear.</p></section>')
    return block, caps


def cam_runs(reads, t0, t1):
    """Runs of the same camera answer for the history list: (start, end, status class, words, reading row whose image
    stands for the run: the worst confident camera at the run's newest reading). Can't-tell runs are skipped."""
    groups = {}
    for r in reads:
        if t0 <= r["_t"] <= t1:
            groups.setdefault(r["t"], []).append(r)
    runs = []
    for g in sorted(groups.values(), key=lambda g: g[0]["_t"]):
        sure = [r for r in g if confident(r)]
        if not sure:
            continue
        w = max(sure, key=lambda r: SEV[r["s"]])
        cls, words = ("is-snowice" if SEV[w["s"]] else "is-clear"), LANE_WORDS[w["s"]]
        t = g[0]["_t"]
        if runs and runs[-1][3] == words and (t - runs[-1][1]).total_seconds() <= 4 * 3600:
            runs[-1][1], runs[-1][4] = t, w  # the run's picture is its newest reading (Q17)
        else:
            runs.append([t, t, cls, words, w])
    return runs


def cam_strip_html(reads, t0, t1):
    """The "Cameras" row of the 24 h history (Q13): our readings on the same time axis as the official strip.

    Each reading run colours until the next one (at most CURRENT later): green = bare lanes, red = snow or ice on the
    lanes (worst confident camera), grey = can't tell. Dark hours and missing readings stay blank. Returns
    (strip html, note html); both empty when there is no reading in the window.
    """
    groups = {}
    for r in reads:
        if t0 <= r["_t"] <= t1:
            groups.setdefault(r["t"], []).append(r)
    order = sorted(groups.values(), key=lambda g: g[0]["_t"])
    if not order:
        return "", ""
    total = max((t1 - t0).total_seconds(), 1)
    segs, prev_end, n = [], t0, {"is-clear": 0, "is-snowice": 0, "is-unknown": 0}
    for i, g in enumerate(order):
        a = g[0]["_t"]
        nxt = order[i + 1][0]["_t"] if i + 1 < len(order) else t1
        end = min(nxt if (nxt - a).total_seconds() <= CURRENT else a + timedelta(seconds=CURRENT), t1)
        sure = [r for r in g if confident(r)]
        cls = ("is-snowice" if max(SEV[r["s"]] for r in sure) else "is-clear") if sure else "is-unknown"
        n[cls] += 1
        if (a - prev_end).total_seconds() > 0:
            segs.append(f'<span class="history__gap" style="flex-grow:{(a - prev_end).total_seconds() / total:.4f}"></span>')
        segs.append(f'<span class="{cls}" style="flex-grow:{max((end - a).total_seconds(), 60) / total:.4f}"></span>')
        prev_end = end
    if (t1 - prev_end).total_seconds() > 0:
        segs.append(f'<span class="history__gap" style="flex-grow:{(t1 - prev_end).total_seconds() / total:.4f}"></span>')
    row = (f'<p class="history__row-label" aria-hidden="true">Cameras (our reading)</p>'
           f'<div class="history__strip" aria-hidden="true">{"".join(segs)}</div>')
    counts = ", ".join(f"{w} {k}" for k, w in ((n["is-clear"], "bare lanes"), (n["is-snowice"], "snow or ice"),
                                                (n["is-unknown"], "can\u2019t tell")) if k)
    note = (f'<p class="note">Cameras row: our reading of the camera images every 1 to 3 hours in daylight, not an official report. '
            f'Green is bare lanes, red is snow or ice on the lanes, grey is can\u2019t tell; blank is dark or no reading. '
            f'Readings shown: {counts}.</p>')
    return row, note


def jpeg_size(path):
    """(width, height) from a JPEG's SOF marker, or (None, None)."""
    try:
        with open(path, "rb") as f:
            b = f.read()
        i = 2
        while i + 9 < len(b):
            if b[i] != 0xFF:
                i += 1
                continue
            m, n = b[i + 1], int.from_bytes(b[i + 2:i + 4], "big")
            if m in (0xC0, 0xC1, 0xC2):
                return int.from_bytes(b[i + 7:i + 9], "big"), int.from_bytes(b[i + 5:i + 7], "big")
            i += 2 + n
    except OSError:
        pass
    return None, None


def history_thumbs(reads_by_pass, fetched):
    """Q17: make sure the pictures behind the newest camera-reading runs are local (downloads the missing ones)."""
    rels = []
    for slug, rows in reads_by_pass.items():
        runs = cam_runs(rows, fetched - timedelta(hours=24), fetched)
        rels += [read_cams.thumb_rel(rep["_t"], slug, rep["c"]) for *_, rep in runs[-THUMBS_MAX:]]
    try:
        n = read_cams.fetch_thumbs(rels)
        print(f"thumbs: {n} of {len(rels)} history pictures available")
    except Exception as ex:  # no huggingface_hub locally, HF down: pages build without pictures
        print("thumbs skipped:", type(ex).__name__)


def thumb_maker(p, name):
    """Returns thumb(reading row) for history_html: copies the local thumbnail into the site, or None if there is none."""
    def thumb(rep):
        rel = read_cams.thumb_rel(rep["_t"], p["slug"], rep["c"])
        src = os.path.join(read_cams.THUMBS, rel)
        if not os.path.exists(src):
            return None
        t = rep["_t"].astimezone(timezone.utc)
        out = f'/cams/{p["slug"]}/past/{t:%Y-%m-%d-%H%M}-{rep["c"]}.jpg'
        os.makedirs(os.path.dirname(os.path.join(SITE, out.lstrip("/"))), exist_ok=True)
        shutil.copy(src, os.path.join(SITE, out.lstrip("/")))
        w, h = jpeg_size(src)
        cams = p.get("cams", [])
        cam = cams[rep["c"]]["title"] if isinstance(rep.get("c"), int) and rep["c"] < len(cams) else "camera"
        when = rep["_t"].astimezone(ZoneInfo(p.get("tz", "America/Los_Angeles"))).strftime("%-I:%M %p")
        return out, w, h, f"{name} webcam image at {when}, {cam}"
    return thumb


WEBCAM_FRESH = 45 * 60  # Q38 run 2b: a webcam-page caption older than this (s) no longer describes the image shown


def webcam_caps(p, rows, cams, fetched, tz, caps):
    """Q38 run 2b: captions for the webcam-page cameras `read` never reads, from the student-only rows in
    readings/webcam-<date>.jsonl (read_cams.webcam). They never feed the pass-level 'What the cameras show' block."""
    hm = lambda t: t.astimezone(tz).strftime("%-I:%M %p")
    latest = {}
    for r in rows:
        latest[r["c"]] = r
    dark = not sun_up(p, fetched)
    for c in cams:
        if c["cam"] in caps or c["cam"] in p.get("read_cams", read_cams.READ_CAMS):
            continue
        r = latest.get(c["cam"])
        if r and 0 <= (fetched - r["_t"]).total_seconds() <= WEBCAM_FRESH and confident(r):  # an unsure reading gets no caption ('can't
            caps[c["cam"]] = f"Our reading at {hm(r['_t'])}: {LANE_WORDS[r['s']]}"  # tell' under every clear daylight photo read as broken, 12-29)
        elif dark and not old_cls(c, fetched):  # an old image: its age line says why there is no reading
            caps[c["cam"]] = "Too dark for our reading"
    return caps


def cap_line(caps, c):
    return f'<span class="cam__reading">{e(caps[c["cam"]])}</span>' if c["cam"] in caps else ""


def mp_words(c, ref_mp, sides, anchor="the summit"):
    """'6.8 mi west of the summit' from mileposts (road miles along the route); within 0.5 mi: 'at the summit'.
    A pass page that is not a summit ("summit": false, e.g. Government Camp) measures from the place instead."""
    if c.get("mp") is None or ref_mp is None:
        return ""
    d = c["mp"] - ref_mp
    if abs(d) <= 0.5:
        return f"at {anchor}"
    return f"{abs(d):.1f} mi {sides[0] if d < 0 else sides[1]} of {anchor}"


def cam_alt(name, route, c):
    place = c["title"].split(":", 1)[-1].strip() if ":" in c["title"] else c["title"]
    return (f"{name} webcam: {route} at milepost {c['mp']:g}, {place}" if c.get("mp") is not None
            else f"{name} webcam: {c['title']}")


def webcam_fig(c, i, name, route, fetched, checked, tz, caps, credit, ref_mp=None, sides=("west", "east"), lead=False,
               anchor="the summit"):
    """One camera card for the webcam-first pass pages (Q38): image, place + milepost, agency image time and age,
    our reading when we have one, and the link to the agency's newest image."""
    when, old = cam_when(c, fetched, checked, tz), old_cls(c, fetched)
    where = mp_words(c, ref_mp, sides, anchor)
    cls = "cam" + (" cam--lead" if lead else "") + old
    return (f'<figure class="{cls}"><img src="{c["site_url"]}" alt="{e(cam_alt(name, route, c))}" '
            f'width="640" height="480" {LAZY if i and not lead else ""}decoding="async">'
            f'<figcaption data-nosnippet><span class="cam__title">{e(c["title"])}</span>'
            f'{f"<span>{e(where)}</span>" if where else ""}{when}'
            f'{cap_line(caps, c)}<a class="cam__live" href="{e(c["url"])}" rel="noopener">{e(live_words(c, c.get("by_short") or credit))}</a>'
            f'</figcaption></figure>')


STUCK_LEAD_H = 6  # a summit camera whose newest picture is at least this old gives up the top of its page


def stuck_lead(lead, rest, fetched):
    """The lead camera's image time when its picture is STUCK_LEAD_H hours old or more (its agency's own time, or since when
    it has sent us the same photo) while another camera of the pass is current; else None. UDOT's Solitude camera kept
    sending one night photo stamped 12/17 and led Big Cottonwood Canyon's page, greyed, 'at least 57 h old' in daylight
    (2026-12-28), with Silver Fork's current image below the forecast. A D37b copy (stale_t) has its own note."""
    if not lead or lead.get("stale_t"):
        return None
    t, exact = image_time(lead)
    if not t or fetched - t < timedelta(hours=STUCK_LEAD_H):
        return None
    if not any(not c.get("stale_t") and not old_image(c, fetched) for c in rest):
        return None
    return t, exact


def same_stuck_photo(stuck, dl):
    """True when the 'last daylight view' (last_daylight item: url, w, h, t, has_lm) is the stuck lead's own photo, so the
    page leaves it out after saying it doesn't show that picture. t is the agency's image time when it sends one (then the
    stuck photo has the same time) or the run that copied it (then any copy since we first got the photo); a minute's slack.
    An older, different daylight photo still shows with its own time. Before 2026-12-28 an agency-timed stuck lead kept its
    daylight copy (reviewer P3 on 45705eb)."""
    return bool(stuck and dl and dl[3] >= stuck[0] - timedelta(minutes=1))


def stuck_note(stuck, lead_word, credit, url, tz, fetched, k=2):
    """The note in a stuck lead camera's place: since when, and the agency's newest image (it may come back any check)."""
    t, exact = stuck
    at = t.astimezone(tz)
    day = "" if at.date() == fetched.astimezone(tz).date() else at.strftime(", %b %-d")
    when = (f"’s newest image is from {at.strftime('%-I:%M %p %Z')}{day}" if exact else
            f" has sent us the same picture since {at.strftime('%-I:%M %p %Z')}{day}")
    return (f'<p class="note">{e(credit)}’s {e(lead_word)} camera{when}, so we don’t show it; {"the camera below is newer" if k == 1 else "a newer camera is below"}. '
            f'<a href="{e(url)}" rel="noopener">See {e(credit)}’s newest {e(lead_word)} image</a></p>')


# Q46 / OWNER D64 (docs/plan/pass-page-simpler.md): the simpler pass page, on every webcam pass page.
SIMPLE = os.environ.get("CN_SIMPLE", "1") == "1"  # released 2026-12-29 (CN_SIMPLE=0 builds the old layout)
PICK_FRESH_MIN = 15  # a config "pick" ranks views only this fresh (one 15-minute build later still under OLD_IMG_MIN)
STRIP_CAMS = 3  # small photos beside the newest summit photo; the rest are in the 'All cameras' fold


def fold(fid, title, inner, is_open=False):
    """One closed-by-default section (native <details>: text and links stay in the HTML, keyboard and no-JS work)."""
    if not inner:
        return ""
    return (f'<details class="fold" id="{fid}"{" open" if is_open else ""}><summary class="fold__title">{title}</summary>'
            f'<div class="fold__body">{inner}</div></details>')


def report_fold_title(p, nxt):
    """The report fold's name: a pass whose agency's report we don't carry (NOT_CARRIED, Teton Pass) never says
    'Official road report in full' under a box that says we don't carry it (Q46 P3)."""
    if p["state"] in NOT_CARRIED:
        return f"Where to find {e(DOT_NAMES[p['state']][0])}\u2019s report" + (", and the road up" if nxt else "")
    return "Official road report in full"


def drop_h2(h):
    """A block's own leading <h2> (the fold's summary names it)."""
    return re.sub(r"^\s*<h2[^>]*>.*?</h2>", "", h or "", count=1, flags=re.S)


def small_when(c, fetched, tz):
    """The short age line under a small strip photo: '12 min old' (agency's image time), 'our copy, 3:05 PM' (our D37b copy) or
    '' when the agency sends no image time (Idaho 511, Iowa DOT, UDOT, AZ511): untimed_note() then says it once under the photos."""
    t, exact = image_time(c)
    if c.get("stale_t") and not c.get("lm"):
        return f'<span>our copy, {c["stale_t"].astimezone(tz).strftime("%-I:%M %p") if hasattr(c["stale_t"], "astimezone") else ""}</span>'
    if not t or not (exact or old_image(c, fetched)):
        return ""
    mins = max(0, int((fetched - t).total_seconds() // 60))
    ago = f"{mins} min old" if mins < 60 else f"{mins // 60} h {mins % 60} min old"
    return f'<span data-img="{t.isoformat()}">{ago}</span>'


def view_labels(near, label, here):
    """The small photos' captions without the place every one of them repeats (Q46 P3; live Lookout Pass 2026-12-31:
    'Lookout Pass, looking west' / ', roadway' / ', looking east' under the Lookout Pass photo -> 'Looking west', 'Roadway',
    'Looking east'; Lost Trail 'Second view'). Only when every caption is '<S>, <view>' with one S that is the big photo's
    place (here: lower-case names; the page's name only with no photo on top) and the views differ; else label unchanged.
    Alt text keeps the full name."""
    parts = [label(c).split(", ", 1) for c in near]
    if (len(parts) < 1 or any(len(x) != 2 or not x[1].strip() for x in parts) or len({x[0].lower() for x in parts}) != 1
            or parts[0][0].lower() not in here or len({x[1].lower() for x in parts}) < len(parts)):
        return label
    short = {id(c): x[1][:1].upper() + x[1][1:] for c, x in zip(near, parts)}
    return lambda c: short.get(id(c)) or label(c)


def untimed(c, fetched):
    """A small photo small_when() gives no time because its agency gives none (no 'lm'): never our D37b copy, never a timed
    agency's re-stamped repeat (reviewer P3: the note would call a timed agency untimed)."""
    t, exact = image_time(c)
    return not c.get("lm") and not c.get("stale_t") and (not t or not (exact or old_image(c, fetched)))


# Agencies whose images come with no image time (no Last-Modified), by image host: untimed_note() names them. Their photos
# carry a time printed on the image (read 2026-12-31: Iowa DOT '12/31/2026 02:05:24', Idaho 511 '2026-12-31 00:20:58', UDOT
# '01:06 AM 12/31/2026', AZ511 '12/31/2026 00:19:02'), so the note never says they have no time at all.
UNTIMED_BY = {"511.idaho.gov": "Idaho 511", "atmsqf.iowadot.gov": "Iowa DOT", "www.udottraffic.utah.gov": "UDOT",
              "udottraffic.utah.gov": "UDOT", "az511.com": "AZ511", "www.az511.com": "AZ511"}


def untimed_by(c):
    """The agency of an untimed photo: its own 'by' (another agency's camera on a pass page), else its image host; '' unknown."""
    host = re.sub(r"^https?://([^/:]+).*", r"\1", c.get("url") or "", flags=re.S).lower()
    return c.get("by_short") or UNTIMED_BY.get(host, "")


def untimed_note(near, fetched, tz):
    """One sentence under the small photos when some carry no time (Q46 P3, live 2026-12-31: Idaho 511, Iowa DOT, UDOT and
    AZ511 photos showed none, the first images of their road pages): when we checked, as the large card's 'checked <time>'.
    Not under each photo: 'checked 12:20 AM' wrapped to two lines in the 3-column strip at 390 px. Names the agency (reviewer
    P3: 'the agency' on a two-agency strip) and allows for the time printed on the photo (Q46 P3: 'gives no image time' under
    a photo stamped '2026-12-31 00:20:58')."""
    no_t = [c for c in near if untimed(c, fetched)]
    if not no_t:
        return ""
    at = fetched.astimezone(tz).strftime("%-I:%M %p %Z")
    who = list(dict.fromkeys(untimed_by(c) for c in no_t))
    if "" in who:  # an agency we cannot name: the old words
        who, verb = (("their agencies", "send") if len(no_t) > 1 and len(who) > 1 else
                     ("the agency" if len(no_t) == len(near) else "their agency", "sends"))
    else:
        who, verb = (who[0] if len(who) == 1 else ", ".join(who[:-1]) + " and " + who[-1]), ("sends" if len(who) == 1 else "send")
        who = e(who)
    tail = f"{who} {verb} no image time apart from any printed on the {'photo' if len(no_t) == 1 else 'photos'}."
    if len(no_t) == len(near):
        return f" <span data-nosnippet>{'This photo is' if len(no_t) == 1 else 'These photos are'} from our check at {at}; {tail}</span>"
    return f" <span data-nosnippet>Photos with no time under them are from our check at {at}; {tail}</span>"


def small_cams_html(near, n_all, name, route, fetched, tz, label, credit_line, aria="", eager=0):
    """Up to STRIP_CAMS small photos under the newest one, then 'See all N cameras' (opens the fold). eager: how many of the
    first photos load at once (a road page's strip is its first image)."""
    if not near:
        return ""
    figs = "".join(
        f'<li><figure class="cam cam--small{old_cls(c, fetched)}"><a href="#cams"><img src="{c["site_url"]}" alt="{e(cam_alt(name, route, c))}" '
        f'width="640" height="480" {"" if i < eager else LAZY}decoding="async"></a>'
        f'<figcaption data-nosnippet><span class="cam__title">{e(label(c))}</span>{small_when(c, fetched, tz)}</figcaption></figure></li>'
        for i, c in enumerate(near))
    return (f'<section class="camstrip" aria-label="{e(aria or f"More {name} cameras")}"><ul class="camstrip__list">{figs}</ul>'
            f'<p class="camstrip__all"><a href="#cams">See all {n_all} cameras</a> <span class="note">{credit_line}{untimed_note(near, fetched, tz)}</span></p></section>')


def weather_now_html(nws, p, now, tz, name, place="the pass", there="at the top", spot="for this spot"):
    """Weather in short (Q46): the alert or biggest hazard of the next 12 hours (outlook()'s own label, an alert first), the
    other alerts in effect and the snow or ice sentence under an alert, then the next two NWS periods. The rest of the card
    is in the forecast fold. place/there/spot: a Caltrans area page's forecast point (its spot, 'there'), as its outlook card."""
    o = outlook(nws, p["elev_ft"], now, tz, place, there)
    periods = (nws.get("periods") or [])[:2]
    cells = "".join(
        f'<div class="forecast__period"><div class="forecast__name">{e(x["name"])}</div>{fc_temp(x)}'
        f'<div class="forecast__text">{e(x["shortForecast"])}</div>{snow_note(x)}</div>' for x in periods)
    two = f'<div class="forecast forecast--two">{cells}</div>' if cells else ""
    head = f'<section data-nosnippet class="weather-now" aria-labelledby="weather-h"><h2 id="weather-h">{e(name)} weather</h2>'
    if not o:  # the 'did not load' note with the NWS link, and the periods when they came
        return (head + outlook_html(nws, p, now, tz, place, there, spot=spot) + two
                + (f'<p class="note">National Weather Service forecast{"" if spot == "for this spot" else " " + e(spot)}. A forecast, not a road report. '
                   f'<a href="#forecast">Full forecast</a></p>' if two else "")
                + "</section>")
    label, lines, updated = o
    words, _ = alert_words(nws, now, tz, p["elev_ft"])
    alerts = {w + "." for w in words[1:]}
    key = [x for x in lines if x in alerts]
    if words and label == words[0]:  # an alert heads it: the new snow or ice sentence follows
        key += [x for x in lines if x not in alerts and re.search(r"new snow|can ice|[Ff]reezing rain", x)][:1]
    key += [x for x in lines if x.startswith((LATER, AHEAD))][:1]
    if not any("of new snow" in x for x in [label] + key):
        # Q46 P2: no amount for these hours, snow just after them: the card says when, before NWS's 'Tonight: ... Snow Likely'
        key += [x for x in lines if x.startswith(AFTER)][:1]
    said = {}
    for w, text in [x for part in alerts_at(nws, now, tz, p["elev_ft"]) for x in part]:
        said.setdefault(w, text)
    q = said.get(label)
    when = f', updated {old_time(updated, now, tz)}' if updated else ""
    return (head + f'<div class="outlook outlook--now"><p class="outlook__ask">Next {OUTLOOK_HOURS} hours</p><p class="outlook__label">{e(label)}</p>'
            + (f'<p class="outlook__said">NWS, for the whole alert area: “{e(q)}”</p>' if q else "")
            + (f'<ul class="outlook__lines">{"".join(f"<li>{e(x)}</li>" for x in key)}</ul>' if key else "")
            + '</div>'
            + two
            + f'<p class="note">National Weather Service forecast{"" if spot == "for this spot" else " " + e(spot)}{e(when)}. A forecast, not a road report. '
              f'<a href="#forecast">Full forecast</a></p></section>')


def warn_line(nws, p, now, tz):
    """Q46 (owner check 2026-12-29: Donner under a Blizzard Warning showed it first ~1,160 px down): the NWS warnings in effect or
    starting within OUTLOOK_HOURS that cover the pass itself, name and time as the weather part says them, linked to it. Not a
    watch, advisory or statement; not one NWS limits to heights the pass is not at; not a backcountry (avalanche) one. HTML or ''."""
    try:
        # every alert, not the weather part's 3: NWS ranks watches and backcountry avalanche warnings as high as a warning, and
        # they sort first by name ("Avalanche", "High Wind Watch"), so a 4th, the Winter Storm Warning, fell off (Q46 P3)
        words = alert_words(nws, now, tz, p["elev_ft"], cap=None)[0]
    except Exception:
        return ""
    warn = [w for w in words if re.match(r"NWS .*\bWarning\b", w) and "(backcountry)" not in w
            and not re.search(r"\bWarning (?:above|below|between) [\d,]+ ", w)]
    return f'<a href="#weather-h">{e("; ".join(warn))}</a>' if warn else ""


def report_more(st, level, state):
    """Q46: one line each for what only the full report (now a closed fold) shows: Caltrans's planned full closures and lane
    closures now, the agency's other alerts on the road, other restrictions, an ODOT report past its expiry. Never a closure
    the status line already names (alerts_top)."""
    if not st:
        return []
    out = []
    lcs = st.get("lcs") or {}
    if planned := lcs.get("planned"):
        x = planned[0]
        out.append(f"Full closure planned from {hm(x['start'], TZ)}{'' if x['start'] > REPORTS.fetched else ' (not marked as started)'}: {closure_line(x, lcs, False)}"
                   + (f" ({len(planned) - 1} more)" if len(planned) > 1 else "") + ".")
    if (now := [x for x in lcs.get("now") or [] if x["rank"]]) and not shut_words(st):
        out.append(f"Caltrans lists {count_of(len(now), 'lane closure')} on this stretch now.")
    if alerts_html(st):
        found = alerts_of(st)
        out.append(f"{'More ' if alerts_top(st) else ''}{found['dot']} alerts on this road (crashes, closures or work).")
    try:
        other = answers(st, level, state)[1]
    except Exception:
        other = []
    if other:
        out.append(f"The full report has more from {DOT_NAMES[state][0]}: {', '.join(dict.fromkeys((d or 'restrictions').lower() for d, _ in other))}.")
    if st.get("expired"):
        out.append("ODOT marks this report as past its expiry time, so trust the cameras more.")
    return out


def simple_pass_body(*, p, name, one, trail, st, level, tz, ans, last, late, nxt, lead, rest, stuck, stuck_cam, lead_html,
                     none_html, miss, fetched, checked, caps, short_credit, credit, ref_mp, sides, anchor, lead_word, daylight, strip,
                     nws, now_utc, camread, summit, dot_name, dot_link, hist, rules, ski_part, place, site, one_place, span, dark=True):
    """Q46 layout: name + road; status box; newest photo with its time and our reading; up to 3 more small photos; weather
    (alert first, next 12 hours, next two periods); then closed folds; nearby passes. Every fact is the old page's own."""
    cur = lambda c: not c.get("stale_t") and not old_image(c, fetched)
    dist = lambda c: abs(c["mp"] - ref_mp) if c.get("mp") is not None and ref_mp is not None else 1e9
    newest = lambda c: -((image_time(c)[0] or datetime.min.replace(tzinfo=timezone.utc)).timestamp())
    # equally near (one weather station's views): the config's "pick" order (lower first: the view showing the most road; Lookout's
    # MDT close-up 'roadway' led by being newest, owner check 2026-12-29), then newest first
    pick = lambda c: (int(p["cams"][c["cam"]].get("pick", 99)) if isinstance(c.get("cam"), int) and c["cam"] < len(p["cams"]) else 99)
    # the pick only among views at most PICK_FRESH_MIN old: an older picked view turned 'Old image' on top before the next build
    # (live 2026-12-29 15:5xZ: MDT's 'looking west' 29 min old at the build, 38 min when read)
    fresh = lambda c: bool(image_time(c)[0]) and fetched - image_time(c)[0] <= timedelta(minutes=PICK_FRESH_MIN)
    pool = sorted(rest, key=lambda c: (not cur(c), dist(c), not fresh(c), pick(c), newest(c)))
    big_html, big = lead_html, lead
    # an old copy of the summit camera (D37b: Idaho 511 refusing us) gives up the top to a current camera of the same pass and
    # joins the small photos (Lookout Pass: MDT's Montana-side cameras, 2026-12-29); a missing one keeps its note above it
    copy = lead is not None and bool(lead.get("stale_t")) and not stuck
    if (stuck or lead is None or copy) and pool and cur(pool[0]):  # the nearest current camera large
        big = pool[0]
        fig = webcam_fig(big, 0, name, p["route"], fetched, checked, tz, caps, short_credit, ref_mp, sides, True, anchor)
        # 'no usable image from the summit camera' right above a summit photo read as a contradiction; the agency's own
        # 'unavailable' card keeps its words. Where the big camera is: by milepost, the same place as the summit camera, or its title.
        if lead is None and not stuck and "currently unavailable" not in lead_html:
            q0 = p["cams"][(p.get("webcam") or {}).get("lead", 0)]
            by = f"{e(big['by_short'])}’s" if big.get("by_short") else "another"
            at = (e(mp_words(big, ref_mp, sides, anchor)) if mp_words(big, ref_mp, sides, anchor) else
                  f"at {e(anchor)}" if site(big).lower() == site(q0).lower() else f"elsewhere on the road: {e(big['title'])}")
            lead_html = (f'<p class="note">No image from {e(short_credit)}’s {e(lead_word)} camera this check '
                         f'(<a href="{e(q0["image"])}" rel="noopener">its newest image</a>). Below: {by} camera {at}.</p>')
        big_html = fig if copy else lead_html + fig
    else:
        copy = False
    others = [c for c in ([lead] if copy else []) + rest if c is not big]
    near = sorted(sorted(others, key=lambda c: (not cur(c), dist(c), not fresh(c), pick(c), newest(c)))[:STRIP_CAMS],
                  key=lambda c: (c.get("mp") is None, c.get("mp") or 0))
    n_all = len(p["cams"])
    names = [site(c) for c in near] + ([site(big)] if big else [])
    label = site if len(set(names)) == len(names) else place
    if len({label(c) for c in near}) < len(near):
        label = lambda c: c["title"]
    # the big photo's own place only: under a photo from elsewhere (summit views old, Bozeman's 'Bozeman, looking east') the views
    # keep their place; with no photo on top, the page's name
    label = view_labels(near, label, {site(big).lower()} if big else {name.lower()})
    credit_line = cam_credit(credit, copied=True)
    strip_sec = "" if none_html or one else small_cams_html(near, n_all, name, p["route"], fetched, tz, label, credit_line)
    # every camera old (Lolo Pass 2026-12-29: both Idaho 511 views the same daylight photo for 16 h): the summit photo still leads,
    # so its own daylight copy is not offered again as 'the last daylight photo'
    frozen = stuck or (image_time(big) if big is not None and big is lead and old_cls(big, fetched) and not big.get("stale_t") else None)
    dl = None if same_stuck_photo(frozen, daylight) else daylight
    if dl and not dark and big is not None:  # by day only a page with no photo on top gets our last copy (no_photo_slugs)
        dl = None
    strip_now = stuck[0] if stuck else image_time(lead)[0] if lead else None
    photos = (daylight_html(dl, name, short_credit, tz, fetched, lead_word, dark)
              + strip_html(strip, name, short_credit, tz, strip_now, lead_word, fetched))
    photos_title = photos_fold_title(dl, dark, strip_hours(strip, strip_now, fetched))
    # no photo on top (Idaho 511 refusing us and our copy over 3 h old, Lolo/Lost Trail/Fourth of July): point to our last one
    night = (f'<p class="note"><a href="#photos">See the last daylight photo</a></p>' if dl and big else
             f'<p class="note"><a href="#photos">See our last {"daylight " if dark else ""}photo from the {e(lead_word)} camera</a>, '
             f'{e(daylight_ago(dl, tz, fetched))}. It shows the road then, not now.</p>' if dl else "")
    grid = "".join(webcam_fig(c, i + 1, name, p["route"], fetched, checked, tz, caps, short_credit, ref_mp, sides, anchor=anchor)
                   for i, c in enumerate(others))
    cams_inner = ""
    if not none_html and not one and not others and miss:
        # every other camera missing this check (Lolo, Stage Road 2026-12-31): the fold said '0 more Idaho 511 cameras on US 12';
        # like the old layout, only name the missing ones and link the agency's newest images
        cams_inner = f'<p class="note">{f"The {e(lead_word)} camera is above. " if lead and not copy else ""}{miss}</p>'
    elif not none_html and not one:
        k = len(others)
        shown = [c for c in [lead, *rest] if c]  # whose images the fold shows: the pass's own agency only if one of its own is there
        pubs = shown_pubs(short_credit, shown)
        cams_inner = (f'<p class="note">{k} more {e(pubs[0]) + " " if len(pubs) == 1 else ""}camera{"" if k == 1 else "s"} on {e(p["route"])}'
                      f'{" in road order" if span.startswith("from") else ""}{" " + e(span) if span and not stuck else ""}'
                      f'{f"; {e(lead_word)} camera above" if lead and not copy else ""}. '
                      f'{image_time_words(pubs, shown)}'
                      f'; images more than {OLD_IMG_MIN} minutes old are greyed.{" " + miss if miss else ""}</p>'
                      + (f'<div class="cams">{grid}</div>' if grid else "")) if (grid or miss) else ""
    chains_on = chain_key(ans.get("Chains?")) in ("Required", "Required for some vehicles", "Advised", "Traction tires required")
    owners = "".join(f" The {e(place(c))} camera belongs to {e(c['owner'])}; {e(short_credit)} shows it on its site."
                     for c in ([lead or stuck_cam] if lead or stuck_cam else []) + rest if c.get("owner"))
    about = (f'<p>{e(pass_fact(p, name))}</p>'
             f'<dl class="facts"><dt>{"Summit elevation" if summit else "Elevation"}</dt><dd>{p["elev_ft"]:,} ft</dd>'
             f'<dt>Highway</dt><dd>{e(p["route"])}, {STATE_NAMES[p["state"]]}</dd>'
             f'<dt>Between</dt><dd>{e(p["between"])}</dd>'
             f'<dt>Official reports</dt><dd><a href="{dot_link}">{dot_name}</a></dd></dl>'
             f'<p class="note">{f"We show one {e(short_credit)} camera for this pass. " if one else ""}{cam_credit(credit, copied=True)}{owners}'
             + (f" A reading under an image is our own, not {theirs(credit)}; most come from our image model alone, which shows no reading unless it is sure."
                if p.get("read", True) else "") + '</p>'
             + camread + ski_part.replace("<h2>", "<h3>").replace("</h2>", "</h3>")
             + f'<h3>Before you go</h3><ul class="checklist"><li>Check the official report on <a href="{dot_link}">{dot_name}</a> right before you leave.</li>'
               f'<li>Carry chains from November to April. Rules can change within the hour.</li>'
               f'<li>Fill up before the climb; services near the top are limited.</li></ul>')
    fc = outlook_html(nws, p, now_utc, tz) + weather_html(nws, p, f'{"Summit forecast" if summit else "Forecast"} from the National Weather Service', now_utc, tz)
    sl = status_line(st, level, p['state'], tz, ans.get("Chains?"), last, late, nxt, name if ask_open(p) else "", closure=True)
    if warn := warn_line(nws, p, now_utc, tz):  # an NWS warning over the pass: one line in the box, the full text in the weather part
        sl = sl[:-len("</p>")] + f'<span class="statusline__next">{warn}</span></p>'
    if more := report_more(st, level, p['state']):  # what the old page showed open in the report box and the status line does not
        sl = sl[:-len("</p>")] + "".join(f'<span class="statusline__next">{e(x)} <a href="#report">See details</a></span>' for x in more) + "</p>"
    return f"""
{crumbs_html(trail)}<h1 class="page-title">{e(name)} webcam{"" if one else "s"} and road conditions</h1>
<p class="route-line">{shield(p['route'])}<span>{e(p['route'])}, {STATE_NAMES[p['state']]}</span></p>
{sl}
{big_html}
{night}
{strip_sec or (f'<p class="note">{credit_line}</p>' if big else "")}

{weather_now_html(nws, p, now_utc, tz, name)}
<div class="folds">
{fold("report", report_fold_title(p, nxt), verdict(st, level, p['state'], tz, name, p.get('official_url'), last, p.get('official_find', ''), late, nxt))}
{fold("cams", f"All {n_all} cameras", cams_inner)}
{fold("photos", photos_title, photos)}
{fold("forecast", "7-day forecast", fc)}
{fold("history", "Last 24 hours", drop_h2(hist))}
{fold("rules", "Chain rules", drop_h2(rules), chains_on)}
{fold("about", f"About {e(name)} and how we read photos", about)}
</div>
<!--RELATED-->
<!--ODOT-->
"""


SIMPLE_HOT_MAX = 3  # Q46 Caltrans pages: checkpoints named one by one in the status box; more are grouped by route
ROAD_STRIP = 6  # Q46 road pages: small photos spread along the road (two rows of the 3-column strip); the rest in the 'All cameras' fold


def road_strip_pick(cams, fetched, k=ROAD_STRIP):
    """Up to k cameras spread evenly along the road (both ends included), in road order: current images first, greyed ones
    only to fill the rest."""
    def spread(pool, n):
        if n <= 0 or not pool:
            return []
        if len(pool) <= n:
            return list(pool)
        if n == 1:
            return [pool[len(pool) // 2]]
        return [pool[round(i * (len(pool) - 1) / (n - 1))] for i in range(n)]
    cur = [m for m in cams if not m.get("stale_t") and not old_image(m, fetched)]
    picked = spread(cur, k)
    picked += spread([m for m in cams if not any(m is x for x in cur)], k - len(picked))
    return sorted(picked, key=lambda m: next(i for i, x in enumerate(cams) if x is m))


def short_place(title):
    """A small strip caption: the camera's place without its '(between ...)' or direction tail (Idaho 511: 'Smokey Boulder
    (between New Meadows and Pinehurst), northbound, milepost 171' -> 'Smokey Boulder'); the full title stays in the fold."""
    t = re.split(r"\s*\(|,\s", title, maxsplit=1)[0].strip()
    if len(t) < 3:
        return title
    # a head that names no place of its own keeps the place its tail names (Q46 P3, live 2026-12-31: 'The runaway truck ramp'
    # under the US 26 photo lost Laurel Hill, 'The US 95 interchange' lost Fruitland, 'At US 34' lost Osceola): 'The ...' loses
    # its 'The'; a crossing road keeps its 'At'
    # ('The Dalles' is a town: 'The' goes only before a thing, a head ending in a lower-case word)
    thing = re.fullmatch(r"the\s+(.*\s)?[a-z][\w-]*", t, re.I) and re.search(r"\s[a-z][\w-]*$", t)
    if thing or (t.startswith("At ") and ROUTE_START.match(t[3:])):
        head = (lambda h: h[:1].upper() + h[1:])(re.sub(r"^the\s+", "", t, flags=re.I)) if thing else t
        rest = title[len(t):].lstrip()
        if m := re.match(r"\(([^()]+)\)", rest):
            place, form = m[1].strip(), "{} ({})"
        elif m := re.match(r",\s*([^,(]+)", rest):
            place, form = m[1].strip(), "{}, {}"
        else:
            place = ""
        if place and not re.match(NOT_A_PLACE, place, re.I):
            return form.format(head, place)
        return head
    return t


# words that say which way a camera looks or where on the road it is, never a place (short_place's tail)
NOT_A_PLACE = (r"(?:between|looking|facing|view|cam|camera|milepost|mile marker|MP|MM)\b|(?:north|south|east|west)bound\b"
               r"|(?:(?:north|south)?(?:east|west)?|north|south|[NSEW]B?)$|\d")


ROUTE_START = re.compile(r"(?:I|US|SR|OR|CA|MN|IA|ID|MT|WA|AZ|UT|OH|ND|Hwy|Highway|Rte|Route|State Route)[- ]?\d")


def off_route(title, route):
    """A road page's camera title without the road the page is about (Q46 P3; live I-90 Washington 2026-12-31: every small photo
    read 'I-90 at MP ...'): 'I-90 at MP 33.2: North Bend' -> 'North Bend, milepost 33.2', 'I-90 at MP 164.5' -> 'Milepost 164.5',
    'I-35 at MM 7 (Lamoni rest area)' -> 'Lamoni rest area, mile marker 7', 'I-84 at Multnomah Falls, milepost 31' -> 'Multnomah Falls,
    milepost 31', 'I-94 near Barnesville' -> 'Near Barnesville'.
    None when the title does not start with the route, or nothing would be left."""
    if not route or not title.startswith(route + " "):
        return None
    t = title[len(route) + 1:].strip()
    rest = re.sub(r"^at\b\s*", "", t)
    # a crossing road keeps its 'At': a bare 'I-270' under a photo on the I-70 page reads as a camera on I-270 (review 2026-12-31)
    t = "At " + rest if rest != t and ROUTE_START.match(rest) else rest
    if m := re.fullmatch(r"(MP|MM) (\d+(?:\.\d+)?)(?::\s*(.+)|\s+\((.+)\)|,\s+(.+))?", t):  # WSDOT 'MP n: Place', Iowa 'MM n (Place)', ODOT Ohio 'MM n, Place'
        unit, place = "milepost" if m[1] == "MP" else "mile marker", m[3] or m[4] or m[5]
        if place and re.match(r"(looking|view)\b", place, re.I):  # 'MP 164.5 (Looking East)': a view, not a place
            t = f"{unit} {m[2]}, {place.lower()}"
        else:
            t = f"{place}, {unit} {m[2]}" if place else f"{unit} {m[2]}"
    return t[:1].upper() + t[1:] if len(t) >= 2 else None


def road_labels(near, route):
    """The small photos' captions on a road page: the place, short, without the page's road when EVERY one starts with it
    (a mixed page, Lake Tahoe's US 50 and SR 89, keeps every route); else as before (short place, else the full title).
    The first set whose captions all differ wins, so two cameras at one place keep what tells them apart."""
    off = [off_route(m["title"], route) for m in near]
    sets = ([lambda m, o=dict(zip(map(id, near), off)): short_place(o[id(m)]), lambda m, o=dict(zip(map(id, near), off)): o[id(m)]]
            if all(off) else [])
    sets += [lambda m: short_place(m["title"]), lambda m: m["title"]]
    return next(f for f in sets if len({f(m) for m in near}) == len(near))


def simple_road_body(*, trail, h1, route_line, status, cams, none_html, name, route, order, fetched, tz, credit_line,
                     weather, folds, related, tail, strip_note=None, one_html=None):
    """Q46 road pages (docs/plan/pass-page-simpler.md, same order as a pass page): name + road; the status box; up to 6 small
    photos spread along the road + 'See all N cameras'; NWS alerts (never folded); closed folds (sections, alerts, all cameras,
    before you go); pass pages on the road; other roads; the agency's disclaimer. Every fact is the old page's own.
    folds: (id, title, html) or (id, title, html, open). strip_note(many): the line over the photos, given 'All 4' / '6 of 9' /
    'Both' / 'The only' (Caltrans areas: the config's own words on where the cameras are); default 'N cameras along <route>, <order>:'.
    one_html: a page's only camera as a full-width figure (its fold then left out), instead of one small photo."""
    if none_html:  # no image at all (Idaho 511 refusing): say so where the photos would be, not in a fold
        photos = none_html
    elif len(cams) == 1 and one_html:
        photos = (f'<p class="note">{strip_note("The only")}</p>' if strip_note else "") + one_html
    elif len(cams) == 1:
        photos = ((f'<p class="note">{strip_note("The only")}</p>' if strip_note else "")
                  + small_cams_html(cams, 1, name, route, fetched, tz, lambda m: m["title"], credit_line).replace(
                      "See all 1 cameras", "See the camera larger"))
    else:
        near = road_strip_pick(cams, fetched)
        lab = road_labels(near, route)
        many = ("Both" if len(cams) == 2 else f"All {len(cams)}") if len(near) == len(cams) else f"{len(near)} of {len(cams)}"
        photos = (f'<p class="note">{strip_note(many) if strip_note else f"{many} cameras along {e(route)}, {e(order)}:"}</p>'
                  + small_cams_html(near, len(cams), name, route, fetched, tz, lab, credit_line,
                                    aria=f"{name} cameras along the road", eager=1))
    return f"""
{crumbs_html(trail)}
<h1 class="page-title">{h1}</h1>
{route_line}
{status}
{photos}
{weather}
<div class="folds">
{"".join(fold(*f) for f in folds)}
</div>
{related}
<!--ROADS-->
{tail}
"""


def live_words(c, credit):
    """Link text to the agency's newest image. A camera the agency serves for someone else (Tollgate: Tollgate
    Trailfinders' camera on TripCheck; "owner" in config) credits that owner, never the agency."""
    if c.get("owner"):
        return f"Newest image (camera courtesy of {c['owner']}, via {credit})"
    return f"Newest image from {credit}"


def shut_words(st, brief=False):
    """Where the full closure behind a "Closed" status is, or ''. brief: beside that label, so one closure needs no second "closed"."""
    if full := wa_alerts.shut(found := alerts_of(st)):
        one = len(full) == 1
        said = [("" if not i and full[0]["off"] > wa_alerts.SUMMIT_MI else wa_alerts.where(r, found) + ": ") + alert_quote(r, 160 if one else 110)
                for i, r in enumerate(full[:2])]  # the label names the place of a closure far from the summit
        return ". Also ".join(said)[:1].upper() + ". Also ".join(said)[1:]
    if (said := (st or {}).get("said")) and said["closed"]:
        return said_quote(said["shut"], 160)
    lcs = (st or {}).get("lcs")
    full = [x for x in (lcs or {}).get("now", []) if x["rank"] == 0] if lcs_shut(st) else []
    if not full and (hw := (st or {}).get("hw")) and hw["shut"]:
        return ". ".join(hw_said(x, 160) for x in hw["shut"][:2])
    return ". Also ".join(closure_line(x, lcs, not (brief and len(full) == 1)) for x in full)


def lcs_shut(st):
    """Does the lane closure list give this pass's closure? Yes for a full closure at the pass (closures.at_pass), and for one miles
    away unless Caltrans's highway text names a closure (that one heads the page: build_pages)."""
    lcs, hw = (st or {}).get("lcs"), (st or {}).get("hw")
    return bool(closures.label(lcs)) and (closures.at_pass(lcs) or not (hw and hw["shut"]))


def shut_src(st):
    """Which Caltrans list the closure in shut_words() comes from: 'lcs' (lane closure list) or 'hw' (highway text)."""
    return "lcs" if lcs_shut(st) else "hw"


def dropped_words(gone):
    """A notice that left WSDOT's report before its time (wa_alerts.dropped_notice), with the last check that had it."""
    return f'Until our {hm(gone["t"], TZ)} check WSDOT\u2019s pass report gave notice: {said_quote(gone["note"])}'


def report_top(st, dot):
    """What WSDOT's pass report says about a closure, for the top of the page: the status mark alone hid where the road is closed, why and
    that there is no detour (White Pass, 2026-12-18), and a closure still to come. '' without one, or when an alert already says it."""
    said = (st or {}).get("said")
    if gone := (st or {}).get("dropped"):
        return f'{dropped_words(gone)}. {dot}\u2019s newest report no longer has it and gives no reason: check {dot} before you go.'
    if not said or wa_alerts.shut(alerts_of(st)) or not (said["shut"] or (said["note"] and not said["quiet"])):
        return ""
    return f'{dot} pass report{", notice" if said["notice"] and not said["shut"] else ""}: {said_quote(said["shut"] or said["note"])}'


def report_words(st):
    """Board row: the agency's road wording. A WSDOT notice of work that will stop traffic stands apart from it (notice_tag)."""
    said = (st or {}).get("said") or {}
    road = said["surface"] if said.get("notice") else (st or {}).get("road") or ""
    return "; ".join([road] + special_snow(st)) if road else ""


def notice_tag(st):
    """Board row: that notice, its first sentence. Nothing once it is long past, or while the pass is closed."""
    said = (st or {}).get("said") or {}
    if gone := (st or {}).get("dropped"):
        return f'<span class="pass-row__chains">{e(dropped_words(gone))}. Not in its newest report</span>'
    if not said.get("notice") or said["quiet"] or said["closed"]:
        return ""
    return f'<span class="pass-row__chains">WSDOT notice: {e(said_quote(said["note"], 110))}</span>'


def blocked_tag(st):
    """Board row: an alert that blocks a direction without the agency's closed flag. On 2026-12-20 a stuck vehicle blocked the northbound
    lanes at Satus Pass and the board did not say a word of it."""
    found = alerts_of(st)
    if not (r := wa_alerts.blocked_now(found, REPORTS.fetched)):
        return ""
    return f'<span class="pass-row__chains">{found["dot"]} alert, {e(alert_meta(r, found))}: {e(alert_quote(r, 110))}</span>'


def road_blocked_tag(alerts, agency):
    """The same for a road page's board row."""
    r = wa_alerts.blocked_now({"rows": alerts}, REPORTS.fetched)
    return f'<span class="pass-row__chains">{e(agency)} alert{", " + e(r["at_words"]) if r["at_words"] else ""}: {e(alert_quote(r, 110))}</span>' if r else ""


def ask_open(p):
    """A pass whose searchers ask 'is it open?' (config "ask": "open"): its title asks that and its status line answers it.
    Never where we don't carry the agency's report: we could not answer."""
    return p.get("ask") == "open" and p.get("webcam") and p["state"] not in NOT_CARRIED


def open_line(st, level, state, name, nxt=None):
    """The 'Is X open?' answer for the top of a page whose title asks it: the same answer as the 'open?' row further down,
    road up included (next_answers: a closed section on the road up is 'Closed on the road up', never a bare 'No closure
    reported'; Q38 P3 2026-12-27). A closed label above already says so; an answer we can't give says why."""
    if level == "closed" or not name:
        return ""
    row = next((r for r in next_answers(nxt, answers(st, level, state)[0]) if r[0] == "Open?"), None)
    if not row:
        return ""
    _, a, d = row
    # only the plain 'X's report doesn't mention a closure' goes unsaid; any other answer keeps its caveat (UDOT's closure list
    # not carried, a crash list that did not load, a missing report)
    sure = a == "No closure reported" and d == f"{DOT_NAMES[state][0]}'s report doesn't mention a closure."
    return f"Is {name} open? {a}" + ("." if sure else f": {d.rstrip('.')}.")


def newer_up(st, nxt):
    """The road-up reports (road_next()) newer than the pass's own: not a crash (hot), not an old report, not one from a feed that did
    not load this check (late_t: MDT gives no report time), not updated at or before the pass's own report."""
    return [x for x in nxt or [] if not x.get("hot") and not x.get("old_h") and not x.get("late_t")
            and not (x.get("updated") and (st or {}).get("updated") and x["updated"] <= st["updated"])]


def stale_worse(st, level, nxt):
    """(level, headline) when the pass's own report is old (stale_h) and a newer report on the road up to it is worse, else None.
    An old report must not set a milder headline than a newer worse one: Lolo Pass's top said 'Wet road, take care' from Idaho 511's
    report of 5:16 AM PST Dec 28 (~25 h old) while MDT had 'Icy Patches' on the way up at this check (owner check 2026-12-29)."""
    if not st or isinstance(st, NotLoaded) or not st.get("stale_h") or level == "closed":
        return None
    fresh = [x for x in newer_up(st, nxt) if x.get("lv") in ("closed", "snowice") and LEVEL_ORDER.index(x["lv"]) < LEVEL_ORDER.index(level)]
    if not fresh:
        return None
    lv = min((x["lv"] for x in fresh), key=LEVEL_ORDER.index)
    word = next(x["word"] for x in fresh if x["lv"] == lv)
    if lv == "closed":  # the agency's own direction stays ('Closed westbound', Idaho 511 events)
        return lv, f"{word} on the road up" if re.match(r"Closed\b", word or "") and len(word) <= 40 else "Closed on the road up"
    return lv, f"{word} on the road up" if word and len(word) <= 40 else "Snow or ice on the road up"


def board_status(p, st, level, nxt):
    """(p, st, level) as boards, hubs, nearby lists and camera pages show the pass: what its page's box says. A newer, worse report
    on the road up heads them too when the pass's own report is old (stale_worse; Q46 P3 2026-12-29: the home board kept Lolo's old
    'Wet' while its page led with 'Icy Patches on the road up'). up_own keeps the pass's own old label (the agency's, else the level's words, as the page's box says it) for the row's note; the
    pass's own st is not changed (history and the page itself use it)."""
    sw = stale_worse(st, level, nxt)
    return (p, dict(st, label=sw[1], up_own=status_label(st, level, p["state"])), sw[0]) if sw else (p, st, level)


def closure_sure(row):
    """The 'Open?' row says a plain 'No closure reported' with no caveat: the report doesn't mention one and, where the agency's
    list is read, that list has none on the road. Not when the list did not load, one is listed for other hours or days, or the
    report gives a notice in its own words: then the box says nothing and the row below keeps the caveat (reviewer 2026-12-29)."""
    if not row or row[1] != "No closure reported":
        return False
    d = row[2] or ""
    return (not re.search(r"did not load|other hours or days|right now|\u201c|below", d)
            and bool(re.search(r"doesn't mention a closure(?:\.$|, and its \w+ list, checked .+, has (?:none|no closure) on .+\.$)", d)))


def status_line(st, level, state, tz, chains=None, last=None, late=None, nxt=None, ask="", closure=False):
    """Q38: the official report in one line at the top of a webcam page; the full answers follow further down.
    ask: the pass name when the page's title asks 'is it open?' (ask_open): the answer goes right under the label.
    closure (Q46 pass pages): say 'no closure reported' in the source line where the 'Open?' answer below says exactly that."""
    cls, label = LEVELS[level][0], status_label(st, level, state)
    dot = DOT_NAMES[state][0]
    sw = stale_worse(st, level, nxt)
    if sw:  # the newer, worse report on the road up heads the box; the pass's own old words follow, said as the pass's
        cls, label, own = LEVELS[sw[0]][0], sw[1], label
    when = ""
    if st and st.get("updated"):
        up = st["updated"].astimezone(tz)
        when = f", updated {up.strftime('%-I:%M %p %Z')}"
        # A report from before today needs its day: at 10 AM, "updated 9:58 PM" alone hides that it is 12 hours old.
        if st.get("age_h") is not None and (up + timedelta(hours=st["age_h"])).date() != up.date():
            when += up.strftime(", %b %-d")
        if st.get("age_h") is not None and not st.get("stale_h"):  # its age beside the photo's (daylight rescore 12-29); the page JS keeps it true
            when += f' (<span data-ago="{st["updated"].isoformat()}">{ago_text(st["age_h"])}</span>)'
    old = " (old report)" if st and st.get("stale_h") else ""
    ch = (": no chain rules reported" if chains == "None reported" else f": {e(chain_words(chains))}") if st and chains and not (level == "closed" and chains in NO_CHAIN_RULE) else ""
    if closure and not ask and st and not isinstance(st, NotLoaded) and level != "closed" and not st.get("no_report") and not st.get("dropped") and not ends_of(st) and closure_sure(
            next((r for r in next_answers(nxt, answers(st, level, state)[0]) if r[0] == "Open?"), None)):
        ch = ": no closure reported" + (f"; {ch[2:]}" if ch else "")
    hwc = (st or {}).get("hw_chains") if state == "CA" else None
    if hwc:  # the rule is in Caltrans's highway text, not at a QuickMap checkpoint: say whose words, right under the label
        ch = ": no chain controls at its checkpoints near the pass" if st.get("cc_none") else ""
    asof = f", as of our {hm(late['t'], tz)} check (not loaded since)" if late and late["shown"] else ""
    src = st["no_report"] + " at this check" if st and st.get("no_report") else f"Official {e(dot)} report{when}{old}{asof}{ch}" if st else (
        f"We don\u2019t carry {e(dot)}\u2019s official report here" if state in NOT_CARRIED else
        f"{AGENCY[state]}\u2019s report did not load at our {hm(REPORTS.fetched, tz)} check" if isinstance(st, NotLoaded) else
        f"No official {e(dot)} report this check{asof}")
    if not st and last:
        src += f". Last one, seen {last_seen(*last, tz)}: {e(last_report_words(last[0]))}"
    if sw:
        src = f"At the pass: {e(own)}. {src}"
    return (f'<p class="statusline {cls}" data-nosnippet><span class="status-mark">{e(label)}</span>'
            f'<span class="statusline__src">{src} · <a href="#report">details</a></span>'
            + (f'<span class="statusline__next">{e(opened)}</span>' if (opened := open_line(st, level, state, ask, nxt)) else "")
            + (f'<span class="statusline__next">{next_head("unknown" if sw else level)}: {e(next_words(worse))}</span>' if (worse := next_worse(nxt, st, level)) else "")
            + (f'<span class="statusline__next">{e(rule)}</span>' if (rule := next_rule_words(nxt, st, level, chains)) else "")
            + (f'<span class="statusline__next">{"Caltrans lane closure list" if shut_src(st) == "lcs" else "Caltrans highway report"}: {e(shut_words(st, True))}</span>'
               if state == "CA" and shut_words(st) else "")
            + (f'<span class="statusline__next">Caltrans highway report, {e(hw_time(st["hw"]))}: {e(hw_said(hwc[0], 160))}</span>' if hwc else "")
            + "".join(f'<span class="statusline__next">{e(top)}</span>' for top in [*water_lines(st, nxt, dot), report_top(st, dot), *alerts_top(st), *ends_of(st)] if top)
            + "</p>")

CORRIDOR_TZ = ZoneInfo("America/Chicago")
# Caltrans's own list of chain-control codes (cwwp2.dot.ca.gov/documentation/cc/cc-chart.htm, read 2026-12-19) -> (status level,
# our short name, strictness). Until that day only R-0 to R-3, TS and closures were read: with all traffic held at Applegate (HT) the
# Donner page would have said "No chain controls now", from the other checkpoints. None of these had come up yet.
CC_CODES = {"R-0": ("clear", "No chain controls", 0),
            "W": ("caution", "No restrictions, watch for snow", 1),
            "VM": ("caution", "Traffic metered", 3),
            # not on the chart (re-read 2026-12-25); first seen 2026-12-24 14:29 PST at Fawndale on I-5 (District 2): "Vehicle Screening - All
            # vehicles will be checked to make sure they have a full set of tire chains before being allowed to travel into areas where chains
            # will be required." Before this the board cut that sentence at 80 characters: "...they have a full s 10 miles north of Redding".
            "VS": ("caution", "All vehicles checked for chains", 2),
            "R-1 MODIFIED": ("snowice", "Chain controls R-1 for trucks and trailers", 4),
            "R-1": ("snowice", "Chain controls R-1", 5), "R-2": ("snowice", "Chain controls R-2", 6), "R-3": ("snowice", "Chain controls R-3", 7),
            "ESC": ("snowice", "Traffic escorted by the CHP", 8), "HT": ("snowice", "All traffic held", 9)}
CC_KIND = {k: v[1] for k, v in CC_CODES.items()}
CC_RULES = ("R-1 MODIFIED", "R-1", "R-2", "R-3")  # the chain controls; the rest is about traffic or snow
CC_STOP = (CC_KIND["HT"], CC_KIND["ESC"])  # what a driver has to know before any chain code
# for trucks only: their own line, never the colour of the road. Screening, held, turned around (three kinds), chain minimum and maximum
CC_TRUCKS = {"TS", "TH", "TTA", "TTS", "TTSD", "MIN", "MAX"}
DIRS = {"North": "northbound", "South": "southbound", "East": "eastbound", "West": "westbound"}


def cc_read(cc):
    """One chain-control row -> (code, Caltrans's sentence, status level, our short name). A code that is not on Caltrans's list but
    comes with a sentence is a notice in Caltrans's own words: the R-0 rows beside it must not turn it into "No chain controls now"."""
    d = cc["statusData"]
    code = " ".join((d.get("status") or "").upper().split())
    words = re.sub(r"\s+", " ", d.get("statusDescription") or "").strip()
    if re.search(r"\bclosed\b|closure", words, re.I):  # "RC" and "ROAD CLOSED": "Closed to traffic."
        return code, words, "closed", "Closed"
    if code in CC_CODES:
        return code, words, CC_CODES[code][0], CC_KIND[code]
    if code in CC_TRUCKS:
        return code, words, "unknown", "Rule for trucks only"
    if not words or re.search(r"not reported", f"{code} {words}", re.I):  # also a garbled row: a longitude where the code belongs
        return code, words, "unknown", "No report"
    return code, words, "caution", cc_cut(re.split(r"(?<=[a-z])\.(?:\s|$)", words)[0])


def cc_cut(words, most=80):
    """A notice's first sentence as a headline: whole words only ("...a full s" on the board, 2026-12-24), '...' when cut."""
    words = words.rstrip(" .")
    if len(words) <= most:
        return words
    return words[:most + 1].rsplit(" ", 1)[0].rstrip(" ,;:-") + "\u2026"


def cc_where(loc):
    """Caltrans's checkpoint name without its internal notes."""
    where = re.sub(r"\s+thru to\s+", " to ", re.sub(r"\s+", " ", loc.get("locationName") or "")).strip()
    where = re.sub(r"\s*\(unselect for split control\)", "", where, flags=re.I)  # Caltrans operator note
    where = re.sub(r"\s*_(?:[\s_(]).*$", "", where)  # D9 pads names with "_ _ _ (10)1"
    where = where[:-1].rstrip() if where.endswith(")") and "(" not in where else where  # stray bracket left by that padding
    return cc_plain(where)


CC_WORDS = {"EO": "east of", "WO": "west of", "OF": "of", "AND": "and", "TO": "to", "MILE": "mile", "MILES": "miles", "OK": "OK", "SR": "SR", "US": "US"}
CC_SIDES = {"n": "north of", "s": "south of", "e": "east of", "w": "west of"}
CC_IDLE = re.compile(r"\b(?:holding|watch sign) only\b", re.I)  # a sign that can hold traffic or say "watch for snow", never ask for chains


def cc_plain(name):
    """Caltrans's crew shorthand in words a driver knows (2026-12-20, before the first Sierra storm): "6 MILES EO JACKSON", "1.5mi S/O Upper
    Waterman Cyn. Rd", "DLI (Donner Lake Interchange)", "CA / NV Stateline - Gold Ranch" (a headline would have said "All traffic held at CA")."""
    name = re.sub(r",?\s*\([^()]*\b(?:holding|watch sign) only\)", "", name, flags=re.I)
    name = re.sub(r"^DLI \((.+)\)$", r"\1", name)
    name = re.sub(r"\bCA ?/ ?NV State ?line\b(?:\s*-\s*)?", lambda m: "Nevada state line" + (" - " if "-" in m[0] else ""), name, flags=re.I)
    name = re.sub(r"(?<=\d)mi\b", " mi", name)
    if re.sub(r"\([^()]*\)", "", name).isupper():  # District 10 writes in capitals; str.title() makes "Pickett'S" of them
        name = re.sub(r"\(ALP\)", "(Alpine County)", name)
        name = re.sub(r"^ALP/ELD CNTY LINE LUTHER PASS$", "Luther Pass (Alpine/El Dorado county line)", name)
        name = name if "(Alpine/" in name else re.sub(r"(?<![A-Za-z'(])[A-Z][A-Z']+(?![a-z)])", lambda m: CC_WORDS.get(m[0]) or m[0].capitalize(), name)
        name = name[:1].upper() + name[1:]
    name = re.sub(r"\b([nsew])/o\b", lambda m: CC_SIDES[m[1].lower()], name, flags=re.I)
    return cc_plain9(name)


CC_NSEW = {"N": "north", "S": "south", "E": "east", "W": "west", "NORTH": "north", "SOUTH": "south"}


def cc_us(number):
    return ("US " if number in ("6", "395") else "SR ") + number


def cc_plain9(name):
    """District 9's shorthand (US 395, SR 203, Monitor Pass). At its first controls of the winter (2026-12-20) Deadman Summit's page said
    "R-1 at 9 places, from S End of Trees / 1 Mi. N of 203 to 7 Mi. S of Lee Vining"."""
    was = name
    name = re.sub(r"(?<=\d) Mi\b\.? ([NSEW]) of\b", lambda m: f" mi {CC_NSEW[m[1]]} of", name)
    name = re.sub(r"(?<= of )(203|395)\b(?!/)", lambda m: cc_us(m[1]), name)
    name = re.sub(r"(\bof )?\b(?:(N|S|North|South) )?Jct\.? (\d+)\b(?!/\d)", lambda m: (m[1] + "the " if m[1] else "") + (
        CC_NSEW[m[2].upper()] + " " if m[2] else "") + cc_us(m[3]) + " junction", name)
    name = re.sub(r"\b([NS]) End of (Trees\b)?", lambda m: f"{CC_NSEW[m[1]]} end of " + ("the trees" if m[2] else ""), name)
    name = re.sub(r"\bMTCE Stn\b\.?", "maintenance station", name)
    name = re.sub(r"\bCrk\b\.?", "Creek", name)
    name = re.sub(r"\bRc\.", "Rd.", name)  # "Scenic Loop Rc.", beside "Scenic Loop Rd." for the other direction
    name = re.sub(r"\bMNO/ALP Co\. Line\b", "Mono/Alpine county line", name)
    name = re.sub(r"\bWINTER CLOSURE GATE\b", "Winter closure gate", name)
    name = re.sub(r"\bCA/NV State Line\b", "Nevada state line", name)
    return name if name == was else name[:1].upper() + name[1:]


def cc_short(name):
    """A checkpoint's name inside a sentence: "Crestview maintenance station / 8 mi north of the SR 203 junction" is Crestview's station, but
    "South end of the trees / 1 mi north of SR 203" says nothing without its second half. "the" where the name needs it."""
    parts = re.split(r" / ", re.split(r" - | ?\(", name)[0].strip() or name)
    name = parts[1] if len(parts) > 1 and re.search(r"\bend of the trees$", parts[0]) else parts[0]
    if re.match(r"(?:(?:North|South) )?(?:US|SR) \d+ junction$|(?:North|South) end of ", name):
        return "the " + (name if name[:2] in ("US", "SR") else name[:1].lower() + name[1:])
    return "the " + name if name.startswith("Nevada state line") else name


def cc_truck_words(words, highway):
    """Caltrans has one sentence for each truck code and it names Donner Summit, also at the signs on US 50 (first seen 2026-12-20 on Echo
    Summit's page). Quoted then, with where it is shown."""
    words, highway = words.strip(), re.sub(r"^(US|SR)-", r"\1 ", highway)  # the feed writes "US-50"
    if "Donner Summit" not in words or highway == "I-80":
        return words
    return f"\u201c{words.rstrip('.')}\u201d (Caltrans\u2019s standard sentence; its {highway} checkpoints show it too)"


def cc_at(names):
    """' at Applegate', ' 3 miles south of Dunsmuir', ' at Colfax and Nyack', ' at 5 checkpoints'. Short names: "Applegate - End of
    Control" is the same place as "Applegate" for a headline, and Caltrans adds a second description after a slash."""
    names = [cc_short(n) for n in names]
    names = [n.title() if n.isupper() else n for n in dict.fromkeys(names)]
    if len(names) > 2 or any(len(n) > 45 for n in names):
        return f" at {len(names)} checkpoint{'s' if len(names) > 1 else ''}"
    far = re.match(r"[\d./]+ ?mi", names[0], re.I)  # '3 miles south of Dunsmuir', but 'at 8000 Ft Level' and 'at 20/80 Junction'
    return (" " if far else " at ") + " and ".join(names)


def cc_way(dirs):
    """"westbound" when every one of these checkpoints is for that direction, else ""."""
    dirs = set(dirs)
    return (dirs.pop() or "") if len(dirs) == 1 else ""


def cc_held(kind, way="", road=""):
    """"All traffic held" for one direction (and, on a page over several highways, one road): "All westbound I-80 traffic held". At the first
    real one (Truckee, 2026-12-20 17:55 PST) only westbound cars were held, and the headline read as if I-80 was shut both ways."""
    words = " ".join(x for x in (way, road) if x)
    if not words or not re.match(r"(All t|T)raffic |All vehicles ", kind):
        return kind
    if kind.startswith("All "):
        return f"All {words} " + kind[4:]
    return words[:1].upper() + words[1:] + " t" + kind[1:]


def cc_strict(label):
    """How strict the Caltrans rule a headline names is, by CC_CODES (9 all traffic held .. 1 watch for snow; 0 none), so that the
    California camera index puts SR 88 under R-2 before US 395 under R-1 (both 'snow or ice'; it went by camera count,
    2026-12-23). cc_held() words a hold or escort with its direction ('All westbound traffic held at Truckee'); a headline with
    two rules names the stricter first ('Chain controls R-3 eastbound, R-2 westbound')."""
    if re.search(r"\btraffic held\b", label):
        return CC_CODES["HT"][2]
    if re.search(r"\btraffic escorted\b", label, re.I):
        return CC_CODES["ESC"][2]
    if m := re.search(r"\bChain controls R-([0-3])( for trucks)?", label):
        return CC_CODES["R-1 MODIFIED" if m[2] else f"R-{m[1]}"][2]
    if re.search(r"\btraffic metered\b", label, re.I):
        return CC_CODES["VM"][2]
    if re.search(r"\bvehicles checked for chains\b", label):
        return CC_CODES["VS"][2]
    return CC_CODES["W"][2] if re.search(r"watch for snow", label, re.I) else 0


def _num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def cc_fill_mp(points):
    """Q20 I-5 California: Caltrans leaves the route milepost "Not Reported" on some checkpoints (Sims Road, Anderson
    Grade, Bailey Hill, Hilt). Within one county, milepost minus postmile is near constant, so such a row gets its own
    county postmile plus the median offset of that county's rows that report both; a postmile that already lies in the
    route's milepost range (Black Butte Summit lists 743.57) is used as is. Anything else keeps 0, as before.
    points: [(ri, spec, cc, where, pm or None)] -> same list with pm filled."""
    offs, mps = {}, []
    for ri, spec, cc, where, pm in points:
        loc = cc["location"]
        post = _num(loc.get("postmile"))
        if pm is not None:
            mps.append(pm)
            if post is not None:
                offs.setdefault((ri, loc.get("county")), []).append(pm - post)
    lo, hi = (min(mps) - 20, max(mps) + 20) if mps else (0, 0)
    out = []
    for ri, spec, cc, where, pm in points:
        if pm is None:
            loc = cc["location"]
            post = _num(loc.get("postmile"))
            o = sorted(offs.get((ri, loc.get("county")), []))
            est = post + o[len(o) // 2] if (post is not None and o) else None
            if est is not None and lo <= est <= hi:
                pm = est
            elif post is not None and lo <= post <= hi:
                pm = post
            else:
                pm = 0
        out.append((ri, spec, cc, where, pm))
    return out


def cc_points(cc_rows, c):
    """In-service Caltrans chain-control points on the area's routes (optional box s,w,n,e):
    yields (route index, spec, cc row, checkpoint name, milepost). A route spec may name its own Caltrans district
    (I-5 runs through District 7 on the Grapevine and District 2 north of Redding); else the area's district."""
    pts = list(_cc_points(cc_rows, c))
    if c.get("fill_mp"):
        pts = cc_fill_mp(pts)
    for ri, spec, cc, where, pm in pts:
        yield ri, spec, cc, where, (0 if pm is None else pm)


def cc_dists(spec, c):
    """Caltrans districts a route spec reads, as strings: the spec's own "district" (a number, or a list when one
    stretch crosses a district line, e.g. SR 89 over Monitor Pass is District 9 then 10), else the area's."""
    d = spec.get("district") or c.get("district")
    return {str(x) for x in (d if isinstance(d, list) else [d]) if x}


def _cc_points(cc_rows, c):
    for ri, spec in enumerate(c["cc_routes"]):
        dists = cc_dists(spec, c)
        for r in cc_rows:
            cc = r["cc"]
            loc = cc["location"]
            if loc.get("route") != spec["route"] or cc.get("inService") != "true":
                continue
            if dists and str(loc.get("district", "")) not in dists:
                continue  # US 395 also runs through District 2 (Modoc, Lassen)
            if spec.get("box"):
                s, w, n, east = spec["box"]
                try:
                    la, lo = float(loc["latitude"]), float(loc["longitude"])
                except (KeyError, ValueError):
                    continue
                if not (s <= la <= n and w <= lo <= east):
                    continue
            where = cc_where(loc)
            # milepost runs along the whole route; postmile restarts at each county line
            pm = _num(loc.get("milepost") or loc.get("postmile") or 0)
            if pm is None and not c.get("fill_mp"):
                pm = 0
            yield ri, spec, cc, where, pm


def caltrans_truck_screens(cc_rows, c):
    """Caltrans's rules for trucks only (CC_TRUCKS: screening, held, turned around). Not a chain control for cars, so it is listed apart from the checkpoint rows: [{route, where, dir, cond}] in route then milepost order."""
    out = {}
    for ri, spec, cc, where, pm in cc_points(cc_rows, c):
        code, desc, *_ = cc_read(cc)
        if code not in CC_TRUCKS or not desc:
            continue
        d = DIRS.get(cc["location"].get("direction", ""), "")
        out[(ri, pm, d, where)] = {"route": spec["name"], "where": where, "dir": d, "cond": desc}
    return [out[k] for k in sorted(out)]


def cc_truck_spots(route, rows):
    """Where a truck rule is shown, for the top of a road page: each sign while there are few, else how many and from where to where. In the
    first storm (2026-12-20) the maximum chain rule stood at 21 signs on I-80, all named before "Road closed?"; the note below still names them."""
    if len(rows) <= 3:
        return "; ".join(f'{route} {t["where"]}' + (f' ({t["dir"]})' if t["dir"] else "") for t in rows)
    way, names = cc_way(t["dir"] for t in rows), list(dict.fromkeys(cc_short(t["where"]) for t in rows))
    return f"{route}{' ' + way if way else ''} at {len(rows)} checkpoints" + (f", from {names[0]} to {names[-1]}" if len(names) > 1 else f", all at {names[0]}")


def cc_truck_where(rows):
    """Where one truck wording is posted, for the note in the checkpoints fold: by highway, then direction, in Caltrans's order.
    'SR 89 northbound at Sierraville'; 'US 50 eastbound at Sand Flat, Strawberry and Twin Bridges; US 50 westbound at Twin Bridges and
    Meyers'. Never our route group's name (live 2027-01-01: 'Trucks at SR 89 Luther Pass to Lake Tahoe and Sierraville Sierraville')."""
    groups = {}
    for t in rows:
        groups.setdefault((cc_highway(t) or t["route"], t["dir"] or ""), []).append(t["where"])
    def listed(names):
        names = list(dict.fromkeys(names))
        return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]
    return "; ".join(f"{hw}{' ' + way if way else ''} at {listed(names)}" for (hw, way), names in groups.items())


def caltrans_segments(cc_rows, c):
    """In-service Caltrans chain-control points on the area's routes (optional box s,w,n,e), by route then postmile.
    A truck-screening row ("TS") loses to the car row Caltrans lists beside it; caltrans_truck_screens() lists them."""
    rows = []
    for ri, spec, cc, where, pm in cc_points(cc_rows, c):
        loc = cc["location"]
        code, desc, lv, kind = cc_read(cc)
        if code == "R-0" and CC_IDLE.search(loc.get("locationName") or ""):
            continue  # "Echo Summit (Holding only)" said "no chain controls" at the summit of a road under R-2
        rows.append({"strict": CC_CODES.get(code, (0, 0, 2))[2], "ri": ri, "pm": pm, "route": spec["name"], "where": where,
                     "at": (_num(loc.get("latitude")), _num(loc.get("longitude"))),
                     "dir": DIRS.get(loc.get("direction", ""), ""), "cond": desc.rstrip(".") or "No report",
                     "kind": kind, "lv": lv, "notice": lv != "clear" and lv != "unknown" and code not in CC_RULES})
    # Caltrans lists some checkpoints twice (index "...-192" and "...-192a"): one row each, the worse status wins, then the stricter rule.
    order = ["closed", "snowice", "caution", "clear", "unknown"]
    best = {}
    for r in rows:
        k = (r["ri"], r["pm"], r["dir"], r["where"])
        if k not in best or (order.index(r["lv"]), -r["strict"]) < (order.index(best[k]["lv"]), -best[k]["strict"]):
            best[k] = r
    return sorted(best.values(), key=lambda r: (r["ri"], r["pm"], r["dir"]))


CC_GATED = "Closed for the winter"
GATE_KM = 1  # Monitor Pass: the closed checkpoint and Caltrans's gate are 3 m apart


def cc_winter(segs, found):
    """The checkpoints, with those closed at a winter gate named so ("kind"). Caltrans's checkpoint only says "Closed to traffic"; its lane
    closure list has the gate, on the same highway and at the same place, as "Winter Closure". Highway 89's page and board row were headed
    "Closed at Monitor Pass" (shut since November) in the first storm of the winter (2026-12-20), over chain controls at 34 checkpoints.
    Without that entry a closed checkpoint stays what it was: a closure, and the headline."""
    gates = [(x["road"], a) for x in (found or {}).get("now", []) if closures.winter(x) for a in x["at"] if a[0] and a[1]]
    return [dict(s, kind=CC_GATED) if s["lv"] == "closed" and all(s.get("at") or (None,)) and any(
        road == cc_highway(s) and km(*a, *s["at"]) <= GATE_KM for road, a in gates) else s for s in segs]


def cc_highway(s):
    m = re.match(r"(?:I-|US |SR )\d+", s.get("route") or "")  # "SR 89 over Monitor Pass" and the rest of SR 89 are one highway
    return m[0] if m else ""


def cc_shut_label(closed, segs):
    """The headline of a Caltrans area page with some checkpoints closed and others open: where, not "Closed" for every road in the area
    (Q20 Highway 89: one seasonal closure, Monitor Pass, on a 240-mile route). A page over several highways also names the highway: the
    Lake Tahoe page and its board row said "Closed at Emerald Bay and Bliss State Park" (SR 89, 2026-12-29) over I-80, US 50, SR 28 and
    SR 267, which read as if the way to Tahoe was shut. "SR 89 closed at Emerald Bay and Bliss State Park"; "Closed at 3 checkpoints on
    SR 89 and US 50"; one highway's page keeps "Closed at Monitor Pass"."""
    def place(w):
        return w.title() if w.isupper() else w
    many = len({cc_highway(s) for s in segs}) > 1 and all(cc_highway(s) for s in closed)
    by_road = {}
    for s in closed:
        by_road.setdefault(cc_highway(s) if many else "", []).append(place(s["where"]))
    spots = [list(dict.fromkeys(v)) for v in by_road.values()]
    if sum(len(v) for v in spots) <= 2:
        if not many:
            return "Closed at " + " and ".join(spots[0])
        return "; ".join(f"{road} closed at {' and '.join(v)}" for road, v in zip(by_road, spots))
    roads = list(by_road) if many and len(by_road) <= 3 else []
    on = (" on " + (", ".join(roads[:-1]) + " and " + roads[-1] if len(roads) > 1 else roads[0])) if roads else ""
    return f"Closed at {len(closed)} checkpoints{on}"


def cc_one_highway(some, segs):
    """The highway all of `some` checkpoints are on, when `segs` has others too; else ""."""
    roads = {cc_highway(s) for s in some}
    return roads.pop() if len(roads) == 1 and len({cc_highway(s) for s in segs}) > 1 else ""


def cc_roads(segs):
    """' on SR 89', ' on I-80 and US 50' when a page covers several highways and only one to three of them have chain controls; else ''.
    The first real ones of the winter (2026-12-20 16:06 PST, SR 89 at Emerald Bay) made "Is chain control in effect on the roads to Lake
    Tahoe?" answer "Yes: chain controls R-2" while I-80 over Donner and US 50 over Echo had none."""
    every = list(dict.fromkeys(cc_highway(s) for s in segs))
    on = list(dict.fromkeys(cc_highway(s) for s in segs if s["kind"] in (CC_KIND[k] for k in CC_RULES)))
    if "" in every or not 0 < len(on) < min(len(every), 4):
        return ""
    return " on " + (", ".join(on[:-1]) + " and " + on[-1] if len(on) > 1 else on[0])


def cc_spread(segs, label=""):
    """Where a road's chain controls are, for its board row and links to it: (short words, the same with what the strictest rule asks),
    or None without any. Highway 89's row says "Closed at Monitor Pass" all winter, and said nothing more with chain controls at 30
    other checkpoints (made-up storm, 2026-12-20); I-80's said "Chain controls R-2", not whether at one checkpoint or thirty. label: the row's headline, not said twice."""
    code_of = {CC_KIND[k]: k for k in CC_RULES}
    on = [s for s in segs if s["kind"] in code_of]
    if not on:
        return None
    top = max((code_of[s["kind"]] for s in on), key=CC_RULES.index)
    one = len({s["kind"] for s in on}) == 1
    spots = cc_at([s["where"] for s in on])
    count = f"{len(on)} of {len(segs)} Caltrans checkpoint{'s' if len(segs) > 1 else ''}"
    roads = cc_roads(segs)
    way1 = cc_way(s.get("dir") for s in on) if one else ""  # one rule, all of it one way: say so, as ", strictest R-3 eastbound" does
    short = (CC_KIND[top] if one else "Chain controls") + (f" {way1}" if way1 else "") + (
        f"{roads} at {count}" if re.fullmatch(r" at \d+ checkpoints?", spots) else f"{spots}{roads} ({count})")
    if not one:
        tops = [s for s in on if code_of[s["kind"]] == top]
        way, road = cc_way(s.get("dir") for s in tops), cc_one_highway(tops, on)
        short += ", strictest " + CC_KIND[top].replace("Chain controls ", "") + (f" {way}" if way else "") + (f" on {road}" if road else "")
    if label.partition(";")[0] == (CC_KIND[top] if one else "Chain controls in effect"):  # "...; Monitor Pass closed for the winter"
        short = short.removeprefix(CC_KIND[top] if one else "Chain controls").lstrip()
        short = short[:1].upper() + short[1:]
    asks = {"R-1 MODIFIED": "", "R-3": "required on all vehicles"}.get(top, CC_ANSWERS[top][:1].lower() + CC_ANSWERS[top][1:])
    return short, short + (f": {asks}" if asks else "")


HOT_MAX = 8  # sections named in a road page's verdict; the rest are counted and linked


def closed_label(segs, route):
    """The headline when an agency's road report marks sections closed: where and which way, in the form of wa_alerts.road_label
    ('I-94 closed westbound, Richardton to Antelope'). On 2026-12-21 NDDOT closed 7 westbound miles of I-94's 342 and the page
    and the home board said only 'Closed'. None without such a section. An agency whose worst wording is not 'closed' keeps its
    own words: on 2026-12-23 Iowa DOT marked 5 I-35 segments 'Route impassable' (one stretch, Exit 159 to Minnesota) and 5 'Travel
    not advised', and the page and board said 'I-35 closed in 5 places'."""
    spots, kinds = {}, {}
    for s in segs:
        if s["lv"] == "closed" and hot_rank(s) == 0:
            spots.setdefault(s["where"], set()).add(s.get("dir") or "")
            kinds[s["kind"]] = 1
    if not spots:
        return None
    if not any(re.search(r"\bclos", k, re.I) for k in kinds):
        return "; ".join(kinds)
    ways = set().union(*spots.values())
    way = f" {min(ways)}" if len(ways) == 1 and "" not in ways else ""
    if len(spots) > 1:
        return f"{route} closed{way} in {len(spots)} places"
    spot, = spots
    return f"{route} closed{way}" + (f", {spot}" if spot else "")


def ia_ends(where):
    """Iowa DOT's 'Between A and B' -> (A, B); None when the split is not certain. Places can hold 'and' themselves
    ('Exit 65: County Roads G4R and G14 (near Cumming)'), so with two or more cuts only one before an exit, a route or
    'the ...' counts."""
    m = re.match(r"Between (.+)$", where or "")
    if not m:
        return None
    t, depth, cuts = m.group(1), 0, []
    for i, ch in enumerate(t):
        depth += (ch == "(") - (ch == ")")
        if depth == 0 and t.startswith(" and ", i):
            cuts.append(i)
    if len(cuts) > 1:
        cuts = [i for i in cuts if re.match(r"(?:Exit \d|I-\d|US \d|IA \d|the )", t[i + 5:])]
    if len(cuts) != 1:
        return None
    a, b = t[:cuts[0]].strip(), t[cuts[0] + 5:].strip()
    # 'the Minnesota Border (8 to 23 miles north of the Clear Lake area)' -> 'the Minnesota Border'; an exit keeps its place
    a, b = (re.sub(r"\s*\([^()]*\bmiles?\b[^()]*\)$", "", x) if x.startswith("the ") else x for x in (a, b))
    return (a, b) if a and b else None


def ia_stretch_label(segs, label):
    """The headline of an Iowa road page whose worst wording is 'Route impassable' or 'Travel is not advised', with where it holds:
    'Route impassable, Exit 111 (near Ames) to the Minnesota Border'. In the 2026-12-23/24 blizzard the page and the home board
    said only 'Route impassable' for I-35 (9 of 21 segments, Ames to Minnesota; Des Moines and the south were covered but open)
    and 'Travel is not advised' for I-80 (2 of 27, Ankeny to Colfax). Segments come in road order; the stretch is the run of
    worst segments with nothing milder between them. More than one run: 'in N stretches'. The label as it was when the worst
    is not one wording or Iowa DOT's places cannot be split for certain."""
    hot = [(i, s) for i, s in enumerate(segs) if s["lv"] == "closed"]
    if not hot:
        return label
    rank = min(hot_rank(s) for _, s in hot)
    top = [(i, s) for i, s in hot if hot_rank(s) == rank]
    kinds = {s["kind"] for _, s in top}
    if len(kinds) != 1 or label not in kinds:
        return label
    runs = 1 + sum(1 for (i, _), (j, _) in zip(top, top[1:]) if j != i + 1)
    if runs > 1:
        return f"{label} in {runs} stretches"
    first, last = ia_ends(top[0][1]["where"]), ia_ends(top[-1][1]["where"])
    if not first or not last:
        return label
    return f"{label}, {first[0]} to {last[1]}"


def ia_event_li(route, r, tz):
    """One Iowa DOT closure or incident row: 'US 18 blocked both ways, Exit A to B (winter storm), updated 4:23 AM Iowa 511'.
    A closure with Iowa DOT's working hours says them ('Iowa DOT's working hours: 07:00 AM to 12:00 PM')."""
    return (f'<li><strong>{e(route)} {e(r["what"].lower())}{" " + e(r["way"]) if r["way"] else ""}</strong>'
            f'{", " + e(r["where"]) if r["where"] else ""}{" (" + e(r["cause"]) + ")" if r["cause"] else ""}'
            + (f'; Iowa DOT’s working hours: {e(r["hours"])}' if r.get("hours") else "")
            + f'{", updated " + e(hm(r["updated"], tz)) if r["updated"] else ""}'
            + (f' <a href="{e(r["link"])}">Iowa 511</a>' if r["link"] else "") + '</li>')


def ia_route_order(run_dir, route):
    """'lon' when the route runs west-east (its winter segments spread wider in longitude than latitude), else 'lat'; with no
    segments, by the number (US and interstate numbering: even numbers run east-west)."""
    data = load_run_json(run_dir, "iowa_winter_driving.json")
    feats = (((data or {}).get("data") or {}).get("mapFeaturesQuery") or {}).get("mapFeatures") or []
    bbs = [f["bbox"] for f in feats if (f.get("title") or "").startswith(route + ":") and len(f.get("bbox") or []) == 4]
    if not bbs:
        return "lon" if int(re.sub(r"\D", "", route) or 1) % 2 == 0 else "lat"
    lon = max(b[2] for b in bbs) - min(b[0] for b in bbs)
    lat = max(b[3] for b in bbs) - min(b[1] for b in bbs)
    return "lon" if lon > lat else "lat"


def ia_shut_label(route, r):
    """'US 18 blocked both ways, Exit A to B': a closure on Iowa DOT's list as a headline."""
    return f'{route} {r["what"].lower()}{" " + r["way"] if r["way"] else ""}{", " + r["where"] if r["where"] else ""}'


def ia_hub_events_html(run_dir, tz):
    """Iowa hub (D48 follow-up, 2026-12-24): Iowa DOT's full closures and crashes on every interstate, US and Iowa highway,
    from its open data, in its own words, place-named from its winter segments like the road pages. Returns (html, shut):
    shut = [(route, row)] of closures without working hours, for the verdict headline. When the list did not load, one sentence
    says so (never 'no closures')."""
    dot, link = DOT_NAMES["IA"]
    late = feed_late(["ia_events.json", "ia_event_extents.json"])
    pts = load_run_json(run_dir, "ia_events.json") if run_dir else None
    now = REPORTS.fetched or datetime.now(timezone.utc)
    try:
        hw = ia_events.highways(pts, now)
        found = []
        for route in (hw or ([],))[0]:
            seg_route = {"route": route, "order": ia_route_order(run_dir, route)}
            segs = iowa_segments(run_dir, seg_route)
            evs, _ = ia_events.rows(pts, load_run_json(run_dir, "ia_event_extents.json"),
                                    {"route": route.replace(" ", "-"), "order": seg_route["order"]}, segs, now)
            found += [(route, r) for r in evs]
    except Exception as ex:  # a feed changing shape must never stop the deploy
        print(f"Iowa hub events failed: {type(ex).__name__}: {ex}")
        hw = None
    if hw is None:
        return (f'<p class="verdict__meta">Iowa DOT’s closure and crash list did not load at our {hm(REPORTS.fetched, tz)} check: '
                f'see <a href="{link}">511ia.org</a> right before you drive.</p>'), []
    _, other, streets = hw
    found.sort(key=lambda x: (not x[1]["closed"], hw[0].index(x[0]), x[1]["key"]))
    when = f" (list as of our {hm(late['t'], tz)} check)" if late and late.get("shown") and late.get("t") else ""
    first, more = found[:6], found[6:]
    lis = "".join(ia_event_li(route, r, tz) for route, r in first)
    more_html = (f'<details class="segments-more"><summary>{count_of(len(more), "more closure or incident", "more closures and incidents")}</summary>'
                 f'<ul class="checklist">{"".join(ia_event_li(route, r, tz) for route, r in more)}</ul></details>' if more else "")
    counted = ([f'{other} other highway event{"s" if other != 1 else ""} (lane, shoulder and ramp closures, road work, limits)']
               if other else []) + ([f'{streets} on city and county streets'] if streets else [])
    rest = f' Also listed: {" and ".join(counted)}, on <a href="{link}">511ia.org</a>.' if counted else ""
    head_ = (f'<p class="verdict__official">Closures and incidents on Iowa highways, as Iowa DOT lists them{when}:</p>'
             f'<ul class="checklist">{lis}</ul>{more_html}') if found else \
        f'<p class="verdict__official">Iowa DOT lists no full closure or crash on an interstate, US or Iowa highway{when}.</p>'
    credit = f'<p class="verdict__meta">Closure and incident list: {ia_events.CREDIT_HTML}.{rest}</p>'
    return head_ + credit, [(route, r) for route, r in found if r["closed"]]


def ia_event_html(run_dir, c, segs, tz):
    """OWNER D48: Iowa DOT's full closures and crashes on an Iowa road page, from Iowa DOT's open data (ia_events), in its own
    words with its update time. Returns (verdict html, closures for the headline: [rows]). Lane, shoulder and ramp closures and
    road work are counted with a link to 511ia.org. When the list did not load, one sentence says so (never 'no closures')."""
    dot, link = DOT_NAMES["IA"]
    late = feed_late(["ia_events.json", "ia_event_extents.json"])
    pts = load_run_json(run_dir, "ia_events.json") if run_dir else None
    try:
        evs, other = ia_events.rows(pts, load_run_json(run_dir, "ia_event_extents.json"), c, segs, REPORTS.fetched) if pts else (None, 0)
    except Exception as ex:  # a feed changing shape must never stop the deploy
        print(f"Iowa events failed for {c['slug']}: {type(ex).__name__}: {ex}")
        evs, other = None, 0
    if evs is None:
        return (f'<p class="verdict__meta">Iowa DOT\u2019s closure and crash list did not load at our {hm(REPORTS.fetched, tz)} check: '
                f'see <a href="{link}">511ia.org</a> right before you drive.</p>'), []
    when = f" (list as of our {hm(late['t'], tz)} check)" if late and late.get("shown") and late.get("t") else ""
    lis = "".join(ia_event_li(c["route"], r, tz) for r in evs)
    rest = (f' {other} lane, shoulder or ramp closure{"s" if other != 1 else ""} and road work on {e(c["route"])}: '
            f'<a href="{link}">511ia.org</a>.') if other else ""
    head_ = (f'<p class="verdict__meta">Closures and incidents on {e(c["route"])}, as Iowa DOT lists them{when}:</p>'
             f'<ul class="checklist">{lis}</ul>') if evs else \
        f'<p class="verdict__meta">Iowa DOT lists no closure or incident on {e(c["route"])} in Iowa{when}.</p>'
    credit = f'<p class="verdict__meta">Closure and incident list: {ia_events.CREDIT_HTML}.{rest}</p>'
    return head_ + credit, [r for r in evs if r["closed"]]


def hot_rank(s):
    """How early a section belongs in a road page's verdict, from the agency's own wording: 0 closed, 1 no travel advised,
    2 severe driving or chains required (Caltrans R-3), 3 covered or icy (R-2), 4 in places, patches, frost, slush (R-1)."""
    if s["lv"] == "snowice" and "hot" in s:  # NDDOT, MDT and Iowa DOT publish a legend: their own order, from 2
        return s["hot"]
    t = f'{s["cond"]} {s["kind"]}'.lower()  # Iowa DOT's class ("completely covered with ice") is in the kind
    if re.search(r"no travel|travel (is )?not advised", t):
        return 1
    if s["lv"] == "closed":
        return 0
    if s["kind"] in CC_STOP:
        return 1
    if s["kind"].startswith("Chain controls R-"):
        return {"3": 2, "2": 3}.get(s["kind"][-1], 4)
    if re.search(r"severe driving|chains? (are )?required|traction (?:tires|devices) required", t):
        return 2
    if WATER_WORDS.search(t):
        return 3
    if re.search(r"covered|compact|packed|\bic[ey]\b|\bsnow\b", t) and not re.search(r"patch|spots|places|partially|scattered", t):
        return 3
    return 4


def tally_key(lv, kind, segs):
    """Order of a road page's tally lines: by status level, then worst first inside one (ice used to follow snow on I-29, and
    "completely covered" followed "partially covered" on I-80 Iowa, because the lines came in road order)."""
    return (LEVEL_ORDER.index(lv), min(s["hot"] for s in segs) if all("hot" in s for s in segs) else
            hot_rank({"lv": lv, "cond": kind, "kind": kind}))


def hot_list(segs, li, noun, anchor, what):
    """The verdict's list of closed, snowy, icy or flooded sections: worst first, road order within a level, at most HOT_MAX.
    What is left out is counted with a link to the full list (a closed section used to drop out when eight snowy ones
    came before it on the road, and nothing said the list was cut)."""
    hot = sorted((s for s in segs if s["lv"] in ("closed", "snowice") or s.get("notice") or water_in(s["cond"])), key=hot_rank)  # sorted() keeps road order in a level
    if not hot:
        return ""
    more = len(hot) - HOT_MAX
    tail = ""
    if more > 0:
        plain = noun[:-1] if more == 1 else noun
        left = {"snowice" if s["lv"] == "caution" and s.get("notice") else s["lv"] for s in hot[HOT_MAX:]}
        if wet := left - {"closed", "snowice"}:
            left -= wet
            what = what.replace(" or ", ", ") + " or water on the road" if "snowice" in left else "water on the road"
            left.add("snowice")  # the words for what is left out now name the water too
        if "closed" in left:
            shut = "a closure" if any(hot_rank(s) == 0 for s in hot[HOT_MAX:]) else "no travel advised"  # NDDOT, Iowa DOT: not a closure
            what = shut if left == {"closed"} else what.replace(" or ", ", ") + " or " + shut
        tail = f'<li><a href="#{anchor}">{more} more {plain} with {what}</a></li>'
    return f'<ul class="checklist">{"".join(li(s) for s in hot[:HOT_MAX])}{tail}</ul>'


def more_closures(n, agency, anchor):
    """Link to the alerts below when a page names only the first three closure alerts on top."""
    return f'<li><a href="#{anchor}">{n} more {agency} closure alert{"s" if n > 1 else ""}</a> below</li>' if n > 0 else ""


def cc_shared(segs, least=2):
    """{"Chain controls R-2": Caltrans's sentence} for the rules in force at two (least) or more of these checkpoints. The sentence (160 letters) is
    then said once and the checkpoints name the rule: on Highway 88 in a storm it stood there 33 times. least=1: every rule in force whose
    checkpoints all carry one wording (the Q46 box, when it groups checkpoints by route and so names a rule without its words)."""
    said = {}
    for s in segs:
        if s["kind"] in (CC_KIND[k] for k in CC_RULES):
            said.setdefault(s["kind"], []).append(s["cond"])
    return {k: v[0] for k, v in sorted(said.items(), reverse=True) if len(v) >= least and len(set(v)) == 1}


def _shut_ways(rows):
    """Per road, the directions it is closed in ('both' when none is named; two ways = both)."""
    return {(r, frozenset(w) if len(w) == 1 else frozenset({"both"})) for r, w in rows}


def area_shut_label(found, hw):
    """A California road page's closed headline from both of Caltrans's closure sources. The lane closure list's own label while
    the highway text names no other road ('SR 89 closed near Emerald Bay' is more exact), or Caltrans's own from/to stretch for that one
    road when the lane list's place is in its words ('SR 89 closed, Emerald Bay to Bliss Park'); else every road either closes, in
    road_label()'s words: Lake Tahoe read 'SR 89 closed near Emerald Bay' on 2026-12-31 while Caltrans's highway text also had
    I-80, US 50 and SR 267 closed."""
    lcs, said = closures.road_label(found), ca_roads.road_label(hw)
    if said and not lcs:  # the highway text alone: two roads each in its own words when they fit ('I-80 and SR 89 closed in places' otherwise)
        hw_roads = list(dict.fromkeys(ca_roads.route(x["hwy"]) for x in hw["shut"]))
        return (len(hw_roads) == 2 and area_road_labels({"now": []}, hw, hw_roads, _shut_ways)) or said
    if not lcs or not said:
        return lcs or said
    spots = {(x["road"], x["near"]) for x in found["now"] if x["rank"] == 0 and not closures.winter(x)}
    listed = [r for r, _ in sorted(spots)]
    said = [ca_roads.route(x["hwy"]) for x in hw["shut"]]
    roads = list(dict.fromkeys(listed + said))
    ways = _shut_ways
    lane_ways = ways((x["road"], set(x["dirs"] or ())) for x in found["now"] if x["rank"] == 0 and not closures.winter(x))
    hw_ways = ways((ca_roads.route(x["hwy"]), {x["way"] or (w + "bound" if (w := ca_roads.said_way(x["said"])) else "")} - {""})
                   for x in hw["shut"])
    if set(roads) <= set(listed) and all(said.count(r) <= listed.count(r) for r in set(said)) and hw_ways <= lane_ways:
        # likely the same closures: the lane list's place, unless Caltrans's highway text gives the one road's from/to stretch with
        # that place in its words (Highway 89 read 'SR 89 closed near Emerald Bay' on 2027-01-01 while Lake Tahoe, from the same two
        # rows, read 'SR 89 closed, Emerald Bay to Bliss Park'); no length cap, as for the highway text alone
        if len(roads) != 1:
            return lcs
        if own := area_road_labels(found, hw, roads, ways, most=None):
            return own
        # Caltrans gives a from/to stretch that doesn't name the lane list's place: that point must not stand for it (reviewer:
        # 'I-80 closed near Kingvale' for a Colfax to Nevada State line closure); a count of places on the lane list stays
        if any(ca_roads.stretch(x) for x in hw["shut"]) and not lcs.endswith("places"):
            return f"{roads[0]} closed in places"
        return lcs
    if len(roads) == 1:  # the highway text has more closures on that road than the lane list (Luther Pass besides Emerald Bay)
        return f"{roads[0]} closed in places"
    if len(roads) == 2 and (each := area_road_labels(found, hw, roads, ways)):
        return each
    return (" and ".join(roads) if len(roads) == 2 else f"{len(roads)} roads") + " closed in places"


AREA_LABEL_MAX = 90  # letters: two roads' own closure words side by side, else 'A and B closed in places' (one road's stretch alone may reach ~110)


# a page place for a junction ('the SR 203 exit', 'the US 395 junction') and Caltrans's name for it ('the Jct of SR 203', 'Jct I 80')
JCT_PLACE = re.compile(r"(?:the )?(I|US|SR)[- ](\d+) (?:exit|junction|interchange)", re.I)
# (road, junction route) that meet only once on the page's stretch, so Caltrans's 'Jct of SR 203' can only be the page's 'the SR 203
# exit': SR 203 is the Mammoth Lakes spur, leaving US 395 at one place. Not SR 89 and SR 70 (the Greenville Wye and Blairsden, ~45 km
# apart: reviewer 2027-01-02). Add a pair only after checking the map.
JCT_ONCE = {("US 395", "SR 203")}


def _jct(place, road, words, full=False):
    """Caltrans's 'Jct of <route>' for a page junction place on a road where that junction is one place (JCT_ONCE); full: the words are
    only that name, with no 'N of', miles or 'near X' around it."""
    m = JCT_PLACE.fullmatch(place)
    if not m or (road, f"{m.group(1).upper()} {m.group(2)}") not in JCT_ONCE:
        return False
    pat = rf"(?:the )?(?:Jct|Junction) (?:of )?(?:{m.group(1)}[- ]?|Route |Rte ){m.group(2)}\b"
    return bool(re.fullmatch(pat, words, re.I) if full else re.search(rf"\b{pat}", words, re.I))


def place_in_words(place, words, road=""):
    """A lane-list place in Caltrans's highway text: as a whole word ('Emerald Bay'), or a page junction place by Caltrans's 'Jct of'
    name for it ('the SR 203 exit' in 'from the Jct of SR 203 (Inyo Co)', JCT_ONCE roads only). Never a bare route number: 'SR 203'
    alone may be the road itself or any other mention of it."""
    return bool(re.search(rf"\b{re.escape(place)}\b", words, re.I)) or _jct(place, road, words)


def _end_is(place, side, road):
    """One end of Caltrans's stretch is exactly this page place: 'Bridgeport', 'the Jct of SR 203' for 'the SR 203 exit' (JCT_ONCE), or
    'the Jct of SR 182 (in Bridgeport)' for 'Bridgeport'. '5 mi S of Bridgeport', 'Bridgeport to Walker' or 'the Jct of SR 70 (near
    Blairsden)' are not (reviewer 2027-01-02: each would give a longer, shorter or other stretch than Caltrans's)."""
    m = re.fullmatch(r"(.+?)(?: \((in|near) ([^()]+)\))?", side.strip())
    if not m:
        return False  # an empty end (never from stretch(), but a crash here would stop the build)
    core, how, where = m.group(1), m.group(2), m.group(3)
    bare = lambda w: re.sub(r"^the ", "", w.strip(), flags=re.I).lower()
    if how == "in" and bare(where) == bare(place) and re.fullmatch(r"(?:the )?(?:Jct|Junction) (?:of )?\S+ \d+", core, re.I):
        return True  # 'the Jct of SR 182 (in Bridgeport)': the junction is in that town
    return not how and (bare(core) == bare(place) or _jct(place, road, core, full=True))


def ends_match(parts, at, road=""):
    """Both lane-list ends ('the SR 203 exit', 'Bridgeport') are exactly Caltrans's two stretch ends ('the Jct of SR 203 to the Jct of
    SR 182 (in Bridgeport)'), in either order."""
    sides = at.split(" to ") if at else []
    if len(sides) != 2 or len(parts) != 2:
        return False
    return (_end_is(parts[0], sides[0], road) and _end_is(parts[1], sides[1], road)) or (
        _end_is(parts[0], sides[1], road) and _end_is(parts[1], sides[0], road))


def area_road_labels(found, hw, roads, ways, most=AREA_LABEL_MAX):
    """'SR 89 closed near Emerald Bay; I-80 closed, Colfax to the Nevada State line' for two closed roads, each in its own source's words, or ''.
    Lake Tahoe read 'SR 89 and I-80 closed in places' on 2026-12-31 while Caltrans's highway text had I-80 shut from Colfax to the
    Nevada State line, the whole I-80 stretch that page covers. A road named by both sources takes the lane list's place only when the
    highway text has no more closures on it, the same directions (as area_shut_label() does for one road), no from/to stretch of its
    own (that wins) and the lane list's place in its words (reviewer: 'near Kingvale' must not stand for a Colfax to Nevada closure); any road that can't be said in one closure
    with a place, or a label longer than most letters (None: any), gives '' (the caller keeps 'A and B closed in places')."""
    out = []
    for road in roads:
        lane = [x for x in found["now"] if x["rank"] == 0 and not closures.winter(x) and x["road"] == road]
        said = [x for x in hw["shut"] if ca_roads.route(x["hwy"]) == road]
        lane_ways = ways((x["road"], set(x["dirs"] or ())) for x in lane)
        hw_ways = ways((road, {x["way"] or (w + "bound" if (w := ca_roads.said_way(x["said"])) else "")} - {""}) for x in said)
        spots = {x["near"] for x in lane}
        if said and (lane and (len(said) > len(spots) or not hw_ways <= lane_ways) or len(said) > 1):
            return ""  # more closures than one label can carry, or directions that disagree
        if lane and said and (len(spots) != 1 or not (parts := [p for p in re.split(r"^near | to ", next(iter(spots))) if p]) or not all(
                place_in_words(p, ca_roads.stretch(said[0]) or said[0]["said"], road) for p in parts)):
            return ""  # one place on the lane list, in Caltrans's own words for the closure (its from/to stretch when it gives one, never
            # the reason: 'turned around at Tahoma'), or it may be another closure (reviewer round 3)
        # Caltrans's own from/to stretch wins over the lane list's point: 'near Kingvale' can be where traffic is turned back on a
        # Kingvale to Nevada closure (reviewer round 2). A lane 'A to B' whose two ends are both Caltrans's stretch ends is the same
        # closure: it keeps the page's own place names ('the SR 203 exit to Bridgeport', not 'the Jct of SR 203 to the Jct of SR 182
        # (in Bridgeport)'); US 395 read 'closed in places' on 2027-01-02 for that one closure, as the two names did not match
        # and the same directions exactly: a both-ways lane row beside a northbound one must not hide Caltrans's 'closed northbound'
        both = bool(lane and said and len(parts) == 2 and hw_ways == lane_ways and ends_match(parts, ca_roads.stretch(said[0]), road))
        words = (ca_roads.road_label({"shut": said}) if said and not both and (not lane or ca_roads.stretch(said[0]))
                 else closures.road_label({"now": lane}))
        if not words or re.fullmatch(rf"{re.escape(road)} closed(?: \w+bound)?", words) or " in " in words and words.endswith("places"):
            return ""  # no place: 'SR 89 closed' beside a located road would read as all of SR 89
        out.append(words)
    label = "; ".join(out)
    return label if most is None or len(label) <= most else ""


def build_caltrans_area(c, segs, cams, fetched, chain_rules, trucks=(), manifest=None, late=None, found=None, hw=None):
    """A Caltrans chain-control area page (e.g. /roads/big-bear/): every chain-control point on the routes in,
    wording as published, plus the Caltrans cameras on the climbs and the NWS forecast. found: closures.on_road(), or None
    when Caltrans's lane closure list did not load; hw: ca_roads.on_road(), or None when its highway text did not load.
    Returns (html, worst, label, board note)."""
    tz = ZoneInfo(c.get("tz", "America/Los_Angeles"))
    checked = fetched.astimezone(tz).strftime("%-I:%M %p %Z")
    dot, link = DOT_NAMES["CA"]
    order = ["closed", "snowice", "caution", "clear", "unknown"]
    segs = cc_winter(segs, found)
    live = [s for s in segs if s["kind"] != CC_GATED] or segs  # what the headline is about; a gate shut all winter is named after it
    gated = "" if len(live) == len(segs) else ("; " + " and ".join(dict.fromkeys(
        s["where"].title() if s["where"].isupper() else s["where"] for s in segs if s["kind"] == CC_GATED)) + " closed for the winter")
    worst = min((s["lv"] for s in live), key=order.index) if segs else "unknown"
    kinds = list(dict.fromkeys(s["kind"] for s in live if s["lv"] == worst))
    label = ("No chain controls now" if worst == "clear" else
             (kinds[0] if len(kinds) == 1 else "Chain controls in effect") if worst in ("snowice", "caution") else LEVELS[worst][1])
    # held, escorted or metered traffic is at one checkpoint of many: the headline names it, before any chain code
    first = next((k for k in CC_STOP if k in kinds), next((k for k in kinds if worst == "caution" and k != CC_KIND["W"]), None))
    if first:
        held = [s for s in segs if s["kind"] == first]
        label = cc_held(first, cc_way(s["dir"] for s in held), cc_one_highway(held, segs)) + cc_at([s["where"] for s in held])
    shut = list(dict.fromkeys(s["where"] for s in live if s["lv"] == "closed"))
    if worst == "closed" and any(s["lv"] != "closed" for s in segs):
        label = cc_shut_label([s for s in live if s["lv"] == "closed"], segs)
    late_note, asked = late_html(late, "Caltrans", link, dot, tz, "chain-control list"), report_time(late, checked, tz)
    if late and label.endswith(" now"):
        label = label[:-4]
    if late and late["none"]:
        gone = [x["name"] for x in c["cc_routes"] if {reports.cc_name(d) for d in cc_dists(x, c)} & set(late["none"])]
        if segs:  # one Caltrans district of several is missing: never "No chain controls now" for checkpoints we can't see
            late_note = (f'<p class="verdict__stale">Caltrans\u2019s list did not load for {e(" and ".join(gone))} at our '
                         f'{hm(fetched, tz)} check, so those checkpoints are missing or incomplete here. Check <a href="{link}">{dot}</a>.</p>')
        if worst not in ("closed", "snowice"):
            worst, label = "unknown", "Report only partly loaded" if segs else "Report not loaded"
    if road_shut := area_shut_label(found, hw):
        # a full closure on Caltrans's lane closure list, or one its highway text names (OWNER D41), comes before any chain code
        worst, label = "closed", road_shut
    name, short, path = c["name"], c["short"], f"/roads/{c['slug']}/"
    names = [x["name"] for x in c["cc_routes"]]
    route_words = c.get("route_words") or (  # I-5 California: two stretches of one route
        (", ".join(names[:-1]) + " and " + names[-1]) if len(names) > 1 else names[0])  # one-route pages (Highway 50)
    title = f"{short} Road Conditions, Chain Controls & Webcams | Conditions Now"
    fcp = c.get("fc") or {}
    on = c.get("on") or f"the roads to {short}"  # e.g. "US 395 and SR 203" for a highway page
    ask = f"Are chains required on {c['on']}?" if c.get("on") else f"Are chains required to {short}?"
    desc = (f"{ask} Caltrans chain controls for every checkpoint on {route_words}, "
            f"live Caltrans cameras and the {fcp.get('name', short)} forecast. Updated about every 15 minutes; open for the latest.")
    by_kind = {}
    for s_ in segs:
        by_kind.setdefault((s_["lv"], s_["kind"]), []).append(s_)
    tally = "".join(f'<li class="{LEVELS[lv][0]}"><span class="status-mark">{len(v)} of {len(segs)} checkpoints: '
                    f'{e(kind[:1].lower() + kind[1:])}</span></li>'
                    for (lv, kind), v in sorted(by_kind.items(), key=lambda x: (x[0][1] == CC_GATED, tally_key(*x[0], x[1]))))
    active = [s for s in segs if s["lv"] in ("closed", "snowice", "caution")]
    shared = cc_shared(segs)
    rule_now = "".join(f'<li><strong>{e(k.replace("Chain controls ", ""))}</strong>: \u201c{e(v)}\u201d</li>' for k, v in shared.items())
    rule_now = f'<ul class="checklist">{rule_now}</ul>' if rule_now else ""
    # Q46 box: Caltrans's own words, first sentence (who needs chains); the whole wording opens the checkpoints fold. When the box groups
    # checkpoints by route (simple_where, below) a rule at one checkpoint is only named there ('chain controls R-1 at 1'), so it is quoted too
    # (Q46 P3, storm 2026-12-31); with fewer active checkpoints its row in the box already carries Caltrans's whole sentence.
    in_box = cc_shared(segs, least=1) if len(active) > SIMPLE_HOT_MAX else shared
    rule_first = "".join(f'<li><strong>{e(k.replace("Chain controls ", ""))}</strong>: \u201c{e(f)}{"" if f == v.strip() else " \u2026"}\u201d</li>'
                         for k, v in in_box.items() for f in [re.split(r"(?<=\.)\s", v.strip(), maxsplit=1)[0]])
    if any(re.split(r"(?<=\.)\s", v.strip(), maxsplit=1)[0] != v.strip() for v in in_box.values()):  # cut: say where the rest is (carry chains, trailers)
        rule_first += '<li><a href="#sections">The rest of Caltrans\u2019s wording</a> and every checkpoint</li>'
    rule_first = f'<ul class="checklist">{rule_first}</ul>' if rule_first else ""
    def by_route():
        """A storm: one line per route, so a long first route (I-80, 36 checkpoints) can't push the others off the list."""
        lines = []
        for rt in names:
            rs = [s for s in segs if s["route"] == rt]
            on_rt = sorted((s for s in rs if s in active), key=hot_rank)
            if not on_rt:
                continue
            at = []
            for k in dict.fromkeys(s["kind"] for s in on_rt):
                pts = [s["where"] for s in on_rt if s["kind"] == k]
                spots = list(dict.fromkeys(pts))
                named = not k.startswith("Chain controls") and len(spots) <= 2
                way = cc_way(s["dir"] for s in on_rt if s["kind"] == k)
                k = f"{k} {way}" if way and k.startswith("Chain controls") else cc_held(k, way)
                at.append(k[:1].lower() + k[1:] + (cc_at(spots) if named else f" at {len(pts)}"))
            lines.append(f'<li><strong>{e(rt)}</strong>: {e("; ".join(at))} ({len(rs)} checkpoint{"s" if len(rs) > 1 else ""} in all)</li>')
        return f'<ul class="checklist">{"".join(lines)}</ul>'
    # Q46: the simpler page's box groups by route from 4 active checkpoints (Highway 89 2026-12-29: 6 rows, two the same, 2.2 phone screens)
    simple_where = by_route() if len(active) > SIMPLE_HOT_MAX else None
    if len(active) > HOT_MAX and len({s["route"] for s in active}) > 1:
        where_now = by_route()
    else:
        where_now = hot_list(segs, lambda s: (
            f'<li><strong>{e(s["route"])}</strong> {e(s["where"])}{", " + e(s["dir"]) if s["dir"] else ""}: {e(s["cond"] if len(active) <= HOT_MAX and s["kind"] not in shared else s["kind"])}</li>'),
            "checkpoints", "sections", "chain controls or a traffic notice" if any(s["notice"] for s in active) else "chain controls")
    held_by = {}  # highway -> directions in which Caltrans holds traffic: its signs there can say why
    for s_ in segs:
        if s_["kind"] == CC_KIND["HT"]:
            held_by.setdefault(cc_highway(s_), set()).add(s_["dir"])
    sign_now = "".join(f'<li><strong>Caltrans {got[2]}</strong>, {e(road)} at {e(got[0])}: \u201c{e(got[1])}\u201d</li>' for road, ways in held_by.items()
                       if (got := sign_words([x for x in c.get("lcs") or [] if x["name"] == road], ways - {""}, tz)))
    sign_now = f'<ul class="checklist">{sign_now}</ul>' if sign_now else ""
    truck_now = truck_html = ""
    if trucks:  # Caltrans truck screening (TS): trucks stop and must carry chains; the car rows above still apply
        by_text, by_road = {}, {}  # Caltrans posts the same wording at each screening point: one line and one note per wording
        for t in trucks:  # by highway, not our route group ("SR 89 Luther Pass to Lake Tahoe and Sierraville Sierraville", live 2027-01-01)
            by_road.setdefault(t["cond"], {}).setdefault((cc_highway(t) or t["route"], t["route"]), []).append(t)  # one entry per group
            by_text.setdefault(t["cond"], []).append(t)
        truck_now = "".join(f'<li><strong>Trucks</strong> {e("; ".join(cc_truck_spots(r[0], t) for r, t in roads.items()))}: {e(cond.split(".")[0].strip())}.</li>' for cond, roads in by_road.items())
        truck_now = f'<ul class="checklist">{truck_now}</ul>'
        truck_html = "".join(f'<p class="note"><strong>Trucks on {e(cc_truck_where(w))}:</strong> {e(cond)}</p>'
                             for cond, w in by_text.items())
    # Q37 (SERP 2026-12-09): chain-control searches ("chain control on highway 50") get the question answered first,
    # yes or no, with the Caltrans check time. The board/hub label (returned) keeps its short form.
    n_cc = sum(1 for s in segs if s["kind"].startswith("Chain controls"))
    if worst == "snowice" and not first:
        ans = "Yes: " + (kinds[0][:1].lower() + kinds[0][1:] if len(kinds) == 1 else "chain controls in effect") + cc_roads(segs)
    elif worst == "clear":
        ans = "No chain controls" if late else "No chain controls now"
    else:  # closed, held, escorted, metered, a notice or unknown: say that; chain points elsewhere still show in the tally and list below
        ans = label + (f" (chain controls at {n_cc} checkpoint{'s' if n_cc > 1 else ''})" if n_cc else "")
    if worst != "unknown" and not road_shut:
        ans, label = ans + gated, label + gated
    shut_first, shut_rest = road_closures_html(c, found, bool(shut), hw)
    # Q46 box: one line for trucks (Caltrans's wording for each screening point is in the checkpoints fold, truck_html)
    truck_line = (f'<ul class="checklist"><li><strong>Trucks</strong>: Caltrans truck rules at {count_of(len(trucks), "checkpoint")}. '
                  f'<a href="#sections">See Caltrans\u2019s words</a></li></ul>') if trucks else ""
    simple_box = (f'<section data-nosnippet class="verdict {LEVELS[worst][0]}" aria-label="Current chain controls">'
                  f'<p class="verdict__source">Is chain control in effect on {e(on)}? {dot}, checked {asked}</p>'
                  f'<h2 class="verdict__label">{e(re.sub(r" [(]chain controls at [0-9]+ checkpoints?[)]", "", ans) if n_cc and len(by_kind) > 1 else ans)}</h2>'
                  f'{late_note}{shut_first}{sign_now}'
                  f'<ul class="tally">{tally}</ul>{rule_first}{simple_where or where_now}{truck_line}'
                  f'{shut_rest}'
                  f'<p class="verdict__meta">Crashes are not included here: check <a href="{link}">QuickMap</a> right before you drive.</p></section>')
    verdict_html = (f'<section data-nosnippet class="verdict {LEVELS[worst][0]}" aria-label="Current chain controls">'
                    f'<p class="verdict__source">Is chain control in effect on {e(on)}? {dot}, checked {asked}</p>'
                    f'<h2 class="verdict__label">{e(ans)}</h2>{late_note}{shut_first}{sign_now}'
                    f'<ul class="tally">{tally}</ul>{rule_now}{where_now}{truck_now}'
                    f'{shut_rest}'
                    f'<p class="verdict__meta">Chain-control wording as published by Caltrans. Crashes are not included here: check <a href="{link}">QuickMap</a> right before you drive.</p></section>')
    seg_html = ""
    for spec in c["cc_routes"]:
        rs = [s for s in segs if s["route"] == spec["name"]]
        if not rs:
            continue
        def li(s):
            return (f'<li class="{LEVELS[s["lv"]][0]}"><span class="status-mark">{e(s["kind"] if s["kind"] in shared else s["cond"])}</span>'
                    f'<span class="segments__where">{e(s["where"])}{" (" + e(s["dir"]) + ")" if s["dir"] else ""}</span></li>')
        hot = [s for s in rs if s["lv"] != "clear"]
        calm = len(rs) - len(hot)
        top = "".join(li(s) for s in hot)
        if calm:
            top += (f'<li class="is-clear"><span class="status-mark">No chain controls at '
                    f'{"any of the " if not hot and calm > 1 else ""}{calm} {"other " if hot else ""}checkpoint{"s" if calm > 1 else ""}</span></li>')
        seg_html += (f'<h3>{e(spec["name"])}: {e(spec["via"])}</h3><ul class="segments">{top}</ul>'
                     f'<details class="segments-more"><summary>All {len(rs)} {e(spec["name"])} checkpoints</summary>'
                     f'<ul class="segments">{"".join(li(s) for s in rs)}</ul></details>')
    if not seg_html:
        seg_html = f'<ul class="segments"><li class="is-unknown"><span class="status-mark">{"Report not loaded" if late else "No current report"}</span></li></ul>'
    cam_html = "".join(
        f'<figure class="cam{old_cls(m, fetched)}"><img src="{m["site_url"]}" alt="{e(short)} road webcam: {e(m["title"])}" '
        f'width="640" height="480" {LAZY if i else ""}decoding="async">'
        f'<figcaption data-nosnippet><span>{e(m["title"])}</span>{cam_when(m, fetched, checked, tz)}'
        f'<a class="cam__live" href="{e(m["url"])}" rel="noopener">Newest image from Caltrans</a></figcaption></figure>'
        for i, m in enumerate(cams)) or no_cams_html(manifest or {}, c["slug"])
    nws = weather.bundle(fcp["lat"], fcp["lon"]) if fcp else {}
    # Q15: "Next 12 hours" card at the forecast point; needs that point's elevation (config fc.elev_ft, USGS 3DEP)
    has_fc = bool(fcp.get("elev_ft") and fcp.get("spot"))
    now_utc = datetime.now(timezone.utc)
    # NWS alerts along the whole page (2026-12-17: the I-5 page asked only at Black Butte, 600 miles from the Grapevine). When
    # they loaded for every place, the card for one point leaves alerts to them; when not, it keeps its own.
    many = len({x["route"] for x in c["cc_routes"]}) > 1
    road_html = road_alerts_html(c, on, fetched, tz, "Caltrans chain-control points and cameras", "chain controls",
                                 "these roads" if many else "this road")
    got = ROAD_NWS.get(c["slug"])
    along = bool(got) and got["alerts"] is not None and got["n"] == got["of"]
    if nws and along:
        nws = {**nws, "alerts": [], "old": {k: v for k, v in nws["old"].items() if k != "alerts"}}
    out_html = (outlook_html(nws, fcp, now_utc, tz, place=fcp["spot"], there="there",
                             above="the chain controls above", at=f' at {fcp["spot"]}', spot=fcp["note"]) if has_fc else "")
    # board note from the same outlook() and clock as the card, so the row and the page agree
    note = fc_note(outlook(nws, fcp["elev_ft"], now_utc, tz, place=fcp["spot"], there="there")) if has_fc else ("", "")
    if along:
        soon, later = road_note(c["slug"], fetched, tz)
        here = note[0].replace("NWS forecast: ", f'NWS forecast for {fcp["spot"]}: ', 1) if note[0] else ""
        note = "; ".join(x for x in (soon, here) if x), later
    rel = c.get("related") or []
    related_html = (f'<h2>Pass pages on these roads</h2><ul class="checklist">' + "".join(
        f'<li><a href="/passes/{e(x["slug"])}/">{e(x["name"])}</a></li>' for x in rel) + "</ul>") if rel else ""
    trail = [(HOME_CRUMB, "/"), ("California", "/states/california/"), (short, None)]
    body = f"""
{crumbs_html(trail)}
<h1 class="page-title">{e(short)} road conditions and chain control</h1>
<p class="route-line">{shield(c['route'])}<span>{e(route_words)} between {e(c['between'])}</span></p>
{verdict_html}
{road_html}
{out_html}
<h2 id="sections">Chain controls on {e(on)}</h2>
{seg_html}{truck_html}
<p class="note">Every in-service Caltrans chain-control checkpoint on these routes, in order along each route; signs that only hold traffic or say \u201cwatch for snow\u201d are listed when in use. Wording from <a href="{link}">{dot}</a>, checked {asked}.{" " + e(c["scope_note"]) if c.get("scope_note") else ""}</p>
<h2>{e(short)} road webcams</h2>
<div class="cams">{cam_html}</div>
<p class="note">Camera images from Caltrans. {e(c.get("cam_note", ""))}{road_cards(manifest, c["slug"], "Caltrans")}</p>
{related_html}
<h2>{e(fcp.get("name", short))} weather</h2>
{weather_html(nws, fcp, f'Forecast from the National Weather Service, {e(fcp.get("note", ""))}', now_utc, tz, fcp.get("spot") or "this place") if fcp else ""}
{rules_html("CA", chain_rules)}
<!--ROADS-->
<h2>Before you go</h2>
<ul class="checklist"><li>Check chain controls and closures on <a href="{link}">{dot}</a> right before you leave.</li>
<li>Carry chains from November to April. Controls can start within the hour once snow falls.</li></ul>
"""
    if SIMPLE:  # Q46 road pages step 2 (OWNER D64): same facts, pass-page order; a failure keeps the old layout
        try:
            first_note = re.split(r"(?<=\.)\s", c.get("cam_note", "").strip(), maxsplit=1)[0]  # where the cameras are, in the config's words
            rules = rules_html("CA", chain_rules)
            body = simple_road_body(
                trail=trail, h1=f"{e(short)} road conditions and chain control",
                route_line=f'<p class="route-line">{shield(c["route"])}<span>{e(route_words)} between {e(c["between"])}</span></p>',
                status=simple_box, cams=cams, name=short, route=route_words, order="",
                none_html="" if cams else cam_html + (f'<p class="note">{e(c["cam_note"])}</p>' if c.get("cam_note") else ""),
                one_html=(f'<div class="cams">{cam_html.replace(LAZY, "")}</div><p class="note">{cam_credit("Caltrans", copied=True)}'
                          f'{road_cards(manifest, c["slug"], "Caltrans")}</p>') if len(cams) == 1 else None,
                fetched=fetched, tz=tz, credit_line=cam_credit("Caltrans", copied=True),
                strip_note=lambda many: (e(c.get("cam_note", "").strip()) or "Caltrans camera on these roads:") if many == "The only" else
                                        f'{many} Caltrans cameras. {e(first_note)}'.strip(),
                weather=road_alerts_html(c, on, fetched, tz, "Caltrans chain-control points and cameras", "chain controls",
                                         "these roads" if many else "this road", open_n=2) + (weather_now_html(nws, fcp, now_utc, tz, fcp.get("name", short), place=fcp["spot"], there="there",
                                                      spot=fcp.get("note") or "for this spot") if has_fc else ""),
                folds=[("sections", f'Chain controls on {e(on)}{f" ({len(segs)} checkpoints)" if len(segs) > 1 else ""}',
                        f'{f"<p>Caltrans\u2019s words for the chain controls in effect:</p>{rule_now}" if rule_now and rule_now != rule_first else ""}'
                        f'{seg_html}{truck_html}<p class="note">Every in-service Caltrans chain-control checkpoint on these routes, in order along each '
                        f'route; signs that only hold traffic or say \u201cwatch for snow\u201d are listed when in use. Chain-control wording as published by '
                        f'<a href="{link}">{dot}</a>, checked {asked}.{" " + e(c["scope_note"]) if c.get("scope_note") else ""}</p>'),
                       ("cams", f"All {len(cams)} cameras" if len(cams) > 1 else "", (
                           f'<div class="cams">{cam_html}</div><p class="note">Camera images from Caltrans. {e(c.get("cam_note", ""))}'
                           f'{road_cards(manifest, c["slug"], "Caltrans")}</p>') if len(cams) > 1 else ""),
                       ("forecast", f'{e(fcp.get("name", short))} forecast', (out_html + weather_html(
                           nws, fcp, f'Forecast from the National Weather Service, {e(fcp.get("note", ""))}', now_utc, tz,
                           fcp.get("spot") or "this place")) if fcp else ""),
                       ("rules", "Chain rules", drop_h2(rules)),  # closed: Caltrans's own words for the rule in effect are in the box
                       ("about", "Before you go",
                        f'<ul class="checklist"><li>Check chain controls and closures on <a href="{link}">{dot}</a> right before you leave.</li>'
                        f'<li>Carry chains from November to April. Controls can start within the hour once snow falls.</li></ul>')],
                related=related_html, tail="")
        except Exception as ex:
            print(f"simple road layout failed for {c['slug']}: {type(ex).__name__}: {ex}")
    img = f'{BASE}/cams/{cams[0]["pass"]}/{cams[0]["cam"]}.jpg' if cams else None
    ld = {"@context": "https://schema.org", "@type": "WebPage", "@id": f"{BASE}{path}", "url": f"{BASE}{path}",
          "name": title, "description": desc, "inLanguage": "en-US",
          "isPartOf": {"@type": "WebSite", "name": "Conditions Now", "url": f"{BASE}/"},
          "breadcrumb": crumbs_ld([(n, f"{BASE}{u or path}") for n, u in trail])}
    page = head(title, desc, path, social(title, desc, path, img, f"{short} road webcam") + json_ld(ld)) + body + FOOT
    return page, worst, label, note


def worst_of(segs, agency, source):
    """What a road row's status stands for: "worst of 20 ODOT reports", or the plain words for one report or none. Sections
    without a report are counted apart: I-84 Idaho said "Dry, worst of 16 segments" while 3 of the 16 had no report."""
    noun = "segment" if source in SEGMENT_SOURCES else "report"
    n, k = len(segs), sum(1 for s in segs if not s["cond"].startswith("No report"))
    if n < 2:
        return f"the only {agency} {noun} now" if n else f"no {agency} {noun}s now"
    left, none = n - k, "no report" if noun == "segment" else "no road condition"
    if not k:
        return f"{n} {agency} {noun}s, all with {none}"
    if not left:
        return f"worst of {n} {agency} {noun}s"
    return (f"worst of {k} {agency} {noun}s" if k > 1 else f"from 1 {agency} {noun}") + f"; {left} more {'has' if left == 1 else 'have'} {none}"


def old_reports(segs, expired):
    """(words, loud) for the reports on a road that are old by its agency's rule (CORRIDOR_AGENCY "expired"), ("", False)
    when none are. Loud: at least half of them, or every report behind the headline, so the headline itself is old news."""
    old = [s for s in segs if s["expired"]]
    if not old or not expired:
        return "", False
    top = min((s["lv"] for s in segs), key=LEVEL_ORDER.index)
    words = expired if len(old) > 1 else re.sub(r"^are ", "is ", re.sub(r"^were ", "was ", expired))
    return (f"{len(old)} of {len(segs)} {words}" if len(segs) > 1 else f"this report {words}",
            len(old) * 2 >= len(segs) or all(s["expired"] for s in segs if s["lv"] == top))


def road_old_tag(segs, expired):
    """The old-report note on a road's board row, as pass rows have (stale_tag)."""
    words, loud = old_reports(segs, expired)
    if not words:
        return ""
    if len(segs) == 1 and segs[0]["updated"] and "hours ago" in expired:
        age = (datetime.now(timezone.utc) - segs[0]["updated"]).total_seconds() / 3600
        return f'<span class="pass-row__stale">Old report: {age_words(age)} old</span>'
    words = re.sub(r"^this report is ", "", words)
    if loud:
        return f'<span class="pass-row__stale">Old report{"s" if len(segs) > 1 else ""}: {e(words)}</span>'
    return f'<span class="pass-row__road">{e(words)}</span>'


def top_shows(alerts, r):
    """Is this alert one of those a road page quotes in its verdict?"""
    return any(x is r for x in wa_alerts.road_top(alerts)[:ROAD_TOP_MAX])


ROAD_TOP_MAX, ROAD_ALERTS_OPEN = 3, 6  # alerts in a road page's verdict; with more alerts than this, road work is folded


def patches_only(worst_segs):
    """True when every snow-coloured report on a road puts snow or ice on only part of it ('Packed Snow Patches', 'Icy Patches',
    'Spots of ice'): the road page's headline is then SNOW_IN_PLACES, as on the pass pages (in_places()), not 'Snow or ice on the
    road' (I-90 Montana 2027-01-01 said that over 6 sections that were all patches). Every published word counts (kind and cond:
    MDT's and NDDOT's kind is only the top word, Idaho 511's leaves out a special condition when the surface already sets the colour),
    so not when any of them names a chain rule, harsh words ('Travel Not Advised') or snow on all of the road ('Icy Patches; Slush',
    Idaho 511's 'Drifting Snow')."""
    def words(s):
        return "; ".join(x for x in (s.get("kind"), s.get("cond")) if x)
    return bool(worst_segs) and all(
        not s.get("chains") and snow_spread(words(s)) == "In places" and not HARSH_WORDS.search(words(s))
        and not re.search(r"\bchains?\b|\btraction (?:tires|devices)\b|\br-[123]\b", words(s), re.I)
        for s in worst_segs)


def build_report_corridor(c, segs, cams, fetched, alerts=(), manifest=None, late=None, late_alerts=None):
    """A report-list road page (Q20a): every official report on the route, wording as published, plus the agency's cameras
    along it. ODOT TripCheck road & weather reports (/roads/i-84-oregon/; "order": west-east for US 26, south-north for
    I-5) or Idaho 511 road-condition segments (/roads/i-84-idaho/). Returns (html, worst, label)."""
    ag = CORRIDOR_AGENCY[c["source"]]
    st_code = ag["state"]
    stname = STATE_NAMES[st_code]
    tz = ZoneInfo(c.get("tz", "America/Los_Angeles"))
    checked = fetched.astimezone(tz).strftime("%-I:%M %p %Z")
    dot, link = DOT_NAMES[st_code]
    order = ["closed", "snowice", "caution", "clear", "unknown"]
    worst = min((s["lv"] for s in segs), key=order.index) if segs else "unknown"
    kinds = list(dict.fromkeys(s["kind"] for s in segs if s["lv"] == worst))
    label = kinds[0] if len(kinds) == 1 and worst != "unknown" else LEVELS[worst][1]
    if worst == "snowice" and len(kinds) > 1 and patches_only([s for s in segs if s["lv"] == worst]):
        label = SNOW_IN_PLACES  # MDT 'Packed Snow Patches' + 'Icy Patches' read 'Snow or ice on the road' (I-90 Montana 2027-01-01)
    if worst == "closed" and all(hot_rank(s) == 1 for s in segs if s["lv"] == "closed"):
        label = "No travel advised"  # NDDOT: not a closure, so never call it one
    elif worst == "closed" and label == "Closed":
        label = closed_label(segs, c["route"]) or label  # where, not "Closed" for the whole road
    severe = [s for s in segs if s["kind"] == "Severe driving conditions"]  # MDT: above snow in its legend, so it is the headline
    if severe and worst == "snowice":
        label = severe[0]["kind"] + (" in places" if len(severe) < len(segs) else "")
    late_note, asked = late_html(late, ag["agency"], link, ag["site"], tz), report_time(late, checked, tz)
    no_alerts = bool(late_alerts and late_alerts["none"])  # the alerts feed did not load: never "no alerts"
    if late and late["none"]:
        if segs:  # WSDOT: pass reports and road reports are two feeds
            late_note = (f'<p class="verdict__stale">Some of {e(ag["agency"])}\u2019s reports did not load at our {hm(fetched, tz)} check, '
                         f'so this list is incomplete. Check <a href="{link}">{ag["site"]}</a>.</p>')
        if worst not in ("closed", "snowice"):
            worst, label = "unknown", "Reports only partly loaded" if segs else "Report not loaded"
    shut = wa_alerts.road_label(alerts, c["route"])
    if shut:  # a closure on the agency's list comes before any report on the surface
        worst, label = "closed", shut
    short, path = c["short"], f"/roads/{c['slug']}/"
    title = f"{short} {stname} Road Conditions & Webcams | Conditions Now"
    wsdot_pass_names = " and ".join(re.sub(r"\s+(I-\d+|US \d+|SR ?\d+)$", "", w["name"]).strip()  # "Manastash Ridge"
                                    for w in c.get("wsdot_passes", []))
    desc = (f"{short} road conditions across {stname}, {c['between']}: {ag['desc'].format(route=c['route'], passes=wsdot_pass_names)} "
            f"and {len(c['cams'])} live cameras. Updated about every 15 minutes; open for the latest.")
    noun = "segments" if c["source"] in SEGMENT_SOURCES else "reports"
    agency = ag["agency"]
    by_kind, both_note = {}, ""
    if any(s_.get("chains") and s_["surface"][1] != "No report" for s_ in segs):
        both_note = "One report can give both a road surface and a chain rule, so these counts overlap. "
    if any(s_.get("chains") for s_ in segs):  # ODOT: a report can say both "Spots of Ice" and "Carry Chains", so count each
        for s_ in segs:
            if s_["surface"][1] != "No report" or not s_["chains"]:
                by_kind.setdefault(s_["surface"], []).append(s_)
        for s_ in segs:
            if s_["chains"]:
                lv_ = classify({"road": "", "restrictions": [("Chains and tires", s_["chains"])]})
                by_kind.setdefault((lv_, rule_kind(s_["chains"])), []).append(s_)
    else:
        for s_ in segs:
            by_kind.setdefault((s_["lv"], s_["kind"]), []).append(s_)
    tally = "".join(f'<li class="{LEVELS[lv][0]}"><span class="status-mark">'
                    f'{f"{len(v)} of {len(segs)} {noun}" if len(segs) > 1 else f"1 {noun[:-1]}"}: '
                    f'{e(kind[:1].lower() + kind[1:])}</span></li>'
                    for (lv, kind), v in sorted(by_kind.items(), key=lambda x: tally_key(*x[0], x[1])))

    def where(s):
        if s["mp"] is None:  # WSDOT reports name their section in words, with no mileposts
            return s["where"] + (f' ({s["dir"]})' if s["dir"] else "")
        mp = f'MP {s["mp"]:g}' + (f'–{s["mp2"]:g}' if s["mp2"] != s["mp"] else "")
        return f'{s["where"]}, {mp}' + (f' ({s["dir"]})' if s["dir"] else "")

    def when(s):
        if not s["updated"]:
            return ""
        t = s["updated"].astimezone(tz).strftime("%-I:%M %p %Z, %b %-d")
        return f'{ag["agency"]} report updated {t}' + (f'. {ag["expired_one"]}' if s["expired"] and ag["expired_one"] else "")
    where_now = hot_list(segs, lambda s: f'<li><strong>{e(where(s))}</strong>: {e(s["cond"])}</li>', noun, "sections",
                         "snow, ice or required chains" if c["source"] in ("odot-rw", "wsdot-alerts") else "snow or ice")
    old_words, old_loud = old_reports(segs, ag["expired"])
    old_loud = old_loud and not shut  # the headline is then the alert, not a report
    trust = "trust the cameras more" if cams else f'check <a href="{link}">{ag["site"]}</a> too'  # Idaho refused: no image here
    old_note = (f'<p class="verdict__stale">Old report{"s" if len(segs) > 1 else ""}: {e(old_words)}, so {trust}.</p>'
                if old_loud else "")
    alerts_now = ""  # right under a closure headline, else after the report counts
    if c["source"] in ALERTS:
        top = wa_alerts.road_top(alerts)
        if top:
            alerts_now = ('<ul class="checklist">' + "".join(
                f'<li><strong>{agency} {"closure" if r["closed"] and not r["planned"] else "alert"}</strong>'
                f'{", " + e(r["at_words"]) if r["at_words"] else ""}{", " + e(alert_time(r["updated"], tz)) if r["updated"] else ""}: {e(alert_quote(r))}</li>' for r in top[:ROAD_TOP_MAX])
                + (f'<li><a href="#alerts">{len(top) - ROAD_TOP_MAX} more {agency} alert{"s" if len(top) > ROAD_TOP_MAX + 1 else ""}</a> below</li>' if len(top) > ROAD_TOP_MAX else "")
                + "</ul>")
    closed_html = ""
    if c["source"] in ALERTS and not shut:
        look = f'check <a href="{link}">{ag["site"]}</a> right before you drive.'
        when_list = f"{agency}\u2019s alert list, checked {report_time(late_alerts, checked, tz)},"
        maybe = wa_alerts.maybe_shut({"rows": alerts})
        hours = " One is listed for other hours or days, below." if any(r.get("later") and r.get("full") for r in alerts) else \
            " An alert below speaks of a planned closure: read its hours." if any(r.get("plans") for r in alerts) else ""
        closed_segs = [s_ for s_ in segs if s_["lv"] == "closed"]
        noted = next((s_ for s_ in segs if s_.get("note")), None)  # a closure still to come, or of one lane
        closed_html = '<dl class="answers"><dt>Road closed?</dt><dd>' + (
            f'<strong>Yes, see the closed {noun if len(closed_segs) > 1 else noun[:-1]} above</strong> <span class="verdict__quote">{e(agency)}\u2019s road report says closed there: {look}</span>' if any(hot_rank(s_) == 0 for s_ in closed_segs) else
            f'<strong>No travel advised</strong> <span class="verdict__quote">{e(agency)} advises against travel on the {noun} above{"; its alert list did not load at this check" if no_alerts else ""}: {look}</span>' if closed_segs else
            f'<strong>Not reported</strong> <span class="verdict__quote">{e(agency)}\u2019s alert list did not load at this check: {look}</span>' if no_alerts else
            f'<strong>See {e(agency)}\u2019s alert above</strong> <span class="verdict__quote">It speaks of a closure, blocked lanes or a limit for some traffic: read it, and {look}{hours}</span>' if maybe and top_shows(alerts, maybe[0]) else
            f'<strong>See {e(agency)}\u2019s report</strong> <span class="verdict__quote">{e(noted["where"].split(" (")[0])}: {e(said_quote(noted["note"]))}. {look[:1].upper() + look[1:]}</span>' if noted else
            f'<strong>No closure listed</strong> <span class="verdict__quote">{e(when_list)} marks none on {e(c["route"])} in {stname} now.{hours} '
            f'A new crash or storm closure may not be on it yet: {look}</span>') + "</dd></dl>"
    head_line = (f"{right_now(late_alerts, tz)} on {e(short)} in {stname}" if shut else
                 f'{right_now(late, tz)}, {"the only" if len(segs) == 1 and not late_note else "worst"} {noun[:-1]} on {e(short)} in {stname}')
    box_top = (f'<section data-nosnippet class="verdict {LEVELS[worst][0]}" aria-label="Current road status">'
               f'<p class="verdict__source">{head_line}, from {dot}</p>'
               f'<h2 class="verdict__label">{e(label)}</h2>{late_note}{old_note}'
               f'{alerts_now if shut else ""}<ul class="tally">{tally}</ul>{"" if shut else alerts_now}{where_now}{closed_html}')
    meta_words = (f'{both_note}Wording as published by {ag["agency"]}. {ag["meta"]}'
                  f'{f"; {e(old_words)}, so {trust}" if old_words and not old_loud else ""}. ')
    box_end = (f'<a href="#alerts">{len(alerts)} {agency} alert{"s" if len(alerts) > 1 else ""} on {e(c["route"])}</a> below.</p></section>' if alerts else
               "</p></section>" if c["source"] in ALERTS else
               f'Crashes, closures and construction are not included here: check <a href="{link}">{ag["site"]}</a> right '
               f'before you drive.</p></section>')
    verdict_html = box_top + f'<p class="verdict__meta">{meta_words}' + box_end
    # Q46: the simpler page keeps the box to its answer and the agency's caveat (coverage, update time, old reports);
    # 'Wording as published by' moves to the sections fold
    simple_box = box_top + f'<p class="verdict__meta">{both_note}{ag["meta"]}{f"; {e(old_words)}, so {trust}" if old_words and not old_loud else ""}. ' + box_end
    seg_html = "".join(
        f'<li class="{LEVELS[s["lv"]][0]}"><span class="status-mark">{e(s["cond"])}</span>'
        f'<span class="segments__where">{e(where(s))}</span>'
        + (f'<span class="segments__fc">{e(when(s))}</span>' if when(s) else "") + '</li>'
        for s in segs) or f'<li class="is-unknown"><span class="status-mark">{"Report not loaded" if late else "No current report"}</span></li>'
    def placed_li(r):
        """One alert of an agency whose rows we place: what, where and the agency's words, then its own delay estimate and time."""
        up, words = r["updated"], alert_quote(r, 420)
        shown = r["closed"] and not r["planned"]
        meta = "; ".join(x for x in (r["impact"], f"{agency} updated " + (f"{up.astimezone(tz):%b %-d, %Y}" if fetched - up > timedelta(days=2) else hm(up, tz, True)) if up else "") if x)
        return (f'<li class="{"is-closed" if shown else "is-unknown"}"><span class="status-mark">{e(r["cat"])}{f" ({agency} reports a road closure)" if shown and r["cat"] != "Closure" else ""}</span>'
                f'<span class="segments__where">{f"""<strong>{e(r["at_words"][:1].upper() + r["at_words"][1:])}</strong>: """ if r["at_words"] else ""}{e(words)}</span>'
                f'<span class="segments__fc">{e(meta[:1].upper() + meta[1:])}</span></li>')

    alerts_html = ""
    left = {"odot-rw": "Rest areas, ramps, projects that ODOT says have no effect on traffic, and crash or weather notices it has not touched for 3 days are left out.",
            "idaho-511": "Ramps, projects on hold and crashes it has not touched for 3 days are left out; work that starts within a week is listed.",
            "wsdot-alerts": "Rest-area notices are left out.",
            "nd-rcrs": "Rest-area notices are left out, and so are alerts past NDDOT\u2019s own end time unless its road report still says closed there.",
            "mn-511": "Road closures (weather and construction) and crash reports as MnDOT\u2019s 511 map lists them; lane closures and road work that leave the road open are on 511mn.org."}.get(c["source"], "")
    if c["source"] in ALERTS and not (alerts or no_alerts):
        alerts_html = (f'<h2 id="alerts">{agency} alerts on {e(short)}</h2><p class="note">No crash, closure, hazard or road work that affects traffic on {agency}\u2019s list now, '
                       f'checked {report_time(late_alerts, checked, tz)}. {left}</p>')
    elif c["source"] in ALERTS and no_alerts:
        alerts_html = f'<h2 id="alerts">{agency} alerts on {e(short)}</h2><p class="note">{agency}\u2019s alerts did not load at this check: see <a href="{link}">{ag["site"]}</a>.</p>'
    elif c["source"] in ALERTS:
        work = [r for r in alerts if (r["planned"] or r.get("later")) and not r["closed"]] if len(alerts) > ROAD_ALERTS_OPEN else []
        seen = [r for r in alerts if not any(r is w for w in work)]
        fold = (f'<details class="segments-more"><summary>{len(work)} notice{"s" if len(work) > 1 else ""} of road work</summary><ul class="segments">{"".join(map(placed_li, work))}</ul></details>'
                if work else "")
        alerts_html = (f'<h2 id="alerts">{agency} alerts on {e(short)}</h2>' + (f'<ul class="segments">{"".join(map(placed_li, seen))}</ul>' if seen else "") + fold
                       + f'<p class="note">Crashes, closures, hazards and road work as {agency} lists them, {c.get("order_words") or ("south to north" if c.get("order") == "south-north" else "west to east")}, '
                       f'checked {report_time(late_alerts, checked, tz)}. {left}</p>')
    cam_html = "".join(
        f'<figure class="cam{old_cls(m, fetched)}"><img src="{m["site_url"]}" alt="{e(short)} {stname} webcam: {e(m["title"])}" '
        f'width="640" height="{389 if c["source"] == "idaho-511" else 360 if c["source"] in ("nd-rcrs", "mdt-rwis", "mn-511") else 480}" {LAZY if i else ""}decoding="async">'
        f'<figcaption data-nosnippet><span>{e(m["title"])}</span>{cam_when(m, fetched, checked, tz)}'
        f'</figcaption></figure>' for i, m in enumerate(cams)) or no_cams_html(manifest or {}, c["slug"])
    rel = c.get("related") or []
    related_html = (f'<h2>Pass pages on {e(short)}</h2><ul class="checklist">' + "".join(
        f'<li><a href="/passes/{e(x["slug"])}/">{e(x["name"])}</a></li>' for x in rel) + "</ul>") if rel else ""
    trail = [(HOME_CRUMB, "/"), (stname, f"/states/{hub_slug(st_code)}/"), (short, None)]
    direction = c.get("order_words") or (("South to north" + ("" if c["source"] == "mn-511" else " by milepost")) if c.get("order") == "south-north" else
                                         "West to east" + ("" if c.get("order") == "west-east" else " by milepost"))
    body = f"""
{crumbs_html(trail)}
<h1 class="page-title">{e(short)} {stname} road conditions</h1>
<p class="route-line">{shield(c['route'])}<span>{e(c['route'])} across {stname}, {e(c['between'])}</span></p>
{verdict_html}
{road_alerts_html(c, f'{c["short"]} in {stname}', fetched, tz)}
<h2 id="sections">{e(short)} road {"conditions" if noun == "segments" else "reports"} by section</h2>
<ul class="segments">{seg_html}</ul>
<p class="note">{direction}. Every {ag["reports"]} on {e(c['route'])}, wording from <a href="{link}">{dot}</a>, checked {asked}.{data_credit(dot)}{" " + e(c["scope_note"]) if c.get("scope_note") else ""}</p>
{alerts_html}<h2>{e(short)} {stname} webcams</h2>
<div class="cams">{cam_html}</div>
<p class="note">{road_cam_credit(ag["cams"], link, ag["site"])}{c.get("order_words") or ("south to north" if c.get("order") == "south-north" else "west to east")}. {e(c.get("cam_note", ""))}{road_cards(manifest, c["slug"], agency)}</p>
{related_html}
<!--ROADS-->
<h2>Before you go</h2>
<ul class="checklist"><li>Check closures{" and crashes" if c["source"] in ("nd-rcrs", "mdt-rwis", "mn-511") else ", crashes and chain requirements"} on <a href="{link}">{ag["site"]}</a> right before you leave.</li>
<li>{ag["wording"]}</li></ul>
{odot_disclaimer() if c["source"] == "odot-rw" else ""}{f'<p class="note">{ND_ASIS}</p>' if c["source"] == "nd-rcrs" else ""}{f'<p class="note">{MN_ASIS}</p>' if c["source"] == "mn-511" else ""}
"""
    if SIMPLE:  # Q46 road pages (OWNER D64): same facts, pass-page order; a failure keeps the old layout
        try:
            order_w = c.get("order_words") or ("south to north" if c.get("order") == "south-north" else "west to east")
            n_alerts = f" ({len(alerts)})" if alerts else ""
            body = simple_road_body(
                trail=trail, h1=f"{e(short)} {stname} road conditions",
                route_line=f'<p class="route-line">{shield(c["route"])}<span>{e(c["route"])} across {stname}, {e(c["between"])}</span></p>',
                status=simple_box, cams=cams, none_html="" if cams else cam_html, name=f"{short} {stname}", route=c["route"],
                order=order_w, fetched=fetched, tz=tz, credit_line=cam_credit(ag["cams"], copied=True),
                weather=road_alerts_html(c, f'{c["short"]} in {stname}', fetched, tz) + road_fc_html(c, datetime.now(timezone.utc), tz, short),
                folds=[("sections", f'{e(short)} road {"conditions" if noun == "segments" else "reports"} by section{f" ({len(segs)})" if segs else ""}',
                        f'<ul class="segments">{seg_html}</ul><p class="note">{direction}. Every {ag["reports"]} on {e(c["route"])}, wording from '
                        f'<a href="{link}">{dot}</a>, checked {asked}.{data_credit(dot)}{" " + e(c["scope_note"]) if c.get("scope_note") else ""} Wording as published by {ag["agency"]}.</p>'),
                       ("alerts", f"{agency} alerts on {e(short)}{n_alerts}", drop_h2(alerts_html)),
                       ("cams", (f"All {len(cams)} cameras" if len(cams) > 1 else "The camera") if cams else "", (
                           f'<div class="cams">{cam_html}</div><p class="note">{road_cam_credit(ag["cams"], link, ag["site"])}{order_w}. '
                           f'{e(c.get("cam_note", ""))}{road_cards(manifest, c["slug"], agency)}</p>') if cams else ""),
                       ("about", "Before you go",
                        f'<ul class="checklist"><li>Check closures{" and crashes" if c["source"] in ("nd-rcrs", "mdt-rwis", "mn-511") else ", crashes and chain requirements"} '
                        f'on <a href="{link}">{ag["site"]}</a> right before you leave.</li><li>{ag["wording"]}</li></ul>')],
                related=related_html,
                tail=(odot_disclaimer() if c["source"] == "odot-rw" else "")
                     + {"nd-rcrs": f'<p class="note">{ND_ASIS}</p>', "mn-511": f'<p class="note">{MN_ASIS}</p>'}.get(c["source"], ""))
        except Exception as ex:
            print(f"simple road layout failed for {c['slug']}: {type(ex).__name__}: {ex}")
    img = f'{BASE}/cams/{cams[0]["pass"]}/{cams[0]["cam"]}.jpg' if cams else None
    ld = {"@context": "https://schema.org", "@type": "WebPage", "@id": f"{BASE}{path}", "url": f"{BASE}{path}",
          "name": title, "description": desc, "inLanguage": "en-US",
          "isPartOf": {"@type": "WebSite", "name": "Conditions Now", "url": f"{BASE}/"},
          "breadcrumb": crumbs_ld([(n, f"{BASE}{u or path}") for n, u in trail])}
    page = head(title, desc, path, social(title, desc, path, img, f"{short} {stname} webcam") + json_ld(ld)) + body + FOOT
    return page, worst, label


def build_corridors(run_dir, manifest, fetched, mirror, urls, cc_rows=(), chain_rules=None, shut_lists=None, highways=None):
    """Road pages (/roads/<slug>/): Iowa corridors and the /states/iowa/ hub from Iowa DOT segments and cameras (D13),
    and Caltrans chain-control area pages (Big Bear). Returns {state: home-board rows} ({} when there are none)."""
    path_cfg = os.path.join(ROOT, "config", "corridors.json")
    if not os.path.exists(path_cfg):
        return {}, {}
    with open(path_cfg) as f:
        corridors = json.load(f)["ready"]
    tz, out, rows_html, other = CORRIDOR_TZ, [], "", {}
    ia_notes = []  # the home page counts NWS alerts on roads: Iowa's Winter Storm Watches were on the rows but not in the count (2026-12-21)
    checked = fetched.astimezone(tz).strftime("%-I:%M %p %Z")
    dot, link = DOT_NAMES["IA"]
    order = ["closed", "snowice", "caution", "clear", "unknown"]
    ia_cams = []  # Q40: (route, lat, lon, manifest cam) for our I-80 / I-35 copies, placed on the hub's worst segments
    for c in corridors:
        if c.get("source") == "ohgo":  # OWNER D54 Ohio build 1c: ODOT closures + road sensors on the route, ODOT cameras
            try:
                sw = oh_ohgo.statewide(load_run_json(run_dir, oh_ohgo.WX_FILE), load_run_json(run_dir, oh_ohgo.INC_FILE),
                                       fetched, route=c["route"]) if run_dir else None
            except Exception as ex:  # a feed changing shape must never stop the deploy
                print(f"status failed for {c['slug']}: {type(ex).__name__}: {ex}")
                sw = None
            cams = [m for m in manifest.get("cams", []) if m["pass"] == c["slug"] and m.get("saved")]
            for m in cams:
                m["site_url"] = mirror(m, MIRROR_MAX_W.get("ohgo"))
            try:
                page, worst, label, said = ohgo_road_page(c, sw, cams, fetched, manifest)
            except Exception as ex:  # never stop the deploy: the page without ODOT's data
                print(f"Ohio road page failed for {c['slug']}: {type(ex).__name__}: {ex}")
                page, worst, label, said = ohgo_road_page(c, None, cams, fetched, manifest)
            rtz, late = oh_ohgo.OH_TZ, feed_late(list(oh_ohgo.FILES))
            ROAD_STATUS[c["slug"]] = (worst, label, f"as of {hm(late['t'], rtz, True)}" if late and late["shown"] else "", said)
            path = f"/roads/{c['slug']}/"
            os.makedirs(os.path.join(SITE, "roads", c["slug"]), exist_ok=True)
            with open(os.path.join(SITE, "roads", c["slug"], "index.html"), "w") as f:
                f.write(page)
            urls.append(path)
            thumb = (f'<img class="pass-row__thumb" src="{cams[0]["site_url"]}" alt="" width="112" height="84" '
                     f'loading="lazy" decoding="async">') if cams else ""
            note = road_note(c["slug"], fetched, rtz)
            other.setdefault("OH", []).append((path, c["short"], (
                f'<li><a class="pass-row" href="{path}">{shield(c["route"])}'
                f'<span class="pass-row__name">{e(c["short"])} in Ohio</span>'
                f'<span class="pass-row__status {LEVELS[worst][0]}"><span class="status-mark">{e(label)}</span>'
                f'<span class="pass-row__road">{e(said)}</span>{late_tag(late, "ODOT", rtz, True, what="data")}'
                + (f'<span class="pass-row__fc">{zoned(e(note_text(note)), rtz, TZ, fetched)}</span>' if note_text(note) else "")
                + f'</span>{thumb}</a></li>'), note))
            continue
        if c.get("source") == "az511":  # OWNER D62a Arizona: ADOT closures + road sensors on the route, ADOT cameras when served
            try:
                sw = az511.road(*(load_run_json(run_dir, f) for f in az511.FILES), fetched, c) if run_dir else None
            except Exception as ex:  # a feed changing shape must never stop the deploy
                print(f"status failed for {c['slug']}: {type(ex).__name__}: {ex}")
                sw = None
            cams = [m for m in manifest.get("cams", []) if m["pass"] == c["slug"] and m.get("saved")]
            for m in cams:
                m["site_url"] = mirror(m, MIRROR_MAX_W.get("az511"))
            try:
                page, worst, label, said = az_road_page(c, sw, cams, fetched, manifest)
            except Exception as ex:  # never stop the deploy: the page without ADOT's data
                print(f"Arizona road page failed for {c['slug']}: {type(ex).__name__}: {ex}")
                page, worst, label, said = az_road_page(c, None, cams, fetched, manifest)
            rtz, late = az511.AZ_TZ, feed_late([az511.EV_FILE])
            if sw and sw.get("ev") and not late:  # this run's own ADOT list, not an older copy
                ROAD_ANSWERED.add(c["slug"])
            ROAD_STATUS[c["slug"]] = (worst, label, f"as of {hm(late['t'], rtz, True)}" if late and late["shown"] else "", said)
            path = f"/roads/{c['slug']}/"
            os.makedirs(os.path.join(SITE, "roads", c["slug"]), exist_ok=True)
            with open(os.path.join(SITE, "roads", c["slug"], "index.html"), "w") as f:
                f.write(page)
            urls.append(path)
            thumb = (f'<img class="pass-row__thumb" src="{cams[0]["site_url"]}" alt="" width="112" height="84" '
                     f'loading="lazy" decoding="async">') if cams else ""
            note = road_note(c["slug"], fetched, rtz)
            other.setdefault("AZ", []).append((path, c["short"], (
                f'<li><a class="pass-row" href="{path}">{shield(c["route"])}'
                f'<span class="pass-row__name">{e(c["short"])} in Arizona</span>'
                f'<span class="pass-row__status {LEVELS[worst][0]}"><span class="status-mark">{e(label)}</span>'
                f'<span class="pass-row__road">{e(said)}</span>{late_tag(late, "ADOT", rtz, True, what="closure list")}'
                + (f'<span class="pass-row__fc">{zoned(e(note_text(note)), rtz, TZ, fetched)}</span>' if note_text(note) else "")
                + f'</span>{thumb}</a></li>'), note))
            continue
        if c.get("source") in CORRIDOR_AGENCY:
            ag = CORRIDOR_AGENCY[c["source"]]
            try:
                segs = CORRIDOR_SEGMENTS[c["source"]](run_dir, c) if run_dir else []
            except Exception as ex:  # a feed changing shape must never stop the deploy
                print(f"status failed for {c['slug']}: {type(ex).__name__}: {ex}")
                segs = []
            cams = [m for m in manifest.get("cams", []) if m["pass"] == c["slug"] and m.get("saved")]
            for m in cams:
                m["site_url"] = mirror(m, MIRROR_MAX_W.get(c["source"]))
            alerts = []
            if c["source"] in ALERTS and run_dir:
                try:
                    alerts = ALERTS[c["source"]](run_dir, c)
                except Exception as ex:
                    print(f"alerts failed for {c['slug']}: {type(ex).__name__}: {ex}")
                    alerts = None
            late, late_alerts = map(feed_late, road_feeds(c))
            if alerts is None:  # never "no alerts" when we could not read them
                alerts, late_alerts = [], {"t": None, "shown": False, "none": road_feeds(c)[1]}
            said = f"on {ag['agency']}\u2019s alert list" if (shut := wa_alerts.road_label(alerts, c["route"])) else ""
            if said:
                print(f"{ag['agency']} alerts: {c['slug']}: {shut}")
            page, worst, label = build_report_corridor(c, segs, cams, fetched, alerts, manifest, late, late_alerts)
            rtz = ZoneInfo(c.get("tz", "America/Los_Angeles"))
            old_words, loud = old_reports(segs, ag["expired"])
            ROAD_STATUS[c["slug"]] = (worst, label, "; ".join(x for x in (
                f"as of {hm(late['t'], rtz, True)}" if late and late["shown"] else "",
                (old_words if len(segs) == 1 else f"old reports: {old_words}") if loud and not said else "") if x),
                said or (worst_of(segs, ag["agency"], c["source"]) if segs else ""))
            path = f"/roads/{c['slug']}/"
            os.makedirs(os.path.join(SITE, "roads", c["slug"]), exist_ok=True)
            with open(os.path.join(SITE, "roads", c["slug"], "index.html"), "w") as f:
                f.write(page)
            urls.append(path)
            thumb = (f'<img class="pass-row__thumb" src="{cams[0]["site_url"]}" alt="" width="112" height="84" '
                     f'loading="lazy" decoding="async">') if cams else ""
            note = road_note(c["slug"], fetched, rtz)
            board = timezone.utc if c["state"] == "ID" else TZ  # the Idaho board is on Mountain time, home on Pacific: always name US 95's zone
            other.setdefault(c["state"], []).append((path, c["short"], (
                f'<li><a class="pass-row" href="{path}">{shield(c["route"])}'
                f'<span class="pass-row__name">{e(c["short"])} in {STATE_NAMES[ag["state"]]}</span>'
                f'<span class="pass-row__status {LEVELS[worst][0]}"><span class="status-mark">{e(label)}</span>'
                f'<span class="pass-row__road">{e(said or worst_of(segs, ag["agency"], c["source"])) if said or segs or not late else ""}</span>'
                f'{road_blocked_tag(alerts, ag["agency"])}{road_water_tag(segs)}{road_chain_tag(segs)}{"" if said else road_old_tag(segs, ag["expired"])}{late_tag(late, ag["agency"], rtz, rtz != TZ)}'
                + (f'<span class="pass-row__fc">{zoned(e(note_text(note)), rtz, board, fetched)}</span>' if note_text(note) else "")
                + f'</span>{thumb}</a></li>'), note))
            continue
        if c.get("source") == "caltrans-cc":
            try:
                segs = caltrans_segments(cc_rows, c)
                trucks = caltrans_truck_screens(cc_rows, c)
            except Exception as ex:  # a feed changing shape must never stop the deploy
                print(f"status failed for {c['slug']}: {type(ex).__name__}: {ex}")
                segs, trucks = [], []
            cams = [m for m in manifest.get("cams", []) if m["pass"] == c["slug"] and m.get("saved")]
            for m in cams:
                m["site_url"] = mirror(m)
            late = feed_late(road_feeds(c)[0])
            try:
                found = closures.on_road(c, road_points(c, {}), shut_lists or {}, fetched, km)
            except Exception as ex:
                print(f"lane closures failed for {c['slug']}: {type(ex).__name__}: {ex}")
                found = None
            if shut := closures.road_label(found):
                print(f"lane closures: {c['slug']}: {shut}")
            hw = None
            try:  # Caltrans's highway text (OWNER D41): where it writes storm closures first
                hw = ca_roads.on_road(highways, c.get("ca_roads"), fetched)
            except Exception as ex:
                print(f"caltrans highways failed for {c['slug']}: {type(ex).__name__}: {ex}")
            if hw:
                for x in hw["said"]:
                    if re.search(r"\bclosed\b", x["said"], re.I) and x not in hw["shut"] + hw["winter"]:
                        print(f"caltrans highways: {c['slug']}: not read as a closure now: {x['said'][:160]}")
                if shut := ca_roads.road_label(hw):
                    print(f"caltrans highways: {c['slug']}: {shut}")
            page, worst, label, note = build_caltrans_area(c, segs, cams, fetched, chain_rules or {}, trucks, manifest, late, found, hw)
            spread = cc_spread(segs, label)
            ROAD_STATUS[c["slug"]] = (worst, label, f"as of {hm(late['t'], TZ, True)}" if late and late["shown"] else "",
                                      (full := cc_spread(segs)[0])[:1].lower() + full[1:] if spread else f"{len(segs)} Caltrans checkpoints" if segs else "")
            path = f"/roads/{c['slug']}/"
            os.makedirs(os.path.join(SITE, "roads", c["slug"]), exist_ok=True)
            with open(os.path.join(SITE, "roads", c["slug"], "index.html"), "w") as f:
                f.write(page)
            urls.append(path)
            thumb = (f'<img class="pass-row__thumb" src="{cams[0]["site_url"]}" alt="" width="112" height="84" '
                     f'loading="lazy" decoding="async">') if cams else ""
            other.setdefault(c["state"], []).append((path, c["short"], (
                f'<li><a class="pass-row" href="{path}">{shield(c["route"])}'
                f'<span class="pass-row__name">{e(c["short"])} roads</span>'
                f'<span class="pass-row__status {LEVELS[worst][0]}"><span class="status-mark">{e(label)}</span>'
                + (f'<span class="pass-row__chains">{e(spread[1])}</span>' if spread else
                   f'<span class="pass-row__road">{f"{len(segs)} Caltrans chain-control checkpoints" if segs or not late else ""}</span>') +
                f'{late_tag(late, "Caltrans", TZ)}'
                + (f'<span class="pass-row__fc">{e(note_text(note))}</span>' if note_text(note) else "")
                + f'</span>{thumb}</a></li>'), note))
            continue
        try:
            segs = iowa_segments(run_dir, c) if run_dir else []
        except Exception as ex:  # a feed changing shape must never stop the deploy
            print(f"status failed for {c['slug']}: {type(ex).__name__}: {ex}")
            segs = []
        worst = min((s["lv"] for s in segs), key=order.index) if segs else "unknown"
        kinds = list(dict.fromkeys(s["kind"] for s in segs if s["lv"] == worst))
        late = feed_late(road_feeds(c)[0])
        label = kinds[0] if len(kinds) == 1 else "Report not loaded" if late and not segs else LEVELS[worst][1]
        if worst == "closed" and label == "Closed":
            label = closed_label(segs, c["route"]) or label
        if worst == "closed":
            label = ia_stretch_label(segs, label)  # where, not 'Route impassable' for all of I-35
        ev_html, shut = ia_event_html(run_dir, c, segs, tz)
        if shut and worst != "closed":  # Iowa DOT's own closure list closes the road while its winter report does not (D48)
            r = shut[0]
            worst = "closed"
            label = (f'{c["route"]} {r["what"].lower()}{" " + r["way"] if r["way"] else ""}' + (f', {r["where"]}' if r["where"] else "")
                     if len(shut) == 1 else f'{c["route"]} closed in {len(shut)} places')
        cams = [m for m in manifest.get("cams", []) if m["pass"] == c["slug"] and m.get("saved")]
        for m in cams:
            m["site_url"] = mirror(m)
            cfg = c["cams"][m["cam"]] if isinstance(m.get("cam"), int) and m["cam"] < len(c["cams"]) else {}
            if cfg.get("lat") is not None and cfg.get("lon") is not None and cfg.get("title") == m.get("title"):
                ia_cams.append((c["route"], cfg["lat"], cfg["lon"], m))
        name, path = c["name"], f"/roads/{c['slug']}/"
        title = f"{c['short']} Iowa Road Conditions & Webcams | Conditions Now"
        desc = (f"{c['short']} road conditions across Iowa between {c['between']}: Iowa DOT's winter driving report "
                f"for every segment and {len(c['cams'])} live cameras. Updated about every 15 minutes; open for the latest.")
        snow = snow_alerts(ROAD_NWS.get(c["slug"]), fetched or datetime.now(timezone.utc))
        seg_html = "".join(
            f'<li class="{LEVELS[s["lv"]][0]}"><span class="status-mark">{e(s["cond"])}</span>'
            f'<span class="segments__where">{e(s["where"])}</span>'
            + (f'<span class="segments__fc">Iowa DOT forecast, next 6 hours: {e(fc)}</span>' if (fc := ia_fc_shown(s["fc"], snow)) else "")
            + '</li>'
            for s in segs) or f'<li class="is-unknown"><span class="status-mark">{"Report not loaded" if late else "No current report"}</span></li>'
        by_kind = {}
        for s_ in segs:
            by_kind.setdefault((s_["lv"], s_["kind"]), []).append(s_)
        tally = "".join(f'<li class="{LEVELS[lv][0]}"><span class="status-mark">{len(v)} of {count_of(len(segs), "segment")}: '
                        f'{e(kind.lower())}</span></li>'
                        for (lv, kind), v in sorted(by_kind.items(), key=lambda x: tally_key(*x[0], x[1])))
        cam_html = "".join(
            f'<figure class="cam{old_cls(m, fetched)}"><img src="{m["site_url"]}" alt="{e(c["short"])} Iowa webcam: {e(m["title"])}" '
            f'width="640" height="360" {LAZY if i else ""}decoding="async">'
            f'<figcaption data-nosnippet><span>{e(m["title"])}</span>{cam_when(m, fetched, checked, tz)}'
            f'</figcaption></figure>' for i, m in enumerate(cams)) or no_cams_html(manifest or {}, c["slug"])
        trail = [(HOME_CRUMB, "/"), ("Iowa", "/states/iowa/"), (c["short"], None)]
        verdict_html = (f'<section data-nosnippet class="verdict {LEVELS[worst][0]}" aria-label="Current road status">'
                        f'<p class="verdict__source">{right_now(late, tz)}, worst segment on {e(c["short"])} in Iowa, from {dot}</p>'
                        f'<h2 class="verdict__label">{e(label)}</h2>{late_html(late, dot, link, "511ia.org", tz)}'
                        f'<ul class="tally">{tally}</ul>'
                        + hot_list(segs, lambda s: f'<li><strong>{e(s["where"])}</strong>: {e(s["kind"])}</li>', "segments",
                                   "sections", "snow or ice")
                        + ev_html + f'<p class="verdict__meta">Wording as published by {dot}. Check '
                        f'<a href="{link}">511ia.org</a> right before you drive.</p></section>')
        body = f"""
{crumbs_html(trail)}
<h1 class="page-title">{e(c['short'])} Iowa road conditions</h1>
<p class="route-line">{shield(c['route'])}<span>{e(c['route'])} across Iowa, between {e(c['between'])}</span></p>
{verdict_html}
{road_alerts_html(c, f'{c["short"]} in Iowa', fetched, tz)}
<h2 id="sections">{e(c['short'])} road conditions by segment</h2>
<ul class="segments">{seg_html}</ul>
<p class="note">{"West to east" if c.get("order") == "lon" else "South to north"}. Segments and wording from <a href="{link}">{dot}</a>, checked {report_time(late, checked, tz)}.</p>
<h2>{e(c['short'])} Iowa webcams</h2>
<div class="cams">{cam_html}</div>
<p class="note">Camera images from {dot} (<a href="{link}">511ia.org</a>), {"west to east" if c.get("order") == "lon" else "south to north"}.{road_cards(manifest, c["slug"], "Iowa DOT")}</p>
<!--ROADS-->
<h2>Before you go</h2>
<ul class="checklist"><li>Check closures, crashes and road work on <a href="{link}">511ia.org</a> right before you leave: Iowa DOT updates the list we copy every 10 minutes and we check every 15, so it can be 25 minutes behind.</li>
<li>Conditions on open interstate can change within the hour in snow and wind.</li></ul>
"""
        if SIMPLE:  # Q46 road pages step 2b (OWNER D64): same facts, pass-page order; a failure keeps the old layout
            try:
                along = "west to east" if c.get("order") == "lon" else "south to north"
                # review 2026-12-29: the box keeps the answer and the closure list; the list's open-data credit (CC BY) goes to the
                # page foot, 'Wording as published' to the segments fold, 'check 511ia.org' to Before you go
                ev_box, cut, ev_credit = ev_html.partition(f'<p class="verdict__meta">Closure and incident list: {ia_events.CREDIT_HTML}.')
                if cut:  # the count of lane, shoulder and ramp closures stays in the box (review: else the box reads 'no closures')
                    rest = ev_credit.rsplit("</p>", 1)[0].strip()
                    ev_box += f'<p class="verdict__meta">{rest[:1].upper() + rest[1:]}</p>' if rest else ""
                    ev_credit = f'<p class="note">Closure and incident list: {ia_events.CREDIT_HTML}.</p>'
                simple_box = verdict_html.replace(ev_html, ev_box, 1).replace(
                    f'<p class="verdict__meta">Wording as published by {dot}. Check <a href="{link}">511ia.org</a> right before you drive.</p>', "", 1)
                body = simple_road_body(
                    trail=trail, h1=f"{e(c['short'])} Iowa road conditions",
                    route_line=f'<p class="route-line">{shield(c["route"])}<span>{e(c["route"])} across Iowa, between {e(c["between"])}</span></p>',
                    status=simple_box, cams=cams, none_html="" if cams else cam_html, name=f"{c['short']} Iowa", route=c["route"],
                    order=along, fetched=fetched, tz=tz, credit_line=cam_credit(dot, copied=True),
                    weather=road_alerts_html(c, f'{c["short"]} in Iowa', fetched, tz),
                    folds=[("sections", f'{e(c["short"])} road conditions by segment{f" ({len(segs)})" if segs else ""}',
                            f'<ul class="segments">{seg_html}</ul><p class="note">{along[:1].upper() + along[1:]}. Segments and wording from '
                            f'<a href="{link}">{dot}</a>, checked {report_time(late, checked, tz)}. Wording as published by {dot}.</p>'),
                           ("cams", (f"All {len(cams)} cameras" if len(cams) > 1 else "The camera") if cams else "", (
                               f'<div class="cams">{cam_html}</div><p class="note">Camera images from {dot} (<a href="{link}">511ia.org</a>), '
                               f'{along}.{road_cards(manifest, c["slug"], "Iowa DOT")}</p>') if cams else ""),
                           ("about", "Before you go",
                            f'<ul class="checklist"><li>Check closures, crashes and road work on <a href="{link}">511ia.org</a> right before you leave: '
                            f'Iowa DOT updates the list we copy every 10 minutes and we check every 15, so it can be 25 minutes behind.</li>'
                            f'<li>Conditions on open interstate can change within the hour in snow and wind.</li></ul>')],
                    related="", tail=ev_credit)
            except Exception as ex:
                print(f"simple road layout failed for {c['slug']}: {type(ex).__name__}: {ex}")
        first = cams[0] if cams else None
        img = f'{BASE}/cams/{first["pass"]}/{first["cam"]}.jpg' if first else None
        ld = {"@context": "https://schema.org", "@type": "WebPage", "@id": f"{BASE}{path}", "url": f"{BASE}{path}",
              "name": title, "description": desc, "inLanguage": "en-US",
              "isPartOf": {"@type": "WebSite", "name": "Conditions Now", "url": f"{BASE}/"},
              "breadcrumb": crumbs_ld([(n, f"{BASE}{u or path}") for n, u in trail])}
        os.makedirs(os.path.join(SITE, "roads", c["slug"]), exist_ok=True)
        with open(os.path.join(SITE, "roads", c["slug"], "index.html"), "w") as f:
            f.write(head(title, desc, path, social(title, desc, path, img, f'{c["short"]} Iowa webcam') + json_ld(ld)) + body + FOOT)
        urls.append(path)
        thumb = (f'<img class="pass-row__thumb" src="{first["site_url"]}" alt="" width="112" height="84" loading="lazy" '
                 f'decoding="async">') if first else ""
        note = road_note(c["slug"], fetched, tz)
        fc = note_text(note)
        ia_notes.append((path, c["short"], "", note))
        rows_html += (f'<li><a class="pass-row" href="{path}">{shield(c["route"])}'
                      f'<span class="pass-row__name">{e(c["short"])} in Iowa</span>'
                      f'<span class="pass-row__status {LEVELS[worst][0]}"><span class="status-mark">{e(label)}</span>'
                      f'<span class="pass-row__road">{e(worst_of(segs, dot, "iowa-dot")) if segs or not late else ""}</span>{late_tag(late, dot, tz, True)}'
                      + (f'<span class="pass-row__fc">{zoned(e(fc), tz, TZ, fetched)}</span>' if fc else "") + f'</span>{thumb}</a></li>')
        out.append((c, path, worst, label))
        ROAD_STATUS[c["slug"]] = (worst, label, f"as of {hm(late['t'], tz, True)}" if late and late["shown"] else "",
                                  worst_of(segs, dot, "iowa-dot") if segs else "")
    for c in corridors:  # after the loop, so every list shows each road's current status
        page_file = os.path.join(SITE, "roads", c["slug"], "index.html")
        with open(page_file) as f:
            page = f.read()
        with open(page_file, "w") as f:
            f.write(page.replace("<!--ROADS-->\n", other_roads_html(c, corridors), 1))
    hub = "/states/iowa/"
    title = "Iowa Road Conditions: I-80 & I-35 Webcams | Conditions Now"
    desc = ("Iowa road conditions on I-80 and I-35: Iowa DOT's winter driving report and live cameras along each "
            "interstate. Updated about every 15 minutes; open for the latest.")
    ld = {"@context": "https://schema.org", "@type": "CollectionPage", "@id": f"{BASE}{hub}", "url": f"{BASE}{hub}",
          "name": title, "description": desc, "inLanguage": "en-US", "isPartOf": {"@type": "WebSite", "name": "Conditions Now", "url": f"{BASE}/"},
          "breadcrumb": crumbs_ld([(HOME_CRUMB, f"{BASE}/"), ("Iowa", f"{BASE}{hub}")]),
          "mainEntity": {"@type": "ItemList", "itemListElement": [
              {"@type": "ListItem", "position": i, "name": f"{c['short']} in Iowa", "url": f"{BASE}{p}"}
              for i, (c, p, *_) in enumerate(out, 1)]}}
    nws_card, nws_line = state_alerts_html("IA", fetched, tz)
    try:
        sw = ia_statewide(run_dir) if run_dir else None
        top_html = ia_statewide_html(sw, link, ia_cams, fetched, nws_card=nws_card,
                                     snow=snow_alerts(STATE_NWS.get("IA"), fetched or datetime.now(timezone.utc)),
                                     events=ia_hub_events_html(run_dir, tz))[0] if sw else ""
    except Exception as ex:  # a feed changing shape must never stop the deploy
        print(f"Iowa statewide failed: {type(ex).__name__}: {ex}")
        sw, top_html = None, ""
    if sw and sw["total"]:
        # Q40: 'iowa road conditions' 40.5K/mo (3-5x in winter); people ask whether roads are closed or travel not advised
        title = "Iowa Road Conditions Now: Closures, Travel Not Advised & Cameras | Conditions Now"
        desc = (f"Can you drive across Iowa right now? Iowa DOT's winter driving report for all {sw['total']} highway "
                f"segments: impassable, travel not advised, covered roads, worst first, with I-80 and I-35 cameras. "
                f"Updated about every 15 minutes.")
        ld["name"], ld["description"] = title, desc
    body = f"""
{crumbs_html([(HOME_CRUMB, "/"), ("Iowa", None)])}
<div class="board-intro"><h1>Iowa road conditions</h1>
<p>{f"{dot}’s report on every highway segment, with I-80 and I-35 cameras, checked about every 15 minutes." if sw and top_html else f"{dot}'s winter driving report" + (" for every highway segment statewide" if sw else "") + f" and live cameras for I-80 and I-35, checked about every 15 minutes. Last check {checked}."}</p>{late_html(feed_late(["iowa_winter_driving.json"]), dot, link, "511ia.org", tz, cls="board-intro__fc")}{nws_line}</div>
{top_html or nws_card}
{"<h2>Interstates</h2>" if sw else ""}<section class="board" id="passes"><ul>{rows_html}</ul></section>
<h2>Where this comes from</h2>
<p>Road-condition wording and camera images from the Iowa Department of Transportation via <a href="{link}">511ia.org</a>,
shown with Iowa DOT's permission. Closures and incidents on this page and the I-80 and I-35 pages: Iowa DOT / Iowa 511 open data (CC BY 4.0). Lane closures, road work and city and county streets: check <a href="{link}">511ia.org</a> before you drive.</p>
"""
    os.makedirs(os.path.join(SITE, "states", "iowa"), exist_ok=True)
    with open(os.path.join(SITE, "states", "iowa", "index.html"), "w") as f:
        f.write(head(title, desc, hub, social(title, desc, hub) + json_ld(ld)) + body + FOOT)
    urls.append(hub)
    return {"IA": rows_html, **{st: "".join(r for *_, r, _n in v) for st, v in other.items()}}, {**other, **({"IA": ia_notes} if ia_notes else {})}


# road page slug -> (worst level, label, old or late note, what the status stands for), set by build_corridors for every
# road page; read by the camera pages and the lists of road pages (road_li). Until 2026-12-17 only Caltrans pages were in it, so the MDT camera page
# called I-90 a green "Clear road, worst of 3 reports" while MDT had five snowy sections on our own I-90 page.
ROAD_STATUS = {}
PASS_STALE = set()  # Q44 sampler: Utah passes whose UDOT rows loaded this run but are past UDOT_MAX_AGE (UDOT's off hours)
ROAD_ANSWERED = set()  # Q44 sampler: road pages whose agency answered but publishes no conditions report (Arizona), so 'unknown' is its answer
LEVEL_ORDER = ["closed", "snowice", "caution", "clear", "unknown"]


def statecam_place(title):
    """'Hwy 80 at Kingvale WB' -> 'Kingvale WB' under the I-80 heading ('OR 58 at Willamette Pass' -> 'Willamette Pass');
    a trailing ', milepost 31' goes too (the card shows the milepost); other wording stays as the agency or we wrote it."""
    t = re.sub(r",?\s*milepost [\d.]+(?=,|$)|\s*\(MP [\d.]+\)", "", title).strip(" ,")
    t = re.sub(r"^(Hwy|I-|US|SR|OR|MT|S-)\s*-?\s*\d+\s+([Aa]t\s+|on\s+|(?=(near|(west|east|north|south) of|\d+ miles?) ))", "", t)
    t = re.sub(r"^MP\s*[\d.]+:?\s*", "", t).replace(" @ ", " at ")  # WSDOT 'I-90 at MP 52: Snoqualmie Summit'
    t = re.sub(r"^\((.*)\)$", r"\1", t)  # WSDOT 'I-90 at MP 164.5 (Looking East)' -> 'I-90, looking east'
    road = re.match(r"(I-\d+|US \d+|SR \d+)\b", title)
    if road and re.fullmatch(r"(looking|view) (north|south|east|west)", t, re.I):
        t = f"{road.group(1)}, {t.lower()}"
    return (t[:1].upper() + t[1:]) if t else title


def statecam_down(state, sname, sc, credit, page_of, manifest, fetched, tz):
    """The state camera page on a check that brought no image at all from the agency: same URL, title and heading, a plain
    sentence, and per pass or road page the official status and a link to each camera's newest image at the agency."""
    rows, done = "", set()
    for slug, (name, path, lv, label, old, _what) in page_of.items():
        cams = [m for m in manifest.get("cams", []) if m["pass"] == slug and m["url"] not in done]
        done |= {m["url"] for m in cams}
        if cams:
            links = "".join(f'<li><a href="{e(m["url"])}" rel="noopener">{e(statecam_place(m["title"]))}</a></li>' for m in cams)
            rows += (f'<h2><a href="{path}">{e(name)}</a></h2><p class="note">Official report: {e(label)}{f" ({e(old)})" if old else ""}.</p>'
                     f'<ul class="checklist">{links}</ul>')
    if not rows:
        return ""
    checked = fetched.astimezone(ZoneInfo(tz or "America/Los_Angeles")).strftime("%-I:%M %p %Z")
    title, path = f'{sc.get("title_few", sc["title"])} | Conditions Now', f"/states/{hub_slug(state)}/cameras/"
    hub = f"/states/{hub_slug(state)}/"
    desc = (f"{len(done)} {credit} cameras on {sc.get('where') or sname + ' mountain passes and highways'}, with the official "
            f"road report for each {'road' if sc.get('where') else 'pass'}. Checked about every 15 minutes.")
    trail = [(HOME_CRUMB, "/"), (sname, hub), ("Cameras", None)]
    ld = {"@context": "https://schema.org", "@type": "CollectionPage", "@id": f"{BASE}{path}", "url": f"{BASE}{path}",
          "name": title, "description": desc, "inLanguage": "en-US",
          "isPartOf": {"@type": "WebSite", "name": "Conditions Now", "url": f"{BASE}/"},
          "breadcrumb": crumbs_ld([(HOME_CRUMB, f"{BASE}/"), (sname, f"{BASE}{hub}"), ("Cameras", f"{BASE}{path}")])}
    body = f"""
{crumbs_html(trail)}
<div class="board-intro"><h1>{e(sc.get("h1_few") or f"{credit} cameras: live {sname} road and pass webcams")}</h1>
<p>We got no images from {e(credit)}’s camera server at our last check, {checked}. The cameras may still be working: each link below opens {e(credit)}’s newest image. We check again about every 15 minutes.</p></div>
<p class="note">These are the cameras on our {e(sname)} {'road' if sc.get('where') else 'pass and road'} pages, not every {e(credit)} camera: for the rest, see <a href="{sc["all_url"]}">{e(sc.get("all_name") or DOT_NAMES[state][0])}</a>.</p>
{rows}
<h2>Where this comes from</h2>
<p>Cameras by {e(sc.get("credit_full") or credit)}. {e(sc.get("reports_words") or "Official reports and chain controls")} from <a href="{DOT_NAMES[state][1]}">{e(DOT_NAMES[state][0])}</a>, {e(sc.get("reports_where", "on each pass and road page"))}.
Conditions change fast: check the official report right before you drive.</p>
{odot_disclaimer() if state == "OR" else ""}
"""
    return head(title, desc, path, social(title, desc, path, None, None) + json_ld(ld)) + body + FOOT


def mp_tenth(mp):
    """A milepost to the tenth, cut down, never rounded up (Q39 P3): milepost signs and exit numbers count whole miles
    passed, so WSDOT's 'Stampede Pass Exit 62' at MP 62.97 reads 62.9, not 63.0; 221.45 -> 221.4."""
    return None if mp is None else Decimal(str(mp)).quantize(Decimal("0.1"), rounding=ROUND_DOWN)


SNOWNOW_MAX = 3  # rows in the 'snow or ice now' box before the rest fold away (a phone screen holds the box and the search)
SNOWNOW_WORDS = {"partly": "Some snow or slush", "snow": "Snow", "covered": "Snow-covered", "ice": "Ice"}  # LANE_WORDS, short


def read_copy(copies, passes, page_caps):
    """Q48 P3 (2026-12-31): one camera can sit on two pass pages and be read on only one of them (ODOT's 'US 20 at
    Tombstone Summit' is Santiam's third camera, not read there, and Tombstone's first, read there). Of a camera's
    pass-page copies (manifest order), the one whose pass page reads it: (copy, its readings oldest first), the copy
    with the newest reading first, else the first that is read but has none yet; None when no pass page reads it.
    Only saved copies reach here: a run where the reading page's copy failed and the other saved shows no row (as before)."""
    best = None
    for m in copies:
        slug = m["pass"]
        if slug not in passes or len(page_caps.get(slug, ())) <= 2:
            continue
        home = passes[slug][0]
        rows = [r for r in page_caps[slug][2] if r["c"] == m["cam"]]
        if not home.get("read", True) or not (rows or m["cam"] in home.get("read_cams", read_cams.READ_CAMS)):
            continue
        if best is None or (rows and (not best[1] or rows[-1]["_t"] > best[1][-1]["_t"])):
            best = (m, rows)
    return best


def snow_now_html(cams, fetched, tz, credit, every=False):
    """Q48 plan item 2: what a state camera page has that the agency's own page does not: the cameras we read as snow or
    ice on the lanes, worst first, each with its reading time and pass page. cams: [(route, place, (pass name, path),
    that camera's readings oldest first, dark at that pass now[, image stuck])]. Same rules as the pass page
    (camread_html): a camera's newest reading only, only when sure (confident()); up to CALM old in daylight, only
    CURRENT old once it is dark there; 'now' only when every listed reading is CURRENT. Cameras with no such reading are
    counted as 'can't tell', never as bare. No snow read = one line, never 'clear' or 'open'. In the dark, snow read at
    last light (within CALM) is said with its time. every: the page also lists cameras we never read (Q48)."""
    def when(t):
        lt = t.astimezone(tz)
        s = lt.strftime("%a %-I:%M %p") if lt.date() != fetched.astimezone(tz).date() else lt.strftime("%-I:%M %p")
        mins = int((fetched - t).total_seconds() // 60)
        if mins <= CURRENT // 60:
            return s
        h, mm = divmod(mins, 60)  # one unit family on every row (P3: '115 min ago' beside '2 h ago')
        return s + (f" ({h} h ago)" if h >= 3 or not mm else f" ({h} h {mm} min ago)")  # past CURRENT: always >= 1 h
    snowy, bare, earlier, dark, stuck = [], [], [], bool(cams), bool(cams)
    for x in cams:
        route, place, page, rows, cdark = x[:5]
        dark, stuck = dark and cdark, stuck and len(x) > 5 and bool(x[5])
        r = rows[-1] if rows else None  # the newest reading: an unsure one after a snowy one means 'can't tell' now
        if not r or (fetched - r["_t"]).total_seconds() > CALM or not confident(r):
            continue
        if cdark and (fetched - r["_t"]).total_seconds() > CURRENT:  # camread: in the dark an older reading is not shown
            if SEV[r["s"]]:
                earlier.append((route, place, page, r))
            continue
        (snowy if SEV[r["s"]] else bare).append((route, place, page, r))
    total = len(cams)
    unk = total - len(snowy) - len(bare) - len(earlier)  # snow read before dark is said with its time, never 'can't tell'
    ours = f"some of the {e(credit)} cameras we copy for our pass pages"
    cant = f" We can’t tell on {count_of(unk, 'more camera')} (unsure, old image or dark)." if unk and (snowy or bare) else ""
    lead = '<strong>Snow or ice on the lanes, our camera reading:</strong> '
    order = lambda xs: sorted(xs, key=lambda x: (-SEV[x[3]["s"]], -x[3]["_t"].timestamp(), x[0], x[1]))

    def link(x):
        route, place, (pname, ppath), r = x
        first = (pname.split() or [""])[0].lower()
        named = "" if not first or first in re.findall(r"[a-z0-9]+", place.lower()) else f" ({e(pname)})"
        return f'<a href="{ppath}">{e(place)}</a>{named}'
    if not snowy and not earlier:
        if bare:
            t0, t1 = min(x[3]["_t"] for x in bare), max(x[3]["_t"] for x in bare)
            span = f"at {when(t1)}" if when(t0) == when(t1) else f"from {when(t0)} to {when(t1)}"
            said = (f'none seen. We read {count_of(len(bare), "camera")} {span}: '
                    f'{"bare lanes on all" if len(bare) > 1 else "bare lanes"}.{cant}')
        elif dark:
            said = ("too dark to read the cameras now" + ("; our next readings come after first light." if not stuck else "."))
        else:
            said = "no current reading."
        intro = "Our reading of" if bare else "We read only"
        return (f'<p class="note snownow" data-nosnippet>{lead}{said} {intro} {ours}'
                f'{", not every camera listed here" if every else ""}; not {e(credit)}’s report.</p>')
    last_light = not snowy  # every snowy reading was made before dark at its pass (review 2026-12-30)
    snowy = order(snowy + earlier)
    now_all = all((fetched - x[3]["_t"]).total_seconds() <= CURRENT for x in snowy)

    def row(x):
        r = x[3]
        alone = " (our model alone)" if r.get("ms") else " (two readers agree)" if r.get("_two") else ""
        at = when(r["_t"])
        at = at[:-1] + ", " + alone[2:] if alone and at.endswith(")") else at + alone  # '(2 h ago, our model alone)'
        return f'<li><strong>{SNOWNOW_WORDS[r["s"]]}</strong>: {link(x)}, {e(x[0])}, {at}</li>'
    rows = "".join(row(x) for x in snowy[:SNOWNOW_MAX])
    more = snowy[SNOWNOW_MAX:]
    more_html = (f'<details class="fold"><summary class="fold__title">{count_of(len(more), "more camera")}</summary>'
                 f'<ul class="camread__lines">{"".join(row(x) for x in more)}</ul></details>' if more else "")
    k = len(snowy)
    model = ('<p class="camread__meta">“Our model alone” = no second reader checked it; it is right about 4 times in 5 '
             'when it says snow.</p>' if any(x[3].get("ms") for x in snowy) else "")
    rest = (f'{count_of(len(bare), "more camera")} we read show{"s" if len(bare) == 1 else ""} bare lanes.' if bare else "") + cant
    if earlier and dark:
        rest = ("Too dark to read the cameras now" + ("; our next readings come after first light. " if not stuck else ". ")) + rest
    head = ("Snow or ice on the lanes now" if now_all else "Snow or ice at our last daylight readings" if last_light
            else "Snow or ice on the lanes: our latest readings")
    return (f'<section data-nosnippet class="camread is-snowice snownow" aria-label="{head}">'
            f'<h2 class="camread__ask">{head}</h2>'
            f'<p class="camread__label">{k} camera{"" if k == 1 else "s"} {"showed" if not now_all else "shows" if k == 1 else "show"} snow or ice{", worst first" if k > 1 else ""}</p>'
            f'{model}<ul class="camread__lines">{rows}</ul>{more_html}'
            f'<p class="camread__meta">{f"{rest.strip()} " if rest else ""}Our reading of {ours}, '
            f'not {e(credit)}’s report: check the pass page before you drive.</p></section>')


def statecam_fig(m, route, mp, links, cap, fetched, tz, credit, owner=None):
    """One camera card on a state camera page (Q39): image (lazy), place, milepost, agency image time and age, our
    reading when the pass page has one, the pages it belongs to and the agency's newest image. A camera the agency
    serves for someone else ("owner": Tollgate Trailfinders on TripCheck) credits that owner, as the pass page does."""
    when, old = cam_when(m, fetched, fetched.astimezone(tz).strftime("%-I:%M %p %Z"), tz), old_cls(m, fetched)
    place = statecam_place(m["title"])
    who = owner or credit
    mp = mp_tenth(mp)
    alt = (f"{who} camera: {route} at milepost {mp}, {place}" if mp is not None else f"{who} camera: {route}, {place}")
    pages = ", ".join(f'<a href="{u}">{e(n)}</a>' for n, u in links)
    return (f'<figure class="cam{old}"><img src="{m["site_url"]}" alt="{e(alt)}" width="640" '
            f'height="480" {LAZY}decoding="async"><figcaption data-nosnippet><span class="cam__title">{e(place)}</span>'
            f'{f"<span>Milepost {mp}</span>" if mp is not None else ""}{when}'
            f'{f"""<span class="cam__reading">{e(cap)}</span>""" if cap else ""}'
            f'<span>On {pages}</span><a class="cam__live" href="{e(m["url"])}" rel="noopener">{e(live_words({"owner": owner}, credit))}</a>'
            f'</figcaption></figure>')


ALLCAMS_JS = r"""<script>/* Q48: find a camera by highway, town or county (results under the box); a tapped camera's newest image loads from the agency (one image, on tap only) */
(function(){var box=document.querySelector('.allcams__find'),q=document.getElementById('allcams-q'),said=document.getElementById('allcams-said'),res=document.getElementById('allcams-res');
if(!box||!q||!said||!res)return;box.hidden=false;var MAX=30,idx=null,t;
function jsw(){[].forEach.call(document.querySelectorAll('.allcams__js'),function(x){x.hidden=false});[].forEach.call(document.querySelectorAll('.allcams__nojs'),function(x){x.hidden=true})}if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',jsw);else jsw();/* the questions come after this script */
[].forEach.call(document.querySelectorAll('a.allcams__cam'),function(a){a.setAttribute('aria-expanded','false')});
function norm(x){return x.toLowerCase().replace(/[-\u2013.,:]/g,' ').replace(/\s+/g,' ').trim()}
function build(){idx=[];[].forEach.call(document.querySelectorAll('.allcams__route'),function(d){var r=d.getAttribute('data-r'),nr=norm(r);
[].forEach.call(d.querySelectorAll('.allcams__list > li'),function(li){var a=li.querySelector('a.allcams__cam'),w=li.querySelector('.allcams__where'),o=li.querySelector('.allcams__ours');
idx.push({li:li,d:d,r:r,kind:nr.split(' ')[0],num:nr.split(' ')[1],t:nr+' '+norm(a.textContent+' '+(w?w.textContent:'')+' '+(o?[].map.call(o.querySelectorAll('a'),function(x){return x.textContent}).join(' '):'')),
lt:norm((a.textContent+' '+(w?w.textContent:'')).replace(/([0-9])\.(?=[0-9])/g,'$1_'))})})})}
var AB={poe:'port of entry',rwis:'weather station',oc:'overcrossing',uc:'undercrossing',poc:'pedestrian overcrossing',ic:'interchange',ofr:'off ramp',onr:'on ramp',cms:'message sign'};
function spell(w){var said=[],o=w.split(' ').map(function(x){if(Object.prototype.hasOwnProperty.call(AB,x)){said.push('\u2018'+AB[x].replace('off ramp','off-ramp').replace('on ramp','on-ramp')+'\u2019 for '+x.toUpperCase());return AB[x]}return x}).join(' ');return {w:o,note:said.length?'Showing '+said.filter(function(n,i,l){return l.indexOf(n)===i}).join(', ')+'. ':''}}
var K={interstate:'i',ir:'i',ca:'sr',oh:'sr',ut:'sr'},PRE=/^(i|ir|us|sr|ca|oh|ut|hwy|highway|route|interstate)$/;
function onRoad(x,k,n){k=K[k]||k;return x.num===n&&(!k||k==='hwy'||k==='highway'||k==='route'||x.kind===k)}
function esc(s){return s.replace(/[.*+?^${}()|[\]\\]/g,'\\$&')}
function word(w){return new RegExp((/^[0-9]/.test(w)?'(^|[^0-9])':'')+esc(w)+(/[0-9]$/.test(w)?'(?![0-9])':''))}
function parse(w){var ws=w.split(' '),tk=[],i,g;for(i=0;i<ws.length;i++){g=ws[i].match(/^(i|ir|us|sr|ca|oh|ut)(\d+)$/);
if(PRE.test(ws[i])&&/^\d+$/.test(ws[i+1]||'')){tk.push({k:ws[i],n:ws[i+1]});i++}else if(g)tk.push({k:g[1],n:g[2]});else if(/^\d+$/.test(ws[i]))tk.push({n:ws[i],re:new RegExp('(^|[^0-9_])'+ws[i]+'(?![0-9_])')});else tk.push({t:ws[i]})}
return tk}
function multi(tk,loose){return idx.filter(function(x){return tk.every(function(o){if(!o.n)return x.t.indexOf(o.t)>=0;if(onRoad(x,loose?null:o.k,o.n))return true;return !!(loose&&o.re&&o.re.test(x.lt))})})}
function kindNote(tk,hits){return tk.filter(function(o){var k=K[o.k]||o.k;return o.k&&!/^(hwy|highway|route)$/.test(k)&&!idx.some(function(x){return onRoad(x,k,o.n)})}).map(function(o){
var rs=hits.filter(function(x){return x.num===o.n}).map(function(x){return x.r}).filter(function(r,i,l){return l.indexOf(r)===i});
return rs.length?'No '+((K[o.k]||o.k)==='i'?'I-':o.k.toUpperCase()+' ')+o.n+' on this list; showing '+rs.join(', ')+'. ':''}).filter(function(n,i,l){return l.indexOf(n)===i}).join('')}
function add(list,at){list.forEach(function(x){var li=x.li.cloneNode(true),f=li.querySelector('figure');if(f)li.removeChild(f);
var a=li.querySelector('a.allcams__cam');a.setAttribute('aria-expanded','false');var r=document.createElement('span');r.className='allcams__road';r.textContent=x.r;li.insertBefore(r,li.firstChild);li.setAttribute('data-r',x.r);res.insertBefore(li,at||null)})}
function run(v,ab){var w=norm(v===undefined?q.value:v);res.innerHTML='';said.textContent='';if(!w)return;if(!idx)build();
var m=w.replace(/ /g,'').match(/^(i|ir|us|sr|ca|oh|ut|hwy|highway|route|interstate)?(\d+)$/),hits,route=null,alt='';
if(m){var k=K[m[1]]||m[1];hits=idx.filter(function(x){return onRoad(x,k,m[2])});
if(!hits.length&&k&&!/^(hwy|highway|route)$/.test(k)){hits=idx.filter(function(x){return x.num===m[2]});
if(hits.length)alt='No '+(k==='i'?'I-':m[1].toUpperCase()+' ')+m[2]+' on this list; showing '+hits.map(function(x){return x.r}).filter(function(r,i,l){return l.indexOf(r)===i}).join(', ')+'. '}
var ds=hits.map(function(x){return x.d}).filter(function(d,i,l){return l.indexOf(d)===i});if(ds.length===1)route=ds[0]}
var wre=word(w);if(!hits||!hits.length)hits=idx.filter(function(x){return wre.test(x.t)});
if(!hits.length&&w.indexOf(' ')>0){var tk=parse(w);hits=multi(tk,false);if(!hits.length){hits=multi(tk,true);alt=kindNote(tk,hits)}}
if(!hits.length&&!ab){var sp=spell(w);if(sp.note)return run(sp.w,sp.note)}
alt=(ab||'')+alt;
hits=hits.filter(function(x){return x.li.querySelector('.allcams__ours')}).concat(hits.filter(function(x){return !x.li.querySelector('.allcams__ours')}));
var pl=document.getElementById('allcams-pages'),pg=[];if(pl&&!m&&w.length>2)[].forEach.call(pl.querySelectorAll('a'),function(a){if(norm(a.textContent).indexOf(w)>=0)pg.push(a)});
pg.slice(0,3).forEach(function(a){var li=document.createElement('li'),r=document.createElement('span'),l=a.cloneNode(true);r.className='allcams__road';r.textContent='Our page';li.appendChild(r);l.textContent=a.textContent+': report, forecast and the photos we check';li.appendChild(l);res.appendChild(li)});
if(!hits.length&&pg.length){said.textContent='No '+box.getAttribute('data-agency')+' camera name matches; our page:';return}
if(!hits.length){said.textContent=box.getAttribute('data-nomatch');return}
said.textContent=alt+hits.length+(hits.length===1?' camera matches':' cameras match')+(hits.length>MAX?'; the first '+MAX+' are below'+(route?'.':'. '+box.getAttribute('data-narrow')):'.');
add(hits.slice(0,MAX));
if(hits.length>MAX){var mi=document.createElement('li'),bt=document.createElement('button');bt.type='button';bt.className='allcams__more';bt.textContent='Show all '+hits.length+' here';
bt.addEventListener('click',function(){var first=res.children[MAX];add(hits.slice(MAX),first);res.removeChild(mi);said.textContent=alt+hits.length+' cameras match.';
var fa=res.children[MAX]&&res.children[MAX].querySelector('a.allcams__cam');if(fa)fa.focus()});mi.appendChild(bt);res.appendChild(mi)}
if(route&&hits.length>MAX){var li=document.createElement('li'),l=document.createElement('a');l.href='#'+route.id;l.textContent='All '+hits.length+' cameras on '+route.getAttribute('data-r')+', in order along the road';
l.addEventListener('click',function(){route.open=true});li.appendChild(l);res.appendChild(li)}}
q.addEventListener('input',function(){clearTimeout(t);t=setTimeout(function(){run()},150)});
document.addEventListener('click',function(ev){var a=ev.target.closest?ev.target.closest('a.allcams__cam'):null;if(!a||ev.metaKey||ev.ctrlKey||ev.shiftKey)return;
var src=document.querySelector('[data-credit]');if(!src)return;ev.preventDefault();var ag=src.getAttribute('data-agency'),li=a.parentNode,f=li.querySelector('figure'),d=a.closest('[data-r]');
if(f){li.removeChild(f);a.setAttribute('aria-expanded','false');return}
f=document.createElement('figure');f.className='allcams__shot';var img=document.createElement('img');img.alt=ag+' camera on '+(d?d.getAttribute('data-r'):'')+': '+a.textContent;
img.width=320;img.height=260;img.decoding='async';var cap=document.createElement('figcaption');
cap.appendChild(document.createTextNode((li.querySelector('.allcams__ours')&&src.getAttribute('data-credit-ours')||src.getAttribute('data-credit'))+' '));var l=document.createElement('a');l.href=a.href;l.rel='noopener';l.textContent='Open the image at '+ag;cap.appendChild(l);
img.onerror=function(){if(img.parentNode)f.removeChild(img);cap.insertBefore(document.createTextNode(ag+' sent no image for this camera just now. '),cap.firstChild)};
img.src=a.href;f.appendChild(img);f.appendChild(cap);li.appendChild(f);a.setAttribute('aria-expanded','true')});})();
</script>"""

ALLCAMS_CREDIT = ("Newest image from Caltrans, loaded when you tapped. Not copied or read by us. It can be old: check the time "
                  "printed on it, if there is one.")


ALLCAMS_N = {}  # state -> cameras in the full list on its camera page this build (0: list missing; links then never say 'every')
ALLCAMS_SPEC = {  # Q48: per agency, what the full list says (module with cameras/by_route/route_key/place/where)
    "caltrans": {"agency": "Caltrans", "find": "highway, town or county", "eg": "405, Sacramento, Kern", "eg_num": "405",
                 "nomatch": "No camera matches. Try a highway number (405), a town or a county.",
                 "narrow": "Add a town to narrow it (405 Irvine).",
                 "listed": "cameras Caltrans lists as in service", "lists": "its lists", "ours": "the mountain cameras"},
    "ohgo": {"agency": "ODOT", "find": "highway, nearby city or street", "eg": "71 Columbus, Cleveland, Broad St", "eg_num": "71",
             "nomatch": "No camera matches. Try a highway number (71), a nearby city or a street.",
             "narrow": "Add a highway or street to narrow it (71 Cleveland).",
             "listed": "cameras ODOT lists in OHGO (it does not say which work right now)", "lists": "its list",
             "ours": "the highway cameras"},
    "wsdot": {"agency": "WSDOT", "find": "highway, nearby city or place", "eg": "405, Spokane, Snoqualmie", "eg_num": "405",
              "nomatch": "No camera matches. Try a highway number (405), a nearby city or a place name.",
              "narrow": "Add a city or place to narrow it (5 Tacoma).",
              "listed": "cameras on WSDOT’s public camera list (it does not say which work right now)", "lists": "its list",
              "ours": "the pass and highway cameras"},
    "udot": {"agency": "UDOT", "find": "highway, nearby city or place", "eg": "I-15, Park City, Alta", "eg_num": "15",
             "nomatch": "No camera matches. Try a highway number (15), a nearby city or a place name.",
             "narrow": "Add a city or street to narrow it (15 Lehi).",
             "listed": "cameras on UDOT’s camera list (it does not say which work right now)", "lists": "its list",
             "ours": "the canyon and pass cameras"},
}
ALLCAMS_MOD = {"caltrans": ca_cams, "ohgo": oh_cams, "wsdot": wa_cams, "udot": ut_cams}


def allcams_html(copy, ours, fetched, tz, our_pages=(), kind="caltrans"):
    """Q48 step 1 (OWNER D66, docs/plan/full-camera-pages.md): every Caltrans camera in service as one text row, grouped by
    highway (interstates, US highways, state routes; each in order along the road), in closed folds, and a search box for
    the top of the page (JS only; hidden without it) that lists up to 30 matching rows under itself; a highway number
    ('405', 'I 405', 'us 50') gives that highway's cameras. A row is a plain link to the camera's newest image at Caltrans;
    with JS a tap shows that one image under the row, loaded by the visitor's browser from Caltrans, credited and never read
    or copied by us. A camera we already copy names our pages. ours: {image url: [(page name, path)]}.
    Returns (find box html, list html, cameras)."""
    mod, sp = ALLCAMS_MOD[kind], ALLCAMS_SPEC[kind]
    ag = sp["agency"]
    cams = mod.cameras(copy)
    if not cams:
        return "", "", 0
    groups = mod.by_route(cams)
    t = mod.oldest(copy)
    read = t.astimezone(tz).strftime("%b %-d, %-I:%M %p %Z") if t else ""
    kinds = {0: "Interstates", 1: "US highways", 2: "State routes", **getattr(mod, "KINDS", {})}
    ours_lc = {k.lower(): v for k, v in ours.items()}  # WSDOT's list and our pass configs write some folders in other case
    out, last = "", None
    for r, way, cs in groups:
        rk = mod.route_key(r)[0]
        if rk != last:
            n_kind = sum(len(x[2]) for x in groups if mod.route_key(x[0])[0] == rk)
            out += f'<h3 class="allcams__kind">{kinds.get(rk, "Other roads")} ({n_kind:,} camera{"" if n_kind == 1 else "s"})</h3>'
            last = rk
        items = []
        for c in cs:
            if kind in ("ohgo", "wsdot", "udot"):  # no town or county in the list: the nearest city on our list, said as 'near'
                where = mod.where(c)
            else:
                k = ca_cams.county(c)  # Q48 1b: a county outside the camera's district is a wrong field, not shown
                where = ", ".join(x for x in (ca_cams.town(c), f'{k} County' if k else "") if x and x != c["n"])
            pages = ours.get(c["i"]) or ours_lc.get(c["i"].lower())
            on = (f'<span class="allcams__ours">Copied every 15 minutes on '
                  + ", ".join(f'<a href="{u}">{e(n)}</a>' for n, u in pages) + '</span>') if pages else ""
            name = (mod.place(c["n"], r) if kind in ("ohgo", "wsdot", "udot") else ca_cams.place(c["n"], r, c.get("d"))) or f"{r} camera"
            items.append((c, name, where, on))
        rows, same, seen = "", Counter((nm, w) for _, nm, w, _ in items), Counter()
        for c, name, where, on in items:
            k = (name, where)
            seen[k] += 1  # Q48 P3: several cameras the agency names alike on one road (WSDOT's 5 views of a signal) are told apart
            view = (f'<span class="allcams__view">{seen[k]} of {same[k]} with this name</span>' if same[k] > 1 else "")
            rows += (f'<li><a class="allcams__cam" href="{e(c["i"])}">{e(name)}</a>'
                     f'{f"""<span class="allcams__where">{e(where)}</span>""" if where else ""}{view}{on}</li>')
        slug = re.sub(r"[^a-z0-9]+", "-", r.lower()).strip("-")
        note = (f'<p class="note">{"In milepost order, roughly " + way if kind == "wsdot" or (kind == "udot" and ut_cams.by_mp(cs)) else "Roughly " + way}.</p>'
                if way and len(cs) > 1 else "")
        out += (f'<details class="fold allcams__route" id="all-{slug}" data-r="{e(r)}"><summary class="fold__title">{shield(r) if mod.route_key(r)[0] < 3 else ""}'
                f'<span>{e(r)}</span><span class="allcams__n">{count_of(len(cs), "camera")}</span></summary>'
                f'<div class="fold__body">{note}<ul class="allcams__list">{rows}</ul></div></details>')
    n = len(cams)
    page_list = "".join(f'<li><a href="{u}">{e(nm)}</a></li>' for nm, u in our_pages)
    credit = (f"{OWN_CREDIT[ag][0]}, loaded when you tapped. Not copied or read by us. It can be old: check the time printed on it."
              if ag in OWN_CREDIT else ALLCAMS_CREDIT.replace("Caltrans", ag))  # WSDOT's own credit words (its 12-09 policy)
    # Q48 P3: a camera we also copy says so under its tapped image (was 'Not copied or read by us' beside 'Copied every 15 minutes on')
    credit_ours = credit.replace("Not copied or read by us.", "This tapped image is not our copy; we copy and check this camera "
                                 "about every 15 minutes (our page is linked above).").replace("It can be old", "The tapped image can be old")
    find = (f'<div class="allcams__find" hidden data-agency="{e(ag)}" data-credit="{e(credit)}" data-credit-ours="{e(credit_ours)}" '
            f'data-nomatch="{e(sp["nomatch"])}" data-narrow="{e(sp["narrow"])}">'
            f'{f"""<ul hidden id="allcams-pages">{page_list}</ul>""" if page_list else ""}'
            f'<label for="allcams-q">Find any of the {n:,} {e(ag)} cameras{" in service" if kind == "caltrans" else ""}: {e(sp["find"])}</label>'
            f'<input id="allcams-q" type="search" autocomplete="off" placeholder="{e(sp["eg"])}">'
            f'<p class="note" id="allcams-said" aria-live="polite"></p><ul class="allcams__list allcams__results" id="allcams-res"></ul></div>')
    if kind == "ohgo":  # design review 12-30: two short lines, the 'near' note in small print
        intro = (f'<p class="note">ODOT’s OHGO list{" as of " + read if read else ""}: {n:,} cameras. ODOT does not say which are '
                 f'working. Open a highway and tap a camera to load its newest image straight from ODOT; we do not copy these.</p>'
                 f'<p class="note allcams__fine">“Near” names a city, suburb or county seat close to the camera; “… area” names the big city whose metro that town is in. Both come from our own list, not ODOT’s. “City of …” and “… County” cameras are ODOT’s own labels.</p>')
    elif kind == "wsdot":
        intro = (f'<p class="note">WSDOT’s own cameras on its list{" as of " + read if read else ""}: {n:,}. WSDOT does not say which are '
                 f'working. Open a highway and tap a camera to load its newest image straight from WSDOT; we do not copy these. '
                 f'Ferry terminal and airport cameras are at the end.</p>'
                 f'<p class="note allcams__fine">“Near” is the nearest city on our own list, not WSDOT’s. Webcams of other owners on '
                 f'WSDOT’s list (Oregon’s TripCheck cameras and a few others) are left out. Camera image provided by WSDOT.</p>')
    elif kind == "udot":
        intro = (f'<p class="note">UDOT’s camera list{" as of " + read if read else ""}: {n:,} cameras. UDOT does not say which are '
                 f'working. Open a highway and tap a camera to load its newest image straight from UDOT; we do not copy these. '
                 f'City street cameras are at the end.</p>'
                 f'<p class="note allcams__fine">“Near” is the nearest city on our own list, not UDOT’s.</p>')
    else:
        intro = (f'<p class="note">{n:,} {e(sp["listed"])}{" (" + e(sp["lists"]) + " as of " + read + ")" if read else ""}. Open a highway, then '
                 f'tap a camera: its newest image loads straight from {e(ag)}. We do not copy or read these images; {e(sp["ours"])} '
                 f'we do copy and check are listed above, with their photos below.</p>')
    head = f"Every {ag} camera in service" if kind == "caltrans" else f"Every {ag} camera"  # Caltrans: in-service list only
    html = (f'<section class="allcams" id="all" aria-labelledby="all-h"><h2 id="all-h">{e(head)}, by highway</h2>{intro}'
            f'<div class="folds allcams__folds">{out}</div></section>{ALLCAMS_JS}')
    return find, html, n


def allcams_faq_html(kind, state, sc, n_all, k, copy, tz):
    """Q48 plan item 5 (docs/plan/full-camera-pages.md): short questions and answers in our own words under a full camera
    list. Facts only from the agency's own list (its size and time) or from what this page itself does; links go to the
    agency's own map and reports. Returns '' without a full list."""
    if not n_all or kind not in ALLCAMS_SPEC:
        return ""
    mod, sp = ALLCAMS_MOD[kind], ALLCAMS_SPEC[kind]
    ag = sp["agency"]
    t = mod.oldest(copy)
    read = t.astimezone(tz).strftime("%b %-d, %-I:%M %p %Z") if t else ""
    every = int(getattr(mod, "EVERY", timedelta(hours=6)).total_seconds() // 3600)
    map_name, map_url = sc.get("all_name") or DOT_NAMES[state][0], sc["all_url"]
    rep_name, rep_url = DOT_NAMES[state]
    rep_name = {"wsdot": "WSDOT’s mountain pass reports", "udot": "UDOT Traffic", "ohgo": "ODOT’s OHGO site"}.get(kind, rep_name)  # link text, not just 'WSDOT'
    rw = sc.get("reports_words") or "Official reports and chain controls"
    rw = "the official report" if "chain" in rw else rw[0].lower() + rw[1:]  # chains already named once in the answer
    board = sc.get("checked_h", "Mountain passes and highways we check")
    chains = kind in ("caltrans", "wsdot")  # Caltrans chain controls, WSDOT pass chain rules; Ohio/Utah pages show neither
    eg = (re.search(r"\(([^)]+)\)", sp["narrow"]) or [None, ""])[1]
    work = ("we list only the cameras Caltrans marks as in service, but one can still be down" if kind == "caltrans"
            else f"{ag}’s list does not say which cameras work right now")
    def js(on, off):
        """Words true only with the page's script (search box, 'we say so' line) shown by it; the other words without it."""
        return f'<span class="allcams__js" hidden>{on}</span><span class="allcams__nojs">{off}</span>'
    qa = [
        (f"Are the {ag} cameras here live video?",
         f"No. Tapping a camera here shows a still picture: the newest one {e(ag)} has for that camera. It can be old, so check "
         f"the time printed on it, if there is one. To see the cameras on a map, use <a href=\"{e(map_url)}\">{e(map_name)}</a>."),
        (f"Can a camera tell me if the road is closed{' or chains are required' if chains else ''}?",
         f"Not on its own: a picture shows one spot at one moment. Closures{(' and chain controls' if kind == 'caltrans' else ' and chain rules') if chains else ''} come from "
         f"{e(ag)}: see <a href=\"{e(rep_url)}\">{e(rep_name)}</a>. Our pages under <a href=\"#roads\">{e(board)}</a> show "
         f"{e(rw)} next to their cameras."),
        ("Why does a camera show no picture?",  # Q48 P3: the 'we say so' line and the search box need the page's script
         f"{js(f'When {e(ag)} sends no image for a camera you tap, we say so under the row instead of showing anything else.', f'{e(ag)} may have no image for a camera you open.')} "
         f"{e(work[0].upper() + work[1:])}. Try a camera nearby on the same road."),
        ("Do you keep copies of these pictures?",
         f"No. A tapped picture goes straight from {e(ag)} to your browser; we neither copy nor read it. We copy only the "
         f"{count_of(k, 'camera')} on our own pages, about every 15 minutes, and show each one’s age."),
        ("How current is this list?",
         (f"We use WSDOT’s own camera list, minus other owners’ webcams: {n_all:,} cameras" if kind == "wsdot"  # the list also holds other owners' webcams
          else f"It is {e(ag)}’s own camera list: {n_all:,} {'in-service ' if kind == 'caltrans' else ''}cameras")
         + f"{' as of ' + read if read else ''}. We ask {e(ag)} for it about every {every} hours, so a camera it adds or removes "
         f"can take {every} hours or more to show up here."),
        ("How do I find the cameras on my drive?",
         js(f"Type a highway number and a place in the search box at the top{' (for example ' + e(eg) + ')' if eg else ''}, or open a highway",
            "Open a highway") + " in the list: its cameras run roughly in order along the road."),
    ]
    body = "".join(f"<h3>{e(q)}</h3><p>{a}</p>" for q, a in qa)
    return f'<section class="allcams__faq" id="questions" aria-labelledby="questions-h"><h2 id="questions-h">Questions about {e(ag)} cameras</h2>{body}</section>'


def oh_cams_words(cam_pages):
    """The link text to the Ohio camera page: 'every' only when its full ODOT list was built (Q48 review 12-30)."""
    n_all = ALLCAMS_N.get("OH")
    return (f"Every ODOT traffic camera in Ohio ({n_all:,}), by highway" if n_all
            else f"Our {cam_pages['OH'][1]} ODOT interstate cameras, by highway")


def cams_words(state, cam_pages):
    """Hub and home link text to a state's camera page: 'Every WSDOT camera in Washington (1,630), by highway' when its full
    list was built this build (Q48), else 'All 57 of our WSDOT cameras ...' (never 'every' without the list)."""
    path, n, agency = cam_pages[state]
    n_all = ALLCAMS_N.get(state)
    service = " in service" if state == "CA" else ""  # Caltrans: its in-service cameras only (3,458 of 3,644 on 12-30)
    return (f"Every {e(agency)} camera{service} in {e(STATE_NAMES[state])} ({n_all:,}), by highway" if n_all
            else f"All {n} of our {e(agency)} cameras, by highway")


def build_camera_pages(manifest, fetched, summary, page_caps, urls):
    """Q39: one page per state agency, /states/<state>/cameras/, for '<DOT> cameras' searches: every camera we already
    copy for that state's pass and road pages (one card per image, even when two pages share it), grouped by highway in
    milepost order (config/camera-pages.json), highways worst official report first. No new fetches and no new
    readings: images are the copies the pass and road pages serve, captions the ones they show.
    Returns {state: (path, cameras shown, agency)} for the hub links."""
    path_cfg = os.path.join(ROOT, "config", "camera-pages.json")
    if not os.path.exists(path_cfg):
        return {}
    with open(path_cfg) as f:
        cfg = json.load(f)
    roads = {}
    path_cor = os.path.join(ROOT, "config", "corridors.json")
    if os.path.exists(path_cor):
        with open(path_cor) as f:
            roads = {c["slug"]: c for c in json.load(f)["ready"]}
    passes = {p["slug"]: (p, st, lv) for p, st, lv in summary}
    out = {}
    for state, sc in cfg.items():
        if state.startswith("_") or state not in STATE_NAMES:
            continue
        sname, credit = STATE_NAMES[state], sc["agency"]
        page_of = {}  # slug -> (name, path, level, label, old or late note, what a road page's status stands for)
        for slug, (p, st, lv) in passes.items():
            if p["state"] == state:
                page_of[slug] = (p["name"].split(" (")[0], f"/passes/{slug}/", lv, status_label(st, lv, p["state"]),
                                 status_note(st, ZoneInfo(p.get("tz", "America/Los_Angeles"))), "")
        for slug, c in roads.items():
            if c["state"] == state:
                page_of[slug] = (f'{c["short"]} roads', f"/roads/{slug}/",
                                 *ROAD_STATUS.get(slug, ("unknown", LEVELS["unknown"][1], "", "")))
        configured = {cam["image"] for slug in page_of for cam in (passes[slug][0] if slug in passes else roads[slug])["cams"]}
        seen = {}
        for m in manifest.get("cams", []):
            if m["pass"] not in page_of or not m.get("saved") or not m.get("site_url"):
                continue
            rec = seen.setdefault(m["url"], {"m": m, "slugs": [], "copies": []})
            if m["pass"] in passes and rec["m"]["pass"] not in passes:
                rec["m"] = m  # a pass page's copy carries its reading caption
            if m["pass"] in passes:
                rec["copies"].append(m)
            rec["slugs"].append(m["pass"])
        if not seen:  # the agency's camera server failed this run: keep the URL (a 404 would drop it from Google), say so
            page = statecam_down(state, sname, sc, credit, page_of, manifest, fetched, sc.get("tz") or next(
                (p.get("tz") for p, *_ in summary if p["state"] == state), None))
            if page:
                path = f"/states/{hub_slug(state)}/cameras/"
                os.makedirs(os.path.join(SITE, path.strip("/")), exist_ok=True)
                with open(os.path.join(SITE, path.strip("/"), "index.html"), "w") as f:
                    f.write(page)
                urls.append(path)
                out[state] = (path, len(configured), credit)
            continue
        groups, read_cams_on = {}, []
        for url, rec in seen.items():
            picked = read_copy(rec["copies"], passes, page_caps)
            m = picked[0] if picked else rec["m"]  # the copy whose pass page reads this camera (Tombstone on Santiam's list)
            info = sc["cams"].get(url, {})
            home = passes[m["pass"]][0] if m["pass"] in passes else roads[m["pass"]]
            route = info.get("route") or home["route"]
            cap = page_caps.get(m["pass"], ("", {}))[1].get(m["cam"]) if m["pass"] in passes else None
            groups.setdefault(route, []).append((info.get("mp"), m, list(dict.fromkeys(rec["slugs"])), cap, info))
            if picked:  # Q48 item 2: our readings
                read_cams_on.append((route, statecam_place(m["title"]), page_of[m["pass"]][:2], picked[1],
                                     not sun_up(home, fetched), bool(old_cls(m, fetched))))
        tz = ZoneInfo(sc.get("tz") or next((p.get("tz") for p, *_ in summary if p["state"] == state), None) or "America/Los_Angeles")

        rname = lambda r: r.replace("-", " ") if not r.startswith("I-") else r  # Caltrans 'US-50' -> 'US 50'

        def about(slug, route):
            """True when this page's report is about this highway alone: a pass on it, or a road page whose every
            checkpoint list is on it (Lake Tahoe and Big Bear mix several highways, so they never colour one)."""
            if slug in passes:
                return passes[slug][0]["route"] == route
            c = roads[slug]
            return c["route"] == route and all(rname(x["route"]) == route for x in c.get("cc_routes", []))

        def worst(route, items):
            """(page with the worst official report among the pages about this highway, pages with a report, pages without);
            (None, 0, 0) when no page is about it alone. On a tie a fresh report goes before an
            old one, then the stricter Caltrans rule (cc_strict), then for snow or a closure the pass, because it says where."""
            pgs = [page_of[s] for s in dict.fromkeys(s for _mp, _m, slugs, *_r in items for s in slugs) if about(s, route)]
            pgs += [page_of[s] for s in page_of if about(s, route) and page_of[s] not in pgs]
            if not pgs:
                return None, 0, 0
            top = min(pgs, key=lambda x: (LEVEL_ORDER.index(x[2]), not x[3].startswith("Severe driving"), bool(x[4]), -cc_strict(x[3]), x[2] in ("closed", "snowice") and bool(x[5])))
            if top[2] not in ("closed", "snowice"):  # a report we could not load may be worse: never call the highway clear
                top = next((x for x in pgs if x[3] in NOT_LOADED), top)
            none = sum(1 for x in pgs if x[2] == "unknown")
            return top, len(pgs) - none, none

        lv_of = lambda r: worst(r, groups[r])[0][2] if worst(r, groups[r])[0] else "unknown"
        top_of = {r: worst(r, groups[r])[0] for r in groups}
        order = sorted(groups, key=lambda r: (LEVEL_ORDER.index(lv_of(r)), -cc_strict(top_of[r][3]) if top_of[r] else 0,
                                              not (top_of[r] and top_of[r][3].startswith("Severe driving")), -len(groups[r]), r))
        path = f"/states/{hub_slug(state)}/cameras/"
        n = len(seen)
        off = len(configured - set(seen))
        card_urls = {m.get("url") for m in manifest.get("cams", []) if m.get("problem") == "placeholder"}
        dark = len((configured - set(seen)) & card_urls)
        missing = list({cam["image"]: cam for slug in page_of for cam in (passes[slug][0] if slug in passes else roads[slug])["cams"]
                        if cam["image"] not in seen}.values())  # named with links when 4 or fewer (Q39 P3: WA said only '1 of')
        index_rows, sections = "", ""
        for route in order:
            way = sc.get("routes", {}).get(route)
            items = sorted(groups[route], key=lambda x: (x[0] is None, x[0] or 0, x[1]["title"]))
            by_pos = route in sc.get("position_routes", []) and way and all("lat" in x[4] for x in items)
            if route in sc.get("position_routes", []) and not by_pos:  # Q39 P3: say so instead of a silent milepost order
                print(f"WARNING {path}: {route} falls back to milepost order (no position for "
                      f"{', '.join(x[1]['title'] for x in items if 'lat' not in x[4]) or 'the route direction'})")
            if way and all("lat" in x[4] for x in items):
                first = way.split()[0]  # 'west to east' -> lon rising; 'north to south' -> lat falling
                ax, sign = ("lon" if first in ("west", "east") else "lat"), (1 if first in ("west", "south") else -1)
                along = sorted(items, key=lambda x: (sign * x[4][ax], x[0] or 0, x[1]["title"]))
                if by_pos:  # ODOT restarts US 26 mileposts at each highway-name change: follow the road on the map
                    items = along
                else:  # milepost order; a camera without one sits after its nearest neighbour back along the road
                    key, last = {}, None
                    for x in along:
                        last = x[0] if x[0] is not None else last
                        key[id(x)] = (x[0] if x[0] is not None else (last if last is not None else -1) + 0.001)
                    items = sorted(items, key=lambda x: (key[id(x)], x[1]["title"]))
            mps = [x[0] for x in items if x[0] is not None]
            restart = by_pos and mps != sorted(mps)
            w, j, none = worst(route, items)
            anchor = re.sub(r"[^a-z0-9]+", "-", route.lower()).strip("-")
            k = len(items)
            if w:
                wname, wpath, wlv, wlabel, wnote, what = w
                many = j > 1 and wlv != "unknown"
                said = (f"worst on our {j} pages: {e(wname)}" if many else f"report: {e(wname)}")
                note = (f'{f"Worst official report on our {j} {e(route)} pages" if many else "Official report"}: {e(wlabel)} '
                        f'(<a href="{wpath}">{e(wname)}</a>{"".join(", " + e(x) for x in (what, wnote) if x)}).'
                        + (f' {none} more of our {e(route)} pages {"has" if none == 1 else "have"} no current report.'
                           if none and wlv != "unknown" else ""))
            else:
                wlv, wlabel, wnote = "unknown", "No road-wide report", ""
                said = "on " + ", ".join(e(page_of[s][0]) for s in dict.fromkeys(s for _mp, _m, sl, *_r in items for s in sl))
                note = "No page of ours reports on this road alone; each camera links to the page that reports on its area."
            # Utah (design review 12-30): people search the canyon, not the route: a road with one page of ours leads with it
            row_name = f"{w[0]} ({route.replace(' ', chr(160)).replace('-', chr(8209))})" if sc.get("name_rows") and w and j + none == 1 else route
            if row_name != route:  # the row already names the page (cycle 2: 'report: Little Cottonwood Canyon' said it twice)
                said = f"{k} camera{'' if k == 1 else 's'}"
            index_rows += (f'<li><a class="pass-row" href="#{anchor}">{shield(route)}'
                           f'<span class="pass-row__name">{e(row_name)}</span>'
                           f'<span class="pass-row__status {LEVELS[wlv][0]}"><span class="status-mark">{e(wlabel)}</span>'
                           f'<span class="pass-row__road">{said if row_name != route else f"{k} camera" + ("" if k == 1 else "s") + "; " + said}</span>{note_tag(wnote)}</span>'
                           f'<img class="pass-row__thumb" src="{items[0][1]["site_url"]}" alt="" width="112" height="84" '
                           f'loading="lazy" decoding="async"></a></li>')
            cards = "".join(statecam_fig(m, route, mp, [page_of[s][:2] for s in slugs], cap, fetched, tz, credit, info.get("owner"))
                            for mp, m, slugs, cap, info in items)
            order_words = (" in order along the road" if by_pos else " in milepost order") if k > 1 else ""
            restart_note = (f" {e(credit)} restarts mileposts where its highway names change, so they are not in order here."
                            if restart else "")
            hx = "h3" if sc.get("all") in ALLCAMS_SPEC else "h2"  # under 'Photos from the cameras we check' (design review 12-30)
            sections += (f'<{hx} id="{anchor}">{e(route)} camera{"" if k == 1 else "s"}{", " + e(way) if way and k > 1 else ""}</{hx}>'
                         f'<p class="note">{k} {e(credit)} camera{"" if k == 1 else "s"}'
                         f'{order_words}.{restart_note} {note}</p>'
                         f'<div class="cams">{cards}</div>')
        checked = fetched.astimezone(tz).strftime("%-I:%M %p %Z")
        find_html, all_html, n_all = "", "", 0
        if sc.get("all") in ALLCAMS_SPEC and REPORTS:  # Q48 steps 1-3: every Caltrans / ODOT Ohio / WSDOT camera, as text rows
            try:
                ours = {}
                for slug in page_of:
                    for cam in (passes[slug][0] if slug in passes else roads[slug])["cams"]:
                        pg = page_of[slug][:2]
                        if pg not in ours.setdefault(cam["image"], []):
                            ours[cam["image"]].append(pg)
                copy = {"ohgo": REPORTS.oh_cameras, "wsdot": REPORTS.wa_cameras, "udot": REPORTS.ut_cameras}.get(sc["all"], REPORTS.ca_cameras)()
                find_html, all_html, n_all = allcams_html(copy, ours, fetched, tz, kind=sc["all"],
                                                          our_pages=list(dict.fromkeys(v[:2] for v in page_of.values())))
            except Exception as ex:  # the list failing keeps the page as it was
                print(f"all cameras list failed for {state}: {type(ex).__name__}: {ex}")
                find_html, all_html, n_all = "", "", 0
        snow_html = ""  # a one-line note (calm, dark, no reading) goes under the find box; snow or ice rows above it (design review 12-30)
        try:
            snow_html = snow_now_html(read_cams_on, fetched, tz, credit, every=bool(n_all)) if read_cams_on else ""
        except Exception as ex:  # the box failing keeps the page as it was
            print(f"snow now box failed for {state}: {type(ex).__name__}: {ex}")
        ALLCAMS_N[state] = n_all
        faq_html = ""
        if n_all:  # Q48 plan item 5; a failure keeps the page without it
            try:
                faq_html = allcams_faq_html(sc["all"], state, sc, n_all, n, copy, tz)
            except Exception as ex:
                print(f"camera questions failed for {state}: {type(ex).__name__}: {ex}")
        if not n_all:  # no full list above them: the route photo headings stay h2
            sections = re.sub(r'<h3 id="([^"]+)">(.*?)</h3>', r'<h2 id="\1">\2</h2>', sections)
        title = f'{sc["title"] if n_all else sc.get("title_few", sc["title"])} | Conditions Now'  # no full list: never 'every'
        wh = sc.get("where", "mountain passes and highways")  # Ohio: 'Ohio interstates' (no passes)
        on_wh = wh if "where" in sc else f"{sname} {wh}"
        desc = (f"{n} live {credit} cameras on {on_wh} ({', '.join(order[:4])}{' and more' if len(order) > 4 else ''}), "
                f"in order along each highway, each with its image time. Updated about every 15 minutes.")
        if n_all:
            desc = sc.get("desc_all", "").format(n=f"{n_all:,}", roads=", ".join(order[:3]) + (" and more" if len(order) > 3 else "")) or (
                f"All {n_all:,} {credit} cameras in service, by highway, with a search by road, town or county; mountain pass "
                f"cameras ({', '.join(order[:3])} and more) checked every 15 minutes with the official report.")
        hub = f"/states/{hub_slug(state)}/"
        trail = [(HOME_CRUMB, "/"), (sname, hub), ("Cameras", None)]
        first = seen[next(iter(seen))]["m"]
        img = f'{BASE}/cams/{first["pass"]}/{first["cam"]}.jpg'
        ld = {"@context": "https://schema.org", "@type": "CollectionPage", "@id": f"{BASE}{path}", "url": f"{BASE}{path}",
              "name": title, "description": desc, "inLanguage": "en-US",
              "isPartOf": {"@type": "WebSite", "name": "Conditions Now", "url": f"{BASE}/"},
              "breadcrumb": crumbs_ld([(HOME_CRUMB, f"{BASE}/"), (sname, f"{BASE}{hub}"), ("Cameras", f"{BASE}{path}")])}
        odot = any(passes[s][0].get("source") == "odot-tripcheck" for s in page_of if s in passes)
        udot = any(passes[s][0].get("source") == "udot-api" for s in page_of if s in passes)
        body = f"""
{crumbs_html(trail)}
<div class="board-intro"><h1>{e((sc.get("h1") if n_all else sc.get("h1_few")) or f"{credit} cameras: live {sname} road and pass webcams")}</h1>
<p>{(sc["lede_all"].format(n=f"{n_all:,}", k=n, checked=checked) if n_all and sc.get("lede_all") else f"Every {e(credit)} camera {e(sc.get('every_words', 'in service'))}, {n_all:,} of them: <a href='#all'>listed by highway below</a>. We also copy and check {count_of(n, "camera")} on {e(wh)}, worst official report first; last check {checked}.") if n_all else f"{n} {e(credit)} cameras on {e(on_wh if 'where' in sc else sname + '’s ' + wh)}, by road, worst official report first. Images checked about every 15 minutes; last check {checked}."}</p></div>
{(find_html + snow_html) if snow_html.startswith('<p class="note snownow"') else snow_html + find_html}{f'<h2>{e(sc.get("checked_h", "Mountain passes and highways we check"))}</h2>' if n_all else ""}{(lambda t: f'<p class="note">{t.strip()}</p>' if t.strip() else "")(("" if n_all else f'These are the cameras on our {e(sname)} {"road" if sc.get("where") else "pass and road"} pages, not every {e(credit)} camera: for the rest, see <a href="{sc["all_url"]}">{e(sc.get("all_name") or DOT_NAMES[state][0])}</a>.') + ((f" {e(credit)} says the images of {off} more cameras on our pages are currently unavailable." if off > 4 and off == dark else " " + missed_cams(missing, credit, lambda c: c["title"], card_urls)) if off > 0 else ""))}
<section class="board" id="roads"><ul>{index_rows}</ul></section>
{all_html}
{faq_html}{f'<h2 class="allcams__photos">Photos from the cameras we check</h2>' if n_all else ""}{sections}
<h2>Where this comes from</h2>
<p>{f"{e(OWN_CREDIT[credit][0])}. We copy each camera about every 15 minutes" if credit in OWN_CREDIT else f"Camera images from {e(sc.get('credit_full') or credit)}, copied about every 15 minutes"}; each image shows {e(credit)}’s own time, and images more than {OLD_IMG_MIN} minutes old are greyed.
{e(sc.get("reports_words") or "Official reports and chain controls")} from <a href="{DOT_NAMES[state][1]}">{e(DOT_NAMES[state][0])}</a>, {e(sc.get("reports_where", "on each pass and road page"))}.
A reading under an image is our own, not {e(credit)}’s; it comes from our image model alone, which shows no reading unless it is sure.
Conditions change fast: check the official report right before you drive.</p>
{odot_disclaimer() if odot else ""}{udot_disclaimer() if udot else ""}
"""
        os.makedirs(os.path.join(SITE, path.strip("/")), exist_ok=True)
        with open(os.path.join(SITE, path.strip("/"), "index.html"), "w") as f:
            f.write(head(title, desc, path, social(title, desc, path, img, f'{first["title"]} {credit} camera') + json_ld(ld))
                    + body + FOOT)
        urls.append(path)
        out[state] = (path, n, credit)
    return out


def statewide_html(sw, sname, link, cams=(), fetched=None, interstates=(), nws_card=""):
    """North Dakota hub (Q40, for 'north dakota road conditions'): the first screen answers 'can I drive across the state
    right now?' from NDDOT's own segment wording: a verdict with the statewide tally in NDDOT's legend words, then the
    worst segments first with our copies of the I-94 and I-29 cameras that sit on them. Returns (top, rest): top goes
    before the interstate rows, rest (more segments, alerts) after them. cams: [(route, milepost, manifest cam)]."""
    tz = CORRIDOR_TZ
    n, rows, alerts, cls = sw["total"], sw["rows"], sw["alerts"], sw["cls"]
    words = dict((k, w) for k, w, _ in ND_CLASSES)
    closed_alerts = [a for a in alerts if a["closed"]]

    def when(t, fmt="%-I:%M %p %Z, %b %-d"):
        return f'NDDOT updated {t.astimezone(tz).strftime(fmt)}' if t else ""

    def where(r):
        return f'{r["route"]}: {r["where"]}' + (f' ({r["dir"]})' if r["dir"] else "")

    def routes_of(ks):
        out = []
        for r in rows:
            if r["cls"] in ks and r["route"] not in out:
                out.append(r["route"])
        return out

    bad = ("ice", "snow")
    n_unk = cls.get("unknown", 0)
    if cls.get("closed") or closed_alerts:
        lv, label, ks = "closed", "Closures reported", ("closed", "notravel")
    elif not n:
        lv, label, ks = "unknown", "NDDOT\u2019s segment report is unavailable", ()
    elif cls.get("notravel"):
        lv, label, ks = "closed", "No travel advised on some roads", ("notravel",)
    elif any(cls.get(k) for k in bad):
        what = " or ".join(w for k, w in (("snow", "snow"), ("ice", "ice")) if cls.get(k))
        lv, label, ks = "snowice", f"No closures; {what} in places", bad
    elif cls.get("wet"):
        lv, label, ks = "caution", "No closures; wet in places", ("wet",)
    elif cls.get("normal"):
        lv, label, ks = "clear", "No closures; seasonal conditions", ()
    else:
        lv, label, ks = "unknown", "No current report", ()
    focus = ""
    if ks:  # one count per legend word with its own roads: the old line gave one total for "ice or compacted snow or snow ..."
        say = {"closed": "closures", "notravel": "no travel advised", "ice": "ice or compacted snow",
               "snow": "snow, drifts, frost or slush", "wet": "wet roads"}
        parts = []
        for k in ks:
            rts = routes_of((k,))
            if not cls.get(k) or not rts:
                continue
            named = (", ".join(f'<span class="route-name">{e(x)}</span>' for x in rts[:4])
                     + (f" and {len(rts) - 4} more route{'s' if len(rts) > 5 else ''}" if len(rts) > 4 else ""))
            parts.append(f'{say[k]} on {cls[k]} of {n} segments ({named})')
        focus = f'<p class="verdict__official">NDDOT reports {"; ".join(parts)}.</p>' if parts else ""
    if n_unk and n_unk < n and lv != "unknown":
        focus += f'<p class="verdict__stale">{n_unk} of {n} segments have no condition we can read.</p>'
    if closed_alerts:
        focus += ('<ul class="checklist">' + "".join(f'<li><strong>NDDOT closure</strong>: {e(a["msg"])}</li>'
                                                     for a in closed_alerts[:3])
                  + more_closures(len(closed_alerts) - 3, "NDDOT", "alerts") + "</ul>")
    chips = [(k, cls.get(k, 0)) for k in ("closed", "notravel")] + [
        (k, cls.get(k, 0)) for k in ("ice", "snow", "wet", "unknown", "normal") if cls.get(k)]
    lvl = {"closed": "closed", "notravel": "closed", "ice": "snowice", "snow": "snowice", "wet": "caution",
           "unknown": "unknown", "normal": "clear"}
    chips = chips if n else []  # no segment report: no zero counts that read like an all-clear
    tally = "".join(f'<li class="{LEVELS[lvl[k] if c else "clear"][0]}"><span class="status-mark">{c} '
                    f'{words.get(k, "without a report")}</span></li>' for k, c in chips)
    extra = [f"visibility \u201c{e(v)}\u201d on {c} segment{'s' if c != 1 else ''}" for v, c in sorted(sw["vis"].items(), key=lambda x: -x[1])]
    if sw["slow"]:
        extra.append(f"travel speeds reduced on {sw['slow']} segment{'s' if sw['slow'] != 1 else ''}")
    extra_html = f'<p class="verdict__stale">NDDOT also reports {"; ".join(extra)}.</p>' if extra else ""
    inter = []  # one line per interstate we have a page for: its worst main condition, in NDDOT's legend words
    for sh in interstates:
        on = {r["cls"] for r in rows if r["route"] == sh}
        k = next((k for k in ("closed", "notravel", "ice", "snow", "wet", "unknown") if k in on), None)
        n_old, n_segs = sw.get("stale", {}).get(sh, (0, 0))
        inter.append(f'<dt>{e(sh)}</dt><dd>' + (f'{words[k]} in places' if k in words else
                                                 "no report on some segments" if k else "seasonal / good")
                     + (f' ({n_old} of {n_segs} segment{"s" if n_segs != 1 else ""} last updated more than '
                        f'{ND_STALE_H} hours ago)' if n_old else "") + '</dd>')
    inter_html = f'<dl>{"".join(inter)}</dl>' if inter else ""
    newest = sw.get("newest")
    one = sw["old"] == 1  # '1 of 749 was ... trusting it', not 'were ... them'
    old = (f' {sw["old"]} of {n} {"was" if one else "were"} last updated more than {sw["old_h"]} hours ago, so check the cameras '
           f'and NDDOT\u2019s map before trusting {"it" if one else "them"}.' if sw["old"] else "")
    verdict = (f'<section data-nosnippet class="verdict {LEVELS[lv][0]}" aria-label="North Dakota road status now">'
               f'<p class="verdict__source">{right_now(feed_late(["nd_roads.json"]), CORRIDOR_TZ)} across {e(sname)}, from NDDOT</p>'
               f'<h2 class="verdict__label">{e(label)}</h2>{focus}{inter_html}'
               f'<ul class="tally">{tally}</ul>{extra_html}'
               f'<p class="verdict__meta">Counts and wording as published by NDDOT for its {n} road-condition segments on '
               f'{sw["routes"]} interstate, US and state highway routes (a divided highway counts once per direction).'
               + (f' NDDOT\u2019s newest update {newest.astimezone(tz).strftime("%-I:%M %p %Z, %b %-d")}; it updates '
                  f'5 a.m. to 10 p.m. Central.' if newest else "")
               + f'{old} Check <a href="{link}">{e(link.split("//")[1].rstrip("/"))}</a> right before you drive.</p></section>')

    def li(r):
        return (f'<li class="{LEVELS[r["lv"]][0]}"><span class="status-mark">{e(r["cond"])}</span>'
                f'<span class="segments__where">{e(where(r))}</span>'
                + (f'<span class="segments__fc">{e(when(r["updated"]))}</span>' if r["updated"] else "") + '</li>')
    first, rest = rows[:8], rows[8:]
    seg_html = cam_html = ""
    if rows:
        seg_html = (f'<h2>Worst roads first</h2><ul class="segments">{"".join(li(r) for r in first)}</ul>'
                    + (f'<details class="segments-more"><summary>{count_of(len(rest), "more segment")}, worst first</summary>'
                       f'<ul class="segments">{"".join(li(r) for r in rest)}</ul></details>' if rest else ""))
        # Our copies of the I-94 / I-29 cameras whose milepost sits on (or within 2 miles of) one of the worst segments
        shown, figs = set(), []
        for r in first:
            lo, hi = sorted((r["mp"], r["mp2"]))
            for route, mp, m in cams:
                if route == r["route"] and lo - 2 <= mp <= hi + 2 and m["cam"] not in shown and len(figs) < 4:
                    shown.add(m["cam"])
                    checked = fetched.astimezone(tz).strftime("%-I:%M %p %Z")
                    figs.append(f'<figure class="cam{old_cls(m, fetched)}"><img src="{m["site_url"]}" alt="{e(route)} {e(sname)} webcam: '
                                f'{e(m["title"])}" width="640" height="360" {LAZY if figs else ""}decoding="async">'
                                f'<figcaption data-nosnippet><span>{e(m["title"])}</span>'
                                f'<span>On {e(where(r))}: {e(r["cond"])}</span>{cam_when(m, fetched, checked, tz)}'
                                f'</figcaption></figure>')
        on = sorted({route for route, *_ in cams})
        cam_html = ((f'<h3>Cameras on these roads</h3><div class="cams">{"".join(figs)}</div>' if figs else "")
                    + f'<p class="note">We copy NDDOT\u2019s cameras on {" and ".join(on) or "I-94 and I-29"}'
                    + (" only" if on else "") + f'; for cameras on other highways, see NDDOT\u2019s map at '
                    f'<a href="{link}">{e(link.split("//")[1].rstrip("/"))}</a>.</p>')
    al_html = "".join(
        f'<li class="{"is-closed" if a["closed"] else "is-unknown"}"><span class="status-mark">{e(a["cat"])}</span>'
        f'<span class="segments__where">{e(a["msg"])}</span>'
        f'<span class="segments__fc">{e("; ".join(x for x in (a["dir"], when(a["updated"], "%-I:%M %p %Z, %b %-d, %Y")) if x))}</span></li>'
        for a in alerts) or (
            f'<li class="is-unknown"><span class="status-mark">{"NDDOT\u2019s alerts did not load at this check" if (feed_late(["nd_alerts.json"]) or {}).get("none") else "No NDDOT alerts right now"}</span></li>')
    top = verdict + nws_card + seg_html + cam_html
    rest_html = (f'<h2 id="alerts">NDDOT alerts statewide</h2><ul class="segments">{al_html}</ul>'
                 f'<p class="note">Wording as published by NDDOT; rest-area notices are left out, and so are alerts past NDDOT\u2019s own end time '
                 f'unless its road report still says closed there. Check <a href="{link}">{e(link.split("//")[1].rstrip("/"))}</a> right before you drive.</p>')
    return top, rest_html


HIDDEN = os.path.join(ROOT, "_hidden")  # D50/D54: pages built only on request (CN_HIDDEN=1), never deployed (the deploy uploads _site)
COTRIP = ("CDOT’s COtrip", "https://www.cotrip.org/")


def hidden_pages(chain_rules=None, now=None, refresh=True):
    """OWNER D50/D54 step 2: the Colorado pass pages from config/passes.json `pending` entries marked hidden, built into _hidden/
    (outside _site, so the deploy never uploads them) and never listed in the sitemap, home, hubs or /sources/. CDOT's report
    and cameras are not ours yet (COtrip key, Q8): the page says so and links COtrip; it shows the NWS forecast and alerts at
    the pass, the elevation with its source and CDOT's traction rules. Returns [(path, html)]."""
    with open(os.path.join(ROOT, "config", "passes.json")) as f:
        todo = [p for p in json.load(f)["pending"] if p.get("hidden") and p.get("state") == "CO" and p.get("elev_ft")]
    if chain_rules is None:
        with open(os.path.join(ROOT, "config", "chain-rules.json")) as f:
            chain_rules = json.load(f)
    if refresh and todo:
        weather.refresh([(p["lat"], p["lon"]) for p in todo])
    now = now or datetime.now(timezone.utc)
    out = []
    STATE_NAMES["CO"] = "Colorado"  # only for these pages: STATE_ORDER (hub lists) was read at import and stays without it
    try:
        for p in todo:
            name, tz, summit = p["name"], ZoneInfo(p["tz"]), p.get("summit", True)
            path = f"/passes/{p['slug']}/"
            nws = weather.bundle(p["lat"], p["lon"], now)
            cot_name, cot_link = COTRIP
            title = f"{name}: forecast and road rules"
            place = "the pass" if summit else "the tunnel"
            desc = (f"{name}: National Weather Service forecast and alerts at {p['elev_ft']:,} ft, Colorado traction rules, "
                    f"and where to find CDOT’s road report and cameras.")
            src = f' <span class="note">({e(p["elev_src"])})</span>' if p.get("elev_src") else ""
            wx = (f'<h2>{e(name)} weather</h2>\n' + weather_html(nws, p, f'{"Summit forecast" if summit else "Forecast"} from the National '
                  f'Weather Service', now, tz, place)) if nws.get("periods") else ""  # a failed forecast is said once, in the outlook
            body = f"""
{crumbs_html([(HOME_CRUMB, "/"), (name, None)])}<h1 class="page-title">{e(name)}: forecast and road rules</h1>
<p class="route-line">{shield(p['route'])}<span>{e(pass_fact(p, name))}</span></p>
<p class="statusline is-unknown" data-nosnippet><span class="status-mark">Road report: check COtrip</span><span class="statusline__src">We don’t have CDOT’s road report or cameras for {e(name.split(" (")[0])} yet. <a href="{cot_link}"><strong>COtrip.org</strong></a>: closures, chain rules and cameras.</span></p>
{outlook_html(nws, p, now, tz, place, "at the top" if summit else "at the tunnel", above="what CDOT reports on COtrip")}
{wx}
{rules_html("CO", chain_rules, p["slug"])}
<h2>Before you go</h2>
<ul class="checklist"><li>Check road conditions, closures and cameras on <a href="{cot_link}">COtrip.org</a> right before you leave.</li>
<li>Drive on tires that meet CDOT’s Traction Law (above), or carry chains or an approved alternative traction device.</li></ul>
<h2>About {e(name)}</h2>
<dl class="facts"><dt>{"Summit elevation" if summit else "Elevation"}</dt><dd>{p["elev_ft"]:,} ft{src}</dd>
<dt>Highway</dt><dd>{e(p["route"])}, Colorado</dd>
<dt>Between</dt><dd>{e(p["between"])}</dd>
<dt>Road report and cameras</dt><dd><a href="{cot_link}">{cot_name}</a></dd></dl>
"""
            out.append((path, head(title, desc, path, '<meta name="robots" content="noindex">') + body + FOOT))
    finally:
        STATE_NAMES.pop("CO", None)
    for path, page in out:
        d = os.path.join(HIDDEN, path.strip("/"))
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, "index.html"), "w") as f:
            f.write(page)
    if out:
        shutil.copy(os.path.join(ROOT, "site", "styles.css"), os.path.join(HIDDEN, "styles.css"))
    return out


def build():
    t_step, steps = [time.monotonic()], []

    def step(name):
        """Where this build's time goes (one log line at the end): the sooner it is done, the fresher the pages."""
        steps.append(f"{name} {time.monotonic() - t_step[0]:.0f} s")
        t_step[0] = time.monotonic()
    with open(os.path.join(ROOT, "config", "passes.json")) as f:
        passes = json.load(f)["ready"]
    with open(os.path.join(ROOT, "config", "chain-rules.json")) as f:
        chain_rules = json.load(f)
    path_ski = os.path.join(ROOT, "config", "ski-areas.json")
    ski = {}
    if os.path.exists(path_ski):
        with open(path_ski) as f:
            ski = json.load(f)
    run_dir, manifest = latest_run()
    fetched = datetime.fromisoformat(manifest["fetched_at"]) if manifest else datetime.now(timezone.utc)
    if manifest:
        stale_fill(run_dir, manifest, fetched)
    checked = fetched.astimezone(TZ).strftime("%-I:%M %p %Z")
    global REPORTS
    REPORTS = reports.Reports(run_dir, fetched)
    PASS_BY_SLUG.update({p["slug"]: p for p in passes})
    cc_districts = {int(p["source"].rsplit("-d", 1)[1]) for p in passes if p.get("source", "").startswith("caltrans-cwwp2-d")}
    path_cor = os.path.join(ROOT, "config", "corridors.json")
    road_lcs, road_hw = [], set()
    if os.path.exists(path_cor):
        with open(path_cor) as f:
            for c in json.load(f)["ready"]:
                road_lcs += c.get("lcs") or []
                road_hw |= {x["hwy"] for x in c.get("ca_roads") or []}
                if c.get("source") == "caltrans-cc":
                    cc_districts |= {int(d) for x in c["cc_routes"] for d in cc_dists(x, c)}
    cc_by = REPORTS.caltrans(cc_districts)
    cc_rows = [r for rows in cc_by.values() for r in rows]
    try:
        SIGNS[:] = REPORTS.signs({d for d, rows in cc_by.items() if any(cc_read(r["cc"])[0] == "HT" and r["cc"].get("inService") == "true" for r in rows)})
        if SIGNS:
            print("signs: " + "; ".join(f'{x["route"]} {x["way"]} {x["at"]}: {x["said"]}' for x in SIGNS))
    except Exception as ex:  # the pages then name no reason
        print(f"signs failed: {type(ex).__name__}: {ex}")
    shut_lists = {}
    try:
        with_lcs = [p for p in passes if p.get("lcs")]
        shut_lists = REPORTS.closures({d for x in [p["lcs"] for p in with_lcs] + road_lcs for d in x["districts"]},
                                      {p["cc_route"] for p in with_lcs} | {x["route"] for x in road_lcs})
    except Exception as ex:  # a feed changing shape must never stop the deploy: the pages then say the list did not load
        print(f"lane closures failed: {type(ex).__name__}: {ex}")
    highways = None
    try:
        if hwys := {p["ca_roads"]["hwy"] for p in passes if p.get("ca_roads")} | road_hw:
            highways = REPORTS.highways(hwys, TZ)
            print(f"caltrans highways: " + (f"{highways['n']} highways, as of {datetime.fromtimestamp(highways['t'], timezone.utc):%H:%MZ}" if highways else "none"))
    except Exception as ex:  # the pages then keep the QuickMap advice
        print(f"caltrans highways failed: {type(ex).__name__}: {ex}")

    os.makedirs(SITE, exist_ok=True)
    shutil.copy(os.path.join(ROOT, "site", "styles.css"), os.path.join(SITE, "styles.css"))
    for icon in ("favicon.ico", "favicon.svg", "apple-touch-icon.png", "icon-192.png", "icon-512.png"):
        shutil.copy(os.path.join(ROOT, "site", icon), os.path.join(SITE, icon))
    urls, summary, pages = ["/"], [], []
    hubs = hub_states(passes)
    past, new_rows, changes, fc_notes, page_caps, fc_gaps = {}, [], {}, {}, {}, set()  # fc_gaps: no NWS alerts or forecast
    old_rows = hist.load(fetched)
    ut = {p["slug"] for p in passes if p.get("state") == "UT"}
    for r in old_rows:
        past.setdefault(r["p"], []).append(devices_then(dict(r, ch=r.get("cx") or r.get("ch")), ut))  # the exact chain answer; "ch" is stored coarse
    nexts = {}  # road_next() of each pass
    lates, moved = {}, set()  # passes whose official feed did not load this run (feed_late); passes whose report changed in 24 h
    reads = {}
    for r in read_cams.load(fetched):
        reads.setdefault(r["p"], []).append(two_readers(r))
    wreads = {}
    for r in read_cams.load(fetched, hours=2, fname=read_cams.webcam_file):
        wreads.setdefault(r["p"], []).append(r)
    stamp = int(fetched.timestamp())
    step("feeds")
    history_thumbs({p["slug"]: reads[p["slug"]] for p in passes if p.get("read", True) and p["slug"] in reads}, fetched)
    step("history pictures")
    strips = summit_strips(passes, fetched)
    step("strips")
    daylights = last_daylight(passes, fetched, no_photo_slugs(passes, manifest))
    step("daylight views")
    road_fc, road_pts = [], {}  # Q15: NWS text, gridpoint and alerts for every pass and for the road pages' own points
    if os.path.exists(path_cor):
        with open(path_cor) as f:
            roads = json.load(f)["ready"]
        road_fc = [c["fc"] for c in roads if c.get("fc")]
        road_pts = {c["slug"]: road_points(c, {p["slug"]: p for p in passes}) for c in roads
                    if not c.get("fc") or c.get("alert_places")}
    weather.refresh([(x["lat"], x["lon"]) for x in passes + road_fc])
    try:
        edge = {st: {x["slug"] for c in roads if c.get("state") == st for x in c.get("related") or []} for st in HUB_STATES}  # Lookout Pass
        hub_pts = {st: [(p["name"].split(" (")[0], p["lat"], p["lon"]) for p in passes if p["state"] == st or p["slug"] in edge[st]]
                   for st in HUB_STATES}
        weather.refresh_area([x[1:] for pts in [*road_pts.values(), *hub_pts.values()] for x in pts], HUB_STATES)
        named = {c["slug"]: {x["name"].split(" (")[0] for x in c.get("related") or []} for c in roads}
        ROAD_NWS.update({slug: {**weather.along(pts, fetched), "passes": named[slug]} for slug, pts in road_pts.items()})
        STATE_NWS.update({st: weather.statewide(st, pts, fetched) for st, pts in hub_pts.items()})
    except Exception as ex:  # an NWS answer changing shape must never stop the deploy
        print(f"road alerts failed: {type(ex).__name__}: {ex}")
    step("NWS")

    def mirror(c, max_w=None):
        """Copy the collected image into the site and return its URL (we serve our own copies). With max_w, a wider
        image is served scaled down to that width (same aspect; the HF raw copy stays full size)."""
        src = c.get("stale_src") or os.path.join(run_dir, c["pass"], f'{c["cam"]}.jpg')  # D37b copy
        rel = f'/cams/{c["pass"]}/{c["cam"]}.jpg'
        os.makedirs(os.path.join(SITE, "cams", c["pass"]), exist_ok=True)
        dst = os.path.join(SITE, rel.lstrip("/"))
        if not (max_w and shrink_jpeg(src, dst, max_w)):
            shutil.copy(src, dst)
        return f"{rel}?t={stamp}"

    with open(os.path.join(ROOT, "config", "wa-mileposts.json")) as f:
        WA_POINTS.update(json.load(f))
    with open(os.path.join(ROOT, "config", "id-roads.json")) as f:
        id_roads = json.load(f)
    with open(os.path.join(ROOT, "config", "ut-roads.json")) as f:
        ut_roads = json.load(f)
    for p in passes:
        tz = ZoneInfo(p.get("tz", "America/Los_Angeles"))
        src = p.get("source", "")
        st = None
        try:
            if not run_dir:
                pass
            elif p["state"] == "WA":
                st = wsdot_status(run_dir, p["wsdot_name"], p["route"])
            elif p["state"] == "CA":
                st = caltrans_status(p["cc_route"], cc_rows, (p["lat"], p["lon"], p["cc_km"]) if p.get("cc_km") else None)
                held_at = [x for kind, _, spots in (st or {}).get("cc_stops", []) if re.match(r"All .*\bheld$", kind) for x in spots]
                if held_at and p.get("lcs") and (sign := sign_words([dict(p["lcs"], route=p["cc_route"])], {d for d in DIRS.values() if any(f"({d})" in x for x in held_at)})):
                    st["sign"] = sign
            elif src == "odot-tripcheck":
                st = odot_status(run_dir, p)
            elif src == "idaho-511" and p["state"] == "ID":
                st = idaho_status(run_dir, p)
            elif src == "mdt-rwis":
                st = mdt_status(run_dir, p)
            elif src == "udot-api":
                st = udot_status(run_dir, p)
        except Exception as ex:  # a feed changing shape must never stop the deploy
            print(f"status failed for {p['slug']}: {type(ex).__name__}: {ex}")
        late = lates[p["slug"]] = feed_late(pass_feeds(p))
        try:
            if src == "udot-api" and not late and not st and udot_stale(run_dir, p):
                PASS_STALE.add(p["slug"])
        except Exception as ex:  # noqa: BLE001 (the sampler then keeps every frame of the pass)
            print(f"UDOT stale check failed for {p['slug']}: {type(ex).__name__}")
        if late and not late["shown"]:
            st = NotLoaded()
        elif late and st:
            st["late_t"] = late["t"]
            st["label"] = re.sub(r" now$", "", st.get("label") or "") or None  # "No chain controls now" was true at that check
        try:
            lcs = pass_closures(p, shut_lists, fetched)
        except Exception as ex:
            print(f"lane closures failed for {p['slug']}: {type(ex).__name__}: {ex}")
            lcs = None
        if lcs and (shut := closures.label(lcs)):
            print(f"lane closures: {p['slug']}: {shut}")
            if not st:  # the chain-control list is missing: a closure we do know of is still said
                st = {"road": "", "weather": "", "temp": "", "restrictions": [], "updated": None, "chain_points": 0, "cc_lost": True}
            st.update(level="closed", label=shut)
        if lcs and st:
            st["lcs"] = lcs
        hw = None
        try:
            hw = ca_roads.on_pass(highways, p["ca_roads"], fetched) if p.get("ca_roads") else None
        except Exception as ex:
            print(f"caltrans highways failed for {p['slug']}: {type(ex).__name__}: {ex}")
        if hw:
            for x in hw["said"]:
                if re.search(r"\bclosed\b", x["said"], re.I) and x not in hw["shut"]:
                    print(f"caltrans highways: {p['slug']}: not read as a closure now: {x['said'][:160]}")
            if (shut := ca_roads.label(hw, p["route"])) and not closures.at_pass(lcs):  # a lane-list closure miles away yields to one at the pass
                print(f"caltrans highways: {p['slug']}: {shut}")
                if not st:  # the chain-control list is missing: a closure Caltrans wrote is still said
                    st = {"road": "", "weather": "", "temp": "", "restrictions": [], "updated": None, "chain_points": 0, "cc_lost": True}
                st.update(level="closed", label=shut)
            if st:
                st["hw"] = dict(hw, route=p["route"])
                if hw_chain_rule(st, p["route"]):
                    print(f"caltrans highways: {p['slug']}: chains on part of {p['route']}: {hw['chains'][0]['said'][:160]}")
        if (p.get("wsdot_road") or p.get("odot_road") or p.get("idaho_road") or p.get("udot_events")) and run_dir:
            dot = AGENCY[p["state"]]
            try:
                found = (wsdot_road_alerts(run_dir, p, WA_POINTS) if p.get("wsdot_road") else odot_road_incidents(run_dir, p) if p.get("odot_road")
                         else udot_road_events(run_dir, p, ut_roads) if p.get("udot_events") else idaho_road_events(run_dir, p, id_roads))
            except Exception as ex:
                print(f"{dot} alerts failed for {p['slug']}: {type(ex).__name__}: {ex}")
                found = None
            for r in wa_alerts.maybe_shut(found):
                print(f"{dot} alerts: {p['slug']}: not flagged as a closure now: {r['msg'][:160]}")
            if shut := wa_alerts.label(found):
                print(f"{dot} alerts: {p['slug']}: {shut}")
                if not st:  # the report is missing: a closure we do know of is still said
                    st = {"road": "", "weather": "", "temp": "", "restrictions": [], "updated": None,
                          "no_report": "WSDOT\u2019s pass report did not load" if p["state"] == "WA" else
                          f"{dot}\u2019s road report did not load" if isinstance(st, NotLoaded) else
                          # UDOT: a stamp older than UDOT_MAX_AGE or an empty row (udot_status), not a missing segment
                          f"{dot} has no current road report for this pass" if p["state"] == "UT" else f"{dot} has no road report for this pass"}
                st.update(level="closed", label=shut)
            if st:
                st["alerts"] = found
            elif found:
                st = st if isinstance(st, NotLoaded) else NoReport()
                st.alerts = found
            try:
                ends = ends_shut(run_dir, p, passes)
            except Exception as ex:
                print(f"the road at the end of {p['slug']} failed: {type(ex).__name__}: {ex}")
                ends = []
            if ends and st:
                st["ends"] = ends
            elif ends and found:
                st.ends = ends
            if st and st.get("said") and not late and not any(re.search("avalanche", r["msg"], re.I) for r in (found or {}).get("rows", [])):
                try:
                    st["dropped"] = wa_alerts.dropped_notice(past.get(p["slug"], []), st["said"], p["route"], fetched) if not wa_alerts.shut(found) else None
                except Exception as ex:
                    print(f"dropped notice failed for {p['slug']}: {type(ex).__name__}: {ex}")
                if st.get("dropped"):
                    print(f"WSDOT notice gone from the report: {p['slug']}: {st['dropped']['note'][:160]}")
        level = classify(st)
        if st and st.get("updated"):
            age_h = (fetched - st["updated"]).total_seconds() / 3600
            st["age_h"] = age_h
            if age_h >= STALE_HOURS:
                st["stale_h"] = age_h
        try:
            nxt = nexts[p["slug"]] = road_next(run_dir, p, fetched, id_roads) if run_dir else []
        except Exception as ex:
            print(f"road up to the pass failed for {p['slug']}: {type(ex).__name__}: {ex}")
            nxt = []
        ans = {q: a for q, a, _ in answers(st, level, p["state"])[0]}
        advice = {"Carry chains or traction tires", "Traction tires advised", "Advised"}
        if st and level == "caution" and not st.get("label") and chain_key(ans.get("Chains?")) in advice | {"Advised"}:
            st["label"] = ans["Chains?"].replace("Advised", "Chains advised", 1) if ans["Chains?"].startswith("Advised") else ans["Chains?"]
        elif st and level == "caution" and not st.get("label") and any(
                re.search(r"carry chains|traction (tires|devices)", t, re.I) for _, t in st.get("restrictions", [])):
            st["label"] = "Carry chains or traction tires"
        elif st and level == "caution" and not st.get("label") and any(
                re.search(r"chains? (are )?(advised|recommended)", t, re.I) for k, t in st.get("restrictions", []) if k not in INFO_ONLY):
            st["label"] = "Chains advised"  # Idaho 511 "Snow Chains Recommended" on a road it calls dry or wet
        if st and p["state"] != "CA" and not st.get("label") and (odd := odd_label(st, level)):
            print(f"{p['slug']}: road words we don't know: {odd}")
            st["label"] = odd
        if not st and p["state"] in NOT_CARRIED:
            ans = dict.fromkeys(ans, "Unknown")  # the history rows keep what they always said, so nothing reads as a change
        if led := chain_led(st, level, ans, p["state"]):
            st["label"] = led  # the report says bare or wet, or gives no surface: the chain rule sets the colour
        if in_places(st, level, ans, nxt):
            st["in_places"] = True  # not a label: the board row keeps the agency's words beside it ("Icy Patches")
        row = {"t": fetched.isoformat(), "p": p["slug"], "lv": level,
               "lb": (st or {}).get("label") or own_label(st, level),
               # the rows keep the words they always had, so the lane closure list (2026-12-18) does not read as a change of the report
               "op": ("Unknown" if alerts_of(st) else ans.get("Open?")) if not st else ans.get("Open?") if p["state"] not in ("CA", "WA", "OR", "ID") else "Closed" if level == "closed" else "Not in this feed" if p["state"] == "CA" else "No closure reported", "ch": chain_key(ans.get("Chains?")), "cx": ans.get("Chains?"),
               "sn": ans.get("Snow on the road?"), "wa": water_said(st)[:200], "road": ((st or {}).get("road") or "")[:200],
               **({"rq": st["udot_q"]["road"]} if st and 0 < len((st.get("udot_q") or {}).get("road") or "") <= 200 else {}),
               "up": st["updated"].isoformat() if st and st.get("updated") else None}
        hist_rows = [dict(r) for r in past.get(p["slug"], []) if r["t"] != row["t"]]
        gone = last_report(hist_rows + [dict(row, _t=fetched)]) if not st else None
        if not late:  # a feed that did not load is no check of the report: no row, so its return is no "change" either
            new_rows.append(row)
            hist_rows.append(dict(row, ch=row["cx"], _t=fetched))
        h_now = fetched if late else None
        last = (gone, fetched) if gone else None
        cams = [c for c in manifest.get("cams", []) if c["pass"] == p["slug"] and c.get("saved")]
        for c in cams:
            c["site_url"] = mirror(c)
            if by := p["cams"][c["cam"]].get("by"):  # another agency's camera on this page: its own link words and image time
                c["by_short"] = SHORT_CREDIT.get(by, CAM_CREDIT.get(by, by))
        checked = fetched.astimezone(tz).strftime("%-I:%M %p %Z")
        nws = weather.bundle(p["lat"], p["lon"])
        now_utc = datetime.now(timezone.utc)
        look = outlook(nws, p["elev_ft"], now_utc, tz)
        fc_notes[p["slug"]] = fc_note(look)
        if nws["alerts"] is None or not look or not look[2]:
            fc_gaps.add(p["slug"])
        name = p["name"].split(" (")[0]
        web = p.get("webcam")  # Q38 webcam-first template (docs/plan/webcam-pages.md)
        one = web and len(p["cams"]) == 1  # single-camera pass (Wauconda, Snowmans Hill...): singular copy, no 'All cameras' grid
        # 'US 395 at Crestview' -> 'Crestview' (the note already says 'on US 395'); WSDOT titles keep the part after ':'
        place = lambda c: re.sub(rf"^{re.escape(p['route'])} (at|near) ", "", c['title'].split(':', 1)[-1].strip())
        # the span names places, not views: 'Cape Horn, southbound' -> 'Cape Horn'; one place at both ends -> 'at Cape Horn'
        # (MDT weather-station views too: 'Homestake Pass, roadway' / ', overpass' / ', pullout' / ', north curve';
        # Idaho 511's 'Lookout Pass, second view' / 'Malad Summit, pavement view')
        site = lambda c: re.sub(r",\s*(looking \w+|(north|south|east|west)(bound)?|roadway|overpass|pullout|\w+ (curve|corner)|(second|pavement) view)$",
                                "", place(c), flags=re.I)
        # D39: every camera at one spot (Idaho 511's two views of each summit; Sherman, MacDonald, Big Hole): no 'road order', no 'west to east'
        one_place = bool(web) and len(p["cams"]) > 1 and len({site(c).lower() for c in p["cams"]}) == 1
        title = (f"{name} Webcam: Live {p['route']} Camera & Road Conditions | Conditions Now" if one else
                 f"{name} Webcams: Live {p['route']} Cameras & Road Conditions | Conditions Now" if web else
                 f"{name} Road Conditions, Webcams & Chain Status | Conditions Now")
        # search snippet (owner 2026-11-30): what the page gives, and that it is live, not a stale reading
        dot_short = {"Caltrans QuickMap": "Caltrans", "ODOT TripCheck": "ODOT"}.get(DOT_NAMES[p["state"]][0], DOT_NAMES[p["state"]][0])
        official = f"the official {dot_short} report, " if p["state"] != "WY" else ""
        desc = (f"{name}: live webcam analysis, {official}chains and the forecast. "
                f"Updated about every 15 minutes; open for the latest.")
        if p["state"] in NOT_CARRIED and not web:  # no chain status to promise
            title = f"{name} Road Conditions: Webcams & Forecast | Conditions Now"
            desc = (f"{name}: live webcam analysis, the pass forecast and a link to {dot_short}\u2019s official road report. "
                    f"Updated about every 15 minutes; open for the latest.")
        short_credit = {"odot-tripcheck": "ODOT", "idaho-511": "Idaho 511", "mdt-rwis": "MDT", "udot-api": "UDOT"}.get(src, CAM_CREDIT.get(src, DOT_NAMES[p["state"]][0]))  # whose cameras (Teton Pass: Idaho 511's, not WYDOT's)
        short_all = " and ".join(s for _, s in publishers(p))  # Lookout Pass: Idaho 511 and MDT
        if web:
            n_cams = len(p["cams"])
            # no chain status to promise where we do not carry the official report (Teton Pass, WYDOT)
            tail = (f"{official}chains and the forecast" if p["state"] not in NOT_CARRIED else
                    f"the forecast and a link to {dot_short}\u2019s official report")
            desc = (f"{name} webcams: {'both' if n_cams == 2 else 'all ' + str(n_cams)} {short_all} cameras on {p['route']}{'' if one_place else ' in road order'}, each with its "
                    f"age, our reading of the road, {tail}. Updated about every 15 minutes.")
            if one:
                desc = (f"{name} webcam: the {short_credit} camera on {p['route']} with its image time, our reading of the road, "
                        f"{tail}. Updated about every 15 minutes.")
            if ask_open(p):  # D54 low-CTR: its searchers ask 'is it open?' (GSC 12-26: 169 impr at pos 9.2, 0 clicks)
                title = f"Is {name} Open? Live {p['route']} Webcams & Road Report | Conditions Now"
                desc = (f"Is {name} open? {dot_short}\u2019s {p['route']} road report, checked about every 15 minutes, with "
                        f"{'both' if n_cams == 2 else 'all ' + str(n_cams)} {short_all} cameras, our reading of the road, chains and the forecast.")
        camread, caps = camread_html(p, reads.get(p["slug"], []), cams, fetched, tz, CAM_CREDIT.get(src, DOT_NAMES[p["state"]][0])) if p.get("read", True) else ("", {})
        cam_html = "".join(
            f'<figure class="cam{old_cls(c, fetched)}"><img src="{c["site_url"]}" alt="{e(name)} webcam: {e(c["title"])}" '
            f'width="640" height="480" {LAZY if i else ""}decoding="async">'
            f'<figcaption data-nosnippet><span>{e(c["title"])}</span>{cam_when(c, fetched, checked, tz)}'
            f'{cap_line(caps, c)}<a class="cam__live" href="{e(c["url"])}" rel="noopener">Newest image from {e(short_credit)}</a>'
            f'</figcaption></figure>'
            for i, c in enumerate(cams)) or no_cams_html(manifest, p["slug"])
        credit = " and ".join(dict.fromkeys(cr for cr, _ in publishers(p, cams)))  # every agency whose image the page shows
        if web and p.get("read", True):
            caps = webcam_caps(p, wreads.get(p["slug"], []), cams, fetched, tz, dict(caps))
        stuck = None
        if web:  # lead = the summit camera (config cams[web.lead], default 0; indices stay stable); the rest by milepost
            sides = tuple(web.get("sides", ("west", "east")))
            lead_i = web.get("lead", 0)
            ref_mp = p["cams"][lead_i].get("mp")
            lead = next((c for c in cams if c["cam"] == lead_i), None)
            rest = sorted((c for c in cams if c is not lead), key=lambda c: (p["cams"][c["cam"]].get("mp") is None,
                                                                             p["cams"][c["cam"]].get("mp") or 0))
            for c in cams:
                c["mp"] = p["cams"][c["cam"]].get("mp")
                c["owner"] = p["cams"][c["cam"]].get("owner")
            # "summit": false pages (Government Camp) name the place, never "the summit"
            anchor, lead_word = ("the summit", "summit") if p.get("summit", True) else (name, name)
            if web.get("anchor"):  # lead camera not at the summit itself (Tejon: Lebec, ~1 mi off): name its place instead
                anchor = lead_word = web["anchor"]
            stuck = stuck_lead(lead, rest, fetched)
            stuck_cam = lead if stuck else None  # still credited to its owner below (Tollgate Trailfinders' camera on TripCheck)
            if stuck:  # a picture hours old never leads the page; the note says why and links the agency's newest image
                lead = None
            lead_html = (webcam_fig(lead, 0, name, p["route"], fetched, checked, tz, caps, short_credit, ref_mp, sides, True, anchor)
                         if lead else stuck_note(stuck, lead_word, short_credit, p["cams"][lead_i]["image"], tz, fetched, len(rest)) if stuck else f'<p class="note">{e(card_words([m for m in manifest.get("cams", []) if m["pass"] == p["slug"] and m["cam"] == lead_i], short_credit)) or f"We got no usable image from the {e(lead_word)} camera this check."} '
                                      f'<a href="{e(p["cams"][lead_i]["image"])}" rel="noopener">See {e(short_credit)}’s newest image</a></p>')
            # no image at all because the agency's camera server refused us (D39: Idaho 511 and our runners, our copy too old) or did
            # not answer: the page-wide note that says so and links each camera, as on the old layout. Anything else (an agency card,
            # a failure no_cams_html can only call 'offline') keeps the per-camera notes below.
            nc = "" if cams else no_cams_html(manifest, p["slug"])
            none_html = nc if "refusing our requests" in nc or "did not answer us" in nc else ""
            if none_html:
                lead_html = none_html
            grid_html = "".join(webcam_fig(c, i + 1, name, p["route"], fetched, checked, tz, caps, short_credit, ref_mp, sides,
                                           anchor=anchor)
                                for i, c in enumerate(rest))
            got = {c["cam"] for c in cams}
            missed = [c for i, c in enumerate(p["cams"]) if i not in got and i != lead_i]  # a missing lead says so in its own place
        summit = p.get("summit", True)
        path = f"/passes/{p['slug']}/"
        trail = [(HOME_CRUMB, "/")]
        if p["state"] in hubs:
            trail.append((STATE_NAMES[p["state"]], f"/states/{hub_slug(p['state'])}/"))
        trail.append((name, None))
        sign = (crumbs_html(trail) +
                f'<h1 class="page-title">{e(name)} road conditions</h1>'
                f'<div class="summit-sign"><div class="summit-sign__face"><p class="summit-sign__name">{e(name)}</p>'
                f'<p class="summit-sign__sub">{"<span>Summit</span>" if summit else ""}<span>Elev {p["elev_ft"]:,} ft</span></p></div></div>')
        dot_name, dot_link = DOT_NAMES[p["state"]]
        dot_link = p.get("official_url") or dot_link
        if web:
            span = (f"from {site(rest[0])} to {site(rest[-1])}" if len(rest) >= 2 and site(rest[0]) != site(rest[-1]) else
                    f"at {site(rest[0])}" if rest else "")
            cards = {m.get("url") for m in manifest.get("cams", []) if m["pass"] == p["slug"] and m.get("problem") == "placeholder"}
            miss = missed_by(p, missed, short_credit, place, cards)
            if one:
                grid_sec = ""
            elif not rest:
                grid_sec = f'<h2>Other {e(name)} cameras</h2>\n<p class="note">{miss}</p>'
            else:
                k = len(rest)
                head2 = (f'{"Another" if k == 1 else "More"} {e(name)} camera view{"" if k == 1 else "s"}' if one_place and lead else
                         f'Other {e(name)} camera{"" if k == 1 else "s"}' if one_place or (k == 1 and not lead) else
                         f'{"All" if lead else "Other"} {e(name)} cameras, {e(sides[0])} to {e(sides[1])}')
                # Idaho 511 sends no image time (no Last-Modified): its cards show our check time, so say that
                grid_sec = f"""<h2>{head2}</h2>
<p class="note">{len(rest)} {"more " if lead else ""}{e(pubs[0]) + " " if len(pubs := shown_pubs(short_credit, [c for c in [lead, *rest] if c])) == 1 else ""}camera{"" if len(rest) == 1 else "s"} on {e(p['route'])}{" in road order" if span.startswith("from") else ""}{" " + e(span) if span else ""}{f"; {e(lead_word)} camera above" if lead else ""}.
{image_time_words(pubs, [c for c in [lead, *rest] if c])}; images more than {OLD_IMG_MIN} minutes old are greyed.{" " + miss if miss else ""}</p>
<div class="cams">{grid_html}</div>"""
            if none_html:  # the note above already links every camera
                grid_sec = ""
            body = f"""
{crumbs_html(trail)}<h1 class="page-title">{e(name)} webcam{"" if one else "s"} and road conditions</h1>
<p class="route-line">{shield(p['route'])}<span>{e(pass_fact(p, name))}</span></p>
{status_line(st, level, p['state'], tz, ans.get("Chains?"), last, late, nxt, name if ask_open(p) else "")}
{lead_html}
{grid_sec if stuck else ""}
{"" if same_stuck_photo(stuck, daylights.get(p['slug'])) else daylight_html(daylights.get(p['slug']), name, short_credit, tz, fetched, lead_word, not sun_up(p, fetched))}
{camread}
{strip_html(strips.get(p["slug"], []), name, short_credit, tz, stuck[0] if stuck else image_time(lead)[0] if lead else None, lead_word, fetched)}
{outlook_html(nws, p, now_utc, tz)}
{"" if stuck else grid_sec}<p class="note">{f"We show one {e(short_credit)} camera for this pass{f'; its image shows {e(short_credit)}’s own time' if lead else ''}. " if one else ""}{cam_credit(credit, copied=True)}{"".join(f" The {e(place(c))} camera belongs to {e(c['owner'])}; {e(short_credit)} shows it on its site." for c in ([lead or stuck_cam] if lead or stuck_cam else []) + rest if c.get("owner"))}{f" A reading under an image is our own, not {theirs(credit)}; most come from our image model alone, which shows no reading unless it is sure." if p.get("read", True) else ""}</p>
<div id="report">{verdict(st, level, p['state'], tz, name, p.get('official_url'), last, p.get('official_find', ''), late, nxt)}</div>
<h2>{e(name)} weather</h2>
{weather_html(nws, p, f'{"Summit forecast" if summit else "Forecast"} from the National Weather Service', now_utc, tz)}
{history_html(hist_rows, tz, DOT_NAMES[p['state']][0], reads.get(p["slug"], []) if p.get("read", True) else None, thumb_maker(p, name), p["state"] not in NOT_CARRIED, h_now)}
<h2>About {e(name)}</h2>
<dl class="facts"><dt>{"Summit elevation" if summit else "Elevation"}</dt><dd>{p["elev_ft"]:,} ft</dd>
<dt>Highway</dt><dd>{e(p["route"])}, {STATE_NAMES[p["state"]]}</dd>
<dt>Between</dt><dd>{e(p["between"])}</dd>
<dt>Official reports</dt><dd><a href="{dot_link}">{dot_name}</a></dd></dl>
{ski_html(p["slug"], name, ski)}
{rules_html(p["state"], chain_rules, p["slug"])}
<!--RELATED-->
<h2>Before you go</h2>
<ul class="checklist"><li>Check the official report on <a href="{dot_link}">{dot_name}</a> right before you leave.</li>
<li>Carry chains from November to April. Rules can change within the hour.</li>
<li>Fill up before the climb; services near the top are limited.</li></ul>
<!--ODOT-->
"""
            if SIMPLE:  # Q46 / OWNER D64: docs/plan/pass-page-simpler.md; a failure keeps the old layout for that page, never stops the build
              try:
                body = simple_pass_body(
                    p=p, name=name, one=one, trail=trail, st=st, level=level, tz=tz, ans=ans, last=last, late=late, nxt=nxt,
                    lead=lead, rest=rest, stuck=stuck, stuck_cam=stuck_cam, lead_html=lead_html, none_html=none_html, miss=miss,
                    fetched=fetched, checked=checked, caps=caps, short_credit=short_credit, credit=credit, ref_mp=ref_mp, sides=sides,
                    anchor=anchor, lead_word=lead_word, daylight=daylights.get(p['slug']), dark=not sun_up(p, fetched), strip=strips.get(p["slug"], []),
                    nws=nws, now_utc=now_utc, camread=camread, summit=summit, dot_name=dot_name, dot_link=dot_link,
                    hist=history_html(hist_rows, tz, DOT_NAMES[p['state']][0], reads.get(p["slug"], []) if p.get("read", True) else None,
                                      thumb_maker(p, name), p["state"] not in NOT_CARRIED, h_now),
                    rules=rules_html(p["state"], chain_rules, p["slug"]), ski_part=ski_html(p["slug"], name, ski), place=place, site=site,
                    one_place=one_place, span=span)
              except Exception as ex:
                print(f"simple layout failed for {p['slug']}, old layout kept: {type(ex).__name__}: {ex}")
        else:
            body = f"""
{sign}
<p class="route-line">{shield(p['route'])}<span>{e(pass_fact(p, name))}</span></p>
{verdict(st, level, p['state'], tz, name, p.get('official_url'), last, p.get('official_find', ''), late, nxt, top=True)}
{camread}
{outlook_html(nws, p, now_utc, tz)}
<h2>{e(name)} webcams</h2>
<div class="cams">{cam_html}</div>
<p class="note">{cam_credit(credit)}{" The line under each image is our own reading, not " + e(credit) + "’s." if p.get("read", True) else " Soon each camera will get its own reading: snow on the road, visibility and traffic."}</p>
<h2>{e(name)} weather</h2>
{weather_html(nws, p, f'{"Summit forecast" if summit else "Forecast"} from the National Weather Service', now_utc, tz)}
{history_html(hist_rows, tz, DOT_NAMES[p['state']][0], reads.get(p["slug"], []) if p.get("read", True) else None, thumb_maker(p, name), p["state"] not in NOT_CARRIED, h_now)}
<h2>About {e(name)}</h2>
<dl class="facts"><dt>{"Summit elevation" if summit else "Elevation"}</dt><dd>{p["elev_ft"]:,} ft</dd>
<dt>Highway</dt><dd>{e(p["route"])}, {STATE_NAMES[p["state"]]}</dd>
<dt>Between</dt><dd>{e(p["between"])}</dd>
<dt>Official reports</dt><dd><a href="{dot_link}">{dot_name}</a></dd></dl>
{ski_html(p["slug"], name, ski)}
{rules_html(p["state"], chain_rules, p["slug"])}
<!--RELATED-->
<h2>Before you go</h2>
<ul class="checklist"><li>Check the official report on <a href="{dot_link}">{dot_name}</a> right before you leave.</li>
<li>Carry chains from November to April. Rules can change within the hour.</li>
<li>Fill up before the climb; services near the top are limited.</li></ul>
<!--ODOT-->
"""
        page_caps[p["slug"]] = (name, caps, reads.get(p["slug"], []) if p.get("read", True) else [])  # Q39: caption; Q48: readings
        ld_trail = [(n, f"{BASE}{u or path}") for n, u in trail]
        pages.append((p, path, head(title, desc, path, pass_meta(p, name, title, desc, path, [c for c in cams if not stuck or c["cam"] != lead_i], fetched, ld_trail)) + body + FOOT))
        urls.append(path)
        summary.append(board_status(p, st, level, nxt))
        ch = last_change(hist_rows)
        if ch or (gone and not late):
            moved.add(p["slug"])
        changes[p["slug"]] = (f'<span class="pass-row__changed">Last report, seen {last_seen(gone, fetched, tz)}: {e(last_report_words(gone))}</span>'
                              if gone else changed_tag(ch, fetched, tz) if not isinstance(st, NotLoaded) else "")
        if late and not (gone and not late["shown"]):  # "Report not loaded" and the last wording already say it
            changes[p["slug"]] += late_tag(late, AGENCY[p["state"]], tz)

    if run_dir:
        print(f"history: {hist.append(fetched, new_rows)} rows added, {sum(map(len, past.values()))} loaded")
    checked = fetched.astimezone(TZ).strftime("%-I:%M %p %Z")

    def thumb(slug):  # the first camera we saved, unless it has sent one picture for hours and another is newer (stuck_lead)
        got = [c for c in manifest.get("cams", []) if c["pass"] == slug and c.get("saved")]
        c = next((c for c in got if not stuck_lead(c, [x for x in got if x is not c], fetched)), None)
        return (f'<img class="pass-row__thumb" src="{c["site_url"]}" alt="" '
                f'width="112" height="84" loading="lazy" decoding="async">') if c else ""

    tally_words = {"closed": "closed", "snowice": "with snow or ice", "caution": "wet or with chain or tire notices",
                   "clear": "clear or no chain controls", "unknown": "without a report"}

    def tally_html(items):
        away = sum(1 for q, st, _ in items if not st and q["state"] in NOT_CARRIED)  # not "without a report": the agency has one
        lost = sum(1 for _, st, _ in items if isinstance(st, NotLoaded))  # nor these: we could not load it
        counts = {k: sum(1 for *_, lv in items if lv == k) - (away + lost if k == "unknown" else 0) for k in LEVELS}
        red = {q["state"] == "CA" for q, _, lv in items if lv == "snowice"}  # Caltrans reports chain controls, not snow
        words = dict(tally_words, snowice="with chain controls" if red == {True} else
                     "with snow, ice or chain controls" if True in red else tally_words["snowice"])
        held = [q for q, st, lv in items if q["state"] == "CA" and lv in ("snowice", "caution") and ((st or {}).get("cc_stops") or (st or {}).get("cc_watch"))]
        if any(lv == "snowice" and q in held for q, _, lv in items):
            words["snowice"] += ", or traffic held or escorted"
        if any(lv == "snowice" and HARSH_WORDS.search((st or {}).get("label") or "") for _, st, lv in items):  # MDT's words, which don't say snow
            words["snowice"] += ", or severe driving conditions"
        if any(lv == "caution" and q in held for q, _, lv in items):  # Caltrans: "watch for snow on pavement", metered traffic
            words["caution"] = ("with a snow or traffic notice" if all(q["state"] == "CA" for q, _, lv in items if lv == "caution") else
                                "wet or with chain, tire, snow or traffic notices")
        return "".join(f'<li class="{LEVELS[k][0]}"><span class="status-mark">{n} {words[k]}</span></li>'
                       for k, n in counts.items() if n) + (
            f'<li class="is-unknown"><span class="status-mark">{lost} whose report did not load</span></li>' if lost else "") + (
            f'<li class="is-unknown"><span class="status-mark">{away} with the official report on the agency\u2019s site only</span></li>' if away else "")

    def changed_html(items):
        n = sum(1 for q, *_ in items if q["slug"] in moved)
        old = sum(1 for _, st, _ in items if (st or {}).get("stale_h"))  # the tally above counts these by what they last said (or by a newer, worse road up: board_status)
        text = (f'{n} pass{"es" if n > 1 else ""} changed {"their" if n > 1 else "its"} official report in the last 24 hours.' if n else "")
        text += (" " if n and old else "") + (f'{old} pass{"es have" if old > 1 else " has"} an official report {STALE_HOURS} or more hours old.' if old else "")
        return f'<p class="board-intro__changed">{text}</p>' if text else ""

    def late_line(items, tz=TZ):
        """Board intro: the agencies whose report did not load this run, how many passes that is, and what those rows show."""
        out, by = [], {}
        for q, *_ in items:
            if lt := lates.get(q["slug"]):
                by.setdefault((AGENCY[q["state"]], lt["shown"], lt["t"] if lt["shown"] else None), []).append(q)
        for (agency, shown, t), qs in by.items():
            n = f'{len(qs)} pass{"es" if len(qs) > 1 else ""}'
            out.append(f"{agency}\u2019s report has not loaded since our {hm(t, tz)} check; {n} show{'s' if len(qs) == 1 else ''} what it said then." if shown else
                       f"{agency}\u2019s report did not load at this check, so we have no current status for {n}.")
        return f'<p class="board-intro__fc">{e(" ".join(out))}</p>' if out else ""

    step("pass pages")
    corridor_rows, road_items = build_corridors(run_dir, manifest, fetched, mirror, urls, cc_rows, chain_rules, shut_lists, highways)
    try:  # Q44: road pages' official level for scripts/sample.py (hf_push.py), which has no other copy of it
        with open(os.path.join(ROOT, ".sample-signals.json"), "w") as f:
            json.dump({"t": fetched.isoformat(), "roads": {k: [v[0], v[1]] + ([True] if k in ROAD_ANSWERED else [])
                                                           for k, v in ROAD_STATUS.items()},
                       "stale": sorted(PASS_STALE)}, f)
    except Exception as ex:  # noqa: BLE001 (sample.py then keeps every road frame)
        print("sample signals not written:", type(ex).__name__)
    try:
        cam_pages = build_camera_pages(manifest, fetched, summary, page_caps, urls)
    except Exception as ex:  # a new page must never stop the deploy
        print(f"camera pages failed: {type(ex).__name__}: {ex}")
        cam_pages = {}
    roads = []
    if os.path.exists(path_cor):
        with open(path_cor) as f:
            roads = json.load(f)["ready"]
    for p, path, page in pages:  # written after the loop so related blocks can show every pass's and road's current status
        os.makedirs(os.path.join(SITE, "passes", p["slug"]), exist_ok=True)
        with open(os.path.join(SITE, "passes", p["slug"], "index.html"), "w") as f:
            rel = wider_html(p, p["name"].split(" (")[0], roads, cam_pages.get(p["state"])) + related_html(p, summary)
            odot = p.get("source") == "odot-tripcheck" or any(
                q.get("source") == "odot-tripcheck" and f'/passes/{q["slug"]}/' in rel for q, *_ in summary) or any(
                c["source"] == "odot-rw" and f'/roads/{c["slug"]}/' in rel for c in roads)
            udot = p.get("source") == "udot-api" or any(  # a Utah pass's UDOT status in this page's nearby lists
                q.get("source") == "udot-api" and f'/passes/{q["slug"]}/' in rel for q, *_ in summary)
            f.write(page.replace("<!--RELATED-->", rel, 1).replace("<!--ODOT-->", (odot_disclaimer() if odot else "")
                                                                             + (udot_disclaimer() if udot else ""), 1))

    def fc_line(items, roads=()):
        notes = [fc_notes.get(q["slug"]) for q, *_ in items], [note for *_, note in roads]

        def places(i):  # 0 = in the next OUTLOOK_HOURS, 1 = alerts that start later (a place can be in both)
            n, m = (sum(1 for x in k if x and x[i]) for k in notes)
            return " and ".join(x for x in (f'{n} pass{"es" if n > 1 else ""}' if n else "",
                                            f'{m} road{"s" if m > 1 else ""}' if m else "") if x)
        where, later = places(0), places(1)
        g = sum(1 for q, *_ in items if q["slug"] in fc_gaps)  # said, so that no note on those rows does not read as "nothing coming"
        r = sum(1 for path, *_ in roads if (ROAD_NWS.get(path.strip("/").split("/")[-1]) or {"alerts": ()})["alerts"] is None)
        gap = " and ".join(x for x in (f'{g} pass{"es" if g > 1 else ""}' if g else "", f'{r} road{"s" if r > 1 else ""}' if r else "") if x)
        gap = f"NWS alerts or forecasts did not load for {gap} at this check." if gap else ""
        text = f"NWS alerts, snow or freezing rain in the next {OUTLOOK_HOURS} hours at {where}." if where else ""
        text += (" " if text else "") + (f"NWS alerts that start later: {later}." if later else "")
        return f'<p class="board-intro__fc">{" ".join(x for x in (text, gap) if x)}</p>' if text or gap else ""

    all_roads = [r for v in road_items.values() for r in v]
    tally, changed_line = tally_html(summary), chain_line(summary) + changed_html(summary) + fc_line(summary, all_roads)
    def fc_tag(slug):
        t = note_text(fc_notes.get(slug, ()))
        return f'<span class="pass-row__fc">{e(t)}</span>' if t else ""

    def board_rows(state, btz=TZ):
        return "".join(
            f'<li><a class="pass-row" href="/passes/{p["slug"]}/">{shield(p["route"])}'
            f'<span class="pass-row__name">{e(p["name"].split(" (")[0])}</span>'
            f'<span class="pass-row__status {LEVELS[lv][0]}"><span class="status-mark">{e(status_label(st, lv, p["state"]))}</span>'
            f'<span class="pass-row__road">{e(shut_words(st, True)) if shut_words(st) else "" if (st or {}).get("label") and not (st or {}).get("chain_points") and not udot_one_way(st) else e(report_words(st))}</span>'
            f'{blocked_tag(st)}{notice_tag(st)}{water_tag(st, nexts.get(p["slug"]))}{chain_tag(st, lv, state)}{next_tag(nexts.get(p["slug"]), st, lv, state)}{stale_tag(st)}{udot_time_tag(p, st)}'
            f'{zoned(changes.get(p["slug"], "") + fc_tag(p["slug"]), ZoneInfo(p.get("tz", "America/Los_Angeles")), btz, fetched)}</span>'
            f'{thumb(p["slug"])}</a></li>'
            for p, st, lv in summary if p["state"] == state)

    def cams_line(state):
        """Home board: the state's camera page under its heading (until 2026-12-20 only the state hub linked to it)."""
        if state not in cam_pages:
            return ""
        path, n, agency = cam_pages[state]
        own = f' {data_credit(agency).strip()} {cam_credit(agency)}' if agency in OWN_CREDIT else ""
        return f'<p class="board__cams"><a href="{path}">{cams_words(state, cam_pages)}</a>{"." if own else ""}{own}</p>'

    groups = ""
    for state in sorted(dict.fromkeys(p["state"] for p, *_ in summary), key=STATE_ORDER.index):
        h = (f'<a href="/states/{hub_slug(state)}/">{STATE_NAMES[state]}</a>' if state in hubs else STATE_NAMES[state])
        groups += f"<h2>{h}</h2>{cams_line(state)}<ul>{board_rows(state)}{corridor_rows.get(state, '')}</ul>"
    if corridor_rows.get("IA"):
        groups += f'<h2><a href="/states/iowa/">Iowa</a></h2><ul>{corridor_rows["IA"]}</ul>'
    pass_states = {p["state"] for p, *_ in summary}
    road_only = [st for st in STATE_ORDER if st not in pass_states and st not in ("IA", "OH") and road_items.get(st)]  # OH: own hub (D54)
    for st in road_only:  # Arizona (D62a): road pages only, no state hub to link
        h = STATE_NAMES[st] if st in NO_HUB else f'<a href="/states/{hub_slug(st)}/">{STATE_NAMES[st]}</a>'
        groups += f'<h2>{h}</h2><ul>{corridor_rows.get(st, "")}</ul>'
    try:  # OWNER D51/D52: statewide hubs with no pages of ours under them (Kansas, Wisconsin, ...): one line each; Ohio (D54) in its place
        for st in sorted([*midwest.STATES, "OH"], key=STATE_NAMES.get):
            if st == "OH":
                if corridor_rows.get("OH") or run_dir and (load_run_json(run_dir, oh_ohgo.WX_FILE) or load_run_json(run_dir, oh_ohgo.INC_FILE)):
                    groups += ('<h2><a href="/states/ohio/">Ohio</a></h2><p class="board__cams">'
                               '<a href="/states/ohio/">Statewide closures and road sensors from ODOT</a></p>'
                               + (f'<p class="board__cams"><a href="{cam_pages["OH"][0]}">{oh_cams_words(cam_pages)}</a></p>'
                                  if "OH" in cam_pages else "")
                               + (f'<ul>{corridor_rows["OH"]}</ul>' if corridor_rows.get("OH") else ""))
            elif (mw_sw := midwest_sw(run_dir, st, fetched)):
                groups += (f'<h2><a href="/states/{hub_slug(st)}/">{STATE_NAMES[st]}</a></h2><p class="board__cams">'
                           f'<a href="/states/{hub_slug(st)}/">Statewide road conditions from {e(DOT_NAMES[st][0])}</a>'
                           f'{e(midwest_home_note(mw_sw, st, fetched))}</p>')
    except Exception as ex:
        print(f"home: midwest hubs line failed: {type(ex).__name__}: {ex}")
    pilot_urls = []
    try:  # Q53 (OWNER D71): /views/, /blooms/, /flower-farms/; never stops the deploy
        pilot_urls = pilots.write(sys.modules[__name__], fetched)
    except Exception as ex:
        print(f"pilot sections failed: {type(ex).__name__}: {ex}")
    home = f"""
<div class="board-intro"><h1>Mountain passes right now</h1>
<p>Live DOT cameras and official road reports, checked about every 15 minutes. Last check {checked}.</p>
<ul class="tally">{tally}</ul>{late_line(summary)}{changed_line}</div>
<section class="board" id="passes">{groups}</section>{pilots.home_block(pilot_urls)}
{odot_disclaimer() if any(q.get("source") == "odot-tripcheck" for q, *_ in summary) else ""}
{udot_disclaimer() if any(q.get("source") == "udot-api" for q, *_ in summary) else ""}
"""
    with open(os.path.join(SITE, "index.html"), "w") as f:
        f.write(head("Mountain pass conditions and live cameras | Conditions Now",
                     "Is the pass snowy right now? Live DOT cameras, official road reports and chain rules for Snoqualmie, Stevens, Donner, Santiam, Lookout and more, checked about every 15 minutes.",
                     "/") + home + FOOT)
    for state in sorted(hubs, key=STATE_ORDER.index):
        items = [x for x in summary if x[0]["state"] == state]
        sname, (dot_name, dot_link) = STATE_NAMES[state], DOT_NAMES[state]
        path = f"/states/{hub_slug(state)}/"
        names = [q["name"].split(" (")[0] for q, *_ in items]
        lead = ", ".join(names[:3]) + (f" and {len(names) - 3} more" if len(names) > 3 else "")
        # Q37 (4), SERP 2026-12-09: "washington pass report" 6,600/mo (+ "washington pass conditions" 720) is WA's phrase;
        # elsewhere "pass report" is small (OR 140) and "<state> (mountain) pass conditions" is what people type (OR 260, MT 110).
        phrase = HUB_PHRASE.get(state, "pass conditions")
        tn = [re.sub(r" Pass$", "", n) for n in names[:2]]  # "Snoqualmie, Stevens & All 9 Passes": keeps the title short
        two = " & ".join(tn) if len(names) <= 2 else f"{tn[0]}, {tn[1]}"
        title = (f"{sname} {phrase.title()}: {two} & All {len(names)} Passes Now | Conditions Now" if len(names) > 2
                 else f"{sname} {phrase.title()}: {two} Now | Conditions Now")
        desc = (f"{sname} {phrase} for {len(names)} mountain passes ({lead}): official {dot_name} reports, chain rules "
                f"and live webcams. Updated about every 15 minutes; open for the latest.")
        tz = board_zone(items)
        credits = sorted({CAM_CREDIT.get(q.get("source", ""), dot_name) for q, *_ in items}
                         | {cr for q, *_ in items if q.get("cams") for cr, _ in publishers(q)[1:]})  # Lookout's MDT cameras
        first = next((c for q, *_ in items for c in manifest.get("cams", []) if c["pass"] == q["slug"] and c.get("saved")), None)
        img = f'{BASE}/cams/{first["pass"]}/{first["cam"]}.jpg' if first else None
        alt = f'{first["title"]} webcam' if first else ""
        ld = {"@context": "https://schema.org", "@type": "CollectionPage", "@id": f"{BASE}{path}", "url": f"{BASE}{path}",
              "name": title, "description": desc, "inLanguage": "en-US",
              "isPartOf": {"@type": "WebSite", "name": "Conditions Now", "url": f"{BASE}/"},
              "breadcrumb": crumbs_ld([(HOME_CRUMB, f"{BASE}/"), (sname, f"{BASE}{path}")]),
              "mainEntity": {"@type": "ItemList", "itemListElement": [
                  {"@type": "ListItem", "position": i, "name": n, "url": f'{BASE}{u}'}
                  for i, (n, u) in enumerate([(n, f'/passes/{q["slug"]}/') for n, (q, *_) in zip(names, items)]
                                             + [(f"{sh} roads", rp) for rp, sh, *_ in road_items.get(state, [])], 1)]}}
        disclaimer = (odot_disclaimer() if any(q.get("source") == "odot-tripcheck" for q, *_ in items) else "") + (
            udot_disclaimer() if any(q.get("source") == "udot-api" for q, *_ in items) else "")
        msw = mt_statewide(run_dir) if state == "MT" else None
        nws_card, nws_line = state_alerts_html(state, fetched, tz)
        h1 = f"{sname} {phrase}: all passes now" if state in HUB_PHRASE else f"{sname} mountain pass conditions"
        mt_top = ""
        if msw:  # Q20/Q40: "montana road conditions" (27,100/mo): the first screen answers 'can I drive across Montana now?'
            title = f"{sname} Road Conditions Now: Closures, Snow & Ice, Pass Cameras | Conditions Now"
            desc = (f"Can you drive across {sname} right now? MDT's 511MT report for the {msw['total']:,} road sections it rates: "
                    f"closures, severe driving, snow and ice, worst first, with {lead} pass cameras. Updated about every 15 minutes.")
            ld["name"], ld["description"] = title, desc
            h1 = f"{sname} road conditions"
            mt_cams = {}  # MDT section id -> [(pass slug, our copy of its first saved camera)], from passes.json mdt_segments
            for q, *_ in items:
                m = next((c for c in manifest.get("cams", []) if c["pass"] == q["slug"] and c.get("saved") and c.get("site_url")), None)
                for sid in q.get("mdt_segments", []) if m else ():
                    mt_cams.setdefault(sid, []).append((q["slug"], m))
            try:
                mt_top = mt_verdict_html(msw, dot_link, mt_cams, fetched, cam_pages[state][0] if state in cam_pages else None,
                                         {sh: rp for rp, sh, *_ in road_items.get(state, [])}, nws_card)
            except Exception as ex:  # a feed changing shape must never stop the deploy
                print(f"Montana statewide failed: {type(ex).__name__}: {ex}")
                mt_top = ""  # the older layout below still shows MDT's statewide sections
        if mt_top:
            body = f"""
{crumbs_html([(HOME_CRUMB, "/"), (sname, None)])}
<div class="board-intro"><h1>{e(h1)}</h1>
<p>MDT's report for {msw["total"]:,} highway sections, plus {len(names)} passes with webcams. Checked about every 15 minutes; last {fetched.astimezone(tz).strftime("%-I:%M %p %Z")}.</p>{late_html(feed_late(["mdt_road_conditions.json"]), "MDT", dot_link, dot_name, tz, cls="board-intro__fc")}{nws_line}</div>
{mt_top}
<h2 id="passes-now">Mountain passes and I-90</h2>
<ul class="tally">{tally_html(items)}</ul>{late_line(items, tz)}{chain_line(items)}{changed_html(items)}{fc_line(items, road_items.get(state, []))}
<section class="board" id="passes"><ul>{board_rows(state, tz)}{corridor_rows.get(state, "")}</ul></section>
<h2>Where this comes from</h2>
<p>Road reports and camera images (unmodified) from <a href="{dot_link}">{e(dot_name)}</a>; forecasts on each pass page from the
<a href="https://www.weather.gov/">National Weather Service</a>. Conditions change fast: check the official report right before you drive.</p>
"""
        else:
            body = f"""
{crumbs_html([(HOME_CRUMB, "/"), (sname, None)])}
<div class="board-intro"><h1>{e(h1)}</h1>
<p>Official {e(dot_name)} reports and live webcams for {len(names)} {e(sname)} passes{", plus MDT's statewide road report" if msw else ""}, checked about every 15 minutes. Last check {fetched.astimezone(tz).strftime("%-I:%M %p %Z")}.</p>
<ul class="tally">{tally_html(items)}</ul>{late_line(items, tz)}{chain_line(items)}{changed_html(items)}{fc_line(items, road_items.get(state, []))}{
f'<p class="board-intro__cams"><a href="{cam_pages[state][0]}">{cams_words(state, cam_pages) if ALLCAMS_N.get(state) else f"All {cam_pages[state][1]} of our {e(cam_pages[state][2])} cameras on one page, by highway"}</a></p>'
if state in cam_pages else ""}{nws_line}</div>{nws_card}
<section class="board" id="passes"><ul>{board_rows(state, tz)}{corridor_rows.get(state, "")}</ul></section>
{mt_statewide_html(msw, dot_link) if msw else ""}
<h2>Where this comes from</h2>
<p>Road reports{" and camera images" if credits == [dot_name] else ""} from <a href="{dot_link}">{e(dot_name)}</a>{"" if credits == [dot_name] else "; camera images from " + e(" and ".join(credits))}; forecasts on each pass page from the
<a href="https://www.weather.gov/">National Weather Service</a>. Conditions change fast: check the official report right before you drive.{data_credit(dot_name)}{"".join(" " + cam_credit(c) for c in credits if c in OWN_CREDIT)}</p>
{disclaimer}
"""
        os.makedirs(os.path.join(SITE, "states", hub_slug(state)), exist_ok=True)
        with open(os.path.join(SITE, "states", hub_slug(state), "index.html"), "w") as f:
            f.write(head(title, desc, path, social(title, desc, path, img, alt) + json_ld(ld)) + body + FOOT)
        urls.append(path)

    for st in road_only:  # states with road pages and no pass pages (North Dakota): a hub of their road pages
        if st in NO_HUB:  # Arizona (D62a): road pages only, no /states/ hub
            continue
        sname, (dot_name, dot_link) = STATE_NAMES[st], DOT_NAMES[st]
        path, items = f"/states/{hub_slug(st)}/", road_items[st]
        shorts = [sh for _, sh, *_ in items]
        title = f"{sname} Road Conditions: {' & '.join(shorts)} Webcams | Conditions Now"
        desc = (f"{sname} road conditions on {' and '.join(shorts)}: {dot_name}'s road report for every segment and live "
                f"cameras along each interstate. Updated about every 15 minutes; open for the latest.")
        ld = {"@context": "https://schema.org", "@type": "CollectionPage", "@id": f"{BASE}{path}", "url": f"{BASE}{path}",
              "name": title, "description": desc, "inLanguage": "en-US",
              "isPartOf": {"@type": "WebSite", "name": "Conditions Now", "url": f"{BASE}/"},
              "breadcrumb": crumbs_ld([(HOME_CRUMB, f"{BASE}/"), (sname, f"{BASE}{path}")]),
              "mainEntity": {"@type": "ItemList", "itemListElement": [
                  {"@type": "ListItem", "position": i, "name": f"{sh} in {sname}", "url": f"{BASE}{rp}"}
                  for i, (rp, sh, *_) in enumerate(items, 1)]}}
        asis = f'<p class="note">{ND_ASIS}</p>' if st == "ND" else f'<p class="note">{MN_ASIS}</p>' if st == "MN" else ""
        sw = nd_statewide(run_dir, shorts) if st == "ND" else None
        nws_card, nws_line = state_alerts_html(st, fetched, CORRIDOR_TZ)
        top_html = rest_html = ""
        if sw:
            nd_cams = []  # (route, milepost, cam) for our copies on this state's road pages; milepost from NDDOT's title
            for rp, sh, *_ in items:
                slug = rp.strip("/").split("/")[-1]
                for m in manifest.get("cams", []):
                    mp = re.search(r"\bMP\s*([\d.]+)", m.get("title") or "")
                    if m["pass"] == slug and m.get("saved") and m.get("site_url") and mp:
                        nd_cams.append((sh, float(mp.group(1).rstrip(".")), m))
            top_html, rest_html = statewide_html(sw, sname, dot_link, nd_cams, fetched, shorts, nws_card)
            # Q40: 'north dakota road conditions' 74K/mo (301K in Jan); people ask about closures and no-travel advisories
            title = f"{sname} Road Conditions Now: Closures, No-Travel Advisories & Cameras | Conditions Now"
            desc = (f"Can you drive across {sname} right now? {dot_name}'s report for all {sw['total']} highway segments: "
                    f"closures, no-travel advisories, snow and ice, worst first, with {' and '.join(shorts)} cameras. "
                    f"Updated about every 15 minutes.")
            ld["name"], ld["description"] = title, desc
        elif st == "MN":
            try:
                with open(os.path.join(ROOT, "config", "corridors.json")) as f:
                    mn_cfg = {c["slug"]: c for c in json.load(f)["ready"] if c["state"] == "MN"}
                sw = mn_statewide(run_dir) if run_dir else None
                mn_cams, inter = [], []  # (routes, lat, lon, cam): our copies placed by the config's lat/lon
                for rp, sh, *_ in items:
                    c = mn_cfg.get(rp.strip("/").split("/")[-1])
                    if not c:
                        continue
                    rts = tuple(c.get("mn_routes") or [c["route"]])
                    inter.append((sh, rp, rts))
                    ccams = c.get("cams") or []
                    for m in manifest.get("cams", []):
                        cfg = ccams[m["cam"]] if m["pass"] == c["slug"] and isinstance(m.get("cam"), int) and m["cam"] < len(ccams) else {}
                        if (cfg.get("lat") is not None and cfg.get("lon") is not None and cfg.get("title") == m.get("title") and m.get("saved")
                                and m.get("site_url")):
                            mn_cams.append((rts, cfg["lat"], cfg["lon"], m))
                shut = {rp: ROAD_STATUS[sl][1] for _, rp, _ in inter if (sl := rp.strip("/").split("/")[-1]) in ROAD_STATUS
                        and ROAD_STATUS[sl][0] == "closed" and ROAD_STATUS[sl][3].startswith("on MnDOT")}
                if sw:
                    top_html, rest_html = mn_statewide_html(sw, dot_link, mn_cams, fetched, inter, nws_card, shut)
            except Exception as ex:  # a feed changing shape must never stop the deploy
                print(f"Minnesota statewide failed: {type(ex).__name__}: {ex}")
                sw, top_html, rest_html = None, "", ""
            if sw and sw["total"]:
                # Q42: 'minnesota road conditions' 49.5K/mo (301K at peak); people ask whether roads are snowy, icy or closed
                title = f"{sname} Road Conditions Now: Snow, Ice & Closures, with Cameras | Conditions Now"
                desc = (f"Can you drive across {sname} right now? MnDOT's winter driving report for all {sw['total']} "
                        f"highway segments: snow, slush and ice, worst first, with "
                        f"{', '.join(shorts[:-1]) + ' and ' + shorts[-1] if len(shorts) > 1 else ''.join(shorts)} cameras. "
                        f"Updated about every 15 minutes.")
                ld["name"], ld["description"] = title, desc
        cams_on = e(", ".join(shorts[:-1]) + " and " + shorts[-1] if len(shorts) > 2 else " and ".join(shorts))
        intro = (f"{e(dot_name)}’s report on every highway segment, with {cams_on} cameras, checked about every 15 minutes."
                 if st == "MN" and top_html else  # Q42: one line shorter, so the verdict starts higher on phones (Q40 Iowa P3)
                 f"{e(dot_name)}'s road report{' for every highway segment statewide' if sw else ''} and live cameras for "
                 f"{cams_on}, checked about every 15 minutes. Last check {fetched.astimezone(CORRIDOR_TZ).strftime('%-I:%M %p %Z')}.")
        body = f"""
{crumbs_html([(HOME_CRUMB, "/"), (sname, None)])}
<div class="board-intro"><h1>{e(sname)} road conditions</h1>
<p>{intro}</p>{late_html(feed_late([{"ND": "nd_roads.json", "MN": "mn_winter_driving.json"}[st]]), dot_name, dot_link, dot_link.split("//")[1].rstrip("/"), CORRIDOR_TZ, cls="board-intro__fc") if st in ("ND", "MN") else ""}{nws_line}</div>
{top_html or nws_card}
{"<h2>Interstates</h2>" if sw else ""}<section class="board" id="passes"><ul>{corridor_rows.get(st, "")}</ul></section>
{rest_html}
<h2>Where this comes from</h2>
<p>Road-condition wording{", alerts" if st == "ND" else ""} and camera images from the {e(sname)} Department of Transportation via <a href="{dot_link}">{e(dot_link.split("//")[1].rstrip("/"))}</a>,
as published. Conditions change fast: check the official map right before you drive.</p>
{asis}
"""
        os.makedirs(os.path.join(SITE, "states", hub_slug(st)), exist_ok=True)
        with open(os.path.join(SITE, "states", hub_slug(st), "index.html"), "w") as f:
            f.write(head(title, desc, path, social(title, desc, path) + json_ld(ld)) + body + FOOT)
        urls.append(path)

    for st in midwest.STATES:  # OWNER D51: hubs from Iowa DOT's Midwest winter road conditions alone (no pages of ours to list)
        sname, (dot_name, dot_link) = STATE_NAMES[st], DOT_NAMES[st]
        cfg, path = midwest.STATES[st], f"/states/{hub_slug(st)}/"
        try:
            sw = midwest_sw(run_dir, st, fetched)
            nws_card, nws_line = state_alerts_html(st, fetched, CORRIDOR_TZ)
            clo = load_run_json(run_dir, cfg["closures_file"]) if run_dir and cfg.get("closures_file") else None
            clo_late = feed_late([cfg["closures_file"]]) if cfg.get("closures_file") else None
            top_html, label, lv = midwest_hub_html(sw, st, fetched, nws_card, clo, clo_late) if sw else ("", "", "unknown")
        except Exception as ex:  # a feed changing shape must never stop the deploy
            print(f"{sname} statewide failed: {type(ex).__name__}: {ex}")
            sw, top_html, label, lv, nws_line = None, "", "", "unknown", ""
        if not sw:  # no copy at all: no page rather than an empty one (the sitemap keeps what it had only while the page exists)
            continue
        HUB_STATUS[path] = [lv, label]
        shut = not cfg.get("via") or bool(cfg.get("closures_file"))  # IDOT's layer (D53) has no closures: the title never promises them
        title = f"{sname} Road Conditions Now: Snow{', Ice & Closures' if shut else ' & Ice'} | Conditions Now"
        desc = (f"Are {sname} highways icy, snowy{' or closed' if shut else ''} right now? {dot_name}'s road conditions for every reported "
                f"{cfg.get('unit', 'segment')}, "
                f"worst first, with National Weather Service winter alerts. Checked about every 15 minutes.")
        ld = {"@context": "https://schema.org", "@type": "WebPage", "@id": f"{BASE}{path}", "url": f"{BASE}{path}",
              "name": title, "description": desc, "inLanguage": "en-US",
              "isPartOf": {"@type": "WebSite", "name": "Conditions Now", "url": f"{BASE}/"},
              "breadcrumb": crumbs_ld([(HOME_CRUMB, f"{BASE}/"), (sname, f"{BASE}{path}")])}
        body = f"""
{crumbs_html([(HOME_CRUMB, "/"), (sname, None)])}
<div class="board-intro"><h1>{e(sname)} road conditions</h1>
<p>{e(dot_name)}’s winter road report for {e(sname)} highways, checked about every 15 minutes.</p>{late_html(feed_late([cfg["file"], *([cfg["meta_file"]] if cfg.get("meta_file") else [])]), midwest_copy(st) if cfg.get("via") else "Iowa DOT’s copy of " + dot_name, dot_link, cfg["site"], CORRIDOR_TZ, cls="board-intro__fc")}{nws_line}</div>
{top_html}
<h2>Where this comes from</h2>
<p>{midwest_source_html(st)} Forecasts and alerts from the <a href="https://www.weather.gov/">National Weather Service</a>.
Conditions change fast: check the official map right before you drive.</p>
"""
        os.makedirs(os.path.join(SITE, "states", hub_slug(st)), exist_ok=True)
        with open(os.path.join(SITE, "states", hub_slug(st), "index.html"), "w") as f:
            f.write(head(title, desc, path, social(title, desc, path) + json_ld(ld)) + body + FOOT)
        urls.append(path)

    try:  # OWNER D54 Ohio build 1b: ODOT's OHGO closures and road-weather sensors (no statewide road-conditions report exists)
        path = "/states/ohio/"
        sw = oh_ohgo.statewide(load_run_json(run_dir, oh_ohgo.WX_FILE), load_run_json(run_dir, oh_ohgo.INC_FILE), fetched) if run_dir else None
        if not sw and corridor_rows.get("OH"):  # review: the road pages' breadcrumb and list need the hub even when OHGO did not load
            sw = oh_ohgo.nothing()
        if sw:
            nws_card, nws_line = state_alerts_html("OH", fetched, oh_ohgo.OH_TZ, above="ODOT closures and sensor readings")
            oh_roads = (f'<h2>Interstates with ODOT cameras</h2><section class="board"><ul>{corridor_rows["OH"]}</ul></section>'
                        if corridor_rows.get("OH") else "")
            with open(os.path.join(ROOT, "config", "corridors.json")) as f:  # the hub's route folds link our built Ohio road pages
                oh_pages = {c["route"]: f'/roads/{c["slug"]}/' for c in json.load(f)["ready"]
                            if c.get("source") == "ohgo" and f'/roads/{c["slug"]}/' in urls}
            top_html, label, lv = ohio_hub_html(sw, fetched, nws_card, roads_html=oh_roads, road_pages=oh_pages)
            HUB_STATUS[path] = [lv, label]
            title = "Ohio Road Conditions Now: Closures & Road Sensors | Conditions Now"
            desc = ("Ohio road conditions right now: ODOT's road closures and its road-weather sensor readings (dry, wet, "
                    "ice or snow watch), worst first, with National Weather Service winter alerts. Checked about every 15 minutes.")
            ld = {"@context": "https://schema.org", "@type": "WebPage", "@id": f"{BASE}{path}", "url": f"{BASE}{path}",
                  "name": title, "description": desc, "inLanguage": "en-US",
                  "isPartOf": {"@type": "WebSite", "name": "Conditions Now", "url": f"{BASE}/"},
                  "breadcrumb": crumbs_ld([(HOME_CRUMB, f"{BASE}/"), ("Ohio", f"{BASE}{path}")])}
            body = f"""
{crumbs_html([(HOME_CRUMB, "/"), ("Ohio", None)])}
<div class="board-intro"><h1>Ohio road conditions</h1>
<p>ODOT’s road closures and road-weather sensors across Ohio, checked about every 15 minutes.</p>{f'<p class="board-intro__cams"><a href="{cam_pages["OH"][0]}">{oh_cams_words(cam_pages)}</a></p>' if "OH" in cam_pages else ""}{late_html(feed_late(list(oh_ohgo.FILES)), "ODOT’s OHGO", OH_LINK, OH_SITE, oh_ohgo.OH_TZ, what="data", cls="board-intro__fc")}{nws_line}</div>
{top_html}
<h2>Where this comes from</h2>
<p>Road closures and road-weather sensor readings from the Ohio Department of Transportation, via the
<a href="https://publicapi.ohgo.com/">OHGO public API</a>, as published (ODOT: public domain); camera images on our road pages from ODOT too.
See <a href="{OH_LINK}">{OH_SITE}</a> for every camera and the full map. Forecasts and alerts from the <a href="https://www.weather.gov/">National Weather Service</a>.
Conditions change fast: check the official map right before you drive.</p>
"""
            os.makedirs(os.path.join(SITE, "states", "ohio"), exist_ok=True)
            with open(os.path.join(SITE, "states", "ohio", "index.html"), "w") as f:
                f.write(head(title, desc, path, social(title, desc, path) + json_ld(ld)) + body + FOOT)
            urls.append(path)
    except Exception as ex:  # a feed changing shape must never stop the deploy
        print(f"Ohio hub failed: {type(ex).__name__}: {ex}")

    sources = f"""
<h1>Data sources</h1>
<p>Conditions Now brings together information that state transportation departments and the National Weather Service publish.
We download camera images about every 15 minutes and serve our own copies, credited to the agency that took them.</p>
<ul class="checklist">
<li><strong>Washington:</strong> cameras, mountain pass reports, and alerts on crashes and closures from <a href="https://wsdot.com/travel/real-time/mountainpasses">WSDOT</a>. Camera image provided by WSDOT. Data provided by WSDOT.</li>
<li><strong>Oregon:</strong> cameras, road and weather reports, and incidents (crashes, closures, road work) from the Oregon Department of Transportation, via the <a href="https://www.tripcheck.com/">TripCheck</a> API.</li>
<li><strong>California:</strong> cameras, chain controls and lane closures from <a href="https://quickmap.dot.ca.gov/">Caltrans</a>, and Caltrans\u2019s <a href="https://roads.dot.ca.gov/">highway conditions</a> text, quoted with its time.</li>
<li><strong>Idaho, and Teton Pass in Wyoming:</strong> cameras, road conditions, and events (crashes, closures, road work) on the Idaho passes and on the Idaho side of Teton Pass and Raynolds Pass, from the Idaho Transportation Department, via <a href="https://511.idaho.gov/">Idaho 511</a>. The Teton Pass cameras are operated by <a href="https://www.wyoroad.info/">WYDOT</a>; we don't carry WYDOT's road report, so that page links to it.</li>
<li><strong>Montana:</strong> camera images (unmodified) and road conditions from the Montana Department of Transportation, via <a href="https://www.511mt.net/">511MT</a>, used under MDT's <a href="https://www.mdt.mt.gov/mdt/terms-of-use.aspx">terms of use</a>; also MDT's weather-station cameras on the Montana side of the summit on the Lookout Pass page.</li>
<li><strong>Utah:</strong> camera images (and UDOT’s list of every camera on our Utah camera page, whose images load from UDOT only when you tap one), road conditions, road-weather sensor readings and the list of crashes, closures and road work from the Utah Department of Transportation, via the <a href="https://www.udottraffic.utah.gov/">UDOT Traffic</a> developer API. Conditions Now is not affiliated with or endorsed by UDOT.</li>
<li><strong>Iowa:</strong> camera stills and winter road-condition wording, as published, from the Iowa Department of Transportation, via <a href="https://511ia.org">511ia.org</a>, shown with Iowa DOT's written permission. Closures and incidents on the I-80 and I-35 pages: Iowa DOT / Iowa 511 open data (<a href="https://data.iowadot.gov/">data.iowadot.gov</a>), licensed <a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>.</li>
<li><strong>North Dakota:</strong> camera images and road-condition wording, as published, from the North Dakota Department of Transportation, via <a href="https://travel.dot.nd.gov/">travel.dot.nd.gov</a> and NDDOT's published data feeds. {ND_ASIS}</li>
<li><strong>Minnesota:</strong> camera images (unmodified) and winter road-condition wording, as published, from the Minnesota Department of Transportation, via <a href="https://511mn.org/">511mn.org</a>. {MN_ASIS}</li>
{"".join(f'<li><strong>{STATE_NAMES[st]}:</strong> {midwest_source_html(st, short=True)}</li>' for st in sorted(midwest.STATES, key=STATE_NAMES.get))}
<li><strong>Ohio:</strong> road closures, road-weather sensor readings and camera images (on our I-70, I-71 and I-75 pages), as published, from the Ohio Department of Transportation, via the <a href="https://publicapi.ohgo.com/">OHGO public API</a> (ODOT calls this data public domain); the full map and every camera at <a href="https://www.ohgo.com/">ohgo.com</a>.</li>
<li><strong>Arizona:</strong> road closures, crashes, road work, road-weather station readings and camera images (on our I-17 and I-40 pages), as published, from the Arizona Department of Transportation, via the <a href="https://az511.com/developers/doc">AZ511 developer API</a>. ADOT publishes no road-conditions report, so those pages never say whether a road is snowy or clear. Our copies of ADOT camera images appear only when az511.com sends them to us; the full map and every camera at <a href="https://az511.com/">az511.com</a>.</li>
<li><strong>Forecasts:</strong> the <a href="https://www.weather.gov/">National Weather Service</a>.</li>
<li><strong>National park webcams</strong> (<a href="/views/">views pages</a>): the <a href="https://www.nps.gov/">National Park Service</a>. We copy and resize the images. Conditions Now is not affiliated with or endorsed by the National Park Service.</li>
<li><strong>Wildflowers</strong> (<a href="/blooms/">bloom pages</a>): counts of public sightings from <a href="https://www.inaturalist.org/">iNaturalist</a>; rain totals from NOAA\u2019s Regional Climate Centers (<a href="https://www.rcc-acis.org/">ACIS</a>); satellite pictures contain modified Copernicus Sentinel data {fetched.year}.</li>
<li><strong>Flower farms</strong> (<a href="/flower-farms/">farm pages</a>): each farm\u2019s own website, with the date we read it.</li>
</ul>
<p>Conditions change fast. Always check official closures and chain rules before you drive.</p>
<h2>Oregon DOT (ODOT) data disclaimer</h2>
{"".join(f"<p>{e(t)}</p>" for t in ODOT_DISCLAIMER)}
<h2>UDOT data disclaimer</h2>
{"".join(f"<p>{e(t)}</p>" for t in UDOT_DISCLAIMER)}
"""
    os.makedirs(os.path.join(SITE, "sources"), exist_ok=True)
    with open(os.path.join(SITE, "sources", "index.html"), "w") as f:
        f.write(head("Data sources and disclaimers | Conditions Now",
                     "Where Conditions Now gets its camera images, road reports and forecasts.", "/sources/") + sources + FOOT)
    urls.append("/sources/")
    privacy = """
<h1>Privacy</h1>
<p>Conditions Now uses Google Analytics to count visits: which pages people open, how they got here (for example from a search),
the kind of device, whether the page opened inside an app's own browser (for example Facebook or Reddit; only the app's
name, never the full browser details), the rough region, and how long each part of a page (cameras, road status, forecast) stays on screen.
We use it only to decide which pages and sections to improve.</p>
<p>Google Analytics sets cookies and does not give us names, email addresses or exact locations. We have turned off sharing
this data with Google for other purposes, and we do not run ads or sell data.</p>
<p>To opt out on any site that uses Google Analytics, use Google's <a href="https://tools.google.com/dlpage/gaoptout">opt-out browser add-on</a>
or block cookies in your browser. The site works the same without them.</p>
<p>Questions: <a href="mailto:hello@conditionsnow.com">hello@conditionsnow.com</a></p>
"""
    os.makedirs(os.path.join(SITE, "privacy"), exist_ok=True)
    with open(os.path.join(SITE, "privacy", "index.html"), "w") as f:
        f.write(head("Privacy | Conditions Now", "How Conditions Now counts visits with Google Analytics.", "/privacy/") + privacy + FOOT)
    urls += pilot_urls
    try:  # Q47 (OWNER D65): nothing at all unless CN_REPORTS=1; a report failing must never stop the deploy
        urls += reports_page.write(SITE, head, FOOT, crumbs_html, STATE_NAMES)
    except Exception as ex:
        print(f"reports section failed: {type(ex).__name__}: {ex}")
    changed = page_dates(urls, summary, new_rows, roads, cam_pages, fetched)
    with open(os.path.join(SITE, "sitemap.xml"), "w") as f:
        f.write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
                + "".join(f"<url><loc>{BASE}{u}</loc>{f'<lastmod>{changed[u]}</lastmod>' if u in changed else ''}</url>" for u in urls) + "</urlset>\n")
    with open(os.path.join(SITE, "robots.txt"), "w") as f:
        f.write(f"User-agent: *\nAllow: /\nSitemap: {BASE}/sitemap.xml\n")
    with open(os.path.join(SITE, "CNAME"), "w") as f:
        f.write("conditionsnow.com\n")
    try:  # Q51 (OWNER D69): IndexNow key file at the root; never stops the deploy
        print("indexnow key file:", indexnow.write_key(SITE))
    except Exception as ex:
        print(f"indexnow key file failed: {type(ex).__name__}: {ex}")
    try:
        print(f"reports: {REPORTS.save()} official feeds kept for the next run")
    except Exception as ex:  # losing the copy must never stop the deploy
        print("reports: copy not saved:", type(ex).__name__, str(ex)[:150])
    step("home, hubs and files")
    print("build time:", ", ".join(steps))
    print(f"built {len(urls)} pages into {SITE}")
    if os.environ.get("CN_HIDDEN") == "1":  # D50: never in the deploy's _site, never in the sitemap
        try:
            print(f"hidden: {len(hidden_pages(chain_rules))} pages into {HIDDEN}")
        except Exception as ex:  # a hidden page must never stop the deploy
            print(f"hidden pages failed: {type(ex).__name__}: {ex}")


if __name__ == "__main__":
    build()
