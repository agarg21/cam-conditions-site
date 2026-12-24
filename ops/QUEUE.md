# Queue (top = next). Keep ≤15 items. Status: open | blocked (why) | NOT NOW.

00. **Q34 LIVE DEFECT: Idaho cameras offline on every Idaho page since 2026-12-06 ~18:20Z.** blocked (OWNER D37). Collect logs
   'saved 189/243' (all 54 misses Idaho); discovery probe from a runner (2e25dcb): 511.idaho.gov/map/Cctv/460 and /388 -> HTTP 403
   CloudFront HTML; same URLs 200 JPEG from the operator sandbox; keyed API still 200. Pages honestly say 'cameras are offline'. Do
   not work around the block (no proxies, no other hosts). Re-probed 2026-12-08 ~02:22Z (discovery 041cf2b): still 403. NEXT: after D37, re-run the probe (push scripts/discover.py) and check
   the collect log count returns to 243/243.
   10:30Z 12-08: INTERMITTENT: 5 of 26 runs since 12-07 23:28Z saved 258/258 (all Idaho), the rest 204/258 (403). Asked OWNER D37b (show
   last fetched image < 3 h old with its time instead of 'offline').
   SHIPPED 2026-12-15 06:29Z (962447f): no image and every miss is an Idaho 403 -> pass + road pages say Idaho 511 is refusing our requests and
   link each camera's newest image there (no_cams_html); any other failure still says 'offline'. Built with all 54 refused: 19 pages show it,
   320/390/1280 clean. VERIFIED 2026-12-15 14:18Z in the deployed artifact of the 13:38Z collect (D37b '0 of 54'): 18 pass pages + I-84 and
   US 95 show the note, none says 'offline'; images back on Idaho pages after the 13:58Z collect. DONE 2026-12-22 04:4xZ (7b5475c, D39): the webcam template uses it when no Idaho image and no copy < 3 h (checked with all 36 refused, local build).
   2026-12-24 08:2xZ (D37 reply): discovery 9d6878c read Idaho 511's keyed cameras API (api/v2/get/cameras, one call): 665 cameras, 940 views, every
   view Url one shape https://511.idaho.gov/map/Cctv/{Id} (our 54: all 'Enabled'); no other image URL in the API or its docs (help/endpoint/cameras,
   help/subendpoint/cameras); runner probe still 403. SHIPPED (see run log): a collect stops asking Idaho images after 3 refusals in a row (51 fewer
   refused requests per refused run; ITD asked us to poll less); pages unchanged. NEXT: OWNER D49 (ask ITD which image endpoint they meant).
00. **Q38 Webcam-first pass pages (owner YES 2026-12-09 16:17 IST: "lets do the webcam focused rebuild").** open, FIRST after live defects. Spec: docs/plan/webcam-pages.md (who searches, what we give that others don't, scope v1 Snoqualmie/Stevens/White/Blewett/Donner, measure). Run 1: GSC baseline for webcam/camera queries + add the missing WSDOT cameras for Snoqualmie and Stevens (verify each image and timestamp). Run 2: page template (camera grid in road order, age on each image, our reading per camera via the student model, official status line, title/H1/alt). Run 3: 3-hour summit thumbnails (check size first) + roll to the other 3 passes. Same QA and persona check as always.
   SHIPPED 2026-12-09 to 2026-12-17: template on all 41 non-Idaho passes, 3-hour strips, last daylight view, captions, then live-defect fixes found by reading the pages (image age, chain words, old reports, report
   outages, NWS copies, forecast heights, worst first). Every note word for word in ops/queue-done-2026-12.md under Q38: grep there before touching one of these parts.
   FIX 2026-12-17 18:37Z (921a903): the 13 road pages outside California (and their board rows) show NWS's alerts and where on the road they hold; notes in queue-done-2026-12.md. Read there before touching road_alerts() / nws.refresh_area().
   STILL TO READ from d57f6b6: the first real freezing rain, drizzle, sleet or blowing snow in 'Next 12 hours' (tested on made-up cases only). READ + FIXED 2026-12-21 (08e334a): the first Snow Squall Warning (I-90 Montana) stood there by name only; it now gives NWS's hazard, impact and highways (nws.storm_says(), tests/nws_storm.py).
   SHIPPED 2026-12-22 (7b5475c, OWNER D39 yes 12-22): the 17 Idaho passes + Teton on the webcam template (existing 2 cameras each; strips/daylight from HF, no extra Idaho requests). Idaho sends no image time: cards, strip and note say 'when we got it'. Pages whose cameras all stand at one spot (Idaho, Sherman, MacDonald, Big Hole, Homestake, Raynolds, Flesher) drop 'in road order'/'west to east'. Teton's snippet credits Idaho 511, promises no chains.
   READ + FIXED 2026-12-22 20:4xZ (see run log): Idaho images now come in single runs (15:55Z, ~18:21Z; 'copied' times right). The strip picked ONE run per 30-min target for all passes, so an Idaho run 6 min
   off a target was skipped: from 19:12Z the 18 Idaho pages had no strip though HF held 2 Idaho frames in the 3 h (log 'for 31 of 51'; 51 = 59 minus 8 MDT, unmodified). Now picked per pass
   (summit_strips(), tests/strip_pick.py). STILL TO READ: the next collect logs 'for 4x of 51' while Idaho has 2 frames in 3 h; GSC clicks on the 18 (74 of 168 clicks to 12-12) 2 weeks on (Google crawled 12-21/22). Hatchet extras only if Caltrans's two cards go away.
   READ 2026-12-24 16:0xZ: 'strip ... for 50 of 51 webcam passes'; the one without is Ochoco, whose only camera (Ochoco Summit) is ODOT's 'currently unavailable' card since 12-15 (the page had no image for 9 days; card still there 16:2xZ).
   SHIPPED 2026-12-24 16:4xZ (59877c9): Ochoco gets ODOT's US 26 at Keyes Summit camera (MP 73.3, hwy 041, inside its odot_road stretch; already on /roads/highway-26-oregon/), '23.4 mi east of the summit'; Ochoco cam mp 49.9 (ODOT's card). Heading 'Other <Pass> camera' when no lead image and one other. P3 left: the dead-summit note could point to the camera below; board thumbnail is now Keyes's picture (alt empty, as for other passes).
   CHECK at the first real one (so far synthetic data only): California chain controls (NWS: snow at Donner Sunday night 12-20; read Donner, /roads/lake-tahoe/, /roads/i-80-california/); ND 'No Travel Advised' / 'Closed';
   an NWS outage; a Hugging Face 429.
   READ + FIXED 2026-12-21 22:25Z (ac810bf): the first real ND 'Closed' (NDDOT, I-94 westbound Richardton to Antelope, MP 84-91, 3:53 PM CST): the page and the home board said only 'Closed' for all of I-94; now 'I-94 closed westbound, Richardton to Antelope' (closed_label(); Iowa too). 'Road closed? Yes' and the ND hub were right. STILL TO READ: ND 'No Travel Advised'.
   READ + FIXED 2026-12-22 00:24Z (420227e): ODOT marked 'The rest area is closed at this time' (I-5 SB, MP 62.82, Manzanita rest area) as "Closure": from 2:45 PM PST
   I-5 Oregon, Sexton, Stage Road, Canyon Creek and the home and OR boards said 'I-5 closed southbound'. Now a closed rest area, welcome center, sno-park or
   weigh station is left out (wa_alerts.amenity_only(), ODOT and Idaho 511; strict: any other closure word keeps the row). History rows of the 3 passes repaired (repair dropped 2026-12-23 02:2xZ, rows out of the 24 h window).
   READ + FIXED 2026-12-22 02:24Z (12d5a79): NDDOT's closure alert for I-94 WB ('closed due to a traffic incident', MP 87-88) ran to 6:15 PM CST by its own EffectiveUntil while its road report still said Richardton to Antelope 'Closed' at 8:10 PM:
   the page said 'closed' at the top and 'No crash, closure ... on NDDOT's list' below. Now kept with 'NDDOT gave this alert an end time of ...; its road report still says closed here' (nd_still_closed(), tests/nd_lapsed.py; road page, boards, ND hub). STILL TO READ: how NDDOT reopens it.
   READ + FIXED 2026-12-19 (cd248d5): the first real feed outage (Caltrans and NDDOT silent for the 06:09Z check). Reports were honest; all their cameras vanished. Now our last copy (< 3 h) stands in, with its own time and the reason; notes in queue-done-2026-12.md.
   READ 2026-12-19: the 08:24Z check was the next outage (Caltrans and NDDOT silent again, both together as at 06:09Z): 111 of 112 missed cameras stood in with their own times and the reason on 18 California and 2 ND pages. Works as built.
   FIX 2026-12-19 (e07d37f, 4dc329e): an NWS outlook has no end time ('Hydrologic Outlook until 12 PM' was only when the message expires), comes after warnings and says 'rivers and flooding'; statements and outlooks quote NWS's opening sentences (nws.said()); notes in queue-done-2026-12.md.
   FIX 2026-12-17 20:36Z (23bb00e): the 8 California road pages too; notes in queue-done-2026-12.md (alert_places, what the one-point card leaves out, folded NWS texts, board rows name two kinds).
   FIX 2026-12-17 22:36Z (98116eb): the MT, ND and IA hubs show every NWS alert in the state; notes in queue-done-2026-12.md. STILL TO READ: the first real alert on the ND and IA hubs (made-up cases only so far), and spring river floods there (many one-county
   warnings with their own times: group them if they fill the card). A new Caltrans checkpoint outside the zones of alert_places would be missed: re-run the zone check when a California road page gets a new stretch.
   FIX 2026-12-18 00:36Z (5135772) Montana, 02:36Z (5729af4) Idaho + Teton and 04:50Z (1ddb4a6) Oregon: pass pages show the official report for the road up to the pass; notes in queue-done-2026-12.md (road_next, mdt_next, idaho_next, odot_next).
   SHIPPED 2026-12-18 06:36Z (62a7d12): the 10 California pass pages answer 'Is it open?' from Caltrans's Lane Closure System (scripts/closures.py, config `lcs`), with lanes closed now and full closures planned; notes in queue-done-2026-12.md.
   SHIPPED 2026-12-18 08:38Z (23a974e): the 8 California road pages answer 'Road closed?' from the same lists (closures.on_road, corridors.json `lcs`: route, districts, mileposts); notes in queue-done-2026-12.md. D8 and D10 added.
   STILL TO READ (made-up cases only so far): the first real full closure on a road page ('I-80 closed eastbound near Kingvale' as headline and board row; the collect log prints 'lane closures: <slug>: ...'), and Emerald Bay's gate if Caltrans lists it as 'Winter Closure' (named, not the headline).
   CHECK Sunday 12-20 on: did Caltrans's list carry the first storm closure (I-80, US 50)? Compare with roads.dot.ca.gov. OWNER D41 asks to read that text, which is where storm closures are posted.
   FIX 2026-12-22 08:24Z (0c3afe4): Donner listed Caltrans's 'Truck chain requirements are maximum ...' and '... minimum ...' one under the other with no place (MAX at 9 summit checkpoints, MIN only westbound at Eagle Lakes; screening at Applegate EB and Mogul WB). Each truck line on a California pass page now starts with where (cc_truck_at(), tests/caltrans_names.py).
   SHIPPED 2026-12-22 06:26Z (6ee8aca, OWNER D41 yes 12-21): the 10 California pass pages read Caltrans's highway conditions text (scripts/ca_roads.py, roads.dot.ca.gov, one request per check for 8 highways, config `ca_roads` = highway + place names; Conditions of Use: public domain; no robots.txt). Statements naming the pass's places are quoted with Caltrans's time (card 'Caltrans highway report'); 'Is closed ...'/'Eastbound traffic is closed ...' there (not ramps, connectors, rest areas, set hours) makes 'I-80 closed eastbound' the Open? answer, status and board row; a closure elsewhere on the highway is named so the page never says 'none'. Tested on made-up closures (tests/ca_roads.py) only. SHIPPED 2026-12-22 ~10:27Z (7efdd52): the 8 California road pages read it too (corridors.json `ca_roads`, 15 highways in the one request): a closing statement there = 'Road closed? Yes' with Caltrans's words + headline/board 'I-80 closed eastbound, Colfax to the Nevada State Line' (ca_roads.road_label()); none = 'names none either' instead of 'may not be on it'; 'For the Winter' never counts as 'elsewhere' (Snowmans Hill had quoted Monitor Pass's winter gate). Made-up I-80 + SR 18 closures read right on 3 road pages, home and CA boards. READ the first real storm closure in the text (collect log 'caltrans highways: <slug>: ...' and 'not read as a closure now: ...').
   READ + FIXED 2026-12-20 (b70220b): the first real ODOT closure on a road page (21:57Z, crash on US 26 at Jackson School Rd, North Plains): headline and 4 board rows said 'US 26 closed westbound' (ODOT's direction field) over ODOT's own 'all lanes closed in both directions'. Now a closing sentence that says both directions wins over the field, ODOT and Idaho 511 (wa_alerts.way_said(); WSDOT rows already did). By 22:12Z ODOT had dropped its closure mark with the same words: quoted as 'See ODOT's alert above', by design (maybe_shut).
   STILL TO READ in Oregon: the first time ODOT's two directions differ (Siskiyou, Deadman/Meacham, Tollgate, Sexton to Stage), and 'Chains Required' on one side only. A daytime collect log line 'odot_next: ... no report now for X' for a whole day means ODOT renamed a section: fix config.
   STILL TO READ (made-up cases only so far): a closure, or a chain requirement in Idaho 511's 'Special Conditions', on a joining segment. If the collect log says 'idaho_next: ... left out', ITD redrew a segment: push scripts/discover.py
   (idaho_joins() lists the joining Ids) and fix config. Idaho 511 has no US 30 segment for MP 387 to 399 (Soda Springs), so Fish Creek and Georgetown list one side only.
   FIX 2026-12-18 (01e7026): NWS alerts that start today and end another day name both days ('from 4 AM Fri to 4 PM Sun', was 'from 4 AM to 4 PM Sun', the same form as an alert that is all on Sunday); notes in queue-done-2026-12.md.
   SHIPPED 2026-12-18 12:39Z (0dbea1c): new snow in 'Next 12 hours' and on the boards is quoted in NWS's own words with their period when they say more than NWS's grid (snow_said()); notes in queue-done-2026-12.md.
   READ 2026-12-19: the first real two-period snow cards (Lookout, Lolo, Lost Trail, Montana): amounts and periods right, the words '4 to 6 in Saturday' fixed (c166a4e). STILL TO READ: the California road pages' card in the Sunday 12-20 storm.
   SHIPPED 2026-12-19 (c166a4e): a stretch without a report (ODOT and Idaho 511 drop expired ones) is no longer a 'change' on the boards or in 'Last 24 hours' (without_gaps()); notes in queue-done-2026-12.md.
   SHIPPED 2026-12-18 14:40Z (fdf7415): the 9 Washington passes answer 'Is it open?' from WSDOT's alert list too (scripts/wa_alerts.py, config `wsdot_road`, config/wa-mileposts.json); notes in queue-done-2026-12.md.
   READ + FIXED 2026-12-20 (2cdcbe9): the first real WSDOT alert on a pass (Satus, 'Disabled vehicle on US 97 blocking northbound lanes at milepost 27', closed flag 0): place and direction right, but 'Is it open?' said the alert list 'has none' and the boards
   were silent. Now 'See WSDOT's alert' with the quote, and on the boards (says_shut() / lanes_blocked(), blocked_now()); tests/wa_blocked_lanes.py; notes in queue-done-2026-12.md. STILL TO READ: a WSDOT alert with the closed flag on a pass, and how 'both directions' is worded.
   READ + FIXED 2026-12-20 (40759d3): WSDOT's second wording, 'Collision Blocking on US 97 northbound near Satus Pass near milepost 28.5' (flag 0), got 'No closure reported' again: now 'See WSDOT's alert' and on the boards too. When it is less, WSDOT's form says so ('partially blocking on', 'blocking the shoulder on',
   'Collision reported on'); all four real texts are in tests/wa_blocked_lanes.py. The shown question is 'Snow or ice on the road?' (was 'Snow on the road? Yes' over ODOT's 'Black Ice' at Willamette); the history key keeps the short form.
   READ + FIXED 2026-12-20: WSDOT's real words for a full closure, on SR 241: 'Both directions at milepost 22 traffic is currently closed due to a collision ...' with RoadClosedFlag 0. So the flag is weak evidence: an incident that says 'is closed' of the whole road or one direction is a closure now (wa_alerts.closed_words(), at most 48 h old,
   strict: hours, a reopening, a lane, a ramp or an exit in the text = only quoted). Made-up copies on Stevens and Snoqualmie read right; STILL TO READ: the first one on our roads. Notes in queue-done-2026-12.md.
   SHIPPED 2026-12-18 (68d1880): the 14 Oregon passes answer 'Is it open?' from ODOT's incident list too (scripts/or_incidents.py, config `odot_road`: ODOT highway numbers + mileposts); notes in queue-done-2026-12.md.
   READ + FIXED 2026-12-21 (edab4ae): the first real ODOT closure on a pass (Government Camp, US 26, 'closed due to downed trees', MP 58 to 85, 11:34 PM PST): 'Closed', place, words and history right as built. But a second one 10 mi west (MP 44, the Portland side) stood only in the
   answers further down. Now every closure (up to 3) has its line at the top (alerts_top()), board rows say where (shut_words()), Bennett Pass says when US 26, where OR 35 ends, is closed (config odot_road "ends", ends_shut()); tests/odot_incidents.py. STILL TO READ: how ODOT reopens it, and one with a direction.
   DEFECT FIXED 2026-12-21 (5c3c153): at 00:24 AM PST ODOT widened that western row to MP 44 to 62 and Bennett Pass said 'Closed' (one check or two): ODOT numbers US 26 and then OR 35 as one highway (026), and the row's own detour is OR 35. A row filed under another route than config odot_road "own"
   is quoted ('on US 26 at ODOT's mileposts 44 to 62'), never the headline (or_incidents.on_pass()). Bennett's one-time history repair DROPPED 2026-12-23 00:2xZ. Notes in queue-done-2026-12.md.
   READ + FIXED 2026-12-21 10:28Z (01a3d79): ODOT's eastern US 26 closure had grown to MP 58 to 102.5 (Warm Springs); Government Camp, its boards and Bennett said '4 to 17 mi east', where our stretch ends. Now 48: where() uses "reach", not cut at the end of our stretch unless the road itself ends or
   another ODOT highway number takes over there (or_incidents.on_pass()). Highway 26's list goes by the end that comes first; the home page counts alerts on the Iowa roads. STILL TO READ: ODOT reopening US 26 (closed since 11:34 PM PST 12-20). FIXED 2026-12-23 08:4xZ (526dbbc): an Idaho 511 closure that runs on past our stretch is named by the place there ('59 mi west of Lolo Pass to past Kooskia', id_events.reach(); never past a state line; tests/idaho_events.py +4);
   FIXED 2026-12-23 04:31Z: the top of an Oregon road page now lists the longest delay ODOT estimates first, then the newest (or_incidents.delay_rank(), wa_alerts.road_top(); tests/odot_incidents.py +4).
   READ + FIXED 2026-12-21 12:28Z (e5bbbc0): three first ODOT rows said more than ODOT did. Tollgate 'Closed' (3:54 AM PST) under a 'Conditional Closure' ('Local freight and passenger vehicles only'); OR 35 'closed 11 mi north of Bennett Pass' on 'An unconfirmed report'; Bennett 'Closed' for a tree 'blocking SB'.
   Now the first two are quoted ("marked": 'See ODOT's alert', also on the boards), the third is 'Closed southbound' (wa_alerts.one_way(), only when ODOT's direction field is empty; 'BTH' = both). Second history repair DROPPED 2026-12-23. Notes in queue-done-2026-12.md.
   READ 2026-12-21: the first one-direction ODOT closure (I-84 westbound, MP 224 to 265, Pendleton to La Grande, 3:33 AM PST): Deadman Pass, the I-84 page and the boards right as built; its closed ramp gate at La Grande is only quoted. STILL TO READ: I-84 westbound, US 26 and OR 204 reopening.
   READ 2026-12-23 04:2xZ: ODOT's first crash closure with a direction on a road page (I-84 westbound, MP 85, The Dalles, 7:36 PM PST, 'A crash has closed the road westbound', impact Closure): headline 'I-84 closed westbound, The Dalles', the 'ODOT closure' line, home and Oregon hub boards right as built. STILL TO READ: how ODOT reopens it.
   READ 2026-12-21 10:24Z: the first real alerts on the Iowa hub (Winter Storm Watch from 6 PM CST Tue, 7 and 43 counties, and an advisory in 6): counties, times, two texts in one alert and both road pages right as built. North Dakota: none yet.
   FIX 2026-12-20 (bdd67a3): ODOT's impact 8 'Closure with Detour' ('A crash has closed the road. Follow detour.') was not read as a closure; Idaho 511 full closures naming a ramp as their end were dropped. Run tests/odot_incidents.py and tests/idaho_events.py after touching or_incidents.py, id_events.py or wa_alerts.py; notes in queue-done-2026-12.md.
   SHIPPED 2026-12-18 18:40Z (2c9933f): the 17 Idaho passes answer 'Is it open?' from Idaho 511's event list too (scripts/id_events.py, config `idaho_road`, config/id-roads.json), also when there is no road report; notes in queue-done-2026-12.md.
   STILL TO READ (made-up cases only so far): the first real Idaho 511 closure or crash on a pass's stretch (grep the collect log for 'Idaho 511 alerts: <slug>'). Check the place, the direction and whether a closure with set hours is 'Closed' only in them.
   SHIPPED 2026-12-18 (2026ed5): the 4 Oregon and 2 Idaho road pages answer 'Road closed?' from the same two lists (or_incidents.on_road, id_events.on_road, wa_alerts.road_label / road_top); notes in queue-done-2026-12.md.
   READ 2026-12-20: the first real ODOT closure on a road page ('US 26 closed westbound, 1 mile west of Beaverton', a crash at MP 65.69, 1:41 AM PST): headline, place, direction, board row and links right, also on the Government Camp and Ochoco pages' road links; no pass called closed; by the 10:27Z check ODOT had only 'left lanes closed' and the page was back to its reports. STILL TO READ: one on an Idaho road page.
   SHIPPED 2026-12-18 (66817a8): I-90 and I-82 Washington and the 2 North Dakota road pages answer 'Road closed?' the same way (wa_alerts.on_road, build_site.road_spot, corridors.json `places`); notes in queue-done-2026-12.md.
   STILL TO READ (made-up cases only so far): the first real closure on I-90 or I-82 (grep the collect log for 'WSDOT alerts: i-90-washington'; Winter Storm Warning until 4 PM Sun 12-20) and on I-94 or I-29 ('NDDOT alerts: i-94-north-dakota'). Check the place, the
   joining of pieces, and NDDOT's real words for a closure: its 5 alerts on 12-18 were all 'Warning', so 'Closed'/'Blocked' and the delay field are guesses from its map legend.
   SHIPPED 2026-12-19 (14bb7fd): Teton (ID 33 from Driggs) and Raynolds (ID 87 from Henry's Lake) show Idaho 511's events on their Idaho side (build_site.idaho_up, config `idaho_up`); notes in queue-done-2026-12.md.
   STILL TO READ (made-up cases only so far): the first real closure or crash there (grep the collect log for 'Idaho 511 alerts: teton-pass' or 'raynolds-pass').
   READ 2026-12-19: the first real ODOT alert on a pass (Ochoco, 'Closed to commercial motor vehicles ... only local traffic', 36 mi east of the summit): quoted, place right, never 'Closed'. A flagged ODOT closure is still to come.
   SHIPPED 2026-12-19 (f12d1fe): Washington pass reports are read sentence by sentence (wa_alerts.pass_report): the closure's words at the top, one direction, planned/partial/reopened/other road; notes in queue-done-2026-12.md.
   READ 2026-12-19: the first real WSDOT closure on a pass (White Pass, US 12 MP 151 to 183, collision) was ONLY in the pass report, never on the alert list: 'alert list has none' is weak evidence. A flagged WSDOT alert on a pass is still to come.
   STILL TO READ (made-up cases only so far): WSDOT's real words for a one-direction closure, for planned avalanche work, and I-90's headline 'Closed eastbound at Snoqualmie Pass'.
   READ + FIXED 2026-12-19: when WSDOT closes a pass it soon writes 'Pass Closed' in place of the chain rule (White Pass, 8:25 PM PST): no longer a 'change', no 'chains not reported' beside 'Closed' (hist_key()); notes in queue-done-2026-12.md.
   SHIPPED 2026-12-19: the US 26 page lists ODOT's alerts on the part it shares with US 97 at Madras (corridors.json `odot_shared`, hwy 004 MP 92.08 to 97.29 from ODOT GIS); notes in queue-done-2026-12.md.
   READ 2026-12-19: White Pass reopened 10:28 PM PST 12-18. WSDOT writes no 'reopened': the closure sentence just goes and surface + chain rule come back. At the next check (10:39 PM) the page said 'No closure reported', the board 'Changed 10:39 PM, was "Closed"'. Right, no change needed.
   FIX 2026-12-19 (5f923e7): an NWS text shared by two alerts is split, each alert quotes only its own part (nws.own_part()); freezing fog swallows plain fog of the same hours; notes in queue-done-2026-12.md.
   FIX 2026-12-19 (94184bc): road pages name a chain rule in plain words in counts and headline (rule_kind()), WSDOT's chain rules count on I-90 and I-82, and the snow level line no longer contradicts NWS's own snow; notes in queue-done-2026-12.md.
   FIX 2026-12-19 (31124cc): chains required on the way up stand at the top and on the boards (next_rule(), Bennett); a snow depth over 150 in is marked as a possible typing mistake (Tollgate); 'None reported' against 'Not reported' is no change (differs()); notes in queue-done-2026-12.md.
   FIX 2026-12-19 (0764c25): water on the road (ODOT 'Standing Water / Flooding', I-84 at Deadman Pass) stands at the top, on the boards, in the answers, the history and the road pages' lists (water_in()); notes in queue-done-2026-12.md.
   STILL TO READ (made-up cases only so far): WSDOT's, Idaho 511's, MDT's, NDDOT's and Iowa DOT's real words for water on the road in the Sunday to Tuesday storm (WATER_WORDS): grep the live pages for 'water' and 'flood', and check none is missed.
   FIX 2026-12-19 (926c388): the California pages read every chain-control code on Caltrans's own chart, not only R-0 to R-3 (traffic held, escorted or metered, R-1 for trucks, 'watch for snow', truck rules); notes in queue-done-2026-12.md (CC_CODES, cc_read()).
   STILL TO READ (made-up cases only so far): the first real ESC, VM, W or R-1 MODIFIED code (HT, MAX and MIN read 12-21) (grep the live California pages for 'held', 'escorted', 'metered', 'watch for snow', 'trucks only').
   SHIPPED 2026-12-19 (2f39650): the 'Next 12 hours' card quotes NWS's snow for the 36 h from now when it falls after the window (snow_after()), and says 'no new snow in these 12 hours' under a winter alert; notes in queue-done-2026-12.md.
   FIX 2026-12-19 (21d39ca, 24f9ff6): Stevens Pass said 'Closed' while open: WSDOT's 'should an extended closure become necessary' (a notice of avalanche control at 4 AM Sun) was read as a closure. Such a notice now stands at the top and on the board; notes in queue-done-2026-12.md (_IF, _NOTICE, notice_when()).
   FIX 2026-12-20 (5149741): WSDOT's own 'An extended closure may become necessary' would have been the same false 'Closed', 'An extended closure is expected, US 2 is closed ...' a false 'No closure', both directions closed 'Closed eastbound'; 'will close at 9 a.m.' is a notice now.
   57 report texts are kept in tests/wa_pass_report.py (run it after touching wa_alerts.py; add WSDOT's real words from Sunday); notes in queue-done-2026-12.md.
   LIVE DEFECT FIXED 2026-12-20 (f75fb1e): Bozeman Pass said 'No current report' while MDT had 'Severe driving conditions' on it (a code we did not know was dropped); tests/mdt_codes.py; notes in queue-done-2026-12.md.
   FIX 2026-12-20 (3e078a2): road words we don't know are never green (classify(), odd_label(), tests/surface_words.py); notes in queue-done-2026-12.md. Grep the collect log for "we don't know" in the storm and teach the code the real words.
   STILL TO READ (made-up cases only so far): MDT's real code for a closed road ('road_closed' is a guess from its legend), and how its codes change when Bozeman Pass reopens or clears.
   SHIPPED 2026-12-20 (d24cb47): WSDOT took the Stevens notice (avalanche control 4 AM PST) out of its report at 9:14 PM PST without saying why; our page had just stopped mentioning it. A notice with a time that goes before that time now stays at the top, on the boards and in 'Is it open?' (dropped_notice(), until 2 h after its start), with the check it was last in. tests/wa_dropped_notice.py; notes in queue-done-2026-12.md.
   SO IN THE 12Z AND 14Z RUNS: the work may not happen. If it does, our line must give way to WSDOT's new words; at 14:00Z it must be gone.
   SHIPPED 2026-12-20 (a88c679): California road rows and links to them say where the chain controls are (cc_spread(), tests/caltrans_spread.py): Highway 89 would have said only 'Closed at Monitor Pass' all through the storm. Nothing to see on a day without chain controls;
   SHIPPED 2026-12-20 (7fc5e82), before the first Sierra chain controls: pass pages say where each rule is ('R-2 at 9 places, from Nyack to Boca; R-1 ...'), plain checkpoint names, signs that only hold traffic not counted; notes in queue-done-2026-12.md.
   READ + FIXED 2026-12-21 (90cff39): the first real chain controls, R-2 on SR 89 at Emerald Bay from 4:06 PM PST: rows, 'R-2:' said once, Highway 89's headline and California's rows right as built. Fixed: the Tahoe page answered 'Yes: chain controls R-2' for five highways;
   now 'on SR 89' (cc_roads(), one to three highways of several; also board rows and links; tests/caltrans_spread.py). STILL TO READ: Donner and Echo with controls of their own (next line), and Big Bear and US 395 naming their highway.
   READ + FIXED 2026-12-21 (cb83a42): Donner's and Echo's first controls (5:55 to 6:13 PM PST; R-3 eastbound and R-2 westbound at Donner, westbound cars held at Truckee = the first real HT; Echo R-2). Rules said once, places and boards right as built, but no direction:
   'All traffic held at Truckee' read as if I-80 was shut both ways. Now 'All westbound traffic held', 'R-3 eastbound at 3 places ...; R-2 westbound ...' (cc_way(), cc_held(), tests/caltrans_names.py). The 'a' rows of a sign listed twice carry the truck code (MAX, MIN): own line, as built. Notes in queue-done-2026-12.md.
   FIXED 2026-12-23 14:4xZ (c66672b): the headline names the direction when only one side has the strictest rule ('Chain controls R-3 eastbound, R-2 westbound', 'Chain controls R-2 westbound'; cc_rule_ways(): only with checkpoints in exactly two directions and every rule row naming one; '*' rows keep the bare rule); one-rule road board rows say 'westbound at ...' too. tests/caltrans_names.py. Made-up Donner build only: STILL TO READ at the first real one-way control.
   READ 2026-12-21 03:05Z: both directions were held at Truckee at our 6:50 PM PST check (page: 'All traffic held at Truckee', no direction, as built); by 6:52 PM Caltrans had put R-2 back in place of HT, from Drum to Truckee both ways. STILL TO READ: whether a storm closure of I-80 comes as HT, as 'closed' or on the lane closure list.
   READ 2026-12-21 (04:17Z, in the 03:05Z artifact): the first real WSDOT closure on I-90 (6:46 PM PST, 'Eastbound at milepost 93 Elk Heights is closed due to multiple spinouts and collisions', gone by our 7:31 PM check) and ODOT's on OR 58 ('The highway is closed', MP 4 Pleasant Hill). Headline, direction,
   place, quote, 'Road closed?', board rows and links right as built, Willamette Pass (its stretch starts at Oakridge) rightly not 'closed'; both texts are in the tests now. WSDOT again wrote no 'reopened': the alert just goes.
   READ + FIXED 2026-12-21 (d24e105): US 395's first controls (R-1 at 11 of 64 and SR 203 at 8 of 9). Deadman Summit said 'from S End of Trees / 1 Mi. N of 203 to 7 Mi. S of Lee Vining'; District 9's names are plain now (cc_plain9(), cc_short(), tests/caltrans_names.py). A truck rule at over 3 signs
   is said once at the top of a road page (cc_truck_spots(); I-80 named all 24 before 'Road closed?'), and Echo quotes Caltrans's 'using Donner Summit' as its standard sentence (cc_truck_words()). Notes in queue-done-2026-12.md. STILL TO READ: Big Bear's first controls (snow above 7,000 ft Monday to Tuesday).
   READ + FIXED 2026-12-21 (d311828): Highway 89's headline, its board rows and 11 links said 'Closed at Monitor Pass' (shut since 11-13) over chain controls at 34 of 49 checkpoints. Now 'Yes: chain controls in effect; Monitor Pass closed for the winter' (cc_winter(), tests/caltrans_spread.py; notes in queue-done-2026-12.md).
   READ 2026-12-21 06:25Z: westbound cars still held at Truckee, 2.5 h (HT since 7:53 PM PST), and nothing on the lane closure list: a long hold stays HT. It ended by our 12:14 AM PST check (about 4 h 20 min): HT gone, Truckee's westbound sign R-0 with a date of 12-19, R-2 around it; page back to 'Chain controls R-2' as built. Big Bear: none yet. Idaho 511's first 'Roadway blocked ... Both Directions ... All lanes blocked' (US 95 MP 141, no closure flag): quoted on top,
   on the boards and under 'Road closed?', as built. Donner's forecast numbers were one issue behind (1:01 PM) at the 06:09Z check, right (9:42 PM) at the next: NWS's cache, as known.
   READ 2026-12-20 12:27Z: no closure or stopped traffic at Stevens from WSDOT (report 3:01 AM PST, alert list 4:27 AM); our line on the dropped notice still stands, as built.
   READ 2026-12-20 14:12Z: Stevens right: our line on the dropped notice is gone, WSDOT never wrote of stopped traffic (report 3:01 AM PST, alert list 6:12 AM), so its real words for work under way are still to read.
   READ + FIXED 2026-12-20 (be15543): the first real NWS Avalanche Warnings (Bozeman, Montana hub) said 'no end time given' over a text that gives one, and not that they are for the backcountry; nws.stated_end(), tests/nws_alert_end.py; notes in queue-done-2026-12.md.
   FIX 2026-12-20 (2cff54f, 5a5ff30): NWS's servers gave Snoqualmie's snow and temperature numbers of the evening before 6 times out of 8, so pages could go back 8 h; the newest one is kept and asked for again (newer(), behind(), tests/nws_newest.py); notes in queue-done-2026-12.md. If a log says 'numbers behind the words' over 5, look again.
   P3 SEEN 2026-12-20: WSDOT's alert list can carry a 'Pass Report' with a tire rule for a stretch below the pass (US 97 MP 1 to 20, 'Traction Tires Advised ... both directions', OBJECTID 731474, while Satus at MP 27 has 'Required'). wa_alerts.REPORT_CATS drops it. Nothing on the page is wrong;
   the Satus page could list it under 'Road up to the pass', as Oregon, Idaho and Montana do. Build it when a stretch has a stricter rule than its pass.
   STILL TO READ: the first flood alert with an open end on one of our pages ('until further notice').
   FIX 2026-12-20 (2b01144): a board row's new headline now names old and new: Santiam and Ochoco read 'Chains and tires: "Carry Chains or Traction Tires" Changed ..., was "Carry chains or traction tires"', as if nothing had changed (the headline had gone from chain advice to snow). tests/board_change.py.
   DEFECT FIXED 2026-12-21 (7c05a61, 1c52d77): the site could stand still for 20 to 50 min (12-20 twice; 02:04Z to 02:23Z tonight, as chain controls reached Donner). GitHub now and then accepts the dispatch of the next run and gives it no jobs for 33 to 37 min, or ever (runs 50711733211, 50715632599, 47899613478 stay 'queued': harmless).
   Now `next` watches the run it started and sends another after 90 s without jobs (up to 5); for that the locks moved from the workflow to the jobs, so a push also deploys in 3 to 6 min. READ 04:17Z: right since 03:05Z (collects at 03:15, 03:31, 03:46, 04:01, 04:16Z, each 'began (dispatch 1)'). STILL TO READ: a real second dispatch; `next` logs say 'dispatch N: no run with jobs after 90 s' when it had to.
   READ + FIXED 2026-12-21 (4541987, 98a7cf2): 'I-84 closed in 2 places' had lost its 'westbound' when ODOT added a second westbound stretch; Sherman's 'Compact snow and ice. Snow drifts in places' read as snow 'in places' (snow_spread(), tests/surface_words.py). Notes in queue-done-2026-12.md.
   READ 2026-12-21 14:12Z: the first hold on US 50 (HT at Sand Flat eastbound and Meyers westbound, 6:13 AM PST; still on at 6:52 AM), nothing on the lane closure list: Echo, Highway 50, Lake Tahoe right as built.
   READ + FIXED 2026-12-21 (d99af7a): NWS's first alerts split by height in one zone (Medford: Winter Storm Warning above 2,000 ft, advisory below, in Josephine, Jackson and Siskiyou counties). The I-5 pages named the warning at Grants Pass and Dunsmuir without its height; now 'above 2,000 ft' on road pages
   and boards, and the quote ends with NWS's own WHERE ('the Interstate 5 passes north of Grants Pass', so Sexton at 1,960 ft is in it). nws.height(), where(), alert_height(), tests/nws_height.py. Also: a road page's top alerts give the agency's update time (I-84 quoted Saturday's high water undated), and an alert that starts within 15 min is on.
   SHIPPED 2026-12-21 (d0c738a): why Caltrans holds traffic: scripts/signs.py reads its roadside signs (CWWP2 cms, same server and terms) only for a district with an 'HT' checkpoint; Echo Summit, Highway 50 and Lake Tahoe quote 'CRASH HOLDING TRAFFIC EXPECT DELAYS'. tests/caltrans_signs.py.
   STILL TO READ: the signs' words for a hold in snow without a crash, and at Truckee (words not in signs.CAUSE show no line). LATER: signs that name a crash or closure while nothing is held.
   LIVE DEFECT FIXED 2026-12-21 (93b3d60): WSDOT's 'This image is currently unavailable' card stood as a camera picture 'minutes old' on 20 of our 57 WSDOT cameras (17 of 21 at Snoqualmie; its summit strip was all cards from 7:22 AM PST, start unknown).
   collect.wsdot_placeholder() knows it (tests/wsdot_card.py: 0 false on 382 other live pictures + 198 review frames); pages say 'WSDOT says ... currently unavailable' and ODOT's 14 cards read the same way. DONE 9e3d633: road pages name such cameras (road_cards(), tests/road_cards.py). READ 20:30Z: still 17 cards at Snoqualmie. NEXT: read the pages when the pictures come back.
   MEASURED 2026-12-21, do not redo: lens guard by detail (Laplacian) is REJECTED. The gap seen at 8:07 AM came largely from the agencies' caption bars; without them Echo's covered lens (3.2) = Donner's and Government Camp's right snow calls (3.0, 3.25). On the teacher's 'obst' labels it finds 2 of 70 and
   flags 42 of 891 storm-day student snow readings. A head on SigLIP of the picture's lower half (engine train/lens_head.py, report lens-2026-12-21.md, heads in HF student/lens-2026-12-21.json, NOT used by the site) finds 19 of 70 on unseen passes, flags 18 of 891, Echo 2 of 2 (only two readings: thin).
   OPEN: some of those 18 may be WSDOT cards (Snoqualmie cam 18: 7 of 22) and some look wrong (Flesher cam 2: 3 of 42). Re-run without cards (collect.card_file) before using it. Echo's lens was clear again by 10:31 AM PST, so no hurry.
   READ 2026-12-21 18:20Z: US 50's hold ended by 10:01 AM PST (about 4 h): R-2, board, history right as built; I-90 at Kittitas no longer listed as closed. First real Idaho 511 alert on a pass (Fish Creek, US 30 westbound MP 376.8, disabled vehicle, 'All lanes blocked'): quoted, place and direction right, 'See Idaho 511's alert', on the board. Big Bear none.
   READ 2026-12-21 16:07Z: US 26 open again at Government Camp (ODOT took both closures out by 7:07 AM PST) and I-84 westbound by 7:52 AM: headline, boards and 24 h history right as built. US 50 still held (since 6:13 AM); I-90 eastbound still closed at Kittitas (6:01 AM, semi); Big Bear none.
   READ + FIXED 2026-12-21 (cb1b4f7): Idaho 511's 'Drifting Snow' (special conditions) beside a 'Wet' surface: Malad Summit's headline said 'Snow or ice on the road', its answer 'None reported', its row 'Wet'. Now 'Drifting snow' with both quotes, and 'Wet; Drifting Snow' on the boards
   (special_snow(), tests/special_snow.py). Malad's history repair DROPPED 2026-12-23 (with the 'In places' one). STILL TO READ: 'Blowing Snow' or ice words there (made-up cases only).
   READ 2026-12-21 20:08Z: the first closure on Snoqualmie's own stretch in daylight (I-90 westbound, 22 mi east, one or two checks around noon PST): the headline went back when WSDOT's alert became 'Expect backups and delays due to a collision' (12:04 PM), which is quoted on top. Right as built. Big Bear: still no controls at 12:27 PM.
   STILL TO READ: whether ODOT's row 'US 30 closed. Local traffic only. I-84 is closed westbound' (I-84 MP 265 to 302) means I-84 itself is shut to Baker City; quoted word for word, not joined with MP 224 to 265.
   NEXT: the dated checks above from Sunday 12-20.
   P3: NWS's forecast text can lag about 1 h (their cache), so 'possible tonight' shrinks late. MEASURED 2026-12-19, do not redo: NWS's neighbouring square at the pass's height is no better (queue-done-2026-12.md).
   P3 left: ND '1 of 749 were last updated', ND verdict could count rain on icy segments; Pillow getdata() before 2027-10.
00. **Q41 Google hardly reads our pages again (operator 2026-12-20).** open, waits on OWNER D43; after Q38's dated checks. FOUND in the daily snapshots (URL Inspection `last_crawl_time`): 73 of 75 indexed pages were last crawled
   2026-11-27 to 12-01, 2 around 12-10, 18 never; not one page moved between the 12-11 and the 12-19 snapshot. So Google still shows the OLD titles and layout: nothing shipped after 12-01 (Q38 webcam template, Q40 hubs) can be
   measured, and Q39's 4 pages are not in the index at all. Causes on our side: every sitemap date was the build date, every day; no pass page linked to its road page or the camera pages (road pages had 2 or 3 links in, camera pages 1).
   SHIPPED 2026-12-20 (18ca1de): links (wider_html, other_roads_html, cams_line) and real dates (scripts/lastmod.py, keep/lastmod.json, tests/lastmod.py). Why Google slowed down is NOT proven: a 4-week-old site with few links from outside
   is a likely reason too, and only Crawl stats can tell (D43b).
   READ 2026-12-21: the first pages re-read since 12-10: Lolo (14:27Z), Stevens (14:31Z) and Canyon Creek (19:18Z), all three today; 18 still never. Too few to say why (the 12-20 links and dates, or the storm).
   READ 2026-12-22 (snapshot 17:32Z): 21 of 97 crawled in 7 days (0 on 12-19); the 10 D43a pages were all crawled and indexed 08:34-08:51Z, minutes after the request (CA/OR/WA camera pages, ND hub, I-80 CA, I-5 CA, Hwy 89 CA, US 95 ID, I-90 WA, I-90 MT): Q39/Q40 GSC clocks start 12-22, measure from ~01-05. Still never crawled: MN x4, Siskiyou, Deadman, Sexton, Stage Road, Teton, Wauconda, Hwy 58, MT cameras. All 97 in sitemap.xml (Google last read it 12-18).
   NEXT: each daily snapshot now has a line "Google's last crawl: N of 93 in the last 7 days"; read it (12-19: 0 in 7 days, 2 in 14, 18 never). Do not judge Q38, Q39 or Q40 by clicks before their pages have been crawled.
00. **Q39 State camera pages for '<DOT> cameras' searches (Claude in chat 2026-12-12, from the owner-asked where-next research; docs/research/where-next-2026-12-09.md step 3).** open, next after Q38 while Q38's rest waits on Q34. Demand (avg/mo, 3-5x in winter): caltrans cameras 60.5K, odot cameras 40.5K, wsdot cameras 12.1K, mdt cameras ~1K; Seattle-mobile SERP: 'caltrans cameras' top = ArcGIS, Facebook, caltraffic.com (ranks 24-37 with a bare list), Caltrans GIS only #8: open. One page per approved source (Caltrans, ODOT, WSDOT; MDT after), e.g. /states/california/cameras/: every camera we already collect, grouped by road and ordered by milepost, age on each image, our reading caption (student only, $0), worst-first filter, link to each pass page, agency credit (ODOT disclaimer on Oregon). Title 'Caltrans Cameras: Live California Road & Pass Webcams'. Lazy-load images below the first screen; check page weight on a phone. New URLs -> sitemap + to_index. One state per run, California first. Same QA, design and persona checks.
   SHIPPED 2026-12-12: /states/{california,oregon,washington,montana}/cameras/; notes word for word in ops/queue-done-2026-12.md under Q39. NEXT: measure GSC '<DOT> cameras' only after Google has crawled them (Q41: never, as of 12-19).
   FIXED 2026-12-23 (e9ea79f): the California index put US 395 under R-1 before SR 88 under R-2 (equal levels went by camera count); now cc_strict() after the level, also for 'worst on our pages'.
   FIXED 2026-12-23 22:2xZ (3622465): the note under the intro names the cameras we got no image from (up to 4, linked to the agency's newest image, missed_cams() as on pass pages); agency cards in its words ('ODOT says these cameras' images are currently unavailable: US 26 at Blue Box Pass summit ...').
   FIXED 2026-12-24 06:3xZ (76f1038): card mileposts cut to the tenth, never rounded up (mp_tenth(), ROUND_DOWN: WSDOT 'Stampede Pass Exit 62' at MP 62.97 read 'Milepost 63.0', now 62.9; 65 cards move 0.1: CA 37, OR 24, WA 4; commit message's '25' is wrong); the build log warns when a US 26 camera has no position and the page falls back to milepost order (tests/milepost_tenth.py). Q39 P3s left: none named.
00. **Q40 State hubs built for '<state> road conditions' (Claude in chat 2026-12-13; where-next step 2, docs/research/where-next-2026-12-09.md).** open, next (Q38 rest waits on Q34; Q39 measure ~12-26). Demand avg/mo (3-5x in winter): north dakota road conditions 74K (301K Jan), iowa 40.5K, montana 27.1K, california 9.9K, oregon 6.6K, idaho 4.4K, washington 2.9K. Seattle-mobile SERP 'north dakota road conditions': ND DOT #1, then ND DOT on X, local news, a border site: #2-4 open. GSC 12-13: /states/iowa/ pos 49, /states/montana/ 30, /states/north-dakota/ not in the page table. Per state, one run each, ND then IA then MT: first phone screen answers 'can I drive across the state right now?': statewide counts from the official feed (closed / no-travel / blowing snow / ice / normal, with the agency's own words and time), the worst segments first with their cameras, then interstates and passes. Title like 'North Dakota Road Conditions Now: Closures, No-Travel Advisories & Cameras'; H1 'North Dakota road conditions'. Same URLs, no new pages. Read the current hub first and keep what works; check why ND has no GSC rows (indexed? canonical?). Same QA, design and persona checks.
   SHIPPED 2026-12-13: ND, IA and MT hubs; notes word for word in ops/queue-done-2026-12.md under Q40. NEXT: measure GSC only after Google has crawled the new version (Q41: Iowa and Montana last read 11-29, North Dakota never).
   P3 left: MT route numbers on non-interstate rows (feed has corridor ids only).
   FIX 2026-12-24 00:3xZ (3abce52, live defect): in the blizzard Iowa DOT titled 36 segments 'Travel is not advised.' (purple; 2 on I-80, 1 on I-35, US 20/30/65/69, IA 92 ...); IA_CLASSES matched only 'travel not advised', so the hub said '0 travel not advised' in green, '36 without wording we can place', and listed those red rows after 223 'partially covered' ones. Now counted, named in the verdict and listed right after impassable (tests/ia_classes.py; old code fails 9). Road pages were right (iowa_level).
   P3 FIXED 2026-12-24 02:3xZ (c95f993): two builds of one run ordered the MT hub's NWS quotes differently (NWS lists its alerts in a new order per question); state_alerts() now orders each alert's texts by their areas and the places by name (tests/state_alerts_order.py; old code fails 5). Two new builds of one run: IA/MN/MT/ND hubs identical. MT route numbers: MDT's geojson (541 features read 12-24) still has only route ids C0000xx, no signed name; leave until a source maps them. (ND hub board rows carry the stale note now, read live 12-23.)
   FIX 2026-12-24 04:4xZ (see run log): in the blizzard the I-35 IA page, IA hub and home board said only 'Route impassable' (9 of 21 segments, Exit 111 near Ames to Minnesota; Des Moines and south covered but open) and I-80 IA 'Travel is not advised' (2 of 27, Ankeny to Colfax). Now ia_stretch_label(): 'Route impassable, Exit 111 (near Ames) to the Minnesota Border'; split runs 'in N stretches'; Iowa DOT's words alone when its 'Between A and B' cannot be split for certain (tests/ia_stretch.py).
   FIX 2026-12-23 10:2xZ (863fd44): the ND hub's interstate line counted old segments per direction ('I-94 (40 segments not updated since Dec 22)') over the board row's '20 of 33'; now nd_segments' count, the board's words: '(20 of 33 segments last updated more than 18 hours ago)'.
   FIX 2026-12-23 16:4xZ (a32b137, live defect): in the blizzard Iowa DOT's 6-hour forecast said 'Mostly cloudy. Wind gusts of up to 14 mph' on I-35 segments it called impassable with white-outs (NWS hourly at Dows: snow and blowing snow, 28 mph, 84-95%); the IA hub said 'mentions no snow, sleet or ice on any segment; gusts up to 25 mph' under a Blizzard Warning. Now a forecast without snow or ice words is left out, with one line saying why, while NWS has a snow or ice alert (no watches) within 6 h: hub (state alerts), I-35/I-80 IA rows (road alerts). snow_alerts(), ia_fc_shown(), tests/ia_forecast.py. READ 2026-12-23 20:2xZ (4b6805d): it does not: all 699 segments said only 'Mostly/Partly cloudy. Wind gusts of up to N mph' (11 mph on I-35 at Dows, 25 at most) while NWS's grid at Dows had snow + blowing snow, gusts 35-39 mph. Now shown only when it names snow, sleet or ice, with or without alerts; no hub 'no snow' line, no Iowa DOT gusts, no 'left out' sentence.
   D48 SHIPPED 2026-12-24 10:3xZ (340e0b2): Iowa DOT closures and incidents on /roads/i-80-iowa/ and /roads/i-35-iowa/ from Iowa DOT's open data (data.iowadot.gov CARS511_Iowa_View + 511_IA_Event_Lines_View, CC BY 4.0; data.iowa.gov's Socrata copy answers 404 since that portal moved). First read: I-35 blocked both ways, Exit 111 (near Ames) to the Minnesota Border (winter storm); I-80 EB right shoulder blocked (stalled vehicle). measure the 15-min copy against 511ia.org once. MEASURED 2026-12-24 18:18Z: the open-data layer's newest event was issued 12:08:13 PM CST, 10.5 min before our read (201 events: 18 closures, all on streets/roads outside I/US/IA; 12 lane closures, 62 warnings), so it keeps Iowa DOT's stated 10-minute pace and our copy is at most ~25 min old. 511ia.org's own map layer could not be compared: the MnDOT layer names (closures, incidents) return nothing there (2 POSTs, only winterDriving answered); not probed further.
   SHIPPED 2026-12-24 12:3xZ (42ae657): the IA hub lists Iowa DOT's full closures and crashes on every interstate, US and Iowa highway (ia_hub_events_html(), ia_events.highways(), rows() per route; extents now fetched for I/US/IA, ~256 KB, two ends kept). First read: I-35 blocked both ways Exit 111 (near Ames) to Minnesota; US 18 blocked both ways, I-35 (near Clear Lake) to US 65 (near Mason City); 78 other highway events + 20 on city/county streets counted with a 511ia.org link. A closure makes the headline red when the winter report has none; I-80/I-35 lines name their own; a closure with Iowa DOT's 'Working hours are ...' is listed with them, never a headline (road pages too). STILL TO READ: the first real working-hours closure on an interstate; how Iowa DOT reopens I-35/US 18. Measure the 15-min copy against 511ia.org once.
00. **Q42 Minnesota (OWNER D46 YES 2026-12-22).** open, sprint, after D39 Idaho. Build from the keyless IRIS camera list and 511mn road conditions (read config/SOURCES.md MN row and docs/research/state-terms-2026-11-27.md first; robots.txt; if 511mn conditions are only reachable through a site that refuses or needs a key, quote what the public pages give and say so, never work around it). Run 1 DONE 2026-12-22 12:28Z (b0e7dea): /roads/i-94-minnesota/ + a plain /states/minnesota/ hub of its road pages (the generic road-only hub, as ND had before Q40), home board group, /sources/ row and MnDOT disclaimer. Conditions: classic.511mn.org/api/graphql winterDriving (same CARS query as Iowa, one POST per run, ~430 segments statewide, ~200 KB; no update time per segment, so none shown); cameras: 13 images from public.carsprogram.org/cameras/MN/<id> (IRIS camera_pub has no image URLs for the rural multi-view cams; 511mn's map serves them there; Clearwater C30314 refused 403, skipped). NOT done: MnDOT incidents/closures (511mn events layer; the page says closures are not included and links 511mn.org). Run 2 DONE 2026-12-22 14:26Z (9366033): /roads/i-35-minnesota/ (south to north, MnDOT's I-35E/I-35W segments included and named first, config `mn_routes`; 15 cameras Twin Lakes to Duluth incl. one I-35W Minneapolis and one I-35E Saint Paul) and /roads/i-90-minnesota/ (12 cameras Beaver Creek to La Crescent; Austin's C30784 skipped: it looks at a city intersection, not I-90); one view along the road of each multi-view RWIS camera, picked by eye 12-22 (C30298-v5 refused 403, not used). Run 3 DONE 2026-12-22 (ac3cc79): /states/minnesota/ hub for 'minnesota road conditions' (49.5K/mo, 301K peak): title 'Minnesota Road Conditions Now: Snow, Ice & Closures, with Cameras'; verdict from all ~455 MnDOT winter-driving segments on 162 routes, grouped by MnDOT's wording (no legend class in the feed; MnDOT's 2014 categories Normal/Partially/Completely covered/Travel not advised/Closed per MPR News 2014-10-09, colours not mapped): closed for snow or ice, travel not advised (both always shown, grey at 0), snow/slush/ice, light or patchy, damp/wet/frost, normal; I-94/I-35 (with E/W)/I-90 lines 'X of N segments'; MnDOT's other sentences counted ('Snow is currently reported in the area' 42); worst roads first; our MnDOT cams on not-normal segments; NWS statewide alerts (HUB_STATES += MN). /sources/ row was done in run 1. QA: 23 test files right (mn_segments +16 checks); old/new builds on the same feeds differ only in the MN hub (+ Caltrans times); Playwright 320/390/1280 0 overflow, 0 errors, no-JS OK; reviewer FAIL (2 P2: 'normal' for a route missing from the feed, green '0 closed' chip) -> fixed -> PASS. Q42 build done. LIVE DEFECT FIXED 2026-12-23 06:33Z (fc8cfe5): MnDOT closed I-35 southbound, Exit 11 to the Iowa line, for a blizzard (11:31 PM CST 12-22) while every winter-driving segment and our I-35 page, hub and board said 'Normal driving conditions'. Now scripts/mn_events.py reads classic.511mn.org's closures + incidents layers (one POST per collect, zoom 16, ~15 events, ~5 KB slimmed; lastUpdated/beginTime fields exist, introspection is off); a 'Road closed' title is the headline, construction closures and later starts only quoted, ramps never; hub and home board show interstate closures (tests/mn_events.py). STILL TO READ: MnDOT reopening I-35, and a first 'Travel not advised' or blizzard closure in the winter-driving layer itself. Stop and take down if MnDOT objects.
00. **Q33 Check the student's snow calls (D33) at the first daylight collects 12-05.** open, first. Expect 'student snow' in the
   cascade tally and pass pages showing 'Cameras show some snow or slush on the lanes' + the 'our own image model' line. Then daily in
   drift: student snow vs fresh official reports; if under 60% agree over 20+ pairs, raise snow_gate to 0.95 and say so.
   Next (D32 yes): batch storm Sonnet + Opus reads, ready for when credit returns.
   CHECKED 2026-12-05 14:20Z: 14:15Z collect (first twilight) 'API unavailable, student-only'; tally {'student snow': 1}, 12 cameras
   no reading, 6 storm passes (ID Malad/Fish Creek/Georgetown/Geneva/Border, Teton). Pine Creek Pass live: 'Cameras show some snow or
   slush on the lanes' + the D33 line; Idaho 511 'Snow Covered' (3:48 AM MST): agrees 1/1; image 14:12Z shows white lanes. drift.py
   'Student snow calls (Q33, D33)' section added (b76b0a1; drift had skipped every student row): fresh/all pairs, agree = report snow or
   partial. NEXT: read it in the 12-06 daily drift (docs/bakeoff/drift-2026-12.md). D32 batch storm reads SHIPPED 12-05 16:50Z (see Q21c).
   READ 2026-12-06 12:20Z (drift 713bf31, window 11-29..12-06, 139 student snow calls on 19 passes): fresh pairs 24/26 agree (92%;
   report snow 19, partial 5, bare 2); all pairs 113/117 (97%). Over 20+ fresh pairs and above 60%, so snow_gate stays 0.9 (rule not
   triggered). NEXT: glance at this section in each daily drift; act only if fresh agree drops under 60% with 20+ pairs.
   READ 2026-12-16 15:00Z (drift 2db8aec, 12-09..12-15, 680 student snow calls on 30 passes): fresh 127/133 (95%), all 593/644 (92%); gate stays 0.9. Flags none.
   READ 2026-12-19 10:20Z (drift 6df5393, 12-12..12-19, 673 student snow calls on 30 passes): fresh 125/128 (98%), all 608/634 (96%); gate stays 0.9. Flags none.
   READ 2026-12-20 10:20Z (drift ade79de, 12-13..12-20, 671 student snow calls on 31 passes): fresh 129/132 (98%), all 609/631 (97%); gate stays 0.9.
   READ 2026-12-24 06:2xZ (drift 23c431e, 12-16..12-23, 785 student snow calls on 37 passes): fresh 168/168 (100%), all 737/749 (98%); gate stays 0.9. Flags none.
   READ 2026-12-07 14:40Z (drift e7b6c26, 11-30..12-07): fresh 45/47 (96%), all 184/189 (97%); gate stays 0.9. First D35 daylight run (14:21Z):
   Raynolds Pass (MT, new to the student) shown 'some snow or slush' while MDT says 'Dry' and the image shows dark lanes in low light:
   likely a twilight false snow call; watch MT/new-pass rows in drift before acting (one case, no rule triggered).
   READ 2026-12-08 08:20Z (drift cfe9433 via request d9c766f; 03:20Z cron did not run; 12-01..12-08, 274 student snow calls, 22 passes): fresh
   59/61 (97%; report snow 43, partial 16, bare 2), all 232/246 (94%); gate stays 0.9. Cascade spot 0/23, shadow 0/399; Flags none.
   16:20Z: Raynolds still shows the 7:21 AM snow call; 16:11Z image = dry lanes, snow on shoulders only. Live scan of 59 pass pages: 5
   student snow calls showing, 4 agree with the official report (Stevens, Loup Loup, Tollgate, Kings Hill), Raynolds wrong. Cause: the
   student snow row puts the pass in snow6, which blocks student bare for 6 h and no Claude look exists (D31). Asked OWNER D36.
00. **Q22 Storm display (D22 approved 2026-11-30).** SHIPPED 2026-11-30 14:27Z (56239f4) + bound 14:55Z (99279ea). NEXT: from
   tomorrow's docs/costs.md ("Opus unsure snow" column) check the added cost and how often pages show "Two of our readers agree";
   fold the owner's Teton check answers in when they land. COST READ 2026-12-01 06:17Z (docs/costs.md, 11-30 full day): Opus unsure-snow
   30 re-reads ~ $0.45/day (~$13/month at $0.014-0.016/read) of $4.02 that day; 'two readers agree' display count needs HF readings
   (no HF token in the operator sandbox): add it to drift.py or costs.py if wanted. ADDED 2026-12-01 08:19Z (b1a8b77): costs.md
   'two agree (passes)' column, same rule as the pages (read_cams.two_say_snow, Sonnet k < 0.7). 11-30: 40 readings on 16 passes
   shown as 'Two of our readers agree' (of 60 Opus storm+unsure re-reads); 11-28/11-29: 0 (before D22). Next: compare with drift's
   official reports for those passes once a storm day has several; fold in the owner's Teton answers. CHECKED 2026-12-04 18:45Z
   (f46a688 drift.py 'Two readers agree' section; drift run -> 745efe8, 7 days 11-27..12-04): two-agree readings vs FRESH reports
   17/17 snow (100%) + 9 partial, 0 bare (Sonnet sure snow 29/29); vs all reports 36/46 (78%; the 10 'bare' are stale/MDT reports,
   Sonnet sure 57/60). Fresh-pair snow recall ~30% -> ~48% with D22 (29+17 of 96). Opus re-reads that did NOT make two-agree: 23 snow /
   25 bare reports (48%), so the AND rule is what keeps precision. D22 holds; re-check after the next storm week. Teton answers done (Q19). Spec as approved: In read_cams: Opus re-reads a Sonnet reading only
   when Sonnet's k < 0.7 (storm mode included; confident Sonnet readings get no Opus). In build_site camread: show snow on the lanes
   when Sonnet k >= 0.7, or when Sonnet and Opus both say snow (wording "Cameras show snow on the lanes", note "two of our readers
   agree"); bare still needs Sonnet k >= 0.7 or the student (D21). Score it on the Teton set (expect ~48/61) and state the cost
   projection (D20) in the run note.
00. **Q21c More D24 savings (owner 2026-12-01: "lets keep working on cost also"; projection $91/month on 11-30, est. ~$60 after
   Q21b).** NOTE 2026-12-16: runs now start every 15 min, so after a top-up 'hourly' storm reads (50 min gap) come every 60 min, not 60-75: up to ~10-15% more reads; measure first. open, right after reading today's Q21b numbers. Done 2026-12-01 12:45Z by Claude in chat: AUDIT_SHARE 0.10 -> 0.03
   (routine Opus audits were ~37/day, ~$0.6/day). Next, in order, until docs/costs.md projects <= $50 with room for new pages:
   (1) calm reads use ONE camera per pass (the summit/primary one; the second camera only when the pass is in storm mode, snow was
   seen in the last 6 h, or the first image is unusable); expected ~-40% of calm Sonnet calls. Page keeps both images, reading notes
   which camera was read. (2) Sonnet calm reads via the Message Batches API (half price) when the batch returns within the run;
   otherwise next run picks it up (reading up to ~15 min later). (3) Lower the student gate on passes whose spot checks stay clean.
   Each step: state the projection before and after in the run note; never touch the storm path (Sonnet + Opus on unsure).
   STEP (1) SHIPPED 2026-12-01 ~14:40Z (operator): read_cams.one_cam_hold()/released(): on calm passes (not storm, no snow read in 6 h)
   only read_cams[0] (else camera 0) goes to the student/Sonnet; the second camera is held and read in the same run only when the
   first image comes back unusable or fails (through the cascade again), skipped when the first camera had a usable reading in the
   last 3 h. "one_cam": false in config/student.json = old behaviour. Page: "Read at <time> from the <title> camera." when one camera
   was read; calm line "we read one camera about every 3 hours; both hourly when snow is forecast or seen". Synthetic test 4/4
   (calm, snow 6 h, storm, first unusable via Sonnet and via student, skipped, read_cams order, flag off). Projection (estimate, 11-30
   storm-day mix, Sonnet $0.0049/read): ~$78/month after Q21b+3% audits -> ~$65/month (-~85 calm Sonnet reads/day); Opus storm +
   unsure (~$1/day on 11-30) is most of the rest. LIVE 14:50Z (run 46667985198): 13 second cameras held, 4 read after all (first unusable). NEXT: 12-02 costs.md;
   then step (2) batch API.
   STEP (2) SHIPPED 2026-12-01 ~16:25Z (cf68b8f): calm Sonnet reads (pass not in storm, no snow read in 3 h/6 h) go to ONE Message
   Batch per run (half price); the run waits up to 120 s (read step cap 270 s), else readings/batch-pending.json (HF) keeps the id and
   the next run collects it: rows keep the image time, "bt": 1 (+ "lt": 1 when late; late rows get no Opus second look, image not on
   that runner; k >= 0.5 snow then makes the next run read both cameras sync). Pending cameras count as read; held second cameras wait.
   Thumbs made at submit. Submit failure -> sync; "batch_calm": false = off. costs.py: batch reads at half price + per-day column.
   Synthetic read() test 7/7. Projection (estimate): ~$65 -> ~$53/month if ~70% of Sonnet reads are calm (batch caching best effort,
   so the real saving may be < 50%: read 12-02/12-03 costs.md). NEXT: live log 'batch ...: N calm reads ended in X s' or 'not ended';
   12-02 costs.md; then step (3) student gate per pass. LIVE 17:13Z (run 46700552147): 'batch msgbatch_...: 1 calm reads ended in 147 s
   of the read step' (5 student alone, 2 Teton storm sync); 16:36Z/16:54Z runs had only storm/snow cameras (sync). Batch ~2 min: at the
   120 s edge, so expect some 'not ended' + next-run 'collected' lines; check one pending pickup.
   PICKUP CHECKED 18:20Z: 17:32Z run 'msgbatch_01R6...: 6 calm reads not ended after 204 s'; 17:54Z run 'collected: 6/6 readings'
   (late batch 6), then its own 11 pending. Most calm batches miss the in-run wait, so calm readings land ~15-20 min late. NEXT: 12-02 costs.md, then step (3).
   12-02 02:17Z costs.md (drift request, full 12-01): 12-01 $1.93 (265 Sonnet, 75 batch; 104 student alone; Opus 26 storm + 7 unsure + 3 audit
   = $0.66) ~ $58/month, with the new settings only from ~14:40Z/16:25Z; 4-day projection $92 mixed old settings in. FIXED 2446286: costs.py
   projects D24 only from full days >= config/student.json "settings_since" (2026-12-02; bump on every reading change). D21 spot rows 0/9.
   Step (3) not yet: 9 spot rows in total, too few to clear any pass for a lower gate. NEXT: 12-03 costs.md = first full day at today's
   settings; if <= $50 Q16 resumes, else step (3) per pass once spot rows accrue, or Opus storm re-reads (now 1/3 of the bill) to the owner.
   12-03 02:17Z costs.md (drift request 8bc8abf -> efebdca, full 12-02): 12-02 $1.32 (250 Sonnet, 117 batch; 115 student alone; Opus 10 storm
   + 3 unsure + 0 audit) ~ $40/month: UNDER D24 $50 (estimate; all 12-02 Western daylight reads ran at gate 0.95, but config settings_since
   is 12-03, so costs.md still prints the 5-day $82 mix). D21 spot rows 0/18 (shadow 0/404): cascade stays. Step (3) not needed for D24 now;
   confirm with the 12-04 costs.md (full 12-03, the formal settings day). Room left ~ $10/month ~ 12 passes at ~$0.8/pass/month (12-02 mix).
   12-04 02:17Z costs.md (drift request cc94415 -> 1079756, full 12-03 = settings_since day): 12-03 $3.81 (487 Sonnet, only 60 batch;
   82 student alone; Opus 81 storm) ~ $114/month: OVER D24 (storm day; storm path = sync Sonnet on 2 cameras + Opus on unsure).
   D21 spot 0/23 over 7 days, shadow 0/667: cascade stays. Room for new pages: none until storm cost drops. Asked OWNER D32 (storm reads
   via batch, ~$1.98/day on 12-03's mix). Moot while credit is empty (D31 student-only). D32 YES (12-05).
   D32 SHIPPED 2026-12-05 ~16:50Z (operator): config/student.json "batch_storm": true. Every Sonnet read (storm/snow passes too) goes in
   the run's one batch; Opus second looks (same second_look rule) go in a second batch: this run's image if the Sonnet batch ended in-run,
   else the next run reads the image back from HF raw/ (hfraw) and sends it. A Sonnet row waiting for Opus is held in batch-pending.json
   (kind opus) and written once with o/ou/ok (24 h without Opus: written as read). Opus submit failure = sync Opus. Audit rows bt=1;
   costs.py prices them at half. settings_since 12-06. Synthetic test 21/21 + no-API path. Estimate (D32 ask): storm day $3.81 -> ~$1.98.
   NEXT (after credit returns, D30): first storm-day collect logs 'reads (N storm) ended/not ended' + 'opus second looks' / 'opus batch
   ... collected'; then that day's costs.md vs ~$2/day; storm readings now land ~15-35 min after the image.
   COST REPORT FIX 2026-12-16 (c59254b): costs.md ignored student-only days, so it kept projecting $69/month 'OVER' from 12-01..12-03 although live
   reads have cost $0 since 12-04. It now projects $0 while no read is paid and states the last paid rate ($2.30/day, 3 storm days); after a top-up it averages
   paid days only. Price per read now uses the whole month's reads (the 14-day window would have inflated it from 12-17). CHECK: the next daily drift run's costs.md.
   NOTE 2026-12-17: storm mode (read_cams.storm_trigger) starts when a Winter Storm Warning is issued, not when it begins; nws.py now keeps 'onset', so after a top-up it could wait until 24 h before the start (fewer paid reads).
00. **Q21b Widen the cascade allow-list (D24: projected $74/month vs $50; Claude in chat 2026-12-01 03:25Z).** open, first.
   Nov 30 after go-live: student answered 24 reads alone vs 242 Sonnet reads, because the allow-list admits only passes with their own
   confident snow labels (8). D21 as approved asked for >= 30 confident teacher labels per pass, not snow labels, and the 'seen passes'
   backtest (5-fold over all labelled passes: 2/184 snow shown bare at 0.99) is exactly that population. So: allow every pass with
   >= 30 confident teacher labels (day+twilight), keep every other guardrail (storm mode, winter alert, snow in the 12 h forecast,
   snow seen in 6 h, official snow/ice, usable, P(snow falling)), the 10% spot check and the D21 rollback rule. Report the new
   allow-list count, the day's student-alone share and the projected month in docs/costs.md; if still over $50, next levers:
   one camera per pass on calm reads, Opus audits only in storms, batch API for calm reads.
   SHIPPED 2026-12-01 ~04:40Z (operator): config/student.json allow "confident_labelled", allow_min_conf 30 (student_shadow.label_passes:
   engine rule, usable + lanes bare/snow + k >= kmin or Opus audit agrees, day+twilight, label files up to the heads' date; old
   "snow_labelled" mode kept for rollback). Synthetic test: threshold, audit agree/disagree, night, unusable, duplicates, date cut.
   Engine i5 has 4,245 confident lanes labels over 59 passes (~72/pass), so most passes should qualify. Cost: lowers readings only.
   LIVE 2026-12-01 14:13Z (run 46664174033, first daylight read): 'allow-list 49 passes with >= 30 confident labels (of 59 passes with any)'
   (was 8); student read 14 images in 12 s, answered 7 alone (6 bare, 1 unusable); 7 to Sonnet, all 'p(bare)' below the 0.99 gate,
   0 'not in allow-list'. Shadow job green. NEXT: 12-02 costs.md student-alone share + projection; D21 spot checks daily (> 1% snow shown bare = cascade false).
   12-01 06:17Z drift/costs (pushed ops/drift-request.json; 03:20Z cron had not run): 11-30 full day 503 Sonnet + 97 Opus = $4.02;
   projection $91/month (3 days, D24 $50). Shadow 11-30: 222 confident student-bare calls held back ONLY by the old allow-list, Sonnet snow
   on 0/222. Estimate: with the widened list ~200 of 503 reads skip (~$1/day), so ~$60/month: still over. Next levers if 12-02 confirms:
   Opus calm audits gated on the D24 projection, not the $40 cap pace (37 audits on 11-30); one camera per pass on calm reads.
   Drift flag: Pine Creek Pass 2/10 fresh pairs (8 'we bare / report snow'; ITD report covers the whole pass): watch, student guardrail
   (official snow/ice) already blocks it there.
00. **Q21 Cascade: our model reads bare, Claude only when unsure or snow (owner 2026-11-30: "can we get very high accuracy on bare with a
   custom model and avoid doing opus / sonnet for those ... when we don't feel confident about bare or we think it's snow, we invoke
   llm"; plus "a night filter based on time and image ... if they are clear, we should still try to predict").** open, before Q20.
   Why: bare is 96% of confident labels (3,422 bare / 133 snow); calm reads are ~$2.4 of the ~$3/day readings bill (docs/costs.md).
   Evidence (engine reports 2026-11-30 i4-f1/i4-storm): student 'bare' precision 145/145 on the bake-off 300, 31/33 on the owner's 100
   (2 snow called bare); on a pass it never trained on it called 21/61 Teton storm-snow images bare at 0.7, so guardrails are required.
   (1) SHADOW first, no visible change: run the student heads in collect.yml on every camera Sonnet reads (SigLIP on CPU, model cached
   with actions/cache; heads from private HF student/), log its answer next to Sonnet's in readings rows. 7 days, then a report with
   'would skip' share and precision of student-bare vs Sonnet and vs official reports, per pass.
   Step (1) code SHIPPED 2026-11-30 07:30Z: read_cams writes readings/.read-now.jsonl; scripts/student_shadow.py 'stage' (collect job) copies
   the read images to an Actions artifact after the deploy; a 'shadow' job (collect.yml, beside 'next', continue-on-error, 10 min) embeds
   them with SigLIP-base on CPU and applies the heads pinned in config/student.json (v0-2026-11-30-i4-storm), same rule as answer_t();
   rows -> private HF shadow/<date>.jsonl {t,p,c,h,a,q,pb,pu,pf,s,k}, one commit per reading run (~30-40/day). Only pip + public SigLIP
   are cached (fork PRs can restore caches). Tested: numpy heads = sklearn predict_proba (1e-16), answers = answer_t 400/400, fake-HF
   stage+run 8 real frames, dedupe. NEXT: check the first daylight shadow job (~14:00Z+) and shadow/ rows; report after 7 days (~12-07).
   OWNER 2026-11-30 08:48Z: "that's too slow - lets train a model on current dataset ... and get a model out there very soon";
   "May be we can completely skip night images? ... a simple model tells it's a night pic based on time, image ... and we skip those".
   So: NO 7-day wait. The go/no-go comes from the backtest in engine report student-v0-2026-11-30-i4-cascade.md (cascade table:
   snow shown bare by P(bare) gate on unseen/seen passes, owner's 100, bake-off 300, Teton storm). Shadow rows keep accruing as a check.
   (2) BUILD NOW (next operator run): the cascade in read_cams.read(), off by default (config/student.json "cascade": false; gate,
   spot-check share and pass allow-list there). Student runs in the collect job before reading (torch CPU + SigLIP from the existing
   cache; skip the student and read with Sonnet as today if it fails or takes > 4 min). Student answers bare alone (row m="student-v0",
   no API call) only when ALL hold: P(bare) >= gate, P(usable) >= 0.5, pass in the allow-list, pass not in storm mode, no snow seen on the
   pass in the last 6 h, official report not snow/ice; 10% of those still go to Sonnet as a spot check. Site: student rows show like
   Sonnet rows ("our reading"). Turn on with the gate the report picks (snow shown bare <= 0.5% on seen passes and 0 on the owner's
   sets); state the cost projection (D20) in the run note.
   (3) NIGHT: skip night entirely, as the owner says: keep the sun rule (no reads below -6 deg) and also skip daytime/twilight images
   the student's usable head calls not usable (P(usable) < 0.5: dark, fogged lens, frozen frame) before any API call. No night reads.
   Cost target (estimate): readings ~$30-45/month at today's cadence, so the $40 cap holds with no batch work; state the projection
   per D20 before switching.
   Step (2)+(3) SHIPPED 2026-11-30 ~09:55Z (57aa99f), cascade ON per D21: read_cams.cascade_split() + student_shadow.student_answers();
   guardrails as above plus confidence P(bare)xP(usable) >= 0.7 (else the page would say can't tell) and P(falling) < 0.5; allow-list =
   passes with >= 3 confident snow labels in labels/train up to the heads' date (engine rule); no official row in the last hour = no
   student answer; unusable -> can't-tell row, no API call, except in storm mode / snow in 6 h. Sonnet rows carry pb/pu/g (guardrail)
   and x=spot. costs.py has a 'student alone' column; drift.py pairs Sonnet rows only. Synthetic tests: every guardrail, budget stop,
   torch-missing fallback, allow-list counting. NEXT: check the first daylight collect run (~14:30Z+): read step log lines
   "cascade: allow-list N passes" and "student answered X alone; to Sonnet: {...}", time added to the job, shadow rows still landing.
   Then daily: spot-check rows where Sonnet says snow (s partly/covered/ice, k >= 0.7) among x=spot -> D21 rollback rule (> 1%).
   2026-11-30 14:20Z check: the cascade had NEVER run: student_shadow.py imported numpy at the top, so 'need' and 'stage' crashed
   on the runner's bare Python (14:18Z run: "student unavailable", 24/24 to Sonnet; shadow never staged). Fixed 742e753 (lazy
   numpy). First daylight run after the fix (46440006685, 14:34Z): need -> torch install 29 s, allow-list 8 passes, student read 33
   images in 19 s, answered 8 alone; to Sonnet: p(bare) 14, not in allow-list 9, student unusable 8, confidence 1, spot 1; shadow
   job embedded 25 and wrote 25 rows. Job ~3.5 min. Watch: allow-list only 8 passes, so savings stay small until more snow labels.
   DAILY CHECK AUTOMATED 2026-11-30 18:50Z (386bda8, 219bd2a): docs/bakeoff/drift-<month>.md "Cascade check" (daily drift 03:20Z) = spot
   rows (kind bare) where Sonnet says snow k>=0.7 (D21 limit 1%, flagged), shadow student-bare vs Sonnet, and the guardrail tally (row g).
   First read (11-30, to 18:45Z): student answered 0 images bare alone (24 unusable only), so no bare spot checks yet and ~no savings.
   Shadow: 102 confident student-bare calls on Sonnet-read images, Sonnet snow on 0/102; the allow-list held back 101 of them (falling 1).
   Calm day only: 0/102 does not show it is safe in snow (Teton: no own labels -> 52/61 snow called bare). NEXT: after installment 5 +
   retrain (12-01) re-count the allow-list; read the cascade check daily; if the allow-list stays the block after 3 days of shadow
   data incl. a snow day, propose a narrower allow rule to the owner (yes/no) with the D20 projection.
   2026-12-01 01:10Z: installment 5 landed; retrain i5-cascade (engine reports/student-v0-2026-12-01-i5-cascade.md; 184 confident snow,
   was 133) picked lanes weight none t=0.30 by snow F1, which raises P(bare): at gate 0.95 snow shown bare unseen 27/184, seen 5/184,
   owner's 100 2/32, bake-off 0/146, Teton 0 (i4-cascade: 4/122, 3/122, 1/27, 0/132, 0). NOT pinned. i5-bal (same labels, lanes_cw
   balanced, snow_t 0.75 = i4's head) pushed 01:07Z (engine f53aa13). NEXT: if its cascade table is no worse than i4's, re-pin
   config/student.json heads to student/v0-2026-12-01-i5-bal.json (allow-list then counts the 12-01 labels) and check the next collect
   log's allow-list count. Lesson: the cascade needs a bare-precision head, not the snow-F1 pick.
   2026-12-01 02:35Z RE-PINNED i5-bal at bare_gate 0.99 (engine report student-v0-2026-12-01-i5-bal.md): at 0.95 it was worse than i4 (unseen 15/184,
   owner's 100 2/31), so the gate went up: seen passes skips 80%, snow shown bare 2/184 (i4 @0.95: 81%, 3/122); owner's 100 26 bare, 1 snow (i4 27, 1);
   bake-off 128, 0; Teton 0; unseen 7/184 vs 4/122 (allow-list guards it). NEXT: first daylight collect (~14:30Z+): read step log
   'cascade: allow-list N passes' (was 8) and 'student answered X alone'; if heads fail to load the read falls back to Sonnet (check for 'student unavailable').
00b. **Q6 student v0 now, not at 5,000 labels (owner 2026-11-28: "do this sooner").** Train a first student on the labels we
   have (k>=0.7 or Opus-agreed), test on the owner's 100, report; retrain as installments land. See Q6 below for the plan.
   Retrain i3 2026-11-29 20:33Z (engine 9336f48 -> run 46305757932, reports/student-v0-2026-11-29-i3.md; request 'tag' keeps
   same-day reports): 3,513 labels (confident snow 87, was 68). Owner's 100 day+twilight at gate 0.9: 89% answering 73% (was 90%
   answering 67%); unseen-pass lanes vs teacher 96.9% (was 95.8%), twilight 94.5% (89.1%). More bare labels barely move it:
   snow examples are the bottleneck. Next: installment 4 should favour snow (storm-mode / NWS-snow images) if bakeoff.py can
   select them; retrain after each installment with a new tag. Selection SHIPPED 2026-11-29 21:40Z (32d2d19): label request
   "favour_snow" (0..1) takes that share first from hinted frames; count run: 823 of 3,523 pool frames hinted (official snow 715,
   reading 96, storm 12; Tollgate, Fourth of July, Raynolds, Teton lead). Installment 4: favour_snow 0.5; its report splits snow % by hint. Retrain i4 2026-11-30 ~01:00Z (engine be6b982, reports/student-v0-2026-11-30-i4.md): 4,513 labels, confident snow 133 (was 87); owner's 100 day+twilight at gate 0.9: 88% answering 70% (i3 89%/73%), errors mostly 'says snow, truth bare' (4 of 6 at 0.9; 17 of 19 at 0.5); unseen-pass lanes 96.3% (96.9%), twilight 93.3% (94.5%). Snow-favoured labels did not move the owner test: next lever is false-snow (fix or relabel), not more snow labels. False-snow study 2026-11-30 01:55Z (engine 13a182d, reports/student-v0-2026-11-30-i4-ablate.md, report only): the class-balanced weighting (bare:snow ~26:1) causes most of it. Owner's 100 day+twilight at gate 0.5: balanced 73% (false snow 17 / false bare 2); no weighting 89% (3/5); no weighting + snow threshold 0.10 picked on unseen passes (best snow F1) 90% answering 58/73 (3/3); snow weight 5 87% (6/3). At gate 0.9, no weighting 93% answering 62% (0/3), near Sonnet's 98%/63% but it misses snow 3 times. Was next: pick weight + threshold by unseen-pass snow F1 only (no test peeking), make it the default head, retrain after installment 5, then shadow mode. DONE 2026-11-30 02:25Z (engine 63986bf, run 46340178642, reports/student-v0-2026-11-30-i4-f1.md): the default lanes head now searches class weight (balanced/none/snow 5/10) x snow threshold by unseen-pass snow F1; picked balanced t=0.75 (F1 0.60; none 0.56). Owner's 100 day+twilight (20 snow, 53 bare) at gate 0.9: snow precision 16/20, recall 16/20; bare precision 29/31, recall 29/53 (20 bare go to can't tell). Bake-off 300 at 0.9: snow 16/22 prec, 16/22 rec; bare 137/137, 137/174. Next: retrain after installment 5 (tag i5), then shadow mode on the 5 reading passes; the bare-recall loss is the usable head (14 bare can't-tell at gate 0.5). STORM TEST 2026-11-30 06:35Z (engine 2c9535e, run 46365600387, reports/student-v0-2026-11-30-i4-storm.md): owner's Teton set held out, day+twilight 61 snow. Saved heads (20 Teton snow labels, some same-storm frames): snow recall 54/61 at gate 0.5, 51/61 at 0.7, 28/61 at 0.9, zero bare calls at any gate (Sonnet live gate 10/61). Heads refit WITHOUT any Teton Pass labels: 9/61, and says bare on 52/61 with no gate, 21/61 at 0.7. So the storm skill comes from same-pass labels; on a pass it has no snow labels it calls a snowy road bare. Shadow/switch rule: never let the student answer bare on a pass without its own confident snow labels; the leave-one-pass-out 'unseen camera' numbers hide this (snow is rare and storm-specific).
   Code shipped 2026-11-28 17:25Z in cam-conditions-engine (6ed3432: train/student_v0.py, .github/workflows/student.yml,
   trigger = push requests/student.json; report -> engine reports/student-v0-<date>.md; CPU, no API spend). BLOCKED: engine
   Actions has no HF_TOKEN secret (OWNER D12). When it exists: bump "requested" in requests/student.json, push, read the report.
00f. **Q20 More US pages (owner 2026-11-30: "if there are some more opportunities in US, we should tap those").** open.
   CORRIDOR DEMAND 2026-12-07 (D18 batch, $0.02, family-tripwise docs/research/dataforseo-conditionsnow-corridors-2026-12-07.json):
   'montana road conditions' 27,100/mo (peak 90,500) is the biggest target we already half-cover: make /states/montana/ a full
   statewide MDT page like North Dakota's (all MDT segments + worst-first, cameras), then road pages in this order: I-5 California
   590 (peak 2,900), Highway 89 California 390 (4,400), US 95 Idaho 210+110 (3,600), Highway 58 Oregon 170 (1,900), I-15 Idaho 140
   (6,600), I-82 90 (3,600). Small: US 2 MT/ND, US 52/83 ND, I-94 MT, US 12 (under 100).
   MONTANA STATEWIDE SHIPPED 2026-12-07 18:42Z (a6a48c2, live run 47892860017): /states/montana/ title 'Montana Road Conditions
   Statewide: Passes, I-90 & Webcams', H1 'Montana road and pass conditions'; new section = every 511MT section (1,019; interstate
   A/D records counted once) tallied (live: 65 snow/ice/slush, 15 wet, 374 dry, 5 closed for the season, 560 no report) + non-dry
   sections worst first (10 + details). Names from config/mdt_sections.json (1,101 ids from road_condition_segments.geojson, read
   18:18Z); MDT ids carry no signed route, so only I-15/I-90/I-94 get a route label, others MDT's own description. QA: py_compile,
   local collect 215/216 + build 84 pages, Playwright 320/390/1280 0 overflow/0 console (local 5 pages, live hub). $0 API.
   I-5 CALIFORNIA SHIPPED 2026-12-07 ~20:25Z (77af2d6): /roads/i-5-california/ (caltrans-cc; 28 in-service checkpoints: Grapevine D7 5 (box drops
   "Lake Hughes Road", listed under I-5 but located ~65 mi east) + Redding to Oregon D2 23; cc_routes specs may carry their own district;
   "fill_mp" orders rows whose milepost is "Not Reported" by county postmile + median county offset (Sims Rd, Anderson Grade, Bailey Hill,
   Hilt; Black Butte uses its postmile 743.57 as given); 9 Caltrans cameras Templin Hwy to North Hilt (Kern D6 Grapevine UC/escape ramp grey,
   skipped); NWS at Black Butte Summit, 3DEP 3,911 ft. QA: py_compile, local collect 223/225 + build 85, Playwright 320/390/1280 0 overflow/
   0 console. $0 API (road page).
   HIGHWAY 89 CALIFORNIA SHIPPED 2026-12-07 ~22:30Z (03e0326): /roads/highway-89-california/ (short 'Highway 89 California'; US 89 in UT/AZ
   share the name): 50 in-service Caltrans SR-89 checkpoints from 4 districts in 3 stretches south to north (Monitor Pass D9+D10 7: specs
   may list districts; Luther Pass to Sierraville D3 26; Graeagle to Lassen and McCloud D2 17, fill_mp places Deadhorse Summit). Monitor
   Pass D10 'ROAD CLOSED' / 'Closed to traffic' since 2026-11-13 (seasonal): tallies as 'closed' now (was 'no report' on every cc page) and
   the verdict says 'Closed at Monitor Pass' when 1-2 checkpoints are closed and others are not. 8 Caltrans cameras (US 50 at SR 89 SLT,
   Granlibakken, Rampart, Alpine Meadows, Olympic Valley, West River Truckee, SR 36/SR 89 Chester, SR 299/SR 89 Burney; none on Monitor or
   Luther Pass; hwy89athwy28 and snowman stay on their pages); NWS at Emerald Bay, 3DEP 6,607 ft. QA: py_compile, local collect 233/233 +
   build 86, Playwright 320/390/1280 0 overflow/0 console. $0 API.
   US 95 IDAHO SHIPPED 2026-12-08 ~00:45Z (e3cb02f): /roads/us-95-idaho/ (idaho-511, order south-north): every Idaho 511 winter-road segment on
   US 95, 27 segments MP 0 Oregon line to MP 538 Canada line with no gaps (discovery 47236c3 -> 03dc970 now lists Idaho segments + cameras on
   US 95 and I-15). 10 ITD RWIS cameras, one view each, Ion Summit MP 3.5 to Five Mile Hill MP 526, titled by ITD's overlay milepost and the
   Idaho 511 segment they sit in; Midvale/Lewiston Hill cams stay on their pass pages, White Bird Hill RWIS offline ('Site Relocation'), Moscow
   and Coeur d'Alene city-street ITDNET cams, ODOT Jordan Valley and a Nevada cam skipped. tz Pacific (most of the route). At discovery 00:28Z:
   13 Wet (White Bird to Sandpoint), 14 Dry; specials 'Animals on Roadway', 'Rock Fall' (shown, not escalated), 'Reduced Visibility'. $0 API.
   HIGHWAY 58 OREGON SHIPPED 2026-12-08 ~02:30Z (b848ce5): /roads/highway-58-oregon/ (odot-rw; discovery 041cf2b adds OR 58): every ODOT RW report
   on OR 58 (only 2, both Willamette Pass sections MP 48.7-77.4; scope note says the valley and Oakridge have none) + 5 ODOT cameras not on the
   Willamette Pass page (MP 0.86 near I-5 both views, Oakridge Crestview, Salt Creek Tunnel both views). Live 02:26 PST-run: 'Spots of ice' (Willamette
   Pass East), chains/traction tires both sections. Taken before I-15 Idaho because every Idaho camera is still 403 from runners (Q34). $0 API.
   I-82 WASHINGTON SHIPPED 2026-12-08 ~04:30Z (03adea6): /roads/i-82-washington/ (wsdot-alerts like I-90): Manastash Ridge pass report + WSDOT alerts on
   I-82 (WSDOT posts 'Road Report' rows only in the Spokane region: 13 statewide at 04:17Z, none on I-82) + 10 WSDOT cameras Selah Creek MP 22.4 to
   Plymouth MP 130.5 (Toppenish distant view and Yakima city interchanges skipped; Manastash summit cam stays on its pass page). New: "route_mp" (WSDOT
   camera mileposts + positions) orders WSDOT rows along a bending route (lon alone misorders Yakima); "order_words" overrides the order wording;
   the wsdot-alerts description names the corridor's own pass (was hard-coded Snoqualmie). Short Oregon stretch (Umatilla to I-84) not included. $0 API.
   NEXT under Q20: I-15 Idaho once Q34 clears (140, peak 6,600; 9 Idaho 511 segments MP 0-196 + 17 cameras already in docs/discovery/feeds.txt; Malad Summit and
   Monida Pass have pass pages). After that the D18 list is down to small routes (US 2 MT/ND, US 52/83 ND, I-94 MT, US 12, all under 100/mo): a new
   keyword batch (D18) before more road pages.
   Also: route labels for US/MT highways (needs a published MDT corridor->signed-route source; do not guess).
   (a) No new approval needed (D3/D7a/D13 feeds): interstate corridor pages like /roads/i-80-iowa/ in states we cover, e.g. I-84 Oregon/Idaho,
   I-90 Washington (Snoqualmie to Spokane), I-90/I-15/I-94 Montana, I-15 Idaho, I-5 Oregon (Siskiyou to Portland); same rules as Q16 (official
   layer as published, credited cameras, one batch per run). Rank by demand once the keyword batch below lands.
   (b) New states need a D-row first: read each feed's terms (free reading is fine) and draft the ask for OWNER.md: Wyoming beyond Teton
   (WY 25.1K/mo; I-80 Summit/Elk Mountain, Togwotee, Sherman Hill), North Dakota (74.6K, feed not measured), Minnesota (50.8K, API blocked
   to us), Wisconsin (20K), Utah canyons (Little/Big Cottonwood, Parleys), Nevada (Mt Rose Hwy, I-80). Colorado waits on CDOT (Q8), NE/SD on D7b.
   (c) Demand landed 2026-11-30 (D18, docs/research/expansion-demand-2026-11-30.md). Order for (a): Highway 50 (4.4K/mo, peak 74K),
   I-84 Oregon(+Idaho), Highway 88, US 26 Mt Hood, I-90 Montana, I-5 Oregon, I-90 Washington, I-80 California. Order for (b) yes/no rows:
   Wyoming I-80 (8.1K, peak 74K; WYDOT pages, no API: check terms), North Dakota (74K), Minnesota (49.5K), Wisconsin (18K), Nevada,
   Arizona (Flagstaff). Utah canyons are small (110-260). Each new page adds ~$1.5/month of readings at today's settings: check
   docs/costs.md and the D20 rule before turning readings on for new pages.
   SHIPPED 2026-11-30 ~08:30Z (b36b434): /roads/highway-50/ (Caltrans D3 US 50 chain controls, 18 checkpoints Placerville to Meyers; 6 cameras
   Placerville to Meyers not on Echo Summit/Lake Tahoe; NWS at Twin Bridges, 3DEP 6,113 ft) and /roads/highway-88/ (Caltrans D10 SR 88, 33
   checkpoints Jackson to Paynesville; only mountain camera is Pine Grove, none at Kirkwood/Carson Pass, said on the page; NWS at Kirkwood,
   3DEP 7,729 ft). Road pages get no camera readings, so no API cost (D20). Fixed route words for one-route pages. SHIPPED 2026-11-30 ~10:45Z (8cd03db): /roads/i-84-oregon/ (source odot-rw: every ODOT TripCheck
   RW report on I-84, 20 rows Troutdale to Ontario, EB/WB rows kept, wording as published, expiry flagged; 6 ODOT cameras Multnomah Falls to
   Farewell Bend, not the Deadman Pass ones; Arlington skipped as a City of Arlington camera; no forecast on a 360-mile road; links Deadman
   Pass). docs/discovery/feeds.txt "CORRIDOR" sections list every ODOT report and camera on I-84 and US 26 and Idaho I-84 segments (16) and
   cameras (70). SHIPPED 2026-11-30 ~11:30Z (ea073d2): /roads/highway-26-oregon/ (whole US 26, every ODOT RW report, 9 rows Sunset Summit
   to Brogan Hill, ordered west to east (corridor "order": "west-east"; ODOT mileposts restart per state highway); 8 ODOT cameras Timber Jct to
   Eldorado Summit; Brogan Hill skipped ('image unavailable' since 11-24), ZigZag skipped (Clackamas County camera); links Government Camp,
   Ochoco Pass; demand 'highway 26 oregon' 720/mo, peak 8,100). SHIPPED 2026-11-30 ~12:40Z (f580300): /roads/i-5-oregon/ (every ODOT RW report on
   I-5, 8 rows Siskiyou Summit to the north Douglas County line, NB before SB, corridor "order": "south-north"; ODOT posts none north of MP 168,
   said on the page; 8 ODOT cameras Siskiyou MP 10 to I-205 Tualatin, none already on the 4 I-5 pass pages; demand 390/mo, peak 12,100).
   SHIPPED 2026-11-30 ~13:50Z (47d101e): /roads/i-84-idaho/ (source idaho-511: every Idaho 511 winter-road segment on I-84, 16 Oregon line to
   Utah line in milepost order, wording as published, segments older than 12 h counted in the verdict; 8 ITD RWIS cameras MP 3 Fruitland to MP 228
   Yale Rd, none from the Sweetzer page; ACHD/ODOT cameras on the Idaho map skipped; build_report_corridor() now serves ODOT and Idaho).
   SHIPPED 2026-11-30 ~15:40Z (c76dc2d): /roads/i-90-washington/ (source wsdot-alerts: WSDOT Snoqualmie Pass report + every WSDOT "Road Report"
   on I-90 from the keyless public ArcGIS layer TravelInfoRoadAlerts (~55 rows statewide, ~30 KB per run; now 4 I-90 reports, all Ritzville to the
   Idaho line), west to east, wording as published; WSDOT incidents/construction/closures listed below the reports, RoadClosedFlag alerts also
   at the top of the verdict, rest-area notices left out; 10 WSDOT cameras North Bend MP 33 to Spokane MP 281, none from the Snoqualmie page).
   SHIPPED 2026-11-30 ~16:35Z (f8320ad): /roads/i-80-california/ (Caltrans D3 I-80 chain controls, 36 checkpoints Applegate to Mogul,
   NWS + 3DEP at Kingvale 6,070 ft; 7 Caltrans cameras Applegate to Floriston, none from the Donner page; Whitmore Grade skipped
   'Temporarily Unavailable', Truckee Scales EB skipped (scale yard)). Caltrans truck screening (status TS, which lost silently to the
   car row before) now shows on every chain-control page: a "Trucks" line in the verdict + Caltrans's wording (live 11-30: Applegate EB,
   Mogul WB; so also on /roads/lake-tahoe/).
   (a) is done except I-90 Montana (blocked: MDT segment names/geometry URL unknown; road_condition_segments.geojson path 403s).
   I-90 MONTANA SHIPPED 2026-12-07 ~12:30Z (6444ec1): geometry is at mt.cdn.iteris-atis.com/geojson/icons/metadata/road_condition_segments.geojson
   (511MT map-bootstrap.js; 1,101 sections, 4.9 MB, read once, names kept in config "mdt_sections"). /roads/i-90-montana/: 41 MDT sections Lookout
   Pass to the Wyoming line, both direction records (C000090A/D) combined per row in 511MT legend wording, no mileposts (MDT linear distance runs
   up to ~2 mi under signed mileposts); 10 MDT RWIS cameras Taft to Aberdeen Hill (night views, complete JPEGs), unmodified, credited MDT. First
   build: worst "Icy patches" (3 sections Bozeman Pass to Springdale), 22 wet, 16 dry. Road page: no readings, no API cost. Q20a now complete;
   left under Q20: US 2 / US 52 / I-15 / I-94 Montana demand (keyword batch, D18), D25/D27/D28 replies.
   Next: (b) under D23: Wyoming I-80 first (read WYDOT's camera/road-report terms and feed; build if terms allow public reuse, else
   draft the request in OWNER.md).
   (b) Wyoming read 2026-11-30 17:20Z: terms unclear (no reuse terms, "Copyright State of Wyoming", no public feed; machine feed only
   to navigation companies via SDX/Trihydro) -> request drafted as OWNER D25 (Claude in chat sends after a yes); config/SOURCES.md WY row.
   North Dakota partly read: travel.dot.nd.gov is a JS app ("ND Roads"; /cameras 302s to wa-dot-travel-prd.azurewebsites.net, not
   followed); dot.nd.gov/travel has no reuse terms (footer "Copyright | North Dakota Department of Transportation"); an AmeriGEOSS
   catalog entry lists the travel map as CC-BY but is third-party metadata, not NDDOT terms. NDDOT's policies-and-disclaimer page
   could not be fetched this run (fetch refused). Next run: ND feed (the app's JSON behind travel.dot.nd.gov) + terms, then the D-row.
   SHIPPED 2026-11-30 ~19:35Z (371a5b4) North Dakota under D23: NDDOT's Web Map Services page publishes GeoJSON feeds
   (travelfiles.dot.nd.gov/geojson_nc/ roads, alerts, cameras, closed, ...) with reuse terms: ETL use, not consumed directly by a
   public app, >= 5 min between pulls, NDDOT name not in our title, "provided as-is and without liability from the NDDOT" in the
   description. /roads/i-94-north-dakota/ (33 segments MT line to MN line, 9 cameras), /roads/i-29-north-dakota/ (20 segments SD line
   to Pembina, 7 cameras), /states/north-dakota/ hub + home group. The app's dated files need an Azure table token (classifier refused
   that request; not used). Next (b): Minnesota (API blocked to us: re-check 511mn terms/feeds), Wisconsin, Nevada, Arizona.
   (b) MN/WI/NV read 2026-11-30 20:20-20:45Z: none publishes reuse terms (MN unclear; WI agreement needs WisDOT written consent;
   NV no terms, key needs an account) -> OWNER D27 (asks drafted, recommend MN yes, WI yes, NV not now); SOURCES.md rows. Next (b): Arizona
   (az511 IBI, likely the same: read its developer agreement), then wait on D25/D27.
   (b) Arizona read 2026-11-30 21:25Z: no reuse terms (az511 doc: API for "mobile traffic apps", key needs an account; ADOT disclaimer:
   "Permission to reproduce may be required") -> OWNER D28 (recommend not now); SOURCES.md AZ row. All six Q20b states read: only ND
   allowed reuse; the rest wait on D25/D27/D28. Next under Q20: ND follow-ups (mirror resize, US 2/US 52 demand).
   ND follow-ups: US 2 / US 52 / ND hub demand check. Mirror resize SHIPPED 2026-11-30 ~22:25Z (8a752b6): mirror() max width per source
   (MIRROR_MAX_W nd-rcrs 960, q80; 22:18Z sample I-94 2,517 -> 892 KB, I-29 2,146 -> 746 KB; HF raw full size). Iowa stills reach 1920x1080
   too (~164 KB mean) but D13 consent does not address resizing; MDT says unmodified: both left as-is.
   ND hub statewide SHIPPED 2026-11-30 ~23:40Z (57d2d02): /states/north-dakota/ ("north dakota road conditions" 74K/mo) now tallies all
   NDDOT segments statewide (749 on 82 routes), lists every segment not in seasonal conditions worst first (wording as published, top 10 +
   collapsible) and every current NDDOT alert statewide; title/description say statewide. collect.py keeps corridor routes in full plus only
   non-calm other segments + "cn_statewide" counts (calm day 91 KB, was 88 KB; all-snow worst case ~290 KB). Left: US 2 / US 52 demand
   (needs a keyword batch, D18); watch the first ND storm for wording/levels (No Travel Advised is level snowice, sorted first).
00. **Q16 leftovers.** The sprint is done (59 passes live 2026-11-30). Remaining passes where a source exists, one batch per run;
   full sprint notes (sources tried, skipped passes and why) in ops/queue-done-2026-11.md under Q16.
0. **Q6a Cheaper labels, then the labeling job (D8).** Installment 8 FAILED 2026-12-04 00:27Z (run 47235022535, f3e05ae): batch submit HTTP 400 'credit balance is too low' ($0 spent; ledger still $20.40); blocked on OWNER D30 top-up, then re-push the same request (bump 'requested'). Installment 7 done 2026-12-03 00:31Z (docs/bakeoff/2026-12-03-label.md, run 47002100859): 1,000 labels (572 snow-hinted), $2.55, Opus audit 92%, bare 809 / snow 167 / unknown 24 (storm-window hints only 3/79 snow); ledger $20.40 of $40, 7,513 labelled; pool was 12,762; installment 8 due 2026-12-04 (same settings). Installment 6 done 2026-12-02 00:34Z (docs/bakeoff/2026-12-02-label.md, run 46777515216): 1,000 labels (550 snow-hinted), $2.61, Opus audit 94%, bare 720 / snow 257 / unknown 23; ledger $17.85 of $40, 6,513 labelled; pool was 10,182; installment 7 due 2026-12-03 (same settings). Installment 5 done 2026-12-01 00:30Z (docs/bakeoff/2026-12-01-label.md): 1,000 labels (578 snow-hinted), $2.66, Opus audit 86%, bare 716 / snow 258 / unknown 26; ledger $15.24 of $40, 5,513 labelled; pool was 7,535; installment 6 due 2026-12-02 (same settings). Test done 2026-11-28 (docs/bakeoff/decision.md "Q6a update"): prompt SWIPE (owner 2026-12-22): the owner labels in a private swipe app (Claude artifact 'Road swipe', db collection labels/<id> = {label}); batch review/swipe-2026-12-22 = 200 daylight images from all 59 passes over 21 days (115 student-unsure, 108 called snow; scripts/swipe_batch.py, workflow swipe.yml). Labels bare|snow|partly|cant_tell never enter this public repo: Claude in chat copies them to the private engine repo labels/human/<set>.jsonl, then the student is retrained/tested with them (partly->snow for the lanes head, cant_tell->unusable). Next batch only after this one is labelled.
   pass-v2 via Message Batches, Sonnet $1.89 per 1,000 (was $5.98); vs Opus v2 95% day / 93% twilight; 512 px saves nothing;
   no Haiku cascade (missed snow 2/31 vs 1/31). D2 closed at $8.97 of $10. Installment 1 done 03:04Z: 1,513 day+twilight
   labels, $3.55, Opus audit 95% (143/151); D8 ledger docs/bakeoff/label-ledger.json $3.55 of $40. Installment 2 done 22:34Z (docs/bakeoff/2026-11-28-label-2217Z.md): 1,000 labels, $2.61, Opus audit 90% (90/100), bare 785 / snow 177 / unknown 38; ledger $6.76 of $40, 2,513 images labelled. Left: one installment per
   day (push ops/bakeoff-request.json mode "label", same settings, bump "requested") until ~5,000 images; next when the
   unlabeled day+twilight pool is ≥1,000 (~1,500/day collected). Installment 3 done 2026-11-29 19:36Z (docs/bakeoff/2026-11-29-label.md, run 46300121936): 1,000 labels, $2.58, Opus audit 92% (92/100), bare 839 / snow 127 / unknown 34; ledger $9.33 of $40, 3,513 labelled; pool left ~2,739, so installment 4 is due 2026-11-30 (same settings). Installment 4 done 2026-11-30 00:37Z (docs/bakeoff/2026-11-30-label.md, favour_snow 0.5): 1,000 labels (572 hinted), $2.61, Opus audit 93%, bare 733 / snow 243 / unknown 24 (hinted official 32% snow, reading 68%, unhinted 6%); ledger $11.94 of $40, 4,513 labelled; pool was 4,754, so installment 5 is due 2026-12-01 (same settings). Label job now defaults to prompt pass-v4 (35eb012; "prompt": "v2" for the old one). Non-JPEG fix done 2026-11-28 04:25Z: the bad file was
   raw/2026-11-28/0002/blewett-pass/0.jpg; collect.py now saves only complete JPEGs (SOI + EOI), else `problem` in manifest.

2b. **Q11 SEO pass on pass pages (owner asked, 2026-11-28).** Part 1 shipped 2026-11-28 (66007ac): (1) title "<Pass> Road
   Conditions, Webcams & Chain Status", H2 "<Pass> webcams", camera alt "<Pass> webcam: …"; (2) h1 "<Pass> road conditions"
   above the sign; (3) "Is <Pass> open right now?", "Do I need chains?", "<Pass> weather"; (4) WebPage+BreadcrumbList
   (Home › Pass)+Place geo JSON-LD, og/twitter tags with the first camera's stable URL. Part 2 shipped 2026-11-28 (ba7f7f7):
   (5) hubs /states/{washington,oregon,california,idaho}/ (states with ≥2 passes; WY's 1 pass keeps a 2-level crumb), home
   state headings link to them, pass crumbs All passes › State › Pass, "Other passes on <route>" + "Nearby passes" (≤3, ≤300 km)
   with live official status; ODOT disclaimer added wherever ODOT status appears (home board still shows ODOT rows without it:
   check). Part 3 shipped 2026-11-28 (aff9b81, a0a2d5b): ODOT disclaimer on the home board; "<State> chain and traction tire
   rules" on WA/OR/CA/ID pass pages from config/chain-rules.json (official pages only, read 2026-11-28; WY none yet).
   ?t= decided: keep it on visible images (Pages max-age=600 would show an image up to 10 min older than its time label);
   og:image and JSON-LD already use the stable URL. WY rules shipped 2026-11-28 14:25Z (75c8e3f, WYDOT chain law page: Level 1/2, fines). Ski-area links SHIPPED 2026-11-29 ~22:30Z (35e0139):
   "<Pass> snow report" h2 after the facts on 11 passes (config/ski-areas.json: resort's own snow/lift page, URL seen in a
   search of the resort's domain; we never report ski conditions). More SHIPPED 2026-11-29 ~23:30Z (4b6b39f): Mt Hood Meadows (Bennett),
   Timberline (Government Camp), Sierra-at-Tahoe (Echo), Sugar Bowl (Donner), Mt Ashland (Siskiyou); 14 passes now. Not linked:
   Spout Springs (Tollgate; searches show only third-party snow sites, no resort page). Left: typical closure causes and
   nearest towns only with a source per pass. Original notes: gaps found on /passes/snoqualmie-pass/: (1) the word
   "webcam" is nowhere, though "<pass> webcam" is the biggest search (~98K/mo across 12 passes): title "<Pass> Road
   Conditions, Webcams & Chain Status", H2 "<Pass> webcams"; (2) H1 is the bare name: make it "<Pass> road conditions"
   (the sign stays as the visual); (3) question headings that match searches: "Is <Pass> open right now?", "Do I need
   chains?", "<Pass> weather" (short); (4) JSON-LD: WebPage with dateModified, BreadcrumbList, Place with geo; og:title,
   og:description, og:image (latest summit camera); (5) internal links: breadcrumb Home › <State> › <Pass>, "Nearby passes"
   and "Same highway" blocks, and state hub pages /states/<state>/ (WA, OR, CA, ID first) targeting "<state> mountain
   passes"/"<state> pass conditions"; (6) a sourced evergreen block per pass: state chain/traction rules (link the DOT
   page), typical closure causes, nearest towns; link out to ski areas for ski-intent searches. No FAQ schema (no rich
   results for this site type). Keep stable image URLs per camera for Google Images; cache-bust with headers, not ?t=.
3a. **Q12 Image archive policy (owner asked, 2026-11-28).** NOTE 2026-12-16: ~96 runs a day instead of ~71 (checks back to every 15 min) = ~1.8 GB and
   ~33K files a day (was 1.35 GB, 24.6K): with the D16 policy 80 GB comes about 2027-02-09 (was mid-March) and 100 GB about 2027-03-10 (was late April); loose files can pass the recommended 100K while packing runs 2-3 days
   late. Before February: thin after 20 days, or archive every second run, or HF PRO (owner). Stored so far ~20 GB. Plan WRITTEN 2026-11-29 14:40Z: docs/plan/archive.md. Finding: file
   and commit counts, not storage, are the first wall (HF: <100K files/repo recommended, UX degrades after a few thousand
   commits; we add ~13,700 files and ~300-450 commits a day at 136 cameras, so ~100K files about 2026-12-05). Storage: ~0.81 GB/day
   of images (one 14:20Z sample, low light), 100 GB free cap in ~116 days with no thinning; ~12 months with the policy (30 days
   full, then hourly + ±1 h of status changes). Next, one step per run: Q12a one HF create_commit per collect run (raw + status +
   readings + thumbs; code only); Q12b measure a full day from HF manifests, then index/<YYYY-MM>.parquet + nightly pack of
   yesterday's raw/ into hourly tar shards (deletes loose files in the same commit); Q12c 30-day thinning, then monthly
   super_squash only after OWNER D16. Also: stop storing the unchanged Iowa feed (403 KB/run) in raw/.
   Q12a SHIPPED 2026-11-29 15:24Z (377ce60): scripts/hf_push.py makes ONE create_commit per collect run (raw/ + readings/ +
   thumbs/ + status/, same conditions as the old steps), if: always() so raw is saved even when the build fails; 2 tries, then the old
   one-commit-per-part fallback. Live: runs 46278816134 and 46280359877 each 1 commit (raw 143, status 1, ~30 s); status rows
   loaded next run (4,509 -> 4,547). Confirmed 2026-11-29 17:30Z (run 46289660486): one commit with raw 138, readings 4, thumbs 27, status 1.
   Q12b part 1 SHIPPED 2026-11-29 16:21Z (5ec5726): scripts/archive_index.py + archive.yml (daily 04:40Z, or push
   ops/archive-request.json) indexes complete days from the raw/ tree (no per-file downloads) into HF index/<YYYY-MM>.parquet
   (+ index/days.json) and writes docs/plan/archive-measure.md. First run: 11-28 = 98 runs, 5,308 frames, 267 MB images (mean
   50 KB) + 70 MB JSON; biggest JSON is Idaho (56 MB/day), not Iowa (4 MB, added late); only 1% duplicate frames; the policy
   would keep 34% of frames (hourly 25% + status-change windows). 11-29 is the first full day at ~136 cams (indexed 12-01 04:40Z).
   Feed JSON hourly SHIPPED 2026-11-29 17:19Z (bb2a714): hf_push.py saves Idaho/Iowa/ODOT/MDT feeds to raw/ once per UTC hour
   (manifest + WSDOT every run; fail-open). Live run 46289660486 (17:27Z): skipped all 5 feeds (17:10 run had them), raw 138 = 136 JPEG + 2 JSON. Check an :0x run saves them once (~18:0x). 18:0x check done (run 46292758610: raw 143 = 136 JPEG + manifest + WSDOT + 5 feeds). bakeoff inventory() from the index SHIPPED 2026-11-29 18:25Z (2c954a8): complete days from index/<YYYY-MM>.parquet, un-indexed days (today) by one tree listing each, labels/ listed alone, full listing on any error; count mode reports the unlabeled pool; live count run 19 s (16,249 images, pool 3,403). When D16(a) packing ships, the index paths must point into the shards (bakeoff downloads by path). Pack SHIPPED 2026-11-30 04:25Z (9d1c3de, engine 3acbf1a; D16a): scripts/archive_pack.py in archive.yml after the index (nightly: indexed days >=2 days old, up to 3; push ops/archive-request.json 'pack' list for chosen days) writes raw-packed/<date>/<HH>.tar + index.json {path: [shard, off, size, hash]}, checks every member against the download and HF's LFS sha256, then ONE commit adds shards and deletes loose raw/<date>/; re-reads 25 frames via the uploaded shard after. Readers: scripts/hfraw.py local()/read() (loose first, else cut from the cached shard) in bakeoff (5 sites + inventory lists raw-packed days), review_export, storm_report (raw_folders), archive_index (list_day, --rebuild keeps packed days); engine student_v0 dl() same fallback. Fake-HF harness ok. Live run 46352870900: 11-26 (51 files -> 2 shards) and 11-27 (3,872 -> 22 shards, 192 MB) packed, loose removed, re-read 25/25 each; 11-29 indexed (90 runs, 12,305 files, 807 MB). Left: cron 12-01 04:40Z packs 11-28 + 11-29 (check docs/plan/archive-pack.md); next free bakeoff count run confirms the pool still includes packed days; Q12c 30-day thinning (D16b) from ~12-27.
   Q12c SHIPPED 2026-12-22 18:22Z (ea0352e + 848701c; OWNER D16b + D40 20 days): scripts/archive_thin.py (archive.yml step after pack) keeps
   'hourly' + 'change' frames (archive_index tags), every raw path named in labels/ or a review/ set, Claude-read frames (readings + audit;
   not student), snow-hinted frames (bakeoff.snow_hints: official snow/ice, snowy reading, storm window) and all JSON; rewrites the day's
   shards (bytes checked against the old shard), ONE HF commit per day with index.json 'thinned' + index/<YYYY-MM>.parquet minus dropped rows.
   Done 11-26..12-01: 24,424 of 51,221 frames kept, 3,433 MB -> 1,833 MB in the tree, re-read 25/25 each (docs/plan/archive-thin.md).
   thin_auto on: nightly cron thins packed days > 20 days old, 2 a night. Kept share 41-66% (policy alone ~33%): labels and snow hints add.
   NEXT: quota is reclaimed only by super_squash_history (D16b monthly, irreversible; kept files stay) - first one early January after the
   nightly thinning has caught up; check the HF storage figure before and after.
4. **Q5 More passes and states by demand.** First read docs/research/state-cameras-2026-11-27.md: northern-tier states (ND, MN, IA, MT, WY, WI, SD) lead state demand with weak results, and IA/NE/SD/MT feeds are keyless; propose which new states to add, with each feed's terms, as a yes/no question in OWNER.md (D3 covers only WSDOT, Caltrans, ODOT, Idaho 511). WA Sherman, Loup Loup, Satus shipped 2026-11-27 22:30Z (Chinook, Cayuse when they reopen; Mt. Baker Hwy, Wauconda,
   Disautel have reports too). Left: Oregon (Sexton Summit, OR 35 near Bennett Pass), Idaho (Malad, Sweetzer, Galena if a camera appears),
   California (US 395 Conway Summit, Big Bear via CWWP2 D8, Mount Rose via NDOT if keyless). Use `discover.yml` and
   CWWP2 JSON; 2 cameras per pass; verify images fetch.
4b. **Q10 New states (D5): Iowa, Montana, South Dakota, Nebraska.** MONTANA UNBLOCKED (D7a) and IOWA UNBLOCKED (D13: stills only,
   credit "Iowa DOT", direct link https://511ia.org); do them before Q5. NE/SD stay blocked until a written yes (D7b). Terms read 2026-11-27
   (docs/research/state-terms-2026-11-27.md, config/SOURCES.md): IA needs written consent; NE cameras need NDOT approval; SD has no
   terms; MT grants copying for "personal or informational use", unmodified, commercial use not addressed. When D7 answers: one state
   per run, `/states/<state>/` page (official condition layer summary, key corridors with 2–4 cameras, credits) linked from home;
   MT also Bozeman, Homestake, MacDonald pass pages. Feeds: IA/NE CARS `/api/graphql`; SD/MT Iteris
   `*.cdn.iteris-atis.com/geojson/icons/metadata/icons.<layer>.geojson`. Targets: IA 40.5K, MT 27.1K, SD 6.6K, NE ~6K/mo.
7. **Q8 Colorado.** blocked (waiting for CDOT reply to the 2026-11-27 request; owner reads hello@ mail).
8. **Q9 Search Console.** open (unblocked by D34: daily read-only snapshot in ops/gsc-snapshots/, 10:17Z). READ 2026-12-07 08:20Z ALSO (D44, 2026-12-22): Google Analytics is live (G-GX6CFY3E89, property 571290093; section_time/camera_open/outbound_link events, custom dims section, page_type, link_domain, metric 'Section seconds'; family-tripwise-gsc-reader is Viewer). TODO: daily GA summary like the GSC snapshot (GA Data API runReport with GSC_SERVICE_ACCOUNT_JSON: by page path and section: visits, median engagement, section seconds, camera_open, outbound_link by link_domain; totals only to ops/ga-snapshots/). If the API answers 403 'not enabled', ask Claude in chat to enable the Google Analytics Data API in GCP project family-tripwise-seo. GA snapshot live 12-24 (first: 12-23 127 sessions, AI Assistant 32 of them). Fix: 'Page kinds' line reads page_type on page_view, which is never set (page_type only rides custom events): derive the kind from the path instead. Also (owner 12-24): 'Direct' is mostly no-referrer traffic (deep landing pages, many 1-2 s with 0 engagement, e.g. /roads/i-82-washington/ 11 sessions 0 engaged); add a line per window: sessions and Direct sessions with userEngagementDuration < 2 s ('likely automated'), and channel x engaged sessions, so the owner reads real people. Totals only; no country/device rows. DONE 2026-12-24 14:3xZ (a8e3f56 + this run's ops commit): page kinds from the path; channels with engaged sessions; per window 'Under 2 s engaged (likely automated, estimate)' per channel and Direct's landing kinds, from rows split by 9 session-level dimensions inside the runner (only totals written). First read (12-23): 74 of 172 sessions under 2 s; Direct 48 of 92 (pass 19, road 13, state cameras 10); real people ~98 sessions, 69 engaged.
   BUILT 2026-12-22 22:2xZ (acb7774 + next): tools/ga-snapshot.mjs + .github/workflows/ga-snapshot.yml (daily 10:41Z; push ops/ga-request.json to run now): yesterday + since 12-22 (<=28 d): totals, channels, page kinds, pages (sitemap paths only, the rest summed), section_time seconds by page kind/section, camera taps, outbound taps by domain; tests/ga_snapshot.test.mjs (5, no network). First run: token OK, Data API 403 'not used/disabled' in project 1000389056457 -> OWNER D47 (Claude in chat enables it). Job now warns and exits 0 until then. NEXT after D47: push ops/ga-request.json, read ops/ga-snapshots/<date>.md (custom definitions found?).
   (first snapshot, data to 12-05): 28 days 105 clicks / 9,019 impressions, CTR 1.16%, avg position 15.2; sitemap OK, 83 URLs; inspection
   73/83 indexed. Unknown to Google: /passes/{teton-pass,wauconda-pass,siskiyou-summit,sexton-summit,stage-road-pass}/; discovered, not
   indexed: /passes/deadman-pass/, /roads/i-80-california/, /roads/i-90-washington/, /states/north-dakota/; /passes/sherman-pass/ inspection
   UNKNOWN. All 10 return 200, self-canonical, no robots meta, in the sitemap and linked from the home page: no site defect. Put the 5
   unknown on to_index (D12). NEXT: glance at each daily snapshot; act only on a site defect (sitemap error, non-200, noindex).
   READ 2026-12-08 10:30Z (cron snapshot 23:48Z 12-07, data to 12-05): 74/86 indexed; the 5 'unknown' passes are now 'discovered, not
   indexed' (with deadman-pass, i-90-washington, north-dakota); i-80-california, i-5-california, highway-89-california, i-90-montana unknown.
   Sitemap OK (read 12-07 09:25Z). No site defect. gsc-snapshot cron ran 13.5 h late (scheduled 10:17Z).
   READ 2026-12-08 18:30Z (12-08 10:17Z cron never ran; pushed ops/gsc-request.json 7d2e9e6 -> 488a85a, data to 12-06): 28 d 109 clicks /
   9,716 impr, CTR 1.12%, pos 15.7; 74/89 indexed. Discovered, not indexed (7): wauconda, deadman-pass, sexton, stage-road, teton, i-90-wa, ND hub.
   Unknown (8): siskiyou, i-80-ca, i-5-ca, hwy-89-ca, hwy-58-or, us-95-id, i-82-wa, i-90-mt. All 200, in sitemap (89 locs), self-canonical, no
   noindex: no site defect. Google last read the sitemap 12-07 09:25Z (83 URLs). If the 10:17Z cron misses again, push ops/gsc-request.json.

## NOT NOW
- B2B pilots/outreach: drafts allowed under D6 once readings work; sending is owner only. Paid ads. App.
