#!/usr/bin/env python3
"""Official road-report feeds (WSDOT, ODOT, Idaho 511, MDT, Iowa DOT, NDDOT, Caltrans chain controls): the last answer of each,
carried from run to run in keep/reports/ (Actions cache, public data only), and what to say when an agency gave us none.

Why: on 2026-12-17 01:19Z Caltrans's server did not answer. All 10 California passes then said Caltrans had "No current report",
and 15 minutes later that the report had "Changed ..., was No current report": our failed check shown as the agency's news. A road
page on two Caltrans districts (I-5) could even have said "No chain controls now" with one district's checkpoints missing.

Now: a feed that did not arrive is read from our copy for up to COPY_MAX, and the pages say from which check it is; after that they
say the report did not load, never that there is none. Such a check adds no row to the status history (history.py).

  files in keep/reports/: the feeds as collect.py saves them, cc_d<NN>.json (chain controls) and lcs_d<NN>.json (lane closures) per Caltrans district, ca_highways.json (Caltrans's highway text), index.json {name: run time}
"""
import csv
import json
import os
import shutil
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta

import ca_cams
import oh_cams
import wa_cams
import ut_cams
import ca_roads
import closures
import midwest
import oh_ohgo
import az511
import signs

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIR = os.path.join(ROOT, "keep", "reports")
UA = "ConditionsNow/0.1 (+https://conditionsnow.com; hello@conditionsnow.com)"
CC_URL = "https://cwwp2.dot.ca.gov/data/d{d}/cc/ccStatusD{d:02d}.json"  # Caltrans chain controls, one file per district
HW_NAME = "ca_highways.json"  # Caltrans's highway conditions text (ca_roads.py), one request for every highway we need
LCS_URL = "https://cwwp2.dot.ca.gov/data/d{d}/lcs/lcsStatusD{d:02d}.csv"  # Caltrans lane closures (closures.py); the JSON is 6 times larger
COPY_MAX = timedelta(minutes=60)  # chain rules change within the hour: an older copy is never shown as the report
LOOKUP_MAX = timedelta(days=7)    # ODOT's code list (words for its codes) hardly ever changes and is not a report
LOOKUPS = {"odot_rw_metadata.json"}
CC_TIMEOUT, CC_SILENT = 20, 2     # seconds per district; stop asking after this many in a row without an answer

# What a usable answer looks like: an error message or an empty list is valid JSON too, and would read as "no reports"
SHAPE = {
    "wsdot_pass_reports.json": lambda d: isinstance(d, list) and len(d) > 0,
    "wsdot_road_alerts.json": lambda d: isinstance(d["features"], list),
    "idaho_winterroads.json": lambda d: isinstance(d, list) and len(d) > 0,
    "idaho_events.json": lambda d: isinstance(d, list) and len(d) > 0,  # ~100 rows statewide, as for ODOT below
    "odot_rw_reports.json": lambda d: isinstance(d["road-weather-reports"], list),
    "odot_rw_metadata.json": lambda d: bool(d["road-weather-items"]),
    "odot_incidents.json": lambda d: len(d["incidents"]) > 0,  # ~90 rows statewide: an empty list is a broken answer, not a clear road
    "mdt_road_conditions.json": lambda d: isinstance(d, dict) and len(d) > 20,
    "udot_roadconditions.json": lambda d: isinstance(d, list) and len(d) > 50,  # 280 UDOT segments on 2026-12-25
    "udot_mountainpasses.json": lambda d: isinstance(d, list) and len(d) > 10,  # 78 UDOT passes on 2026-12-25
    "udot_events.json": lambda d: isinstance(d, list) and len(d) > 0,  # 62 rows statewide on 2026-12-25 (59 road work all winter)
    "iowa_winter_driving.json": lambda d: (isinstance(d["data"]["mapFeaturesQuery"]["mapFeatures"], list)
                                            and not d["data"]["mapFeaturesQuery"].get("error")),
    # MnDOT lists its "Normal" segments too (~430 statewide on 2026-12-22): a short list is a broken answer, not clear roads
    "mn_winter_driving.json": lambda d: (len(d["data"]["mapFeaturesQuery"]["mapFeatures"]) > 50
                                          and not d["data"]["mapFeaturesQuery"].get("error")),
    # ~100 Iowa events statewide on 2026-12-24 (road work all year): an empty list is a broken answer, as for ODOT
    "ia_events.json": lambda d: len(d["events"]) > 0 and not d.get("error"),
    "ia_event_extents.json": lambda d: isinstance(d["extents"], list) and not d.get("error"),
    "mn_events.json": lambda d: isinstance(d["events"], list) and not d.get("error"),  # no closure or crash is an answer
    "nd_roads.json": lambda d: len(d["features"]) > 0,
    # Iowa DOT's Midwest set, one file per state (OWNER D51/D52): KS ~1,030 rows, WI ~1,300, SD ~875, NE ~886 on 2026-12-25;
    # none for the state is a broken answer, not clear roads
    **{f: (lambda d, st=st: not d.get("error") and d["per_state"].get(st, {}).get("total", 0) > 100) for f, st in midwest.FILES.items()},
    **{f: (lambda d: not d.get("error") and bool(d["edited"])) for f in midwest.META_FILES},  # IDOT's layer time (D53)
    **{f: (lambda d: not d.get("error") and isinstance(d["closures"], list)) for f in midwest.CLOSURE_FILES},  # MoDOT (D54): none is an answer
    "nd_alerts.json": lambda d: isinstance(d["features"], list),
    **az511.SHAPE,  # ADOT az511 (D62a): ~2,200 events statewide; no alert is an answer
    **oh_ohgo.SHAPE,  # ODOT Ohio OHGO (D54): 165 sensor sites; no incident is an answer
}


def usable(name, d):
    try:
        if name == HW_NAME:  # a page without Caltrans's own time or without any highway is not its report
            return d["n"] > 0 and d["t"] > 0
        if name.startswith("lcs_"):  # no closure on our roads is an answer; a list with no rows at all is not
            return d["n"] > 0 and d["t"] > 0
        return bool(SHAPE.get(name, lambda x: len(x["data"]) > 0)(d))
    except (KeyError, TypeError, IndexError):
        return False


def _json(path):
    try:
        with open(path) as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


class Reports:
    """The official feeds of one build. get(name) -> the feed or None; late(names) -> what the page must say about them."""

    def __init__(self, run_dir, fetched, folder=None):
        self.run_dir, self.fetched, self.dir = run_dir, fetched, folder or DIR
        self.index = _json(os.path.join(self.dir, "index.json")) or {}
        self.silent = 0  # Caltrans requests in a row without an answer
        self.mem, self.state = {}, {}  # state: name -> (time of the data shown or last seen, "new" | "copy" | "none")

    def _time(self, name):
        try:
            t = datetime.fromisoformat(self.index[name])
            return t if t <= self.fetched else None
        except (KeyError, TypeError, ValueError):
            return None

    def _settle(self, name, d):
        """Decide between this run's answer `d` and our copy."""
        t = self._time(name)
        if d is not None and usable(name, d):
            self.mem[name], self.state[name] = d, (self.fetched, "new")
            return
        old = _json(os.path.join(self.dir, name)) if t and self.fetched - t <= (LOOKUP_MAX if name in LOOKUPS else COPY_MAX) else None
        if old is not None and usable(name, old):
            self.mem[name], self.state[name] = old, (t, "copy")
        else:
            self.mem[name], self.state[name] = None, (t, "none")
        print(f"reports: {name} did not arrive; " + (f"using our copy of {t:%H:%MZ}" if self.mem[name] is not None else "no usable copy"))

    def get(self, name):
        if name not in self.state:
            self._settle(name, _json(os.path.join(self.run_dir, name)) if self.run_dir else None)
        return self.mem[name]

    def _districts(self, url, districts, fetch):
        """One Caltrans file per district. A server that is silent twice in a row is not asked again in this build."""
        got, again = {}, []
        for d in sorted(districts):
            if self.silent >= CC_SILENT:
                break
            got[d], answered = fetch(url.format(d=d))
            self.silent = 0 if answered else self.silent + 1
            if not answered:  # a refusal (403, 404) is an answer: not asked for again
                again.append(d)
        if len(again) == 1 and self.silent < CC_SILENT:  # one slip while the others came through: ask that one again
            got[again[0]], _ = fetch(url.format(d=again[0]))
        return got

    def closures(self, districts, routes, fetch=None):
        """Caltrans lane closures of these districts: {"3": closures.parse() result, or None without an answer or a copy}."""
        got = self._districts(LCS_URL, districts, fetch or (lambda url: _get(url, lambda b: closures.parse(b.decode("utf-8-sig"), routes))))
        for d in sorted(districts):
            self._settle(lcs_name(d), got.get(d))
        return {str(d): self.mem[lcs_name(d)] for d in districts}

    def highways(self, hwys, tz, fetch=None):
        """Caltrans's highway conditions text for these highways ('I 80', 'US 50'): ca_roads.parse() result, our copy, or None."""
        got, _ = (fetch or (lambda url: _get(url, lambda b: ca_roads.parse(b, tz))))(ca_roads.URL.format(nums=ca_roads.nums(hwys)))
        self._settle(HW_NAME, got)
        return self.mem[HW_NAME]

    def caltrans(self, districts, fetch=None):
        """Chain-control rows of these districts: {district: rows} ([] when there is neither an answer nor a copy)."""
        got, out = self._districts(CC_URL, districts, fetch or _get), {}
        for d in sorted(districts):
            name = cc_name(d)
            self._settle(name, got.get(d))
            out[d] = (self.mem[name] or {}).get("data") or []
        return out

    def signs(self, districts, fetch=None):
        """Caltrans's roadside signs that name a cause for stopped traffic (signs.py), asked for only while it holds traffic there."""
        got = self._districts(signs.URL, districts, fetch or (lambda url: _get(url, lambda b: signs.parse(json.loads(b), self.fetched))))
        return [s for d in sorted(got) for s in got[d] or []]

    def ca_cameras(self, fetch=None):
        """Every Caltrans camera in service (ca_cams.py, Q48): our copy while its oldest district list is younger than
        ca_cams.EVERY, else the 12 district lists again (a district that does not answer keeps our copy up to ca_cams.KEEP_MAX).
        Returns the copy {"d": {district: {"t", "cams"}}, "n"} or None."""
        name = ca_cams.NAME
        old = _json(os.path.join(self.dir, name))
        t = ca_cams.oldest(old)
        last = ca_cams.asked(old)  # one district failing for days must not bring all 12 files again every 15 minutes
        if old and old.get("n") and last and self.fetched - last < ca_cams.EVERY:  # a copy newer than the run's own time counts too
            old = ca_cams.merge({}, old, max(self.fetched, last))  # drops a district list past KEEP_MAX
            if old["n"]:
                self.mem[name], self.state[name] = old, (ca_cams.oldest(old), "copy")
                return old
        got = self._districts(ca_cams.URL, ca_cams.DISTRICTS, fetch or (lambda url: _get(url, ca_cams.read)))
        new = ca_cams.merge(got, old, self.fetched)
        if not new["n"]:
            self.mem[name], self.state[name] = None, (t, "none")
            return None
        self.mem[name], self.state[name] = new, ((self.fetched, "new") if any(got.values()) else (t, "copy"))
        print(f"reports: Caltrans camera lists: {sum(1 for v in got.values() if v)} of {len(ca_cams.DISTRICTS)} districts answered; "
              f"{new['n']} cameras")
        return new

    def oh_cameras(self, fetch=None):
        """Every ODOT (Ohio) camera (oh_cams.py, Q48 step 2): our copy while ODOT answered with a list less than oh_cams.EVERY
        ago, else one keyed OHGO call (OHGO_KEY in the Authorization header only; without a key, our copy only). A failed call
        keeps our copy up to oh_cams.KEEP_MAX. Returns the copy {"t", "cams", "n"} or None."""
        name = oh_cams.NAME
        old = _json(os.path.join(self.dir, name))
        last = oh_cams.asked(old)
        key = os.environ.get("OHGO_KEY", "").strip()
        if old and old.get("cams") and ((last and self.fetched - last < oh_cams.EVERY) or (not key and not fetch)):
            old = oh_cams.merge(None, old, max(self.fetched, last or self.fetched))
            if old["n"]:
                self.mem[name], self.state[name] = old, (oh_cams.oldest(old), "copy")
                return old
        rows = None
        if fetch:
            rows = fetch(oh_cams.URL)
        elif key:
            rows = _get(oh_cams.URL, oh_cams.read, {"Authorization": "APIKEY " + key})[0]
        tried = bool(fetch or key)
        new = oh_cams.merge(rows, old, self.fetched, tried=tried)
        if not new["n"]:
            self.mem[name], self.state[name] = None, (None, "none")
            return None
        # a failed call still saves our copy with its new 'asked' time (save() writes only "new"), so the next build waits 6 h
        self.mem[name], self.state[name] = new, ((self.fetched, "new") if rows else (oh_cams.oldest(new), "new" if tried else "copy"))
        print(f"reports: ODOT Ohio camera list: {'answered' if rows else 'no answer, our copy'}; {new['n']} cameras")
        return new

    def wa_cameras(self, fetch=None):
        """Every WSDOT camera on its own image server (wa_cams.py, Q48 step 3): our copy while WSDOT answered less than
        wa_cams.EVERY ago, else one call to its public camera layer (no key; 'low volume' use). A failed call keeps our copy
        up to wa_cams.KEEP_MAX and also waits wa_cams.EVERY. Returns the copy {"t", "cams", "n"} or None."""
        name = wa_cams.NAME
        old = _json(os.path.join(self.dir, name))
        last = wa_cams.asked(old)
        if old and old.get("cams") and last and self.fetched - last < wa_cams.EVERY:
            old = wa_cams.merge(None, old, max(self.fetched, last))
            if old["n"]:
                self.mem[name], self.state[name] = old, (wa_cams.oldest(old), "copy")
                return old
        if old and not old.get("cams") and last and self.fetched - last < wa_cams.EVERY:
            self.mem[name], self.state[name] = None, (None, "none")  # a failed first ask also waits 6 h
            return None
        rows = fetch(wa_cams.URL) if fetch else _get(wa_cams.URL, wa_cams.read)[0]
        new = wa_cams.merge(rows, old, self.fetched, tried=True)
        if not new["n"]:
            new = {"cams": [], "n": 0, "asked": self.fetched.isoformat()}
            self.mem[name], self.state[name] = new, (self.fetched, "new")  # saved so the next build waits, never shown
            print("reports: WSDOT camera list: no answer and no copy")
            return None
        self.mem[name], self.state[name] = new, ((self.fetched, "new") if rows else (wa_cams.oldest(new) or self.fetched, "new"))
        print(f"reports: WSDOT camera list: {'answered' if rows else 'no answer, our copy'}; {new['n']} cameras")
        return new

    def ut_cameras(self, fetch=None):
        """Every UDOT (Utah) camera (ut_cams.py, Q48 step 4): our copy while UDOT answered less than ut_cams.EVERY ago, else
        one keyed call to UDOT's camera list (UDOT_KEY: UDOT takes it only in the URL query, so the URL is built here and
        never printed or saved; no redirect is followed; without a key, our copy only). A failed call keeps our copy up to
        ut_cams.KEEP_MAX and also waits ut_cams.EVERY. Returns the copy {"t", "cams", "n"} or None."""
        name = ut_cams.NAME
        old = _json(os.path.join(self.dir, name))
        last = ut_cams.asked(old)
        key = os.environ.get("UDOT_KEY", "").strip()
        if old and old.get("cams") and ((last and self.fetched - last < ut_cams.EVERY) or (not key and not fetch)):
            old = ut_cams.merge(None, old, max(self.fetched, last or self.fetched))
            if old["n"]:
                self.mem[name], self.state[name] = old, (ut_cams.oldest(old), "copy")
                return old
        if old and not old.get("cams") and last and self.fetched - last < ut_cams.EVERY:
            self.mem[name], self.state[name] = None, (None, "none")  # a failed first ask also waits 6 h
            return None
        rows = None
        if fetch:
            rows = fetch("ut_cams")
        elif key:
            # headers make _get refuse redirects (the key is in this URL); nothing here prints the URL
            rows = _get(ut_cams.API.format(key=urllib.request.quote(key, safe="")), ut_cams.read, {"Accept": "application/json"})[0]
        tried = bool(fetch or key)
        if not tried:
            self.mem[name], self.state[name] = None, (None, "none")
            return None
        new = ut_cams.merge(rows, old, self.fetched, tried=True)
        if not new["n"]:
            new = {"cams": [], "n": 0, "asked": self.fetched.isoformat()}
            self.mem[name], self.state[name] = new, (self.fetched, "new")  # saved so the next build waits, never shown
            print("reports: UDOT camera list: no answer and no copy")
            return None
        self.mem[name], self.state[name] = new, ((self.fetched, "new") if rows else (ut_cams.oldest(new) or self.fetched, "new"))
        print(f"reports: UDOT camera list: {'answered' if rows else 'no answer, our copy'}; {new['n']} cameras")
        return new

    def late(self, names):
        """None when every named feed arrived this run, else {"t": time of the oldest copy shown, or of the last answer we had
        (None: unknown), "shown": True when all of them are shown from a copy, "none": [names we have nothing to show for]}."""
        for n in names:
            if n not in self.state:
                self.get(n)
        names = [n for n in names if n not in LOOKUPS or self.state[n][1] == "none"]  # a saved code list is as good as new
        bad = [n for n in names if self.state[n][1] != "new"]
        if not bad:
            return None
        none = [n for n in bad if self.state[n][1] == "none"]
        ts = [self.state[n][0] for n in (none or bad) if self.state[n][0]]
        return {"t": min(ts) if ts else None, "shown": not none, "none": none}

    def save(self):
        """Leave this run's good answers for the next run (called at the end of the build). Copies keep their own time."""
        os.makedirs(self.dir, exist_ok=True)
        for name, (t, how) in self.state.items():
            if how != "new":
                continue
            src, dst = os.path.join(self.run_dir or "", name), os.path.join(self.dir, name)
            if os.path.isfile(src):
                shutil.copy(src, dst + ".tmp")
            else:
                with open(dst + ".tmp", "w") as f:
                    json.dump(self.mem[name], f, separators=(",", ":"))
            os.replace(dst + ".tmp", dst)
            self.index[name] = t.isoformat()
        with open(os.path.join(self.dir, "index.json.tmp"), "w") as f:
            json.dump(self.index, f)
        os.replace(os.path.join(self.dir, "index.json.tmp"), os.path.join(self.dir, "index.json"))
        return sum(1 for _, how in self.state.values() if how == "new")


def cc_name(district):
    return f"cc_d{int(district):02d}.json"


def lcs_name(district):
    return f"lcs_d{int(district):02d}.json"


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, hdrs, newurl):
        return None  # urllib then raises HTTPError: no answer, our copy stays


def _get(url, read=json.loads, headers=None):
    """(the answer read as JSON (or with `read`) or None, did the server answer?). CC_TIMEOUT holds for the whole answer, not per packet.
    headers: extra request headers (a key goes only here, never in the URL)."""
    end, buf = time.monotonic() + CC_TIMEOUT, []
    # with extra headers (a key) never follow a redirect: urllib would send the key on to wherever it points
    opener = urllib.request.build_opener(_NoRedirect) if headers else urllib.request.build_opener()
    try:
        with opener.open(urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json, text/csv", **(headers or {})}),
                         timeout=CC_TIMEOUT) as r:
            while chunk := r.read1(65536):
                buf.append(chunk)
                if time.monotonic() > end:
                    return None, False
        return read(b"".join(buf)), True
    except (urllib.error.HTTPError, ValueError, KeyError, csv.Error):
        return None, True
    except Exception:  # noqa: BLE001 (timeouts, resets, DNS)
        return None, False
