#!/usr/bin/env python3
"""Caltrans lane closures (LCS) on the road over each California pass (config/passes.json "lcs").

Why: "Is it open?" is the first thing drivers ask, and until 2026-12-18 the 10 California passes answered "Not in this feed":
the chain-control feed has no roadwork or full closures. Caltrans publishes those in its Lane Closure System, every five minutes,
one file per district, on the same public server (cwwp2.dot.ca.gov): every approved closure for the next 7 days plus every current one.

What it is not: Caltrans describes it as closures for "maintenance, construction, special events, etc."; a sudden storm or crash
closure may be missing. So an empty list is never "open", only "no full closure listed", with a link to QuickMap.

Caltrans marks each entry itself: 10-97 = the closure has started, 10-98 = it is finished, 10-22 = it was cancelled.
"""
import csv
import io
import re
from datetime import datetime, timedelta, timezone

MAINLINE = {"Mainline", "Conventional Hwy"}  # not ramps, connectors, rest areas, side streets or carpool lanes
OLD_LIST = timedelta(hours=2)    # Caltrans writes a new list every 5 minutes: one this old is not "now"
DIRS = {"North": "northbound", "South": "southbound", "East": "eastbound", "West": "westbound"}


def _num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def _time(x):
    n = _num(x)
    return datetime.fromtimestamp(n, timezone.utc) if n else None


def parse(text, routes):
    """One district's CSV -> {"t": time of the list, "n": rows in it, "data": unfinished main-road rows on these routes}."""
    rows, n, t = [], 0, 0
    for r in csv.DictReader(io.StringIO(text)):
        n += 1
        t = max(t, _num(r["recordEpoch"]) or 0)
        if (r["beginRoute"] not in routes or r["facility"] not in MAINLINE
                or r["isCode1098"] == "true" or r["isCode1022"] == "true"):
            continue
        rows.append({k: r[k] for k in (
            "travelFlowDirection", "beginRoute", "beginLocationName", "beginLatitude", "beginLongitude", "beginMilepost",
            "endLocationName", "endLatitude", "endLongitude", "endMilepost", "closureStartEpoch", "closureEndEpoch",
            "isClosureEndIndefinite", "typeOfClosure", "typeOfWork", "estimatedDelay", "lanesClosed", "totalExistingLanes", "isCode1097")})
    return {"t": t, "n": n, "data": rows}


def place(s):
    """Caltrans's location name, or '' when it names no place ('Route 80', 'End Chain Control Area', nothing)."""
    s = re.sub(r"\s+", " ", s or "").strip()
    s = re.sub(r"(?<=\w) ?\([^()]*\)$", "", s)  # 'Dutch Flat (Ridge Rd / Monte Vista)' -> 'Dutch Flat'
    return "" if re.fullmatch(r"(?:[\w ]+ Freeway, )?Route\s+\d+|.*chain control area.*|not reported|", s, re.I) else s


def _touches(r, p, km):
    """Does this closure reach the pass's stretch? By milepost; a row without one counts when an end is within spec km of the summit."""
    spec = p["lcs"]
    mps = [m for m in (_num(r["beginMilepost"]), _num(r["endMilepost"])) if m is not None]
    lo, hi = spec["mp"]
    if mps and min(mps) <= hi and max(mps) >= lo:
        return True
    if len(mps) == 2:
        return False
    for a, b, m in (("beginLatitude", "beginLongitude", "beginMilepost"), ("endLatitude", "endLongitude", "endMilepost")):
        la, lo_ = _num(r[a]), _num(r[b])
        if _num(r[m]) is None and la and lo_ and km(p["lat"], p["lon"], la, lo_) <= spec.get("km", 10):
            return True
    return False


def _kind(r):
    """(rank, words): 0 full closure, 1 one-way traffic, 2 lanes; None when only a shoulder or side lane is closed."""
    if r["typeOfClosure"] == "Full":
        return 0, "Closed"
    if r["typeOfClosure"] == "One-Way Traffic":
        return 1, "One-way traffic"
    lanes = {t.strip() for t in r["lanesClosed"].split(",") if t.strip().isdigit()}
    return (2, lanes) if lanes else None


def on_pass(p, lists, now, km):
    """What Caltrans lists on the road over this pass.

    lists: {district: parse() result or None}. Returns {"ok": every list is here and fresh, "t": time of the oldest list used,
    "now": [running closures, worst first], "planned": [full closures still to come]}; None when no list can be used."""
    good = [d for d in (lists.get(str(x)) for x in p["lcs"]["districts"]) if d and now - _time(d["t"]) <= OLD_LIST]
    if not good:
        return None
    by, planned = {}, {}
    for r in (r for d in good for r in d["data"]):
        kind = _kind(r)
        if r["beginRoute"] != p["cc_route"] or not kind or not _touches(r, p, km):
            continue
        start, end = _time(r["closureStartEpoch"]), _time(r["closureEndEpoch"])
        if r["isClosureEndIndefinite"] == "true":
            end = None
        running = r["isCode1097"] == "true"
        if not running and (kind[0] or not start or (end and end < now)):
            continue  # one still marked as running after its planned end stays: the page gives that time ("was due to end")
        flow = [DIRS[w] for w in DIRS if w in r["travelFlowDirection"]]
        a, b = place(r["beginLocationName"]), place(r["endLocationName"])
        # one job is often several entries (a lane from 7 PM, another from 8 PM): the same road, way and kind is one line
        key = (kind[0], tuple(flow), a, b) + (() if running else (start,))
        delay = int(_num(r["estimatedDelay"]) or 0)
        x = (by if running else planned).setdefault(key, {
            "rank": kind[0], "lanes": set(), "of": 0, "dirs": flow, "from": a, "to": b, "mp": [], "start": start, "end": end,
            "work": r["typeOfWork"].strip(), "delay": 0, "shifts": False})
        x["lanes"] |= kind[1] if kind[0] == 2 else set()
        x["of"] = max(x["of"], int(_num(r["totalExistingLanes"]) or 0))
        x["mp"] += [m for m in (_num(r["beginMilepost"]), _num(r["endMilepost"])) if m is not None]
        x["end"] = None if x["end"] is None or end is None else max(x["end"], end)
        x["delay"], x["shifts"] = max(x["delay"], delay), x["shifts"] or r["typeOfClosure"] in ("Alternating Lanes", "Moving")
    return {"ok": len(good) == len(p["lcs"]["districts"]), "t": min(_time(d["t"]) for d in good),
            "now": sorted(by.values(), key=lambda x: (x["rank"], -len(x["lanes"]), x["mp"][:1])),
            "planned": sorted(planned.values(), key=lambda x: x["start"])}


def label(found):
    """'Closed' or 'Closed eastbound' when Caltrans has a full closure running on this road, else None."""
    full = [x for x in (found or {}).get("now", []) if x["rank"] == 0]
    if not full:
        return None
    dirs = {d for x in full for d in x["dirs"]}
    return f"Closed {min(dirs)}" if len(dirs) == 1 and all(x["dirs"] for x in full) else "Closed"


def where(x, ref_mp, sides, anchor):
    """'Dutch Flat to Drum Forebay Rd (26 to 32 mi west of the summit)'."""
    names = " to ".join(dict.fromkeys(n for n in (x["from"], x["to"]) if n))
    far = ""
    if x["mp"] and ref_mp is not None:
        lo, hi = min(x["mp"]) - ref_mp, max(x["mp"]) - ref_mp
        if lo <= 0.5 and hi >= -0.5:
            far = f"at {anchor}" if hi - lo <= 1 else f"over {anchor}"
        else:
            near, away = sorted((round(abs(lo)), round(abs(hi))))
            far = (f"{max(away, 1)} mi" if near == away or not near else f"{near} to {away} mi") + f" {sides[0] if hi < 0 else sides[1]} of {anchor}"
    return f"{names} ({far})" if names and far else names or far


def until(x, now, tz):
    """'until 5:59 AM Fri', 'until Feb 26', 'no end time given'."""
    if not x["end"]:
        return "no end time given"
    t, d = x["end"].astimezone(tz), now.astimezone(tz)
    if x["end"] < now:
        return f"was due to end {t:%-I:%M %p}" + ("" if t.date() == d.date() else f" {t:%a}" if now - x["end"] < timedelta(days=6) else f", {t:%b %-d, %Y}")
    if x["end"] - now > timedelta(days=6):
        return f"until {t:%b %-d}" + ("" if t.year == d.year else f", {t.year}")
    return f"until {t:%-I:%M %p}" + ("" if t.date() == d.date() else f" {t:%a}")


def words(x):
    """('2 of 4 lanes closed northbound', 'pavement rehabilitation'): what is closed, and why."""
    way = " both ways" if len(x["dirs"]) > 1 else f" {x['dirs'][0]}" if x["dirs"] else ""
    if x["rank"] == 0:
        what = f"Closed{way}"
    elif x["rank"] == 1:
        what = "One-way traffic: drivers take turns"
    else:
        n, of = len(x["lanes"]), x["of"]
        # every lane number on the entry of a closure that moves from lane to lane means "one at a time", not a closed road
        what = (f"Lanes closed in turn{way}" if x["shifts"] else
                f"{n} of {of} lanes closed{way}" if of > n else f"{n} lane{'s' if n > 1 else ''} closed{way}")
    work = re.sub(r"^(?=[A-Z][a-z])(.)", lambda m: m.group(1).lower(), x["work"])
    work = work.lower() if work.isupper() else re.sub(r"(?<= )[A-Z](?=[a-z])", lambda m: m.group(0).lower(), work)
    return what, work + (f"; Caltrans expects about {x['delay']} min of delay" if x["delay"] else "")
