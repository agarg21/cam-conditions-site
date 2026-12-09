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
