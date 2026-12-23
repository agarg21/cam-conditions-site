"""MnDOT's crashes and closures on the Minnesota road pages (Q42 rest, 2026-12-23).

classic.511mn.org's map reads them from the same CARS GraphQL endpoint as its winter-driving layer (OWNER D46): layers
"closures" (MnDOT's road closures, weather and construction) and "incidents" (State Patrol crashes, debris, stalls).
One POST per collect for the whole state, at a zoom where the map never clusters them (~15 events, ~9 KB on 2026-12-23).

First real one (2026-12-23 05:31Z): "I-35 southbound: Road closed." / "Between Exit 11 and Iowa State Line (Albert Lea).
The road is closed. Comment: I-35 south from exit 11 cr 46 to Iowa line closed for weather and blizzard conditions." while
every MnDOT winter-driving segment on I-35 said "Normal driving conditions", and the page's headline said so too.

  QUERY, body()                 what collect.py asks
  slim(d)                       the answer as we keep it: title, plain text without sentences that name a person, a phone
                                number or an email (or_incidents._PRIVATE), box, MnDOT's update and start times
  rows(data, c, now)            the events on a road page's routes, as build_site/wa_alerts.on_road() rows
"""
import re
from datetime import datetime, timezone

from or_incidents import _PRIVATE

URL = "https://classic.511mn.org/api/graphql"
QUERY = ("query MapFeatures($input: MapFeaturesArgs!) { mapFeaturesQuery(input: $input) { mapFeatures "
         "{ bbox tooltip uri ... on Event { title description lastUpdated { timestamp } beginTime { timestamp } } } "
         "error { message type } } }")
WAYS = ("northbound", "southbound", "eastbound", "westbound")
_TITLE = re.compile(r"^(?P<route>(?:I|US|MN)[- ]\d+[A-Z]?)(?: (?P<way>northbound|southbound|eastbound|westbound)| in both directions)?: (?P<what>.+)$")
_WORK = re.compile(r"\b(?:construction|road ?work|bridge (?:work|repair|replacement))\b", re.I)  # not "maintenance": plow crews work in storms


def body():
    """One POST for every MnDOT closure and incident statewide; zoom 16 so none come back as a cluster."""
    import json
    return json.dumps({"query": QUERY, "variables": {"input": {
        "north": 49.4, "south": 43.4, "east": -89.4, "west": -97.3, "zoom": 16,
        "layerSlugs": ["closures", "incidents"], "nonClusterableUris": ["dashboard"]}}}).encode()


def plain(html):
    """MnDOT's description as text: no markup, no sentence with a person, phone number or email."""
    t = re.sub(r"<[^>]+>", " ", html or "")
    t = re.sub(r"&nbsp;|&#160;", " ", t).replace("&amp;", "&").replace("&quot;", '"').replace("&#39;", "'")
    t = " ".join(t.split())
    t = re.sub(r"\s+([.,;:])", r"\1", t).replace(",,", ",")
    return " ".join(s for s in re.split(r"(?<=[.!?])\s+", t) if s and not _PRIVATE.search(s))


def _ms(x):
    v = (x or {}).get("timestamp")
    return v if isinstance(v, (int, float)) else None


def slim(d):
    """The feed as we keep it (collect.py). Clusters ("Show two events") carry no event and are only counted."""
    q = d["data"]["mapFeaturesQuery"]
    feats = q.get("mapFeatures") or []
    out = [{"uri": f.get("uri"), "title": f.get("title") or f.get("tooltip") or "", "text": plain(f.get("description")),
            "bbox": f.get("bbox"), "updated": _ms(f.get("lastUpdated")), "begin": _ms(f.get("beginTime"))}
           for f in feats if str(f.get("uri", "")).startswith("event/")]
    return {"error": q.get("error"), "clusters": sum(str(f.get("uri", "")).startswith("cluster/") for f in feats), "events": out}


def where(text):
    """MnDOT's first sentence "Between Exit 11 and Iowa State Line (Albert Lea)." -> "Exit 11 to Iowa State Line (Albert Lea)",
    or "At Exit 9A ramp to I-494 E." -> "at Exit 9A ramp to I-494 E", and the rest of the text. Neither: ("", text)."""
    m = re.match(r"Between (.+?) and (.+?)(?<!\bSt)(?<!\bMt)\.(?:\s+|$)(.*)$", text or "")
    if m:
        return f"{m[1][:1].upper()}{m[1][1:]} to {m[2]}", m[3]
    m = re.match(r"At (.+?)(?<!\bSt)(?<!\bMt)\.(?:\s+|$)(.*)$", text or "")  # "At Exit 9A ramp to I-494 E. The exit ramp is closed."
    return (f"at {m[1]}", m[2]) if m else ("", text or "")


def _t(ms):
    return datetime.fromtimestamp(ms / 1000, timezone.utc) if ms else None


def rows(data, c, now):
    """MnDOT's events on the page's routes (c["mn_routes"] or c["route"]; branches named first, as mn_segments does), in road order.
    A closure is MnDOT's own title "Road closed" (not "Lane closed", a ramp or a limit); construction work closing a road is
    "planned" (quoted, not the headline, as for NDDOT); an event MnDOT starts later is "later"."""
    routes = c.get("mn_routes") or [c["route"]]
    at = 1 if c.get("order") == "south-north" else 0
    out = []
    for ev in (data or {}).get("events") or []:
        m = _TITLE.match(" ".join(str(ev.get("title") or "").split()).rstrip("."))
        if not m or m["route"].replace(" ", "-") not in routes:
            continue
        route, what = m["route"].replace(" ", "-"), m["what"].strip()
        place, rest = where(ev.get("text"))
        if route != c["route"]:
            place = f"{route}: {place}" if place else route
        bb = ev.get("bbox") or [0, 0, 0, 0]
        lat, lon = (bb[1] + bb[3]) / 2, (bb[0] + bb[2]) / 2
        begin = _t(ev.get("begin"))
        later = bool(begin and begin > now)
        full = bool(re.fullmatch(r"road closed", what, re.I))
        out.append({"cat": what, "way": m["way"] or "", "closed": full and not later, "full": full, "later": later, "lapsed": False,
                    "planned": bool(_WORK.search(what + " " + rest)), "impact": "not started yet" if later else "",
                    "msg": rest or what, "where": place, "ends": [(None, lat, lon)], "pos": (lon, lat)[at],
                    "updated": _t(ev.get("updated")), "uri": ev.get("uri")})
    return sorted(out, key=lambda r: r["pos"])
