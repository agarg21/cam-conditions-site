#!/usr/bin/env python3
"""ODOT OHGO feeds as collect.py keeps them (no network): missing-value codes become None, sensor times are Ohio local time,
no sentence with a phone number, email or link survives, the key never sits in a URL, and the usable-answer rules.
Run after touching scripts/oh_ohgo.py or the Ohio lines of collect.py."""
import json
import os
import sys
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
import collect  # noqa: E402
import oh_ohgo as o  # noqa: E402
import reports  # noqa: E402

bad = 0


def check(what, got, want):
    global bad
    if got != want:
        bad += 1
        print(f"WRONG {what}: got {got!r}, want {want!r}")


# weather-sensor-sites in the 2026-12-25 shape (docs/discovery/feeds.txt)
WX = {"lastUpdated": "2026-12-26T00:17:52.1Z", "results": [
    {"links": [{"href": "https://publicapi.ohgo.com/api/v1/weather-sensor-sites/200001", "rel": "self"}], "id": "200001",
     "latitude": 40.7332, "longitude": -83.8236, "location": "D01 OH002F HAR SR235 16.00- SR235 @ SR309", "description": "",
     "severe": False, "condition": "", "averageAirTemperature": "31.5",
     "atmosphericSensors": [{"airTemperature": 31.5, "dewpointTemperature": 28.0, "humidity": 80, "averageWindSpeed": 5.0,
                             "maximumWindSpeed": 9.0, "windDirection": "W", "pressure": -9999999, "precipitation": "None",
                             "precipitationRate": -9999999, "precipitationAccumulation": -1, "precipitationintensity": "None",
                             "visibility": -1, "lastUpdate": "2026-12-25T19:10:02"}],
     "surfaceSensors": [{"name": "SR309 EB Roadway", "status": "Unknown", "surfaceTemperature": -9999999,
                         "subSurfaceTemperature": -9999999.0, "lastUpdate": "2026-12-25T19:10:02"},
                        {"name": "I-75 NB Roadway", "status": "Snow Watch", "surfaceTemperature": 30, "lastUpdate": "2026-12-25T19:10:02"}]}]
      + [{"id": str(i), "latitude": 40.0, "longitude": -83.0, "location": f"site {i}", "surfaceSensors": []} for i in range(120)]}
s = o.slim_wx(WX)
site = s["sites"][0]
check("site fields", sorted(site), ["air", "atm", "condition", "id", "lat", "location", "lon", "severe", "surface"])
check("no links kept", "links" in json.dumps(s), False)
check("empty condition", site["condition"], None)
check("air from a string", site["air"], 31.5)
check("missing surface temp", site["surface"][0]["temp"], None)
check("Unknown kept as ODOT's word (pages never show it as dry)", site["surface"][0]["status"], "Unknown")
check("Snow Watch", (site["surface"][1]["status"], site["surface"][1]["temp"]), ("Snow Watch", 30))
check("precipitation 'None' word", site["atm"][0]["precip"], None)
check("visibility -1", site["atm"][0]["visibility"], None)
check("usable wx (121 sites)", reports.usable(o.WX_FILE, s), True)
check("a short wx list is not an answer", reports.usable(o.WX_FILE, o.slim_wx({"results": WX["results"][:5]})), False)
check("an error body is not an answer", reports.usable(o.WX_FILE, o.slim_wx({"message": "Unauthorized"})), False)

# sensor times: Ohio local (EST in December): 19:10:02 local = 00:10:02Z next day
t = o.local_time("2026-12-25T19:10:02")
check("local time", t.astimezone(timezone.utc), datetime(2026, 12, 26, 0, 10, 2, tzinfo=timezone.utc))
check("summer time is EDT", o.local_time("2026-07-01T12:00:00").astimezone(timezone.utc).hour, 16)
check("bad time", o.local_time("garbage"), None)

# incidents: ODOT's sentence kept, private sentences dropped
INC = {"lastUpdated": "2026-12-25T22:18:11Z", "results": [
    {"id": "1", "latitude": 41.6, "longitude": -83.5, "category": "Other Incident", "direction": "Both Directions",
     "routeName": "SR-2", "roadStatus": "Closed", "location": "SR-2 Westbound.", "links": [{"href": "x", "rel": "self"}],
     "description": "SR-2 CLOSED in BOTH DIRECTIONS at Holloway Rd (MM: 9.1), due to utility emergency other incident. Use alternate route.",
     "roadClosureDetails": None},
    {"id": "2", "category": "Crash", "roadStatus": "Open", "routeName": "I-71",
     "description": "Crash on I-71 NB at MM 120. Call 614-555-0100 for info. Details at https://www.ohgo.com/x\nContact jdoe@dot.ohio.gov",
     "roadClosureDetails": {"closureType": "Lane", "note": "Crew lead 6145550100.", "points": [1, 2]}}]}
inc = o.slim_incidents(INC)["incidents"]
check("closure sentence kept", inc[0]["description"],
      "SR-2 CLOSED in BOTH DIRECTIONS at Holloway Rd (MM: 9.1), due to utility emergency other incident. Use alternate route.")
check("road status", (inc[0]["roadStatus"], inc[0]["routeName"], inc[0]["closure"]), ("Closed", "SR-2", None))
check("phone, link and email sentences dropped", inc[1]["description"], "Crash on I-71 NB at MM 120.")
check("closure details: scalars only, private text dropped", inc[1]["closure"], {"closureType": "Lane", "note": None})
check("no incident is an answer", reports.usable(o.INC_FILE, o.slim_incidents({"lastUpdated": "2026-12-26T00:17:52Z", "results": []})), True)
check("an error body is not an answer", reports.usable(o.INC_FILE, {"message": "Unauthorized"}), False)
check("a slimmed 200 error body is not an answer", reports.usable(o.INC_FILE, o.slim_incidents({"message": "Authorization has been denied"})), False)
check("collect's slimmed error body is not an answer",
      reports.usable(o.INC_FILE, json.loads(collect.slim(o.INC_FILE, b'{"message":"denied"}', set()))), False)
for raw, want in (("Lane closed. Project contact: John Smith, ODOT District 4.", "Lane closed."),
                  ("Shoulder work.\nCrew lead Jane Doe", "Shoulder work."),
                  ("Bridge work. Supervisor: Bob Roe on site.", "Bridge work."),
                  ("Lanes closed near St. Clairsville.", "Lanes closed near St. Clairsville."),
                  ("Lane closed while crew repairs guardrail. SR-2 CLOSED in BOTH DIRECTIONS at Holloway Rd.",
                   "Lane closed while crew repairs guardrail. SR-2 CLOSED in BOTH DIRECTIONS at Holloway Rd."),
                  ("Utility crew on scene. Use alternate route.", "Utility crew on scene. Use alternate route."),
                  ("Bridge inspection; inspector on site. Right lane closed.", "Bridge inspection; inspector on site. Right lane closed."),
                  ("Right lane closed. Contact John Smith with questions. Use caution.", "Right lane closed. Use caution."),
                  # ODOT repeats a sentence word for word: kept once (Q5 P3, 2026-12-26)
                  ("Ramp closed for crash. Ramp closed for crash.", "Ramp closed for crash."),
                  ("Right lane closed.\nright lane  closed. Use caution.", "Right lane closed. Use caution."),
                  ("Exit at St. Clairsville. Detour via St. Clairsville.", "Exit at St. Clairsville. Detour via St. Clairsville."),
                  ("Closed at Holloway Rd. Closed at Holloway Rd.", "Closed at Holloway Rd. Closed at Holloway Rd."),
                  ("Lane closed. Lane closed east of Zanesville.", "Lane closed. Lane closed east of Zanesville."),
                  # a name split at a title or an initial (Q5 P3, 2026-12-26): the name goes, the facts around it stay
                  ("Supervisor Mr. John Smith on site.", None),
                  ("Bridge work near Main St. Supervisor Mr. J. Smith on site. Lane closed.", "Bridge work near Main St. Lane closed."),
                  ("Lane closed. Supervisor J. Smith on site.", "Lane closed."),
                  ("Contact Dr. Jane Roe for detours. Use caution.", "Use caution."),
                  ("Crew lead J Doe on scene. Right lane closed.", "Right lane closed."),
                  ("Supervisor John S. on site. Ramp open.", "Ramp open."),
                  ("Foreman is Mr. Bob Roe. Shoulder closed.", "Shoulder closed."),
                  ("Call Mr. Smith 614-555-0100. Lane closed.", "Lane closed."),
                  ("Supervisor Mr. Smith on site at Main St. Lane closed.", "Lane closed."),
                  ("Inspector on I-70 ramp. Exit 1 at US 22.", "Inspector on I-70 ramp. Exit 1 at US 22."),
                  ("Lane closed near Exit A. Use caution.", "Lane closed near Exit A. Use caution."),
                  # a direction letter, exit letter or 'Dr.' next to a dropped sentence is a road fact, kept (review 12-26)
                  ("Lane closed on I-70 W. Call 614-555-0100 for info.", "Lane closed on I-70 W."),
                  ("Right lane closed on I-71 N. Questions: 614-555-0100.", "Right lane closed on I-71 N."),
                  ("Ramp closed at Exit B. Supervisor John Smith on site.", "Ramp closed at Exit B."),
                  ("Supervisor John Smith on site near Exit A. Ramp closed.", "Ramp closed."),
                  ("Supervisor John Smith at Oak Dr. Right lane closed.", "Right lane closed."),
                  ("Lane closed on US 33 E. Info at www.ohgo.com. Use caution.", "Lane closed on US 33 E. Use caution."),
                  ("See www.ohgo.com for I-77 S. Left lane closed.", "Left lane closed."),
                  # pre-existing leaks the 12-26 reviewer found (Q5 P3, 2026-12-27): 7-digit and line-split phones, names with no
                  # role word, more role words, all-caps names, bare domains; plain all-caps words after a role word stay
                  ("Call 555-0100.", None),
                  ("Lane closed. Call 555-0100 for info.", "Lane closed."),
                  ("Lane closed. Questions 555.0100. Use caution.", "Lane closed. Use caution."),
                  ("Right lane closed. Call 614-\n555-0100.", "Right lane closed."),
                  ("Lane closed. Call (614)\n555-0100. Use caution.", "Lane closed. Use caution."),
                  ("Lane closed. Info 555-\n0100.", "Lane closed."),
                  ("Lane closed on I-270\nRamp open.", "Lane closed on I-270 Ramp open."),
                  ("Mr. John Smith on site. Lane closed.", "Lane closed."),
                  ("Lane closed. Ms. Roe has details.", "Lane closed."),
                  ("Engineer John Smith on site. Lane closed.", "Lane closed."),
                  ("Trooper Jane Doe on scene. Right lane closed.", "Right lane closed."),
                  ("Trooper on scene. Traffic manager on site. Right lane closed.",
                   "Trooper on scene. Traffic manager on site. Right lane closed."),
                  ("LANE CLOSED. SUPERVISOR JOHN SMITH ON SITE.", "LANE CLOSED."),
                  ("CREW LEAD J. SMITH ON SCENE. LANE CLOSED.", "LANE CLOSED."),
                  ("CONTACT MR. SMITH. ROAD CLOSED.", "ROAD CLOSED."),
                  ("INSPECTOR ON SITE. LANE CLOSED.", "INSPECTOR ON SITE. LANE CLOSED."),
                  ("ROAD CLOSED. CREW WORKING NEAR BRIDGE. FOREMAN PRESENT.", "ROAD CLOSED. CREW WORKING NEAR BRIDGE. FOREMAN PRESENT."),
                  ("ROUTE 5 CLOSED AT US 63. ENGINEER ON SCENE DUE TO FLOODING.", "ROUTE 5 CLOSED AT US 63. ENGINEER ON SCENE DUE TO FLOODING."),
                  ("Lane closed. See ohgo.com for detours.", "Lane closed."),
                  ("ROAD CLOSED. DETAILS AT MODOT.ORG.", "ROAD CLOSED."),
                  ("CLOSED AT I-70.US 40 OPEN.", "CLOSED AT I-70.US 40 OPEN."),
                  ("Closed at Oak Dr. Detour posted.", "Closed at Oak Dr. Detour posted."),
                  ("Lane closed 0700-1530 daily. Exit 123 to Exit 125.", "Lane closed 0700-1530 daily. Exit 123 to Exit 125."),
                  ("Closed between MM 101.5 and MM 104.2.", "Closed between MM 101.5 and MM 104.2."),
                  # review 2026-12-27 (FAIL -> fixed): more leak shapes; work hours, mileposts and line breaks after a route stay
                  ("Lane closed. Call 555 0100.", "Lane closed."),
                  ("Lane closed. Call 5550100.", "Lane closed."),
                  ("Lane closed. Call 555–0100.", "Lane closed."),
                  ("LANE CLOSED. SUPERVISOR J SMITH ON SITE.", "LANE CLOSED."),
                  ("LANE CLOSED. MR SMITH ON SITE.", "LANE CLOSED."),
                  ("MRS ROE ON SITE. LANE CLOSED.", "LANE CLOSED."),
                  ("Engineer John O'Brien on site. Lane closed.", "Lane closed."),
                  ("Engineer Mary-Ann Smith on site. Lane closed.", "Lane closed."),
                  ("Officer Ian McDonald on site. Lane closed.", "Lane closed."),
                  ("LANE CLOSED. ENGINEER JOHN O'BRIEN ON SITE.", "LANE CLOSED."),
                  ("Lane closed 700-1530 daily.", "Lane closed 700-1530 daily."),
                  ("Lane closed 900-1500 daily. Use caution.", "Lane closed 900-1500 daily. Use caution."),
                  ("ROAD CLOSED 800-1700 DAILY.", "ROAD CLOSED 800-1700 DAILY."),
                  ("Closed MM 225.1000 area.", "Closed MM 225.1000 area."),
                  ("Closed on SR 315.\n0700-1530 daily.", "Closed on SR 315. 0700-1530 daily."),
                  ("Right lane closed on US 250.\n1500 ft ahead.", "Right lane closed on US 250. 1500 ft ahead."),
                  ("Closed on I-270.\n2026 bridge work.", "Closed on I-270. 2026 bridge work."),
                  ("Closed on CR 555.\n1234 Main St detour.", "Closed on CR 555. 1234 Main St detour."),
                  ("ROAD CLOSED.INFO TO FOLLOW.", "ROAD CLOSED.INFO TO FOLLOW."),
                  ("ROUTE 5 CLOSED. COUNTY ENGINEER REPORTS WATER OVER ROADWAY.", "ROUTE 5 CLOSED. COUNTY ENGINEER REPORTS WATER OVER ROADWAY."),
                  ("TROOPER INVESTIGATING CRASH.", "TROOPER INVESTIGATING CRASH."),
                  ("Closed at milepost 225.1000.", "Closed at milepost 225.1000."),
                  ("INSPECTOR ROUTE AA BRIDGE.", "INSPECTOR ROUTE AA BRIDGE."),
                  ("MANAGER US HWY 63 DETOUR.", "MANAGER US HWY 63 DETOUR."),
                  # reviewer P3s 2026-12-27 (Q5): a role word and one surname, two initials, a phone word a few words away or
                  # split at '?'; work hours on the quarter hour, a place named after someone, Title Case plain words stay
                  ("Trooper Doe on scene. Right lane closed.", "Right lane closed."),
                  ("Lane closed. Officer Smith directing traffic.", "Lane closed."),
                  ("Lane closed. Officer Smith.", "Lane closed."),
                  ("Trooper Reed on scene. Lane closed.", "Lane closed."),
                  ("Supervisor John Manning on site. Lane closed.", "Lane closed."),
                  ("Officer A. Smith on site. Lane closed.", "Lane closed."),
                  ("Officer Alfred Jones on site. Lane closed.", "Lane closed."),
                  ("Lane closed. J.R. Smith on site.", "Lane closed."),
                  ("Lane closed. Questions? 555 0100.", "Lane closed."),
                  ("Lane closed. Questions? 555 0100. Use caution.", "Lane closed. Use caution."),
                  ("Lane closed. Call ODOT at 555 0100.", "Lane closed."),
                  ("Hotline open 555-0100. Lane closed.", "Lane closed."),
                  ("Lane closed. Call 614-1234.", "Lane closed."),
                  ("Officer Directing Traffic. Lane closed.", "Officer Directing Traffic. Lane closed."),
                  ("Engineer Notified. Ramp closed.", "Engineer Notified. Ramp closed."),
                  ("Contact Dispatch for detours. Lane closed.", "Contact Dispatch for detours. Lane closed."),
                  ("County Engineer Office reports flooding.", "County Engineer Office reports flooding."),
                  ("Trooper On Scene. Trooper En Route.", "Trooper On Scene. Trooper En Route."),
                  ("TROOPER DOE ON SCENE. LANE CLOSED.", "TROOPER DOE ON SCENE. LANE CLOSED."),
                  ("Closed on U.S. 33 at Main St. Use caution.", "Closed on U.S. 33 at Main St. Use caution."),
                  ("Closed on U.S. Route 33. N.B. Lanes closed.", "Closed on U.S. Route 33. N.B. Lanes closed."),
                  ("Work zone 900-1500. Lane closed.", "Work zone 900-1500. Lane closed."),
                  ("Closed near Mr. Rogers Park. Use caution.", "Closed near Mr. Rogers Park. Use caution."),
                  ("Questions? See signs. Lane closed.", "Questions? See signs. Lane closed."),
                  ("Info?\n2026 bridge work.", "Info? 2026 bridge work."),
                  ("Information: lane closed 900 1500 daily.", "Information: lane closed 900 1500 daily."),
                  ("Lane closed at Inspector Dr. Detour posted.", "Lane closed at Inspector Dr. Detour posted."),
                  # review 2026-12-27 (FAIL -> fixed): agency and status words, place names after initials, compass pairs stay;
                  # a surname before a plain word or an agency in brackets goes
                  ("Closed at M.L. King Jr. Blvd.", "Closed at M.L. King Jr. Blvd."),
                  ("Lane closed in S.E. Ohio. Use caution.", "Lane closed in S.E. Ohio. Use caution."),
                  ("Expect delays in N.E. Ohio.", "Expect delays in N.E. Ohio."),
                  ("Closed at D.C. Ave. Use T.R. Bridge.", "Closed at D.C. Ave. Use T.R. Bridge."),
                  ("Closed at J.F. Kennedy Memorial Pkwy.", "Closed at J.F. Kennedy Memorial Pkwy."),
                  ("Closed near S.E. Johnson County line.", "Closed near S.E. Johnson County line."),
                  ("Deputy Sheriff on scene. Contact Police.", "Deputy Sheriff on scene. Contact Police."),
                  ("Officer Onsite. Trooper Here. Officer Present. Contact Us.",
                   "Officer Onsite. Trooper Here. Officer Present. Contact Us."),
                  ("Officer Smith Directing traffic. Lane closed.", "Lane closed."),
                  ("Officer Doe And crew on site. Lane closed.", "Lane closed."),
                  ("Officer Smith (OSP) on scene. Lane closed.", "Lane closed."),
                  ("Trooper Lee/OSP on scene. Lane closed.", "Lane closed.")):
    check(f"clean {raw!r}", o.clean(raw), want)
check("NaN air temperature", o.slim_wx({"results": [{"averageAirTemperature": "NaN"}]})["sites"][0]["air"], None)
check("a Z time is UTC", o.local_time("2026-12-26T00:17:52.1Z").astimezone(timezone.utc).hour, 0)

# collect.py: key only in the header, both files slimmed
os.environ["OHGO_KEY"] = "SECRETKEY123"
for k in ("IDAHO511_KEY", "UDOT_KEY", "ODOT_KEY"):
    os.environ.pop(k, None)
fd = collect.keyed_feeds()
check("two Ohio feeds", sorted(k for k in fd if k.startswith("ohgo_")), ["ohgo_incidents.json", "ohgo_wx.json"])
check("key never in a URL", any("SECRETKEY123" in v[0] for v in fd.values()), False)
check("key in the Authorization header", fd["ohgo_wx.json"][1].get("Authorization"), "APIKEY SECRETKEY123")
check("collect slims wx", json.loads(collect.slim("ohgo_wx.json", json.dumps(WX).encode(), set()))["sites"][0]["surface"][0]["temp"], None)
check("collect slims incidents", "614-555" in collect.slim("ohgo_incidents.json", json.dumps(INC).encode(), set()).decode(), False)
check("in SLIM", set(o.FILES) <= collect.SLIM, True)

# /states/ohio/ (Ohio build 1b): statewide()
check("place", o.place("D01 OH002F HAR SR235 16.00- SR235 @ SR309"), ("SR-235", "SR-235 at SR-309", "Hardin County"))
check("place, interstate and Van Wert", o.place("D01 X VAN IR75 1.00- IR75 @ US30"), ("I-75", "I-75 at US-30", "Van Wert County"))
check("place, other shape kept", o.place("surface sensor location"), (None, "surface sensor location", None))
check("route direction letter", o.route_words("IR270N @ US23"), "I-270 at US-23")
check("place, none", o.place(None), (None, None, None))
for w, lv in (("Dry", "clear"), ("Wet", "caution"), ("Trace Wet", "caution"), ("Chemically Wet", "caution"), ("Snow Watch", "watch"),
              ("Ice Watch", "watch"), ("Ice Warning", "snowice"), ("Unknown", "unknown"), ("Something new", "unknown"), (None, "unknown"),
              ("Device Error", "unknown"), ("Service", "unknown"), ("Notice", "unknown"), ("Chemically Wet", "caution")):
    check(f"sensor word {w}", o.sensor_level(w), lv)
NOW = datetime(2026, 12, 26, 0, 20, tzinfo=timezone.utc)  # 19:20 EST
def site(i, *sens, loc="D01 OH002F HAR SR235 16.00- SR235 @ SR309"):
    return {"id": str(i), "location": loc, "surface": [{"name": n, "status": w, "t": t} for n, w, t in sens]}
SW = {"sites": [site(1, ("SR309 EB Roadway", "Unknown", "2026-12-25T19:10:02")),             # Unknown: no current reading
                site(2),                                                                     # no surface sensor
                site(3, ("A", "Dry", "2026-12-25T19:10:02"), ("B", "Ice Watch", "2026-12-25T19:10:02")),
                site(4, ("A", "Snow", "2026-12-25T15:10:02")),                               # 5 h old: no current reading, never snow
                site(5, ("A", "Dry", "2026-12-25T19:10:02"), loc="D08 X FRA IR70 1.00- IR70 @ US40"),
                site(6, ("A", "Wet", "2026-12-25T19:00:00"))]}
sw = o.statewide(SW, {"lastUpdated": "x", "incidents": [
    {"routeName": "SR-2 West Both Directions", "roadStatus": "Closed", "description": "SR-2 CLOSED in BOTH DIRECTIONS."},
    {"routeName": "I-71 North", "roadStatus": "Partially Closed", "description": "Right lane closed."},
    {"routeName": "US-33 East", "roadStatus": "Open", "description": "Crash on shoulder."}]}, NOW)
check("current sites", [x["id"] for x in sw["sites"]], ["3", "6", "5"])
check("worst sensor leads", (sw["sites"][0]["word"], sw["sites"][0]["lv"]), ("Ice Watch", "watch"))
check("classes", sw["cls"], {"watch": 1, "caution": 1, "clear": 1})
check("no current reading (Unknown, stale)", sw["none"], 2)
check("no surface sensor", sw["no_sensor"], 1)
check("closures", [r["route"] for r in sw["closed"]], ["SR-2"])
check("partial", [r["route"] for r in sw["partial"]], ["I-71"])
check("open incident not a closure", [r["route"] for r in sw["other"]], ["US-33"])
check("incident list loaded", sw["inc"], True)
check("error body: no incident list", o.statewide(SW, {"incidents": [], "error": True}, NOW)["inc"], False)
check("nothing at all", o.statewide(None, None, NOW), None)
check("only incidents", o.statewide(None, {"lastUpdated": "x", "incidents": []}, NOW)["sites"], [])

# Ohio build 1c: a road page's share (route=) of the same files
INC = {"lastUpdated": "x", "incidents": [
    {"routeName": "I-70 West", "roadStatus": "Closed", "description": "I-70 CLOSED westbound."},
    {"routeName": "I-71 North", "roadStatus": "Partially Closed", "description": "Right lane closed."},
    {"routeName": "I-270 North", "roadStatus": "Closed", "description": "I-270 closed."}]}
SW70 = {"sites": SW["sites"] + [site(7, ("A", "Unknown", "2026-12-25T19:10:02"), loc="D07 X MOT IR70 2.00- IR70 @ IR75"),
                                site(8, ("A", "Snow Watch", "2026-12-25T19:10:02"), loc="D08 X FRA IR270 1.00- IR270 @ IR70")]}
r70 = o.statewide(SW70, INC, NOW, route="I-70")
check("road: its sites only (not I-270 at I-70)", [x["id"] for x in r70["sites"]], ["5"])
check("road: total = sites on the road", r70["total"], 2)
check("road: Unknown on the road is no current reading", r70["none"], 1)
check("road: its closures only", [r["route"] for r in r70["closed"]], ["I-70"])
check("road: other road's partial left out", r70["partial"], [])
r71 = o.statewide(SW70, INC, NOW, route="I-71")
check("road with no sensor sites", (r71["sites"], r71["total"], r71["none"]), ([], 0, 0))
check("road: partial kept", [r["route"] for r in r71["partial"]], ["I-71"])
check("nothing loaded: hub still says so", (o.nothing()["wx"], o.nothing()["inc"], o.nothing()["sites"]), (False, False, []))
check("hub unchanged by the road filter", [x["id"] for x in o.statewide(SW70, INC, NOW)["sites"]], ["8", "3", "6", "5"])

# 2026-12-27: ODOT's second dash before the place ('- I-76 WB at I-77 Ramp' on the hub) and the hub's route order
check("place, ODOT's second dash", o.place("D04 X SUM IR76 12.30 - - IR76 WB @ IR77 Ramp"), ("I-76", "I-76 WB at I-77 Ramp", "Summit County"))
check("place, en dash", o.place("D04 X SUM IR76 12.30 - \u2013 IR76 WB @ IR77 Ramp")[1], "I-76 WB at I-77 Ramp")
check("place, plain unchanged", o.place("D01 OH002F HAR SR235 16.00- SR235 @ SR309")[1], "SR-235 at SR-309")
# 2026-12-27: 11 live sites showed ODOT's codes whole ('D06 OH104F DEL I-71 130.70 at US-36'); the hub's strings as shown, and spaced routes
for loc, want in (("D03 OH142F ERI SR-2 01.11- SR-2 on Bay Bridge", ("SR-2", "SR-2 on Bay Bridge", "Erie County")),
                  ("D03 OH142F ERI SR 2 01.11- SR 2 on Bay Bridge", ("SR-2", "SR-2 on Bay Bridge", "Erie County")),
                  ("D04 OH082F TRU I-80 EB at I-80 & US-62", ("I-80", "I-80 EB at I-80 & US-62", "Trumbull County")),
                  ("D05 OH013 KNO SR-13 mm 3.66", ("SR-13", "SR-13 mm 3.66", "Knox County")),
                  ("D06 OH104F DEL I-71 130.70 at US-36", ("I-71", "I-71 at US-36", "Delaware County")),
                  ("D06 OH104F DEL IR 71 130.70 @ US 36", ("I-71", "I-71 at US-36", "Delaware County")),
                  ("D09 OH219F SCI  SR-823 over Lucasville-Minford Rd.", ("SR-823", "SR-823 over Lucasville-Minford Rd.", "Scioto County")),
                  ("D10 OH033F HOC US-33 at Hocking County Garage", ("US-33", "US-33 at Hocking County Garage", "Hocking County")),
                  ("D10 OH221G HOC", (None, None, "Hocking County")),
                  ("D12 OH194F LAK I-90 EB 195.6- I-90 at SR-615", ("I-90", "I-90 at SR-615", "Lake County")),
                  ("D12 OH211F LAK I-90 WB at OH86 (Painesville Warren Rd)", ("I-90", "I-90 WB at OH86 (Painesville Warren Rd)", "Lake County")),
                  ("D06 X FRA IR 270 12.50 - - IR 270 @ US 23", ("I-270", "I-270 at US-23", "Franklin County")),  # review P2: second dash
                  ("D06 X DEL I-71 SB 1.5 - - I-71 @ US 36", ("I-71", "I-71 at US-36", "Delaware County")),
                  ("D05 OH013 KNO SR 13 2.5 miles N of Mt Vernon", ("SR-13", "SR-13 2.5 miles N of Mt Vernon", "Knox County")),  # a distance
                  ("D05 OH013 KNO SR-13 2.50 mi N of SR-3", ("SR-13", "SR-13 2.50 mi N of SR-3", "Knox County")),
                  ("D05 OH013 KNO SR-13 2.50 over Kokosing River", ("SR-13", "SR-13 over Kokosing River", "Knox County")),
                  ("D05 X KNO SR 13 12.5 I-71 ramp", ("SR-13", "I-71 ramp", "Knox County")),  # review P2: route before the milepost
                  ("D05 X KNO SR-13 12.5- I-71 ramp", ("SR-13", "I-71 ramp", "Knox County")),
                  ("D05 X KNO SR 13 2.5 - 3 mi N of X", ("SR-13", "SR-13 2.5 - 3 mi N of X", "Knox County")),  # a range kept whole
                  ("D01 X ZZZ SR2 foo", (None, "D01 X ZZZ SR-2 foo", None)),          # no county we know: kept whole
                  ("US-33 2 miles east of town", (None, "US-33 2 miles east of town", None))):
    check(f"other place {loc!r}", o.place(loc), want)
check("route order", sorted(["SR-2", "I-270", "US-6", "I-70", "SR-13", "I-71", None, "US-127", "I-480", "SR-2A", "CR-5"], key=o.route_key),
      ["I-70", "I-71", "I-270", "I-480", "US-6", "US-127", "SR-2", "SR-2A", "SR-13", "CR-5", None])

print(f"oh_ohgo: {bad} wrong" if bad else "oh_ohgo: all right")
sys.exit(1 if bad else 0)
