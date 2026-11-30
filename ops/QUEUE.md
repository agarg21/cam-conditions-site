# Queue (top = next). Keep ≤15 items. Status: open | blocked (why) | NOT NOW.

00. **Q22 Storm display (D22 approved 2026-11-30).** SHIPPED 2026-11-30 14:27Z (56239f4) + bound 14:55Z (99279ea). NEXT: from
   tomorrow's docs/costs.md ("Opus unsure snow" column) check the added cost and how often pages show "Two of our readers agree";
   fold the owner's Teton check answers in when they land. Spec as approved: In read_cams: Opus re-reads a Sonnet reading only
   when Sonnet's k < 0.7 (storm mode included; confident Sonnet readings get no Opus). In build_site camread: show snow on the lanes
   when Sonnet k >= 0.7, or when Sonnet and Opus both say snow (wording "Cameras show snow on the lanes", note "two of our readers
   agree"); bare still needs Sonnet k >= 0.7 or the student (D21). Score it on the Teton set (expect ~48/61) and state the cost
   projection (D20) in the run note.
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
00f. **Q20 More US pages (owner 2026-11-30: "if there are some more opportunities in US, we should tap those").** open.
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
   Next for (a): I-80 California (Caltrans D3 chain controls, last in the demand order), I-90 Montana
   (blocked: MDT segment names/geometry URL unknown; road_condition_segments.geojson path 403s).
0. **Q6a Cheaper labels, then the labeling job (D8).** Test done 2026-11-28 (docs/bakeoff/decision.md "Q6a update"): prompt
   pass-v2 via Message Batches, Sonnet $1.89 per 1,000 (was $5.98); vs Opus v2 95% day / 93% twilight; 512 px saves nothing;
   no Haiku cascade (missed snow 2/31 vs 1/31). D2 closed at $8.97 of $10. Installment 1 done 03:04Z: 1,513 day+twilight
   labels, $3.55, Opus audit 95% (143/151); D8 ledger docs/bakeoff/label-ledger.json $3.55 of $40. Installment 2 done 22:34Z (docs/bakeoff/2026-11-28-label-2217Z.md): 1,000 labels, $2.61, Opus audit 90% (90/100), bare 785 / snow 177 / unknown 38; ledger $6.76 of $40, 2,513 images labelled. Left: one installment per
   day (push ops/bakeoff-request.json mode "label", same settings, bump "requested") until ~5,000 images; next when the
   unlabeled day+twilight pool is ≥1,000 (~1,500/day collected). Installment 3 done 2026-11-29 19:36Z (docs/bakeoff/2026-11-29-label.md, run 46300121936): 1,000 labels, $2.58, Opus audit 92% (92/100), bare 839 / snow 127 / unknown 34; ledger $9.33 of $40, 3,513 labelled; pool left ~2,739, so installment 4 is due 2026-11-30 (same settings). Installment 4 done 2026-11-30 00:37Z (docs/bakeoff/2026-11-30-label.md, favour_snow 0.5): 1,000 labels (572 hinted), $2.61, Opus audit 93%, bare 733 / snow 243 / unknown 24 (hinted official 32% snow, reading 68%, unhinted 6%); ledger $11.94 of $40, 4,513 labelled; pool was 4,754, so installment 5 is due 2026-12-01 (same settings). Label job now defaults to prompt pass-v4 (35eb012; "prompt": "v2" for the old one). Non-JPEG fix done 2026-11-28 04:25Z: the bad file was
   raw/2026-11-28/0002/blewett-pass/0.jpg; collect.py now saves only complete JPEGs (SOI + EOI), else `problem` in manifest.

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
3a. **Q12 Image archive policy (owner asked, 2026-11-28).** Plan WRITTEN 2026-11-29 14:40Z: docs/plan/archive.md. Finding: file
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
3. **Q4 History.** Shipped 2026-11-27: per-run official status rows in HF `status/<UTC date>.jsonl` (baa1f9a); pass pages show
   "Last 24 hours" (verified accruing 18:18Z: 108 rows loaded, section live on all pages); home board notes each pass whose report
   changed in 24 h plus an "N passes changed" line (7422dcc). Left: none; reopen only for a defect.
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
7. **Q8 Colorado.** blocked (waiting for CDOT reply to the 2026-11-27 request; owner reads hello@ mail).
8. **Q9 Search Console.** blocked (no API access from cloud; see OWNER open question once raised).

## NOT NOW
- B2B pilots/outreach: drafts allowed under D6 once readings work; sending is owner only. Paid ads. App.
