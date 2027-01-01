#!/usr/bin/env python3
"""'Do I need chains?' on a Utah or Idaho pass without a current road report (no network). Daniels Summit 2026-12-31 18:04 MST:
UDOT's road report was past UDOT_MAX_AGE, the answer said 'Unknown', and UDOT's event list, checked that minute, had 'Road
Restrictions, Traction Devices Required [All Vehicles] Both Directions US-40 MP 27-35' at the summit. Run after touching
alert_chains(), alert_chain_rows(), answers() or verdict()."""
import json
import os
import sys
import types
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
import build_site as b  # noqa: E402
import ut_events as u  # noqa: E402

NOW = datetime(2027, 1, 1, 1, 4, tzinfo=timezone.utc)
TZ = ZoneInfo("America/Denver")
b.REPORTS = types.SimpleNamespace(fetched=NOW, run_dir=None)
with open(os.path.join(HERE, "..", "config", "passes.json")) as f:
    P = {p["slug"]: p for p in json.load(f)["ready"]}
with open(os.path.join(HERE, "..", "config", "ut-roads.json")) as f:
    ROADS = json.load(f)

ALL = "Road Restrictions, Traction Devices Required [All Vehicles] Both Directions US-40 MP 27-35 (Daniel's Canyon). No Lanes Blocked"
SEMI = "Road Restrictions, Traction Devices Required [Semis-Only] EB US-40 MP 27-35 (Daniel's Canyon). No Lanes Blocked"


def event(msg, lat, lon, kind="restrictions", way="WB", hours=1.7, full=False, start_h=-3, **more):
    """A UDOT row as collect.py keeps it (ut_events.slim), in the 2026-12-25 feed's shape."""
    return dict({"ID": 1, "RoadwayName": "United States Highway 40", "DirectionOfTravel": way, "Description": msg, "EventType": kind,
                 "IsFullClosure": full, "Severity": "Unknown", "LastUpdated": NOW.timestamp() - hours * 3600,
                 "StartDate": NOW.timestamp() + start_h * 3600, "PlannedEndDate": None, "Latitude": lat, "Longitude": lon,
                 "LatitudeSecondary": None, "LongitudeSecondary": None, "RecurrenceSchedules": "", "EventCategory": "Road Restrictions"}, **more)


def found(rows):
    p = P["daniels-summit"]
    return dict(u.on_pass(p, u.slim(rows), NOW, ROADS["daniels-summit"], b.km, TZ), t=NOW, tz=TZ)


def no_report(rows):
    st = b.NoReport()
    st.alerts = found(rows)
    return st


def chains(st, state="UT"):
    rows = b.alert_chain_rows(b.answers(st, "unknown", state)[0], st, state)
    return next((a, d) for q, a, d in rows if q == "Chains?")


bad = 0


def check(what, got, want):
    global bad
    if got != want:
        bad += 1
        print(f"FAIL {what}: got {got!r}, want {want!r}")


TOP = (P["daniels-summit"]["lat"], P["daniels-summit"]["lon"])
WEST9 = (40.4089, -111.3157)  # 8.4 mi west on US 40 (config/ut-roads.json), down Daniels Canyon toward Heber

# the 2026-12-31 case: all vehicles at the summit -> the answer, UDOT's words quoted with where and when
st = no_report([event(ALL, *TOP)])
a, d = chains(st)
check("all vehicles at the summit", a, "Traction devices required")
check("detail quotes UDOT", ALL in d and d.startswith("No current road report, but UDOT\u2019s event list, checked 6:04 PM MST, has: "), True)
check("detail says where and when", "at Daniels Summit" in d and "updated 4:22 PM MST" in d, True)
check("'Both Directions' row: no feed direction beside it", "westbound" in d or "eastbound" in d, False)
check("old answer without the helper", b.answers(st, "unknown", "UT")[0][1][1], "Unknown")

# semis only at the summit -> for some vehicles
a, d = chains(no_report([event(SEMI, *TOP, way="EB")]))
check("semis only, eastbound: the answer names the direction", a, "Traction devices required for some vehicles (eastbound)")
check("semis only, eastbound: detail too", "(eastbound, at Daniels Summit" in d, True)
# both at the summit -> the strictest, both quoted
a, d = chains(no_report([event(ALL, *TOP), event(SEMI, *TOP, way="EB")]))
check("both: strictest", a, "Traction devices required")
check("both: both quoted", ALL in d and SEMI in d, True)

# only further down the canyon: not the summit's rule -> Unknown as before
far = no_report([event(SEMI, *WEST9, way="EB")])
check("9 mi west is on the page's list", [r["mp"] for r in far.alerts["rows"]], [(-8.4, -8.4)])
check("9 mi west only", chains(far)[0], "Unknown")
# an event that is no chain rule (road work, a crash) -> Unknown
check("road work at the top", chains(no_report([event("Shoulder work and possible lane shifts", *TOP, kind="roadwork")]))[0], "Unknown")
check("crash at the top", chains(no_report([event("Crash, WB US-40 at MP 34. Right lane blocked.", *TOP, kind="accidentsAndIncidents")]))[0], "Unknown")
# the filters, with a rule's words: road work (planned) and a full closure (the "open?" answer has it) give no chains answer
check("road work with rule words", chains(no_report([event(ALL, *TOP, kind="roadwork")]))[0], "Unknown")
check("full closure with rule words", chains(no_report([event(ALL, *TOP, kind="closures", full=True)]))[0], "Unknown")
# Idaho 511: same shape (id_events.on_pass), a rule at the summit
idf = {"rows": [{"msg": "Chains required for commercial vehicles over 10,000 GVW", "mp": (-0.5, 0.5), "way": "", "updated": NOW, "old": False,
                 "later": False, "planned": False, "closed": False, "full": False, "cat": "Alert", "impact": ""}],
       "ref": 0, "sides": ("west", "east"), "anchor": "the summit", "name": "Lolo Pass", "route": "US 12", "road": "US 12", "t": NOW,
       "tz": ZoneInfo("America/Los_Angeles")}
ido = b.NoReport()
ido.alerts = idf
a, d = chains(ido, "ID")
check("Idaho rule at the summit", (a, d.startswith("No current road report, but Idaho 511\u2019s event list")), ("Required for some vehicles", True))
# older than TOP_HOURS, or not started yet -> Unknown
check("old event", chains(no_report([event(ALL, *TOP, hours=60)]))[0], "Unknown")
check("not started yet", chains(no_report([event(ALL, *TOP, start_h=5)]))[0], "Unknown")
# 'No Restrictions' style wording is no rule
check("no restriction words", chains(no_report([event("Road Restrictions lifted. No traction devices required.", *TOP)]))[0], "Unknown")

# a current report keeps its own answer: the helper touches only passes without one
cur = {"road": "Dry", "restrictions": [("Restrictions", "None")], "alerts": found([event(ALL, *TOP)])}
check("current report unchanged", b.alert_chain_rows([("Chains?", "None reported", "x")], cur, "UT"), [("Chains?", "None reported", "x")])
# another state's no-report pass: unchanged (WSDOT/ODOT alert lists are not chain reports)
check("Washington unchanged", chains(st, "WA")[0], "Unknown")
# a feed that did not load: no alerts -> Unknown
check("not loaded", chains(b.NotLoaded(), "UT")[0], "Unknown")
nl = b.NotLoaded()
nl.alerts = found([event(ALL, *TOP)])
a, d = chains(nl)
check("not loaded, event list loaded", (a, d.startswith("UDOT\u2019s road report did not load, but its event list")), ("Traction devices required", True))

# the page: the full answers block says it; the stored history keeps 'Unknown' (no board change note)
html = b.verdict(st, "unknown", "UT", TZ, "Daniels Summit")
check("verdict shows the rule", "<strong>Traction devices required</strong>" in html, True)
check("verdict has no Unknown chains", "Do I need chains?</dt><dd><strong>Unknown" in html, False)
check("history answer unchanged", {q: a for q, a, _ in b.answers(st, "unknown", "UT")[0]}["Chains?"], "Unknown")

print("alert_chains:", "OK" if not bad else f"{bad} FAILED")
sys.exit(1 if bad else 0)
