#!/usr/bin/env python3
"""Caltrans's highway conditions text (roads.dot.ca.gov, OWNER D41 yes 2026-12-21): what Caltrans writes for each highway, area by
area, with the time it was written ("the latest reported as of Monday, December 21st, 2026 at 10:17 PM").

Why: storm closures ("Is closed from Colfax to the Nevada State Line - Due to spin outs") are written here first. The chain-control
feed has no closures, and the lane closure list (closures.py) holds roadwork; until now a California pass page could only say "A
sudden storm or crash closure may not be on it: check QuickMap."

One request per check for every highway we need (roadscell.php?roadnumber=80,50,...; ~8 KB). Caltrans: information on its site is
"considered in the public domain" (Conditions of Use, dated July 19, 2021, read 2026-12-22); roads.dot.ca.gov has no robots.txt
(404, 2026-12-22). We quote Caltrans word for word with its time and never add to it.

  parse(html, tz) -> {"t": epoch of Caltrans's "as of" time, "n": highways in the answer, "roads": {"I 80": [statement, ...]}}
  statement: {"area": "IN THE NORTHERN CALIFORNIA AREA & SIERRA NEVADA", "way": "eastbound" | "", "said": "Chains are required ..."}
  on_pass(d, spec, now) -> {"t", "said": [statements on this pass's stretch], "shut": [those that close the road],
                            "elsewhere": [closing statements on the same highway that name none of the pass's places]} or None
"""
import html as htmllib
import re
from datetime import datetime, timedelta, timezone

URL = "https://roads.dot.ca.gov/roadscell.php?roadnumber={nums}"
OLD = timedelta(hours=2)  # Caltrans rewrites the page every few minutes (10:17 PM, then 10:20 PM on 2026-12-21); one this old is not "now"
MONTHS = {m: i for i, m in enumerate(("january", "february", "march", "april", "may", "june", "july", "august", "september",
                                      "october", "november", "december"), 1)}
BOILER = re.compile(r"^please research chain control locations|^no traffic restrictions are reported", re.I)
WAY = re.compile(r"^\*\*\s*for (north|south|east|west)bound traffic:?\s*", re.I)
# The road itself is closed: Caltrans starts such a statement with "Is closed" (the highway is the subject), or names a direction
# of traffic. A lane, ramp, connector, rest area or a closure at set hours each night is not "the road is closed now".
SHUT = re.compile(r"^(?:(?:I|US|SR) \d+ )?(?:(?:north|south|east|west)bound (?:traffic |lanes )?|all lanes |both directions )?(?:is|are) closed\b", re.I)
NOT_NOW = re.compile(r"\b(?!24 hrs)\d{4} hrs\b|\beach (?:night|morning|day|evening)\b|\bnightly\b|\bconnector\b|\bramps?\b|\brest area\b|\bvista point\b",
                     re.I)


def nums(hwys):
    """'I 80', 'US 50', 'SR 267' -> '80,50,267' for the request."""
    return ",".join(sorted({re.sub(r"\D", "", h) for h in hwys}, key=int))


def _text(s):
    s = re.sub(r"<br\s*/?>", " ", s, flags=re.I)
    return re.sub(r"\s+", " ", htmllib.unescape(re.sub(r"<[^>]+>", " ", s))).strip()


def as_of(page, tz):
    """Caltrans's own time on the page, as an epoch, or 0 when it is not there."""
    m = re.search(r"as of \w+, (\w+) (\d+)\w*, (\d{4}) at (\d{1,2}):(\d\d) ([AP]M)", page)
    if not m or m.group(1).lower() not in MONTHS:
        return 0
    h = int(m.group(4)) % 12 + (12 if m.group(6) == "PM" else 0)
    return datetime(int(m.group(3)), MONTHS[m.group(1).lower()], int(m.group(2)), h, int(m.group(5)), tzinfo=tz).timestamp()


def parse(page, tz):
    if isinstance(page, bytes):
        page = page.decode("utf-8", "replace")
    page = re.sub(r"<!--.*?-->", "", page, flags=re.S)
    roads = {}
    parts = re.split(r"<h3>(.*?)</h3>", page, flags=re.S)
    for name, body in zip(parts[1::2], parts[2::2]):
        name, out, area, way = _text(name), [], "", ""
        for p in re.findall(r"<p>(.*?)</p>", body, flags=re.S):
            if m := re.match(r"\s*<strong>\s*\[(.*?)\]\s*</strong>", p, flags=re.S):
                area, way, p = _text(m.group(1)), "", p[m.end():]
            said = _text(p)
            if m := WAY.match(said):
                way, said = m.group(1).lower() + "bound", said[m.end():]
            if said and not BOILER.match(said):
                out.append({"area": area, "way": way, "said": said})
        roads[name] = out
    return {"t": as_of(page, tz), "n": len(roads), "roads": roads}


def shut(x):
    """True when the statement says the road itself is closed now (not a lane, a ramp, or a closure at set hours)."""
    return bool(SHUT.match(x["said"])) and not NOT_NOW.search(x["said"])


def names(x, words):
    """Does the statement name one of the pass's places? '*' = every statement on this highway is on the pass's stretch."""
    return "*" in words or any(re.search(r"\b" + re.escape(w) + r"\b", x["said"], re.I) for w in words)


def on_pass(d, spec, now):
    """Caltrans's statements for this pass's stretch (config passes.json "ca_roads": {"hwy": "I 80", "words": [place names]}).
    None when the text did not load, does not list the highway, or is older than OLD."""
    if not d or not d.get("t") or spec["hwy"] not in d.get("roads", {}):
        return None
    t = datetime.fromtimestamp(d["t"], timezone.utc)
    if now - t > OLD or t - now > timedelta(minutes=10):
        return None
    rows = d["roads"][spec["hwy"]]
    said = [x for x in rows if names(x, spec["words"])]
    # a closure elsewhere on the highway: the page then never says the report "names none", since our place names could miss one
    return {"t": t, "said": said, "shut": [x for x in said if shut(x)], "hwy": spec["hwy"],
            "elsewhere": [x for x in rows if shut(x) and x not in said]}


def label(found, route):
    """'I-80 closed eastbound' / 'I-80 closed' from the first closing statement, or ''."""
    if not found or not found["shut"]:
        return ""
    ways = sorted({x["way"] for x in found["shut"]})
    way = ways[0] if len(ways) == 1 and ways[0] else ""
    m = re.match(r"^(north|south|east|west)bound", found["shut"][0]["said"], re.I) if not way else None
    way = way or (m.group(1).lower() + "bound" if m and len(found["shut"]) == 1 else "")
    return f"{route} closed" + (f" {way}" if way else "")
