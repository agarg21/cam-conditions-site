# Full state camera pages (Q48, OWNER D66)

Owner 2026-12-29 20:44 ET: understand what works for MileCheck, "and then we should replicate that very quickly".
Take the approach, never their words, layout, code, images or name. Written by Claude in chat, 2026-12-30.

## What works for them (DataForSEO estimates, US, December 2026; three live phone searches 2026-12-30)
| Page type | Pages with traffic | Share of est. visits (48,000/mo) |
|---|---|---|
| State camera pages | 42 | 55% (California alone 21%) |
| City camera pages | 65 | 9% |
| Road conditions by state | 52 | 10% |
| Interstates (`/corridors/`) | 27 | 9% |
| Passes | 45 | 8% |
| Mountains + ski (about 1,100 addresses in the sitemap) | 76 | under 1% |

- Live searches: #7 for "caltrans cameras" (Sacramento), #3 for "ohio traffic cameras" (Columbus), #7 for "udot cameras" (Salt Lake City).
- Titles lead with the agency name people type ("Caltrans Cameras", "UDOT Cameras", "OHGO"); Utah's was changed to lead with UDOT.
- Every camera in the state on one page, found by road or map; local facts and a short FAQ under it.
- Links did not do it: 35 linking sites, mostly app directories and spam lists.
- Inference, not proof: we see what ranks, not why. Breadth plus the agency's name is the most likely reason.

## Our gap
`/states/california/cameras/` is titled "Caltrans Cameras" but holds about 79 cameras. Caltrans lists 3,644 (3,458 in service, read 2026-12-30).
Google position 44.7 (28 days to 12-27). Ohio, Utah: no camera page. Washington shows 57 of about 1,700.

## Build
One generic template from the existing Q39 page. In order, one state per step, live as each passes:
1. **California**: every in-service Caltrans camera (CWWP2 JSON, no key).
2. **Ohio**: new `/states/ohio/cameras/`, 1,123 cameras (OHGO key in the collector only, never in the page).
3. **Washington**: all of WSDOT's camera layer, with its exact credit line.
4. **Utah**: new `/states/utah/cameras/`, 2,096 cameras; re-read UDOT's terms for this use first. If unclear, ask the owner.
Oregon stays as it is: ODOT's terms say mirror, never hotlink. Virginia as soon as its agreement is signed (their second-biggest page).

What each page has, top to bottom:
1. Title and H1 lead with the agency's name.
2. **What theirs does not have:** cameras we read as snow or ice right now, worst first, with the photo's time. In calm weather, say so in one line.
3. Find a road: route list + search box by road, town or milepost (works without JavaScript as plain links). Map after that, loaded on tap.
4. Every camera as one text row, grouped by route in road order. Rows we collect show our copy and its age.
   The others show no picture until tapped; then the visitor's browser loads that ONE image from the agency, credited and linked,
   labelled "live from Caltrans, not read by us". No mass loading, no proxy, nothing saved.
   Check each agency's terms and image headers for this first; if it is not clearly allowed, link to the agency's own camera page instead.
5. Short facts and FAQ in our own words, each fact with an official source.

Limits: keep the first phone screen fast (camera rows of a closed route may load on tap, but the route names stay in the HTML);
no added images to the archive; no new running cost; never say a camera is clear, dry or open unless our normal rules say so.
Usual QA: tests, 390 and 1280 px, reviewer, live check.

## Then
5. After Google has crawled each page: compare position for the agency-name searches at 14 and 28 days. Goal: California from 45 to the top 10.
6. If two of the four reach the top 15: city camera pages (Los Angeles, Bay Area, Sacramento, Cleveland, Columbus, Cincinnati), then
   interstate "right now" pages (I-75, I-5, I-80, I-15, I-70 bring them the most).
7. If not, stop and look again before building more.

Do not copy: mountain-view pages, ski-town pages, move-over laws, bridges, translations. About 1,100 of their mountain and ski addresses bring under 1%.
