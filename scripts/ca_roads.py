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
                            "chains": [those with a chain rule for every vehicle (CHAINS)],
                            "elsewhere": [closing statements on the same highway that name none of the pass's places]} or None
  on_road(d, specs, now) -> the same over the highways of a California road page (config corridors.json "ca_roads"), with
                            "winter": its closures "for the winter" (the lane closure list names those gates already),
                            "some": its closures to some vehicles only (trucks towing doubles), which never close the road
"""
import html as htmllib
import re
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

PT = ZoneInfo("America/Los_Angeles")  # Caltrans's start stamps are local time
URL = "https://roads.dot.ca.gov/roadscell.php?roadnumber={nums}"
OLD = timedelta(hours=2)  # Caltrans rewrites the page every few minutes (10:17 PM, then 10:20 PM on 2026-12-21); one this old is not "now"
MONTHS = {m: i for i, m in enumerate(("january", "february", "march", "april", "may", "june", "july", "august", "september",
                                      "october", "november", "december"), 1)}
BOILER = re.compile(r"^please research chain control locations|^no traffic restrictions are reported", re.I)
WAY = re.compile(r"^\*\*\s*for (north|south|east|west)bound traffic:?\s*", re.I)
# The road itself is closed: Caltrans starts such a statement with "Is closed" (the highway is the subject), or names a direction
# of traffic. A lane, ramp, connector, rest area or a closure at set hours each night is not "the road is closed now".
SHUT = re.compile(r"^(?:(?:I|US|SR) \d+ )?(?:(?:north|south|east|west)bound (?:traffic |lanes )?|all lanes |both directions )?(?:is|are) closed\b", re.I)
WINTER = re.compile(r"\bfor the winter\b|\bwinter closure\b", re.I)  # Monitor Pass, SR 203 past Mammoth: closed all season
# Closed to a class of vehicles only ("Is closed to westbound single drive axle tractor-semitrailers towing double trailers at 5 mi
# west of Reno /at Mogul/", I-80 on 2026-12-27): cars still go, so it is never "I-80 closed westbound". Strict: the words right
# after "closed to", up to the first place, reason or clause, must name vehicles and nothing that is all traffic; anything else
# (all traffic, westbound traffic, through traffic, the public, cars, "and to all other traffic") stays a closure.
# Caltrans also puts the direction after "closed": "Is closed eastbound to all tractor-semitrailer combinations from Applegate (Placer
# Co) to the Nevada State Line - Due to traction concerns" (I-80, 2026-12-31: Donner and the I-80 page read "I-80 closed").
SOME_TO = re.compile(r"^(?:(?:I|US|SR) \d+ )?(?:(?:north|south|east|west)bound (?:traffic |lanes )?)?(?:is|are) closed "
                     r"(?:(?:north|south|east|west)bound )?to (.*)", re.I)
SOME_STOP = re.compile(r" - |\b(?:from|at|between|due|because|near|of|until|for|in|on|while)\b|[;.:(]", re.I)  # commas: some_what()
LIST_VERB = re.compile(r"\b(?:is|are|was|were|be|being|been|will|use|expect|turned|diverted|detoured|held|escorted)\b", re.I)
SOME_CLASS = re.compile(r"\b(?:trucks?|tractors?|tractor-semitrailers?|semi-?trailers?|semis|trailers?|towing|doubles|commercial|rvs?|"
                        r"motorhomes?|buses|oversized?|high[- ]profile|big rigs?|campers?|axles?)\b", re.I)
SOME_ALL = re.compile(r"traffic|motorists?|public|travel|vehicular|motor vehicles|passenger|cars?\b|autos?|other|emergency|everyone|everybody|everything|anyone|anybody|"
                      r"\bbut\b|including|\bevery|\bany\b|users|drivers|both directions|bound and|except|non-|local|residents|pedestrians", re.I)
# All traffic stopped in a later clause of the same statement ("Is closed to trucks - Traffic is being held at Kingvale"; reviewer P3
# 2026-12-31): the road is shut to cars too, the safer reading, as with the comma form in some_what(). The clause must start with
# the traffic itself, so "- Single drive axle tractor-semitrailers towing doubles are being turned around" (Mogul) stays some-vehicles.
HELD_ALL = re.compile(r"(?:^|\s-\s|[;.,]\s*)(?:and\s+)?(?:all\s+)?(?:(?:north|south|east|west)bound\s+(?:and\s+(?:north|south|east|west)bound\s+)?)?"
                      r"(?:through\s+|passenger\s+)?(?P<who>traffic|motorists|vehicles)\s+(?:in\s+both\s+directions\s+)?"
                      r"(?:is|are|will)\s+(?:currently\s+|now\s+)?(?:being\s+|be\s+)?(?:held|stopped|turned around|diverted|detoured)\b"
                      r"(?P<rest>[^;.]*)", re.I)
# A short controlled hold ("Traffic is being held intermittently for avalanche control", "held for up to 30 minutes") is a delay,
# not a closure (reviewer P3 2026-12-31): the statement stays a closure to its class only.
HELD_SHORT = re.compile(r"\bintermittent(?:ly)?\b|\bperiodic(?:ally)?\b|\bbriefly\b|\bintervals?\b|\bat a time\b|"
                        r"\b\d+\s*(?:-\s*)?(?:min|mins|minutes?|hrs?|hours?)\b|\b(?:an?|one|half an) hour\b", re.I)


def held_all(rest, what):
    """All traffic stopped in a later clause, not for a short hold; a bare 'Vehicles' after 'closed to vehicles towing ...' is that
    class again."""
    for m in HELD_ALL.finditer(rest):
        a, b = rest.rfind(" - ", 0, m.start() + 1), rest.find(" - ", m.end())
        clause = rest[a + 1 if a >= 0 else 0:b if b >= 0 else len(rest)]  # the whole ' - ' part: 'mi.' cuts m, not the clause
        if HELD_SHORT.search(re.split(r",\s*(?=[a-z]+ (?:delays?|traffic))", clause, 1)[0]):
            continue
        if m.group("who").lower() == "vehicles" and re.search(r"\bvehicles?\b", what, re.I) and not re.search(r"\b(?:all|passenger)\s+vehicles", m.group(0), re.I):
            continue
        return True
    return False


# "vehicles" counts as a class only with a class word before it ("commercial vehicles") or "towing"/"pulling" after it
SOME_VEH = re.compile(r"\b(?:commercial|oversized?|high[- ]profile|recreational|heavy|large) vehicles?\b|\bvehicles? (?:towing|pulling)\b", re.I)
# A chain rule for every vehicle in Caltrans's highway text: "Chains or snow tires are required from ..." (R-1), "Chains are required on
# all vehicles except 4-wheel-drive vehicles with snow tires on all 4 wheels from ..." (R-2), "Chains are required on all vehicles ..."
# (R-3). Fredonyer, 2026-12-28 6:02 AM: "Chains or snow tires are required from 5.1 mi west of Susanville to 3 mi west of the Jct of
# US 395" while the chain-control checkpoints said "No chain controls are in effect at this time" and the page "None reported".
# Strict: a rule for trucks or trailers only, or any other wording, is still quoted on the page but never answers "Do I need chains?".
CHAINS = re.compile(r"^(?:(?:I|US|SR) \d+ )?(?:(?:north|south|east|west)bound (?:traffic )?)?(?:chains or snow tires are required|"
                    r"chains are required on all vehicles\b(?! (?:over|rated|towing|pulling|weighing|with)\b))", re.I)
NOT_NOW = re.compile(r"\b(?!24 hrs)\d{4} hrs\b|\beach (?:night|morning|day|evening)\b|\bnightly\b|\bconnector\b|\bramps?\b|\brest area\b|\bvista point\b",
                     re.I)
# Caltrans stamps when a storm closure began: "Is closed from Colfax (Placer Co) to the Nevada State line at 1332 hrs on 12/31/26 -
# Due to spinouts" (I-80, 2026-12-31). NOT_NOW read "1332 hrs" as a closure at set hours, so the Lake Tahoe and I-80 road pages and
# Donner never said I-80 was closed by it. A start stamp is not set hours: it is left out before NOT_NOW and stretch() look, and a
# stamp later than Caltrans's own "as of" time is a closure still to come, never "closed now" (on_pass()).
STARTED = re.compile(r",?\s+(?:at|since|as of) (\d{2})(\d{2}) ?hrs,? on (\d{1,2})[/-](\d{1,2})[/-](\d{4}|\d{2})\b", re.I)
# a second date or stamp right after it ("at 2200 hrs on 12/30/26 and 12/31/26"): set days, not a start (reviewer P3 2026-12-31)
STAMP_MORE = re.compile(r"^\s*(?:,|and|or|to|through|thru|until|-)\s*(?:on\s+|at\s+)?(?:\d{1,2}[/-]\d{1,2}\b|\d{4} ?hrs\b)", re.I)


def _stamp(said):
    """The one start stamp we can place: (match, datetime without zone) or None. Two stamps, a stamp followed by another date, or a
    time or date that does not exist ('2475 hrs', '13/40/26') is none: the statement then keeps its 'hrs' and NOT_NOW reads it as
    set hours, never as 'closed now' from a time we cannot place (unknown beats a guess)."""
    found = list(STARTED.finditer(said))
    if len(found) != 1 or STAMP_MORE.match(said[found[0].end():]):
        return None
    hh, mm, mo, dd, yy = (int(g) for g in found[0].groups())
    try:
        return found[0], datetime(yy + 2000 if yy < 100 else yy, mo, dd, hh, mm)
    except ValueError:
        return None


def unstamped(said):
    """The statement without Caltrans's start stamp ('... State line at 1332 hrs on 12/31/26 - Due to ...' -> '... State line - Due
    to ...'); unchanged when _stamp() finds none it can place."""
    got = _stamp(said)
    return said[:got[0].start()] + said[got[0].end():] if got else said


def started(x, tz):
    """When the statement says the closure began (its start stamp, Caltrans's local time), or None."""
    got = _stamp(x["said"])
    return got[1].replace(tzinfo=tz) if got else None


def later(x, t):
    """A start stamp more than 10 minutes after Caltrans's own time t: a closure or rule still to come, never 'now'."""
    s = started(x, PT)
    return bool(s and s - t > timedelta(minutes=10))


# A start stamp whose date or time we cannot place (US 395, 2027-01-01 ~19:10 PST: 'Is closed from 11 mi north of Bishop (Inyo Co)
# to the Jct of SR 182 /in Bridgeport/ (Mono Co) at 1530 hrs on 1/127 - Due to snow'): STARTED needs three date parts, so NOT_NOW read
# '1530 hrs' as set hours and the US 395 road page never showed Caltrans's closure at all. It has the stamp's shape, not set hours,
# but no start we can place: never 'closed now' from it (unknown beats a guess), never silence either: quoted as a closure whose
# start time we can't read, like `later`.
UNDATED = re.compile(r",?\s+(?:at|since|as of) \d{3,4} ?hrs,? on [\d/-]*\d", re.I)


def undated(x):
    """A closing statement whose one start stamp we cannot place ('at 1530 hrs on 1/127'); not one at set hours, a winter gate, or
    one to some vehicles only."""
    said = x["said"]
    if _stamp(said) or winter(x) or shut(x):  # shut already ('at 1530hrs on 1/127' escapes NOT_NOW): never both (reviewer P2)
        return False
    found = list(UNDATED.finditer(said))
    if len(found) != 1 or STAMP_MORE.match(said[found[0].end():]):
        return False
    return shut(dict(x, said=said[:found[0].start()] + said[found[0].end():]))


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
    """True when the statement says the road itself is closed now (not a lane, a ramp, a closure at set hours, or one to some
    vehicles only)."""
    return bool(SHUT.match(x["said"])) and not NOT_NOW.search(unstamped(x["said"])) and not some(x)


def some_what(rest):
    """The words after "closed to", up to the first place, reason or clause. A comma list of vehicles stays whole ("trucks, cars
    and buses" is every car too, reviewer P3 2026-12-27), and any comma part naming all traffic counts ("trucks, and to all
    westbound traffic", "trucks, traffic is being held": a closure, the safer reading). Other parts ("5 mi west") are left out."""
    parts = SOME_STOP.split(rest, 1)[0].split(",")
    what = parts[0]
    for part in parts[1:]:
        first = " ".join(re.sub(r"^\s*(?:and|or|&)\s+(?:to\s+)?", "", part).split()[:3])
        if SOME_ALL.search(part) or re.search(r"\bvehicles?\b", SOME_VEH.sub(" ", part), re.I) or (not LIST_VERB.search(part) and (SOME_CLASS.search(first) or re.search(r"\bvehicles?\b", first, re.I))):
            what += "," + part
    return what


def some(x):
    """Closed now to a class of vehicles only (trucks towing doubles, vehicles towing trailers): the road is open to the rest."""
    m = SOME_TO.match(x["said"])
    if not m or NOT_NOW.search(unstamped(x["said"])) or held_all(m.group(1), SOME_STOP.split(m.group(1), 1)[0]):
        return False
    what = some_what(m.group(1))
    bare = re.search(r"\bvehicles?\b", SOME_VEH.sub(" ", what), re.I)  # "vehicles and trucks": every vehicle
    # Caltrans writes vehicle classes in lower case (mixed-case text, read 2026-12-27); a capitalised one is a place ("Is closed
    # to Commercial Row"), so a closure. Were Caltrans to write in capitals again, every "closed to" would read as a closure.
    cls = any(w.group(0)[0].islower() or re.fullmatch(r"RVs?", w.group(0)) for w in SOME_CLASS.finditer(what))
    return cls and not SOME_ALL.search(what) and not bare


def winter(x):
    """A closure for the whole winter (a gate shut until spring), not one a storm or a crash brought."""
    return bool(WINTER.search(x["said"]))


def chains(x):
    """A chain rule for every vehicle (CHAINS), not a rule at set hours."""
    return bool(CHAINS.search(x["said"])) and not NOT_NOW.search(unstamped(x["said"]))


def names(x, words):
    """Does the statement name one of the pass's places? '*' = every statement on this highway is on the pass's stretch."""
    return "*" in words or any(re.search(r"\b" + re.escape(w) + r"\b", x["said"], re.I) for w in words)


OFFSET = re.compile(r"^\s*(?:the\s+)?(\d+(?:\.\d+)?)\s*mi\s+(?:north|south|east|west)\s+of\b", re.I)
SIDE_MI = 15  # an end 'N mi north of X' stays on X's side only while N is under this; config "sides" places are 25+ mi from the summit


def spans(x, sides):
    """Does a 'from A to B' statement run over the pass with neither end one of its places? config ca_roads "sides": two lists of
    places, one each side of the pass beyond its own stretch (Deadman Summit: Bishop ... / Bridgeport ...). Live 2027-01-01: US 395
    'Is closed from 11 mi north of Bishop to the Jct of SR 182 /in Bridgeport/' shut Deadman Summit, whose page called it 'elsewhere'.
    An end that names both sides, or lies 15+ mi off its place, is no side: the statement stays 'elsewhere' (quoted, never hidden)."""
    if not sides or len(sides) != 2:
        return False
    head = re.split(r"\s+-\s", unstamped(x["said"]), maxsplit=1)[0]  # the closure itself, never the advice after ' - '
    m = re.search(r"\bfrom (.+?) to (.+?)$", head)
    if not m:
        return False
    def side(end):
        o = OFFSET.match(end)
        if (o and float(o.group(1)) >= SIDE_MI) or (not o and re.search(r"\d+(?:\.\d+)?\s*(?:mi|miles?)\b", end, re.I)):
            return None  # far off its place, or a distance in words we don't read ('approximately 20 mi north of')
        hit = {i for i, words in enumerate(sides) if any(re.search(r"\b" + re.escape(w) + r"\b", end, re.I) for w in words)}
        return hit.pop() if len(hit) == 1 else None
    a, b = side(m.group(1)), side(m.group(2))
    return a is not None and b is not None and a != b


def on_pass(d, spec, now):
    """Caltrans's statements for this pass's stretch (config passes.json "ca_roads": {"hwy": "I 80", "words": [place names]}).
    None when the text did not load, does not list the highway, or is older than OLD."""
    if not d or not d.get("t") or spec["hwy"] not in d.get("roads", {}):
        return None
    t = datetime.fromtimestamp(d["t"], timezone.utc)
    if now - t > OLD or t - now > timedelta(minutes=10):
        return None
    rows = d["roads"][spec["hwy"]]
    said = [x for x in rows if names(x, spec["words"]) or spans(x, spec.get("sides"))]
    # a closure elsewhere on the highway: the page then never says the report "names none", since our place names could miss one.
    # A gate shut for the winter elsewhere (Monitor Pass on SR 89, read on Snowmans Hill's page all December) is not news there.
    # a start stamp after Caltrans's own time is a closure or rule still to come: never shut, chains or some-vehicles now
    return {"t": t, "said": said, "shut": [x for x in said if shut(x) and not later(x, t)], "hwy": spec["hwy"],
            "chains": [x for x in said if chains(x) and not later(x, t)], "some": [x for x in said if some(x) and not later(x, t)],
            "elsewhere": [x for x in rows if shut(x) and not later(x, t) and not winter(x) and x not in said],
            # never "names no closure" while Caltrans lists one stamped later than its own time (reviewer P2 2026-12-31): quoted instead
            "later": [x for x in rows if shut(x) and later(x, t) and not winter(x)],
            "undated": [x for x in rows if undated(x)]}  # start stamp we cannot place: quoted, never 'closed now' or 'none


def on_road(d, specs, now):
    """on_pass() over every highway of a road page; each statement carries its "hwy". None unless every highway loaded and is fresh."""
    got = [on_pass(d, s, now) for s in specs or ()]
    if not got or not all(got):
        return None
    def every(k):
        return [dict(x, hwy=g["hwy"]) for g in got for x in g[k]]
    closing = every("shut")
    return {"t": min(g["t"] for g in got), "said": every("said"), "hwys": [g["hwy"] for g in got],
            "shut": [x for x in closing if not winter(x)], "winter": [x for x in closing if winter(x)], "elsewhere": every("elsewhere"),
            "some": every("some"), "later": every("later"), "undated": every("undated")}


def route(hwy):
    """'I 80' -> 'I-80'; 'US 50' and 'SR 89' as they are (the names our pages use)."""
    return re.sub(r"^I (\d)", r"I-\1", hwy)


def stretch(x):
    """'Colfax to the Nevada State Line' from 'Is closed from Colfax (Placer Co) to the Nevada State Line - Due to spin outs', or ''."""
    m = re.search(r"\bfrom (.+?) to (.+?)(?:\s+-\s|$)", unstamped(x["said"]))
    if not m or re.search(r"\bhrs\b", m.group(1)):
        return ""
    tidy = [re.sub(r"\s+", " ", re.sub(r"/([^/]+)/", r"(\1)", re.sub(r"\s*\([^()]*\bCo\)", "", g))).strip() for g in m.groups()]
    return f"{tidy[0]} to {tidy[1]}" if all(tidy) and len(tidy[0]) + len(tidy[1]) <= 90 else ""


def said_way(said):
    """'east' from 'Eastbound traffic is closed ...' or 'Is closed eastbound from A to B' (Caltrans puts the direction either side), else ''."""
    m = re.match(r"^(?:(?:I|US|SR) \d+ )?(?:(north|south|east|west)bound|(?:is|are) closed (north|south|east|west)bound\b)", said, re.I)
    if not m or len(re.findall(r"(?:north|south|east|west)bound|\bboth\b", said, re.I)) > 1:
        return ""  # 'eastbound and westbound', 'westbound/eastbound', '... and westbound from C to D', 'in both directions': no one way
    return (m.group(1) or m.group(2)).lower()


def road_label(found):
    """A road page's headline from Caltrans's highway text: 'I-80 closed eastbound, Colfax to the Nevada State Line',
    'US 50 closed in 2 places', 'I-80 and US 50 closed in places', or ''. Closures for the winter never give it."""
    rows = (found or {}).get("shut") or []
    if not rows:
        return ""
    roads = list(dict.fromkeys(route(x["hwy"]) for x in rows))
    if len(rows) == 1:
        x = rows[0]
        m = said_way(x["said"])
        way = x["way"] or (m + "bound" if m else "")
        at = stretch(x)
        return f"{roads[0]} closed" + (f" {way}" if way else "") + (f", {at}" if at else "")
    if len(roads) == 1:
        return f"{roads[0]} closed in {len(rows)} places"
    return (" and ".join(roads) if len(roads) == 2 else f"{len(roads)} roads") + " closed in places"


def label(found, route):
    """'I-80 closed eastbound' / 'I-80 closed' from the first closing statement, or ''."""
    if not found or not found["shut"]:
        return ""
    ways = sorted({x["way"] for x in found["shut"]})
    way = ways[0] if len(ways) == 1 and ways[0] else ""
    m = said_way(found["shut"][0]["said"]) if not way else None
    way = way or (m + "bound" if m and len(found["shut"]) == 1 else "")
    return f"{route} closed" + (f" {way}" if way else "")
