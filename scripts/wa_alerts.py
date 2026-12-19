#!/usr/bin/env python3
"""WSDOT's road alerts (crashes, closures, avalanche work, construction) on the road over each Washington pass.

Why: "Is it open?" on the 9 Washington passes was answered from WSDOT's pass report alone, which a person writes a few times a day
(Snoqualmie's was 3 hours old in the 2026-12-18 storm). WSDOT posts crashes and closures in its Travel Center alerts, a public
layer we already fetch every run for /roads/i-90-washington/.

A row has a route, a direction, one point, WSDOT's sentence and a closed flag, but no milepost field: the place comes from the
mileposts in the sentence and from the point (config/wa-mileposts.json). Config per pass: "wsdot_road": {"mp": [from, to],
"from": place, "to": place}. What we say is never "open": only that neither source lists a closure.
"""
import html
import re
from datetime import timedelta

REPORT_CATS = ("Road Report", "Pass Report")  # road condition reports, not alerts
SKIP_CATS = ("Rest Area",)
PLANNED = ("Construction", "Maintenance")  # work with dates in its text, which may still lie ahead
SUMMIT_MI = 10  # a closure this near the summit closes the pass; further out the page says where the road is closed
POINT_KM = 3    # WSDOT's point must be this near the highway to place an alert by it
TOP_HOURS = 48  # an older crash or hazard is listed, but not at the top of a road page
LONG_MI = 8     # a longer closure is named by both its ends
WAYS = ("northbound", "southbound", "eastbound", "westbound")

_N = r"(\d{1,3}(?:\.\d+)?)"
_MP = re.compile(rf"\b(?:mile ?posts?|MP)\s*{_N}(?:\s*(?:-|\u2013|to|and|through)\s*(?:(?:mile ?post|MP)\s*)?{_N}"
                 r"(?!\s*(?::|a\.?m\b|p\.?m\b|lanes?\b|miles?\b|minutes?\b|hours?\b|feet\b|percent\b|inch)))?", re.I)
_SHUT = re.compile(r"\b(?:is|are|remains?|has been|have been) (?:now |currently |fully |completely )*(?:closed|blocked)\b|\ball (?:\w+ )?lanes\b[^.]*\b(?:closed|blocked)\b"
                   r"|\b(?:closed|blocked) (?:in|to|for) (?:both|all|through)\b|\b(?:road|highway|pass|roadway) closed\b", re.I)
_PART = re.compile(r"\b(?:ramp|exit|shoulder|rest area|sno-?park|parking|(?:left|right|center|middle|one|two|single|climbing|passing|turn|hov) lanes?)\b", re.I)

_RAMP_SHUT = re.compile(r"\bramps?\b(?:(?!\b(?:because|since|as|while|where|and|but|after)\b)[^.,;])*\bclos(?:ed|es?|ing)\b|\bramps?\b[^.,;]{0,40}\bblocked\b", re.I)
_WILL_SHUT = re.compile(r"\bwill (?:also |both |fully |completely |be )*clos(?:e|ed)\b|\bfull(?: \w+)? closures?\b", re.I)

_ROAD = re.compile(r"\b(?:I|US|SR|Highway|Interstate|State Route)[- ]?\d+\b", re.I)


def _key(road):
    return re.sub(r"\D", "", road)


def plain(s):
    """WSDOT's sentence without the HTML it sometimes carries ('<br/><br/>', '<a href=...>project webpage</a>')."""
    return " ".join(html.unescape(re.sub(r"<[^>]*>", "", re.sub(r"<\s*(?:br|/p|/li)\b[^>]*>", " ", s or "", flags=re.I))).split())


def nearest_mp(points, lat, lon, km):
    """Milepost of the highway point nearest to (lat, lon), or None when the highway is further than POINT_KM away."""
    if not lat or not lon or not points:
        return None
    d, mp = min((km(lat, lon, a, b), m) for m, a, b in points)
    return mp if d <= POINT_KM else None


def span(msg, at, route=""):
    """(low, high) milepost of an alert. Its sentence wins over its point when the two agree. Mileposts of another road (a detour,
    'SR 18 milepost 27') are left out."""
    found = []
    for m in _MP.finditer(msg):
        before = re.split(r"(?<=[a-z)\d])\.\s+", msg[:m.start()])[-1]
        roads = _ROAD.findall(before)
        if re.search(r"\bdetour", before, re.I) or (roads and route and not before.endswith("(") and _key(roads[-1]) != _key(route)):
            continue
        found += [float(x) for x in m.groups() if x]
    if route.startswith("I-"):  # exits are numbered by milepost: "closed from North Bend (exit 34) to Ellensburg (exit 106)"
        found += [float(n) for t in re.split(r"(?<=[a-z)\d])\.\s+", msg) if re.search(r"\bclosed\b", t, re.I) and not re.search(r"\bdetour|\buse\b", t, re.I)
                  for n in re.findall(r"(?:\(|\b(?:from|between|to|and) )exit (\d{1,3})\b", t, re.I)]
    if found and (at is None or any(abs(f - at) <= 10 for f in found)):
        return min(found), max(found)
    return (at, at) if at is not None else None


def says_shut(msg):
    """The sentence itself says the road is closed or fully blocked, not only a ramp, a lane or a shoulder."""
    return any(_SHUT.search(s) and not _PART.search(s) for s in re.split(r"(?<=[a-z)])\.\s+", msg))


def ramp_only(msg):
    """The sentence closes a ramp and never the road. The agency's closed flag is then quoted, never the headline."""
    return bool(_RAMP_SHUT.search(msg)) and not says_shut(msg)


def on_pass(p, rows, points, km, ref=None):
    """The alerts on this pass's stretch, closures first, then nearest to the summit. rows: build_site.wsdot_alert_rows()."""
    spec = p["wsdot_road"]
    ref = ref if ref is not None else nearest_mp(points, p["lat"], p["lon"], km)
    lo, hi = spec["mp"]
    out = []
    for r in rows:
        if r["cat"] in SKIP_CATS or (r["cat"] in REPORT_CATS and not r["closed"]):
            continue
        at = span(r["msg"], nearest_mp(points, r["lat"], r["lon"], km), p["route"])
        if not at or at[0] > hi or at[1] < lo:
            continue
        off = max(at[0] - ref, ref - at[1], 0)
        way = r["dir"].lower()
        out.append(dict(r, mp=at, off=off, way=way if way in WAYS else "", planned=r["type"] in PLANNED or r["cat"] in PLANNED or (r["closed"] and ramp_only(r["msg"]))))
    out.sort(key=lambda r: (not r["closed"], r["planned"], r["off"]))
    return {"rows": out, "ref": ref, "sides": tuple((p.get("webcam") or {}).get("sides", ("west", "east"))),
            "dot": "WSDOT", "report": "pass report", "anchor": (p.get("webcam") or {}).get("anchor") or "the summit", "name": p["name"].split(" (")[0], "route": p["route"],
            "road": f'{p["route"]} between {spec["from"]} and {spec["to"]}'}


def shut(found):
    """The alerts that close the road now: the agency's own closed flag, and not planned work, whose hours are in its text."""
    return [r for r in (found or {}).get("rows", []) if r["closed"] and not r["planned"]]


def maybe_shut(found):
    """Alerts about a closure that the agency does not flag as one now, or that is planned work, or (ODOT) a road open to some traffic
    only: quoted, never a "Closed" headline. ODOT's road work is left out unless flagged: its comments name side streets too. So is
    anything that Idaho 511's own schedule says is not in force now ("later")."""
    return [r for r in (found or {}).get("rows", []) if (r["closed"] and r["planned"])
            or (not r["closed"] and not r.get("later") and not ("hwy" in r and r["planned"]) and (r.get("limit") or says_shut(r["msg"])))]


def where(r, found):
    """'at the summit', 'over the summit', '22 mi east of the summit'."""
    lo, hi = r["mp"][0] - found["ref"], r["mp"][1] - found["ref"]
    if lo <= 1 and hi >= -1:
        return f"at {found['anchor']}" if hi - lo <= 2 else f"over {found['anchor']}"
    a, b = sorted((round(abs(lo)), round(abs(hi))))
    return (f"{b} mi" if a == b else f"{a} to {b} mi") + f" {found['sides'][0] if hi < 0 else found['sides'][1]} of {found['anchor']}"


def label(found):
    """'Closed', 'Closed eastbound', 'US 2 closed 20 mi east of Stevens Pass', or None. It names the pass: boards and other pages show it too."""
    full = shut(found)
    if not full:
        return None
    near = [r for r in full if r["off"] <= SUMMIT_MI]
    ways = {r["way"] for r in near or full}
    way = f" {min(ways)}" if len(ways) == 1 and "" not in ways else ""
    if near:
        return f"Closed{way}"
    return f"{found['route']} closed{way} {where(min(full, key=lambda r: r['off']), dict(found, anchor=found['name']))}"


def _joined(rows):
    """Closures that touch or overlap, as groups: agencies post one long closure in pieces and once per direction. Rows without
    mileposts stay alone. Pieces that only touch must close the same direction; two directions must share half of the longer one."""
    groups = []
    for r in sorted(rows, key=lambda r: (r["mps"] is None, r["mps"] or (0, 0))):
        new = {"rows": [r], "mps": r["mps"], "ways": {r["way"]}}
        while r["mps"]:
            def meets(g):
                if not g["mps"]:
                    return False
                (a, b), (x, y) = g["mps"], new["mps"]
                if g["ways"] == new["ways"]:
                    return max(a, x) - min(b, y) <= 1
                return min(b, y) - max(a, x) >= max(b - a, y - x) / 2
            g = next(filter(meets, groups), None)
            if not g:
                break
            groups.remove(g)
            new = {"rows": g["rows"] + new["rows"], "ways": g["ways"] | new["ways"],
                   "mps": (min(g["mps"][0], new["mps"][0]), max(g["mps"][1], new["mps"][1]))}
        groups.append(new)
    return [g["rows"] for g in groups]


def on_road(rows, now, spot):
    """Alerts on a road page's route whose mileposts run through the whole state (Washington, North Dakota), in the order given.
    Each row brings "ends": [(milepost or None, lat, lon)], one or two. spot(ends): 'near Easton', 'North Bend to Easton' or ''."""
    out = []
    for r in rows:
        mps = [m for m, *_ in r["ends"] if m is not None]
        place = spot(r["ends"])
        out.append(dict(r, mps=(min(mps), max(mps)) if mps else None, spot=place, at_words=", ".join(t for t in (r["way"], place) if t),
                        plans=not r["closed"] and any(_WILL_SHUT.search(s) and not _PART.search(s) for s in re.split(r"(?<=[a-z)])\.\s+", r["msg"])),
                        old=not (r["updated"] and now - r["updated"] <= timedelta(hours=TOP_HOURS))))
    for group in _joined(shut({"rows": out})):
        if len(group) > 1:  # one closure in the headline; each alert keeps its own place in the list
            ends = sorted((x for r in group for x in r["ends"]), key=lambda x: x[0])
            place = spot([ends[0], ends[-1]])
            for r in group:
                r["spot"] = place
    return out


def road_label(rows, route):
    """The same for a road page (on_road, or_incidents.on_road, id_events.on_road): 'I-84 closed eastbound, 3 miles east of Pendleton', 'I-84
    closed near Caldwell', 'I-84 closed in 2 places', or None."""
    spots = {}
    for r in shut({"rows": rows}):
        spots.setdefault(r["spot"], set()).add(r["way"])
    if not spots:
        return None
    if len(spots) > 1:
        return f"{route} closed in {len(spots)} places"
    (spot, ways), = spots.items()
    way = f" {min(ways)}" if len(ways) == 1 and "" not in ways else ""
    return f"{route} closed{way}" + (f" {spot}" if spot.startswith(("near ", "at ", "between ", "west of ", "east of ")) else f", {spot}" if spot else "")


def road_top(rows):
    """What a driver must see at the top of a road page: closures, then alerts that speak of one, then crashes and hazards of the last
    two days, the newest first."""
    found = {"rows": rows}
    first = shut(found)
    first += [r for r in maybe_shut(found) if r not in first]
    rest = [r for r in rows if r not in first and not (r["planned"] or r.get("later") or r.get("old"))]
    return first + sorted(rest, key=lambda r: r["updated"], reverse=True)
