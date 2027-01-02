#!/usr/bin/env python3
"""A long closure from a feed that gives only points (WSDOT and NDDOT alerts through build_site.road_spot(), Idaho 511 events) is
never named by the page place nearest its middle (no network).

Same defect class as US 395 'closed near Crestview' (2027-01-02, Caltrans lane list; tests/lcs_long.py): there the fix named a
long Caltrans row by its ends. Rows with only "at" points kept the old fallback: when one end had no page place within NEAR_KM,
closures.near() named the middle, so a closure from 25 km south of Fort Hall Hill to Smokey Boulder read 'near Fort Hall Hill',
and road_spot() without mileposts named where the FIRST end sits ('between A and B'). Now: no place from near(); road_spot()
gives both mileposts of a stretch ('mileposts 140 to 147', not 'at milepost 140'), or nothing when it has none (the agency's
sentence is quoted); Idaho 511 rows take both mileposts of their sentence (its location only: never a detour's milepost), and a
long stretch beats an event's lone first point. Run after touching closures.near(), road_spot() or
id_events.on_road()."""
import json
import os
import sys
from datetime import datetime, timezone

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import build_site as b  # noqa: E402
import closures  # noqa: E402
import id_events  # noqa: E402

fails = 0


def check(what, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "FAIL") + f" {what}: {got!r}" + ("" if ok else f" (want {want!r})"))


ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
READY = json.load(open(os.path.join(ROOT, "config", "corridors.json")))["ready"]
US95 = next(c for c in READY if c.get("slug") == "us-95-idaho")
I90 = next(c for c in READY if c.get("slug") == "i-90-washington")
ID_PLACES = b.road_points(US95, b.PASS_BY_SLUG)  # as idaho_road_rows() passes them
WA_SPOTS = [tuple(x) for x in I90["places"]]      # as wsdot_road_rows() passes them

FAR_S = (44.60, -116.40)        # ~25 km south of Fort Hall Hill, no US 95 page place within NEAR_KM
SMOKEY = (45.05, -116.35)       # ~8 km from Smokey Boulder
# the middle, (44.83, -116.375), is ~2 km from Fort Hall Hill: the old code said 'near Fort Hall Hill'
check("near(): long, one end unplaced: no place, never the middle", closures.near({"at": [FAR_S, SMOKEY]}, ID_PLACES, b.km), "")
check("near(): long, reversed", closures.near({"at": [SMOKEY, FAR_S]}, ID_PLACES, b.km), "")
check("near(): long, both ends placed: as before", closures.near({"at": [(44.83, -116.40), (45.11, -116.30)]}, ID_PLACES, b.km),
      "Fort Hall Hill to Smokey Boulder")
check("near(): long, both ends by one place: that place", closures.near({"at": [(47.40, -121.50), (47.50, -121.35)]},
                                                                           [("Snoqualmie Pass", 47.4245, -121.4134)], b.km), "near Snoqualmie Pass")
check("near(): short: middle, as before", closures.near({"at": [(44.82, -116.40), (44.84, -116.39)]}, ID_PLACES, b.km), "near Fort Hall Hill")
check("near(): one point, as before", closures.near({"at": [(45.11, -116.30)]}, ID_PLACES, b.km), "near Smokey Boulder")
check("near(): one point far from any place", closures.near({"at": [FAR_S]}, ID_PLACES, b.km), "")

# road_spot() (WSDOT, NDDOT): ends are (milepost or None, lat, lon)
VANTAGE, PAST_ML = (46.945, -119.99), (47.11, -118.83)  # Vantage to 34 km past Moses Lake; middle ~10 km from Moses Lake
check("road_spot: long, no mileposts, one end unplaced: nothing (the alert's sentence says where)",
      b.road_spot(I90, [(None, *VANTAGE), (None, *PAST_ML)], WA_SPOTS), "")
check("road_spot: long, mileposts far apart: mileposts, as before",
      b.road_spot(I90, [(137, *VANTAGE), (210, *PAST_ML)], WA_SPOTS), "mileposts 137 to 210")
check("road_spot: mileposts under LONG_MI but ends over LONG_KM: both mileposts, not the first",
      b.road_spot(I90, [(170.2, 47.10, -119.60), (177.9, 47.11, -119.44)], [("Ritzville", 47.118, -118.38)]), "mileposts 170 to 178")
check("road_spot: long, one milepost only (NDDOT without MPTo): nothing, not that one end",
      b.road_spot(I90, [(137.0, *VANTAGE), (None, *PAST_ML)], WA_SPOTS), "")
check("road_spot: stretch ends rounded outward", b.road_spot(I90, [(140.6, 47.10, -119.60), (145.4, 47.11, -119.44)],
                                                             [("Ritzville", 47.118, -118.38)]), "mileposts 140 to 146")
check("road_spot: long, both ends placed: as before",
      b.road_spot(I90, [(None, 47.4732, -121.7704), (None, 47.24658, -121.18588)], WA_SPOTS), "North Bend to Easton")
check("road_spot: one point with a milepost and no place: as before",
      b.road_spot(I90, [(230, 47.11, -118.83)], WA_SPOTS), "at milepost 230")
check("road_spot: one point, no milepost: between places, as before",
      b.road_spot(I90, [(None, 47.11, -118.83)], WA_SPOTS), "between Moses Lake and Ritzville")
check("road_spot: short, placed: as before", b.road_spot(I90, [(71, 47.25, -121.19), (72, 47.245, -121.18)], WA_SPOTS), "near Easton")

# Idaho 511 (id_events.on_road with the build's near)
NOW = datetime(2027, 1, 2, 7, 0, tzinfo=timezone.utc)


def idaho(msg, a, z=None):
    r = {"RoadwayName": "US-95", "DirectionOfTravel": "Both Directions", "Description": msg, "EventType": "closures", "IsFullClosure": True,
         "Severity": "None", "LastUpdated": NOW.timestamp() - 600, "StartDate": NOW.timestamp() - 3600, "PlannedEndDate": None,
         "Latitude": a[0], "Longitude": a[1]}
    if z:
        r.update(LatitudeSecondary=z[0], LongitudeSecondary=z[1])
    got = id_events.on_road(US95, id_events.slim([r]), NOW, b.km, lambda pts: closures.near({"at": pts}, ID_PLACES, b.km),
                            lambda x, y: b.norm_route(x) == b.norm_route(y))
    return (got[0]["spot"], got[0]["at_words"]) if got else None


check("Idaho: long, one end unplaced, two mileposts: both, not the middle place",
      idaho("Closure on US-95 Both Directions from MP 140 to MP 170. Road closed.", FAR_S, SMOKEY), ("mileposts 140 to 170", ""))
check("Idaho: reversed mileposts", idaho("Closure on US-95 Both Directions from MP 170 to MP 140. Road closed.", SMOKEY, FAR_S),
      ("mileposts 140 to 170", ""))
check("Idaho: stretch ends rounded outward", idaho("Closure on US-95 from MP 140.6 to MP 145.4. Road closed.", FAR_S, SMOKEY),
      ("mileposts 140 to 146", ""))
check("Idaho: long, one milepost: at it, as before", idaho("Closure on US-95 Both Directions near MP 140. Road closed.", FAR_S, SMOKEY),
      ("at milepost 140", ""))
check("Idaho: long, both placed: page places", idaho("Closure on US-95 from MP 150 to MP 170. Road closed.", (44.83, -116.40), (45.11, -116.30)),
      ("Fort Hall Hill to Smokey Boulder", "Fort Hall Hill to Smokey Boulder"))
check("Idaho: one point near a place, as before", idaho("Crash on US-95 Both Directions (MP 157.5). All lanes closed.", (45.11, -116.30)),
      ("near Smokey Boulder", "near Smokey Boulder"))
check("Idaho: one point, no place, decimal milepost kept as Idaho 511 wrote it",
      idaho("Crash on US-95 Both Directions (MP 140.0). All lanes closed.", FAR_S), ("at milepost 140.0", ""))
check("Idaho: two mileposts rounding alike: the first, as before",
      idaho("Crash on US-95 from MP 140.2 to MP 140.4. Road closed.", FAR_S), ("at milepost 140.2", ""))
# a detour's milepost is on another road (reviewer 2027-01-02): only the sentence's own location counts
check("Idaho: a detour's milepost is not an end", idaho("Closure on US-95 Both Directions near MP 140. Road closed. Detour via SH-55 (MP 5).", FAR_S),
      ("at milepost 140", ""))
check("Idaho: detour after a stretch: the stretch", idaho("Closure on US-95 Both Directions from MP 140 to MP 170. Road closed. Detour via SH-55 (MP 5).",
                                                          FAR_S, SMOKEY), ("mileposts 140 to 170", ""))
check("Idaho: 'use' another road's milepost: none", idaho("Closure on US-95 Northbound from Riggins to White Bird. Use US-12 (MP 3) instead.", FAR_S),
      ("", ""))
check("Idaho: a place with an abbreviation keeps both mileposts", idaho("Closure on US-95 Both Directions from St. Maries (MP 140) to Santa (MP 170). Road closed.",
                                                                          FAR_S, SMOKEY), ("mileposts 140 to 170", ""))
check("Idaho: MM in parentheses", idaho("Avalanche on US-95 Both Directions from MM (140) to MM (170). Road closed.", FAR_S, SMOKEY),
      ("mileposts 140 to 170", ""))
check("Idaho: an event that opens with 'Detour' keeps its own mileposts",
      idaho("Detour on US-95 Both Directions from MP 140 to MP 170. Road closed.", (45.11, -116.30)), ("mileposts 140 to 170", ""))
check("Idaho: another road's stretch in a second sentence is not this event's",
      idaho("Crash on US-95 near Smokey Boulder. Traffic rerouted onto SH-55 from MP 100 to MP 130.", (45.11, -116.30)),
      ("near Smokey Boulder", "near Smokey Boulder"))
check("Idaho: ... also with two points", idaho("Crash on US-95 near Smokey Boulder. Traffic rerouted onto SH-55 from MP 100 to MP 130.",
                                               FAR_S, SMOKEY), ("", ""))
# only the first point, a long stretch in the sentence (reviewer 2027-01-02): the stretch, not 'near' that first point
check("Idaho: first point only, long stretch: mileposts, not near the first point",
      idaho("Closure on US-95 Both Directions from MP 157 to MP 190. Road closed.", (45.11, -116.30)), ("mileposts 157 to 190", ""))
check("Idaho: first point only, short stretch: near the place, as before",
      idaho("Closure on US-95 Both Directions from MP 157 to MP 160. Road closed.", (45.11, -116.30)), ("near Smokey Boulder", "near Smokey Boulder"))
# a stretch's second end as a bare number or a place (reviewer LEFT 2027-01-02): both mileposts, or no milepost at all
check("Idaho: second end a bare number, one point: both mileposts",
      idaho("Closure on US-95 Both Directions from MP 157 to 190. Road closed.", (45.11, -116.30)), ("mileposts 157 to 190", ""))
check("Idaho: 'MP 4 - 13' unplaced: both", idaho("Closure on US-95 Both Directions MP 4 - 13. Road closed.", FAR_S), ("mileposts 4 to 13", ""))
check("Idaho: 'MP 140-170' unplaced: both", idaho("Closure on US-95 MP 140-170. Road closed.", FAR_S), ("mileposts 140 to 170", ""))
check("Idaho: 'between MP 59 and 64.5': both, outward", idaho("Closure on US-95 between MP 59 and 64.5. Road closed.", FAR_S),
      ("mileposts 59 to 65", ""))
check("Idaho: second end a street, unplaced: no milepost (the sentence says where)",
      idaho("Closure on US-95 Both Directions from MP 157 to Main St. Road closed.", FAR_S), ("", ""))
check("Idaho: first end a place, unplaced: no milepost", idaho("Closure on US-95 from Riggins (MP 195) to White Bird. Road closed.", FAR_S),
      ("", ""))
check("Idaho: first end a street, second a milepost: no milepost", idaho("Closure on US-95 from Main St to MP 190. Road closed.", FAR_S), ("", ""))
check("Idaho: '170th St' is not a milepost", idaho("Closure on US-95 from MP 140 to 170th St. Road closed.", FAR_S), ("", ""))
check("Idaho: '- 2 miles' is not a second milepost", idaho("Crash on US-95 near MP 145 - 2 miles south of Riggins. All lanes closed.", FAR_S),
      ("at milepost 145", ""))
check("Idaho: '- 2 lanes closed' is not a second milepost", idaho("Road work on US-95 near MP 145 - 2 lanes closed. Expect delays.", FAR_S),
      ("at milepost 145", ""))
check("Idaho: '- 30 minute delays' is not a second milepost", idaho("Road work on US-95 at MP 145 - 30 minute delays. Lane closed.", FAR_S),
      ("at milepost 145", ""))
# reviewer 2027-01-02 P1/P2: quantities after a dash or 'through' are not a second milepost; another sentence after 'p.m.' stays out
for tail in ("- 3 days", "- 10 mph speed limit", "- 45 MPH", "- 1/2 mile south of Riggins", "through 2027", "- 3 injured", "- 12' width",
             "- 20-minute delays", "- 2 wide loads", "- 24/7", "- 12 junction"):
    check(f"Idaho: 'MP 140 {tail}' is at milepost 140", idaho(f"Road work on US-95 at MP 140 {tail}. Lane closed.", FAR_S), ("at milepost 140", ""))
check("Idaho: ... and near a page place: the place", idaho("Road work on US-95 at MP 157 - 3 days. Lane closed.", (45.11, -116.30)),
      ("near Smokey Boulder", "near Smokey Boulder"))
check("Idaho: 'between MP 140 and 2 miles south': no milepost", idaho("Closure on US-95 between MP 140 and 2 miles south. Road closed.", FAR_S),
      ("", ""))
check("Idaho: a new sentence after 'p.m.' is not this event's", idaho(
    "Road work on US-95 Northbound at MP 140 until 7 p.m. Also on SH-55 Southbound at MP 12. Lane closed.", FAR_S), ("at milepost 140", ""))
check("Idaho: 'p.m. Monday' goes on", idaho("Closure on US-95 until 7 p.m. Monday at MP 140. Road closed.", FAR_S), ("at milepost 140", ""))
check("Idaho: '- 45 in work zone' is not a second milepost", idaho("Road work on US-95 at MP 140 - 45 in work zone. Lane closed.", FAR_S),
      ("at milepost 140", ""))
check("Idaho: capitals after 'P.M.' that go on", idaho("Road work on US-95 FROM 7 P.M. TO 6 A.M. AT MP 140. Lane closed.", FAR_S),
      ("at milepost 140", ""))
check("Idaho: night work hours are not a stretch", idaho("Road work on US-95 from 7 PM to 6 AM (MP 140). Lane closed.", FAR_S),
      ("at milepost 140", ""))
check("Idaho: 'p.m.' does not end the sentence", idaho("Road work on US-95 between 7:00 p.m. and 6 a.m. (MP 140). Lane closed.", FAR_S),
      ("at milepost 140", ""))
check("Idaho: 'through Saturday' is not a stretch", idaho("Closure on US-95 through Saturday (MP 140). Road closed.", FAR_S),
      ("at milepost 140", ""))
check("Idaho: second end a street, placed points: page places, as before",
      idaho("Closure on US-95 from MP 150 to Main St. Road closed.", (44.83, -116.40), (45.11, -116.30)),
      ("Fort Hall Hill to Smokey Boulder", "Fort Hall Hill to Smokey Boulder"))
# reviewer LEFT 2027-01-02 (bare milepost fix): 'due to' and ':' end a bare second milepost; a dash opens a stretch to a place;
# days and dates are not a stretch ('from Monday through Friday (MP 140)' is at milepost 140)
check("Idaho: 'MP 140 - 150 due to rockslide': both", idaho("Closure on US-95 MP 140 - 150 due to rockslide. Road closed.", FAR_S),
      ("mileposts 140 to 150", ""))
check("Idaho: 'MP 140 to 142: Road closed': both", idaho("Closure on US-95 Both Directions MP 140 to 142: Road closed.", FAR_S),
      ("mileposts 140 to 142", ""))
check("Idaho: 'MP 14 - 5:30 PM' is a time, not a second milepost",
      idaho("Road work on US-95 at MP 14 - 5:30 PM. Lane closed.", FAR_S), ("at milepost 14", ""))
check("Idaho: 'MP 140 - 3 days due to' is not a second milepost",
      idaho("Road work on US-95 at MP 140 - 3 days due to paving. Lane closed.", FAR_S), ("at milepost 140", ""))
check("Idaho: 'from MP 157 - Main St': no milepost (the sentence says where)",
      idaho("Closure on US-95 from MP 157 - Main St. Road closed.", FAR_S), ("", ""))
check("Idaho: 'from MP 157 \u2013 Main St': no milepost", idaho("Closure on US-95 from MP 157 \u2013 Main St. Road closed.", FAR_S), ("", ""))
for when in ("from Monday through Friday", "from Mon to Fri", "from Jan 5 to Jan 9", "between January 5th and January 9th",
             "from 1/5 to 1/9", "from Tuesday to Thursday", "from Sat to Sun"):
    check(f"Idaho: '{when} (MP 140)' is at milepost 140", idaho(f"Road work on US-95 {when} (MP 140). Lane closed.", FAR_S),
          ("at milepost 140", ""))
check("Idaho: a place that starts like a day is not a day ('from Mon to Sunnyside (MP 140) to Main St')",
      idaho("Closure on US-95 from Mon to Sunnyside (MP 140) to Main St. Road closed.", FAR_S), ("", ""))
check("Idaho: 'Sun Valley' is not Sunday", idaho("Road work on US-95 from Tue to Sun Valley Rd (MP 140). Lane closed.", FAR_S), ("", ""))
# reviewer 2027-01-02 P2: dates or hours before a stretch keep its 'from': one milepost of a stretch is never 'at milepost'
for when in ("from Jan 5 to Jan 9", "from Wed to Sat", "from 7 PM to 6 AM", "from Dec 31 until Jan 2"):
    check(f"Idaho: '{when} at Lucile (MP 203) to Riggins': no milepost",
          idaho(f"Road work on US-95 {when} at Lucile (MP 203) to Riggins. Lane closed.", FAR_S), ("", ""))
check("Idaho: 'from Monday through Friday (MP 140) to Main St': no milepost",
      idaho("Road work on US-95 from Monday through Friday (MP 140) to Main St. Lane closed.", FAR_S), ("", ""))
check("Idaho: 'from MP 140 - 150' is a stretch, as before", idaho("Closure on US-95 from MP 140 - 150. Road closed.", FAR_S),
      ("mileposts 140 to 150", ""))
check("Idaho road label: mileposts after a comma", b.wa_alerts.road_label(
    [{"spot": "mileposts 140 to 170", "way": "", "closed": True, "planned": False, "later": False, "old": False, "full": True,
      "msg": "Road closed.", "cat": "Closure"}], "US 95"), "US 95 closed, mileposts 140 to 170")

print("all right" if not fails else f"{fails} WRONG")
sys.exit(1 if fails else 0)
