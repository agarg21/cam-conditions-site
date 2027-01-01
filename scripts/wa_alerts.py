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
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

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
                   r"|\b(?:closed|blocked) (?:in|to|for) (?:both|all|through)\b|\b(?:road|highway|pass|roadway) closed\b"
                   # ODOT: "A crash has closed the road. Follow detour."
                   r"|\b(?:has|have) (?:now |fully |completely |temporarily )*(?:closed|blocked|shut down) (?:(?:the|this|entire|whole|(?:north|south|east|west)bound) )*"
                   r"(?:road|roadway|highway|freeway|interstate|pass|(?:I|US|SR|OR|ID)[- ]?\d+|(?:all|both)(?: \w+){0,2} (?:lanes|directions))\b", re.I)
# WSDOT's own form for a crash or a stuck vehicle: "Disabled vehicle on US 97 blocking northbound lanes at milepost 27" (Satus Pass,
# 2026-12-20, not flagged as a closure). "The right lane", "two lanes", a ramp or a shoulder is less than that.
_WAY = r"(?:north|south|east|west)bound"
_BLOCKS = re.compile(rf"(?<!not )(?<!partially )(?<!partly )(?<!longer )(?<!was )(?<!were )(?<!previously )\bblock(?:s|ed|ing) (?:(?:all|both|the|entire|whole) )*(?:{_WAY} (?:(?:and|&) {_WAY} )?)?"
                     r"(?:(?:travel|through) )?(?:lanes|directions|traffic|road|roadway|highway|freeway|interstate|pass)\b"
                     r"(?!(?:(?!\bnear\b)[^.,;]){0,40}\b(?:ramps?|shoulders?|(?:left|right|center|middle|one|two|single|climbing|passing|turn|hov) lanes?)\b)", re.I)
# The same without the word lanes: "Collision Blocking on US 97 northbound near Satus Pass" (2026-12-20). When it is less, WSDOT's form says so:
# "partially blocking on US 97", "blocking the shoulder on US 97".
_BLOCKS_ON = re.compile(rf"(?<!not )(?<!partially )(?<!partly )(?<!longer )(?<!was )(?<!were )(?<!previously )\bblock(?:s|ed|ing) on (?:the )?(?:{_WAY} )?(?:I|US|SR|OR|ID|Highway|Interstate|State Route)[- ]?\d+\b"
                        r"(?!(?:(?!\bnear\b)[^.,;]){0,40}\b(?:ramps?|shoulders?|(?:left|right|center|middle|one|two|single|climbing|passing|turn|hov) lanes?)\b)", re.I)
_LANE = re.compile(r"\b(?:ramps?|shoulders?|lanes?)\b", re.I)
_BLOCKED = re.compile(rf"\b(?:{_WAY}|both) lanes (?:(?:is|are|remain|have been) )?(?:now |currently |fully |completely )*(?:blocked|closed)\b", re.I)
_FEW = re.compile(r"\b(?:one|two|three|\d|left|right|center|middle|some|several|hov|turn|climbing|passing|of the) (?:\w+ )?$", re.I)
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
    return any(_SHUT.search(s) and not _PART.search(s) for s in re.split(r"(?<=[a-z)])\.\s+", msg)) or lanes_blocked(msg)


def lanes_blocked(msg):
    """The sentence says that every lane of at least one direction is blocked, and nothing in it says that this is over."""
    if _OVER.search(msg) or re.search(r"\b(?:has|have|is|are|been|now) cleared\b", msg, re.I):
        return False
    if any(not _LANE.search(re.split(r"[.;]\s", msg[:m.start()])[-1]) for m in _BLOCKS_ON.finditer(msg)):  # not "right lane blocking on I-90"
        return True
    return bool(_BLOCKS.search(msg)) or any(not _FEW.search(msg[:m.start()]) for m in _BLOCKED.finditer(msg))


_WHOLE = re.compile(rf"\b(?:both directions|all (?:{_WAY} |travel |through )?lanes|{_WAY} lanes|{_WAY}|the (?:entire |whole )?(?:road|roadway|highway|freeway|interstate|pass)|(?:I|US|SR)[- ]?\d+)\b[^.;]*$", re.I)
_HOURS = re.compile(r"\b(?:nightly|overnight|daily|each (?:night|day)|weekdays?|weekends?|(?:from|between) \d{1,2}(?::\d\d)? ?(?:[ap]\.?m|-|\u2013|to|and))\b", re.I)


_THING = re.compile(r"\b(?:stations?|scales?|access|areas?|lots?|buildings?|trails?|streets?|avenues?|frontage|connector|bridge to)\b", re.I)  # "The RV dump station for east and westbound is now closed"


def closed_words(msg, route):
    """The sentence of a WSDOT incident that closes the whole road, or one direction of it, right now, or ''. WSDOT does not always set its own closed flag:
    "Both directions at milepost 22 traffic is currently closed due to a collision. currently there is no estimated time of reopening."
    (SR 241, 2026-12-20, flag 0). Strict: "is closed" in so many words, read like a pass report (shuts_now), and nothing in the alert about
    hours, a reopening, a lane, a ramp or an exit. Anything else is quoted, never the headline."""
    if _OVER.search(msg) or _HOURS.search(msg) or re.search(r"\b(?:has|have|is|are|been|now) cleared\b", msg, re.I):
        return ""
    for x in SENTENCE.split(msg):
        if ((c := shuts_now(x, route)) and (m := _NOW.search(c)) and (a := _WHOLE.search(c[:m.start()])) and not _FEW.search(c[:a.start()])
                and not _THING.search(x[:_NOW.search(x).start()]) and not _PART.search(x)):
            return x
    return ""


def ramp_only(msg):
    """The sentence closes a ramp and never the road. The agency's closed flag is then quoted, never the headline."""
    return bool(_RAMP_SHUT.search(msg)) and not says_shut(msg)


_AMENITY = r"(?:safety )?rest areas?|welcome cent(?:er|re)s?|sno-?parks?|weigh stations?|ports? of entry|viewpoints?|visitor cent(?:er|re)s?"
_AMENITY_SHUT = re.compile(rf"\b(?:{_AMENITY})\b(?:\s+(?:and|&)\s+(?:the\s+)?(?:{_AMENITY}))?(?:\s+(?:at|on|near|for|in)\s+[^.;]{{0,40}}?)?\s+"
                           r"(?:(?:is|are|has been|have been|remains?|will remain)\s+)?(?:now\s+|currently\s+|temporarily\s+)?closed\b", re.I)


def amenity_only(msg):
    """What is closed is a rest area, a welcome center, a sno-park or a weigh station, never the road. ODOT marks such a row "Closure":
    on 2026-12-21 'The rest area is closed at this time' (I-5 southbound, MP 62.82, the Manzanita rest area) made I-5 Oregon, Sexton,
    Stage Road and Canyon Creek say 'I-5 closed southbound'. Strict: once the closed amenity is taken out, nothing else in the words may
    speak of a closure or a block, else the row stays as it was."""
    if not _AMENITY_SHUT.search(msg or ""):
        return False
    rest = _AMENITY_SHUT.sub(" ", msg)
    return not re.search(r"\bclos(?:ed|ing|ures?)\b|\bblock|\bimpassable\b|\balternate route\b|\bdetour\b", rest, re.I)


_CLOS = re.compile(r"\bclos(?:ed|ures?)\b", re.I)
_CLAUSE = re.compile(r"[;\n]|, (?=and |but |while |with )|\b(?:and|but|while)\b(?=[^.;]*\b(?:clos(?:ed|ures?)|re-?opened|(?:is|are) open)\b)", re.I)  # "eastbound is closed and westbound has reopened"
_LESS = re.compile(r"\b(?:ramps?|shoulders?|rest areas?|sno-?parks?|parking|chain-?up|restrooms?|campgrounds?|trails?|viewpoints?|areas?|(?:left|right|center|middle|one|two|single|climbing|"
                   r"passing|turn|hov) lanes?|lane)\b(?!-block)", re.I)  # the thing that is closed, named before the word: never the road
_OVER = re.compile(r"\b(?:re-?opened|no longer|not closed|no (?:\w+ ){0,2}closures?|was closed|were closed|had been closed|now open|is open|are open|closures? (?:has|have|is|was) (?:now |been |now been )*(?:lifted|ended|over|cleared|cancell?ed))\b", re.I)
_LATER = re.compile(r"\b(?:will|may|might|could|to) (?:also |both |fully |temporarily |completely |be )*closed?\b", re.I)
_MAYBE = re.compile(r"\b(?:planned|scheduled|possible|potential|expected|upcoming|intermittent|"
                    r"rolling|periodic) (?:\w+ ){0,3}closures?\b|\bclosures? (?:is|are|may be|will be) (?:planned|scheduled|possible|expected)\b(?! to (?:last|continue|remain|stay|be in))|\b(?:expected|likely|planned|scheduled) to (?:be )?closed?\b|\b(?:expect|prepare for|plan for)\b[^.;]*\bclosures?\b", re.I)
_IF = re.compile(r"\b(?:should (?:an?|any|another|further|longer|extended|additional|conditions|it|the (?:road|roadway|highway|pass))|if|in case(?: of)?|in the event(?: of)?|unless)\b"
                 r"(?! (?:the|this|current)(?: \w+)? closure)(?![^.;,]*\b(?:remains?|stays?|still) closed)[^.;,]*\bclos(?:ed?|ures?)\b"
                 r"|\bclosures? (?:becomes?|(?:may|might|could|will|would) (?:also )?(?:be|become)) (?:necessary|needed|required|possible|likely)\b", re.I)  # "An extended closure may become necessary", "will provide an update should an extended closure become necessary" (Stevens, 2026-12-19): open
_NOW = re.compile(r"\b(?:is|are|remains?|stays?|has been|have been) (?:now |currently |still |also |both |fully |completely |temporarily )*closed\b", re.I)  # says it of now, whatever else the sentence expects
_THE = re.compile(r"\b(?:the|this) (?:\w+ )?closures?\b", re.I)  # a closure the report has already spoken of
_AHEAD = re.compile(r"\bwill (?:also |both |fully |temporarily |completely |be )*clos(?:e|ed|ing)\b", re.I)
_START = re.compile(r"\b(?:from|beginning|starting|starts?|at|on|tonight|tomorrow|overnight|nightly|(?:mon|tues|wednes|thurs|fri|satur|sun)day|may|might|could)\b", re.I)
_SOME = re.compile(r"\bclosed to (?:all )?(?:commercial|trucks?|semis?|oversized?|vehicles? (?:over|towing|pulling)|trailers?)\b", re.I)


SENTENCE = re.compile(r"(?<=[a-z)\d])(?<![ap]\.m)(?<!\bMt)(?<!\bSt)\.\s+(?=[A-Z])")  # not after "9 p.m. Friday" or "Mt. Baker"
_SURFACE = re.compile(r"(?:mostly |partly |patchy )?(?:bare|wet|dry|snow|compact|packed|slush|ic[ey]|frost)\b", re.I)
_SHORT = {"eastbound": "EB", "westbound": "WB", "northbound": "NB", "southbound": "SB"}


def _shutting(sentence, route):
    """The parts of this sentence that close this road now."""
    out = []
    for c in _CLAUSE.split(sentence):
        now = _NOW.search(c)
        m = now or _CLOS.search(c)
        if not m:
            continue
        before = c[:m.start()]
        if re.search(r"\b(?:road|roadway|highway|pass)\b", last := before.rsplit(",", 1)[-1], re.I) or _ROAD.search(last):
            before = last  # "Due to a crash in the right lane, US 2 is closed"
        # "is closed" stands, whatever else the sentence expects: "An extended closure is expected, US 2 is closed between ..."
        maybe = c[c.rfind(",", 0, m.start()) + 1:].split(",")[0] if now else c
        roads = _ROAD.findall(before) or (_ROAD.findall(sentence[:sentence.find(c)]) if c != sentence else [])
        if (_LESS.search(re.sub(r"\ball (?:\w+ )?lanes?\b", "", before, flags=re.I)) or _OVER.search(c) or _SOME.search(c)
                or _MAYBE.search(maybe) or _IF.search(maybe) or (_LATER.search(maybe) and _START.search(maybe)) or (roads and all(_key(r) != _key(route) for r in roads))):
            continue
        out.append(c)
    return out


def shuts_now(sentence, route):
    """The part of this sentence of a WSDOT pass report that closes this road now, or ''. A "closed" or "closure" does, unless it plainly
    says something less: a lane or a ramp, some vehicles, a closure still to come, over or only possible, or another road."""
    return next(iter(_shutting(sentence, route)), "")


def _first_shut(parts, route):
    """Where the report starts to speak of a closure in force, or None. After "US 2 will close at 9 a.m." a sentence on "the closure" ("may be
    extended") or "will be closed" is still about the one to come; "is closed" is not."""
    ahead = False
    for i, x in enumerate(parts):
        if (c := shuts_now(x, route)) and not (ahead and not _NOW.search(c) and (_THE.search(c) or _AHEAD.search(c))):
            return i
        ahead = ahead or bool(_AHEAD.search(x) or _NOTICE.search(x))
    return None


_BOTH = re.compile(r"\bboth directions\b|\b(?:eastbound and westbound|westbound and eastbound|northbound and southbound|southbound and northbound)\b", re.I)
_SHUT_WORD = re.compile(r"\bclos(?:ed|ures?)\b|\bblock(?:s|ed|ing)?\b", re.I)


def way_said(way, msg):
    """The feed's direction field, or '' when the agency's own words close or block both directions. ODOT's westbound row 'A crash has
    all lanes closed in both directions at Jackson School Rd.' made the headline 'US 26 closed westbound' (2026-12-20 21:57Z)."""
    if way and any(_BOTH.search(s) and _SHUT_WORD.search(s) for s in SENTENCE.split(msg or "")):
        return ""
    return way


_ONE_WAY = re.compile(r"\bblock(?:s|ed|ing) (?:(?:all|the) )*(?:[NSEW]B|(?:north|south|east|west)bound)\b", re.I)


def one_way(msg):
    """The one direction that the agency's words say is blocked, for a row that names none in its direction field; '' when they name
    another direction too, or a closure of the road. ODOT's 'Hazardous tree blocking SB at MP 70' made Bennett Pass 'Closed' (2026-12-21)."""
    if not _ONE_WAY.search(msg or "") or _SHUT.search(msg) or _BOTH.search(msg):
        return ""
    ways = _ways(msg)
    return ways.pop() if len(ways) == 1 else ""


def _ways(text):
    return {w for w in WAYS if re.search(rf"\b{w}\b", text, re.I) or re.search(rf"\b{_SHORT[w]}\b", text)}


# Work that will stop traffic, or traffic stopped now: "Advance Notice: Avalanche control planned for US 2 Stevens Pass on 12/20/2026 at 4:00am.
# Eastbound traffic will be stopped at milepost 59 (scenic) ..." (2026-12-19). It is not the road surface and not a closure now.
_NOTICE = re.compile(r"^advanced? notice\b|\b(?:avalanche|rock ?fall|rock|blasting) (?:control|work|mitigation|reduction|blasting)\b[^.]*\b(?:planned|scheduled|will|expected|possible|tonight|tomorrow|at \d)"
                     r"|\btraffic (?:will|may) be (?:stopped|held)\b|\btraffic (?:is|has been) (?:\w+ )?(?:stopped|held)\b", re.I)
_NOTICE_AT = re.compile(r"\b(\d{1,2})/(\d{1,2})/(\d{4}),? (?:at|from|starting at|beginning at) (\d{1,2})(?::(\d{2}))? ?([ap])\.?m\b", re.I)
NOTICE_HOURS = 6  # WSDOT: avalanche control "generally takes from 30 minutes to 2 hours"; a notice still in the report this long after its start is old


def notice_start(note):
    """The date and time a notice gives, or None."""
    if not (m := _NOTICE_AT.search(note)):
        return None
    mo, d, y, h, mi, half = m.groups()
    try:
        return datetime(int(y), int(mo), int(d), int(h) % 12 + (12 if half.lower() == "p" else 0), int(mi or 0), tzinfo=ZoneInfo("America/Los_Angeles"))
    except ValueError:
        return None


def notice_when(note, now):
    """"ahead" before the start a notice gives, "over" NOTICE_HOURS after it, '' in between or when it gives no date and time."""
    if not (start := notice_start(note)):
        return ""
    return "ahead" if now < start else "over" if now > start + timedelta(hours=NOTICE_HOURS) else ""


DROPPED_HOURS = 2  # WSDOT's own longest usual time for avalanche control
_ABOUT = re.compile(r"\bavalanche|\bnotice\b|\bcancel|\bpostpone|\breschedul|\btraffic (?:is|was|will|has|may)\b", re.I)


def dropped_notice(rows, said, route, now):
    """A notice with a date and time that left WSDOT's pass report before that time came, or None. rows: our checks of the report, oldest
    first, {"road": its text (history cuts it at 200 characters), "_t": time}. said: pass_report() of the report now. On 2026-12-19 the
    notice of avalanche control at Stevens Pass at 4 AM went at 9:14 PM without a word on it, and our page just stopped mentioning it.
    Any newer word on the subject, or a closure, speaks for itself. Returns {"note": the notice's first sentence, "t": last check that had it}."""
    if not said or said["closed"] or said["note"] or said["notice"] or _ABOUT.search(said["road"]):
        return None
    for r in reversed(rows):
        text = r.get("road") or ""
        if not (_ABOUT.search(text) or _CLOS.search(text)):
            continue
        old = pass_report(text, [], route, r["_t"])
        start = notice_start(old["note"]) if old["notice"] and not old["closed"] else None
        if not start or r["_t"] >= start or now >= start + timedelta(hours=DROPPED_HOURS):
            return None
        first = next((x for x in SENTENCE.split(old["note"]) if _NOTICE_AT.search(x)), "")
        return {"note": first, "t": r["_t"]} if first else None
    return None


def _gives_notice(sentence):
    """_NOTICE, or the road "will close at 9 a.m." (not a ramp or a chain-up area)."""
    m = _AHEAD.search(sentence)
    return bool(_NOTICE.search(sentence) or (m and not _LESS.search(sentence[:m.start()])))


def _elsewhere(sentence, route):
    roads = _ROAD.findall(sentence)
    return bool(roads) and all(_key(x) != _key(route) for x in roads)


def pass_report(text, restrictions, route, now=None):
    """WSDOT's pass report is a person's free text: the road surface, then often a closure with its stretch, cause and detour, which may be
    nowhere else (White Pass, 2026-12-18: not on the alert list). Returns {"road": the text on one line, "surface": without the closure, "shut": the
    sentences on a closure in force now, "way": "eastbound" when only one direction is closed, "note": a closure that is not one now,
    "quiet": the note is only that the road has reopened, about another road or long past, so it needs no place at the top, "notice": the note
    is about work that stops traffic (_NOTICE), "when": notice_when()}."""
    notice = False
    parts = [x for line in re.split(r"[\r\n]+", text or "") for x in SENTENCE.split(" ".join(line.split())) if x.strip(" .")]
    first = _first_shut(parts, route)
    if first is not None:  # what follows ("no detour is available") belongs to the closure
        tail = [x for x in parts[first + 1:] if _SURFACE.match(x) and not _CLOS.search(x)]
        surface, shut, note = parts[:first] + tail, [x for x in parts[first:] if x not in tail], []
    elif (n := next((i for i, x in enumerate(parts) if _gives_notice(x) and not _elsewhere(x, route)), None)) is not None:
        tail = [x for x in parts[n + 1:] if _SURFACE.match(x)]  # what follows (where traffic stops, how long) belongs to the notice
        note = [x for x in parts if _CLOS.search(x) and x not in parts[n:]] + [x for x in parts[n:] if x not in tail]
        surface, shut, notice = [x for x in parts if x not in note], [], True
    else:
        note = [x for x in parts if _CLOS.search(x)]
        surface, shut = [x for x in parts if x not in note], []
    ways = {d.lower() for d, t in restrictions if _CLOS.search(t or "") and shuts_now(t, route)}
    if shut and not ways and not re.search(r"\b(?:east|west|north|south)bound (?:and|&) (?:east|west|north|south)bound\b|\bboth (?:directions|ways)\b", shut[0], re.I):
        said = [_ways(c) for x in shut for c in _shutting(x, route)]
        if said and said[0]:  # "Eastbound is closed at milepost 59 and westbound is closed at milepost 64.5": both, so neither alone
            ways = set().union(*said)
    one = min(ways) if len(ways) == 1 and ways <= set(WAYS) else ""
    say = lambda xs: ". ".join(x.strip().rstrip(".") for x in xs)
    when = notice_when(say(note), now or datetime.now(ZoneInfo("America/Los_Angeles"))) if notice else ""
    return {"road": " ".join((text or "").split()), "surface": say(surface), "shut": say(shut), "way": one, "note": re.sub(r"^(?:advanced? )?notice\b:?\s*", "", say(note), flags=re.I), "quiet": when == "over" or all(_OVER.search(x) or _elsewhere(x, route) for x in note), "closed": bool(shut or ways),
            "notice": notice, "when": when}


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
    """The alerts that close the road now: the agency's own closed flag (or WSDOT's own "is closed", closed_words()), and not planned work, whose hours are in its text."""
    return [r for r in (found or {}).get("rows", []) if r["closed"] and not r["planned"]]


def maybe_shut(found):
    """Alerts about a closure that the agency does not flag as one now, or that is planned work, or (ODOT) a road open to some traffic
    only: quoted, never a "Closed" headline. ODOT's road work is left out unless flagged: its comments name side streets too. So is
    anything that Idaho 511's own schedule says is not in force now ("later")."""
    return [r for r in (found or {}).get("rows", []) if (r["closed"] and r["planned"])
            or (not r["closed"] and not r.get("later") and not ("hwy" in r and r["planned"]) and (r.get("limit") or says_shut(r["msg"])))]


def blocked_now(found, now):
    """The alert for a board row: it says the road is closed or a direction blocked, the agency has not flagged a closure, and it touched
    the alert in the last two days. None when a flagged closure already is the headline."""
    if shut(found):
        return None
    return next((r for r in maybe_shut(found) if not r["planned"] and not r["closed"] and (r.get("marked") or says_shut(r["msg"]))
                 and r["updated"] and now - r["updated"] <= timedelta(hours=TOP_HOURS)), None)


def where(r, found):
    """'at the summit', 'over the summit', 'around Lebec', '22 mi east of the summit'."""
    if r.get("place"):  # filed under the road this one joins (or_incidents.on_pass)
        return r["place"]
    if r.get("said_where"):  # UDOT: placed by its own mileposts, not its map point (ut_events.on_pass)
        return r["said_where"]
    a, b = r.get("reach") or r["mp"]  # "mp" can be cut to our stretch of the road (or_incidents.on_pass)
    lo, hi = a - found["ref"], b - found["ref"]
    past = r.get("past") or ("", "")  # Idaho 511 (id_events.on_pass): the place at the end of our stretch it runs on past
    if lo <= 1 and hi >= -1:
        # a road goes over a summit, a pass or a hill, not over a street or a town ("over Meadows Drive", Bennett, 2026-12-19)
        top = re.search(r"\b(summit|pass|hill)$", found["anchor"], re.I)
        on = " and ".join(t for t in past if t)
        return f"{'at' if hi - lo <= 2 and not on else 'over' if top else 'around'} {found['anchor']}" + (f" and on past {on}" if on else "")
    a, b = sorted((round(abs(lo)), round(abs(hi))))
    side = found["sides"][0] if hi < 0 else found["sides"][1]
    if far := past[0] if hi < 0 else past[1]:
        return f"{a} mi {side} of {found['anchor']} to past {far}"
    return (f"{b} mi" if a == b else f"{a} to {b} mi") + f" {side} of {found['anchor']}"


def shut_places(found):
    """Where the road is closed now, in one phrase: '4 to 17 mi east and 10 mi west of Government Camp'. '' without a closure."""
    out = list(dict.fromkeys((f"{r['way']} " if r["way"] else "") + where(r, found) for r in shut(found)))
    tail = f" of {found['anchor']}" if out else ""
    cut = [t[:-len(tail)] if t.endswith(tail) and any(u.endswith(tail) for u in out[i + 1:]) else t for i, t in enumerate(out)]
    if cut and any(t.endswith(f" {found['anchor']}") and not t.endswith(tail) for t in cut[:-1]) and cut[-1].endswith(tail):
        cut[-1] = cut[-1][:-len(tail)] + " of it"  # "around Government Camp and 4 to 17 mi east of it"
    return ", ".join(cut[:-1]) + (" and " if cut[:-1] else "") + cut[-1] if cut else ""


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
    closed near Caldwell', 'I-84 closed in 2 places', 'I-84 closed westbound in 2 places' (2026-12-21: the eastbound side was open and
    the headline did not say so once ODOT listed a second stretch), or None."""
    spots = {}
    for r in shut({"rows": rows}):
        spots.setdefault(r["spot"], set()).add(r["way"])
    if not spots:
        return None
    ways = set().union(*spots.values())
    way = f" {min(ways)}" if len(ways) == 1 and "" not in ways else ""
    if len(spots) > 1:
        return f"{route} closed{way} in {len(spots)} places"
    spot, = spots
    return f"{route} closed{way}" + (f" {spot}" if spot.startswith(("near ", "at ", "between ", "west of ", "east of ")) else f", {spot}" if spot else "")


def road_top(rows):
    """What a driver must see at the top of a road page: closures, then alerts that speak of one, then crashes and hazards of the last
    two days, the longest delay the agency estimates first (ODOT's "delay"; others name none), then the newest."""
    found = {"rows": rows}
    first = shut(found)
    first += [r for r in maybe_shut(found) if r not in first]
    rest = [r for r in rows if r not in first and not (r["planned"] or r.get("later") or r.get("old"))]
    return first + sorted(rest, key=lambda r: (r.get("delay", 0), r["updated"]), reverse=True)
