#!/usr/bin/env python3
"""ODOT TripCheck incidents (crashes, closures, slides, road work) on the road over each Oregon pass.

Why: "Is it open?" on the 14 Oregon passes was answered only from ODOT's road and weather report, which describes the surface and
the chain rule of one stretch. ODOT posts crashes and closures in its Incidents feed (TripCheck API, same key and terms; read by
scripts/discover.py on 2026-12-18: 94 rows statewide).

A row has ODOT's highway number and mileposts (they restart on each state highway, so a place is always number + milepost), a
headline, free-text comments and an impact ("Closure", "Estimated delay under 20 minutes"). Config per pass: "odot_road":
{"hwy": {"016": [from, to]}, "at": the pass's milepost, "from": place, "to": place}. The rows this module returns have the same
keys as WSDOT's in wa_alerts.py, so both states share its rules and the same words on the page. Never "open": only that neither
source lists a closure.
"""
import re
from datetime import datetime, timedelta

import wa_alerts

CLOSED = ("4", "5", "8")  # impact-id: Closure, Seasonal Closure, Closure with Detour (8: not read until 2026-12-20)
INFO = "0"           # Informational Only
QUIET = ("0", "7")   # no delay worth naming
PLANNED = ("RW", "SP")  # road work, special events
INFO_DAYS = 7        # an "Informational Only" row ODOT has not touched for longer is left out (a September fire in December)
PASSING = ("VH", "WT", "CN", "LE")  # crashes, weather, congestion, police: over in hours or a few days
PASSING_DAYS = 3     # such a row (no closure) that ODOT has not touched for longer is left out ("Winter conditions are occurring", 3 weeks old)
TOP_HOURS = 48       # an older crash or hazard is listed, but not at the top of the page
NOT_ROAD = ("AL", "DR", "DV")  # alarms, drills, devices
SKIP_SUB = ("7", "195", "252", "535", "540")  # rest area, Amber alert, agency assist off the road, missing person, other
WAY = {"NB": "northbound", "SB": "southbound", "EB": "eastbound", "WB": "westbound"}
TYPES = {"CN": "Congestion", "DS": "Disaster", "MS": "Alert", "OB": "Hazard", "LE": "Police or other agency", "RW": "Road work",
         "SP": "Special event", "VH": "Vehicle incident", "WT": "Weather"}
SUBTYPES = {  # ODOT Incidents/Metadata, read 2026-12-18 (only the kinds that say more than the type)
    "60": "Air crash", "65": "Earthquake", "80": "Fire", "85": "Flood", "90": "Hazmat cleanup", "120": "Wildfire", "200": "Police activity",
    "248": "Wrong-way driver", "254": "Obstruction on the road", "255": "Road surface collapse", "257": "Sunken grade", "260": "Avalanche",
    "261": "Erosion", "265": "Hazardous debris", "270": "Landslide", "275": "Animal on the road", "285": "Downed power lines",
    "290": "Hazardous tree or vegetation", "295": "Rock fall", "300": "Utility pole down", "305": "High water", "310": "Pothole",
    "324": "Utility work", "325": "Road construction", "330": "Road maintenance", "336": "Bridge work", "370": "Crash", "375": "Crash",
    "380": "Hazmat", "385": "Spilled load", "390": "Vehicle fire", "395": "Tow of a hazard", "400": "Liquid spill", "405": "Disabled vehicle",
    "416": "Abandoned vehicle", "420": "Crash investigation", "425": "Poor visibility", "430": "Winter conditions",
    "435": "Debris flow warning", "440": "Flood warning", "445": "High wind warning", "450": "Ice warning", "460": "Bridge lift",
    "465": "Closure", "480": "Controlled burn", "530": "Chip seal"}
KEEP = ("incident-id", "event-type-id", "event-subtype-id", "update-time", "create-time", "is-active", "impact-id", "impact-desc",
        "headline", "comments")

_PRIVATE = re.compile(r"\(?\d{3}\)?[-. ]*\d{3}[-. ]\d{4}|\S+@\S+|\b[Cc]ontact(?:s|:| person| [A-Z][a-z]+ [A-Z])|(?i:\b(?:project|site|traffic) (?:manager|inspector|engineer|supervisor)\b|\bsuperintendent\b|\bforeman\b)")
_RAMP = re.compile(r"\bramps?\b|\bexit \d+\w? (?:is |will be )?closed", re.I)
# A closed exit with its direction ('Exit 62 WB closed', 'Exit 62 westbound is closed') read as 'Closed westbound' until 2027-01-01. It may be
# the exit or the highway that way: quoted as ODOT's alert, never the headline, unless other words close the road ('I-84 westbound closed').
_EXIT_WAY = re.compile(r"\bexit \d+\w? (?:[NSEW]B|(?:north|south|east|west)bound) (?:is |will be |has been |remains )?closed", re.I)
# A stretch between two exits is the highway, never a closed exit: 'Exit 216 to Exit 265 closed' read as a ramp (No closure reported) until the
# same day. 'Exit 62 and Exit 64 closed' (two exits) stays an exit closure; only 'between ... and ...' is a stretch.
_STRETCH = re.compile(r"\bbetween exits? \d+\w? and (?:exit )?\d+\w?|\bexits? \d+\w? ?(?:to|through|thru|-|\u2013|\u2014) ?(?:exit )?\d+\w?", re.I)


def exit_shut(msg):
    """'ramp' for a closed ramp or exit (not the highway), 'way' for a closed exit with its direction and no other closure words, else ''."""
    msg = _STRETCH.sub(" the stretch ", msg or "")
    if _RAMP.search(msg):
        return "ramp"
    if _EXIT_WAY.search(msg) and not _SHUT_LEFT.search(_EXIT_WAY.sub(" ", msg)):
        return "way"
    return ""


_CALM = re.compile(r"traffic impacts: no traffic impacts", re.I)  # long urban projects that ODOT itself says change nothing for drivers
_COND = re.compile(r"\bconditional\b", re.I)  # "Conditional Closure" (OR 204, 2026-12-21): "Local freight and passenger vehicles only"
_UNSURE = re.compile(r"\bunconfirmed\b", re.I)  # "An unconfirmed report of hazardous tree or vegetation has been received. Use caution"
_LIMIT = re.compile(r"\bclosed to (?:\w+ )?(?:commercial|truck|semi|vehicles|traffic)|\blocal traffic\b[^.]*\bonly\b|\bonly local traffic\b", re.I)


# ODOT's own words for one direction shut, in a row whose direction field is empty: "A crash has the WB lanes closed at Kelso Rd." (US 26,
# MP 21.1, 2026-12-31 17:08 PST; our headline said 'US 26 closed' while eastbound stayed open). "Westbound lanes are closed", "closed eastbound".
_W = r"(?:[NSEW]B|(?i:north|south|east|west)bound)"
_WAY_SHUT = re.compile(rf"\b(?:the |all )?({_W})(?: (?i:travel |through )?(?i:lanes|traffic|side))?(?: (?i:is|are|has been|have been|remains?)(?: (?i:now|currently|fully|completely))*)? (?i:closed|blocked)\b"
                       rf"|\b(?i:closed|closes|closing)(?: (?i:to|in the))? ({_W})\b")


_SHUT_LEFT = re.compile(r"\b(?:clos(?:ed|es|ing|ures?)|block(?:s|ed|ing)?|shut)\b", re.I)
_OVER_NOW = re.compile(r"\b(?:re-?opened|reopening|cleared|earlier|no longer)\b", re.I)


def shut_way(msg):
    """The one direction that ODOT's words say is closed, for a row that names none in its direction field; '' when the words name another
    direction anywhere (a detour, the other side slowed), both directions, or no direction next to 'closed'."""
    msg = msg or ""
    found = {next(w for w in wa_alerts.WAYS if w[0] == m[0].lower()) for x in _WAY_SHUT.finditer(msg) for m in x.groups() if m}
    if len(found) != 1 or wa_alerts._BOTH.search(msg) or len(wa_alerts._ways(msg)) != 1 or _OVER_NOW.search(msg):
        return ""
    # any other closure word: the road may be shut as well ("US 26 closed at MP 21. WB lanes closed at Kelso Rd." is 'Closed')
    return "" if _SHUT_LEFT.search(_WAY_SHUT.sub(" ", msg)) else found.pop()


def plain(s):
    """ODOT's free text without its markup, links, and any sentence that carries a phone number, an email address or a contact person."""
    s = re.sub(r"<!--.*?-->", " ", s or "", flags=re.S)
    s = re.sub(r"\[[^\]]*\]\([^)]*\)|https?://\S+", " ", s)
    s = wa_alerts.plain(s)
    return " ".join(t for t in re.split(r"(?<=[.!?])\s+", s) if t and not _PRIVATE.search(t))


def slim(data):
    """The feed as we keep it (collect.py): active rows, the fields the pages use, no geometry, no phone numbers."""
    out = []
    for r in data["incidents"]:
        if str(r.get("is-active")).lower() != "true":
            continue
        loc = r.get("location") or {}
        a, b = loc.get("start-location") or {}, loc.get("end-location") or {}
        row = {k: r.get(k) for k in KEEP}
        row.update(headline=plain(r.get("headline")), comments=plain(r.get("comments")))
        row["location"] = {"route-id": loc.get("route-id"), "hwy-id": loc.get("hwy-id"), "direction": loc.get("direction"),
                           "start-milepost": a.get("start-milepost"), "end-milepost": b.get("end-milepost"), "where": a.get("location-desc"),
                           "to": b.get("location-desc"), "at": [a.get("start-lat"), a.get("start-long")],
                           "at2": [b.get("end-lat"), b.get("end-long")]}
        row["off-road-only"] = bool((r.get("off-hwy-lanes") or {}).get("affected-lanes")) and not (r.get("travel-lanes") or {}).get("affected-lanes")
        lanes = {x.get("lane-type") for x in (r.get("travel-lanes") or {}).get("affected-lanes") or []}
        row["cross-street-only"] = bool(lanes) and lanes <= {"cross-street"}
        out.append(row)
    return {"updated": (data.get("organization-information") or {}).get("last-update-time"), "incidents": out}


def delay_rank(desc):
    """ODOT's estimated delay as a rank: 3 over 2 hours, 2 of 20 minutes to 2 hours, 1 under 20 minutes, 0 none named. A road page's top
    lists the longest delay first: on 2026-12-21 'minimal delay' at MP 64 stood above '20 minutes - 2 hours' at MP 66 because it was newer."""
    d = desc.lower()
    return 3 if re.search(r"over 2 hours", d) else 2 if re.search(r"20 minutes (?:to|-) ?2 hours", d) else 1 if re.search(r"under 20 minutes", d) else 0


def closes(impact, desc):
    """ODOT's impact says the road is closed: by its number, or by its name when the number is new to us (its API has no list of impacts)."""
    return impact in CLOSED or bool(re.search(r"\bclosure\b", desc, re.I) and not re.search(r"\b(?:lanes?|ramps?|shoulders?|partial)\b|\bno\b[^,]*\bclosure", desc, re.I))


def _num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def _time(s):
    try:
        t = datetime.fromisoformat(s)
        return t if t.tzinfo else None
    except (TypeError, ValueError):
        return None


def _town(s):
    """ODOT's 'I-84, 19 miles West of La Grande' -> '19 miles west of La Grande'; a crossing after a town is left out."""
    t = re.sub(r"^[^,]*,\s*", "", (s or "").strip())
    t = re.sub(r"\bIntersection with [^,]*?\b(US|ORE?|I-?)\s?(\d+)\b", lambda m: f"the {'I-' if m[1][0] == 'I' else {'ORE': 'OR '}.get(m[1], m[1] + ' ')}{m[2]} junction", t)
    t = re.sub(r",\s*(?:Intersection with .*|the \S+ ?\d+ junction)$", "", t)
    t = re.sub(r"\b(North|South|East|West)(?= of\b)", lambda m: m[0].lower(), t)
    return re.sub(r"^Intersection with ", "the junction with ", t)


def place(a, b=None):
    """'3 miles east of Pendleton', 'Pendleton to La Grande' (a long stretch, by town), 'near Portland', or ''."""
    a, b = _town(a), _town(b)
    if not b or a == b:
        return a
    a, b = (re.sub(r"^\d+ miles? \w+ of ", "", x) for x in (a, b))
    return f"near {a}" if a == b else f"{a} to {b}"


def rows(data, now):
    """Every incident that can matter to a driver, with wa_alerts' keys plus "hwy" (ODOT's number), "mps" (low, high milepost or None),
    "route", "at" (lat, lon) and "spot" (where, in ODOT's words)."""
    out = []
    for r in data.get("incidents") or []:
        kind, sub, impact = str(r.get("event-type-id")), str(r.get("event-subtype-id")), str(r.get("impact-id"))
        loc, up = r.get("location") or {}, _time(r.get("update-time"))
        desc = (r.get("impact-desc") or "").strip()
        closed = closes(impact, desc)
        if r.get("off-road-only") or (not closed and (kind in NOT_ROAD or sub in SKIP_SUB)) or re.match(r"rest area\b", r.get("headline") or "", re.I):
            continue
        most = INFO_DAYS if impact == INFO else PASSING_DAYS if kind in PASSING and not closed else None
        if most and not (up and now - up <= timedelta(days=most)):
            continue
        ms = [m for m in (_num(loc.get("start-milepost")), _num(loc.get("end-milepost"))) if m is not None]
        hwy = _num(loc.get("hwy-id"))
        ends = [loc.get("where"), loc.get("to")]
        if len(ms) == 2 and ms[0] > ms[1] and ends[1]:  # entered from the far end: "MP 58 to 85" needs its places in that order too (US 26, 2026-12-21)
            ends.reverse()
        msg = " ".join(re.sub(r"(?<![.!?])$", ".", t.strip()) for t in (r.get("headline"), r.get("comments")) if (t or "").strip())
        if wa_alerts.amenity_only(msg):  # 'The rest area is closed at this time', marked "Closure" (I-5 at MP 62.82, 2026-12-21): not the road
            continue
        exit_ = exit_shut(msg) if closed and not wa_alerts.says_shut(msg) else ""
        if exit_ == "ramp":  # a closed ramp is not a closed highway
            closed = False
        planned = kind in PLANNED or bool(closed and r.get("cross-street-only"))
        # ODOT marks a closure, but for some traffic only, or on a report it has not confirmed itself: quoted on the pages and boards, never
        # the "Closed" headline. On 2026-12-21 Tollgate said 'Closed' while ODOT let passenger vehicles through.
        marked = closed and not planned and bool(_COND.search(desc) or _UNSURE.search(msg) or exit_ == "way")
        way = str(loc.get("direction") or "").upper()  # "" = not stated (most rows), "BTH" = both
        way = WAY.get(way, "") if way else wa_alerts.one_way(msg) or (shut_way(msg) if closed else "")
        out.append({"cat": SUBTYPES.get(sub) or TYPES.get(kind, "Alert"), "type": kind, "msg": msg, "closed": closed and not marked, "marked": marked,
                    # planned: quoted, never the headline. Also a closure that ODOT marks on the crossing street alone (US 20 at OR 99W, 2026-12-18)
                    "planned": planned,
                    "way": wa_alerts.way_said(way, msg), "hwy": int(hwy) if hwy is not None else None, "mps": (min(ms), max(ms)) if ms else None, "updated": up,
                    "route": loc.get("route-id") or "", "at": loc.get("at") or [None, None], "at2": loc.get("at2") or [None, None], "spot": place(*ends),
                    "ends": ends,  # ODOT's place words, the lower milepost's first: join() names a closure posted in pieces by its outer ends
                    "calm": bool(_CALM.match(r.get("headline") or "")), "fresh": impact != INFO,
                    "impact": "" if impact in QUIET or not desc else "ODOT lists it as \u201c" + desc + "\u201d" if closed else desc[:1].lower() + desc[1:],
                    "limit": marked or bool(_LIMIT.search(msg)), "delay": delay_rank(desc)})
    return out


def on_pass(p, found_rows, now):
    """The incidents on this pass's stretch, in the shape of wa_alerts.on_pass(): closures first, then nearest to the summit."""
    spec, web = p["odot_road"], p.get("webcam") or {}
    ref, name = spec["at"], p["name"].split(" (")[0]
    sides = tuple(spec.get("sides") or web.get("sides", ("west", "east")))

    def carries_on(hwy, part, i):
        """The road goes on past this end of the stretch (we only stop looking there): not where ODOT's next highway number takes over
        (US 26 at the OR 35 junction), nor where the road itself ends ("ends")."""
        return not (any(int(k) != hwy and v[0] <= part[i] <= v[1] for k, v in spec["hwy"].items())
                    or any(x["end"] == sides[i] for x in spec.get("ends") or []))
    out = []
    for r in found_rows:
        part = next((v for k, v in spec["hwy"].items() if int(k) == r["hwy"]), None)
        if not part or not r["mps"] or r["mps"][0] > part[1] or r["mps"][1] < part[0]:
            continue
        if (own := spec.get("own")) and re.sub(r"\W", "", r["route"]) not in own + [""]:
            # ODOT numbers US 26 and OR 35 as one highway (026). On 2026-12-21 its US 26 closure "MP 44 to 62, divert to NB Hwy 35" made
            # Bennett Pass 'Closed', the detour itself. The other road's closure is quoted with its own mileposts, never this road's headline.
            if not r["closed"] and not r["marked"] and not wa_alerts.says_shut(r["msg"]):
                continue
            a, b = r["mps"]
            r = dict(r, closed=False, limit=True, place=f'on {re.sub(r"(?<=[A-Z])(?=[0-9])", " ", r["route"], count=1)} at ODOT\u2019s milepost{f" {a:g}" if a == b else f"s {a:g} to {b:g}"}')
        mp = (max(r["mps"][0], part[0]), min(r["mps"][1], part[1]))  # only the part of a long work zone that is on this road
        # how far it reaches in truth: US 26's closure to Warm Springs, MP 58 to 102.5, was "4 to 17 mi east" because our stretch ends there (2026-12-21)
        reach = tuple(r["mps"][i] if carries_on(r["hwy"], part, i) else mp[i] for i in (0, 1))
        out.append(dict(r, mp=mp, reach=reach, off=max(mp[0] - ref, ref - mp[1], 0),
                        old=not (r["updated"] and now - r["updated"] <= timedelta(hours=TOP_HOURS))))
    out.sort(key=lambda r: (not r["closed"], r["planned"], r["off"]))
    return {"rows": out, "ref": ref, "sides": sides, "dot": "ODOT",
            "anchor": web.get("anchor") or ("the summit" if p.get("summit", True) else name), "name": name, "route": p["route"],
            "report": "road report", "road": f'{p["route"]} between {spec["from"]} and {spec["to"]}'}


def shared(c, r):
    """The incident cut to the part of another route that this road page's route follows (corridors.json "odot_shared"), else None.

    ODOT lists a stretch with two route numbers under one of them: US 26 through Madras is only ever "US97" (highway 004)."""
    for s in c.get("odot_shared") or []:
        if r["hwy"] != int(s["hwy"]) or not r["mps"]:
            continue
        a, b = max(r["mps"][0], s["mp"][0]), min(r["mps"][1], s["mp"][1])
        if a < b or a == b and r["mps"][0] == r["mps"][1]:  # a work zone that ends where the shared part starts is not on it
            return dict(r, mps=(a, b), spot=s["spot"], shared=True)
    return None


def _whole(r):
    """Whether ODOT's words name both ends of this row: a point with its place, or a stretch with its "where" and its "to" (a stretch
    without a "to", or one rows() could not put in milepost order, names one end only)."""
    e = r.get("ends") or [None, None]
    return bool(e[0] and (e[1] or r["mps"][0] == r["mps"][1]))


def join(out):
    """One closure in the road page's headline (wa_alerts.road_label) when ODOT lists it as closures that overlap or touch on the same
    ODOT highway number, the same direction (wa_alerts._joined, as Washington's pages do): each row keeps its own place in the list
    (at_words), only "spot" changes. On 2027-01-01 ODOT had I-84 closed eastbound MP 304 to 374 (the OR 7 junction to Ontario) and a
    crash closure eastbound at MP 369 inside it: the page and the home board said 'I-84 closed eastbound in 2 places', not the 70 miles.
    A row that spans the whole group gives its place; else the outer ends' own words (place()). Only rows whose words name both their
    ends take part (_whole); rows cut to a shared route (shared()) never do: their mileposts are another road's. Mileposts restart per
    ODOT highway (US 26 is 026, 053, 041 ...), so rows of two highway numbers never join. Otherwise the places stay as they are."""
    by = {}
    for r in wa_alerts.shut({"rows": out}):
        if r["mps"] and not r.get("shared") and r.get("hwy") is not None:
            by.setdefault((r["hwy"], r["way"]), []).append(r)
    for rows_ in by.values():
        for group in wa_alerts._joined(rows_):
            if len(group) < 2 or not all(map(_whole, group)):
                continue
            lo, hi = min(r["mps"][0] for r in group), max(r["mps"][1] for r in group)
            wide = next((r for r in group if r["mps"][0] <= lo and r["mps"][1] >= hi), None)
            if wide:
                spot = wide["spot"]
            else:
                a, b = min(group, key=lambda r: r["mps"][0]), max(group, key=lambda r: r["mps"][1])
                spot = place(a["ends"][0], b["ends"][1] or b["ends"][0])
            if spot:
                for r in group:
                    r["spot"] = spot


def on_road(c, found_rows, now, same):
    """Every incident on a road page's route (corridors.json), matched by ODOT's route name or on a part shared with another route, in
    the page's order. Projects that ODOT says have no effect on traffic are left out."""
    i = 0 if c.get("order") == "south-north" else 1
    out = []
    for r in found_rows:
        r = r if same(r["route"], c["route"]) else shared(c, r)
        if r and (r["closed"] or not r["calm"]):
            mp = "" if not r["mps"] else f"MP {r['mps'][0]:g}" + (f" to {r['mps'][1]:g}" if r["mps"][1] != r["mps"][0] else "")
            out.append(dict(r, at_words=", ".join(t for t in (r["way"], mp, r["spot"]) if t),
                            old=not (r["fresh"] and r["updated"] and now - r["updated"] <= timedelta(hours=TOP_HOURS))))
    join(out)
    # by the end that comes first on the page: ODOT enters some stretches from the far end (US 26, MP 58 to 102.5, stood behind MP 95.8)
    return sorted(out, key=lambda r: min((x[i] for x in (r["at"], r["at2"]) if isinstance(x[i], (int, float)) and x[i]), default=0.0))
