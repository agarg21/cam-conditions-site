#!/usr/bin/env python3
"""National Weather Service data (api.weather.gov) for the points our pages show: alerts, gridpoint forecast, text periods.

Why: until 2026-12-16 the storm check (read_cams.py) and the page build asked NWS the same questions one after the other,
once each, with no second try. When NWS was slow at 22:06-22:10Z, 27 of 59 pass pages lost their forecast and their alerts
(Government Camp among them, in a snowstorm) and the home page counted the passes it had no answer for as having no alert.

Now both use refresh() + bundle():
  - a part already fetched this run is not asked for again; forecasts (NWS re-issues them every hour or more) are asked for
    every second run, alerts every run; a point's grid address is kept for days;
  - what failed is asked for again, inside a time budget;
  - what still failed comes from the copy the last runs left in keep/nws/ (Actions cache, public data only), at most
    MAX_AGE old, and bundle() says so ("old") so the page can.

Road pages cross many NWS zones: refresh_area() + along() give the alerts at each camera and pass along a road from one
question per run (2026-12-17: the I-90 Washington page had no word of a Winter Storm Warning at Snoqualmie Pass).
statewide() reads the same answer for a whole state, with NWS's own names for the parts of it an alert covers (state hubs).
"""
import concurrent.futures as cf
import json
import os
import re
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIR = os.path.join(ROOT, "keep", "nws")
API = "https://api.weather.gov"
UA = "ConditionsNow/0.1 (+https://conditionsnow.com; hello@conditionsnow.com)"
# A part younger than this is good enough: alerts = fetched earlier in this same run, forecasts = this run or the last one
REUSE = {"alerts": timedelta(minutes=10), "grid": timedelta(minutes=25), "periods": timedelta(minutes=25)}
# An older copy than this is never shown (outlook() also drops gridpoint data NWS itself updated over 18 h ago)
MAX_AGE = {"alerts": timedelta(hours=3), "grid": timedelta(hours=12), "periods": timedelta(hours=12)}
POINT_AGE = timedelta(days=3)  # which forecast grid a point belongs to almost never changes
LAYERS = ("snowfallAmount", "temperature", "snowLevel", "probabilityOfPrecipitation", "iceAccumulation")
PERIOD = ("name", "startTime", "endTime", "isDaytime", "temperature", "temperatureUnit", "shortForecast", "detailedForecast")
ALERT = ("event", "status", "messageType", "severity", "onset", "ends", "expires")
TRIES, PAUSE, TIMEOUT, WORKERS = 3, 5, 10, 6
WHAT_MAX = 420  # characters; the longest "WHAT" of a land alert on 2026-12-17 had 329
GIVE_UP = 12  # failures in a row that end a round of questions: NWS is down or tired, asking on would not help it or us
FAILED = set()  # (key, part) asked for in this process and not received
AREA = "area"  # the saved copy of every alert in the states our road pages cross (area_alerts)
ZONES_ASK, ZONES_MAX = timedelta(days=2), timedelta(days=30)  # NWS redraws its zones a few times a year


def key(lat, lon):
    return f"{lat:.4f},{lon:.4f}"


def _path(k):
    return os.path.join(DIR, k.replace(",", "_") + ".json")


def _load(k):
    try:
        with open(_path(k)) as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _save(k, d):
    os.makedirs(DIR, exist_ok=True)
    tmp = _path(k) + ".tmp"
    with open(tmp, "w") as f:
        json.dump(d, f)
    os.replace(tmp, _path(k))


def _age(d, part, now):
    """Age of a saved part, or None when there is none (or its time makes no sense)."""
    try:
        a = now - datetime.fromisoformat(d[part]["t"])
        # `now` can be the run's start (read_cams.py), minutes before we fetched this: that is new, not wrong
        return max(a, timedelta(0)) if a >= timedelta(hours=-1) else None
    except (KeyError, TypeError, ValueError):
        return None


def _get(url, timeout):
    """JSON from NWS; `timeout` seconds for the whole answer, not per packet."""
    end = time.monotonic() + timeout
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/geo+json"})
    buf = []
    with urllib.request.urlopen(req, timeout=timeout) as r:
        while chunk := r.read1(65536):
            buf.append(chunk)
            if time.monotonic() > end:
                raise TimeoutError("slow answer")
    return json.loads(b"".join(buf))


FOR_THE = re.compile(r"(?:^|(?<=[.!] ))For the (?:first |second |third |initial |current )?([A-Z][A-Za-z ]*? (?:Warning|Watch|Advisory|Statement|Risk))\b", re.I)


def own_part(w, event):
    """One NWS text often covers two alerts: "For the Winter Weather Advisory, snow. ... For the Winter Storm Warning, heavy
    snow expected. ...". Only the sentences for `event`, word for word (plus what stands before the first "For the");
    the whole text when it is not split this way or does not name the event. Until 2026-12-19 Rogers Pass quoted the
    warning's 7 to 13 inches under the advisory that ended that morning, and nothing under the warning."""
    ms = list(FOR_THE.finditer(w))
    ends = [m.start() for m in ms[1:]] + [len(w)]
    mine = [i for i, m in enumerate(ms) if m[1].lower() == (event or "").lower()]
    if not mine or len(mine) == len(ms):
        return w
    out, last = w[:ms[0].start()].strip(), -1
    for i in mine:
        out += (" " if i == last + 1 else " \u2026 ") * bool(out) + w[ms[i].start():ends[i]].strip()
        last = i
    return out


def paragraph(text, name):
    """An alert's "* WHAT..." or "* WHERE..." paragraph on one line, or ""."""
    m = re.search(rf"^\*\s*{name}\s*\.\.\.(.*?)(?=\n\s*\n|\n\s*\*|\Z)", text or "", re.S | re.M)
    return " ".join(m[1].split()) if m else ""


FEET = (r"(?:(?P<side>above|below) (?P<n>\d[\d,]*)|between (?:the )?valleys? floors? and (?P<top>\d[\d,]*)|between (?P<a>\d[\d,]*) and (?P<b>\d[\d,]*)) "
        r"(?:feet|ft)(?: in [A-Za-z ]*\bcount(?:y|ies))?")
WHERE_MAX = 300


def height(p):
    """The heights an alert is for, [lowest or None, highest or None] in feet, or None when NWS names none. From NWS's own
    headline ("WINTER STORM WARNING REMAINS IN EFFECT UNTIL 4 AM PST TUESDAY ABOVE 2000 FEET IN JOSEPHINE COUNTY"), else from
    "For the Winter Weather Advisory below 4000 feet, ...". A height for one part of the area only ("ABOVE 2200 FEET IN THE
    CASCADE FOOTHILLS", an alert that also covers Siskiyou Summit) is not the alert's height."""
    event = re.escape(p.get("event") or "")
    if not event:
        return None
    parts = re.split(r"\s*\.{3}\s*", " ".join(((p.get("parameters") or {}).get("NWSheadline") or [""])[0].split()))
    ms = [m for x in parts if re.match(event + r"\b", x, re.I) and (m := re.search(r"\b" + FEET + r"$", x, re.I))]
    if not ms:
        w = own_part(paragraph(p.get("description"), "WHAT"), p.get("event"))
        ms = [m] if (m := re.match(r"For the (?:[a-z]+ )?" + event + " " + FEET + r", ", w, re.I)) else []
    num = lambda x: int(x.replace(",", ""))
    found = {(num(m["n"]), None) if (m["side"] or "").lower() == "above" else (None, num(m["n"] or m["top"])) if m["n"] or m["top"]
             else (num(m["a"]), num(m["b"])) for m in ms}
    return list(found.pop()) if len(found) == 1 else None  # two heights for one alert: no guess


def where(text, event):
    """The part of an alert's "* WHERE..." paragraph that is about `event`, word for word, or "" when it is over WHERE_MAX or
    names no height itself ("Interior Del Norte.")."""
    w = own_part(paragraph(text, "WHERE"), event)
    is_on = re.compile(r"(?:^|(?<=[.] ))An? ([A-Z][A-Za-z ]*?) is in effect\b")
    ms = list(is_on.finditer(w))
    if len(ms) > 1:  # "A Winter Storm Warning is in effect above 4000 feet ... A Winter Weather Advisory is in effect for ..."
        mine = [i for i, m in enumerate(ms) if m[1].lower() == event.lower()]
        if len(mine) != 1:
            return ""
        i = mine[0]
        w = w[ms[i].start():ms[i + 1].start() if i + 1 < len(ms) else len(w)].strip()
    return w if len(w) <= WHERE_MAX and w.endswith(".") and re.search(r"\d (?:feet|ft)\b", w) else ""


def what(text, event=""):
    """The "* WHAT..." paragraph of an NWS alert word for word (amounts, wind speeds), or "" when it has none (special
    weather statements); of a text shared by two alerts only the part for `event`. Whole sentences only: an unusually long
    one ends at the last full sentence within WHAT_MAX."""
    w = own_part(paragraph(text, "WHAT"), event)
    w = re.sub(r"\b(\d{1,2}), (\d{3})(?= (?:feet|ft)\b)", r"\1,\2", w)  # NWS's own line break or space: "above 3, 500 feet" (Seattle, Eureka)
    w = re.sub(r"(?<=[A-Za-z]{2}\.)(?=[A-Z][a-z])", " ", w)  # "to Sunday 6 PM PST.Very dangerous avalanche conditions" (Spokane, 2026-12-20)
    if len(w) > WHAT_MAX:
        w = w[:w.rfind(". ", 0, WHAT_MAX) + 1]  # no sentence ends in time: nothing
    return w


HEADING = re.compile(r"[^.\n]{0,60}\.\.\.")  # "HAZARD...Wind gusts up to 40 mph", "Check road conditions..."
SENTENCE_END = re.compile(r"(?<=[a-z0-9)%]{2})[.!](?=\s|$)")  # not the dot of "St. Regis" or "U.S. 12"


def opening(text):
    """The first sentences of an NWS statement or outlook word for word, up to WHAT_MAX, or "". They have no "* WHAT"
    paragraph: until 2026-12-19 our pages named a "Special Weather Statement" without its freezing rain (I-29)."""
    out = []
    for x in re.split(r"\n\s*\n", text or ""):
        x = re.sub(r"^\.\.\.[^\n]*?(\n[^\n]*?)?\.\.\.\s*", "", x.strip())  # a headline between dots
        if x.startswith("This includes"):
            continue  # the highways a storm crosses: storm_says() puts them last
        prose = (re.match(r"[A-Z]", x) and SENTENCE_END.search(x[-3:]) and not HEADING.match(x)
                 and not re.search(r"www\.|https?:|&&|\$\$", x))
        if prose:
            out.append(" ".join(x.split()))
        elif out:
            break  # what follows a heading or a list would read as if it came right after
    w = " ".join(out)
    if len(w) > WHAT_MAX:
        w = w[:max([m.end() for m in SENTENCE_END.finditer(w, 0, WHAT_MAX)], default=0)]
    return w


STORM_MAX = 520  # characters: a snow squall warning's hazard, impact and highways together had up to 420 in 11 of December 2026
LABELLED = r"^%sS?\s*\.\.\.\s*(.*?)(?=\n\s*\n|\n[A-Z ]{4,}\.\.\.|\Z)"  # "HAZARD...Flash freeze on roads", "IMPACT...Travel will become"


def storm_says(text, first=""):
    """What a warning or statement for one passing storm says, word for word, "\u2026" where something is left out: `first`, its
    HAZARD and IMPACT, a later line on how far one can see, and the highways it crosses with their mile markers. A part that
    does not fit in STORM_MAX is left out whole. These texts have no "* WHAT": on 2026-12-21 our first Snow Squall Warning
    (I-90 in Montana) stood on two pages without a word on the flash freeze or that it held for mile markers 141 to 201."""
    text = text or ""
    parts = [first] + [" ".join(m[1].split()) for x in ("HAZARD", "IMPACT") if (m := re.search(LABELLED % x, text, re.S | re.M))]
    paras = [" ".join(x.split()) for x in re.split(r"\n\s*\n", text)]
    parts += [x for x in paras if re.match(r"Visibilit", x) and x.endswith(".")]
    parts += [x for x in paras if x.startswith("This includes") and x.endswith(".")]
    out = ""
    for x in parts:
        if x and x not in out and len(out) + 3 + len(x) <= STORM_MAX:
            out += " \u2026 " * bool(out) + x
    return out


# "In effect from Sun 05:08 MST to Mon 06:00 MST" (avalanche centers' template); "until 6 AM MST Monday"
_TO = r"\b(?:to|until)\s+"
_ZONE = r"(?P<z>[PMC][SD]T)\b"
STATED_END = (re.compile(_TO + r"(?P<d>Mon|Tue|Wed|Thu|Fri|Sat|Sun)[a-z]*,?\s+(?P<h>\d{1,2}):(?P<m>\d\d)\s+" + _ZONE),
              re.compile(_TO + r"(?P<h>\d{1,2})(?::(?P<m>\d\d))?\s+(?P<ap>[AP]M)\s+" + _ZONE + r"\s+(?P<d>Mon|Tue|Wed|Thu|Fri|Sat|Sun)"))
OFFSET = {"PST": -8, "PDT": -7, "MST": -7, "MDT": -6, "CST": -6, "CDT": -5}


def stated_end(p):
    """The end an alert's own "* WHEN..." paragraph gives, as ISO time, when NWS left its `ends` field empty; or None.

    Avalanche warnings are passed on for an avalanche center and never fill the field: on 2026-12-20 the Bozeman Pass page said
    "Avalanche Warning, no end time given" over "In effect from Sun 05:08 MST to Mon 06:00 MST"."""
    m = re.search(r"^\*\s*WHEN\s*\.\.\.(.*?)(?=\n\s*\n|\n\s*\*|\Z)", p.get("description") or "", re.S | re.M)
    w = " ".join(m[1].split()) if m else ""
    if not w or re.search(r"further notice", w, re.I) or not (p.get("event") or "").endswith(("Warning", "Watch", "Advisory")):
        return None  # statements and outlooks have their own rules (build_site.alert_span)
    ms = [x for r in STATED_END for x in r.finditer(w)]
    if len(ms) != 1:
        return None  # none we can read, or more than one: no guess
    g = {"ap": None, **ms[0].groupdict()}
    h, mi = int(g["h"]), int(g["m"] or 0)
    if g["ap"]:
        if not 1 <= h <= 12:
            return None
        h = h % 12 + 12 * (g["ap"] == "PM")
    add, h = (1, 0) if h == 24 else (0, h)  # "Mon 24:00"
    if h > 23 or mi > 59:
        return None
    tz = timezone(timedelta(hours=OFFSET[g["z"]]))
    try:
        start = datetime.fromisoformat(p.get("onset") or p.get("sent")).astimezone(tz)
    except (TypeError, ValueError):
        return None
    for i in range(7):
        t = (start + timedelta(days=i)).replace(hour=h, minute=mi, second=0, microsecond=0)
        if t.strftime("%a") == g["d"] and (t := t + timedelta(days=add)) > start:
            return t.isoformat()
    return None


def unquoted(text):
    """Mail codes some offices leave in a passed-on text: "underneath=E2=80=A6 slopes" (Missoula, 2026-12-20) -> "underneath\u2026 slopes"."""
    def one(m):
        try:
            return bytes.fromhex(m[0].replace("=", "")).decode()
        except UnicodeDecodeError:
            return m[0]
    return re.sub(r"(?:=[89A-F][0-9A-F]){2,4}", one, text)


def trimmed(p):
    """An alert's properties as our pages use them: ALERT, "what" NWS says, "ends" also when only the text gives it,
    "height" when it holds above or below a height only, "open_end" when NWS writes "until further notice", "backcountry" for an avalanche warning meant for people off the road."""
    text = unquoted(p.get("description") or "")
    p = {**p, "description": text}
    return {**{x: p.get(x) for x in ALERT}, "ends": p.get("ends") or stated_end(p), "what": said(p),
            "height": height(p),
            "open_end": not p.get("ends") and bool(re.search(r"until\s+further\s+notice", text, re.I)),
            "backcountry": (p.get("event") or "").startswith("Avalanche") and bool(re.search(r"\bbackcountry\b", text, re.I))}


def said(p):
    """What an alert says, in NWS's own words: its "WHAT" paragraph; without one, a statement's or outlook's opening
    sentences and what a storm warning or statement says of its hazard and highways (storm_says()). With a height in it also
    where it holds: "areas above 2000 feet in Josephine County, including ... the Interstate 5 passes north of Grants Pass"
    puts Sexton Summit (1,960 ft) in the warning, and Grants Pass itself not (2026-12-21)."""
    text, event = p.get("description"), p.get("event") or ""
    if w := what(text, event):
        at = where(text, event) if height(p) else ""
        return f"{w} \u2026 {at}" if at else w
    if event.endswith("Outlook"):
        return opening(text)
    return storm_says(text, opening(text)) if event.endswith("Statement") else storm_says(text) if event.endswith("Warning") else ""


def hourly(p):
    """NWS's 'weather' layer, what falls or hangs in the air hour by hour: [[validTime, [[weather, coverage, intensity], ...]], ...]."""
    out = []
    for v in (p.get("weather") or {}).get("values") or []:
        w = [[x["weather"], x.get("coverage"), x.get("intensity")] for x in v.get("value") or [] if x.get("weather")]
        if w:
            out.append([v["validTime"], w])
    return out


def issued(x, now):
    """When NWS made the forecast in a saved part ("u"), or None: none saved, or a time still to come."""
    try:
        u = datetime.fromisoformat((x or {})["u"])
        return u if u <= now + timedelta(minutes=10) else None
    except (KeyError, TypeError, ValueError):
        return None


def newer(old, new, now):
    """Which of two answers for one part to keep: the new one, but never an older forecast than we have. NWS's servers do not
    all hold the same one: on 2026-12-20 Snoqualmie Pass got, second by second, the forecast of 6:12 AM and that of 10:26 PM the
    evening before, and our pages went back and forth with it in a snowstorm. The time asked ("t") is the new one's."""
    a, b = issued(old, now), issued(new, now)
    return {**old, "t": new["t"]} if a and b and b < a else new


def behind(d, now):
    """Are the saved numbers (grid) from an earlier forecast than the saved words (periods)? NWS makes both at one time, so then
    one of its servers gave us an old copy (Snoqualmie Pass, 2026-12-20: 6 of 8 answers were 8 hours behind the words)."""
    a, b = issued(d.get("grid"), now), issued(d.get("periods"), now)
    return bool(a and b and b - a > timedelta(minutes=30))


def _fetch(k, part, d, timeout):
    """One part of one point, trimmed to what our pages use, as {"v": it, "u": when NWS made it (forecasts)}. Raises on anything unusable."""
    if part == "alerts":
        fs = _get(f"{API}/alerts/active?point={k}", timeout)["features"]
        return {"v": [{"properties": trimmed(f["properties"])} for f in fs]}
    if part == "point":
        p = _get(f"{API}/points/{k}", timeout)["properties"]
        return {"v": {"grid": p["forecastGridData"], "periods": p["forecast"]}}
    p = _get(d["point"]["v"][part], timeout)["properties"]
    if part == "periods":
        if not p["periods"]:
            raise ValueError("no periods")
        return {"v": [{x: q.get(x) for x in PERIOD} for q in p["periods"][:14]], "u": p.get("updateTime")}
    return {"u": p["updateTime"], "v": {"updateTime": p["updateTime"], "elev_m": (p.get("elevation") or {}).get("value"), "weather": hourly(p), **{x: {"values": (p.get(x) or {}).get("values", [])} for x in LAYERS}}}


def refresh(points, parts=("alerts", "grid", "periods"), budget=75):
    """Bring the saved copy of every (lat, lon) up to date, alerts first. Never raises; stops asking after `budget` seconds.
    Returns {(key, part): error name} for what NWS did not give us."""
    t_end = time.monotonic() + budget
    keys = list(dict.fromkeys(key(*p) for p in points))
    data = {k: _load(k) for k in keys}
    now = datetime.now(timezone.utc)
    stages = [[p for p in parts if p == "alerts"], ["point"], [p for p in parts if p != "alerts"]]
    err, asked, older, streak = {}, 0, 0, [0]

    def due(k, part):
        a = _age(data[k], part, now)
        if part == "point":
            return any(due(k, p) for p in stages[2]) and (a is None or a > POINT_AGE)
        return a is None or a > REUSE[part]

    def one(job):
        k, part = job
        left = t_end - time.monotonic()
        if left < 1:
            return job, None, "NoTimeLeft"
        if streak[0] >= GIVE_UP:
            return job, None, "NotAsked"
        if part in ("grid", "periods") and not data[k].get("point"):
            return job, None, "NoPoint"
        try:
            v = _fetch(k, part, data[k], min(TIMEOUT, left))
            streak[0] = 0
            return job, v, None
        except urllib.error.HTTPError as ex:
            if ex.code == 404 and part in ("grid", "periods"):
                return job, None, "GridMoved"
            why = f"HTTP{ex.code}"
        except Exception as ex:  # noqa: BLE001 (timeouts, resets, half answers: all the same to us)
            why = type(ex).__name__
        streak[0] += 1
        return job, None, why
    with cf.ThreadPoolExecutor(WORKERS) as ex:
        for n in range(TRIES):
            for stage in stages:
                jobs = [(k, p) for p in stage for k in keys if due(k, p)]
                streak[0] = 0
                for (k, part), v, why in ex.map(one, jobs):
                    asked += why not in ("NoTimeLeft", "NoPoint", "NotAsked")
                    if why:
                        err[k, part] = why
                        if why == "GridMoved":
                            data[k].pop("point", None)
                    else:
                        err.pop((k, part), None)
                        got = {"t": datetime.now(timezone.utc).isoformat(), **v}
                        data[k][part] = newer(data[k].get(part), got, now)
                        older += data[k][part]["v"] is not v["v"]
            if not err or t_end - time.monotonic() < PAUSE + 1:
                break
            if n + 1 < TRIES:
                time.sleep(PAUSE)
        for _ in range(TRIES if "grid" in parts else 0):  # another server may have the numbers that go with the words
            jobs = [(k, "grid") for k in keys if behind(data[k], now)]
            if not jobs or t_end - time.monotonic() < PAUSE:
                break
            for (k, part), v, why in ex.map(one, jobs):
                asked += why not in ("NoTimeLeft", "NoPoint", "NotAsked")
                if v:
                    data[k][part] = newer(data[k].get(part), {"t": datetime.now(timezone.utc).isoformat(), **v}, now)
    for k in keys:
        _save(k, data[k])
    for k in keys:
        for p in parts:
            (FAILED.add if (k, p) in err else FAILED.discard)((k, p))
    bad = {}
    for (_, part), why in err.items():
        bad[f"{part} {why}"] = bad.get(f"{part} {why}", 0) + 1
    none = sum(1 for k in keys if _age(data[k], parts[0], now) is None)
    print(f"NWS: {len(keys)} points, {asked} requests in {budget - (t_end - time.monotonic()):.0f} s, "
          f"not received: {bad or 'none'}; older than ours, not used: {older}; numbers behind the words: {sum(behind(data[k], now) for k in keys)}; points without any copy of {parts[0]}: {none}")
    return err


def _zones(k, timeout):
    """The NWS zones a point is in (forecast, county, fire weather): what its alerts are issued for."""
    p = _get(f"{API}/points/{k}", timeout)["properties"]
    z = [p[x] for x in ("forecastZone", "county", "fireWeatherZone") if p.get(x)]
    if not z:
        raise ValueError("no zones")
    return z


def _inside(geom, lat, lon):
    """Is the point in an alert's own outline (NWS draws one for storm-sized warnings; the rest cover whole zones)?"""
    polys = geom["coordinates"] if geom["type"] == "MultiPolygon" else [geom["coordinates"]] if geom["type"] == "Polygon" else []
    for rings in polys:
        hit, ring = False, rings[0]
        for (x1, y1, *_), (x2, y2, *_) in zip(ring, ring[1:]):
            if (y1 > lat) != (y2 > lat) and lon < (x2 - x1) * (lat - y1) / (y2 - y1) + x1:
                hit = not hit
        if hit:
            return True
    return False


def _names(state, timeout):
    """{zone id: [type, name]} for every NWS land zone in a state: "public" (forecast zones), "county" and "fire"."""
    out = {}
    for f in _get(f"{API}/zones?area={state}", timeout)["features"]:
        p = f["properties"]
        if p.get("name") and p.get("type") in ("public", "county", "fire"):
            out[f["id"].split("/zones/")[1]] = [p["type"], p["name"]]
    if not any(t == "public" for t, _ in out.values()):
        raise ValueError("no forecast zones")
    return out


def refresh_area(points, hubs=(), budget=40):
    """Alerts for the road pages' (lat, lon) points: one question for every alert in the states they cross (and the states in
    `hubs`), matched to each point by zone, instead of one question per point and run. A point's zones and a hub state's zone
    names are kept for days. Never raises."""
    t_end, now, asked = time.monotonic() + budget, datetime.now(timezone.utc), 0
    keys = list(dict.fromkeys(key(*p) for p in points))
    named = {f"names-{st}": st for st in hubs}
    data = {k: _load(k) for k in [*keys, *named]}
    FAILED.discard((AREA, "alerts"))

    def ask(k):
        left = t_end - 12 - time.monotonic()  # the alerts themselves come last and need their share of the time
        if left < 1:
            return k, None
        try:
            return k, _names(named[k], min(TIMEOUT, left)) if k in named else _zones(k, min(TIMEOUT, left))
        except Exception:  # noqa: BLE001 (asked for again next run; said on the page when there is no copy)
            return k, None
    with cf.ThreadPoolExecutor(WORKERS) as ex:
        for _ in range(2):
            due = [k for k in data if (a := _age(data[k], "zones", now)) is None or a > ZONES_ASK]
            for k, z in ex.map(ask, due):
                asked += 1
                if z:
                    data[k]["zones"] = {"t": datetime.now(timezone.utc).isoformat(), "v": z}
                    _save(k, data[k])
    states = sorted({z.rsplit("/", 1)[1][:2] for k in keys for z in (data[k].get("zones") or {}).get("v", [])} | set(hubs))
    n = None
    for i in range(TRIES if states else 0):
        left = t_end - time.monotonic()
        if left < 1:
            break
        try:
            asked += 1
            fs = _get(f"{API}/alerts/active?area={','.join(states)}", min(2 * TIMEOUT, left))["features"]
            v = [{"properties": trimmed(f["properties"]),
                  "zones": f["properties"].get("affectedZones") or [], "geometry": f.get("geometry")} for f in fs]
            _save(AREA, {"alerts": {"t": datetime.now(timezone.utc).isoformat(), "v": v, "states": states}})
            n = len(v)
            break
        except Exception as ex:  # noqa: BLE001
            print(f"NWS road alerts, try {i + 1}: {type(ex).__name__}")
            time.sleep(min(PAUSE, max(0, t_end - time.monotonic() - 1)))
    if n is None:
        FAILED.add((AREA, "alerts"))
    print(f"NWS roads: {len(keys)} points, {asked} requests in {budget - (t_end - time.monotonic()):.0f} s, "
          f"{'alerts not received' if n is None else f'{n} alerts in ' + ' '.join(states)}; "
          f"points without zones: {sum(1 for k in keys if not data[k].get('zones'))}; "
          f"states without zone names: {' '.join(st for k, st in named.items() if not data[k].get('zones')) or 'none'}")


def _match(alerts, points, now):
    """([(alert, [names of the points it covers])], how many points have zones to check by) for [(name, lat, lon)]."""
    zones, out = {}, []
    for name, lat, lon in points:
        z = _load(key(lat, lon))
        za = _age(z, "zones", now)
        if za is not None and za <= ZONES_MAX:
            zones[name, lat, lon] = set(z["zones"]["v"])
    for f in alerts:
        if _over(f["properties"].get("ends") or f["properties"].get("expires"), now):
            continue
        at = [p[0] for p, z in zones.items()
              if (_inside(f["geometry"], p[1], p[2]) if f.get("geometry") else z & set(f["zones"]))]
        if at:
            out.append((f, at))
    return out, len(zones)


def along(points, now=None):
    """Alerts at a road's [(name, lat, lon)] from the last refresh_area(): {"alerts": [(alert, [names it covers])] or None,
    "old": time of our copy when NWS did not answer this run, "n": points we could check, "of": all of them}."""
    now = now or datetime.now(timezone.utc)
    d = _load(AREA)
    a = _age(d, "alerts", now)
    found, n = _match((d.get("alerts") or {}).get("v") or [], points, now)
    out = {"alerts": None, "old": None, "n": n, "of": len(points)}
    if a is None or a > MAX_AGE["alerts"] or not n:
        return out
    out["alerts"] = found
    if (AREA, "alerts") in FAILED:
        out["old"] = datetime.fromisoformat(d["alerts"]["t"])
    return out


def statewide(state, points=(), now=None):
    """Every alert in a state from the last refresh_area(): {"alerts": [(alert, [[zone type, NWS's name], ...], [names of the
    points it covers])] or None, "old": as in along(), "zones": how many forecast zones the state has (None: names not
    loaded), "counties": are those zones its counties?, "county_names": set}."""
    now = now or datetime.now(timezone.utc)
    d, z = _load(AREA), _load(f"names-{state}")
    a, za = _age(d, "alerts", now), _age(z, "zones", now)
    names = z["zones"]["v"] if za is not None and za <= ZONES_MAX else {}
    public, county = ([n for t, n in names.values() if t == x] for x in ("public", "county"))
    out = {"alerts": None, "old": None, "zones": len(public) or None, "counties": bool(public) and set(public) == set(county),
           "county_names": set(county)}
    if a is None or a > MAX_AGE["alerts"] or state not in d["alerts"].get("states", ()):
        return out
    out["alerts"] = []
    at = {id(f): x for f, x in _match(d["alerts"]["v"], points, now)[0]}
    for f in d["alerts"]["v"]:
        ids = [x.split("/zones/")[1] for x in f["zones"] if x.rsplit("/", 1)[1][:2] == state]
        if ids and not _over(f["properties"].get("ends") or f["properties"].get("expires"), now):
            out["alerts"].append((f, [names[x] for x in ids if x in names], at.get(id(f), [])))
    if (AREA, "alerts") in FAILED:
        out["old"] = datetime.fromisoformat(d["alerts"]["t"])
    return out


def bundle(lat, lon, now=None):
    """{"periods": [...], "grid": {...} or None, "alerts": [...] or None, "old": {part: time of our copy}, "elev_ft": the
    height NWS forecasts for here or None}. A part missing or over MAX_AGE comes back empty; "old" names the parts NWS did
    not give us this run, so shown from an earlier one. The height is the grid square's (about 1.5 miles wide), up to 925 ft
    from the pass's own (Echo Summit); it never changes, so it is used from a grid copy of any age."""
    now = now or datetime.now(timezone.utc)
    k = key(lat, lon)
    d, out = _load(k), {"periods": [], "grid": None, "alerts": None, "old": {}, "elev_ft": None}
    try:
        out["elev_ft"] = round(float(d["grid"]["v"]["elev_m"]) * 3.28084)
    except (KeyError, TypeError, ValueError):
        pass  # no grid copy yet, or one saved before 2026-12-17
    for part in ("periods", "grid", "alerts"):
        a = _age(d, part, now)
        if a is None or a > MAX_AGE[part]:
            continue
        v = d[part]["v"]
        if part == "periods":
            v = [x for x in v if not _over(x.get("endTime"), now)]
        elif part == "alerts":
            v = [f for f in v if not _over(f["properties"].get("ends") or f["properties"].get("expires"), now)]
        out[part] = v
        if (k, part) in FAILED:
            out["old"][part] = datetime.fromisoformat(d[part]["t"])
    return out


def _over(t, now):
    try:
        return datetime.fromisoformat(t) <= now
    except (TypeError, ValueError):
        return False


def prune(days=3):
    """Forget points no page has used for a while (called by keep.py save)."""
    n = 0
    for name in os.listdir(DIR) if os.path.isdir(DIR) else []:
        path = os.path.join(DIR, name)
        d = _load(name[:-5].replace("_", ",")) if name.endswith(".json") else {}
        ts = [x["t"] for x in d.values() if isinstance(x, dict) and x.get("t")]
        keep = ZONES_MAX if d.get("zones") else timedelta(days=days)  # road points: their zones are asked for every ZONES_ASK
        if not ts or datetime.fromisoformat(max(ts)) < datetime.now(timezone.utc) - keep:
            os.remove(path)
        else:
            n += 1
    return n
