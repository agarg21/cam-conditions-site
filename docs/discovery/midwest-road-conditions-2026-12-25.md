# Midwest winter road conditions from Iowa DOT's open data (OWNER D51), read 2026-12-25 02:2xZ

Operator run 2026-12-25 02:18Z. Aggregates only.

## Where it is
- data.iowa.gov 'RoadConditions' (i3dx-z5vg) answers 404 (that portal moved, as with D48). The same data is Iowa DOT's ArcGIS item
  c8475c490fd24aee8bdbbe5b2c0392c4 'Winter Road Conditions - Midwest Region' (owner org 8lRhdTsQyJpO52F1, the org already used for
  D48): keyless feature service
  `services.arcgis.com/8lRhdTsQyJpO52F1/arcgis/rest/services/Midwest_Winter_Road_Conditions_View/FeatureServer/0` (polylines).
- Licence on the item: Creative Commons Attribution 4.0 + Iowa DOT's GIS Data Terms of Use (same as D48: any purpose incl.
  commercial, credit Iowa DOT). Item credits: Illinois, Wisconsin, North Dakota, South Dakota, Nebraska, Kansas, Missouri, Minnesota
  and Iowa DOTs. Its description: "updated every 10 minutes during the winter season (October 15 to April 15)", "remapped ... to the
  condition reporting criteria as defined by the Iowa DOT. Some discrepancies may appear", "for reference only. For the most accurate
  information, please utilize the authoritative state 511 sites", and it repeats each state's disclaimer (NDDOT, IDOT text in full;
  links for the others). So pages must credit Iowa DOT and the state DOT, link the state's 511 site, and carry those disclaimers.
- 4 paged GETs (2,000 rows max each) = 7,121 segments; the layer's last edit 02:12Z (read 02:2xZ).

## Per state (segments; freshness; what it says now)
| State | Segments | Active-current | REPORT_UPDATED | Wording now | Fit for a hub |
|---|---|---|---|---|---|
| Wisconsin | 1,302 | 1,270 | all = 02:10Z (the copy's read time, not WisDOT's) | Normal 1,006, Partially Covered 264 | good data; terms question (below) |
| South Dakota | 875 | 875 | all = 02:12Z (read time) | dry 849, scattered wet 25, 1 slippery | good data; D7 says SD stays off until a yes |
| Nebraska | 886 | 852 | real per-report times, 12-11 to 12-25 00:12Z | Seasonal Roadway Conditions 861, Partially Covered 12 | good data; D7 says NE stays off until a yes |
| Kansas | 1,029 | 194 | 12-23 09:01Z to 12-25 01:38Z | 835 segments with no condition at all; Icy Spots 111, Partially Covered 80, Road Closed 3 | partial: blanks must read 'no report', never clear |
| Illinois | 410 | 409 | all 12-24 20:10Z (6 h before the read) | Seasonal 409 (no description text) | weak: one statewide stamp, no wording |
| Missouri | 987 | 32 | all = 02:10Z (read time) | 955 'ACTIVE-STALE'; Clear 955, Mostly Clear 31 | weak: 97% flagged stale by Iowa DOT's own field |

Minnesota (883) and North Dakota (749) are in it too; we already read MnDOT and NDDOT directly.

## What this means for the build
- Show each row with the state's own words (DESCRIPTION / HEADLINE) and 'Iowa DOT's copy, read <time>'; never call the read time
  the state's report time (WI, SD, MO, IL stamps are the copy's, not the agency's).
- STATUS 'ACTIVE-STALE' / 'INACTIVE-STALE' and empty conditions -> 'no current report', never 'clear'.
- ROAD_CONDITION (no published domain) is Iowa DOT's remap and cannot set the colour on its own: 1 holds Seasonal/Normal/Dry but
  also Kansas's 'Icy Spots' (111) and SD 'Wet Pavement'; 0 holds Kansas's 3 'Road Closed' and 735 blanks; 2 = partially covered,
  light slush/snow/ice; 3 = completely covered, ice or compacted snow on roadway. Colour and headline must come from each state's
  own words (classify() style, a per-state word table with tests), the scale only as a cross-check.
- Cost: 4 GETs per collect (~7k rows, keep only the 6 target states' needed fields). $0 API.
