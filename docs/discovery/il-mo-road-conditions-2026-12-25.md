# Illinois and Missouri road conditions: Iowa DOT's copy vs the DOTs' own layers (Q5 / D51), read 2026-12-25 06:2xZ

Operator run 2026-12-25 06:18Z. Aggregates only. Found with the public ArcGIS search API (`arcgis.com/sharing/rest/search`).

## Iowa DOT's Midwest copy (D51, CC BY 4.0): not fit for IL or MO hubs
| State | Segments | Current | Stamp | Words | Verdict |
|---|---|---|---|---|---|
| Illinois | 410 | 409 | all 12-25 00:10Z (6 h before Iowa's 06:1xZ read; at 02:2xZ it was 12-24 20:10Z, also 6 h) | 'Seasonal' 409, no description | one stamp every ~4 h, always ~6 h behind; one word only |
| Missouri | 987 | 32 | all 06:10Z (Iowa's read time) | 955 ACTIVE-STALE ('Seasonal'); current: Mostly Clear 31, Partially Covered 1 | 97% stale by Iowa DOT's own flag |

A hub from this copy would show Illinois 6 h late during a storm and Missouri as 'no current report' on 97% of roads. Not built.

## Illinois: IDOT's own public layer (fresh)
- ArcGIS item 4120fe1943d9414bba20756391aa13d9 'IL DOT Winter Road Conditions' (owner IDOTAdmin, public), feature service
  `services2.arcgis.com/aIrBD8yn1TDTEXoz/arcgis/rest/services/IL_DOT_Winter_Road_Conditions_/FeatureServer/2`
  ('WrcMaintenanceSectionRoutes'; also item 1fff4c44... 'WrcMaintenanceSectionRoadCondition', same 410 rows). Also used by IDOT's
  own 'IL Winter Road Conditions' web experience and dashboard. Keyless, one GET (410 rows, no geometry, maxRecordCount 2000).
- Fields: DIST (IDOT district 1-9), WrcMntSectionName (e.g. '011 - ARLINGTON HEIGHTS (COOK)', '(I)' = interstate rows),
  COUNTY_NAM, Condition. No per-row time; the layer's `editingInfo.lastEditDate` = 06:13Z when read at 06:2xZ (minutes old).
- Condition domain (IDOT's own words, 4 values): Clear; Partly Covered with ice or snow; Mostly Covered with ice or snow;
  Covered with ice or snow. Now: Clear 410 (Iowa's copy calls the same rows 'Seasonal'). No closed / travel-not-advised value.
- Terms: the item's licence field is only IDOT's no-warranty disclaimer ("lack the accuracy required for site-specific uses ...
  make no representation, guarantee, or warrant"); no grant and no restriction. IDOT's GIS data share page describes only the
  HERE-data agreement for agencies. Unclear under D23 -> OWNER D53. The same IDOT data already reaches us under Iowa DOT's
  CC BY 4.0 copy (D51), 6 h later.

## Missouri: MoDOT's own layer (fresh, but no names or times)
- ArcGIS item a17cea0e676845398ed1380427049e65 'MODOT Traveler Information' (SEMA, access info 'MODOT', licence
  'Missouri Data Policy'); MoDOT's own server `mapping.modot.org/arcgis/rest/services/TravelerInformation/`:
  `TravelerInformationMod/MapServer/26` 'Winter Road Conditions' (1,164 lines) = `RoadConditions/MapServer/0-3` 'WRC Level 1-4'
  (377 / 376 / 206 / 205 lines; level 5 empty). The levels look like map-scale generalisations of the same roads (levels 1 and 2,
  3 and 4 nearly equal), so never add them up: count one level.
- Fields: ROAD_COND_CODE, LEVEL_NO, DATA_ID, geometry. No route name, no time. Codes: CLEAR, MOSTLY CLEAR, PARTLY COVERED,
  COVERED. Level 1 now: Clear 360, Mostly Clear 16, Partly Covered 1. Closures are separate layers ('Winter Weather Closed
  Line', 'Winter Closed Line') with no fields read yet.
- Terms: mo.gov/data-policy (read 12-25 via WebFetch): use = agreement; no warranty; applications using the data must show a
  disclaimer that the data was modified from its source, the State of Missouri, and is used at one's own risk; the state may
  require anyone to stop. That is reuse with a disclaimer: fits D23 (no owner question). No robots.txt on mapping.modot.org (404).
- Gap: without route names a hub can say only 'N of 377 MoDOT road lines clear' and place rows by coordinates. Next: read the
  closure layers' fields and whether DATA_ID joins Iowa's MO copy's route/segment names (Iowa's 987 MO rows carry names).
