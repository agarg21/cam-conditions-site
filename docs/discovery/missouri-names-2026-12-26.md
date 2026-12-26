# Missouri: naming MoDOT's winter road-condition lines (D54 Missouri, step 1), read 2026-12-26 06:2xZ

Corrects docs/discovery/il-mo-road-conditions-2026-12-25.md on two points and gives every line a route and place.

## What MoDOT's layer is
- `mapping.modot.org/arcgis/rest/services/TravelerInformation/RoadConditions/MapServer/0-3` ('WRC Level 1-4'):
  377 / 376 / 206 / 205 lines. **The four levels are disjoint** (no DATA_ID in two levels; 1,164 lines in all), not
  map-scale copies of one set as the 12-25 note guessed. So a statewide count adds all four levels. `TravelerInformationMod/26`
  'Winter Road Conditions' holds the same 1,164 lines.
- Levels by road: 1 = interstates and US routes, 2 = numbered MO routes, 3 = lettered routes, 4 = mostly St. Louis /
  Kansas City / Columbia urban lines (141 of 205 named by neither Iowa's copy nor MoDOT's state-route layers).
- Codes now: CLEAR 1,132, MOSTLY CLEAR 31, PARTLY COVERED 1 (06:17Z). The layer's renderer also has COVERED and CLOSED.
  No time field and `hasLastEditTime: false`: a page can say only when we read MoDOT's map, never when MoDOT reported.

## The key: DATA_ID = Iowa DOT's SEGMENT_ID
- Iowa DOT's CC BY 4.0 Midwest copy (SOURCE 'Missouri DOT', 987 rows) carries ROUTE_NAME (no segment or place names).
  948 of MoDOT's 1,164 DATA_IDs are Iowa SEGMENT_IDs (level 1: 341 of 377; level 4: 47 of 205).
- Check: 40 random matched lines, MoDOT's own road layer (`BaseMap/RoadsDynamic` identify) under each line's middle:
  37 carry Iowa's route; the other 3 are a business route not on those layers (I-70 BR), a shared stretch (US 136/US 71)
  and one Iowa error ('US 5' where MoDOT has MO 5). Join confirmed.
- Iowa's names, fixed: 'MO AW' -> 'Route AW' (MoDOT's word for lettered routes), 'US 60BR' -> 'US 60 BR', and a designation
  MoDOT's road layer lacks swapped for the only one it has: 11 lines (US 5 -> MO 5 x7, MO 61 -> US 61 x2, US 267 -> MO 267,
  US 51 -> MO 51); 6 of them re-checked under the line's middle, 6 right.
- Lines Iowa lacks (216): MoDOT's road layer at 3 points per line; routes under at least 2 points, shared stretches joined
  interstate first ('I-70/US 40', 'US 50/US 63', 'I-29/I-35/US 71'): 75 named, 141 left unnamed (counties: St. Charles 39,
  St. Louis 38, St. Louis City 21, Jackson 16, Boone 12, other 15). Result: 1,023 of 1,164 lines named (937 Iowa, 11 Iowa
  fixed, 75 MoDOT); every level 1-3 line has a route, all 141 unnamed lines are level 4.

## Places
- MoDOT's county layer (`BaseMap/BasePoliticalLabels/MapServer/11`, 115 polygons): counties a line crosses (11 points),
  every line has at least one.
- MoDOT's city labels (`BasePoliticalLabels/MapServer/1-9`, 363 points): nearest label to each end within 12 km
  ('I-44, Newton/Jasper counties: Loma Linda to Sarcoxie'). 89 lines have no city within 12 km at either end: county only.

## Closures (for the hub)
- `TravelerInformationMod/MapServer/13` 'Traffic Impact Closed Line' (= `TravelerInformationData/12`): 8 rows now, all
  long-running city/county closures from May to August 2026 (St. Louis City ramps, Dunklin CR 206, Macon Route VV), with
  TRAVELWAY_NAME, DIRECTION, COUNTY_NAME, DESIGNATION, STATUS_DATE, START_DATE. 'Winter Weather Closed Line' (Mod/17) and
  'Winter Closed Line' (Data/30): 0 rows. Fields include LAST_CHANGED_USER (never keep it).

## Written
- `scripts/mo_names.py` (by hand, ~650 identify calls + 15 layer reads, 0.25 s apart) -> `config/mo-segments.json`
  (DATA_ID -> level, route, route_src iowa|modot, counties, from, to; no conditions). `tests/mo_names.py` (no network).

## Next (build 1, one run)
`/states/missouri/` for 'missouri road conditions' (~6.6K/month): one GET per collect of the 4 WRC layers without geometry
(DATA_ID + code, ~1,164 rows, ~40 KB), named from config/mo-segments.json; counts by MoDOT's 4 words + closed; worst named
lines first; 'Traffic Impact Closed Line' + winter closed layers as MoDOT closures (route, direction, county, since; no
LAST_CHANGED_USER); NWS MO alerts; the Missouri Data Policy disclaimer (data modified from its source, the State of Missouri;
use at your own risk); link traveler.modot.org/map/. Time = our read time, said plainly ('MoDOT's map gives no report time').
