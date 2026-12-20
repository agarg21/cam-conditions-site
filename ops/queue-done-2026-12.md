# Queue items done, 2026-12

00. **Q31 Verify no-API mode (D31) at the first daylight collect, ~14:30Z 12-04.** open, first. Expect in the read step log: 'API
   unavailable, student-only readings this run', 'cascade: student answered N alone', 'no API: M cameras get no new reading'. If the
   read step errors instead (it is continue-on-error, so pages still deploy): fix it, or set config/student.json "api": "off" and say
   so. Check a pass page shows the student's bare reading or no current reading, never a stale one as current.
   DONE 2026-12-04 14:36Z (operator): collect 14:08Z (47350854491) and 14:27Z (47354082139) both green. Read step: 'API unavailable, student-only readings this run: HTTP 400 ... credit balance is too low', 'cascade: allow-list 49 passes', 'student read 33 images in 19s', 'no API: 29 cameras get no new reading this run'; student answered 8 alone (all unusable = can't-tell rows), 0 bare (p(bare) below gate 18, storm 13, falling 1, official snow/ice 1, confidence 1). No API call made. Live pages (teton-pass, geneva-summit, bozeman-pass, lolo-pass): 'Can't tell from cameras right now' or 'Too dark', with 'Last clear look: <time> yesterday', never a stale reading as current. Log nit: 'read 0/5 cameras' counts released second cameras that no-API mode skips (cosmetic, no call). No fix needed; api stays auto.
00. **Q37 SERP fixes from docs/research/serp-2026-12-09.md (owner asked for the SERP analysis 2026-12-09).** open, after Q36/Q34b. Also read docs/research/competitors-2026-12-09.md: webcam-intent titles for Stevens/Snoqualmie/Lookout/Mt Rose/Donner; state hubs aimed at '<state> road conditions/report' (ND 74K, MT 27K); corridor 'today' pages are a Q20 idea for the owner. Then docs/research/where-next-2026-12-09.md: big-pass pages (Snoqualmie/Stevens/Donner/White/Lookout) built for name+weather+webcam+conditions; state hubs for '<state> road conditions'. Owner picks the order.
   (1) Pass pages: a short fact block near the top (route, elevation, what it connects, nearest towns; sourced) for bare pass-name
   queries (homestake, bozeman, macdonald, monida, lost trail). (2) Camera names in title/H1 where we show them (Tollgate, Snowman Hill,
   Sherman Pass). (3) Highway 50/88/395 pages answer 'Is chain control in effect?' first. (4) State hubs titled '<State> pass report'.
   Same pages, no new URLs; doctrine: no CTR claims below thresholds, measure via the daily GSC snapshot.
   (3) SHIPPED 2026-12-09 06:22Z (fac131c), live 06:28Z run: all 8 Caltrans area pages open the verdict with 'Is chain control in effect on <road>?
   Caltrans QuickMap, checked <time>' + yes/no ('Yes: chain controls R-2', 'No chain controls now', 'Closed at X (chain controls at N checkpoints)'); H1
   '<road> road conditions and chain control'; board label unchanged; verdict stays data-nosnippet like every live block. 
   (4) SHIPPED 2026-12-09 08:25Z (548063e): hub titles follow search demand (DataForSEO 12-09): WA 'Washington Pass Report: Snoqualmie,
   Stevens & All 9 Passes Now' + H1 'Washington pass report: all passes now' (washington pass report 6,600/mo); OR/ID/CA '<State> Pass
   Conditions: <two> & All N Passes Now' (H1 unchanged 'mountain pass conditions'; OR pass report only 140); MT and ND keep their statewide
   'road conditions' titles. HUB_PHRASE in build_site. Measure in the GSC snapshot, no CTR claims below thresholds.
   (2) checked 08:25Z: every pass title already says 'Webcams' and camera titles carry the pass name (Tollgate, Snowmans Hill, Sherman Pass),
   so (2) is low value; fold it into the big-pass rebuild (where-next #1, owner picks). NEXT: (1) needs sourced facts (route, elevation, towns).
   (1) SHIPPED 2026-12-09 10:23Z (507347b), live 10:38Z: every pass page opens (under the sign) with one sentence from config facts:
   'Homestake Pass is on I-90 in Montana, between Butte and Whitehall; summit elevation 6,403 ft.' (state omitted when 'between' names it
   as ', <State>'); same sentence as Place.description in JSON-LD. Elevations already sourced per batch (3DEP at GNIS gap / DOT feeds,
   queue-done-2026-11 Q16). DONE; big-pass rebuild waits on OWNER D38.
00. **Q36/Q34b D36 + D37b (owner YES 2026-12-09).** SHIPPED 2026-12-09 04:20Z (92ee793). D37b LIVE: run 48227813807 (04:25Z, saved
   204/258) logged 'D37b: 54 of 54 refused cameras shown from our own copy (< 3 h old)'; Lookout, US 95 Idaho, Teton show 'Image from
   5:48 PM (2h 37m ago)' + 'Idaho's camera server is refusing our newer requests.' (0 'offline'). After 3 h with no full run, pages fall
   back to 'offline'. D36: read_cams.snow6_set drops student-alone snow rows on passes whose latest official row is updated < 12 h ago
   and says bare/dry/wet (no snow, ice, closure, chains); logs 'D36: ... released'. MDT and Caltrans reports carry no time, so they
   never release (Raynolds-type MDT cases stay covered only by the 3-deg sun rule, 7ed3928). NEXT (daylight 12-09): grep the collect
   logs for 'D36:' and check a released pass shows a student bare reading; then move this item to queue-done.
   CHECKED 2026-12-09 16:20Z: one release so far today, 15:58Z run 'D36: ... released ...: lolo-pass' (Idaho 511 'Wet' 5:32 AM
   PST). No new Lolo image since (Idaho 403), so the page still shows the 15:40Z student snow call; the 7:37 AM image shows slush
   at the lane edges and a snowy pull-out, so that call is defensible. NEXT: one more daylight look for a released pass with a
   fresh image showing student bare, then queue-done.
   DONE 2026-12-09 22:20Z (operator): D36 releases logged every daylight run since (21:17Z, 21:36Z, 21:56Z: lolo-pass,
   lost-trail-pass, pine-creek-pass). Live 22:20Z: Lost Trail 'Cameras at 1:33 PM: bare lanes', Pine Creek webcam caption 'Our reading
   at 2:12 PM: bare lanes' (student bare after release); Lolo still a defensible student snow call (12:33 PM). D37b keeps logging
   '54 of 54 refused cameras shown from our own copy'. Q34 stays blocked on ITD.

## Moved from QUEUE.md 2026-12-17 (verbatim): notes of shipped work under Q38, Q39 and Q40, still open in QUEUE.md

### Q38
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
### Q39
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
### Q40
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

### Q38, moved 2026-12-17 18:50Z (verbatim), then this run's notes
   FIX 2026-12-17 16:37Z (d57f6b6, live): 'Next 12 hours' used only amounts and temperatures, so 7 passes with freezing fog forecast this morning did not say it (Fourth of July and Manastash led with 'No new snow forecast', Fourth of
   July added 'Dry'), and Snoqualmie said 'rain more likely than snow at the top' while NWS's hours had light snow likely. Now nws.hourly keeps NWS's weather layer and build_site.HAZARDS / hazard_words name freezing rain, drizzle, sleet, freezing fog,
   blowing snow and fog with their hours; the snow-level line and the headline follow NWS's hours unless its square is 300 ft or more off in that direction. Freezing rain, drizzle and sleet reach the home rows; freezing fog only the
   pass page. Freezing rain, drizzle, sleet and blowing snow tested on made-up cases only: read the first real one.
   FIX 2026-12-17 18:37Z (921a903, live): 13 road pages (I-90 WA, I-82 WA, I-84 OR/ID, US 26, I-5 OR, OR 58, US 95, I-90 MT, I-94/I-29 ND, I-80/I-35 IA) and their board rows said nothing about NWS alerts: I-90 Washington read only 'Wet road, take care' hours before a Winter
   Storm Warning at Snoqualmie (1 to 3 feet). Now nws.refresh_area() asks one question per run for every alert in the six states and matches it by NWS zone (forecast, county, fire; an alert with its own outline by point in polygon) to 117 places (our cameras + passes, config/corridors.json); zones are kept
   2 days (30 at most) in keep/nws/. road_alerts_html() = card under the verdict with times, places in road order and NWS's WHAT; none, not loaded, old copy and partly loaded are each said. road_place() makes place names from camera titles: check its output (a one-line list) when a camera is added.
   Checked against NWS's own answer for each of the 117 places: 117 equal (16 with an alert).
   FIX 2026-12-17 ~18:55Z (076d75c): OUTLOOK_MAX_AGE_H 12 -> 18. Four Montana passes (Homestake, Rogers, Big Hole, Flesher) said the forecast 'did not load' while Great Falls' 11:31 PM issue was still NWS's newest at 12.1 hours old. The time now carries the day when it is yesterday's.
   FIX 2026-12-17 20:36Z (23bb00e, live): the 8 California road pages (Big Bear, Lake Tahoe, US 395, Highway 50, Highway 88, I-80, I-5, Highway 89) asked NWS about ONE point each: I-80 said nothing of the High Wind Watch or the second Winter Storm Watch at Truckee. They now use refresh_area()/along()
   with named places from config/corridors.json "alert_places" (117 in all, 101 distinct; coordinates of Caltrans's checkpoints, three from cameras), picked so that every NWS zone any of the 285 in-service checkpoints lies in is covered. When alerts loaded for every place, the "Next 12 hours" card for one point
   leaves them to the road card; otherwise it keeps its own. road_note() (all road rows) names the first alert of each kind, two kinds at most; road_alerts() puts snow and ice before wind at the same severity; 8 alerts at most (was 5: cut the Tahoe Winter Storm Watch on SR 89); from three NWS texts on, all but
   the first fold under "What NWS expects" (also US 95 and I-90 Montana). Checked against NWS's own answer for each place: 117 equal (83 with an alert).
   FIX 2026-12-17 22:36Z (98116eb, live): /states/montana/, /states/north-dakota/ and /states/iowa/ (Q40 hubs) had no NWS alerts statewide: Montana listed 459 road sections and only the board rows hinted at a storm, with a High Wind Warning (gusts to 80 mph) from 6 PM and a Winter Storm Warning in the west from Saturday. Now
   nws.statewide() reads the run's one answer (refresh_area, states recorded with the copy) for a whole state with NWS's own zone names (api.weather.gov/zones?area=XX, asked for every 2 days, kept in keep/nws/names-XX.json); state_alerts_html() = card under the verdict + one line in the intro. One entry per alert and times, each office's
   sentence with its own areas when they differ; over 6 areas: "38 of North Dakota's 58 NWS forecast areas" with the list folded; 4 entries in view. None, not loaded, old copy and names missing are each said. Lookout Pass lies in Idaho's zone, so Montana's warning does not name it as ours (NWS's sentence does).
   Checked against NWS's own answer per state: MT 18 of 18 alerts equal, ND and IA none.
- Q38 fix 2026-12-18 (5135772), Montana: MDT reports "MacDonald Pass", "Avon to MacDonald Pass" and "MacDonald Pass to Helena" as three sections; our page used only the first and said "Wet", "Snow on the road? None reported" while both others were Snow Covered.
   config/passes.json mdt_next = the sections that join the pass's own at each end (end points equal in MDT's road_condition_segments.geojson, 2026-12-18; Homestake's west side is the I-15/I-90 stretch through Butte, its end about 0.3 mi from ours at the interchange). Raynolds has none on MT 87 (Idaho line, US 287).
   mdt_next() words and level; next_worse() = snow, ice or closure the pass itself does not have -> status line, board row; next_answers() changes only the SHOWN "open?" and "snow?" answers. Status colour, label, history rows and read_cams stay the pass's own report. A pass with no report of its own lists nothing.
### Q38, moved 2026-12-18 02:45Z (verbatim), then this run's notes
   FIX 2026-12-18 00:36Z (5135772): the 7 Montana passes with joining MDT sections show MDT's report for the road up to the pass; notes in queue-done-2026-12.md. NEXT, same check for Idaho: Idaho 511 also splits a road into segments, and a pass page shows
   only the one nearest the summit. Find the joining segments by shared end points in idaho_winterroads.json (no key in the sandbox: log counts first, then build), reuse next_worse()/next_answers(); Lolo, Lookout, Lost Trail, Monida and Raynolds also meet the other state's
   sections at the line (MDT sections are in the same run). ODOT and WSDOT: their reports are for a place, not joined sections; nothing to do.
- Q38 fix 2026-12-18 (5729af4), Idaho and Teton: Monida said "Wet", "Snow on the road? None reported" (Idaho 511) while MDT had the Montana side as Icy Patches; Lolo the same with Slush. Discovery idaho_joins() (a2a40bf, 2dd6d61) lists, for each pass, its own Idaho 511 segment, its end points and every
   segment that ends within 0.6 km of them. Picked by one rule: same highway, starting within about 20 miles (35 km) of the summit; so Lolo west, Lost Trail south, Monida south and Willow Creek south are not listed (their own segment runs 25 to 36 miles in a straight line first), nor US 26 and ID 33 at Pine Creek (other highways).
   config idaho_next (segment Ids) on 15 passes, mdt_next on Lookout, Lolo, Lost Trail and Monida; Raynolds gets Idaho's side, Teton Idaho 511's ID 33 up to the Wyoming line (WYDOT still not carried). road_next() replaces st["next"]: kept per pass in nexts{}, passed as nxt; also shown when the pass has no report of its own
   ("On the road up to the pass: ..."). Wording is now "Worse on the road up to the pass" (was "next to the pass"); chain rules on a joining segment answer "Do I need chains? On the road up"; reports 12+ h old say their age; the other state's feed not loaded is said, an own feed not loaded adds nothing.
   Horseshoe Bend Hill, Fish Creek and Georgetown summits lie within 0.3 mile of the line between two segments: before this, one whole side of the hill was missing.
- Q38 fix 2026-12-18 (1ddb4a6), Oregon: Willamette Pass said "Bare Pavement", "Snow on the road? None reported" while ODOT had "Snow Pack Breaking Up" on Willamette Pass East (mileposts 70 to 77). The 12-18 02:45Z note "ODOT: their reports are for a place, not joined sections; nothing to do" was wrong:
   each ODOT report has start and end points, and neighbours share them. config odot_next ([highway, ODOT's own section name]) on Santiam (Tombstone, OR 22 Santiam Jct, Sisters), Tombstone, Willamette, Government Camp (Blue Box), Bennett (White River, Parkdale), Deadman (Cabbage Hill, Perry). The other 8 have no joining report within a mile.
   OR 22 is listed for Santiam because it is the road from Salem; its end lies on US 20 inside Santiam's own section. White River joins Government Camp too but only on OR 35, so it is not listed there. A section with no current report says so; all gone = no list. next_answers(): a stricter chain rule on the road up is named (chain_rank).
   odot_both(): ODOT writes one report per direction at Siskiyou, Meacham (Deadman), Tollgate and Sexton to Stage; the 5 pages showed only one, as "Meacham Wb". Same words: one line, older update time. Different: both with their direction, the worse first, and it sets the level.
   Removed: exact_chains() (24 h lists use "cx"; read live 04:41Z: Stevens "Traction tires advised") and the California ca_seen filter. Discovery now lists OR 35, highway ids and ODOT's word lists (its road words have no closure).
- Q38 2026-12-18 06:36Z (62a7d12) CALIFORNIA 'IS IT OPEN?'. All 10 California pass pages said 'Not in this feed: Caltrans chain controls don't report closures' to the first question drivers ask (and the second half was not quite true:
   the chain feed has ROAD CLOSED at Monitor Pass). Source: Caltrans LCS, cwwp2.dot.ca.gov/data/dN/lcs/lcsStatusDNN.csv, new every 5 min, same server and conditions as cameras and chain controls (D3). CSV because the JSON is 6 times larger (D7 2.1 MB vs 13 MB).
   scripts/closures.py: main-road rows only (no ramps, rest areas, side streets, carpool lanes); running = Caltrans's own 10-97 without 10-98 (done) or 10-22 (cancelled); on the pass when the mileposts touch config `lcs.mp`, or, for a row without mileposts
   (D6 at Grapevine), when that end is within `lcs.km` of the summit. Entries for the same road, way and kind are one line. A closure still running after its planned end stays, with 'was due to end ...'. A list older than 2 h counts as not loaded; our copy
   is kept 60 min (reports.py lcs_dNN.json). A running full closure makes the pass 'Closed' or 'Closed eastbound' (colour, top line, home and California rows, history); it is also said when the chain-control list is missing.
   An empty list says 'No full closure listed', never 'open': Caltrans describes LCS as maintenance, construction, special events, etc., so a sudden storm or crash closure may be missing. History rows keep 'Not in this feed' as the stored answer, so nothing read as a change.
- Q38 2026-12-18 08:38Z (23a974e) CALIFORNIA ROAD PAGES 'ROAD CLOSED?'. The 8 pages said 'Closures, crashes and construction are not included here', so in a storm a road row could have said 'No chain controls now' beside a pass row 'Closed'.
   corridors.json `lcs`: one entry per route and stretch (Caltrans districts, mileposts = the stretch its chain-control checkpoints cover; I-5 reads D6 + D7 for the Grapevine and D2 from Redding north; SR 89 reads D9, D10, D3, D2). D8 and D10 lists are new in the build, 2 more files per run.
   closures.on_road(): on_pass() per stretch, plus the road's name and the page place it is near (from coordinates: D10 gives end milepost 98.256 for almost everything, so no distances are shown). A row without mileposts counts within 10 km of one of the page's places.
   A running full closure is the headline, the colour and the board row ('I-80 closed eastbound near Kingvale', 'I-80 and US 50 closed in places'), listed right under the headline, before the chain checkpoints. Winter gates (Caltrans's type of work 'Winter Closure') are listed but never the headline: SR 203 past
   Mammoth Mountain shuts every winter while US 395 is open. Highway 89 keeps 'Closed at Monitor Pass' from the chain list. Part of the lists missing = 'Not reported', never 'none'. A saved copy now names its routes, so an older copy can't answer for a route it did not keep.
- Q38 fix 2026-12-18 (01e7026) NWS ALERT DAYS. An alert starting today and ending another day dropped its start day: Blewett's Winter Storm Warning (Friday 4 AM to Sunday 4 PM) read "from 4 AM to 4 PM Sun", Lolo's advisory "from 4 AM to 10 AM Sat", the same form as Stinkingwater's "from 10 AM to 7 PM Sun", which is all on Sunday.
   alert_span(): both days are named when they differ; one day is named once when they are the same; an alert all today still has none, and one already on stays "until 4 PM Sun". Used by pass pages, road pages, state hubs and every board row. Caltrans's planned closures read "from 9 PM, until 5:59 AM Sat" and were left as they are.
- Q38 shipped 2026-12-18 (0dbea1c) NEW SNOW IN NWS'S WORDS. 'About 7 in of new snow' at White Pass came from NWS's gridpoint amounts; its forecast text lower on the same page said '10 to 14 inches' for Friday. snow_said() quotes the text with its period ('10 to 14 in of new snow possible Friday'), never a scaled number.
   Rules: a period counts when 3 hours or more of it are inside the next 12 and the grid has snow in them; the grid number stays when the words name under an inch, give no amount, did not load, or add up to less than the grid. When snow starts still comes from the grid. The board drops 'in the next 12 h' when a period is named.
   Not changed: the storm check in read_cams.py (grid), the forecast cells. Left as it was: words of snow for hours where the grid has none (no case on 67 points 12-18 12:20Z) keep 'Little or no new snow'.
   The item as it stood in QUEUE.md:
   NEXT, first for the storm: our 'About 4 in of new snow' (Next 12 hours, board rows) is NWS's numeric grid (snowfallAmount), and NWS's own worded forecast lower on the same page says more. Measured 2026-12-18 10:19Z on our forecast points, periods with both updated at the same time:
   the grid amount is at or below the low end of NWS's worded range in 86 of 135, above its middle in 4; sums about 1.5 times apart at most offices. Examples: Snoqualmie Friday 0.3 in (grid issued 3 h earlier; 1.3 in the newer one) vs '2 to 4 inches', White Friday 7.5 vs '10 to 14', Lolo Friday 4.5 vs '5 to 9'.
   One search found no NWS explanation, so do not scale or guess. Proposal: keep NWS's number off the headline when the worded range for those hours is higher, and quote NWS's words with the period they cover ('NWS: 2 to 4 inches Friday'); check every user of grid snowfall (outlook_numbers, board rows,
   read_cams storm trigger: leave that one alone) and the periods' hours (6 AM to 6 PM) against the 12 h window.

- Q38, 2026-12-18 (68d1880) ODOT incidents on the 14 Oregon passes. Before: 'No closure reported. ODOT TripCheck's report doesn't mention a closure', from a report that only describes the surface and chain rule of one stretch.
  Now: collect.py reads TripCheck API `Incidents` every run (1 request, same key; or_incidents.slim keeps active rows, no geometry, and drops any sentence with a phone number or email). A place is ODOT's highway number + milepost (mileposts restart
  on each state highway; US 26 is 026 to MP 57.6, then 053). Config `odot_road` (hwy ranges, `at` = the pass's milepost, from/to): Santiam 016 31-100, Willamette 018 35-87, Government Camp 026 24-57.7 + 053 57-71, Siskiyou 001 0-19,
  Deadman 006 209-265, Tollgate 330 0-41, Sexton/Stage Road/Canyon Creek 001 58-99, Bennett 026 57.7-102, Ochoco 041 19-98, Battle Mountain 028 14-52, Tombstone 016 31-75, Stinkingwater 007 131-190. Town mileposts are read off ODOT's own cameras
  and reports, so an end can be a mile or two off.
  Impact 'Closure' or 'Seasonal Closure' within 10 mi of the summit = 'Closed' (+ direction); further out = 'OR 35 closed 26 mi north of Bennett Pass'. Road work flagged 'Closure', or words such as 'closed to commercial motor vehicles, only local
  traffic' = 'See ODOT's alert' with the quote, never the headline. Others: own row, nearest first, with ODOT's delay estimate; crashes and hazards within 10 mi also at the top if updated in the last 48 h. Left out: rest areas, drills, devices,
  Amber alerts, 'Informational Only' rows untouched for 7 days, and crash, weather, congestion and police rows untouched for 3 days (ODOT had 'Winter conditions are occurring' from 11-25). Washington and Oregon share wa_alerts.py's rules and
  build_site's alerts_open / alerts_html / alerts_top. A pass with no ODOT road report shows incidents only when one is a closure.
- Q38, 2026-12-18 14:40Z (fdf7415) WSDOT alerts on the 9 Washington passes. Before: 'No closure reported. WSDOT's report doesn't mention a closure', from a pass report WSDOT writes by hand (3 hours old on Snoqualmie during the storm warning).
  Now: scripts/wa_alerts.py reads TravelInfoRoadAlerts (already fetched every run for I-90 and I-82). A row has one point, a sentence and RoadClosedFlag, no milepost field: mileposts come from the sentence (other roads' and detours' left out;
  'exit N' on interstates when the sentence says closed) and from the point (nearest mile in config/wa-mileposts.json, within 3 km). Stretches: config `wsdot_road` (Snoqualmie 31-110, Stevens 28-100, White 131-190, Blewett 149.5-185,
  Sherman 302-342, Loup Loup 201-233, Satus 12-61, Manastash 0-30, Wauconda 262-302). Flagged closed within 10 mi of the summit = 'Closed' (+ direction); further out = 'US 2 closed 34 mi east of Stevens Pass'. Flagged construction or
  maintenance, or a sentence that says closed or all lanes blocked without the flag = 'See WSDOT's alert' with the quote, never the headline. Other alerts: own row, nearest first; crashes within 10 mi of the summit also at the top.
  Rest areas and condition reports left out. Alert list missing: the answer says so. Pass report missing: a flagged closure still shows, chains and snow say 'Unknown'. History keeps the old words, so nothing reads as a change. HTML in WSDOT's sentences is removed (road pages too).
- Q38, 2026-12-18 18:40Z (2c9933f) Idaho 511 events on the 17 Idaho passes. Before: 'No closure reported. Idaho 511's report doesn't mention a closure', from a report that only describes the surface of one segment; with no report (Lolo, Lewiston Hill) just 'Unknown'.
  Now: collect.py reads API v2 `event` every run (second Idaho call of the run, limit 10 a minute; id_events.slim drops `Comment`, geometry and any sentence with a phone number). An event has one or two points and no milepost field: its place is the nearest point
  of config/id-roads.json ([miles from the summit, lat, lon], measured on Idaho 511's own segments by discover.py idaho_road_points) within 3 km. Real miles, not mileposts: ID 55 and US 95 at Lewiston Hill have mileposts that are not a mile apart. Checked against the
  mileposts in 7 real events' own text: within about half a mile, except one (Palouse River Dr) whose two ends the feed has swapped. One end outside the stretch = up to that end; both ends outside on opposite sides = all of it. Ramps left out.
  Full-closure flag + running by Idaho 511's schedule = 'Closed' (within 10 mi) or 'US 12 closed 40 to 60 mi west of Lolo Pass'. The schedule's dates are Mountain wall time marked -07:00 all year; its hours are in the zone the sentence names (PT or MT). Outside its hours, or
  starting within 7 days: listed as 'Closure at set hours' / 'Planned closure', and the answer says one is listed below. Schedule unreadable, or no end and untouched for 30 days: quoted, never the headline. Crash or hazard without an end, untouched 3 days: left out.
  Also WA and OR: the list is now shown when the road report is missing (NoReport / NotLoaded .alerts, alerts_of()), and a crash within 10 mi of the pass leads the top line over a closure far down the road, which the status already names. History keeps the old words.
- Q38, 2026-12-18 (2026ed5) ROAD PAGES OREGON + IDAHO 'ROAD CLOSED?'. /roads/{i-84,highway-26,i-5,highway-58}-oregon/ and /roads/{i-84,us-95}-idaho/ said 'Crashes, closures and construction are not included here'.
  Now: rows are matched by the agency's own route name over the whole road (no mileposts or points in config). Oregon places are ODOT's words ('3 miles east of Pendleton', 'Pendleton to La Grande') + direction + mileposts; Idaho's sentence carries its own, with the page's nearest place within 15 km added.
  Flagged closure, not road work = headline, colour and board row ('I-84 closed, Pendleton to La Grande'; 'on ODOT's alert list' instead of 'worst of 20 reports'), quoted right under it. Then alerts that speak of a closure or a limit ('closed to commercial vehicles'), then crashes and hazards of the last 48 h, newest first, 3 at most.
  Else 'Road closed?' says 'No closure listed' with the list's time, or 'Not reported' when the list did not load, or points to the closed segment in the road report. The rest is a list in road order; road work folds when there are more than 6 alerts.
  Left out: projects whose ODOT headline is 'Traffic Impacts: No traffic impacts' (7 of 29 rows on these roads), Idaho projects 'Paused all day' every day (passes too), ramps. A row flagged closure that only speaks of a ramp or exit is not a closed highway (passes too).
  US 95 crosses the time line near Riggins: an event whose sentence names no zone gets the one of its place. ODOT rows now keep start coordinates and both place names (or_incidents.slim). Sentences with contact names are dropped as well as those with phone numbers.
  discover.py: road_page_alerts() lists these rows; it now reads each feed once per run (Idaho 511 allows 10 calls a minute).
- Q38, 2026-12-18 (66817a8) ROAD PAGES WASHINGTON + NORTH DAKOTA 'ROAD CLOSED?'. /roads/{i-90,i-82}-washington/ and /roads/{i-94,i-29}-north-dakota/ listed closure alerts at the top, but the headline, colour and board row still came from the surface report ('Bare and dry' over a closed road).
  Now all 10 report road pages with an alert list use the same code (the old branch is gone; ALERTS replaces PLACED). WSDOT: RoadClosedFlag, not construction/maintenance; place from mileposts and exits in the sentence, else WSDOT's point. NDDOT: 'closed|blocked' in its condition or icon; MPFrom/MPTo and both end points; EventStartDateTime in the future = not now.
  Places: corridors.json `places` (towns and summits in road order, each checked against the nearest city in NWS's point data), within 15 km; longer than 8 miles = both ends ('North Bend to Ellensburg'), else 'mileposts 34 to 106', else 'between Moses Lake and Ritzville'. road_points() (cameras) stays for NWS.
  _joined(): pieces of one closure (same direction and touching, or both directions sharing half of the longer one) are one place in the headline; each alert keeps its own place in the list.
  ramp_only(): a flagged row whose sentence closes a ramp and never the road is quoted ('See WSDOT's alert above'), never the headline; on the 9 Washington pass pages too. Unflagged 'will be closed' = 'An alert below speaks of a planned closure: read its hours.'
  NDDOT 'No Travel Advised': 'Road closed?' says 'No travel advised', and the '4 more segments with ...' line no longer calls it a closure (Iowa's 'Travel Not Advised' too).
- Q38, 2026-12-19 (14bb7fd) IDAHO SIDE OF TETON AND RAYNOLDS. Both pages showed only Idaho 511's road surface for the road up to the pass, so a closed ID 33 or ID 87 would not have been on them. Now 'Road up to the pass' also lists Idaho 511's events there, by id_events.on_pass() with config `idaho_up` (segment, route, ends, sides, anchor).
  Miles run from the end of Idaho 511's own segment: the Wyoming line for Teton (the summit is 5.5 miles further as the crow flies, on WY 22), Raynolds Pass itself for ID 87. Points in config/id-roads.json, made by discover.py idaho_road_points (it now takes idaho_up too).
  A closure in force leads the top line and the board row ('On the road up: Closed'), and 'Is it open?' points to it; without one, the nearest crash of the last 48 h within 10 miles does (one only, not animals or hazards). Never the pass's own status: that road is in Wyoming or Montana.
  Else 'No closure listed: Idaho 511's event list, checked <time>, has none on ID 33 between Driggs and the Wyoming line. It doesn't cover WY 22 over the pass'. List missing: the line says so. An empty statewide list counts as not loaded, as on the 17 Idaho passes.
- Q38 SHIPPED 2026-12-19 02:27Z (f12d1fe, live 02:41Z): the first real closure (White Pass, 5:49 PM PST 12-18) showed the top line 'Closed ... traction tires required' without where, why or 'no detour'; the closure's whole paragraph was also the
  answer to 'Snow on the road?' and the board row. WSDOT had it only in the pass report (RoadCondition, free text with line breaks), not in TravelInfoRoadAlerts (69 rows, none on US 12).
  Now wa_alerts.pass_report(text, restrictions, route) splits it: surface / shut (first sentence that closes THIS road now, and what follows) / note (a lane, a ramp, some vehicles, planned, reopened, another road) / way / quiet (note is
  only a reopening or another road: no place at the top). When in doubt it is closed: 'will remain closed', 'will be closed until further notice' count as closed. classify() uses it when st["said"] exists (WA only); before, any 'closed' or 'closure'
  word made the pass 'Closed' ('will be closed Saturday', 'the right lane is closed', 'has reopened after being closed').
  Pages: report_top() in status_line, alerts_open(said=), shut_words (board), wsdot_segments kind 'Closed eastbound at Snoqualmie Pass' (it would have been the whole paragraph in lower case as I-90's headline), 'Road closed?' on I-90 / I-82 quotes a note.
- Q38 SHIPPED 2026-12-19 04:28Z (c166a4e): board rows and the 24 h count read a dropped report as a change. Live at 04:08Z: Lolo 'Changed 1:22 PM, was "No current report"' although the road went from 'Wet' to 'Slush'; Ochoco and
  Stinkingwater the same after 1.5 to 2 h without a report; Lost Trail 'No current report' twice = '5 changes' for 1. Now without_gaps(rows) leaves out checks that found no report BETWEEN two reports: last_change() compares with the last real
  one ('was "Wet road, take care" (no report in between)'), the count skips the gap and says 'For part of that time <agency> had no current report.' The 24 h list and strip still show every stretch. A missing report at the start or end of the
  24 h still counts (nothing to compare with). Wording we can't place is 'unknown' too, but has road wording: not a gap. last_change() now returns 5 values (time, what, was, now or None, gap).
  Same push: snow_said() writes 'and 4 to 6 in on Saturday' (was 'in Saturday'); tonight / this afternoon keep no 'on'.
- Q38 SHIPPED 2026-12-19 (US 26 at Madras): ODOT lists a stretch with two route numbers under one of them, so a closure on US 97 through Madras (hwy 004) was missing from /roads/highway-26-oregon/. Source for the ends: ODOT GIS 'Signed Routes'
  (transgis/catalog layer 166, read once 12-19; row in config/SOURCES.md): US 26 follows US 97 from MP 92.08 (end of hwy 053) to 97.29 (start of hwy 360); mileposts 93.12 to 96.04 do not exist on the ground (milepoint equation). or_incidents.shared()
  cuts a longer work zone or closure to that part and names the place 'at Madras, on the part shared with US 97'; a row that only touches the junction from the north or south is left out. The live US 97 road work at Madras (MP 91.58 to 97.3) is
  the first real row. ODOT's US 197 uses hwy 004 too, with lower mileposts. Not added: US 26 with US 20 (hwy 007 MP 246.39 to 266.82, Vale to Ontario), east of what the page covers.
- Q38 FIXED 2026-12-19: WSDOT's second report for the closed White Pass (8:25 PM PST; now milepost 135 to 183) has 'Pass Closed' for both directions where the chain rule stood. The page said 'Closed ... chains not reported', the board 'Chains changed
  8:38 PM from "Traction tires required ..." to "Not reported"' instead of when it closed. Now hist_key() ignores chains and surface while the label is exactly 'Closed' (a one-direction closure has its own label and keeps them), so the row says 'Changed
  5:53 PM, was "Snow or ice on the road"'; status_line leaves the chain words out when there is no rule; 'Do I need chains?' says 'WSDOT lists no chain rule while the pass is closed'.
- Q38/D37b SHIPPED 2026-12-19 (cd248d5): OUR LAST COPY WHEN A CAMERA SERVER IS SILENT. The first real feed outage was read live: in the 06:09Z check Caltrans's and NDDOT's servers gave our runner no answer (4 asked, 80 s each; 92 + 12 not asked). The reports side worked
  as built (12-16): 'as of our 9:54 PM check; Caltrans's report has not loaded since' on 18 rows. The cameras did not: all 10 California passes, 8 road pages and 2 ND pages lost every image ('no usable image from 13 cameras') for 15 minutes,
  although we had copied them 15 minutes before. 2 of the last 201 runs had this (also 12-18 11:20Z). Likelier in a storm, when those servers are busiest.
  Now build_site.stale_fill() (D37b, until now Idaho only) also fills cameras of every agency when unanswered(m): no answer, HTTP 5xx or a cut-off image. Never for a 404, a 403 outside Idaho, or the agency's own 'unavailable' card: those are answers.
  keep.py keeps the newest image of all 387 cameras (21 MB on disk, was 4), with the image's own time ('lm'), so the card reads 'Image 10:22 PM PST (19 min old). Our last copy. Caltrans's camera server did not answer this check.', greys at 30 minutes
  like any image, and goes after 3 h. Agencies without image times (Iowa, Idaho): 'Our copy from 9:54 PM (15m ago)'. The HF archive is asked for other agencies only when keep/ is not from the last run. Copies are never read by the model or re-archived.
  Same push: nws.what() joins '3, 500 feet' (NWS Seattle's own spacing in the Snoqualmie, Stevens and White warning) to '3,500 feet'.
   2026-12-19 08:42Z (e07d37f, 4dc329e) NWS OUTLOOKS AND STATEMENTS. Found by reading the live pages: 'NWS Hydrologic Outlook until 12 PM' headed 'Next 12 hours' on Santiam, Government Camp and Tombstone and led 3 Oregon road rows. 12 PM was
  when the message expires (NWS gives an outlook no 'ends'); its text says flood risk Saturday morning through Monday. And statements have no '* WHAT' paragraph, so our pages named them without a word of what they say: I-29's was freezing rain.
  Now alert_span(): an Outlook without 'ends' gets no time from us, reads 'NWS Hydrologic Outlook (rivers and flooding)', counts with the later alerts and ranks last; on a pass page its line starts 'Looking ahead:' (AHEAD), not 'Later:', because it can be about today.
  nws.said(): what(), else for events ending in Statement or Outlook opening(): the first prose paragraphs word for word, whole sentences up to WHAT_MAX, skipping message codes and '...HEADLINES...', stopping at the first heading, list or link.
  A Special Weather Statement keeps 'until <expiry>'. The North Dakota hub now tells apart two statements with the same words (wind in 19 areas, freezing rain in 3). Tested on all 21 active US statements and outlooks and 4 made-up texts.
  Silent camera servers, read for real in the 08:24Z run (50464991340, its Pages artifact): cwwp2.dot.ca.gov and www.dot.nd.gov '4 asked, 80 s, 4 without an answer'; 'D37b: 111 of 112 missed cameras shown'. The next check had all images back.
  Both times on 12-19 (06:09Z, 08:24Z) these two hosts together while other agencies answered: it looks like the runner's route to them, not their outage. Not proven; nothing to fix while copies are under 3 h old.
  2026-12-19 10:30Z (5f923e7) ONE NWS TEXT, TWO ALERTS. Found by reading the live pages: NWS often writes one '* WHAT' for two alerts ('For the Winter Weather Advisory, snow ... For the Winter Storm Warning, heavy snow expected ...'). We quoted all of it under
  whichever came first and nothing under the other: Rogers Pass had the warning's 7 to 13 inches under 'Advisory until 11 AM'. nws.own_part(text, event) keeps only the sentences for that event, word for word (plus anything before the first 'For the'; the whole text
  when the event is not named). Checked on all 570 active US alerts: 75 split, 495 unchanged, every result found word for word in NWS's text; 8 made-up texts. Pages that changed: Rogers, Lolo, Sexton, Stage Road, US 95, I-5 Oregon, I-90 Montana, the Montana hub.
  Road pages: of two alerts with the same name and hours, the one at more of our pass pages comes first (ROAD_NWS 'passes'); it was the order of NWS's wording, so the board row could change place for no reason.
  Freezing fog, first real one (Tollgate): 'Patchy fog from around 1 PM' stood under 'Patchy freezing fog from around 1 PM'; within() drops plain fog when its hours are all freezing-fog hours and it is not dense.
  MEASURED, NOT BUILT: asking NWS for the neighbouring square nearest the pass's height (12 passes are 300 ft or more off; each has a neighbour within about 220 ft). Against thermometers at or near 5 passes (NWS station list, 4 to 10 hours of one night), mean miss,
  own square -> nearest in height: Sherman 1.0 -> 1.0 F, Lookout 1.1 -> 1.0 (its eastern neighbour, the one noted on 12-17: 2.9), Fourth of July 0.9 -> 0.5, Rogers 1.5 -> 1.8, Bennett 2.7 -> 1.2 (station 7 miles away). Own squares are already within about 1.5 F
  at the four near stations, and a wrong neighbour is worse. Small sample, but no case for the change; the 'These numbers are for X ft' line stays. Echo Summit (925 ft off, the largest) has no station near its height, so it is untested.
  P3 idea: NWS lists live thermometers at some passes (Lookout ITDA7, Sherman TSHER, Fourth of July ITD19, Rogers MTROG): 'temperature now' would be a new kind of data; check who owns each station and its terms first.
   2026-12-19 12:27Z (94184bc) CHAIN RULES ON ROAD PAGES + SNOW LEVEL LINE. Found by reading the live pages. (1) US 26 listed '1 of 3 reports: chains required. traction tires allowed in place of chains on vehicles under 10,000 gvw ...':
   ODOT's strictest rule is three sentences, and the counts (and, on bare pavement, the headline and board row) put it in lower case. rule_kind() now says it as the pass pages do ('chains or traction tires required'); the section list
   still quotes ODOT in full. The board row's 'strictest' is picked by chain_rank(), not by the word 'required' (the truck-only rule could win). (2) I-90 and I-82 Washington never counted WSDOT's chain rule: the I-90 row said only
   'Compact snow and ice' while Snoqualmie required chains on all but all-wheel drive. wsdot_segments() now carries `chains` and `surface` as odot_segments() does; a closed pass keeps its closure in the counts.
   (3) Tombstone's card said '1 to 3 in of new snow' over 'rain more likely than snow at the top'. NWS's square is 350 ft above the road, so its snow was ignored as a height effect, but the snow level was above the square too.
   outlook_numbers() now counts the square's snow (or rain) when the snow level is on the far side of the square as well. Willamette changed the same way (NWS: 'Rain And Snow' overnight).
   QA: 8 made-up rules, 6 made-up WSDOT reports, made-up ODOT reports (no key in the sandbox), old/new builds on the same data differ on the 9 expected pages only. Live: 93 pages 200.
   2026-12-19 14:26Z (31124cc) RULE ON THE ROAD UP, SNOW DEPTH, 'NOT REPORTED'. Found by reading the live pages. (1) Bennett Pass said 'carry chains or traction tires' at the top and on the boards while ODOT required chains on White River,
   the climb from US 26; only the answers further down said so, because next_worse() compares the colour and both are red. Now next_rule(): when a joining section REQUIRES chains or traction tires (chain_rank() 3 and up) and the pass's own rule is
   weaker, the top line and the board row say 'Stricter on the road up ...: chains or traction tires required, White River' ('On the road up' when the pass has no rule). Advice alone stays in the answers; nothing on a closed pass; not repeated when the
   rule is already the word next_worse() shows. Works for ODOT, Idaho 511 and MDT sections, also on Idaho pages and Teton (verdict(top=True)).
   (2) Tollgate's 'Snow beside the road' was 236 in (32 in the evening before: a slip at ODOT, the field is typed by hand). Over SNOW_DEPTH_MAX (150 in) the page now says 'Not clear: ODOT's report says 236 in, which may be a typing mistake'.
   A smaller slip (63 for 36) is not caught: would need the last depth kept in the history.
   (3) 'Snow on the road changed ... from "None reported" to "Not reported"' (Ochoco, Stinkingwater; Willamette the other way) is no longer a change: differs() is the test for the board line and the 24 h count; the 24 h list still shows both stretches.
   QA: 13 made-up road-up cases, 5 histories, 4 depths; old/new builds on the same data (ODOT made up, no key here) differ on the 7 expected pages only.
- Q38, 2026-12-19 16:17Z run (0764c25), water on the road. Found by reading the live pages: ODOT's report for Meacham (I-84 over Deadman Pass, both directions, 6:44 AM PST) said "Standing Water / Flooding",
  but the chain advice is the label and hid it: not at the top of the pass page, not on the boards, and I-84's list named only the icy sections. In the same code a report that says only "Flooding", "Flooded" or "Water over roadway"
  would have shown as a green "Clear road" (classify() knew only "standing water").
  Now WATER_WORDS / water_in() (the agency's own clause; flood watch, warning, advisory and "no flooding" don't count), water_said() (the pass's own report + Idaho's special conditions; '' when closed), water_next() (road up),
  water_lines() (top of the page), water_tag() / road_water_tag() (boards), a "Water on the road?" answer only when reported, "wa" in the history rows (older rows are read from their road words), hot_list() names flooded sections
  (rank 3, with covered roads, before "spots"), nd_level() and iowa_level() know the words too. The road page's headline stays the worst level (ice before water).
  QA: 16 made-up wordings, 4 road-up sections, 2 histories, 4 cut lists; old/new builds on the same data (ODOT rebuilt from the 12-18 listing with 4 flooded reports) differ on the 8 expected pages only.

- Q38, 2026-12-19 18:26Z (926c388): **every Caltrans chain-control code.** Found while rehearsing Sunday's Sierra storm on made-up feeds: Caltrans's chart (cwwp2.dot.ca.gov/documentation/cc/cc-chart.htm)
  lists 18 codes, we read R-0 to R-3, TS and closures. The rest fell to "unknown", and one R-0 row elsewhere on the route then made the page green: with "HT" (all traffic held) at Applegate, Donner and I-80 said "No chain
  controls now". No such code has been in the feed we read so far (12-19: 829 R-0, 5 ROAD CLOSED, 2 garbled rows), so no page was wrong; D3 (I-80, US 50) uses HT, ESC, VM and the truck codes, D2 (Shasta) W and R-1 Modified.
  Now: CC_CODES (level, short name, strictness), CC_TRUCKS (TS, TH, TTA, TTS, TTSD, MIN, MAX: own line, never the colour), cc_read() for one row, cc_where() / cc_at() for the place in a headline. Held, escorted and metered
  traffic is the headline with its checkpoint ("All traffic held at Applegate"), answers "Is it open?" in Caltrans's words, and stands before the chain code; "Do I need chains?" quotes only chain sentences; "W" answers "Snow on the
  road?" with "Possible". A code not on the chart that comes with a sentence is shown in Caltrans's words, never swallowed. Level of HT and ESC is "snowice" (red), not "closed": Caltrans does not say closed.
  QA: 9 made-up rows through caltrans_status(), 4 made-up storms built in full (72 views at 320/390/1280: 0 overflow, 0 errors), old/new builds on today's real feed are identical (93 pages).

- Q38, 2026-12-19 20:25Z (2f39650): **snow just past the "Next 12 hours".** Read on all 93 live pages the day before the Sierra storm: Donner's card led with "No new snow forecast" while NWS had 10 to 16 in for Sunday and 16 to 22 in for Sunday
  night at the pass, a screen further down. Now snow_after() adds one line in NWS's own words, "After these 12 hours: 10 to 16 in of new snow possible Sunday and 16 to 22 in on Sunday night" (periods that start within AFTER_HOURS = 36, an inch
  or more; a period already begun counts only when its snow in the window is none or under 3 h of it is inside). Prefix AFTER keeps it off the boards (fc_note()). Also on the California road pages' card, with an alert or without.
  Under a winter alert with no amount in the window (Loup Loup: "Heavy snow expected", chance 10%; Deadman Pass Oregon) the card now says "No / Little or no new snow forecast in these 12 hours". An alert is "around Meadows Drive" (Bennett),
  not "over" it: "over" stays for a summit, pass or hill (wa_alerts.where()).
  QA: 10 made-up forecasts, 6 places, 2 board notes; old/new builds on the same data: 48 pass and 7 road pages gain the line, nothing else changed but NWS's own updates; 36 local views at 320/390/1280: 0 overflow, 0 errors. ODOT and Idaho reports missing (no keys here).
  Live 20:44Z (20 min after the push, it waited for the run before): 93 pages 200, 55 carry the line, 24 live views clean.
- Q38 FIXED 2026-12-19 (21d39ca, 24f9ff6): LIVE DEFECT, OUR ERROR: A FALSE 'CLOSED' ON STEVENS PASS. From the 22:10Z check to the deploy at ~22:30Z (about 20 minutes) the Stevens page, the home and Washington boards and US 2's camera list said 'Closed' while the pass was open. WSDOT's report (1:58 PM PST) was
  'Compact snow and ice.' + a paragraph 'Advance Notice: Avalanche control planned for US 2 Stevens Pass on 12/20/2026 at 4:00am. Eastbound traffic will be stopped at milepost 59 (scenic) and westbound ... at milepost 64.5 ... generally takes from 30 minutes to 2 hours ...
  WSDOT will provide an update should an extended closure become necessary.' shuts_now() reads any 'closure' as one in force unless it plainly says less; a conditional one was not on that list. Now _IF is: 'should an ...', 'if', 'in case of', 'in the event of', 'unless'
  before the word, in the same part of the sentence. Not when it speaks of 'the/this/current closure' or 'remains closed' (then there is one).
  The notice itself was buried in the answer to 'Snow on the road?'. Now pass_report() takes it apart (_NOTICE: advance notice, avalanche/rock work planned, traffic will be or is stopped): 'notice' True, its words in 'note', the surface without it. Top of the page
  'WSDOT pass report, notice: ...', board 'WSDOT notice: ...' (first sentence), 'Is it open?' = 'No closure reported' before its start, 'See WSDOT's report' from its start (or when it gives no date), and it leaves the top and the board 6 h after its start (notice_when()).
  History: the rows we saved as 'Closed' are read as what WSDOT said (one-time repair, only when the saved words are that notice), so 'Last 24 hours' and 'Changed' don't quote a closure WSDOT never reported.
- Q38 FIXED 2026-12-20 (5149741, live 00:30Z): HOW WSDOT'S PASS REPORTS ARE READ, before avalanche control at Stevens Pass (4 AM PST Sunday). No live page was wrong. 14 of 57 rehearsed report texts were misread; among them words WSDOT has really used
  (City of Leavenworth's copy of a WSDOT alert on a 1 March closure, KPQ 2017-02-28): 'An extended closure may become necessary' -> read as a closure in force, as the 12-19 error was. Now: a closure that 'may/could be(come) necessary/needed' is only possible (_IF);
  'is/are/remains closed' (_NOW) stands, whatever the rest of the sentence expects ('An extended closure is expected, US 2 is closed between ...'), only its own part between commas can take it back; after 'US 2 will close at 9 a.m.' a sentence on 'the closure' or 'will be closed' is
  still the one to come (_first_shut()); a closure that has been lifted or has ended is over (_OVER); the direction is read from every sentence that closes the road, so 'Eastbound is closed at milepost 59. Westbound is closed at milepost 64.5' is 'Closed', not 'Closed eastbound' (_ways());
  'will close at ...' is a notice at the top and on the board, not part of 'Snow on the road?' (_gives_notice()). Not changed: while WSDOT only says 'traffic is stopped', the status mark stays the road surface, the notice stands under it, and 'Is it open?' says 'See WSDOT's report'.
  Old and new code on the same feeds: 93 pages identical; of the 16 live WSDOT reports only Chinook's reads differently (its two directions; not one of our pages).
- Q38 FIXED 2026-12-20 (f75fb1e, live ~02:29Z): LIVE DEFECT, OUR ERROR: 'NO CURRENT REPORT' ON BOZEMAN PASS DURING A SEVERE-DRIVING REPORT. MDT marked I-90 'severe_driving_conditions,reduced_vis' from Bear Canyon over Bozeman Pass (sections 10467, 11464, 10468, 11465);
  we knew only 'severe_driving' from its map legend, and mdt_status() dropped any other code, so the page and the boards said 'No current report. Last one, seen 6:11 PM MST: Wet' from the 01:26Z check or a little later to ~02:29Z (about an hour). The I-90 page had the words but not in its headline;
  the Montana page counted them as 'wording we can't place'. Now mdt_word() reads the real code, never drops one (prints it in the log), mdt_level() makes severe driving conditions red (MDT's legend puts them above snow) and an unknown word amber. Headline on the pass, I-90, the boards, the Montana and camera pages.
  'Severe ...' on the road up shows also when the pass itself has snow (next_worse()). The hour of wrong rows is left out of 'Last 24 hours' (one-time repair in build_site.main).
- Q38 FIXED 2026-12-20 (3e078a2): UNKNOWN ROAD WORDS WERE GREEN. classify() ended with 'any road text -> Clear road', so 'Impassable', 'Travel not advised', 'Hazardous driving' or WSDOT's 'Reports have ended for this season' would have been a green 'Clear road' for every agency. No live page had such words.
  Now green needs a good word (GOOD_WORDS), 'unknown' and 'reports have ended' give 'No current report' (NOT_SAID), harsh words are red (HARSH_WORDS), anything else amber, with the agency's own words as the headline (odd_label(); over 45 characters: 'Take care: read the report').
- Q38 FIXED 2026-12-20 (bdd67a3): OUR ERROR, A CLOSURE WE DID NOT READ, found while rehearsing the Oregon storm (warnings from 4 AM PST Sunday). ODOT marks a closure with an impact number; our list had 4 'Closure' and 5 'Seasonal Closure', not 8 'Closure with Detour'. ODOT's two crash
  closures in our 12-18 discovery listing were both an 8 ('A crash has closed the road. Follow detour.', US 20 at Corvallis and OR 194: neither is on a page). On a pass the page would have said 'No closure reported ... its incident list has no closure on US 26 between Sandy and ...' with the crash listed
  further down as 'closure with Detour'. Whether one was live on a pass or road page between 12-18 and 12-20 is not known (the archive needs a token the operator does not have).
  Now: closes() = 4, 5, 8, or an impact whose name says closure (not of a lane, ramp or shoulder) when the number is new to us; ODOT's API has no list of impacts (2, 3, 6 and 9 not seen). 'Has closed the road / highway / all lanes' counts as the words of a closure in every state (says_shut): without the agency's
  mark it is quoted under 'Is it open?', never the headline. A closure that ODOT marks on the crossing street alone (US 20 at OR 99W) is quoted, never the headline (slim() keeps 'cross-street-only').
  Idaho 511: every event that named a ramp was left out; a full closure of the highway that names a ramp as its end ('from Mullan on-ramp to Montana State Line') stays. Ramps themselves are still left out.
  Checked for the same gap, none found: Caltrans lane closures (6 districts, 6 closure types), NDDOT alerts (7 rows, none a closure).
  QA: tests/odot_incidents.py 22/22 (old code 12 of the first 21), tests/idaho_events.py 9/9, the 3 older tests; old/new builds on the same feeds differ only in NWS's own updates; a made-up storm (2 crash closures, a fallen tree, I-90 at Lookout) built in full with old and new code; 36 views at 320/390/1280: 0 overflow, 0 errors.
- Q38 SHIPPED 2026-12-20 (d24cb47): A NOTICE THAT LEFT THE REPORT BEFORE ITS TIME. WSDOT's pass report for Stevens announced avalanche control (traffic stopped at MP 59 and 64.5) for 4 AM PST Sunday; its report of 9:14 PM PST has only 'Compact snow and ice' (checked in WSDOT's public layer too, 06:18Z; no avalanche row on its alert list). It gives no reason, so it can be cancelled or just left out by the next shift. Our page dropped it without a word.
  Now: wa_alerts.dropped_notice() reads the notice from our 24 h history (text cut at 200 characters, so only its first sentence with the date and time is quoted) and shows 'Until our 9:11 PM check WSDOT's pass report gave notice: "...". WSDOT's newest report no longer has it and gives no reason: check WSDOT before you go.' At the top, on the boards and in 'Is it open?'. Never called cancelled.
  It goes 2 h after the planned start, or at once when WSDOT says anything new on it (avalanche, notice, cancel, postpone, traffic stopped), closes the pass or lists an avalanche alert; a notice that goes after its start is done and shows nothing; one without a date and time is not kept.
  Not done: /roads/i-90-washington/ (Snoqualmie's notices) shows only what the report says now.
  QA: tests/wa_dropped_notice.py 14/14, the 5 older tests; old/new builds with the same made-up Stevens history differ only there (and in Caltrans's list time); 18 local + 18 live views at 320/390/1280: 0 overflow, 0 errors.
- Q41 SHIPPED 2026-12-20 (18ca1de, 6564fba, live 08:44Z): LINKS AND SITEMAP DATES, because Google hardly reads our pages again (numbers in QUEUE Q41 and OWNER D43).
  Links: wider_html() on pass pages ('More road reports and cameras near <pass>': the road pages whose corridors.json `related` lists the pass, with status, then the state's camera page), other_roads_html() on road pages, cams_line() under the state headings on the home board. Pass pages are now written
  after the road and camera pages, so the statuses agree. Pages with a link to them, before -> after: I-80 California 3 -> 11, I-90 Washington 3 -> 5, the camera pages 1 -> 10 to 16, North Dakota's hub 3 -> 3.
  Dates: scripts/lastmod.py. A page's date moves when its frame (title, description, h1, links to our pages; numbers left out), its official status, or a page it lists changes; not for new pictures, clock times or NWS's texts, nor when a report does not load. Memory keep/lastmod.json in the Actions cache; a lost cache dates every page 'now' once.
  Also (P3 closed): I-90 and I-82 Washington quote a rule for both directions once.
  QA: tests/lastmod.py 12/12, the 6 older tests; old/new builds on the same data differ on 66 pages, all expected; two real collects minutes apart moved 1 date, for a camera count in a description (then left out); Playwright 57 local + 27 live views at 320/390/1280: 0 overflow, 0 errors.
- Q38 SHIPPED 2026-12-20 (a88c679): WHERE THE CHAIN CONTROLS ARE. Found by building the site with a made-up Sierra storm: the home and California rows said 'Chain controls R-2, 36 Caltrans checkpoints' (one checkpoint or thirty?), and Highway 89, closed at Monitor Pass all winter, would have said only
  'Closed at Monitor Pass' with chain controls at 31 of its other checkpoints. Now cc_spread(): 'Chain controls at 31 of 50 Caltrans checkpoints, strictest R-2: required, except all-wheel drive with snow tires'; one or two places are named; a rule the headline names is not said twice. Same words in the road links and on the camera page.
  A pass with a closed checkpoint says 'Closed to traffic.' before the chain rule (it was sorted by letter). A checkpoint that starts with a number but not with miles reads 'at 20/80 Junction'.
  QA: tests/caltrans_spread.py 16/16, the 7 older tests; old/new builds on the same quiet feeds are equal but for Caltrans's list time (2 pages), in the made-up storm they differ on 17 California-related pages only; Playwright 60 local views at 320/390/1280: 0 overflow, 0 errors.
- Q38, 2026-12-20 12:17Z run (2cdcbe9): a direction blocked without the closed flag.
  Found on the live Satus page at 12:17Z: WSDOT's alert of 3:53 AM PST, 'Disabled vehicle on US 97 blocking northbound lanes at milepost 27 near Ski Lodge Road beginning at 3:26 am ...' (type Incident, RoadClosedFlag 0), stood under the status, but 'Is Satus Pass
  open?' said 'No closure reported ... its alert list ... has none on US 97', and the home and Washington boards did not mention it. Cause: says_shut() knew 'is closed / blocked' and 'all lanes ... blocked', not WSDOT's own '... blocking northbound lanes'.
  Now lanes_blocked(): blocking / blocks / blocked + all lanes, both directions, a named direction's lanes, the road; and 'northbound lanes blocked'. Not: the right lane, two lanes, a ramp, a shoulder, 'partially', 'not', 'no longer', or a text that says it cleared or reopened.
  The answer is 'See WSDOT's alert' with the quote, never a 'Closed' headline: WSDOT did not flag it. blocked_now(): the same alert on the board rows of passes and road pages (Washington, Oregon, Idaho, North Dakota), only while the agency touched it in the last 48 h and it is not planned work.
  QA: tests/wa_blocked_lanes.py 30/30 (new), the 8 older tests; old and new rules differ on 1 of 94 texts (today's WSDOT list + our notes): this one. Old/new builds on the same feeds differ on Satus, home and Washington, else only NWS's own updates. A made-up 'blocking both directions' on I-90 built in full.
  24 local and 18 live views at 320/390/1280: 0 overflow, 0 errors.
