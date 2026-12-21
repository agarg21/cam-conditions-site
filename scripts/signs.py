#!/usr/bin/env python3
"""Why Caltrans holds traffic, in the words of its own roadside signs (public CWWP2 server, one file per district, no key; the same
server and conditions of use as the chain controls). A checkpoint only says "All traffic is being held ... due to incidents or weather
related conditions": on 2026-12-21 US 50 stood still for over two hours at Echo Summit, and Caltrans's signs at Twin Bridges and Meyers
said "CRASH HOLDING TRAFFIC EXPECT DELAYS". Asked only while traffic is held on one of our roads; no answer means no line, never "no reason"."""
import re
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

URL = "https://cwwp2.dot.ca.gov/data/d{d}/cms/cmsStatusD{d:02d}.json"
TZ = ZoneInfo("America/Los_Angeles")
RECORD_MAX, MESSAGE_MAX = timedelta(hours=1), timedelta(hours=24)  # an older record or message is not about now
WAYS = {"North": "northbound", "South": "southbound", "East": "eastbound", "West": "westbound"}
HOLD = re.compile(r"\b(?:HOLDING|HELD|STOPPED|CLOSED)\b")
CAUSE = re.compile(r"\b(?:CRASH(?:ES)?|COLLISIONS?|ACCIDENTS?|INCIDENT|SPIN ?-?OUTS?|SPUN ?-?OUT|AVALANCHE|(?:ROCK|MUD)? ?SLIDE|SNOW ?REMOVAL|WHITE ?-?OUT|"
                   r"(?:LOW|NO|POOR|ZERO) VISIBILITY|JACK ?-?KNIFED?|STUCK|STALLED|DISABLED|OVERTURNED)\b")


def _time(d, a, b):
    try:
        return datetime.fromisoformat(f"{d[a]}T{d[b]}").replace(tzinfo=TZ)
    except (KeyError, TypeError, ValueError):
        return None


def place(loc):
    """'Twin Bridges' from "007 - Twin Bridges"; 'near Sacramento' where the name is Caltrans's own shorthand ("8th_St_JWO_SAC50")."""
    name = re.sub(r"^\d+\s*-\s*", "", " ".join((loc.get("locationName") or "").split()))
    name = re.sub(r"\s*-?\s*\b[JEWNS]{1,2}O$", "", name)  # "Wrights Lake -EO", "Snows Rd - JWO"
    if re.fullmatch(r"[A-Z][a-z]+(?:[ '][A-Z][a-z]+)*", name):
        return name
    near = " ".join((loc.get("nearbyPlace") or "").split())
    return f"near {near}" if near else ""


def parse(data, now):
    """The signs that say why traffic stands, [{route, mp, way, at, said, set}]: one entry per sign page with a cause on it."""
    out = []
    for x in data.get("data") or []:
        c = x.get("cms") or {}
        loc, msg = c.get("location") or {}, c.get("message") or {}
        rec, put = _time(c.get("recordTimestamp") or {}, "recordDate", "recordTime"), _time(msg.get("messageTimestamp") or {}, "messageDate", "messageTime")
        if (c.get("inService") or "").lower() != "true" or (msg.get("display") or "Blank") == "Blank" or not rec or not put:
            continue
        if not (now - rec <= RECORD_MAX and now - put <= MESSAGE_MAX) or not (at := place(loc)):
            continue
        try:
            mp = float(loc["milepost"])
        except (KeyError, TypeError, ValueError):
            continue
        for n in (1, 2):
            page = msg.get(f"phase{n}") or {}
            said = " ".join(" ".join((page.get(f"phase{n}Line{i}") or "") for i in (1, 2, 3)).split())
            if CAUSE.search(said.upper()):
                out.append({"route": loc.get("route"), "mp": mp, "way": WAYS.get(loc.get("direction"), ""), "at": at, "said": said, "set": put})
    return out


def why(signs, stretches, ways=()):
    """The message to quote for traffic held on `stretches` (the "lcs" of a pass or road page: route, mp from and to) in the directions
    `ways`: (words, ["Twin Bridges (eastbound)", ...], time it was put up), or None. One that says traffic is held comes first, then the
    one on most signs; distances ("7 MILES AHEAD") are true only at their own sign, so a message without one is preferred."""
    here = [s for s in signs or [] if any(s["route"] == x["route"] and x["mp"][0] <= s["mp"] <= x["mp"][1] for x in stretches)
            and (not ways or not s["way"] or s["way"] in ways)]
    said = {}
    for s in here:
        said.setdefault(s["said"], []).append(s)
    if not said:
        return None
    words, at = min(said.items(), key=lambda x: (not HOLD.search(x[0].upper()), bool(re.search(r"\bMILES?\b", x[0].upper())), -len(x[1]), x[0]))
    spots = list(dict.fromkeys(s["at"] + (f' ({s["way"]})' if s["way"] else "") for s in sorted(at, key=lambda s: s["mp"])))
    return words, spots, max(s["set"] for s in at)
