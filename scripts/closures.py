#!/usr/bin/env python3
"""Caltrans lane closures (LCS) on the road over each California pass (config/passes.json "lcs") and on the California road
pages (config/corridors.json "lcs": one entry per route and stretch).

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
SUMMIT_MI = 10  # = wa_alerts.SUMMIT_MI: a full closure this near the summit closes the pass; further out the label says where


def _num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def _time(x):
    n = _num(x)
    return datetime.fromtimestamp(n, timezone.utc) if n else None


def parse(text, routes):
    """One district's CSV -> {"t": time of the list, "n": rows in it, "routes": the routes kept, "data": unfinished main-road rows on these routes}."""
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
    return {"t": t, "n": n, "routes": sorted(routes), "data": rows}


def place(s, route=""):
    """Caltrans's location name, or '' when it names no place ('Route 80' on I-80 itself, 'End Chain Control Area', nothing).
    route: the closure's own route ('US-395'): another route's bare name is where the two meet, so it stays ('Route 182': US 395 read
    'Gorge Road to Route 182' on 2027-01-02, a closure of ~77 miles that the pass pages showed as 'Gorge Road' alone)."""
    s = re.sub(r"\s+", " ", s or "").strip()
    s = re.sub(r"(?<=\w) ?\([^()]*\)$", "", s)  # 'Dutch Flat (Ridge Rd / Monte Vista)' -> 'Dutch Flat'
    other = re.fullmatch(r"Route\s+(\d+)", s)
    if other and (own := re.search(r"\d+", route or "")) and other.group(1) != own.group(0):
        return f"Route {other.group(1)}"
    if re.fullmatch(r"(?:[\w ]+ Freeway, )?Route\s+\d+|.*chain control area.*|not reported|", s, re.I):
        return ""
    return re.sub(r", (Route \d+)$", r" (\1)", s).replace("MonoAlpine", "Mono/Alpine")  # no comma inside a name that goes into a list


def _touches(r, p, km):
    """Does this closure reach the pass's stretch? By milepost; a row without one counts when an end is within spec km of the summit
    (of one of the page's places, for a road page)."""
    spec = p["lcs"]
    mps = [m for m in (_num(r["beginMilepost"]), _num(r["endMilepost"])) if m is not None]
    lo, hi = spec["mp"]
    if mps and min(mps) <= hi and max(mps) >= lo:
        return True
    if len(mps) == 2:
        return False
    for a, b, m in (("beginLatitude", "beginLongitude", "beginMilepost"), ("endLatitude", "endLongitude", "endMilepost")):
        la, lo_ = _num(r[a]), _num(r[b])
        if _num(r[m]) is None and la and lo_ and any(km(*at, la, lo_) <= spec.get("km", 10) for at in p.get("points") or [(p["lat"], p["lon"])]):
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
    good = [d for d in (lists.get(str(x)) for x in p["lcs"]["districts"])
            if d and now - _time(d["t"]) <= OLD_LIST and p["cc_route"] in d.get("routes", ())]  # a copy saved before we read this route says nothing about it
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
        a, b = place(r["beginLocationName"], r["beginRoute"]), place(r["endLocationName"], r["beginRoute"])
        # one job is often several entries (a lane from 7 PM, another from 8 PM): the same road, way and kind is one line
        key = (kind[0], tuple(flow), a, b) + (() if running else (start,)) + (() if a or b else (r["beginLatitude"], r["beginLongitude"]))
        delay = int(_num(r["estimatedDelay"]) or 0)
        x = (by if running else planned).setdefault(key, {
            "rank": kind[0], "lanes": set(), "of": 0, "dirs": flow, "from": a, "to": b, "mp": [], "start": start, "end": end,
            "work": r["typeOfWork"].strip(), "delay": 0, "shifts": False,
            "at": [(_num(r["beginLatitude"]), _num(r["beginLongitude"])), (_num(r["endLatitude"]), _num(r["endLongitude"]))]})
        x["lanes"] |= kind[1] if kind[0] == 2 else set()
        x["of"] = max(x["of"], int(_num(r["totalExistingLanes"]) or 0))
        x["mp"] += [m for m in (_num(r["beginMilepost"]), _num(r["endMilepost"])) if m is not None]
        x["mp_gap"] = x.get("mp_gap", False) or None in (_num(r["beginMilepost"]), _num(r["endMilepost"]))  # an end placed by map point: off() unknown
        x["end"] = None if x["end"] is None or end is None else max(x["end"], end)
        x["delay"], x["shifts"] = max(x["delay"], delay), x["shifts"] or r["typeOfClosure"] in ("Alternating Lanes", "Moving")
    return {"ok": len(good) == len(p["lcs"]["districts"]), "t": min(_time(d["t"]) for d in good),
            "now": sorted(by.values(), key=lambda x: (x["rank"], -len(x["lanes"]), x["mp"][:1])),
            "planned": sorted(planned.values(), key=lambda x: x["start"])}


def off(x, ref):
    """Miles from the summit's milepost to the nearer end of this closure: 0 when it reaches over the summit (where()'s half-mile
    margin), None when an entry of it lacks a milepost or there is no summit milepost (nobody knows how far: it counts as at the pass)."""
    if not x["mp"] or x.get("mp_gap") or ref is None:  # one end without a milepost can reach the summit (_touches by map point)
        return None
    lo, hi = min(x["mp"]) - ref, max(x["mp"]) - ref
    return 0.0 if lo <= 0.5 and hi >= -0.5 else min(abs(lo), abs(hi))


def at_pass(found):
    """Is a running full closure on this list within SUMMIT_MI of the summit (or at an unknown distance)? False without one."""
    full = [x for x in (found or {}).get("now", []) if x["rank"] == 0]
    return any((o := off(x, found.get("ref"))) is None or o <= SUMMIT_MI for x in full)


def label(found):
    """'Closed' or 'Closed eastbound' when Caltrans has a full closure running on this road near the summit; 'US 395 closed 11 to 37 mi
    south of Deadman Summit' when every one is more than SUMMIT_MI away (the pass itself is not closed: wa_alerts.label()'s rule, and
    month_report's 'miles away'); else None. A pass without "route"/"name" (or a summit milepost) keeps the plain label."""
    full = [x for x in (found or {}).get("now", []) if x["rank"] == 0]
    if not full:
        return None
    dirs = {d for x in full for d in x["dirs"]}
    way = f" {min(dirs)}" if len(dirs) == 1 and all(x["dirs"] for x in full) else ""
    if at_pass(found) or not (found.get("route") and found.get("name") and found.get("sides")):
        return f"Closed{way}"
    x = min(full, key=lambda x: off(x, found["ref"]))
    return f"{found['route']} closed{way} {where(dict(x, **{'from': '', 'to': ''}), found['ref'], found['sides'], found['name'])}"


def on_road(c, places, lists, now, km):
    """on_pass() for a road page: every stretch in config "lcs", with the road's name on each closure and the page's places
    it is near. places: [(name, lat, lon)] in page order. "ok" only when every list of every stretch is here and fresh."""
    parts = []
    for spec in c["lcs"]:
        got = on_pass({"lcs": spec, "cc_route": spec["route"], "points": [(la, lo) for _, la, lo in places]}, lists, now, km)
        for x in (got["now"] + got["planned"]) if got else []:
            x["road"], x["near"] = spec["name"], near(x, places, km)
            x["gate"] = spec.get("winter", "") if winter(x) else ""  # plain words for a gate whose Caltrans name says little
        parts.append(got)
    good = [g for g in parts if g]
    if not good:
        return None
    return {"ok": len(good) == len(parts) and all(g["ok"] for g in good), "t": min(g["t"] for g in good),
            "now": sorted((x for g in good for x in g["now"]), key=lambda x: (x["rank"], x["shifts"], -len(x["lanes"]))),
            "planned": sorted((x for g in good for x in g["planned"]), key=lambda x: x["start"])}


NEAR_KM, LONG_KM = 15, 12  # how far a place may be to name it; a closure longer than LONG_KM is named by both ends


def near(x, places, km):
    """'near Kingvale', 'Colfax to Truckee' (a long one, in page order), or ''. From Caltrans's coordinates: most of its own
    location names ('Drum Forebay Rd') mean little to someone driving through, and its end mileposts are sometimes wrong."""
    ends = [a for a in x["at"] if a[0] and a[1]]
    if not ends or not places:
        return ""

    def closest(a, most=NEAR_KM):
        i = min(range(len(places)), key=lambda i: km(*a, *places[i][1:]))
        return i if most is None or km(*a, *places[i][1:]) <= most else None
    if len(ends) == 2 and km(*ends[0], *ends[1]) > LONG_KM and "from" not in x:
        # other feeds' rows (road_spot(), Idaho 511) carry only "at": both ends by page places; an end with no page place near it
        # gives no place, never the middle (the same defect as US 395 'closed near Crestview', 2027-01-02): callers fall back to
        # mileposts or the agency's own sentence
        i, j = closest(ends[0]), closest(ends[1])
        if i is None or j is None:
            return ""
        if i != j:
            return " to ".join(_short(places[k][0]) for k in sorted((i, j)))
        return f"near {_short(places[i][0])}"  # both ends near one place
    elif len(ends) == 2 and len(x["at"]) == 2 and km(*ends[0], *ends[1]) > LONG_KM:
        # a long closure is named by its two ends: the page's place near an end, else Caltrans's own name for that end; never by the
        # place nearest its middle (US 395 read 'closed near Crestview' on 2027-01-02 for Gorge Road, north of Bishop, to Bridgeport)
        named = []
        for n, (a, own) in enumerate(zip(ends, (x["from"], x["to"]))):
            i = closest(a)
            named.append((closest(a, None), n, _short(places[i][0]) if i is not None else own))
        if len({w.lower() for *_, w in named}) == 2 and all(w for *_, w in named):
            return " to ".join(w for *_, w in sorted(named))
        if not all(w for *_, w in named):
            return ""  # an end we can't name: no place at all beats a wrong one
    i = closest((sum(a[0] for a in ends) / len(ends), sum(a[1] for a in ends) / len(ends)))
    return f"near {_short(places[i][0])}" if i is not None else ""


def _short(name):
    return re.sub(r" \([^()]*\)$", "", name)


def winter(x):
    """A seasonal gate (Monitor Pass, the road past Mammoth Mountain): closed every winter, so not what a road page leads with."""
    return x["rank"] == 0 and bool(re.search(r"winter closure", x["work"], re.I))


def road_label(found):
    """'I-80 closed eastbound near Kingvale', 'US 50 closed in 2 places', 'I-80 and US 50 closed in places', or None."""
    spots = {}
    for x in (found or {}).get("now", []):
        if x["rank"] == 0 and not winter(x):
            spots.setdefault((x["road"], x["near"]), []).append(x["dirs"])
    if not spots:
        return None
    roads = list(dict.fromkeys(r for r, _ in spots))
    ways = [w for x in spots.values() for w in x]
    dirs = {d for w in ways for d in w}
    way = f" {min(dirs)}" if len(dirs) == 1 and all(ways) else ""
    if len(spots) == 1:
        (road, at), = spots
        return f"{road} closed{way}" + (f" {at}" if at.startswith("near") else f", {at}" if at else "")
    if len(roads) == 1:
        return f"{roads[0]} closed{way} in {len(spots)} places"
    return (" and ".join(roads) if len(roads) == 2 else f"{len(roads)} roads") + " closed in places"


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
