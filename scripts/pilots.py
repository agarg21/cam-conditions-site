#!/usr/bin/env python3
"""Pilot sections (Q53, OWNER D71): /views/ (park webcams + Yosemite Firefall), /blooms/ (desert wildflowers), /flower-farms/.

build_site.py calls write(module, fetched) inside try/except: a pilot failing must never stop the deploy, and one page failing
never stops the others. Facts live in config/pilots.json with the date they were read. Fetched here, never through collect.py,
and never archived to Hugging Face:
  - National Park Service webcam images (public domain, credited), asked with If-Modified-Since, our copy at most SHOW_MAX old;
  - NWS forecast, alerts and cloud cover (nws.py, and the grid's skyCover);
  - iNaturalist: how many sightings per day of a place's showy flowers (counts only, never a photo or a name). Ask iNaturalist
    before any ads go on /blooms/;
  - ACIS (NOAA Regional Climate Centers): rain since October 1;
  - Sentinel-2 picture of the Poppy Reserve, once a day (`pilots.py sat`, own step in collect.yml: it needs rasterio).
No model reads these images and no page says a mountain is visible: the photo answers that, we only say what NWS forecasts.
Everything fetched is kept in keep/pilots/ (Actions cache, public data only), so a silent source leaves the last good answer
with its own time, or nothing after its MAX age.
"""
import concurrent.futures as cf
import email.utils
import io
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta, timezone
from html import escape as e
from zoneinfo import ZoneInfo

import bakeoff
import nws

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIR = os.path.join(ROOT, "keep", "pilots")
UA = "ConditionsNow/0.1 (+https://conditionsnow.com; hello@conditionsnow.com)"
SHOW_MAX = timedelta(hours=6)     # an older camera photo is not shown, only its date
FRAME_GAP, FRAMES, FRAME_AGE = timedelta(minutes=90), 6, timedelta(hours=24)  # "Earlier" strip of each lead camera
SKY_REUSE, SKY_MAX = timedelta(minutes=50), timedelta(hours=12)
SLOW_REUSE, SLOW_MAX = timedelta(hours=6), timedelta(days=3)  # iNaturalist and rain
SAT_REUSE, SAT_MAX = timedelta(hours=20), timedelta(days=45)
IMG_BUDGET = 45                   # seconds for all camera images in one run
SECTIONS = (("views", "/views/", "Can you see it now?"), ("blooms", "/blooms/", "Is it blooming?"),
            ("farms", "/flower-farms/", "Flower farms"))
MONTHS = ("Dec", "Jan", "Feb", "Mar", "Apr", "May")


# ---------------------------------------------------------------- small helpers

def config():
    with open(os.path.join(ROOT, "config", "pilots.json")) as f:
        return json.load(f)


def load(name, default=None):
    try:
        with open(os.path.join(DIR, name)) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {} if default is None else default


def save(name, d):
    os.makedirs(DIR, exist_ok=True)
    tmp = os.path.join(DIR, name + ".tmp")
    with open(tmp, "w") as f:
        json.dump(d, f)
    os.replace(tmp, os.path.join(DIR, name))


def ask(url, data=None, timeout=20, headers=None):
    req = urllib.request.Request(url, data, {"User-Agent": UA, **(headers or {})})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read(), r.headers


def age(row, now):
    try:
        return max(now - datetime.fromisoformat(row["t"]), timedelta(0))
    except (KeyError, TypeError, ValueError):
        return timedelta.max


def day(d, year=False):
    return d.strftime("%B %-d, %Y" if year else "%B %-d")


def clock(t, tz):
    return t.astimezone(tz).strftime("%-I:%M %p")


def stamp(t, tz, now):
    lt = t.astimezone(tz)
    return ("" if lt.date() == now.astimezone(tz).date() else lt.strftime("%a, %b %-d, ")) + lt.strftime("%-I:%M %p %Z")


def sun(lat, lon, t):
    return bakeoff.sun_elevation(lat, lon, t.astimezone(timezone.utc))


def sun_times(lat, lon, d, tz):
    """(sunrise, sunset) of a local date to the minute, flat horizon."""
    t0 = datetime(d.year, d.month, d.day, tzinfo=tz)
    up = [sun(lat, lon, t0 + timedelta(minutes=m)) > -0.833 for m in range(0, 1440)]
    rise = next((m for m in range(1, 1440) if up[m] and not up[m - 1]), None)
    down = next((m for m in range(1, 1440) if up[m - 1] and not up[m]), None)
    return tuple(t0 + timedelta(minutes=m) if m is not None else None for m in (rise, down))


# ---------------------------------------------------------------- camera images

def one_image(slug, cam, lead, old, deadline):
    """Fetch one camera. Returns its state row: {"lm": photo time, "t": when we last got an answer, "w", "h"}."""
    from PIL import Image
    left = deadline - time.monotonic()
    if left < 2:
        return old
    path = os.path.join(DIR, "img", f"{slug}-{cam['id']}.jpg")
    have = os.path.isfile(path) and old.get("lm")
    head = {"If-Modified-Since": email.utils.format_datetime(datetime.fromisoformat(old["lm"]), usegmt=True)} if have else {}
    now = datetime.now(timezone.utc)
    try:
        body, h = ask(cam["url"], timeout=min(20, left), headers=head)
        lm = email.utils.parsedate_to_datetime(h["Last-Modified"])
    except urllib.error.HTTPError as ex:
        return {**old, "t": now.isoformat()} if ex.code == 304 and have else {**old, "bad": f"HTTP {ex.code}"}
    except Exception as ex:  # noqa: BLE001 (timeouts, no Last-Modified: keep what we have)
        return {**old, "bad": type(ex).__name__}
    row = {"lm": lm.isoformat(), "t": now.isoformat()}
    try:
        im = Image.open(io.BytesIO(body))
        im.load()  # a half-sent file raises here (Crater Lake's two road cameras, 2026-12-30)
        im = im.convert("RGB")
        im.thumbnail((1280, 1280) if lead else (720, 720))
    except Exception:  # noqa: BLE001
        return {**row, "bad": "broken"}
    os.makedirs(os.path.dirname(path), exist_ok=True)
    im.save(path, "JPEG", quality=80, optimize=True)
    return {**row, "w": im.width, "h": im.height}


def images(cfg):
    """Every camera's state, and the lead cameras' earlier daylight frames."""
    state, deadline, jobs = load("cams.json"), time.monotonic() + IMG_BUDGET, []
    places = cfg["views"] + [{**cfg["firefall"], "cams": [cfg["firefall"]["cam"]]}]
    for p in places:
        jobs += [(f"{p['slug']}/{c['id']}", p, c, i == 0) for i, c in enumerate(p["cams"])]
    with cf.ThreadPoolExecutor(6) as ex:
        got = list(ex.map(lambda j: one_image(j[1]["slug"], j[2], j[3], state.get(j[0], {}), deadline), jobs))
    frames = load("frames.json")
    now = datetime.now(timezone.utc)
    for (key, p, c, lead), row in zip(jobs, got):
        if row.get("bad") and "lm" in row and row["bad"] != "broken":
            row = {k: v for k, v in row.items()}
        state[key] = row
        if lead and not row.get("bad") and row.get("lm"):
            add_frame(frames, p, c, datetime.fromisoformat(row["lm"]), now)
    save("cams.json", {k: state[k] for k, *_ in jobs})
    save("frames.json", frames)
    bad = {k: state[k]["bad"] for k, *_ in jobs if state[k].get("bad")}
    print(f"pilots: {len(jobs)} park cameras, not received: {bad or 'none'}")
    return state, frames


def add_frame(frames, p, cam, t, now):
    from PIL import Image
    rows = frames.setdefault(p["slug"], [])
    if sun(p["lat"], p["lon"], t) > 0 and (not rows or t - datetime.fromisoformat(rows[-1]["t"]) >= FRAME_GAP):
        name = f"{p['slug']}-{t.astimezone(timezone.utc):%Y%m%dT%H%M}.jpg"
        im = Image.open(os.path.join(DIR, "img", f"{p['slug']}-{cam['id']}.jpg"))
        im.thumbnail((480, 480))
        os.makedirs(os.path.join(DIR, "frames"), exist_ok=True)
        im.save(os.path.join(DIR, "frames", name), "JPEG", quality=72, optimize=True)
        rows.append({"t": t.isoformat(), "f": name, "w": im.width, "h": im.height})
    while rows and (len(rows) > FRAMES + 1 or now - datetime.fromisoformat(rows[0]["t"]) > FRAME_AGE):
        old = rows.pop(0)
        try:
            os.remove(os.path.join(DIR, "frames", old["f"]))
        except OSError:
            pass


# ---------------------------------------------------------------- cloud cover

def expand(values):
    """NWS grid values ("2027-01-03T06:00:00+00:00/PT3H") -> {hour (UTC): percent}."""
    out = {}
    for v in values:
        if v.get("value") is None:
            continue
        start, _, dur = v["validTime"].partition("/")
        t = datetime.fromisoformat(start).astimezone(timezone.utc)
        n, num = 0, ""
        for ch in dur[1:]:
            if ch.isdigit():
                num += ch
            elif ch == "D":
                n, num = n + 24 * int(num), ""
            elif ch == "H":
                n, num = n + int(num), ""
        for i in range(max(n, 1)):
            out[t + timedelta(hours=i)] = round(v["value"])
    return out


def sky(points):
    """{key: {"t", "u", "v": [[hour ISO, percent]...]}} for the (lat, lon) points; needs nws.refresh() first (grid address)."""
    kept, now = load("sky.json"), datetime.now(timezone.utc)
    for la, lo in points:
        k = nws.key(la, lo)
        if age(kept.get(k), now) < SKY_REUSE:
            continue
        try:
            url = nws._load(k)["point"]["v"]["grid"]
            body, _ = ask(url, timeout=12, headers={"Accept": "application/geo+json"})
            p = json.loads(body)["properties"]
            hours = expand(p["skyCover"]["values"])
            kept[k] = {"t": now.isoformat(), "u": p["updateTime"], "v": [[t.isoformat(), v] for t, v in sorted(hours.items())]}
        except Exception as ex:  # noqa: BLE001
            print(f"pilots: cloud cover {k}: {type(ex).__name__}")
    save("sky.json", kept)
    return {k: {**v, "h": {datetime.fromisoformat(t): x for t, x in v["v"]}} for k, v in kept.items() if age(v, now) < SKY_MAX}


def best_spell(hours, lat, lon, now, days=3, length=3):
    """(start, end, mean percent) of the clearest `length` daylight hours in the next `days` days, the earliest when equal."""
    t0 = now.astimezone(timezone.utc).replace(minute=0, second=0, microsecond=0) + timedelta(hours=1)  # the next full hour on
    best = None
    for i in range(days * 24):
        span = [t0 + timedelta(hours=i + j) for j in range(length)]
        if any(t not in hours for t in span) or sun(lat, lon, span[0]) < 3 or sun(lat, lon, span[-1] + timedelta(hours=1)) < 0:
            continue
        m = sum(hours[t] for t in span) / length
        if best is None or m < best[2] - 1:
            best = (span[0], span[-1] + timedelta(hours=1), m)
    return best


# ---------------------------------------------------------------- flowers, rain

def season_year(today):
    """The spring a date belongs to: October to December count for the next year."""
    return today.year + (today.month >= 10)


def sightings(blooms, now):
    """iNaturalist's count of sightings per day since December 1, per place. Counts only."""
    kept, y = load("inat.json"), season_year(now.date())
    for b in blooms:
        if age(kept.get(b["slug"]), now) < SLOW_REUSE and kept[b["slug"]].get("y") == y:
            continue
        q = urllib.parse.urlencode({"lat": b["lat"], "lng": b["lon"], "radius": b["radius"], "d1": f"{y - 1}-12-01", "d2": f"{y}-05-31",
                                    "taxon_id": b["taxa"], "captive": "false", "photos": "true", "interval": "day", "date_field": "observed"})
        for n in range(3):
            try:
                body, _ = ask(f"https://api.inaturalist.org/v1/observations/histogram?{q}")
                kept[b["slug"]] = {"t": now.isoformat(), "y": y, "v": json.loads(body)["results"]["day"]}
                break
            except Exception as ex:  # noqa: BLE001
                print(f"pilots: iNaturalist {b['slug']}: {type(ex).__name__} {getattr(ex, 'code', '')}")
                time.sleep(4 * (n + 1))
        time.sleep(1)
    save("inat.json", kept)
    return {k: v for k, v in kept.items() if age(v, now) < SLOW_MAX and v.get("y") == y}


def rain(stations, now, tz=ZoneInfo("America/Los_Angeles")):
    """{sid: {"sum", "normal", "missing", "last", "past": [[spring, inches by this date]]}}: inches since October 1."""
    kept, end = load("rain.json"), now.astimezone(tz).date() - timedelta(days=1)
    for sid in stations:
        if age(kept.get(sid), now) < SLOW_REUSE:
            continue
        try:
            y, out = season_year(end), {"t": now.isoformat(), "past": []}
            for back in range(4):
                stop = end.replace(year=end.year - back) if (end.month, end.day) != (2, 29) else date(end.year - back, 2, 28 if back else 29)
                q = {"sid": sid, "sdate": f"{y - back - 1}-10-01", "edate": stop.isoformat(),
                     "elems": [{"name": "pcpn"}, {"name": "pcpn", "normal": "1"}]}
                body, _ = ask("https://data.rcc-acis.org/StnData", json.dumps(q).encode(), headers={"Content-Type": "application/json"})
                rows = json.loads(body)["data"]
                s = add_rain(rows)
                if back:
                    if s["missing"] <= 7 and out.get("missing", 99) <= 7:  # a fair comparison needs both records nearly whole
                        out["past"].append([y - back, s["sum"]])
                else:
                    out.update(s)
            kept[sid] = out
        except Exception as ex:  # noqa: BLE001
            print(f"pilots: rain {sid}: {type(ex).__name__}")
    save("rain.json", kept)
    return {k: v for k, v in kept.items() if age(v, now) < SLOW_MAX}


def add_rain(rows):
    """Sum ACIS daily rows [date, inches or 'T'/'M'/'0.10A', normal]. Days not reported are counted, never guessed, and the normal
    is for the reported days only (Yosemite's December 2026 came in late: 32 days missing made a normal autumn look half dry)."""
    total = normal = 0.0
    missing, last = 0, None
    for d, v, n in rows:
        v = v.rstrip("AS ")
        try:
            total += 0.0 if v == "T" else float(v)
        except ValueError:
            missing += 1
            continue
        last = d
        try:
            normal += float(n)
        except ValueError:
            pass
    return {"sum": round(total, 2), "normal": round(normal, 2), "missing": missing, "last": last}


def best_week(days):
    """(sightings, last day) of the best 7 days in a {date: count} season."""
    best = (0, None)
    ds = {date.fromisoformat(k): v for k, v in days.items()}
    for d in ds:
        n = sum(ds.get(d - timedelta(days=i), 0) for i in range(7))
        if n > best[0]:
            best = (n, d)
    return best


def bloom_call(days, past, today):
    """Our reading of the sightings: (level, headline, this week's count). Checked on springs 2024-2026 at these three places with
    the upload dates of the time: inside a reported peak it said 'good' on 11 of 14 Fridays, and wrongly on 6 others."""
    bests = sorted(best_week(v)[0] for v in past.values())
    usual = bests[len(bests) // 2] if bests else 0
    week = sum(days.get((today - timedelta(days=i)).isoformat(), 0) for i in range(7))
    top = best_week(days)[0]
    need = max(10, 0.25 * usual)
    if week >= need and week >= 0.6 * top:
        return "good", "Good bloom being reported", week
    if top >= need and week < 0.6 * top and today.month >= 2:
        return "fading", "Past its best week so far", week
    if week >= 10:
        return "some", "Some flowers, no big bloom yet", week
    return "quiet", "Not yet: few flowers being reported" if today.month in (10, 11, 12, 1, 2, 3) else "Few flowers being reported", week


def weeks(days, spring):
    """26 weekly sums from December 1."""
    start = date(spring - 1, 12, 1)
    out = [0] * 26
    for k, v in days.items():
        i = (date.fromisoformat(k) - start).days // 7
        if 0 <= i < 26:
            out[i] += v
    return out


# ---------------------------------------------------------------- satellite picture (own step, needs rasterio)

def sat_due(now=None):
    return age(load("sat.json"), now or datetime.now(timezone.utc)) > SAT_REUSE


def sat():
    import numpy as np
    import rasterio
    from PIL import Image
    from rasterio.warp import transform_bounds
    from rasterio.windows import from_bounds
    now = datetime.now(timezone.utc)
    save("sat.json", {**load("sat.json"), "t": now.isoformat()})  # a failure waits for tomorrow too, not for every 15-minute run
    b = next(x for x in config()["blooms"] if x.get("satellite"))
    bb = b["satellite"]["bbox"]
    q = {"collections": ["sentinel-2-l2a"], "bbox": bb, "limit": 60,
         "datetime": f"{now - timedelta(days=40):%Y-%m-%dT%H:%M:%SZ}/{now:%Y-%m-%dT%H:%M:%SZ}"}
    body, _ = ask("https://earth-search.aws.element84.com/v1/search", json.dumps(q).encode(), 40, {"Content-Type": "application/json"})
    kept = load("sat.json")
    with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR"):
        for f in sorted(json.loads(body)["features"], key=lambda f: f["properties"]["datetime"], reverse=True):
            if f["properties"].get("eo:cloud_cover", 100) > 40:
                continue
            with rasterio.open(f["assets"]["visual"]["href"]) as s:
                a = s.read(window=from_bounds(*transform_bounds("EPSG:4326", s.crs, *bb), s.transform), boundless=True)
            if (a.sum(0) == 0).mean() > .02 or (a.min(0) > 200).mean() > .15:  # the edge of a pass, or cloud over the hills
                continue
            im = Image.fromarray(np.moveaxis(a[:3], 0, 2))
            im.thumbnail((1000, 1000))
            os.makedirs(os.path.join(DIR, "img"), exist_ok=True)
            im.save(os.path.join(DIR, "img", "sat-poppies.jpg"), "JPEG", quality=82, optimize=True)
            kept = {"shot": f["properties"]["datetime"], "w": im.width, "h": im.height}
            break
    save("sat.json", {**kept, "t": now.isoformat()})
    print("pilots: satellite picture", kept.get("shot", "none clear in 40 days"))


# ---------------------------------------------------------------- page parts

class Pages:
    def __init__(self, bs, now):
        self.bs, self.now, self.cfg, self.urls = bs, now, config(), []
        self.foot = (bs.FOOT.replace("Camera images and official reports belong to the state transportation departments that publish them.\n"
                                     "Conditions change fast: always check official closures and chain rules before you drive.",
                                     "Park webcams: National Park Service. Forecasts: National Weather Service. Conditions change fast: check with the park "
                                     "or farm before you travel.")
                     .replace("f&&m>30", "f&&m>60"))  # these cameras send a photo about every 15 minutes and we copy it about every 15

    def img(self, name, folder="img"):
        """Copy a kept image into the site; its URL (with the photo's time, so browsers never show an old copy) or None."""
        src = os.path.join(DIR, folder, name)
        if not os.path.isfile(src):
            return None
        d = os.path.join(self.bs.SITE, "views", "img")
        os.makedirs(d, exist_ok=True)
        with open(src, "rb") as a, open(os.path.join(d, name), "wb") as b:
            b.write(a.read())
        return f"/views/img/{name}"

    def page(self, path, title, desc, body, section=None, image=None, image_alt="", name=None):
        bs, base = self.bs, self.bs.BASE
        trail = [(bs.HOME_CRUMB, "/")] + ([section] if section else []) + [(name, None)]
        ld = {"@context": "https://schema.org", "@type": "WebPage", "name": title.split(" | ")[0], "url": base + path, "description": desc,
              "isPartOf": {"@type": "WebSite", "name": "Conditions Now", "url": f"{base}/"},
              "breadcrumb": bs.crumbs_ld([(n, base + (u or path)) for n, u in trail])}
        if image:
            ld["primaryImageOfPage"] = {"@type": "ImageObject", "url": base + image}
        d = os.path.join(bs.SITE, path.strip("/"))
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, "index.html"), "w") as f:
            f.write(bs.head(title, desc, path, bs.social(title, desc, path, base + image if image else None, image_alt) + bs.json_ld(ld))
                    + bs.crumbs_html(trail) + f'<div class="pilot">{body}</div>' + self.foot)
        self.urls.append(path)

    def figure(self, p, cam, row, lead=False):
        tz = ZoneInfo(p["tz"])
        lm = datetime.fromisoformat(row["lm"]) if row.get("lm") else None
        fresh = lm and self.now - lm <= SHOW_MAX
        src = self.img(f"{p['slug']}-{cam['id']}.jpg") if fresh and row.get("w") and row.get("bad") != "broken" else None
        if not src:
            why = (f"Not updating: its last photo was {e(stamp(lm, tz, self.now))}." if lm and not fresh else "No photo right now.")
            return None, f'<li><strong>{e(cam["title"])}:</strong> {why}</li>'
        cap = (f'<span class="cam__title">{e(cam["title"])}</span><time datetime="{lm.isoformat()}">Photo {e(stamp(lm, tz, self.now))}, '
               f'<span data-img="{lm.isoformat()}">{max(0, int((self.now - lm).total_seconds() // 60))} min old</span></time>'
               f'<span class="cam__old">This photo is more than an hour old.</span><span>{e(cam["see"])}.</span>')
        load_ = 'fetchpriority="high"' if lead else 'loading="lazy"'
        return (f'<figure class="cam{" cam--lead" if lead else ""}"><img src="{src}?t={int(lm.timestamp())}" width="{row["w"]}" height="{row["h"]}" {load_} '
                f'alt="{e(cam["title"])} webcam, {e(stamp(lm, tz, self.now))}"><figcaption>{cap}</figcaption></figure>'), None

    def earlier(self, p, frames, lead):
        tz = ZoneInfo(p["tz"])
        rows = [r for r in frames.get(p["slug"], []) if r["t"] != lead.get("lm")][-FRAMES:]
        rows = [(r, u) for r in rows if (u := self.img(r["f"], "frames"))]
        if len(rows) < 2:
            return ""
        return ('<section class="strip" aria-labelledby="strip-h"><h2 id="strip-h">Earlier in daylight</h2><ul class="strip__list">' + "".join(
            f'<li><figure><img src="{u}" width="{r["w"]}" height="{r["h"]}" loading="lazy" alt="{e(p["cams"][0]["title"])}, earlier photo">'
            f'<figcaption>{e(stamp(datetime.fromisoformat(r["t"]), tz, self.now).rsplit(" ", 1)[0])}</figcaption></figure></li>' for r, u in rows) + "</ul></section>")

    def clouds(self, p, s):
        """What NWS forecasts for the sky here now, and the clearest daylight hours ahead. A forecast, never 'you can see it'."""
        tz, now = ZoneInfo(p["tz"]), self.now
        ask_ = f'<p class="outlook__ask">Cloud forecast at {e(p["spot"])}</p>'
        if not s:
            return f'<section class="outlook">{ask_}<p class="outlook__label">The cloud forecast did not load at this check</p></section>'
        h, lines = s["h"], []
        pct = h.get(now.astimezone(timezone.utc).replace(minute=0, second=0, microsecond=0))
        light = sun(p["lat"], p["lon"], now) > -0.833
        label = f"{pct}% cloud cover forecast this hour" if pct is not None else "No cloud figure for this hour"
        lines.append("If the camera photo shows cloud, believe the photo, not the forecast.")
        if not light:
            today = now.astimezone(tz).date()
            rise = next((r for d in (today, today + timedelta(days=1)) if (r := sun_times(p["lat"], p["lon"], d, tz)[0]) and r > now), None)
            lines.append(f"It is dark there now. Sunrise is about {clock(rise, tz)}." if rise else "It is dark there now.")
        b = best_spell(h, p["lat"], p["lon"], now)
        if b:
            a, z = b[0].astimezone(tz), b[1].astimezone(tz)
            when = f'{a.strftime("%A, %b %-d")}, {a.strftime("%-I %p")} to {z.strftime("%-I %p")}'
            lines.append(f"Clearest daylight hours in the next 3 days: {when} ({round(b[2])}% cloud cover)." if b[2] < 70 else
                         f"No clear spell in the next 3 days. The least cloud is {when} ({round(b[2])}% cloud cover).")
        lines.append(p["caveat"])
        return (f'<section class="outlook" aria-label="Cloud forecast">{ask_}<p class="outlook__label">{e(label)}</p><ul class="outlook__lines">'
                + "".join(f"<li>{e(x)}</li>" for x in lines) + f'</ul><p class="outlook__meta">National Weather Service forecast, updated '
                f'{e(stamp(datetime.fromisoformat(s["u"]), tz, now))}. A forecast, not what the camera shows.</p></section>')

    def weather(self, lat, lon, tz, where):
        n = nws.bundle(lat, lon, self.now)
        if not n["periods"]:
            return (f'<section aria-labelledby="fc-h"><h2 id="fc-h">{e(where)} forecast</h2><p>The forecast did not load at this check. '
                    f'<a href="https://forecast.weather.gov/MapClick.php?lat={lat}&amp;lon={lon}">See it at weather.gov</a></p></section>')
        al = list(dict.fromkeys(f["properties"].get("event") for f in n["alerts"] or [] if f["properties"].get("event")))
        warn = f'<p><strong>NWS alerts here:</strong> {e(", ".join(al))}. <a href="https://forecast.weather.gov/MapClick.php?lat={lat}&amp;lon={lon}">Read them at weather.gov</a></p>' if al else ""
        return (f'<section aria-labelledby="fc-h"><h2 id="fc-h">{e(where)} forecast</h2>{warn}{self.bs.forecast_html(n["periods"][:10])}'
                f'<p class="note">National Weather Service forecast for {e(where)}.</p></section>')

    def know(self, p, head="Good to know"):
        link = p.get("roads")
        return (f"<h2>{head}</h2><ul>" + "".join(f"<li>{e(x)}</li>" for x in p["know"]) + "</ul>"
                + (f'<p><a href="{e(link["url"])}">{e(link["text"])}</a> (National Park Service)</p>' if link else ""))

    def others(self, items, here, head):
        rest = [(n, u) for n, u in items if u != here]
        return f"<h2>{e(head)}</h2><ul class=\"related\">" + "".join(f'<li><a href="{u}">{e(n)}</a></li>' for n, u in rest) + "</ul>"

    # ------------------------------------------------------------ the pages

    def view_items(self):
        return [(v["name"], f'/views/{v["slug"]}/') for v in self.cfg["views"]] + [(self.cfg["firefall"]["name"], f'/views/{self.cfg["firefall"]["slug"]}/')]

    def view(self, p, cams, frames, skies):
        path = f'/views/{p["slug"]}/'
        figs, gone, lead = [], [], ""
        for i, c in enumerate(p["cams"]):
            row = cams.get(f'{p["slug"]}/{c["id"]}', {})
            fig, miss = self.figure(p, c, row, i == 0)
            if miss:
                gone.append(miss)
            elif i == 0:
                lead = fig
            else:
                figs.append(fig)
        first = cams.get(f'{p["slug"]}/{p["cams"][0]["id"]}', {})
        image = f'/views/img/{p["slug"]}-{p["cams"][0]["id"]}.jpg' if lead else None
        body = (f'<h1>{e(p["h1"])}</h1><p>{e(p["lead"])}</p>'
                + (lead or f'<p class="note">The {e(p["cams"][0]["title"])} camera has no current photo.</p>')
                + self.clouds(p, skies.get(nws.key(p["lat"], p["lon"]))) + self.earlier(p, frames, first)
                + (f'<h2>More {e(p["name"])} webcams</h2><div class="cams">{"".join(figs)}</div>' if figs else "")
                + (f'<h2>Cameras with no current photo</h2><ul>{"".join(gone)}</ul>' if gone else "")
                + self.weather(p["lat"], p["lon"], p["tz"], p["spot"]) + self.know(p)
                + self.others(self.view_items(), path, "More views")
                + f'<p class="note">Photos: <a href="{e(p["page"])}">National Park Service webcams</a>, copied about every 15 minutes, resized and not otherwise changed. '
                  f'Park facts read {day(date.fromisoformat(p["read"]), True)}. Conditions Now is not affiliated with the National Park Service.</p>')
        self.page(path, p["title"], p["desc"], body, ("Can you see it now?", "/views/"), image, p["cams"][0]["title"] + " webcam", p["name"])
        return image

    def firefall(self, cams, skies, rains):
        p = self.cfg["firefall"]
        path, tz = f'/views/{p["slug"]}/', ZoneInfo(p["tz"])
        today = self.now.astimezone(tz).date()
        start, end, b0, b1 = (date.fromisoformat(x) for x in (p["start"], p["end"], *p["best"]))
        s = skies.get(nws.key(p["lat"], p["lon"]))
        if today < start:
            n = (start - today).days
            label = f"Not yet: the usual window opens in {n} day{'s' if n != 1 else ''}"
        elif today <= end:
            label = "In the usual window now"
        else:
            label = "Over for 2027"
        rows = ""
        if s and start - timedelta(days=7) <= today <= end:
            for i in range(6):
                d = today + timedelta(days=i)
                down = sun_times(p["lat"], p["lon"], d, tz)[1]
                hrs = [s["h"].get((down - timedelta(hours=k)).astimezone(timezone.utc).replace(minute=0, second=0, microsecond=0)) for k in (0, 1)]
                hrs = [x for x in hrs if x is not None]
                if d > end or not hrs or down < self.now:
                    continue
                m = round(sum(hrs) / len(hrs))
                word = "Good chance of a clear sunset" if m < 30 else "Could go either way" if m < 60 else "Probably too cloudy"
                rows += f'<li><strong>{d.strftime("%A, %b %-d")}:</strong> {word} ({m}% cloud cover around sunset)</li>'
        evenings = (f'<h2>Sunset cloud forecast, evening by evening</h2><ul>{rows}</ul><p class="note">Our reading of the National Weather Service cloud forecast for Yosemite Valley. '
                    'The sky that matters is to the west, toward the setting sun, and a thin band of cloud there can block the light.</p>' if rows else "")
        r = rains.get(p["rain_sid"])
        water = f'<h2>Is there water?</h2><p>No water, no glow. Horsetail Fall is a small seasonal fall fed by rain and melting snow.</p>{self.rain_html(r, p["rain_name"])}'
        table = "".join(f'<dt>{d.strftime("%a, %b %-d")}</dt><dd>{clock(sun_times(p["lat"], p["lon"], d, tz)[1], tz)}</dd>'
                        for d in (start + timedelta(days=i) for i in range(0, (end - start).days + 1, 2)))
        fig, _ = self.figure({**p, "cams": [p["cam"]]}, p["cam"], cams.get(f'{p["slug"]}/{p["cam"]["id"]}', {}))
        body = (f'<h1>{e(p["h1"])}</h1><section class="outlook"><p class="outlook__ask">Yosemite Firefall at Horsetail Fall</p><p class="outlook__label">{e(label)}</p>'
                f'<ul class="outlook__lines"><li>Usual window: about {day(start)} to {day(end)}. Best guess for the strongest color: {day(b0)} to {day(b1)}.</li>'
                '<li>The color lasts only minutes, just before sunset.</li><li>It needs three things: water in the fall, a clear sky in the west, and the right sun angle.</li></ul>'
                '<p class="outlook__meta">The park says mid- to late February. The exact days are the ones published for 2026; the sun’s path is nearly the same each year.</p></section>'
                + evenings + water
                + f'<h2>Sunset times in the 2027 window</h2><dl class="facts">{table}</dl><p class="note">For a flat horizon at Yosemite Valley, worked out by us.</p>'
                + '<h2>Where to stand and park</h2><ul><li>The viewing area is near El Capitan Picnic Area.</li>'
                  '<li>Park at Yosemite Falls parking, just west of Yosemite Valley Lodge, and walk 1.5 miles each way. If it is full, use Yosemite Village or Curry Village and take the free shuttle.</li>'
                  '<li>In 2026 stopping and parking were banned along parts of Northside and Southside Drive, and people on foot were kept off part of Southside Drive too.</li>'
                  '<li>No reservation was needed in February 2026. We have not seen a 2027 announcement; check the park’s page before you book.</li></ul>'
                + f'<p><a href="{e(p["official"])}">Horsetail Fall, National Park Service</a></p>'
                + (f'<h2>The sky over Yosemite now</h2><div class="cams">{fig}</div><p class="note">No public webcam looks at Horsetail Fall that we know of.</p>' if fig else "")
                + self.weather(p["lat"], p["lon"], p["tz"], "Yosemite Valley") + self.others(self.view_items(), path, "More views")
                + f'<p class="note">Park facts read {day(date.fromisoformat(p["read"]), True)}. 2026 window as published by <a href="https://www.discovermagazine.com/yosemite-s-rare-firefall-returns-this-february-but-the-fiery-glow-will-last-only-minutes-48678">Discover Magazine</a>; '
                  'strongest days by <a href="https://www.yahoo.com/lifestyle/articles/yosemite-firefall-returns-soon-weather-181023348.html">press reports</a>. Conditions Now is not affiliated with the National Park Service.</p>')
        self.page(path, p["title"], p["desc"], body, ("Can you see it now?", "/views/"), name=p["name"])
        return label

    def rain_html(self, r, name):
        if not r or not r.get("last") or not r["normal"]:
            return f"<p>Rain figures for {e(name)} did not load at this check.</p>"
        ratio = r["sum"] / r["normal"]
        word = (f"about {ratio:.0f} times normal" if ratio >= 2.5 else f"about {ratio:.1f} times normal" if ratio >= 1.3 else "close to normal" if ratio >= .8 else f"about {round(ratio * 100)}% of normal")
        past = "; ".join(f"{n:.2f} in before spring {y}" for y, n in r["past"])
        gap = f' {r["missing"]} day{"s are" if r["missing"] != 1 else " is"} not in the record yet, so the real total may be higher.' if r["missing"] else ""
        return (f'<p><strong>{r["sum"]:.2f} inches from October 1 to {day(date.fromisoformat(r["last"]))}, {word}</strong> (normal for the same days: {r["normal"]:.2f} in).{gap}</p>'
                + (f"<p>Same date in past years: {past}.</p>" if past else "")
                + f'<p class="note">Rain and melted snow at {e(name)}, from NOAA’s Regional Climate Centers (ACIS). Recent days are not yet reviewed.</p>')

    def bars(self, now_days, past, spring):
        """Weekly sightings: this season solid, last season behind it."""
        last, cur = weeks(past.get(str(spring - 1), {}), spring - 1), weeks(now_days, spring)
        top = max(last + cur + [1])
        pct = lambda v: 0 if not v else max(2, round(100 * v / top))
        this_week = min(25, max(0, (self.now.date() - date(spring - 1, 12, 1)).days // 7))
        cols = "".join(f'<span class="bloombars__w" title="Week of {(date(spring - 1, 12, 1) + timedelta(days=7 * i)).strftime("%b %-d")}: {cur[i] if i <= this_week else "not yet"} this season, {last[i]} last season">'
                       f'<i class="bloombars__last" style="height:{pct(last[i])}%"></i><i class="bloombars__now" style="height:{pct(cur[i])}%"></i></span>' for i in range(26))
        best = max(range(26), key=lambda i: last[i])
        # no count for the tallest bar: a chart week (from December 1) is not the box's best 7 days in a row, and two 'best'
        # numbers read as two answers (Death Valley 2026: 582 v 605, operator live read 2027-01-02)
        most = (f', most sightings in the week of {(date(spring - 2, 12, 1) + timedelta(days=7 * best)).strftime("%B %-d")}' if last[best]
                else " in our record")  # an empty last season names no week (reviewer P3 2027-01-02)
        alt = f"Sightings by week from December to May. This season so far: {sum(cur)}. Last season: {sum(last)}{most}."
        return (f'<figure class="bloombars"><div class="bloombars__plot" role="img" aria-label="{e(alt)}">{cols}</div>'
                f'<div class="bloombars__axis" aria-hidden="true">{"".join(f"<span>{m}</span>" for m in MONTHS)}</div>'
                f'<figcaption><span class="bloombars__key bloombars__key--now">This season</span> <span class="bloombars__key bloombars__key--last">Spring {spring - 1}</span> '
                f'<span class="note">{e(alt)}</span></figcaption></figure>')

    def bloom(self, b, seen, past_all, rains, satst):
        path, tz = f'/blooms/{b["slug"]}/', ZoneInfo(b["tz"])
        today, spring = self.now.astimezone(tz).date(), season_year(self.now.astimezone(tz).date())
        past, s = past_all.get(b.get("hist", b["slug"]), {}), seen.get(b["slug"])
        r = rains.get(b["rain_sid"])
        if s:
            # complete days only: today's sightings are still coming in
            level, label, week = bloom_call(s["v"], past, today - timedelta(days=1))
            bw = {y: best_week(v) for y, v in sorted(past.items(), reverse=True)}
            cmp_ = "; ".join(f"{n} in {y}" for y, (n, _) in bw.items())
            lines = [f'{week} sighting{"s" if week != 1 else ""} of {b["flowers"]} in the last 7 full days.', f"Best 7 days in past springs: {cmp_}."]
        else:
            level, label, lines = "unknown", "Unknown: the sightings count did not load", []
        if r and r.get("normal") and r["sum"] / r["normal"] >= 1.3 and level in ("quiet", "some", "unknown"):
            lines.append(f'Rain since October 1 is well above normal ({r["sum"]:.2f} in against {r["normal"]:.2f} in), which helps. Nobody can promise a superbloom from that.')
        box = (f'<section class="outlook"><p class="outlook__ask">Is it blooming now?</p><p class="outlook__label">{e(label)}</p><ul class="outlook__lines">'
               + "".join(f"<li>{e(x)}</li>" for x in lines) + '</ul><p class="outlook__meta">Our reading of how many people post these flowers on iNaturalist, '
               + (f'checked {e(stamp(datetime.fromisoformat(s["t"]), tz, self.now))}' if s else "not loaded at this check")
               + '. Not an official report. Most posts come in within a week, so the newest days run low.</p></section>')
        official = (f'<h2>What the official sources say</h2><p>{e(b["official"]["text"])} <a href="{e(b["official"]["url"])}">Read it there</a></p>' if b.get("official") else "")
        pic, image = "", None
        sa = b.get("satellite")
        if sa and satst.get("shot") and self.now - datetime.fromisoformat(satst["shot"].replace("Z", "+00:00")) < SAT_MAX:
            image = self.img("sat-poppies.jpg")
            shot = datetime.fromisoformat(satst["shot"].replace("Z", "+00:00")).astimezone(tz)
            if image:
                pic = (f'<h2>The hills from space</h2><figure class="cam cam--lead"><img src="{image}?t={int(shot.timestamp())}" width="{satst["w"]}" height="{satst["h"]}" loading="lazy" '
                       f'alt="Satellite picture of {e(sa["what"])}, {day(shot, True)}"><figcaption><span class="cam__title">{day(shot, True)}</span><span>{e(sa["what"][0].upper() + sa["what"][1:])}. '
                       f'In a good year the slopes turn orange in this picture. Dry grass looks tan. The newest clear picture we have; one is taken every few days.</span>'
                       f'<span>Contains modified Copernicus Sentinel data {shot.year}.</span></figcaption></figure>')
        body = (f'<h1>{e("Are the Antelope Valley poppies blooming?" if b.get("satellite") else "Is " + b["name"] + " blooming right now?")}</h1>{box}'
                + (f"<h2>This season against last spring</h2>{self.bars(s['v'], past, spring)}" if s and past else "")
                + f'<h2>Rain so far</h2>{self.rain_html(r, b["rain_name"])}{official}{pic}<h2>When to go</h2><p>{e(b["when"])}</p>'
                + self.weather(*b["nws"], b["tz"], b["nws_name"]) + self.know(b)
                + "<p>" + "<br>".join(f'<a href="{e(u)}">{e(t)}</a>' for t, u in b["links"]) + "</p>"
                + '<details class="fold"><summary class="fold__title">How we work this out</summary><div class="fold__body">'
                  f'<p>We count public sightings of {e(b["flowers"])} within {round(b["radius"] * .621)} miles, posted with a photo on <a href="https://www.inaturalist.org/">iNaturalist</a>. We use the count only, never anyone’s photo or name.</p>'
                  '<p>“Good bloom” means the last 7 days reached a quarter of a typical spring’s best week, and at least 60% of this season’s best so far. We tried this on the springs of 2024 to 2026 at our three desert places. '
                  'During reported peaks it said “good” on 11 of 14 Fridays. It also said “good” on 6 Fridays when the peak was not on.</p>'
                  '<p>More visitors means more posts, so a holiday weekend can push the count up.</p></div></details>'
                + self.others([(x["name"], f'/blooms/{x["slug"]}/') for x in self.cfg["blooms"]], path, "More bloom pages")
                + f'<p class="note">Park and season facts read {day(date.fromisoformat(b["read"]), True)}.</p>')
        self.page(path, b["title"], b["desc"], body, ("Is it blooming?", "/blooms/"), image, "Satellite picture of the Poppy Reserve" if image else "", b["name"])
        return label

    def farm_now(self, f, today):
        """What a farm's own site says, moved on by the dates it gave."""
        if f.get("until") and today > date.fromisoformat(f["until"]):
            return f.get("after", "Season over")
        if f.get("opens") and today >= date.fromisoformat(f["opens"]):
            return (f"Open until {day(date.fromisoformat(f['until']))}, by its own schedule" if f.get("until") else f.get("after", f["now"]))
        return f["now"]

    def farm(self, p):
        path, today = f'/flower-farms/{p["slug"]}/', self.now.astimezone(ZoneInfo(p["tz"])).date()
        rows = ""
        for f in p["farms"]:
            link = f'<a href="{e(f["url"])}">{"Festival ticket page" if "tulipfestival.org" in f["url"] else "Check its site"}</a>' if f["url"] else ""
            more = f'<a href="{e(f["more"][1])}">{e(f["more"][0])}</a>' if f.get("more") else ""
            rows += (f'<li><h3>{e(f["name"])}</h3><p class="farm__now">{e(self.farm_now(f, today))}</p><p>{e(f["town"])}{" · Pick your own" if f["pick"] else ""}</p>'
                     f'<ul>{"".join(f"<li>{e(x)}</li>" for x in f["facts"])}</ul><p class="note">{e(f["address"])}. Read {day(date.fromisoformat(f["read"]), True)}. {" · ".join(x for x in (link, more) if x)}</p></li>')
        extra = "".join(f'<li><a href="{e(u)}">{e(t)}</a></li>' for t, u in [*p.get("extra", []), p["season_url"]])
        body = (f'<h1>{e(p["h1"])}</h1><p>{e(p["season"])}</p><p><strong>Farms change dates with the weather, so check the farm’s own site before you drive.</strong></p>'
                f'<h2>Farms and gardens</h2><ul class="farms">{rows}</ul>' + (f'<p>{e(p["gone"])}</p>' if p.get("gone") else "")
                + self.weather(*p["nws"], p["tz"], p["nws_name"]) + f"<h2>Sources</h2><ul>{extra}</ul>"
                + self.others([(f'Tulips in {x["state"]}', f'/flower-farms/{x["slug"]}/') for x in self.cfg["farms"]], path, "More tulip pages")
                + '<p class="note">Does a date here need fixing? Email <a href="mailto:hello@conditionsnow.com">hello@conditionsnow.com</a>.</p>')
        self.page(path, p["title"], p["desc"], body, ("Flower farms", "/flower-farms/"), name=f'Tulips in {p["state"]}')

    def hub(self, path, name, title, desc, lead, rows):
        """rows: [(name, url, one line, image or None)]"""
        li = "".join(f'<li><a class="pass-row pass-row--plain" href="{u}"><span class="pass-row__name">{e(n)}</span><span class="pass-row__status"><span class="pass-row__road">{e(t)}</span></span>'
                     + (f'<img class="pass-row__thumb" src="{im}" width="96" height="72" alt="" loading="lazy">' if im else "") + "</a></li>" for n, u, t, im in rows)
        rest = [(n, u) for _, u, n in SECTIONS if u != path]
        self.page(path, title, desc, f'<div class="board-intro"><h1>{e(name)}</h1><p>{e(lead)}</p></div><section class="board"><ul>{li}</ul></section>' + self.others(rest, path, "Also on Conditions Now"), name=name)


def home_block(urls):
    """The home page's links to the sections that were built."""
    lines = {"/views/": "Park webcams: Mount Rainier, Crater Lake, Yellowstone, the Smokies, and the Yosemite Firefall",
             "/blooms/": "Desert wildflowers: Death Valley, Anza-Borrego and the Antelope Valley poppies",
             "/flower-farms/": "Tulip farms in New Jersey, Texas and Washington"}
    rows = [(n, u) for _, u, n in SECTIONS if u in urls]
    if not rows:
        return ""
    return ('<section class="board" id="more"><h2>Before you go</h2><ul>' + "".join(
        f'<li><a class="pass-row pass-row--plain" href="{u}"><span class="pass-row__name">{e(n)}</span><span class="pass-row__status"><span class="pass-row__road">{e(lines[u])}</span></span></a></li>'
        for n, u in rows) + "</ul></section>")


def write(bs, now):
    """Build every pilot page; returns the paths written."""
    pg = Pages(bs, now)
    c = pg.cfg
    points = [(v["lat"], v["lon"]) for v in c["views"]] + [(c["firefall"]["lat"], c["firefall"]["lon"])]

    def safe(what, fn, default):
        try:
            return fn()
        except Exception as ex:  # noqa: BLE001
            print(f"pilots: {what} failed: {type(ex).__name__}: {ex}")
            return default
    cams, frames = safe("cameras", lambda: images(c), ({}, {}))
    safe("NWS", lambda: nws.refresh(points + [tuple(x["nws"]) for x in c["blooms"] + c["farms"]], budget=40), None)
    skies = safe("cloud cover", lambda: sky(points), {})
    seen = safe("sightings", lambda: sightings(c["blooms"], now), {})
    rains = safe("rain", lambda: rain([c["firefall"]["rain_sid"]] + [b["rain_sid"] for b in c["blooms"]], now), {})
    with open(os.path.join(ROOT, "config", "bloom-history.json")) as f:
        past = {k: v for k, v in json.load(f).items() if not k.startswith("_")}
    satst = load("sat.json")

    rows = []
    for v in c["views"]:
        n = len(pg.urls)
        im = safe(v["slug"], lambda: pg.view(v, cams, frames, skies), None)
        if len(pg.urls) > n:
            rows.append((v["name"], pg.urls[-1], v["desc"].split("? ")[0] + "?" if "? " in v["desc"] else v["desc"].split(":")[0], im))
    lab = safe("firefall", lambda: pg.firefall(cams, skies, rains), None)
    if lab:
        rows.append((c["firefall"]["name"], pg.urls[-1], lab, None))
    if rows:
        safe("views hub", lambda: pg.hub("/views/", "Can you see it now?", "National Park Webcams: Can You See It Right Now? | Conditions Now",
             "Newest webcam photos and the clearest hours ahead for Mount Rainier, Crater Lake, Yellowstone and the Smoky Mountains, plus the Yosemite Firefall.",
             "Check the view before you drive up: the newest park webcam photos, and when the cloud forecast is clearest.", rows), None)
    rows = []
    for b in c["blooms"]:
        if lab := safe(b["slug"], lambda: pg.bloom(b, seen, past, rains, satst), None):
            rows.append((b["name"], pg.urls[-1], lab, None))
    if rows:
        safe("blooms hub", lambda: pg.hub("/blooms/", "Is it blooming?", "Desert Wildflowers 2027: Is It Blooming Right Now? | Conditions Now",
             "Is it blooming right now? Flower sightings this week, rain so far and official updates for Death Valley, Anza-Borrego and the Antelope Valley poppies.",
             "How many people are seeing flowers this week, against past springs, with the rain so far.", rows), None)
    rows = []
    for f in c["farms"]:
        n = len(pg.urls)
        safe(f["slug"], lambda: pg.farm(f), None)
        if len(pg.urls) > n:
            rows.append((f'Tulips in {f["state"]}', pg.urls[-1], f["h1"].split(": ")[-1][:1].upper() + f["h1"].split(": ")[-1][1:], None))
    if rows:
        safe("farms hub", lambda: pg.hub("/flower-farms/", "Flower farms", "Flower Farms 2027: Tulip Fields, Dates & What’s Open Now | Conditions Now",
             "Which tulip farms are open now, and 2027 dates for New Jersey, Texas and Washington, each read on the farm’s own site with the date we read it.",
             "What is open now and when the rest open, from each farm’s own site, with the date we read it.", rows), None)
    print(f"pilots: {len(pg.urls)} pages")
    return pg.urls


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "sat-due":
        print("1" if sat_due() else "0")
    elif cmd == "sat":
        sat()
    else:
        sys.exit("usage: pilots.py sat-due | sat")
