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
   US 95 show the note, none says 'offline'; images back on Idaho pages after the 13:58Z collect. NEXT: on the webcam template (if D39 is yes) use it too.
00. **Q38 Webcam-first pass pages (owner YES 2026-12-09 16:17 IST: "lets do the webcam focused rebuild").** open, FIRST after live defects. Spec: docs/plan/webcam-pages.md (who searches, what we give that others don't, scope v1 Snoqualmie/Stevens/White/Blewett/Donner, measure). Run 1: GSC baseline for webcam/camera queries + add the missing WSDOT cameras for Snoqualmie and Stevens (verify each image and timestamp). Run 2: page template (camera grid in road order, age on each image, our reading per camera via the student model, official status line, title/H1/alt). Run 3: 3-hour summit thumbnails (check size first) + roll to the other 3 passes. Same QA and persona check as always.
   RUN 1 DONE 2026-12-09 12:18-12:50Z. Baseline (GSC 12-09 snapshot, new webcam_queries section, 11-10..12-07, queries containing
   'cam'): 7 clicks / 786 impr on 56 pages; Snoqualmie 0/56 pos 62, Stevens 0/14 pos 65, Donner 0/36 pos 65, Blewett 0/7 pos 14, White
   none. Cameras (dfe87c8): Snoqualmie 2 -> 21 (every WSDOT cam MP 45.2 Tinkham Rd to MP 70.6 Easton), Stevens 2 -> 4 (Big Windy, Coles
   Corner looking East); skipped Skykomish + Coles Corner West ('image unavailable'), Old Faithful MP 61.9 (overlay says W Stevens Pass),
   MP 55.2 (no title). New cams appended (indices stable), every cam has 'mp' for the run-2 road-order grid; read_cams [0,1] (no cost
   change). Display today: summit cams first, then the rest west to east. NEXT run 2: template per spec (road order, age per image,
   student reading per camera, status line, title/H1/alt).
   RUN 2 SHIPPED 2026-12-09 14:18-15:05Z (ae43dec): collect.py records each image's Last-Modified ('lm'; WSDOT and Caltrans both send
   it, checked 14:17Z); passes.json "webcam": {"sides": [west, east]} on Snoqualmie + Stevens turns on the template: title '<Pass> Webcams:
   Live <Route> Cameras & Road Conditions', H1 '<Pass> webcams and road conditions', one-line official status (label, time, chains,
   '#report' link), summit camera large (on the first phone screen at 320/390), camread, next 12 h, then the other cameras by milepost
   ('6.8 mi west of the summit'), each 'Image 6:15 AM PST (4 min old)' ticking in the browser, > 30 min greyed + 'Old image'; full verdict
   below the grid. Other passes unchanged. NOT YET (run 2b): student reading on the never-read cameras (today only read_cams [0,1] get
   a caption; needs the student to run on every webcam-pass camera in collect without adding rows to the Claude path, cost, drift or the
   pass summary); 'last daylight view' after dark. Run 3 as planned (3-h summit thumbnails, roll to White, Blewett, Donner).
   RUN 3a SHIPPED 2026-12-09 16:20-16:50Z (7982555): template on White (1 -> 3 WSDOT cams: Packwood MP 130.51, SR 410 Interchange
   MP 185.5), Blewett (1 -> 2: Don Senn Memorial Interchange MP 185; sides south/north) and Donner (7 -> 14 Caltrans cams, Colfax MP 134.61
   to Floriston MP 197.94, Caltrans absolute 'milepost' from cctvStatusD03.json; Whitmore Grade skipped, 'Temporarily Unavailable').
   New 'webcam.lead' (Donner summit = cam 2; indices stable). White/Blewett read_cams [0]: no new reads. NEXT run 3b: 3-h summit
   thumbnails (check size first); then 2b (student reading on unread cams) and roll to the other passes.
   RUN 3b SHIPPED 2026-12-09 18:20-19:05Z (1f6a4f0): 'Summit camera, last 3 hours' under the lead camera + camread on all 5 webcam
   pages: up to 6 frames ~30 min apart from our own HF raw/ archive (no agency requests), 240 px q75 (~10 KB each, ~300 KB per deploy;
   repo unchanged), agency image time ('lm'), repeated image times dropped, hidden with < 2 frames. First live build (run 48376002256):
   'strip: 25 summit frames for 5 of 5 webcam passes (5 runs, 3 s)'. NEXT run 2b: student reading on the unread cameras; then roll the
   template to the other passes (Lookout waits on Q34).
   RUN 2b SHIPPED 2026-12-09 20:18-20:50Z (148cc99): new collect step 'read_cams.py webcam' (after the readings, 3 min cap): the student
   reads every webcam-page camera not in read_cams each daylight run (36 cams, ~7 s), through cascade_split with spot checks off and
   student snow on (D33: these cameras' only reader); same guardrails (storm, snow 6 h, official snow/ice/chains, gates). Rows only in HF
   readings/webcam-<date>.jsonl ("w": 1): never in the pass summary, snow6/storm, drift, costs or the ledger. Cards show 'Our reading at
   <time>: ...' when < 45 min old, 'Too dark for our reading' after dark. First live run 48398996327: 35 captions, 7 bare, 28 can't tell
   (storm 16 on Snoqualmie/Stevens/White). NEXT: roll the template to the other passes (Lookout waits on Q34); 'last daylight view'.
   ROLL 1 SHIPPED 2026-12-09 22:18-22:55Z (71ce556): template on Echo Summit (2 -> 10 Caltrans D3 cams on US 50, Sly Park MP 58.88 to
   Hwy 89 MP 103.59) and Brockway Summit (1 -> 4: Truckee Bypass, Northstar, summit, Hwy 28 at Hwy 267 Kings Beach without a milepost);
   read_cams pinned (Echo [0, 1], Brockway [0]): no new Claude/student pass reads; new cams get webcam captions. NEXT roll: remaining
   WSDOT passes (Sherman, Loup Loup, Satus, Manastash, Wauconda: need mp + nearby cams), then ODOT (Government Camp, Santiam,
   Willamette first by demand), Caltrans D2/D7/D9; Lookout after Q34. Also 'last daylight view' after dark.
   ROLL 2 SHIPPED 2026-12-10 00:20-01:00Z (3f7a88f): template on 4 more WSDOT passes: Sherman (2 summit views, MP 319.5; no other
   WSDOT cam on SR 20 between Republic and Kettle Falls), Loup Loup (1 -> 2: + SR 20 MP 192.5 Winthrop Rader Rd), Satus (2 -> 3: + US 97
   MP 2.2 Maryhill; Jones Rd MP 70.15 skipped, 43 mi past Toppenish), Manastash Ridge (1 -> 3: + I-82 MP 22.4 Selah Creek, MP 31.28 US 12
   at North Yakima). Wauconda NOT rolled (one WSDOT cam; template copy assumes 2+). read_cams pinned. NEXT roll: ODOT (Government Camp,
   Santiam, Willamette first by demand), then Caltrans D2/D7/D9; Lookout after Q34; 'last daylight view' after dark.
   ROLL 3 SHIPPED 2026-12-10 02:18-02:55Z (4551024): ODOT template on Government Camp (2 -> 14: Brightwood MP 36.1 to OR 216 jct
   MP 70.99; Clackamas County's ZigZag cam skipped, not ODOT's) and Willamette (2 -> 5: + Oakridge MP 35.48, Salt Creek Tunnel both ways
   MP 55.95); mileposts from each image's ODOT overlay; default read_cams [0, 1] unchanged. 'summit': false pages say 'of Government
   Camp' / 'Government Camp camera' instead of 'the summit'. discover.py now lists US 20 + OR 22 cams (feeds.txt f2f45b4). NEXT roll:
   Santiam (US 20: Tombstone MP 63.64, Santiam Jct 74.8 EB/WB, Camp Sherman trailer 91.4?, Sisters 100; OR 22: Detroit 48.86/51.3;
   check each image), then Caltrans D2/D7/D9; Lookout after Q34; 'last daylight view' after dark.
   ROLL 4 SHIPPED 2026-12-10 04:18-04:50Z (a622d2e): ODOT template on Santiam (2 -> 7 US 20 cams: Tombstone MP 63.64, Santiam Jct
   EB/WB 74.8, summit EB/WB 80.14 retitled 'looking east/west' per ODOT overlays, Camp Sherman trailer 91.4, Sisters 100); all
   Last-Modified 04:11-04:12Z, viewed. OR 22 Detroit cams left out (other route: template measures US 20 mileposts). NEXT roll:
   Caltrans D2/D7/D9 passes; Lookout after Q34; 'last daylight view' after dark.
   ROLL 5 SHIPPED 2026-12-10 06:20-06:55Z (813b7ce): Tejon (2 -> 7 I-5 cams, Templin Hwy to Route 99; 4 from Caltrans D6;
   lead = Lebec/Frazier Park, ~1 mi north of the summit, so new 'webcam.anchor' says 'x mi south of Lebec'; D7 postmiles put on
   D6's absolute scale), Deadman (Obsidian Dome ~0.4 mi from the summit, Crestview) and Conway (summit, Bridgeport): template only,
   no other US 395 cams in their segments. read_cams pinned. FOUND: Tejon cam 1 (Smokey Bear Rd) serves Caltrans' 'Temporarily
   Unavailable' JPEG (16,936 B, valid JPEG, so collect saves and shows it; pre-existing). NEXT: detect that placeholder in
   collect.image_problem (same bytes on every Caltrans cam? check 2+ before matching); D2 Black Butte + Fredonyer (2 cams each;
   single-cam Snowman's/Hatchet wait like Wauconda); Lookout after Q34; 'last daylight view' after dark.
   ROLL 6 SHIPPED 2026-12-10 08:18-08:45Z (7b7d255): collect.image_problem 'placeholder' = Caltrans text card ('Temporarily
   Unavailable', 'Down for Construction'): 320x260 like every Caltrans photo and re-stamped every few min (bytes never repeat), so
   matched by >= 85% white + 1-20% navy text (9 cards caught; 0 hits on 85 live Caltrans photos + 198 storm frames, whiteout max 0.88
   white but no navy); Pillow installed before collect, fail-open. Live run 48505074602: saved 281/337 (54 Idaho 403 + Tejon Smokey
   Bear + Hwy 89 Burney cards). Template on Black Butte (2 -> 10 D2 I-5 cams, Dunsmuir MP 730.2 to North Weed 747.9) and Fredonyer
   (its 2 cams; Johnson Grade, SR36-SR44, Townhill, East Riverside all serve the card). read_cams pinned. getdata() is deprecated in
   Pillow 14 (2027-10): swap before then. NEXT: Lookout after Q34; 'last daylight view' after dark; single-cam passes (Wauconda,
   Snowman's, Hatchet) need copy for one camera.
   DAYLIGHT SHIPPED 2026-12-10 10:18-11:00Z (a22e0eb): after dark (sun < -6 deg) each webcam page shows 'Dark now: last daylight
   view' under the lead camera: our HF copy of the lead cam's newest image with sun >= 0 deg at its agency time (<= 18 h back; 480 px;
   no agency requests; 40 s budget, fail-open). Live run 48527323441: 18 of 19 dark webcam passes, 4 runs read, 2 s; images
   3:42-4:31 PM PST, checked daylight. Tejon none until tonight (its lead cam is new since 06:20Z).
   ROLL 7 SHIPPED 2026-12-10 12:18-12:55Z (ffd3e11): one-camera template ('one' = 1 cam in config: '<Pass> Webcam: Live <Route>
   Camera' title, singular H1/description, no 'All cameras' grid, note 'We show one <DOT> camera for this pass') on Wauconda,
   Snowmans Hill, Hatchet Mountain, Bennett, Ochoco, Tombstone; all 6 images current (Last-Modified 11:31-12:16Z), viewed. Caltrans
   D2 elevations put Snowman (4,498 ft) and Hatchet (4,366) at their summits; ODOT overlays say Ochoco Summit and Tombstone Summit;
   Wauconda ('Wauconda East', MP 289) and Bennett (OR 35 at Meadows Dr, MP 63.80) use webcam.anchor (place, not 'summit').
   read_cams default [0, 1] covers cam 0: no new reads. NEXT: Lookout after Q34; 2-cam ODOT passes (Siskiyou, Sexton, Stage Road,
   Canyon Creek, Deadman OR, Tollgate, Battle Mountain, Stinkingwater) by demand; Hatchet could add Caltrans Montgomery Creek
   (PM 58.51, ~9.7 mi west) and SR299-SR89 Burney (~11.9 mi east; check it is not the card); Montana/WY passes.
   ROLL 8 SHIPPED 2026-12-10 14:18-14:50Z (ded5c15): template on the 4 I-5 ODOT passes, sides south/north, mileposts from ODOT's
   inventory + overlays: Siskiyou 2 -> 14 (CA border MP 0.2 to Ashland N Mountain Ave 16.7; lead Summit MP 4.62, Exit 6 at 5.0 reads
   'at the summit'; cam 1 retitled 'looking south' per overlay), Sexton 2 -> 6 (+ Grants Pass Exit 58 NB/SB, Hugo NB/SB), Stage Road
   2 -> 3 and Canyon Creek 2 -> 3 (+ Barton Rd/Glendale MP 83.5 on both). All 17 new images Last-Modified 14:16-14:17Z, viewed.
   read_cams default [0, 1]: no new Claude reads. NEXT: Tollgate (most impressions of the 2-cam ODOT pages: 170, pos 11.7; needs OR 204
   mileposts), Deadman (I-84), Battle Mountain (+ Cape Horn N pid5153), Stinkingwater; Hatchet extras; Lookout after Q34.
   ROLL 9 SHIPPED 2026-12-10 16:18-16:55Z (8c3619f): template on the last 4 ODOT passes (discovery now lists OR 204 + US 395,
   fc06190): Deadman 2 -> 11 (one view per site up Cabbage Hill: Mission MP 219.61 to Meacham 239.89), Tollgate 2 -> 5 (Sand Shed
   10.66, Spout Springs WB, Elgin 39.45), Stinkingwater 2 -> 5 (Burns 135.0, Drinkwater Pass 174.53 + 184.9), Battle Mountain 2 -> 3
   (Cape Horn NB pid5153). All 17 images Last-Modified 16:17-16:18Z, viewed. FOUND: Tollgate's lead cam (pid4411) is Tollgate
   Trailfinders' camera on TripCheck (overlay 'Camera courtesy of Tollgate Trailfinders'), not ODOT's: new cam "owner" field credits it
   on the card + page note (pre-existing on the live page since launch). Span text now names places, not views ('at Cape Horn').
   All ODOT passes now webcam-first. NEXT: Hatchet extras; Montana/WY/ID passes (Idaho after Q34); Lookout after Q34.
   ROLL 10 SHIPPED 2026-12-10 18:18-19:05Z (97a1194): template on all 8 Montana MDT passes from MDT's RWIS feed (icons.rwis.geojson
   gives route + 'mrm' milepost per station): Bozeman 2 -> 6 (+ summit roadway/pullout, Bozeman MP 302.0 looking east, Livingston River
   Hill MP 333.9 looking west), Kings Hill 2 -> 5 (+ roadway, north, Monarch Canyon MP 53.5 looking south, 25 mi north), Homestake 2 -> 4,
   Flesher 2 -> 4, Raynolds 2 -> 4, MacDonald, Big Hole 2 -> 3, Rogers 2 -> 3 (+ Bowmans MP 110.4, 19.6 mi east). Rogers/Raynolds stations
   sit near, not at, the summit: webcam.anchor names the pass. 18 new images Last-Modified 18:02-18:17Z, viewed. MDT terms say 'not
   modified': new UNMODIFIED_SOURCES = no resized 3-h strip on MDT pages, daylight copy served as the original file. Span drops MDT view
   words ('Homestake Pass, roadway' -> 'at Homestake Pass'). MDT images are big (60-270 KB): ~+3 MB per collect run to HF raw/.
   NEXT: Hatchet extras; Teton (WY, Idaho 511 feed: after Q34) and Idaho passes after Q34; Lookout after Q34.
   HATCHET EXTRAS CHECKED 2026-12-10 20:20Z: Caltrans D2 cctvStatusD02.json lists Montgomery Creek (SR 299 PM 58.51, MP 172.666, ~9.7 mi
   west) and SR299-SR89 Burney (MP 194.22, ~11.9 mi east) inService, but both images are the 'Temporarily Unavailable' card (viewed;
   image_problem = placeholder; Last-Modified 20:00/19:53Z). Not added; Hatchet stays one-camera. Re-check only if the card goes away.
   Every non-Idaho pass is now webcam-first; what is left of Q38 (17 Idaho passes incl. Lookout, Teton WY) waits on Q34 (Idaho still
   403: collect 19:03-19:46Z saved 315/387). NEXT: Idaho roll after Q34, or with the existing 2 cameras per page if OWNER D39 is yes; measure webcam queries in GSC once data covers 12-16+.
   FIX 2026-12-15 18:39Z (546e4a2, live): the headline status line said 'updated 9:58 PM PST' at 10 AM with no day (Satus, 12 h old report);
   status_line now adds the date when the report's local day is before the build's ('9:58 PM PST, Dec 14'). Same-day times unchanged.
   FIX 2026-12-15 20:49Z (81659e4, live): road rows with one report said 'worst of 1 WSDOT reports' (home, WA hub, I-82), now 'the only WSDOT
   report now' (none: 'no ODOT reports now'); WSDOT's closing full stop dropped before the chain wording ('places.; Eastbound' on I-90 WA).
   FIX 2026-12-15 22:49Z (3cb28ec, live): one bad fetch of Blewett's second camera made its page say '0 more WSDOT cameras' and 'These cameras
   are offline right now' under a working summit camera. Webcam pages now name each missed camera and link the agency's newest image (5+ missed: a
   count); a missing lead camera says so in its own place and 'summit camera above' is dropped; state camera pages say 'no usable image', not
   'offline'. The old template (Idaho/Teton) and road pages keep their wording.
   FIX 2026-12-16 00:47Z (406cfa4, live): the tally on the 4 Oregon road pages put each ODOT report in one group, so chain rules on icy sections
   went uncounted (I-84 '12 of 20 carry chains', really 15; I-5 6 of 8, really 8; US 26 3 of 9, really 8; OR 58 none, really 2 of 2). Road surface and
   chain rule are now counted separately, with a note that the counts overlap; a bare road with chains required is labelled by the chain rule.
   FIX 2026-12-16 02:49Z (c59254b, live): board rows (home, state hubs) named only the worst thing in a report, so 11 snow/ice passes hid their chain
   rule (Tollgate 'Chains Required on vehicles towing or over 10,000 GVW'; Malad said only 'Chains changed 5:37 PM, was Not reported'; Siskiyou's 'was Carry
   chains' read as if it had ended). Rows now quote it ('Chains and tires: ...'), ODOT road rows count it, the intro says how many passes and where chains
   are required, and answer changes say from what to what. Nearby/other-pass lists on pass pages still show the status mark only.
   FIX 2026-12-16 04:53Z (a354872, live): the weather block on all 59 pass pages and the 8 California road pages skipped Friday and every night after tomorrow (it kept
   only daytime Saturday and Sunday), so on 33 passes the snowiest NWS period was missing: Snoqualmie showed Thu -> Sat while NWS had 9 to 13 in Friday Night, Stevens 12 to 18.
   Now all 14 NWS periods show (4 cells, then a row each) with 'Most new snow in this forecast: ...' on top (NWS's own range, not a sum).
   Same deploy (f0977f7): the I-90 WA tally counted WSDOT's 'The roads are bare and dry' apart from 'bare and dry' (1 of 5 + 3 of 5); now 4 of 5.
   FIX 2026-12-16 06:44Z (523e148, live): the 05:07Z collect hung in collect.py until the 18 min job limit and nothing deployed for 50 min (04:53-05:43Z). Cameras are fetched
   one by one (387) with a 20 s timeout each, so one silent agency server (~100 Caltrans or ODOT cameras) was enough to stop every page; which server hung is unknown (no log then).
   Now: 30 s hard limit per image; a server is left alone after 3 requests in a row without an answer (asked once more at the end) or 180 s of waiting; 480 s for all cameras; the log
   names each server's time. Normal: 4-38 s per server. Found with it: an agency outage would have 404'd its /states/<state>/cameras/ page (not built without images); it now stays with links.
   Road pages say the server did not answer instead of 'offline'. Summit strip: slots of +-10 min dropped saved runs (39 of 539 builds had a gap over an hour); now +-15 min (1 of 539).
   FIX 2026-12-16 08:50Z (16c6553, live): Hugging Face answered 429 to every request of the 07:38Z collect (07:42-07:49Z; the only one in the last 220 successful runs; cause unknown). That
   deploy (07:49-08:09Z) had no 24 h history, no 'changed' notes, no summit strips and 0 of 54 Idaho copies, and the run's images and status rows were not saved. Now scripts/keep.py leaves official status
   rows (2 days) + the newest Idaho images (3 MB, public data only: forks can read this repo's caches) in the Actions cache for the next run; history.py falls back to it and puts lost rows back
   in HF afterwards; D37b reads it first (fewer HF requests). Verified live 09:09Z: Idaho refused, 54 of 54 from the copy. The 429 path itself is only tested offline (real HF client refused, 7 fault cases).
   Still lost in an HF refusal: that run's raw images, strips, our readings (private, so never cached). Same push: after a 50+ min gap in our checks the 24 h list repeated an unchanged
   report as 'Since Tue 10:30 PM' (as if it had changed then); now one row with 'No check between 10:00 PM and 10:30 PM' (58 of 59 pass pages had such a gap; the 59 lists repeat nothing).
   FIX 2026-12-16 10:51Z (e55938b, live): the verdict on road pages listed the first 8 snowy/closed sections in road order and dropped the rest without a word (I-84 Oregon 8 of 9, I-90 Montana
   8 of 10), so in a storm a closed section after eight snowy ones was never named. Now worst first (closed, no travel advised, chains required, covered, then patches), then 'N more ...' linking to the
   full list; Caltrans areas with several routes get one line per route past 8; Iowa road pages list theirs too (had none); more than 3 closure alerts are counted. Also: California pass pages would
   have said 'Snow or ice on the road' under chain controls (Caltrans reports no road surface; the same page said 'Not reported'): now 'Chain controls R-2', truck screening is its own line and
   never colours the pass; an area with several closed checkpoints says 'Closed at 6 checkpoints', not 'Closed'; ND road pages say 'No travel advised' (were 'Snow or ice on the road').
   FIX 2026-12-16 12:54Z (815b9fb, live): ODOT's 'This image is currently unavailable' card was shown as a live camera: Ochoco's only camera (last real photo 3:44 PM 12-15) and Battle Mountain's
   Cape Horn northbound (1:46 AM 12-15). ODOT re-stamps the card about every 10 min, so the pages called it minutes old and 'too dark for our reading', and Ochoco's 'last 3 hours' was six cards.
   collect.image_problem now catches it (odot_placeholder; 2 of 2 cards, 0 false on 104 live + 14 daylight photos and 1,330 whitened copies); strips and the daylight view skip archived cards; the page says
   'ODOT says this camera's image is currently unavailable' and keeps the last daylight photo. The other 104 saved ODOT images print the same time we show. Same push: when an agency drops a report (ODOT
   does it overnight: Ochoco, Stinkingwater, Santiam this morning) the page said only 'Unknown'; it now adds the last wording we saw, the agency's update time and our last check ('"Spots of Ice", chains advised'),
   also on board rows; status colour and answers stay unknown. 'Check the cameras below' -> 'the camera images on this page' (webcam pages have them above).
   FIX 2026-12-16 15:02Z (7ab6f42, live): frost was missing from the words that set a status (classify), so /roads/i-90-washington/ said 'Bare and wet' as the worst report while WSDOT reported frost in
   places at Spokane (2 of 5 sections by 14:18Z), and a pass reporting only frost would have been a green 'Clear road' beside 'Snow on the road? In places'. One word list (SNOW_WORDS) now sets both; whole words
   ('ice' matched 'device', 'service'), frost heaves and snow chains/tires are not snow. 'Snow Chains Recommended' on a dry road is 'Chains advised'; chains required on a bare road says so, not 'Snow or ice'; road
   pages no longer headline a red 'Dry' when a special condition or chain rule sets the colour. Same push: home and hub rows gave Mountain times with no zone under 'Last check 5:49 AM PST' ('changed 6:49 AM');
   a time in another zone than the board's now names it (home: MST rows; Idaho hub runs on MST, its 4 northern passes say PST).
   FIX 2026-12-16 16:59Z (ec58bfd, live): image age is now shown on every page, not only webcam pages. The 21 road pages, the ND/IA/MT hubs and the Idaho template said 'checked 7:59 AM' under an image of any
   age, and read_cams read old images as if they were current. Found: Idaho 511 stamps each answer with the moment we ask (Last-Modified = Date) and Iowa DOT re-stamps its files, so neither header is an image time
   (its server still sent Monida's 4:42 AM MST photo at 9:26 AM); the other five agencies' header matches the clock printed on the photo. Now: 'Image 8:11 AM PST (37 min old)' where the header is real; for Idaho and Iowa
   keep.py seen compares each photo with the last runs' (Actions cache, hashes only) and says 'Same image since ...'; over 30 min = greyed, 'may not show the road now', and never read (the pass's other camera is
   read instead). D37b copies say 'Our copy from' (was 'Image from': the photo can be ~15 min older) and count their 3 h from the first run that got that photo. D39: the webcam template is safe for Idaho now
   (before this it would have shown the request time as the photo's time). Not caught: an Idaho photo stuck under 30 min, or stuck before our first copy of it.
   FIX 2026-12-16 19:03Z (7210fe7, live): Teton Pass said 'WYDOT: No current report' (verdict, 24 h list, home row, nearby lists) since launch. WYDOT did have one: its closures page (copy read by web fetch, 01:52Z
   12-16) listed WY 22 Wilson to the Idaho line with Chain Law Level 1, falling rock, no trailers. We never read WYDOT's report (no feed, no reuse terms: D25). Now NOT_CARRIED (build_site.py): the page says we don't carry it,
   links WYDOT's list and names the row to find; title no longer promises chain status; 24 h block shows camera readings only; the home tally counts it apart from 'without a report'. We do not quote WYDOT's text. Use NOT_CARRIED for
   any future pass whose report we can't read.
   FIX 2026-12-16 20:39Z (d30f354, c6bbf21, live): every page said 'every 15 minutes' but checks were 20 min apart all week (median 21, p90 25 on 12-16): each run waited 13 min after the END of the last one, and runs had grown
   to 13 min. Now the next run is timed from the last one's START (885 s, at least 60 s rest), and a run is shorter: cameras are still asked one at a time, but taking turns between servers (same 0.5 s pause per agency;
   collect.in_turn), storm check and road forecasts side by side. First run: start to live 6.5 min (was 13.5; fetch 4:37 -> 2:10, build 3:20 -> 0:44). Pages say 'about every 15 minutes'. Build logs 'build time:' per
   step; what is left is NWS (storm check ~100 s + build 32 s ask for the same alerts and grids twice: share them if runs pass 12 min again). Side effects: HF archive +35% (Q12), reads after a top-up (Q21c).
   Same push: 'Do I need chains?' on Idaho passes quotes only the chain wording; animals and rock fall have their own line (split_special). Tested on a synthetic report: Idaho had dropped Pine Creek's chain advice by then.
   FIX 2026-12-16 22:39Z (6540c9f, c931c7d; live): weather.gov timed out during the 22:04Z run, so 27 of 59 pass pages had no forecast and no alert (Government Camp, chains required, among them) and home said 'NWS alerts, snow or
   freezing rain at 10 passes' (the next full answer: 19), without a word about the gap. The 20:47Z run's storm check failed for 30 passes too. Cause: each question was asked once, storm check and build asked twice for the same, no copy kept. Now
   scripts/nws.py does all NWS requests: one fetch per run shared by both, up to 3 tries in a time limit (stops after 12 failures in a row), alerts every run, forecasts every second run, last good answers in keep/nws/ (1.6 MB; alerts
   used up to 3 h, forecasts 12 h, past periods and alerts dropped). Pages say when they show our copy and from when, or that alerts/forecast did not load with a link to NWS; home and hubs count those passes. NWS time in the build: 18 s (was 32-135).
   FIX 2026-12-17 00:38Z (8ee3948, live): alerts ignored NWS's start time, so a watch issued days ahead was the headline of 'Next 12 hours' ('NWS High Wind Watch until 4 AM Mon' at Donner's neighbours on Wednesday; it starts
   Sunday) and home counted it ('in the next 12 hours at 17 passes and 3 road areas'; no alert at any of our 16 alerted points started within 23 h). Now only alerts on now or starting within 12 h lead; the rest is a line 'Later: NWS ...
   from 4 AM Sun to 4 AM Mon' and a separate count on home and hubs ('NWS alerts that start later: 13 passes and 3 road areas'). Worst first (NWS severity), before the cut at 3; a warning with no end says so instead of giving the time its
   message expires; a date replaces the weekday from 6 days on.
   FIX 2026-12-17 02:37Z (cac596f, live): Caltrans's server gave our 01:19Z check no answer, and all 10 California passes said Caltrans had 'No current report'; from the next check they said 'Changed 5:33 PM, was No current report'
   and home counted them as changed reports (48 passes; 38 without them). A road page on several Caltrans districts (I-5, SR 89) would have said 'No chain controls now' with one district missing, and the failed row cleared the
   official-chains block for the student's bare answer. Every feed (WSDOT, ODOT, Idaho, MDT, Iowa, ND, Caltrans per district) now goes through scripts/reports.py: no answer -> our copy from keep/reports/ up to 60 min old, with its check
   time on the pass, road, hub and home pages; older -> 'Report not loaded' + the last wording seen; a missing district -> 'Report only partly loaded'. Such a check adds no status row. collect.py asks a silent feed once more; the build
   gives up on Caltrans after 2 silent districts (40 s, was 180 s). 1 of the last 60 runs had such a failure. Not yet met by a real outage (next one: grep the collect log for 'did not arrive'). The California filter on old rows in build()
   ('ca_seen') can be deleted after 12-18.
   FIX 2026-12-17 04:39Z (908e5e5, live): our plain chain answer did not say what the report said. White Pass 'Traction Tires Required, Chains required on Vehicles over 10,000' read 'chains required for some vehicles' (cars looked
   exempt); Stevens and Blewett 'Traction Tires Advised' read 'chains advised'; Snoqualmie lost 'except all wheel drive' on its first screen; 14 Oregon passes called ODOT's 'Carry Chains or Traction Tires' (a rule: 'You must have ...',
   tripcheck.com Chain-Law) 'Advised'. Now chain_answer() reads clause by clause, strictest first; Caltrans R-1/R-2/R-3 get their exceptions (CC_ANSWERS). Status rows keep the coarse 'ch' (read_cams guardrails, archive) and add 'cx'
   (exact); a pass's 24 h list and 'Chains changed' notes use the old words until all its rows have cx (~12-18 04:40Z), so nothing reads as a change. CHECK then: Stevens' 24 h list says 'Traction tires advised'; after that the WA
   label line in exact_chains() can go.
   FIX 2026-12-17 06:36Z (4a48a6a, live): road rows on home and the state hubs never said a report was old, and counted sections without a report: I-94 North Dakota was a plain green 'Seasonal conditions, worst of 33' with
   23 of the 33 last updated over 18 h ago; I-84 Idaho 'Dry, worst of 16' with 3 of the 16 unreported. Now 'Old reports: 23 of 33 ...' (bold when half are old or the headline rests on old ones only, else a plain line) and 'worst of 13 ...; 3
   more have no report'; the same line leads the road page's verdict when bold. WSDOT reports on /roads/i-90-washington/ and i-82 were never flagged (pass pages flag the same report at 12 h): now they are. MDT and Iowa give no update time.
   FIX 2026-12-17 08:36Z (0e92683, live): state camera pages (Q39) never read the status of ODOT, WSDOT and MDT road pages (only Caltrans areas set ROAD_STATUS), yet counted them as reports: the MDT camera page showed I-90 as a green
   'Clear road, worst of 3 reports' while MDT had snow on 5 of 41 sections on our own I-90 page, and the ODOT page showed I-84 as 'Carry chains' with spots of ice in 6 of 20 reports. Every road page outside Iowa now sets it; wording 'worst on our
   3 pages: I-90 roads', the note says what that status stands for ('worst of 41 MDT segments'), and a page without a report is counted apart. Same push, the P3 of 4a48a6a: nearby lists, camera pages and the home and hub intros say when a report is
   old (the 19 'clear' on home included old Idaho reports without a word).
   FIX 2026-12-17 10:37Z (8ba20d9, 83027d1, live): pages called NWS's forecast the 'Summit forecast', but NWS makes it for the average height of its own square (about 1.5 miles): 6,457 ft at Echo Summit (7,382 ft), 4,055 ft at Lookout
   (4,725 ft). 12 of 59 passes are off by 300 ft or more (6 too low, so too warm: Echo, Lookout, Manastash, Fourth of July, Bennett, Sherman; 6 too high: Willow Creek, Rogers, Willamette, Pine Creek, Tombstone, Horseshoe Bend). They now name
   the height and which way the pass differs (nws.bundle 'elev_ft', build_site.height_words); numbers stay NWS's. Not done: asking NWS for a neighbouring square nearer the pass's height (Lookout's eastern neighbour is 4,764 ft and 3 C colder).
   FIX 2026-12-17 12:35Z (eff79f3, live; first real ND snow and ice since launch): 'Worst roads first' did not use the agency's own order. NDDOT's legend puts ice above snow, but the ND hub opened with 7 snowy I-29 rows and
   /roads/i-29-north-dakota/ left two of its three 'Ice' segments (to the Canadian border) behind '2 more segments'. Now NDDOT, MDT and Iowa DOT sections sort by their legend (hot_rank 'hot', nd_rank), and tally lines on every road page go worst
   first (tally_key). MDT's slush no longer outranks icy patches (I-15 said 'worst: Slush'). ND rows said '(northbound)' or '(eastbound)' where NDDOT's report covers the whole road: now a direction shows only when the two differ (collect keeps
   BidirectionalPair). ND verdict counts ice and snow apart, each with its routes; old reports no longer say 'trust the cameras more' on a page without an image. Not done (P3): '1 of 749 were last updated'; ND verdict could
   count rain on icy segments (9 at 12:32Z). Still unseen in ND: No Travel Advised, Closed (tested on synthetic data only).
   SHIPPED 2026-12-17 (b392b0c; rest of spec item 6, 'snow amount, wind'): an NWS alert in 'Next 12 hours' showed only its name and times, so Snoqualmie had a Winter Storm Watch and no word of the 1 to 3 feet. Now NWS's own WHAT sentence stands under each
   alert, word for word, 'for the whole alert area' (nws.what, build_site.alerts_at); alerts without one (special weather statements) are unchanged; a text shared by two alerts is shown once. Home and hub rows still give name and times only.
   NEXT: read the California pages at the first real chain control (NWS has snow at Donner Sunday night 12-20); so far the wording is tested on synthetic data only.
00. **Q39 State camera pages for '<DOT> cameras' searches (Claude in chat 2026-12-12, from the owner-asked where-next research; docs/research/where-next-2026-12-09.md step 3).** open, next after Q38 while Q38's rest waits on Q34. Demand (avg/mo, 3-5x in winter): caltrans cameras 60.5K, odot cameras 40.5K, wsdot cameras 12.1K, mdt cameras ~1K; Seattle-mobile SERP: 'caltrans cameras' top = ArcGIS, Facebook, caltraffic.com (ranks 24-37 with a bare list), Caltrans GIS only #8: open. One page per approved source (Caltrans, ODOT, WSDOT; MDT after), e.g. /states/california/cameras/: every camera we already collect, grouped by road and ordered by milepost, age on each image, our reading caption (student only, $0), worst-first filter, link to each pass page, agency credit (ODOT disclaimer on Oregon). Title 'Caltrans Cameras: Live California Road & Pass Webcams'. Lazy-load images below the first screen; check page weight on a phone. New URLs -> sitemap + to_index. One state per run, California first. Same QA, design and persona checks.
   CALIFORNIA SHIPPED 2026-12-12 02:17-02:52Z (15ff4a7; live 02:51Z): /states/california/cameras/ (title per spec): 78 of 79 Caltrans cams (1 offline) from 10 passes + 8 road pages, one card per image, 13 highway groups in milepost order (config/camera-pages.json: route + absolute mp from cwwp2 cctvStatus feeds; D7 feed gives county postmiles, so Tejon cams keep the pass config mp), index board worst official report first (status only from pages about that highway alone: Lake Tahoe/Big Bear/395+203 never colour one; else 'No road-wide report'), Caltrans image time + age, student captions from the pass pages ($0), all cam images lazy (phone first load ~200 KB). CA hub links it. QA: py_compile, sample build 90 pages, Playwright 320/390/1280 no overflow/errors; reviewer PASS_WITH_P3 (design 4/4/5/4/4; personas clarity 4/4/4, avg ~3.9). P3 left: SR 89 'Closed at Monitor Pass' (seasonal, no cam near) tops the index all winter; place names '267'/'Hwy 89' from pass titles; index thumbs lazy. NEXT: ODOT (disclaimer) then WSDOT, one per run; measure GSC 'caltrans cameras' from ~12-26.
   OREGON SHIPPED 2026-12-12 04:18-04:50Z (eeb5075; live 04:47Z): /states/oregon/cameras/ 'ODOT Cameras: Live Oregon Road & Pass Webcams': all 95 ODOT cams from 14 passes + 4 road pages, 8 highway groups; route + lat/lon from ODOT TripCheck's public camera inventory (cctvinventory.js, 95/95 matched by filename), mileposts from our configs. US 26 ordered along the road ('position_routes': ODOT restarts mileposts at Sunset/Mt Hood/Warm Springs/Ochoco/John Day; page says so), others by milepost with a milepost-less cam after its neighbour (Hood River exit 64). Tollgate cam credits Tollgate Trailfinders; ODOT disclaimer; OR hub links it. Shared fixes: milepost rounding half-up (CA 14.25 -> 14.3), '(MP x)' and ', milepost x' dropped from place names. QA py_compile, sample collect 386/387 + build 91 pages, Playwright 320/390/1280 clean; reviewer PASS_WITH_P3 (design 4/4/5/4/4; personas clarity 4/4/4, avg 4.0); P3s fixed: direction parse, description. P3 left: no warning if a US 26 cam lacks lat; three I-5 cards named just 'Siskiyou, looking north/south' (mileposts differ). NEXT: WSDOT page; measure GSC 'odot cameras' from ~12-26.
   WASHINGTON SHIPPED 2026-12-12 06:18-06:50Z (24e9dc1): /states/washington/cameras/ 'WSDOT Cameras: Live Washington Road & Pass Webcams': 56 of 57 WSDOT cams (Elk Heights I-90 MP 92.1
   not_jpeg this check) from 9 passes + 2 road pages, 6 highway groups (I-90 27, I-82 12, SR 20 5, US 97 5, US 2 4, US 12 3); route + milepost from WSDOT camera titles, lat/lon from
   WSDOT's public TravelInfoCamerasWeather layer (57/57 matched). statecam_place drops 'MP x:' (WSDOT titles), '@' -> 'at', bare '(Looking East)' -> 'I-90, looking east'; CA/OR names unchanged.
   QA py_compile, sample collect 385/387 + build 92 pages, Playwright 320/390/1280 clean (WA, WA hub, OR, CA); reviewer PASS_WITH_P3 (design 4/4/5/3/4/4; personas clarity 4/4/4,
   avg ~3.7). P3 left (shared): 1-decimal mileposts ('Stampede Pass Exit 62' shows 63.0); 'last check' time precedes some road-cam image times; offline cam not named;
   'Vantage Br. (View East)', 'Ritzville (1)' kept as WSDOT wrote them. NEXT: MDT page (~1K/mo) or measure GSC '<DOT> cameras' from ~12-26.
   MONTANA SHIPPED 2026-12-12 08:18-08:45Z (497acf6): /states/montana/cameras/ 'MDT Cameras: Live Montana Road & Pass Webcams': all 41 MDT cams from 8 passes + /roads/i-90-montana/,
   7 highway groups (I-90 19, US 89 5, MT 87 4, S-279 4, MT 200 3, S-278 3, US 12 3); route + milepost (mrm) + lat/lon from MDT's public RWIS layer (icons.rwis.geojson, 41/41 matched).
   statecam_place strips 'MT 200 '/'S-278 ' prefixes; config 'all_name' (MDT's 511MT map), 'credit_full' (full MDT name, terms §4), 'reports_words' ('Official road reports': MDT has no chain controls).
   QA py_compile, sample collect 385/387 + build 93 pages, Playwright 320/390/1280 clean; reviewer FAIL (P2 short MDT credit) -> fixed -> PASS_WITH_P3 (design 4/4/5/3/4/4; personas clarity 4/4/4, avg ~3.7).
   P3 left: 'Livingston (River Hill)' vs 'Livingston River Hill' names; S-279 in meta description. ALL 4 Q39 PAGES DONE. NEXT: measure GSC '<DOT> cameras' from ~12-26 (no new work until then).
00. **Q40 State hubs built for '<state> road conditions' (Claude in chat 2026-12-13; where-next step 2, docs/research/where-next-2026-12-09.md).** open, next (Q38 rest waits on Q34; Q39 measure ~12-26). Demand avg/mo (3-5x in winter): north dakota road conditions 74K (301K Jan), iowa 40.5K, montana 27.1K, california 9.9K, oregon 6.6K, idaho 4.4K, washington 2.9K. Seattle-mobile SERP 'north dakota road conditions': ND DOT #1, then ND DOT on X, local news, a border site: #2-4 open. GSC 12-13: /states/iowa/ pos 49, /states/montana/ 30, /states/north-dakota/ not in the page table. Per state, one run each, ND then IA then MT: first phone screen answers 'can I drive across the state right now?': statewide counts from the official feed (closed / no-travel / blowing snow / ice / normal, with the agency's own words and time), the worst segments first with their cameras, then interstates and passes. Title like 'North Dakota Road Conditions Now: Closures, No-Travel Advisories & Cameras'; H1 'North Dakota road conditions'. Same URLs, no new pages. Read the current hub first and keep what works; check why ND has no GSC rows (indexed? canonical?). Same QA, design and persona checks.
   ND SHIPPED 2026-12-13 ~12:40Z (2f16e6c): verdict from NDDOT wording (legend tally incl. 0 closed / 0 no travel, visibility, reduced speeds, NDDOT newest update, per-interstate stale count), worst roads first + I-94/I-29 cams on those segments, then Interstates, alerts. Title 'North Dakota Road Conditions Now: Closures, No-Travel Advisories & Cameras'. Storm test (synthetic no-travel I-94 + closed US-2) rendered right.
   GSC why: /states/north-dakota/ 'URL is unknown to Google' (never crawled); it is in the sitemap (read 12-11) and linked from home + ND road pages, canonical self, robots allow: no defect, crawl pending. Every sitemap lastmod is the build date (Google may ignore lastmod): optional later fix.
   QA py_compile, sample collect 384/387 + build 93 pages, Playwright 320/390/1280 clean; reviewer FAIL (P2: unescaped VisiDesc, stale I-94 shown as good, 'No current report' on one blank segment) -> fixed -> PASS_WITH_P3. Design 4/4/4/4/4/4; personas clarity 5/4/4, avg 3.83.
   P3 left: both-direction rows show one direction; within a class interstates sort before 'all lanes'/reduced state roads; verdict small print dense; interstate board rows lack the stale note. NEXT: IA hub (next run), then MT.
   IA SHIPPED 2026-12-13 ~14:55Z (5ea618a): verdict from Iowa DOT's winter driving report for all 615 segments on 123 routes (the feed already held them all), tally in Iowa DOT's legend words
   (iowadot.gov/511/road-condition-definitions: impassable or closed / travel not advised / completely covered (with ice) / partially covered (with ice) / seasonal), I-80 + I-35 lines, Iowa DOT's own
   'Seasonal' sentence, its 6-hour forecast (snow/sleet/ice mentions, max gust), worst roads first + our I-80/I-35 cams within ~2 mi of them. Feed has no per-segment update time: page shows our check time.
   Title 'Iowa Road Conditions Now: Closures, Travel Not Advised & Cameras'. iowa_level: 'travel not advised' now ranks with impassable (I-80/I-35 road pages showed it as 'Snow or ice').
   QA py_compile, sample collect 386/387 + build 93, Playwright 320/390/1280 clean (calm + synthetic storm); reviewer PASS_WITH_P3 (5 P3 fixed); design avg 4.0; personas clarity 4/4/4, avg 3.83.
   P3 left: 4-line intro pushes the verdict down on phones; no crash/closure events (D13 covers condition wording; other 511ia layers not asked). NEXT: MT hub.
   MT SHIPPED 2026-12-13 ~16:45Z (0c28c98): verdict first from MDT's 511MT feed (459 sections it rates; map lists 1,019, disclosed): 'No section marked Road Closed; snow, ice or slush on 227 of 459 sections',
   I-15/I-90/I-94 lines (I-90 links its road page), legend chips (0 Road Closed / 0 Severe always shown), reduced visibility 47, no update time + no crash closures said; worst roads first; pass cams on snow/ice/closed sections (exact mdt_segments); then passes board.
   Title 'Montana Road Conditions Now: Closures, Snow & Ice, Pass Cameras'. QA py_compile, sample collect 386/387, build 93, Playwright 320/390/1280 + synthetic closed/severe/unplaced/empty; reviewer FAIL (4 P2) -> FAIL (1 P2 'No closures' overclaim) -> PASS_WITH_P3; design avg 3.83; personas clarity 4/4/4, avg 3.75.
   P3 left: route numbers on non-interstate rows (MDT feed has corridor ids only); Bozeman pass-row 'Wet road, take care Wet' and I-90 row 'segments' (shared templates); mdt_place 'Macdonald'; ~60-word fine print. Q40 ND/IA/MT done: measure GSC from ~12-27.
   P3 FOLLOW-UP SHIPPED 2026-12-13 ~18:35Z (a933058): MT verdict I-15/I-94 names link to a new 'Interstates, section by section' list: every MDT section in road order (I-15 28 Idaho line north to Canada, I-94 13 Billings east to ND), MDT wording, both directions merged, sections missing from the feed shown 'No report from MDT' + counted in the summary; I-90 links its road page; check time + closures-not-included note. Footer JS opens a <details> targeted by the URL hash (all pages). IA intro 4 -> 3 lines at 390 px.
   QA py_compile, sample collect 385/387, build 93, Playwright 320/390/1280 clean (+ anchor open, no-JS); reviewer FAIL (P2: feed-omitted sections vanished while summary said 'all N') -> PASS_WITH_P3; design 4.0; personas clarity 4/4/4, avg 3.9. P3 left: directions merged in one row (as I-90 page).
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
0. **Q6a Cheaper labels, then the labeling job (D8).** Installment 8 FAILED 2026-12-04 00:27Z (run 47235022535, f3e05ae): batch submit HTTP 400 'credit balance is too low' ($0 spent; ledger still $20.40); blocked on OWNER D30 top-up, then re-push the same request (bump 'requested'). Installment 7 done 2026-12-03 00:31Z (docs/bakeoff/2026-12-03-label.md, run 47002100859): 1,000 labels (572 snow-hinted), $2.55, Opus audit 92%, bare 809 / snow 167 / unknown 24 (storm-window hints only 3/79 snow); ledger $20.40 of $40, 7,513 labelled; pool was 12,762; installment 8 due 2026-12-04 (same settings). Installment 6 done 2026-12-02 00:34Z (docs/bakeoff/2026-12-02-label.md, run 46777515216): 1,000 labels (550 snow-hinted), $2.61, Opus audit 94%, bare 720 / snow 257 / unknown 23; ledger $17.85 of $40, 6,513 labelled; pool was 10,182; installment 7 due 2026-12-03 (same settings). Installment 5 done 2026-12-01 00:30Z (docs/bakeoff/2026-12-01-label.md): 1,000 labels (578 snow-hinted), $2.66, Opus audit 86%, bare 716 / snow 258 / unknown 26; ledger $15.24 of $40, 5,513 labelled; pool was 7,535; installment 6 due 2026-12-02 (same settings). Test done 2026-11-28 (docs/bakeoff/decision.md "Q6a update"): prompt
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
8. **Q9 Search Console.** open (unblocked by D34: daily read-only snapshot in ops/gsc-snapshots/, 10:17Z). READ 2026-12-07 08:20Z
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
