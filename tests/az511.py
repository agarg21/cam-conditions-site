#!/usr/bin/env python3
"""ADOT az511 on the Arizona road pages (OWNER D62a; no network): slim() keeps only our routes and no private sentence or
detour text; which events close the road, which are crashes, ramps or road work; ended and far-future events are left out;
I-17's Phoenix-area events are left out (min_lat); the headline never says clear, a closure names its direction, stations
are point readings ('no reading' is never dry), an error body is no answer, and refused cameras say AZ511 is refusing us.
Run it after touching scripts/az511.py or az_road_page()."""
import json
import os
import sys
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
import az511 as a  # noqa: E402
import build_site as b  # noqa: E402

bad = 0


def check(cond, what):
    global bad
    if not cond:
        bad += 1
        print("WRONG", what)


NOW = datetime(2026, 12, 28, 19, 30, tzinfo=timezone.utc)
ts = lambda d: int((NOW + d).timestamp())
cfg = json.load(open(os.path.join(HERE, "..", "config", "corridors.json")))["ready"]
I17 = next(c for c in cfg if c["slug"] == "i-17-arizona")
I40 = next(c for c in cfg if c["slug"] == "i-40-arizona")


def ev(i, route, desc, typ, sub, full=False, lat=34.5, lon=-111.9, way="North", start=-1, end=None, **k):
    return {"ID": i, "RoadwayName": route, "DirectionOfTravel": way, "Description": desc, "EventType": typ, "EventSubType": sub,
            "IsFullClosure": full, "Severity": "Major", "LanesAffected": "No Data", "StartDate": ts(timedelta(hours=start)),
            "PlannedEndDate": ts(timedelta(hours=end)) if end is not None else None, "LastUpdated": ts(timedelta(minutes=-5)),
            "Latitude": lat, "Longitude": lon, "Details": "call 602-555-1212", "DetourInstructions": "Use SR 260", **k}


RAW = [ev(1, "I-17", "Road closed due to fire on I-17 Northbound Near Gen Crook TR (MP 285).", "closures", "Road closed due to wildfire", True),
       ev(2, "I-17", "Crash blocking the left lane on I-17 Northbound Near Cherry Rd (MP 281).", "accidentsAndIncidents", "crashLlane", lat=34.53),
       ev(3, "I-40", "Disabled vehicle on the on ramp on I-40 Eastbound Near Bellemont (MP 185).", "accidentsAndIncidents", "C34onramp", lat=35.23, lon=-111.8, way="East"),
       ev(4, "I-40", "Off ramp closed on I-40 Westbound at Exit 195.", "closures", "offrampclosed", True, lat=35.19, lon=-111.65, way="West"),
       ev(5, "I-40", "Construction work on I-40 Eastbound from MP 269 to MP 271 . Width Restriction: 16ft", "roadwork", "constructionWork", lat=34.97, lon=-110.45, way="East", start=-48, end=48),
       ev(6, "I-40", "Old crash on I-40 Westbound.", "accidentsAndIncidents", "accident", lat=35.0, lon=-110.0, way="West", start=-10, end=-1),
       ev(7, "I-40", "Road closed on I-40 Eastbound from MP 252 to MP 253 . All lanes closed.", "closures", "constructionWork", True, lat=35.03, lon=-110.72, way="East", start=48, end=52),
       ev(8, "I-40", "Road closed on I-40 Eastbound at MP 300 . All lanes closed.", "closures", "constructionWork", True, lat=35.0, lon=-110.0, way="East", start=24 * 20, end=24 * 21),
       ev(9, "I-17", "Crash on I-17 Southbound at Indian School Rd.", "accidentsAndIncidents", "accident", lat=33.49, way="South"),
       ev(10, "SR-89A", "Road closed due to flooding on SR-89A Northbound.", "closures", "roadFlooding", True, lat=35.01),
       ev(11, "I-40-BL", "Utility Crossing on I-40-BL Northbound. All lanes closed.", "closures", "Utility Crossing", True, lat=35.19),
       ev(12, "I-17", "Crash on I-17 Northbound. Call Trooper Jane Smith at 602-555-1212 for details.", "accidentsAndIncidents", "accident", lat=34.7)]
EV = a.slim_events(RAW + [ev(100 + i, "SR-87", "Road work.", "roadwork", "road construction") for i in range(120)])
check(EV["n"] == 132 and {r["route"] for r in EV["events"]} == {"I-17", "I-40"}, "slim: our routes only, statewide count kept")
blob = json.dumps(EV)
check("555" not in blob and "Trooper" not in blob and "Details" not in blob and "SR 260" not in blob, "slim: no phone, name, details or detour")
check(a.reports_ok(EV) if hasattr(a, "reports_ok") else a.SHAPE[a.EV_FILE](EV), "usable answer")
check(not a.SHAPE[a.EV_FILE](a.slim_events({"Message": "Invalid key"})), "an error body is no answer")
check(not a.SHAPE[a.EV_FILE](a.slim_events([])), "an empty list is no answer")

WX = a.slim_wx([{"Id": 1320, "Latitude": 35.19, "Longitude": -111.73, "AirTemperature": 39.0, "SurfaceTemperature": 30.5,
                 "LevelOfGrip": "Good", "WindSpeed": 5, "LastUpdated": ts(timedelta(minutes=-20))},
                {"Id": 695, "AirTemperature": 25.7, "SurfaceTemperature": 22.8, "LevelOfGrip": "Good", "LastUpdated": ts(timedelta(hours=-4))},
                {"Id": 1319, "AirTemperature": 54.5, "SurfaceTemperature": 58.5, "LevelOfGrip": "Good", "LastUpdated": ts(timedelta(minutes=-20))},
                {"Id": 698, "AirTemperature": 45.3, "SurfaceTemperature": 39.7, "LevelOfGrip": "Good", "LastUpdated": ts(timedelta(minutes=-20))}]
               + [{"Id": 9000 + i, "LastUpdated": 0} for i in range(5)])
AL = a.slim_alerts([{"Id": 4135, "Message": "I-17 northbound closed near Camp Verde", "StartTime": ts(timedelta(hours=-1)), "EndTime": ts(timedelta(hours=20))},
                    {"Id": 4081, "Message": "SR 89A closed between approximately mileposts 387-390", "StartTime": ts(timedelta(days=-40)), "EndTime": ts(timedelta(days=60))}])

s17 = a.road(EV, WX, AL, NOW, I17)
r = s17["rows"]
check([x["id"] for x in r["closed"]] == [1] and [x["id"] for x in r["crash"]] == [2, 12], "I-17: fire closure, two crashes")
check(9 not in [x["id"] for k in r for x in r[k]], "I-17: Phoenix-area crash left out (min_lat)")
check(r["crash"][1]["desc"] == "Crash on I-17 Northbound.", "the private sentence dropped, ADOT's own kept")
check([x["id"] for x in s17["alerts"]] == [4135], "ADOT alert naming I-17 only")
check(s17["stations"] == [] and s17["of"] == 0, "I-17: no station of ours")
lv, label, said = a.headline(s17, "I-17")
check(lv == "closed" and label == "Closed northbound in 1 place", f"I-17 headline: {label}")
check(said == "ADOT: 1 closure, 2 crashes", f"I-17 board words: {said}")

s40 = a.road(EV, WX, AL, NOW, I40)
r = s40["rows"]
check(r["closed"] == [] and [x["id"] for x in r["ramp"]] == [4] and [x["id"] for x in r["incident"]] == [3], "I-40: ramp closure and disabled vehicle are not road closures")
check([x["id"] for x in r["work"]] == [5] and [x["id"] for x in r["later"]] == [7], "I-40: work now; closure in 2 days coming; 20 days out and ended left out")
check(11 not in [x["id"] for k in r for x in r[k]], "I-40-BL is not I-40")
check([x["id"] for x in s40["stations"]] == [1319, 1320] and s40["none"] == 1, "stations: ours in page order, 4 h old one is no reading, others not ours")
lv, label, said = a.headline(s40, "I-40")
check(lv == "caution" and label == "No road closure or crash on ADOT’s list; pavement at or below 32°F at 1 sensor", f"I-40 headline: {label}")
check("clear" not in label.lower() and "dry" not in label.lower(), "never clear or dry")

warm = a.road(EV, a.slim_wx([{"Id": 1319, "SurfaceTemperature": 58.5, "LevelOfGrip": "Good", "LastUpdated": ts(timedelta(minutes=-20))}]), AL, NOW, I40)
check(a.headline(warm, "I-40")[:2] == ("unknown", "No road closure or crash on ADOT’s list"), "nothing on the list: unknown, not clear")
odd = a.road(EV, a.slim_wx([{"Id": 1319, "SurfaceTemperature": 40, "LevelOfGrip": "Poor", "LastUpdated": ts(timedelta(minutes=-20))}]), AL, NOW, I40)
check(a.headline(odd, "I-40")[1].endswith("grip “Poor”"), "a grip word other than Good is named")
check(a.headline(a.road(a.slim_events({"x": 1}), WX, AL, NOW, I40), "I-40")[1] == "ADOT closure list not loaded", "events not loaded: said so")
check(a.road(None, None, None, NOW, I40) is None, "nothing loaded: None")

# the page
cams = []
man = {"cams": [{"pass": "i-17-arizona", "cam": i, "title": x["title"], "url": x["image"], "saved": False,
                 "error": "HTTP Error 403: Forbidden"} for i, x in enumerate(I17["cams"])]}
page, lv, label, said = b.az_road_page(I17, s17, cams, NOW, man)
check("AZ511’s camera server is refusing our requests" in page, "refused cameras: AZ511 named, not 'offline'")
check("Road closed due to fire on I-17 Northbound Near Gen Crook TR (MP 285)." in page, "ADOT's sentence on the page")
check("ADOT publishes no road-conditions report for I-17" in page, "no road report said")
check("/states/arizona/" not in page, "no link to a hub we do not have")
check("I-17 northbound closed near Camp Verde" in page, "ADOT notice shown")
p40, *_ = b.az_road_page(I40, s40, [], NOW, {"cams": []})
check("Milepost 190.8" in p40 and "pavement 30°F" in p40 and "1 more gave no reading in the last 3 hours" in p40, "I-40 sensors listed")
check("1 road work notice" in p40 and "Closures ADOT has planned in the next 7 days" in p40, "work folded, planned closure listed")
pn, lvn, labn, _ = b.az_road_page(I40, None, [], NOW, {"cams": []})
check(lvn == "unknown" and "did not load" in pn, "no data: says it did not load")

# review 2026-12-28: route words, a closure ending at a ramp, a rest area, a nights-only closure at noon, NB
check(all(a._ROUTE_WORD["I-40"].search(t) for t in ("I-40 between Flagstaff and Winslow", "I-40 both directions closed", "i-40 Bellemont"))
      and not any(a._ROUTE_WORD["I-40"].search(t) for t in ("I-40 BL closed", "I-40 Business closed")), "I-40 route words")
EXTRA = a.slim_events(RAW + [ev(20, "I-17", "Road closed on I-17 Northbound from the SR-169 ramp to MP 290.", "closures", "roadClosed", True, lat=34.6),
                             ev(21, "I-17", "The rest area is closed at Sunset Point (MP 252).", "closures", "restAreaClosed", True, lat=34.18),
                             ev(22, "I-17", "Road closed on I-17 Southbound at MP 300 for paving.", "closures", "roadClosed", True, lat=34.7, way="SB",
                                start=-48, end=48, RecurrenceSchedules=[{"StartDate": None, "EndDate": None, "DaysOfWeek": ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"],
                                                                        "Times": [{"StartTime": "21:00", "EndTime": "05:00"}]}])]
                      + [ev(100 + i, "SR-87", "Road work.", "roadwork", "road construction") for i in range(120)])
sx = a.road(EXTRA, None, None, NOW, I17)
ids = [x["id"] for x in sx["rows"]["closed"]]
check(20 in ids and 21 not in ids, f"ramp named as an end stays a road closure; rest area is not the road: {ids}")
# review 2026-12-29: a nights-only closure (21:00 to 05:00, 'Mon' or 'Monday', 'HH:MM' or 'HH:MM:SS') is never dropped:
# off at 12:30 PM Arizona = listed at set hours and the headline says so; at 2 AM (past midnight) = closed
check(22 not in ids and 22 in [x["id"] for x in sx["rows"]["hours"]], f"nights-only closure at noon: at set hours, kept: {sx['rows']['hours']}")
sx2 = a.road(EXTRA, None, None, NOW + timedelta(hours=13, minutes=30), I17)  # 09:00Z = 2:00 AM Arizona
check(22 in [x["id"] for x in sx2["rows"]["closed"]], "nights-only closure at 2 AM (past midnight): closed")
sx3 = a.road(EXTRA, None, None, NOW + timedelta(hours=10), I17)  # 05:30Z = 10:30 PM Arizona
check(22 in [x["id"] for x in sx3["rows"]["closed"]], "nights-only closure at 10:30 PM: closed")
import id_events  # noqa: E402
night = lambda days, t0, t1: {"StartDate": None, "PlannedEndDate": None, "Description": "x",
                              "RecurrenceSchedules": [{"DaysOfWeek": days, "Times": [{"StartTime": t0, "EndTime": t1}]}]}
two_am_tue = datetime(2026, 12, 29, 9, 0, tzinfo=timezone.utc)  # Tuesday 2:00 AM Arizona
check(id_events.running(night(["Monday"], "21:00:00", "05:00:00"), two_am_tue, a.AZ_TZ) is True, "Monday night window still on at 2 AM Tuesday")
check(id_events.running(night(["Tuesday"], "21:00:00", "05:00:00"), two_am_tue, a.AZ_TZ) is False, "Tuesday night window not on at 2 AM Tuesday")
check(id_events.running(night(["Tue"], "01:00", "03:00"), two_am_tue, a.AZ_TZ) is True, "3-letter days and HH:MM")
check(id_events.running(night(["Weekdays"], "01:00", "03:00"), two_am_tue, a.AZ_TZ) is None, "unknown day name: unreadable, never off")
check(id_events.running(night(["Tue"], "1am", "3am"), two_am_tue, a.AZ_TZ) is None, "unknown time shape: unreadable, never off")
lvh, labh, _ = a.headline({"ev": True, "rows": {"closed": [], "crash": [], "incident": [], "hours": [{"id": 1}]}, "stations": [], "alerts": []}, "I-17")
check(lvh == "caution" and "set hours" in labh, f"headline names a closure at set hours: {labh}")
# a mainline closure that names an on ramp as its end or place is the road; a closed ramp is a ramp
for t, want in (("Road closed on I-40 Eastbound from Exit 190 on ramp to Exit 195 off ramp.", "closed"),
                ("Road closed on I-40 Westbound at the Exit 195 on ramp.", "closed"),
                ("On ramp closed on I-40 Eastbound at Exit 195.", "ramp"),
                ("Off ramp closed on I-40 Westbound at Exit 195.", "ramp"),
                ("Off ramp closed on I-40 Westbound at Exit 195 . All lanes closed.", "ramp"),
                ("On ramp closed on I-40 Eastbound at Exit 190 . All lanes closed.", "ramp"),
                ("Ramp closed on I-17 Northbound at Exit 262 . All lanes closed.", "ramp"),
                ("Exit 195 off ramp closed on I-40 Westbound. All lanes closed.", "ramp"),
                ("Road closed on I-40 Eastbound from MP 252 to MP 253 . All lanes closed.", "closed")):
    check(a.kind({"full": True, "desc": t, "sub": "roadClosed"}) == want, f"{want}: {t}")
# a direction only when every closure names the same one
hd = lambda ways: a.headline({"ev": True, "rows": {"closed": [{"way_words": w} for w in ways], "crash": [], "incident": []},
                              "stations": [], "alerts": []}, "I-40")[1]
check(hd(["northbound", ""]) == "Closed in 2 places" and hd(["eastbound", "eastbound"]) == "Closed eastbound in 2 places"
      and hd(["both directions"]) == "Closed in both directions" and hd(["westbound"]) == "Closed westbound in 1 place", "closure directions")
# an ADOT notice that says the road is closed, with no closure in the event list, is never 'no road closure'
sa = a.road(None, None, {"alerts": [{"msg": "I-17 northbound is closed near Camp Verde."}]}, NOW, I17)
sa["ev"] = True
lva, laba, _ = a.headline(sa, "I-17")
check(lva == "caution" and "notice" in laba, f"closed notice: {laba}")
check(a.alert_shut("I-17 northbound closed near Camp Verde") and a.alert_shut("I-40 closed in both directions at Flagstaff.")
      and not a.alert_shut("I-40 right lane closed near Winslow.") and not a.alert_shut("I-17 off ramp closed at Exit 262.")
      and not a.alert_shut("I-17 northbound has reopened after an earlier closure near Camp Verde.")
      and not a.alert_shut("The Sunset Point rest area on I-17 is closed."), "ADOT notice words that close the road")
check(a._ROUTE_WORD["I-40"].search("Interstate 40 closed at Flagstaff") and not a._ROUTE_WORD["I-40"].search("I-40 BUSINESS closed"),
      "Interstate 40; I-40 BUSINESS is not I-40")
check(a.way_word("SB") == "southbound" and a.way_word("Northbound") == "northbound", "NB/SB and Northbound")
check(a._num("51.8") == 51.8 and a._num("28 °F") == 28.0 and a._num("") is None and a._num("n/a") is None, "temperatures sent as text")
# ADOT leaves a space before a full stop ('from MP 269 to MP 271 . Width Restriction: 16ft  12/28/2026', live 2027-01-01):
# shown without it, in the list and in the status box; ADOT's words and decimals ('MP 271.5', '.5 mile') unchanged
sp = {"desc": "Construction work on I-40 Eastbound from MP 269 to MP 271 . Width Restriction: 16ft  12/28/2026 5:00 AM to 1/29/2027 6:00 PM",
      "kind": "work"}
check(b.az_said(sp) == "Construction work on I-40 Eastbound from MP 269 to MP 271. Width Restriction: 16ft 12/28/2026 5:00 AM to 1/29/2027 6:00 PM",
      f"space before ADOT's full stop: {b.az_said(sp)}")
check(b.az_said({"desc": "Right lane closed at MP 271.5 , then .5 mile of work ."}) == "Right lane closed at MP 271.5, then .5 mile of work.",
      "decimals kept, comma and end stop tidied")
check(b.az_said({"sub": "Crash", "way_words": "eastbound"}) == "Crash eastbound" and b.az_said({}) == "ADOT event", "no sentence")
check(" . " not in b.az_event_li(dict(sp, t_start=None, t_end=None, t_upd=None), b.az511.AZ_TZ, NOW), "list row tidied")
sb = a.road({"n": 2200, "events": [{"id": 9, "route": "I-40", "way": "East", "desc": sp["desc"], "type": "accidentsAndIncidents",
                                     "sub": "Crash", "full": False, "start": ts(timedelta(hours=-1)), "end": ts(timedelta(hours=2)),
                                     "updated": ts(timedelta(minutes=-5)), "lat": 35.2, "lon": -111.2}]}, None, None, NOW, I40)
pb, *_ = b.az_road_page(I40, sb, [], NOW, {"cams": []})
check("MP 271. Width" in pb and "MP 271 . Width" not in pb, "status box and list show ADOT's sentence tidied")
check(b.az_said({"desc": "Ratio 3 : 1 ."}) == "Ratio 3 : 1.", "a spaced colon is left as ADOT wrote it")
print(f"az511: {bad} wrong" if bad else "az511: all right")
sys.exit(1 if bad else 0)
