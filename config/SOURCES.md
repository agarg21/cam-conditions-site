# Camera sources (checked 2026-11-26)

| State | Source | Access | Status |
|---|---|---|---|
| CA | Caltrans CWWP2 JSON per district (`cwwp2.dot.ca.gov/data/dN/cctv/cctvStatusDNN.json`) | Public, no key | Working (D3: 274 cams; Donner, Echo Summit mapped). Images 320x260 JPEG with timestamp in EXIF. |
| WA | WSDOT ArcGIS layer `TravelInfoCamerasWeather` (1,710 cams) | Public, "low volume" use | Working (Snoqualmie, Stevens, White, Blewett, Sherman, Loup Loup, Satus, Manastash Ridge, Wauconda mapped). Traveler API HighwayCameras (WSDOT_ACCESS_CODE, 1,635 cams, 2026-11-29) has the same cameras near reported passes as this layer: none near Cayuse, Chinook, Crystal-Greenwater, Mt. Baker Hwy, North Cascades Hwy, Disautel. |
| MT | MDT RWIS cameras in `mt.cdn.iteris-atis.com/geojson/icons/metadata/icons.rwis.geojson` (images `rwis_images/<id>.jpg`, 1280x720); road condition per segment `mt.cdn.iteris-atis.com/mt3/road_conditions.json` + segment names/geometry `.../road_condition_segments.geojson` (what 511mt.net reads) | Public, no key | Working (D7a, 2026-11-28): Bozeman, Homestake, MacDonald, Rogers, Kings Hill, Raynolds. Terms §4: unmodified, credited "Montana Department of Transportation (MDT)". Feed has no per-segment update time (page shows none). |
| CO | COtrip API (maps.cotrip.org developers) | Developer key | Need key. |
| UT | UDOT Traffic API (`udottraffic.utah.gov/api/v2/get/cameras`) | Developer key, 10 calls/60 s | Need key. |
| ID | Idaho 511 API (`511.idaho.gov/api/v2/get/cameras`) | Developer key, 10 calls/60 s | Need key. |
| OR | TripCheck API (ODOT API portal) | Subscription key | Need key. |
| IA | 511ia.org (CARS `/api/graphql`), data.iowadot.gov traffic cameras | Public, no key | Terms 2026-11-27: incorporating content needs written consent. Consent given 2026-11-28 by Iowa DOT (Traffic Operations & Safety Bureau): camera stills (no video streams) and road-condition wording as published; credit "Iowa DOT" with a direct link to https://511ia.org (OWNER D13). |
| SD | sd511.org (Iteris GeoJSON) | Public, no key | Terms 2026-11-27: none published. Stopped (D7). |
| NE | 511.nebraska.gov (CARS `/api/graphql`) | Public, no key | Terms 2026-11-27: camera images "for transportation purposes only, unless otherwise approved". Stopped (D7). |
| WY | wyoroad.info camera pages (226 cams, new image every 5 min) | Unclear (read 2026-11-30): no reuse terms; disclaimer "as is", user assumes risk; footer "Copyright State of Wyoming"; contact wyoroad@wyo.gov. No public API/feed (cameras and Closures/Advisories are HTML; WYDOT's machine feed goes to navigation companies via SDX/Trihydro agreements). No robots.txt. | Ask first (OWNER D25). Teton Pass shows WYDOT cam 71.C1 via Idaho 511. |
| ND | NDDOT published GeoJSON feeds travelfiles.dot.nd.gov/geojson_nc/ (roads.json segment conditions, alerts.json, cameras.json -> www.dot.nd.gov/travel-info/cameras/*.jpg, 1920x1080, new image every few minutes; ~190 cams) | Published terms (NDDOT Web Map Services page, read 2026-11-30): GeoJSON 'for ETL purposes only; not to be consumed directly in any public-facing application' (we copy into our own pages; browsers never call NDDOT); 'do not download at a cycle faster than 5 minutes' (we run ~15 min); do not use 'North Dakota Department of Transportation' in our app/map title; description must say the data is 'provided as-is and without liability from the NDDOT' (on every ND page and /sources/). Policies page: no warranty, use at own risk. robots.txt: none on travelfiles; www.dot.nd.gov allows /travel-info/. The travel.dot.nd.gov app's dated files need an Azure table token: not used. | Live under D23: /roads/i-94-north-dakota/, /roads/i-29-north-dakota/, /states/north-dakota/ (2026-11-30). |

Notes
- Night images are hard (headlight glare, infrared). Use a sun-angle "dark" rule like snowcam-feed and show "no clear view" rather than guess.
- Respect each DOT's terms; credit the DOT on every image; cache, don't hotlink at high volume.
