#!/usr/bin/env python3
"""'Do I need chains?' on a Utah or Idaho pass without a current road report (no network). Daniels Summit 2026-12-31 18:04 MST:
UDOT's road report was past UDOT_MAX_AGE, the answer said 'Unknown', and UDOT's event list, checked that minute, had 'Road
Restrictions, Traction Devices Required [All Vehicles] Both Directions US-40 MP 27-35' at the summit. Run after touching
alert_chains(), alert_chain_rows(), answers() or verdict()."""
import json
import os
import sys
import types
from datetime import datetime, timedelta, timezone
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
far = no_report([event(SEMI.replace("MP 27-35", "MP 18-26"), *WEST9, way="EB")])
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
# an Idaho 511 row untouched past TOP_HOURS but still listed: the same answer
idf["rows"][0].update(old=True, updated=NOW - timedelta(hours=60))
check("Idaho old row still listed", chains(ido, "ID")[0], "Required for some vehicles")
# older than TOP_HOURS but still on the agency's list -> its rule, with the day it was last updated (Little Cottonwood 2027-01-02
# 07:03 MST: 'updated Thu 2:42 AM', 52 h before, still listed, and the answer said 'Unknown'); untouched for PASSING_DAYS (3 days)
# and without an end, id_events.rows() drops it -> Unknown. Not started yet -> Unknown.
old_st = no_report([event(ALL, *TOP, hours=52)])
check("old event is marked old", [r["old"] for r in old_st.alerts["rows"]], [True])
a, d = chains(old_st)
check("old event still listed: its rule", a, "Traction devices required")
check("old event: detail says when UDOT last updated it", "updated Tue 2:04 PM MST" in d and d.startswith("No current road report, but UDOT\u2019s event list, checked 6:04 PM MST, has: "), True)
check("old event: history keeps Unknown", {q: a for q, a, _ in b.answers(old_st, "unknown", "UT")[0]}["Chains?"], "Unknown")
check("event untouched for 3+ days is dropped", chains(no_report([event(ALL, *TOP, hours=80)]))[0], "Unknown")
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

# UDOT places a rule's row at the start of its stretch; its own mileposts decide whether it takes in the summit camera.
# Little Cottonwood 2026-12-31 20:02 MST: 'SR-210 MP 4 - 13' sat at MP 4 ('8 mi west of Alta'), the page said 'Unknown'.
LCC = P["little-cottonwood-canyon"]
LCC_MSG = "Road Restrictions, Traction Devices Required [For All Vehicles] SR-210 MP 4 - 13 (Little Cottonwood Canyon). No Lanes Blocked"
MOUTH = tuple(ROADS["little-cottonwood-canyon"][0][1:])  # the canyon mouth, 7.6 mi west of Alta


def lcc(msg, where=MOUTH, **more):
    st = b.NoReport()
    st.alerts = dict(u.on_pass(LCC, u.slim([event(msg, *where, way="EB", RoadwayName="SR-210", **more)]), NOW,
                               ROADS["little-cottonwood-canyon"], b.km, TZ), t=NOW, tz=TZ)
    return st


st_l = lcc(LCC_MSG)
check("LCC row is on the page at the mouth", [r["mp"][1] <= -7 for r in st_l.alerts["rows"]], [True])
a, d = chains(st_l)
check("LCC: mileposts 4 to 13 take in Alta (MP 12.16)", a, "Traction devices required (eastbound)")
check("LCC: detail says the mileposts, not '8 mi west'", ("(eastbound, mileposts 4 to 13, over the summit at MP 12.16, updated" in d, "mi west of Alta" in d), (True, False))
# the same words wherever the page places the row (top line, alert list): wa_alerts.where()
check("LCC: where() everywhere", [b.wa_alerts.where(r, st_l.alerts) for r in st_l.alerts["rows"]], ["mileposts 4 to 13, over the summit at MP 12.16"])
check("LCC: alert_meta", b.alert_meta(st_l.alerts["rows"][0], st_l.alerts).startswith("eastbound, mileposts 4 to 13, over the summit"), True)
check("LCC: quote kept", LCC_MSG in d, True)
check("LCC: history keeps Unknown", {q: a for q, a, _ in b.answers(st_l, "unknown", "UT")[0]}["Chains?"], "Unknown")
# mileposts short of the summit camera (more than a mile): no answer
check("LCC: MP 4 - 10 stops short of Alta", chains(lcc(LCC_MSG.replace("MP 4 - 13", "MP 4 - 10")))[0], "Unknown")
short = lcc(LCC_MSG.replace("MP 4 - 13", "MP 4 - 11.2"))
check("LCC: MP 4 - 11.2 within a mile of Alta", chains(short)[0], "Traction devices required (eastbound)")
check("LCC: MP 4 - 11.2 says where it ends", b.wa_alerts.where(short.alerts["rows"][0], short.alerts), "mileposts 4 to 11.2, ending 1.0 mi west of the summit")
check("mp_where single / past", [u.mp_where(m, 12.16, ("west", "east")) for m in [(12.0, 12.0), (13.0, 13.0), (12.9, 20.0)]],
      ["at the summit, milepost 12", "milepost 13, 0.8 mi east of the summit", "mileposts 12.9 to 20, starting 0.7 mi east of the summit"])
# a crash mapped at the mouth whose mileposts are far from Alta keeps its map place
far_crash = lcc("Crash, EB SR-210 at MP 5. No Lanes Blocked", kind="accidentsAndIncidents")
check("LCC: crash at MP 5 keeps '8 mi west'", "mi west of Alta" in b.wa_alerts.where(far_crash.alerts["rows"][0], far_crash.alerts), True)
# mileposts of another route in the sentence: not this pass's
check("LCC: another route's mileposts", chains(lcc(LCC_MSG.replace("SR-210 MP 4 - 13", "SR-190 MP 4 - 13")))[0], "Unknown")
# no mileposts in the sentence: the map point decides, as before
check("LCC: no mileposts, point at the mouth", chains(lcc(LCC_MSG.replace(" SR-210 MP 4 - 13", "")))[0], "Unknown")
# a closure with mileposts over the summit stays the "open?" answer's, and a planned one is left out
check("LCC: full closure", chains(lcc(LCC_MSG, kind="closures", full=True))[0], "Unknown")
check("LCC: not started yet", chains(lcc(LCC_MSG, start_h=5))[0], "Unknown")
# the live case of 2027-01-02: untouched 52 h, still on UDOT's list -> its rule; untouched 3+ days -> dropped, Unknown
a, d = chains(lcc(LCC_MSG, hours=52))
check("LCC: old but listed", (a, "over the summit at MP 12.16, updated Tue 2:04 PM MST" in d), ("Traction devices required (eastbound)", True))
check("LCC: untouched 3+ days", chains(lcc(LCC_MSG, hours=80))[0], "Unknown")
check("said_mps", [u.said_mps(m, r) for m, r in [(LCC_MSG, "SR 210"), ("Crash, WB US-189 at MP 18 (Wasatch County)", "US 189"),
                                                 ("Traction devices required SR-2100 MP 4 - 13", "SR 210"), ("EB I-80 MP 129.5 to 145", "I-80"),
                                                 ("Traction devices required on US-40", "US 40"),
                                                 ("Traction Devices Required I-80 EB MP 145 - 2 Lanes Blocked", "I-80"),
                                                 ("Traction Devices Required SR-210 at SR-209 MP 12", "SR 210"),
                                                 ("Traction Devices Required SR-210 Both Directions MP 4 \u2013 13", "SR 210"),
                                                 ("SR-210 MP 4 to MP 13", "SR 210"),
                                                 ("Traction Devices Required SR-210 MP 4 - 13. No Lanes Blocked", "SR 210"),
                                                 ("Traction Devices Required I-80 EB MP 145 - 2 Left Lanes Blocked", "I-80"),
                                                 ("Traction Devices Required SR-210 MP 4 - 13 No Lanes Blocked", "SR 210")]],
      [(4.0, 13.0), (18.0, 18.0), None, (129.5, 145.0), None, (145.0, 145.0), None, (4.0, 13.0), (4.0, 13.0), (4.0, 13.0), (145.0, 145.0), (4.0, 13.0)])
check("summit_mp from the lead camera", (st_l.alerts["summit_mp"], found([event(ALL, *TOP)])["summit_mp"]), (12.16, 34.21))

# the page: the full answers block says it; the stored history keeps 'Unknown' (no board change note)
html = b.verdict(st, "unknown", "UT", TZ, "Daniels Summit")
check("verdict shows the rule", "<strong>Traction devices required</strong>" in html, True)
check("verdict has no Unknown chains", "Do I need chains?</dt><dd><strong>Unknown" in html, False)
check("history answer unchanged", {q: a for q, a, _ in b.answers(st, "unknown", "UT")[0]}["Chains?"], "Unknown")

print("alert_chains:", "OK" if not bad else f"{bad} FAILED")
sys.exit(1 if bad else 0)
