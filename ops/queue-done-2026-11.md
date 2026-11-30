# Queue items done or folded in (moved out of ops/QUEUE.md on 2026-11-30 to keep the queue short; verbatim)

Monitoring that continues automatically: Q18 drift (daily, drift.yml), Q14 storm mode (read_cams), Q19 per-class metrics
(bakeoff/student reports). Grep here for past decisions; do not edit.

00. **Q16 Expansion sprint (D10, owner 2026-11-28): ~60 pass pages by 2026-11-30.** 30 live after the MT batch (2026-11-28 18:50Z: Bozeman, Homestake, MacDonald, Rogers, Kings Hill, Raynolds + /states/montana/; elevation = USGS 3DEP where the MDT segment crosses the USGS GNIS gap, checked against MDT RWIS station elevation where the station is within 0.6 km). MT left: Elk Park (GNIS gap 6.8 km from I-15), Evaro Hill (no GNIS gap), Marias (no MDT camera); Norris Hill, Lewistown Divide, Judith Gap, Greenough Hill have MDT RWIS cameras but no GNIS gap (no consistent elevation source); Chief Joseph and Pipestone have no MDT camera. 38 live after the Idaho batch (2026-11-28 19:40Z: Lewiston Hill, Horseshoe Bend Hill, Malad, Sweetzer, Pine Creek, Fish Creek, Georgetown, Geneva; Idaho 511 mountainpasses feed elevation, camera-site elevation within 50 ft; winter-road segment on the same highway at 0.0 km, Lewiston Hill currently "No Report" so it shows unknown). ID left: Border Summit, Willow Creek Summit, Holbrook, Highland Valley, Midvale Hill (cameras + segments, lower demand); Emigration (camera site 6,441 ft vs pass 7,413), Gilmore (168 ft gap); Galena, Banner, Targee, Bannock (no camera within 6 km). 46 live after the Oregon batch (2026-11-28 20:50Z: Sexton Summit, Stage Road Pass, Canyon Creek Pass, Bennett Pass, Ochoco Pass, Battle Mountain Summit, Tombstone Pass, Stinkingwater Pass; USGS GNIS gap point + 3DEP elevation, within 32 ft of the elevation on ODOT's camera overlay; ODOT road-weather report on the same highway within 2 km; Bennett/Ochoco/Tombstone one camera each). OR left: Hayes Hill US 199 (3DEP at GNIS gap 1,895 ft vs camera 1,600 ft), Drinkwater (camera 4.7 km off, no report within 10 km), Dixie, Blue Mountain Summit, Ritter Butte, Beech Creek, Smith Hill (no camera within 8 km). Iowa shipped 2026-11-28 21:40Z (D13): /states/iowa/ + /roads/i-80-iowa/ + /roads/i-35-iowa/ (config/corridors.json; Iowa DOT winterDriving segments from 511ia.org CARS GraphQL, 16 per route, wording as published; 6 camera stills each, verified current JPEGs; I-35 MM 52 skipped: 404, MM 54 skipped: overlay shows IA 5). Iowa left: closures/crash layer (only road conditions now), "Seasonal roadway conditions" is the only wording seen so far, so check iowa_level mapping in the first Iowa storm. 51 live after the Caltrans batch (2026-11-28 23:45Z, 6ff0a49: Black Butte Summit I-5, Snowmans Hill Summit SR 89, Hatchet Mountain Pass SR 299, Fredonyer Pass SR 36 (D2), Brockway Summit SR 267 (D3); GNIS gap + 3DEP elevation, Caltrans camera elevation within 41 ft except Fredonyer, where Caltrans's camera field says 5,627 but 3DEP at that camera, 80 m from the gap, says 5,750; chain controls within 5-8 km). CA left: Cedar Pass SR 299 (camera 1.6 km off, 320 ft below), Oregon Mountain (120 ft), Buckhorn (camera 3 km, 570 ft below), Cajon (sign 4,190 vs 3DEP 4,261), San Gorgonio (GNIS gap not on I-10 summit); Yuba, Carson, Luther, Walker, Dead Horse, Emigrant Gap, Etna (no in-service camera within 4 km). 53 live after the WSDOT batch (2026-11-29 ~00:40Z, 8efcdfe: Manastash Ridge I-82, Wauconda Pass SR 20; coordinates and elevation from WSDOT's pass report, 3DEP there within 3 ft; one camera each, Wauconda 0.3 km/29 ft below, Manastash WSDOT's 'Upper Manastash Ridge' camera 1.5 km/240 ft below). discover.py now lists WSDOT Traveler API passes and cameras (fd52c5a): its 1,635-camera list has nothing within 12 km of Cayuse, Chinook, Crystal-Greenwater, Mt. Baker Hwy, North Cascades Hwy or Disautel, so WA is done until cameras appear. Skipped Tiger Mountain SR 18 (WSDOT 'Reports have ended for this season' would classify as clear: fix classify() first if ever added). 57 live after the Idaho leftovers batch (2026-11-29 ~01:30Z, 6ff5e9c: Border Summit US 30, Willow Creek Summit US 93, Highland Valley Summit ID 21, Midvale Hill US 95; Idaho 511 feed elevation, ITD camera overlay within 2-12 ft; winter-road segment at 0.0 km). Skipped Holbrook SH 38 (camera overlay 4,784 ft vs pass 5,823), Nevada Line Pass US 93 (camera is 'Jackpot', ITD-only name), Cat Creek (camera 3.9 km off), White Bird Hill (camera offline, site relocation); Idaho is done until cameras appear. Big Bear road page shipped 2026-11-29 ~02:40Z (10bce15): /roads/big-bear/, every in-service Caltrans D8 chain-control checkpoint on SR 330, SR 18, SR 38, SR 138 Cleghorn-Crestline (57), wording as published, grouped by route with the full list collapsible; only Caltrans cameras on those climbs are SR 18 Lake Gregory and SR 138 N/O SR 18 (Crestline; Caltrans has none at Big Bear Lake); NWS forecast at the SR 18 Pine Knot Ave checkpoint; listed on home + /states/california/. 59 live after MT batch 2 (2026-11-29 ~06:40Z, 89d5dab: Big Hole Pass S-278, Flesher Pass S-279; route name as MDT's own RWIS feed writes it (S-278/S-279), secondary-route oval shield; GNIS gap snapped to the MDT segment, 3DEP 7,381 / 6,132 ft vs RWIS station 7,400 / 6,140; 2 RWIS road views each). Lake Tahoe road page shipped 2026-11-29 ~07:25Z (e60fc88): /roads/lake-tahoe/, every in-service Caltrans D3 chain-control checkpoint on I-80 (Applegate to Mogul), US 50 (Placerville to Meyers), SR 89 (Luther Pass to Truckee), SR 28, SR 267 (78 after merging Caltrans's doubled '...a' rows, worse status wins); checkpoints now sorted by milepost (postmile restarts at county lines); 4 Caltrans cameras on the CA shore (Meyers, Ski Run, Tahoe City, Kings Beach); NDOT roads named as not covered. Demand (DataForSEO 2026-11-26): tahoe road conditions 2,400/mo, chain requirements tahoe 210. Wrightwood/Idyllwild have no demand data: skip until a batch shows it. US 395 Eastern Sierra road page shipped 2026-11-29 ~08:30Z (a642733): /roads/us-395-eastern-sierra/, every in-service Caltrans D9 checkpoint on US 395 (64, Johannesburg to the Nevada line) and SR 203 Mammoth (9); road pages now keep only the area's district (US 395 also runs through D2: 14 Modoc/Lassen rows were leaking in) and strip D9's '_ _ _ (10)1' name padding; 6 D9 cameras not on the Deadman/Conway pages (Coso, Lone Pine, Tom's Place, Crowley Lake, SR 203 Mammoth Lakes, Sonora Junction); NWS at the SR 203 exit; links Deadman/Conway (DataForSEO 2026-11-26: highway 395 road conditions 3,600/mo, mammoth road conditions 1,000). Caltrans road pages left: none with demand data; Q16 continues only with a new batch source or demand receipt.
   Alternate runs: a batch of up to 8 passes (one feed per run), then a Q6 student-v0 step, then a batch again. Order by
   weak official pages and demand: (1) Montana under D7a, then Iowa under D13 (/states/iowa/ with I-80 and I-35 corridor
   pages, CARS 511 cameras and road conditions) (Bozeman, Homestake, MacDonald, Rogers, Marias, Kings Hill, Evaro
   Hill, plus MT side of Lookout/Lost Trail/Monida if not shared) with a /states/montana/ hub; (2) Idaho 511 (Galena,
   Banner, Malad, Pine Creek, Sweetzer, Johnson Creek or others with a camera within 3 km and a winter-road segment);
   (3) Oregon TripCheck (Sexton, Bennett Pass OR 35, Ochoco, Battle Mountain, Dixie, Tombstone, Blue Mountain summit);
   (4) Caltrans (Cajon/I-15 once the summit elevation has one consistent source, Kingvale/Emigrant Gap, Spooner-side SR 28,
   US 395 Sherwin once elevation is settled, Big Bear SR 18/330 as a road page, Mount Shasta I-5 Black Butte Summit);
   (5) WSDOT (Mt. Baker Hwy, Wauconda, Disautel). Per pass: "official_url" = the agency's page for that pass when one exists (WSDOT has them), elevation and coordinates from one consistent source (skip and
   note when sources disagree), 2 cameras that fetch, status source checked, page built and Playwright-checked. Skip a pass
   rather than guess. New passes get camera readings automatically (D11).
00c. **Q17 Camera thumbnails in the 24 h timeline (owner 2026-11-29: "only if it will be a neat design").** SHIPPED 2026-11-29
   ~03:40Z (06b0a8e): read_cams saves a 240 px copy of each read image (HF thumbs/, one commit per run); build_site downloads
   only the pictures behind the 6 newest camera runs per pass (hf_hub_download per file, not snapshot_download: the repo tree is
   huge) and serves them at /cams/<slug>/past/. Design review (subagent): SHIP after P1 "time first in every row" (fixed: time,
   then picture under it; phones: time line, picture left of the reading). Pictures appear as new readings land (older readings
   have none). Daylight check 2026-11-29 15:45Z: 36 of 59 pass pages show 1 thumbnail (15:12Z readings), 240x135, ~8.6 KB, 200, alt text with time. Left: P3 idea "Our reading, not official" not done.
   Original spec: each camera
   item in the history list ("12:30 PM, Cameras: bare lanes") gets the image it was read from: read_cams.py saves a 240 px
   JPEG (~8 KB) per reading to HF thumbs/<UTC date>/<pass>/<HHMM>-<cam>.jpg; build_site pulls the last 24 h of thumbs
   once per run (one snapshot_download, allow_patterns for today and yesterday) and publishes them under
   /cams/<slug>/past/. Design: a 96 px rounded thumbnail at the left of the camera item, time under it; tap opens the
   240 px image; at most 6 per page, lazy-loaded; no thumbnails on the strip itself. Credit line unchanged (agency images,
   unmodified, mirrored, which ODOT requires). Needs the design review (first phone screen, hierarchy, polish) and the
   390/1280 Playwright check; skip it if it clutters the page.
00d. **Q18 Drift check against good official reports (owner 2026-11-29: "use such good ones to make sure our system doesn't
   drift or read too different").** SHIPPED 2026-11-29 ~09:40Z (c798030, 0ad1ed1): scripts/drift.py + drift.yml (daily 03:20Z
   cron, or push ops/drift-request.json) writes docs/bakeoff/drift-<YYYY-MM>.md, rolling 7 days, aggregates only; WSDOT, ODOT
   and Idaho reports carry an updated time (MDT and Caltrans don't: "all pairs" only). Road wording -> bare / snow / partial
   ("in places", "patches", scored apart) / skip (frost only, chain controls, no report). First report 09:35Z: 208 confident
   readings, 56 fresh pairs, 42/44 (95%) agree on fresh firm pairs, both misses Pine Creek Pass (we bare / Idaho snow);
   no flags. Left: each run after the daily report, copy any Flags line to OWNER.md; look at Pine Creek if it repeats
   (segment vs camera spot); lead time needs a storm on a WSDOT/ODOT/Idaho pass. Original spec: WSDOT's reports are frequent and specific, so use them as a reference. Daily job
   (scripts/drift.py, run from the labeling workflow or its own, reads HF readings/ and status/): pair each confident
   reading (k >= 0.7) with the official report for the same pass at the same check, only when that report was updated
   <= 2 h before. Map report to lanes: "bare and dry/bare and wet/wet" = bare; "snow", "ice", "compact", "slush",
   "packed" = snow; anything else = skip. Per pass and per camera: agreement %, "we say snow / report bare", "we say bare /
   report snow", and minutes the camera change led or trailed the report change. Write aggregates only to
   docs/bakeoff/drift-<YYYY-MM>.md (rolling 7 days). Flag in ops/OWNER.md when agreement on fresh reports is < 85% over 3
   days for any pass, or one camera is the outlier (bad angle, lens). Remember the report covers the whole pass and cameras
   one spot: "snow in places" vs one bare camera is not an error; report those separately. Also extend to ODOT/Idaho/MDT
   where reports carry an updated time. Agreeing pairs become extra checks for the student model (Q6), not labels.
00e. **Q19 Measure snow, not accuracy (owner 2026-11-30: "accuracy might not be the right measure ... we should get similar
   performance in snow category").** Every model report (student, Sonnet prompts, storm checks, drift) shows per-class
   precision and recall for snow and for bare, plus the confusion table, not one accuracy number. Owner's 100 (day+twilight,
   owner sure: 20 snow, 53 bare), computed 2026-11-30 by Claude in chat: Sonnet v4 at the live gate (k>=0.7) has snow
   precision 3/3 but snow RECALL 3/20 (15%): the gate answers almost only bare images, so the 98% headline hid that we show
   "can't tell" for most snow. Without the gate: snow precision 19/30, recall 19/20; bare at k>=0.7 is 36/37. Opus alone: snow
   17/22 precision, 17/20 recall; Sonnet and Opus agreeing on snow: 17/21, 17/20. Student gate: match Sonnet's snow precision
   AND recall on the owner's sets, not just accuracy. Owner's Teton storm set (98) is the next snow test set; 20 snow images
   is too few (one image = 5 points). Display change proposed to owner (asymmetric: bare needs k>=0.7; snow shown from k>=0.5
   worded "Cameras may show snow on the lanes" unless k>=0.7 or Opus agrees); do it only after a yes.
   Student report SHIPPED 2026-11-30 02:25Z (engine 63986bf): per-class snow/bare precision + recall per gate and confusion tables
   (truth x snow/bare/can't-tell) on both test sets; recall counts can't-tell as a miss. Student at gate 0.9 on the owner's 100:
   snow 16/20 precision, 16/20 recall (Sonnet live gate 3/3, 3/20). drift.py + storm_report.py SHIPPED 2026-11-30 03:45Z (a47bc89): drift pairs every reading (any k) with the official report and adds snow/bare precision + recall at k>=0.7 / 0.5 / no gate and the confusion table; storm report adds the same with the Opus re-read as reference (shows on the next storm; Teton report not re-run, so its owner-set section stays). First drift report (3c22395, 7 days, 408 firm pairs): fresh pairs at the live gate snow precision 4/4, recall 4/8, bare 108/110, 108/123; all pairs (incl. MDT/stale) snow 7/9, recall 7/26 (27%); at k>=0.5 all-pairs snow recall 15/26 but precision 15/39 (38%; fresh 6/8): evidence against showing snow from k>=0.5 without Opus agreement. bakeoff.py SHIPPED 2026-11-30 05:45Z: humantest reports add the per-class table per prompt (owner's answer as truth, day+twilight, gates 0.7 live / 0.6 / 0.5 / none + live-gate confusion); label reports add it with the Opus audit as reference (labelled not ground truth). Shows on the next label installment / re-test; old reports not re-run. TETON STORM SET 2026-11-30 04:45Z (owner answered all 98: day+twilight 61 snow, 0 bare; night 19 snow, 17 can't tell): Sonnet v4 day+twilight snow recall 61/61 with no gate, 33/61 at k>=0.6, 10/61 (16%) at the live gate k>=0.7; night 15/19. Opus v4 48/60 (says bare on 12; worse than Sonnet in snow), 22/23 at k>=0.7. No bare images, so precision comes from the owner's 100 and drift (k>=0.5 alone: 38% precision). Readings are right in storms, the k gate hides them. Revised proposal to owner: show snow when Sonnet k>=0.7 OR Sonnet and Opus both say snow (Opus re-read on every Sonnet snow call under 0.7); est. storm recall ~48/61, calm-day precision 17/21 (owner's 100). Student on the same set (06:35Z, see 00b): 51/61 at 0.7 when trained with Teton labels, 9/61 (52 called bare) without: Sonnet stays the storm reader.
0b. **Q13 Claude readings on the top 5 passes (D9).** SHIPPED 2026-11-28 ~11:40Z by Claude in chat (scripts/read_cams.py in collect.yml;
   pass page "What the cameras show" + per-camera caption line). "Cameras" row in the 24 h history shipped 2026-11-28 12:40Z (b6c4317;
   shows once readings exist in the window). Readings accruing: Teton read 14:15Z (first light). Left:
   10% Opus audit of live readings (~$1/month); review owner's second-look answers when he finishes. Owner check compared 2026-11-28 08:00Z (review/2026-11-28/report.md):
   Sonnet 88% day (52/59 sure), 86% twilight, 50% night; misses the 90% bar by ~1 image. Main error: snow beside the road
   read as snow on the lanes (Sonnet 10/53, Opus 10/53, Haiku 38/53). Sample oversampled model-snowy images, so real rates
   are lower. Re-test 08:30Z (docs/bakeoff/2026-11-28-humantest.md, $0.39): prompt v3 made it WORSE (day 78%, roadside trap
   40%); v2 day 81%. But v2 with a confidence gate (show only k>=0.7, else "can't tell") was right 45/46 (98%) on day+
   twilight, zero false snow, answering 63%. Gate chosen on the same 73 images: confirm on fresh images via a 10% Opus audit.
   Training labels: use k>=0.7 or Opus-audited only. v4 (owner's method: center line first) 11:00Z, $0.21: day 81%, day+twilight 83%, k>=0.7 39/40; same as v2. Center line
   itself is a strong signal (visible -> person bare 36/39; hidden -> person snow 11/12) but a cl rule adds nothing over s.
   Prompt wording is not the lever. Owner is doing a second look on the disagreements (artifact "you vs the models").
   Waiting on owner: go live with v2 or v4 + k>=0.7 gate (OWNER.md D9).
   Low-confidence rule (owner 2026-11-28 16:53 IST: no carry-forward; searchers are often hours away): the current answer is
   only a confident reading from the latest image (either camera), else "Can't tell from cameras right now" plus a small
   "Last clear look: <time>, <reading>". Add a trend line for drivers arriving later: snow seen falling (since when), lanes
   getting worse/better over the last 3 h (from confident readings only), next to the NWS tonight/tomorrow periods. If Sonnet agrees ≥90% on lane snow in daylight: pick the 5 passes by search
   demand (likely Snoqualmie, Stevens, Donner, Lookout, Santiam; check docs/research), add an hourly reading job (Batch not
   needed at this size), store readings in HF readings/, and show on pass pages: per camera "Our reading: snow on lanes /
   bare / can't tell (too dark)" with time and confidence; a pass-level "Cameras show" line beside the official verdict;
   a third row "Cameras" in the 24 h history; a flag when cameras disagree with an official report ≥2 h old. Label every
   reading "our reading, not an official report". Spend ledger in docs/bakeoff/label-ledger.json, D9 ≤$15/month.

0c. **Q14 Storm check (owner 2026-11-28: "check the quality during / after a storm").** Part (1) SHIPPED 2026-11-28 16:21Z
   (1a34153): read_cams.py storm mode (NWS Winter Storm Warning / Winter Weather Advisory / Blizzard / Ice Storm alert at the
   pass point, or gridpoint snowfall >= 2 in in 24 h; on for 12 h after the last trigger) gives every reading an Opus v4
   re-read in HF readings/audit-<date>.jsonl ("why": "storm"); windows in readings/storms.json; routine ~10% audit ("why":
   "audit", Q13) only while month spend is under pace (D11 $40 cap). Live: run 46167545830 6 Opus re-reads $0.069. FIRST STORM: Teton Pass, Winter Storm Warning until 11:00 MST
   2026-11-28 -> storm mode to ~06:00Z 11-29 (only daylight readings, so ~00:30Z). Report SHIPPED 2026-11-29 04:20Z (a5e1635): scripts/storm_report.py + storm.yml, trigger = push ops/storm-request.json {"pass", "export", bump "requested"}; writes docs/bakeoff/storm-<date>-<pass>.md (aggregates) and, only once a window is closed, the 100-image owner set review/storm-<date>-<pass>/ (no model readings). First run (window still open): Teton 16 readings, only 2/16 (12%) answered at k>=0.7, Sonnet vs Opus lanes 13/16 (81%; Sonnet snow/Opus bare 3), snow falling agrees 5/16; Teton has NO official report (WYDOT "No current report" all 46 checks), so lead time needs a pass with a report. Last trigger was 17:08Z, so the window closes 05:08Z 11-29. FINAL 2026-11-29 05:17Z (5e63038, run 46228517621): window closed 05:08Z, same numbers (16 readings, 2/16 answered, 81% Sonnet vs Opus), WYDOT "No current report" 49/49 checks; owner set review/storm-2026-11-28-teton-pass/ has 98 images (day 52, twilight 10, night 36; 16 are images we read; no model readings in it). Left: owner answers the set (Claude in chat builds the check page), then compare to Sonnet/Opus; next storm should be on a pass with an official report (WSDOT/ODOT/Idaho) for lead time. Original spec:
   Event-triggered: when NWS has a Winter
   Storm Warning/Advisory, or forecasts >= 2 in of snow, for a pass with readings, then during the storm and the 12 h after:
   (1) every reading also gets an Opus re-read (counts in D9 <= $15/month); (2) report per pass: Sonnet vs Opus agreement,
   share answered at k >= 0.7, and lead time = when cameras first showed snow/bare vs when the official report changed (from
   status/ history); (3) export a 100-image storm review set (review_export.py, light-balanced) and tell the owner it is ready;
   Claude in chat builds the owner check page. Write docs/bakeoff/storm-<date>.md (aggregates only).
0d. **Q15 Driver outlook from the forecast (owner 2026-11-28: "incorporate weather predictions").** SHIPPED 2026-11-29 (377f16c) on all
   pass pages: "Next 12 hours" card under the camera reading (design system 5c; neutral rule, not a status colour): label = NWS alert,
   else new snow (under 1 in / about N in, start), else freezing rain, else 32F crossing, else chance of rain (snow level above the
   pass) or "little or no new snow"; lines for the rest (chance, snow level vs pass elevation when chance >= 30%, 32F crossing);
   "NWS forecast for this spot, updated {time}", hidden when gridpoint data is missing or > 12 h old. Gridpoint values are single
   numbers (no ranges), shown as "about N in". Road pages SHIPPED 2026-11-29 ~11:45Z (873a068): Big Bear, Lake Tahoe, US 395 get the card after the verdict, "Next 12 hours at <spot>" at the
   config forecast point (elevation USGS 3DEP, fc.elev_ft/spot); Iowa corridors skipped (one NWS point can't stand for ~300 mi; Iowa DOT's
   per-segment 6 h forecast already shows). Home board SHIPPED 2026-11-29 ~12:25Z (b28384a): pass rows on home and hubs add a plain note when the card has an NWS alert, new snow or freezing rain ("NWS forecast: under 1 in of new snow in the next 12 h, starting around 10 AM" / "NWS Wind Advisory until 1 PM Mon"), intro "NWS alerts, snow or freezing rain in the next 12 hours at N passes"; calm rows add nothing (first build: 7 of 59). Road-area rows SHIPPED 2026-11-29 ~13:50Z (06267e3): Caltrans road-area rows (Big Bear, Tahoe, US 395) get the same note from their card; intro says "at N passes and M road areas" (Iowa rows: no card, no note). Left: check the wording in the first real snow forecast. Q14 already uses NWS alerts/snowfall for storm mode (read_cams.storm_trigger).
   Original ask: pages show the NWS text
   forecast but don't use it. Add a "Next 12 hours" line in the camera block and the verdict area, from NWS gridpoint data
   (snowfallAmount, snowLevel vs pass elevation, temperature crossing 32F, probabilityOfPrecipitation) and active NWS alerts for
   the point: e.g. "Forecast: 3-5 in of snow after 4 PM; below freezing tonight, wet roads may ice." Labeled "NWS forecast", with
   time; never changes the official answer or the camera reading; no invented numbers (show NWS ranges as given). Also feeds Q14.
1. **Q1 Labeling bake-off.** Done 2026-11-28 01:08Z: docs/bakeoff/decision.md (Sonnet labels; Haiku 18% false snow;
   collapsed road surface Sonnet 93% vs Opus). D2 spent $6.80 of $10. Follow-up lives in Q6.
2. **Q3 Pass page answers.** Shipped 2026-11-27 (a1a832a): answers block (Open? / Chains? / Snow on the road?) from official
   wording only, tonight/tomorrow/weekend NWS periods with snow totals, facts block, new titles. Live on all 18 pages
   12:30Z (OR/ID verified). (a) stale reports shipped 2026-11-27 14:35Z: reports ≥12 h old flagged on verdict and board.
   Left: (b) FAQ only where an official source answers; (c) "typical closures" fact only with a source per pass.
3. **Q4 History.** Shipped 2026-11-27: per-run official status rows in HF `status/<UTC date>.jsonl` (baa1f9a); pass pages show
   "Last 24 hours" (verified accruing 18:18Z: 108 rows loaded, section live on all pages); home board notes each pass whose report
   changed in 24 h plus an "N passes changed" line (7422dcc). Left: none; reopen only for a defect.
5. **Q6 Student model plan.** Q1 done. Write prompt `pass-v2` (decision.md item 2) and the training plan in cam-conditions-engine (CLIP/SigLIP embeddings + heads vs
   small CNN; unseen-camera eval; 81.5% NYSDOT bar, target ≥90% daylight) and a labeling job for ~5,000 images.
   Owner check 2026-11-28 changes the plan: Sonnet labels are ~83% right overall but 98% at k>=0.7, so train only on
   labels with k>=0.7 or Opus agreement; switch remaining label installments to prompt pass-v4 (adds center line, same
   accuracy); test every student model on the owner's 100 (review/2026-11-28) and report day/twilight agreement.
   Timeline (owner asked 2026-11-28): labels reach ~5,000 about Dec 1; first student Dec 1-3 in cam-conditions-engine on
   GitHub Actions CPU (frozen SigLIP-base embeddings + logistic heads for lanes / center line / snow falling; no GPU needed
   at this size); then 7 days shadow mode on the 5 reading passes (student and Sonnet both read, page still shows Sonnet).
   Switch when the student matches Sonnet on the owner's 100 and the Opus audit; then turn readings on for every pass
   (Sonnet for all 21+ passes would be ~$55/month, over D9; the student is ~free).
6. **Q7 Montana.** Folded into Q10.
