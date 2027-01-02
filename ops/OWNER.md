# Owner decisions and questions (Conditions Now)

## Approved
- D71 (2027-01-02 17:21Z, owner in chat: "Yes, let's build these today itself", asked as: build the pilots now, ahead of the state camera pages?) Three pilot sections, a few pages each, to see what gets traction: /views/ (Mt Rainier, Crater Lake, Yellowstone, Smoky Mountains, Yosemite firefall), /blooms/ (Death Valley, Anza-Borrego, Antelope Valley), /flower-farms/ (3 pages, tulips first). Sources: National Park Service webcams (public domain unless marked), NWS, iNaturalist counts (photos never shown; ask iNaturalist before any ads on those pages), Copernicus Sentinel-2 (credit line), farms' own sites (facts with a read date). Judge at 4 and 8 weeks in Search Console: keep a group with >= 100 clicks a month by week 8. = Q53.
- D66 (2026-12-30 01:44Z, owner in chat by voice) MileCheck: "we should understand what they are doing, what is working for them, and then we should replicate that very quickly". = Q48, docs/plan/full-camera-pages.md: full state camera pages for California, Ohio, Washington, Utah, in that order, ahead of other open work. The approach only, never their text, design or code. Loading an uncollected camera's image from the agency on tap is Claude's reading of the plan, not the owner's words: only where that agency's terms allow it, never Oregon; ask him if unclear. No new spend, sign-ups or outreach.
- D46 (2026-12-22 11:00Z, owner in chat) Minnesota: "yes lets do that": build MN now, before MnDOT replies (MnDOT asked 12-01, nudged 12-22). Keyless public IRIS camera list (data.dot.state.mn.us/iris/camera_pub) + 511mn road conditions; images unmodified, credited 'MnDOT' with a link, poll <= every 15 min, the MnDOT disclaimer on MN pages and /sources/, take pages down at once if MnDOT asks. Pages: /roads/i-94-minnesota/, /roads/i-35-minnesota/, /roads/i-90-minnesota/ + /states/minnesota/. Road pages get no readings ($0, D24). Sprint order: right after D39 Idaho. Never route around a block (as with Idaho). Same message: WYDOT details sent to Dalelynn Meyer 12-22 11:00Z in the email body (signatory Apoorva Garg, Owner, individual; POC hello@; owner's mailing address supplied by the owner, kept out of this public repo); 5F (IP) and 7E (good standing) questions open.
- D45 (2026-12-22 10:32Z, owner in chat) "Waiting on you or on other agencies -> do all these, you can do them, you have my consent"; "you can work in sprint mode to do them faster". Claude in chat: follow up with CDOT, MnDOT, WYDOT; ITD form (Claude fills it in the owner's Chrome; the robot check stays with the owner); WYDOT signatory = Apoorva Garg as an individual running conditionsnow.com (no company), address only from the owner. SPRINT (D45): operator runs every hour (odd hours too) 2026-12-22 to 2026-12-29 00:00Z, one item per run as usual, order: D39 Idaho webcam layout, D46 Minnesota, D41 Caltrans highway text, D40 20-day images, D43a indexing list (Claude in chat), then Q38/Q39/Q40 measures. 'Later' items (labels, cheaper labeller, more states): owner yes, after the sprint.
- D44 (2026-12-22 10:04Z, owner in chat: "go for it, create account and then also add and test analytics") YES: Google Analytics 4 for conditionsnow.com under the owner's Google account (Claude in chat creates it in the owner's Chrome, privacy-preserving data-sharing choices), no Microsoft Clarity (owner: numbers, not visuals). Site: GA4 tag on every page + our own section tracker (seconds each section is on screen, camera opens, official-link taps), a short privacy page. Read-only reporting account (family-tripwise-gsc-reader) gets Viewer so a daily job can write totals to the repo; totals only, nothing per visitor. $0.
- 2026-12-22 (owner in chat, answered 2026-12-21 ~15:30 ET via Claude in chat) YES: D43a request indexing for changed pages too, at most 10 a day (Claude in chat, Search Console, owner's Chrome; never-read pages first, order in STATE to_index:); D43b read Settings > Crawl stats and write it down; D39 webcam template on the 18 Idaho 511 passes (existing cameras only, no extra Idaho requests); D41 read Caltrans highway conditions text (roads.dot.ca.gov, one page per highway, check Conditions of Use and robots.txt first, quote with its time); D40 keep full image detail 20 days instead of 30 (labelled/reviewed images and the hour around status changes stay). D42 (leave git history): owner did not tick it; treat as unanswered, change nothing. D25 Wyoming signatory/address: owner will answer 'tomorrow'. D37 ITD form: not sent yet.
- D1 (2026-11-27) Operator runs every 2 hours in a cloud session; one item per run.
- D35 (2026-12-07 07:06Z, owner: "lets keep using our model whereever we can if possible") DONE: config/student.json allow "all" (the
  student may answer on every pass, labelled or not; same guardrails, gates, spot checks and D21 rollback). Same message: owner OK to set
  up a Gemini key for a labeller bake-off (owner creates the key in AI Studio and pastes it as GEMINI_API_KEY; Claude never handles it).
  12-07 08:25Z: key added (project Form Lab, billing tier 'Tier 1 Postpay'); every call returns HTTP 402 'prepayment credits are
  depleted'. Owner choice: a key from a NEW AI Studio project without billing (free tier, rate-limited, Google may use inputs) or
  prepay credit on Form Lab (spend > $5 needs a yes). scripts/gemini_teacher.py + gemini.yml are ready (probe, humantest).
- D34 (2026-12-07, owner: "Search console - set that up as well") DONE by Claude in chat: family-tripwise-gsc-reader (read-only service
  account) added as a Restricted user on sc-domain:conditionsnow.com; daily gsc-snapshot.yml (10:17Z) ports the Family Tripwise
  collector. OWNER TASK: paste a JSON key for that service account into the repo secret GSC_SERVICE_ACCOUNT_JSON (the same key as
  family-tripwise works). Until then the workflow logs 'not configured' and does nothing. Key is in: first snapshot committed 07:09Z (ops/gsc-snapshots/2026-12-07.md; operator read it 08:20Z, Q9).
- D31 (2026-12-04 01:37Z, owner: "We are out of Claude API credits for image understanding, figure out how to work without it - ok
  if our quality degrades a bit, but pages should load"). DONE in chat: read_cams probes the API once per run with cameras due; on a
  billing/auth refusal it runs student-only (bare where every guardrail is clear, no spot checks, no batches, no Opus); other cameras
  get no new reading and pages show the official report, images and forecast as usual. config/student.json "api": auto|on|off.
  Comes back by itself when credit returns. Label installments (Q6a) and re-tests pause until then: do not retry them on a refusal.
- D33 (2026-12-05 13:25Z, owner: "Yes - let's do those things, let's start publishing when our model has decent confidence") DONE
  in chat: the student also publishes snow on the lanes when P(snow) >= 0.9 (cfg snow_gate), shown as "some snow or slush" with the
  line "From our own image model, without a second check. On snow it is right about 4 times in 5." No guardrail blocks a snow call
  (it errs toward caution). On while the API is unavailable (student_snow_no_api, default true); with credit back, set
  config/student.json "student_snow": true to keep it on in Claude mode too (owner's call; saves storm-day spend). drift.py
  measures it against official reports like any reading. Bare rules unchanged (0.95 + every guardrail).
  Same message answers D32 YES: batch storm Sonnet + Opus reads once credit is back. D30 (top-up) not answered: stay in no-API mode.
- D32 (2026-12-04 02:30Z, operator, D24; owner YES 2026-12-05 13:25Z in the D33 message; SHIPPED 2026-12-05 ~16:50Z by the operator,
  config/student.json "batch_storm": true, live when credit returns) The first full day at today's reading settings (12-03, a storm day) cost $3.81 (~$114/month vs
  the D24 $50 ceiling): 427 sync Sonnet reads $2.31 (storm/snow passes read 2 cameras hourly), 60 batch $0.16, 81 Opus storm re-reads
  $1.36 (docs/costs.md 02:17Z). Calm 12-02 was $1.25 (~$38). Moot while credit is empty (D30/D31, $0 now), but it returns on top-up.
  The storm path needs your yes (Q21c rule). Should storm-mode Sonnet reads and Opus re-reads also go through the Message Batches API
  (half price; in storms the reading lands ~15-20 min after the image, the page already shows its time)? Estimate on 12-03's mix:
  $3.81 -> ~$1.98/day (~$59/month if every day were a storm; calm days ~$1.25). Recommend YES; if still over $50 in a storm week, next
  lever is one camera per pass in storms (summit camera hourly, second only when the first is unusable).
- D29 (2026-12-02 03:28Z, owner: "should our model answer bare when it's 95% sure instead of 99% ... yes - that's ok") APPROVED:
  config/student.json bare_gate 0.99 -> 0.95, only when every guardrail is clear; spot check 10% and the D21 rollback stay. Watch the
  daily D21 check: if snow shown bare passes 1% of student-bare spot rows, go back to 0.99 and tell the owner.
- D2 (2026-11-27) Labeling bake-off: Anthropic API spend up to USD 10 total (300 images × Haiku/Sonnet/Opus ≈ USD 4).
- D3 (2026-11-27) Adding passes from sources we already have keys/terms for (WSDOT, Caltrans, ODOT, Idaho 511) is fine.
- D4 (2026-11-26) Keyword research via the family-tripwise DataForSEO workflow under its D8 budget: owner-approved per batch
  in chat only (batches 2026-11-26 and 2026-11-27 done). Further batches: ask here first.

- D5 (2026-11-27) New states Iowa, Montana, South Dakota, Nebraska: a state road-conditions page each (IA I-80/I-35,
  SD I-90/Black Hills, NE I-80, MT statewide) plus Montana passes (Bozeman, Homestake, MacDonald). Use only keyless public
  feeds; read each state's terms/disclaimer first and follow them (credit, mirroring, disclaimer). If terms forbid reuse or
  are unclear, stop that state and ask here.
- D6 (2026-11-27) B2B validation: draft a pitch with sample pass alerts for 5–10 ski shuttles / small fleets once camera
  readings work. Drafts only; the owner sends.

- D7 (2026-11-28, owner "yes to all") (a) Montana: build with unmodified, credited MDT images under MDT terms §4.
  (b) Permission requests sent 2026-11-28 01:30Z from apoorv20@gmail.com, cc hello@: Iowa (511feedback@iowadot.us),
  Nebraska (NDOT.OperationsSOC@nebraska.gov), South Dakota (dot.communications@state.sd.us). Each said the site is free
  and may later show ads. IA/NE/SD stay off until a written yes arrives (owner forwards replies).

- D9 (2026-11-28, owner "yes, lets do this") Claude readings live on the top 5 passes once the owner's 100-image check
  (review/2026-11-28, done in the "Camera check" artifact) shows Sonnet agrees with him on lane snow ≥90% in daylight.
  Sonnet, prompt pass-v2, daylight + twilight only, hourly, 2 cameras per pass; budget up to USD 15/month. Shown as
  "Our reading" with confidence beside the official report, never replacing it.
  Update 2026-11-28 16:55 IST, owner "lets build it": live with prompt pass-v4 (center line first) and the k>=0.7 gate
  (owner check 39/40 right at k>=0.7); no carry-forward of old readings (searchers are hours away): "Can't tell from cameras
  right now" + "Last clear look", plus snow-falling and 3 h trend lines. Passes: Snoqualmie, Stevens, Donner, Teton, Santiam.

- D10 (2026-11-28 16:18Z, owner) Expansion sprint: operator runs hourly until 2026-12-01 (then every 2 hours again), and may add
  up to 8 passes per run from one already-approved feed (D3 sources and Montana under D7a). Goal: many more pass pages within
  2 days so they start indexing before the storms; then debug readings live in storms.
- D11 (2026-11-28 16:18Z, owner) Camera readings budget raised from USD 15 to USD 40/month (replaces D9's cap) until our own
  model takes over: read every pass, every 3 h when calm, hourly when snow is forecast (NWS) or seen falling; Opus audit and
  storm checks (Q14) count inside it.

- D12 (2026-11-28 17:46Z, owner "yes - keep on indexing") Search Console "Request indexing" for new pass and state pages,
  at most 10 URLs a day. Only Claude in chat does this (in the owner's Chrome); the operator never does. The operator lists
  each new public URL on the `to_index:` line in ops/STATE.md; Claude in chat requests them and clears the line.
  Done 2026-11-28 17:45Z: /passes/tejon-pass/, /passes/deadman-summit/, /passes/conway-summit/. 2026-11-29 03:45Z: Google had
  already indexed /states/montana/, /states/iowa/, /passes/bozeman-pass/ on its own (sitemap); requested /roads/big-bear/.
  So: inspect first, request only pages Google doesn't know yet.
  2026-11-29 15:45Z: already indexed on their own: homestake-pass, lake-tahoe, midvale-hill (pages >~1 day old are indexed
  from the sitemap); requested: /roads/us-395-eastern-sierra/, /passes/flesher-pass/, /passes/big-hole-pass/ (all <1 day old).
  2026-11-30 15:35Z (batch 3, Claude in chat via the owner's Chrome): requested /roads/highway-50/, /roads/highway-88/,
  /roads/i-84-oregon/, /roads/highway-26-oregon/, /roads/i-5-oregon/, /roads/i-84-idaho/ (all 'URL is unknown to Google'; all in
  the sitemap and linked from the home page, all 200 live).

- D13 (2026-11-28 18:03Z, Iowa DOT written consent, S. Sinclair Stolle, Traffic Management Systems Engineer, reply to the
  2026-11-28 01:25Z request) Iowa is approved: Iowa DOT camera stills (unmodified, no video streams) and road-condition
  wording quoted as published, credited "Iowa DOT" with a DIRECT link to https://511ia.org (their one request: no
  redirect or tracking links). They added hello@conditionsnow.com to their integrator list (notices concern video streams).

- D18 (2026-11-30, owner in chat) APPROVED: Conditions Now keyword batches through the family-tripwise DataForSEO workflow
  ("yes yes"), under that workflow's per-batch and total ceilings; action ID = the Conditions Now queue item (e.g. Q20). Batch
  2026-11-30 (100 keywords, 12 SERPs) pushed as family-tripwise ops/research-requests/conditionsnow-expansion-demand-2026-11-30.json.
- D19 (2026-11-30, owner) APPROVED: keep expanding (Q20). Corridor and pass pages from feeds already approved (D3, D7a, D13) need no
  new row. New states: the operator reads each state's feed and terms (reading is free) and writes ONE yes/no row per state here
  with a recommendation (feed, terms, demand, what pages); build only after the owner's yes.
- D20 (2026-11-30, owner: "the only important part is we know our setup and steady state bill for anthropic API usage"):
  docs/costs.md is rebuilt daily (scripts/costs.py in drift.yml): month spend vs the $40 readings cap, $/day, projection. Every
  operator final message that touches readings or labels quotes the 7-day $/day and projected month. Any change that raises the
  projected monthly bill (more passes read, cadence, Opus use) states the new projection first and needs it to fit the caps.

- D21 (2026-11-30, owner: "lets train a model on current dataset ... and get a model out there very soon"; "completely skip night
  images") APPROVED: the Q21 cascade goes live as soon as read_cams has it with the guardrails, no 7-day shadow. Gate P(bare) >= 0.95
  (backtest: student answers ~75% of reads alone; snow shown bare 3-4 of 122 teacher-snow images before guardrails, 1 of 20 on the
  owner's 100, 0 on the bake-off 300 and Teton storm). Guardrails and 10% spot check per QUEUE Q21. No night reads; unusable images
  skipped. Roll back (cascade false) if shadow or spot checks show snow shown bare above 1% of student-bare answers.

- D23 (2026-11-30 16:09Z, owner: "New-state - yes, keep on expanding") APPROVED: add new states without a per-state yes when the
  state's published terms allow public reuse of its camera images and road reports (credit the agency, follow its rules; record
  the terms in config/SOURCES.md). Where the terms need permission or are unclear, draft the request in OWNER.md; Claude in chat
  sends it after the owner's yes. Order: Q20 (Wyoming I-80, North Dakota, Minnesota, Wisconsin, Nevada, Arizona). Keyed APIs that
  need an account are owner sign-ups.
- D24 (2026-11-30, owner: "our steady state bill shouldn't go above $50 a month ... keep on finding ways to optimize it as we
  expand"; clarified 17:13Z: "the $50 ceiling is for the steady state cost of running the website - one time costs are fine, you
  should ask for approval for more than $5 kind of expenses") RULE: recurring running cost (live readings and anything else that
  repeats every month) <= $50/month; readings cap stays $40 (D11). docs/costs.md shows the projection daily. Before adding passes,
  states, cadence or Opus use, check it; if it would pass $50, optimise first (student gate and coverage, Opus only on unsure, fewer
  cameras per pass, batch API for calm reads, smaller images) and say what was done. One-time costs (labels, tests, training,
  research) are outside the ceiling, but any new one-time expense over $5 needs the owner's yes first (ask in OWNER.md; Claude in
  chat pings the owner on WhatsApp). Already approved: the rest of D8's $40 label budget.
- D8 (2026-11-28, owner) Training labels APPROVED with the Q6a optimizations, no second vendor: Batch API, prompt v2
  with short output, Haiku pre-screen only if the test shows it keeps snow recall. Up to USD 40 total (expect ~$8);
  Sonnet labels ~5,000 images, Opus audits ~500. No re-ask needed unless the measured cost would pass $40.
- D14 ANSWERED 2026-11-29 03:45Z: owner created a dataset-scoped HF token and added HF_TOKEN to cam-conditions-engine; v0 ran.
  (was a second "D12"; 2026-11-28 17:40Z, operator) Student v0 is written and tested but cannot read the dataset: cam-conditions-engine has no
  HF_TOKEN Actions secret. Add it (Settings > Secrets and variables > Actions > New secret HF_TOKEN; the same fine-grained token
  as cam-conditions-site, with write access to agarg20/conditionsnow-cams for the student/ cache)? Recommend yes. Cost: private-repo
  Actions minutes, ~10-15 min per training run (free tier 2,000 min/month). Alternative: allow training in the public site repo
  (code public; labels, embeddings and weights stay private on HF).
- D15 (2026-11-29 05:20Z, operator) Teton storm check set is ready: review/storm-2026-11-28-teton-pass/ (98 images, light-balanced).
  Answer it in chat (Claude builds the check page, like the 2026-11-28 "Camera check"); the operator then compares Sonnet and Opus.
- D16 (2026-11-29 14:40Z, operator) Image archive (docs/plan/archive.md). The private HF dataset gains ~13,700 files and ~300-450
  commits a day; Hugging Face recommends under 100K files per repo (we pass it about Dec 5) and says the Hub degrades after a few
  thousand commits. Deleting old frames frees no quota unless history is squashed (super_squash_history: collapses the dataset's
  git history into one commit, irreversible; kept files stay). Approve (a) packing each day's raw frames into hourly tar shards
  (no data lost) and (b) after 30 days keeping 1 frame/camera/hour plus ±1 h around official-status changes and all labeled or
  reviewed images, with a monthly super_squash? Recommend yes to both: free tier then lasts ~12 months at 136 cameras. (a) alone
  needs no squash. Nothing is deleted until you answer.
  ANSWERED 2026-11-30 01:53Z, owner: "Yes to both" (a) hourly tar shards and (b) 30-day thinning + monthly super_squash.
- D17 (2026-11-30 04:25Z, Claude in chat) OWNER TASK: the Anthropic API account is out of credit ("Your credit balance is
  too low", bakeoff runs 46351658042 and 46351711307). Live camera readings will fail from US daylight (~14:00Z; read_cams
  logs the error and pages show no reading, the deploy keeps going), and so will the Q6a installment 5 and the storm re-test.
  The owner buys credits in the Anthropic Console (Plans & Billing); auto-reload optional. Once topped up, re-push
  ops/bakeoff-request.json (Sonnet then Opus humantest on the storm set) and carry on.
  ANSWERED 2026-11-30 04:17Z, owner: credits added.
- D22 (was a second D18; 2026-11-30 06:40Z, operator; restates the Q19 storm proposal made in chat) Storm display: show "snow on the lanes" when
  Sonnet k>=0.7 OR Sonnet and Opus both say snow (Opus re-reads every Sonnet snow call under 0.7, inside D11's $40/month)?
  On your Teton set that finds ~48/61 storm images vs 10/61 today; calm-day snow precision 17/21 on your 100. Recommend yes.
  Evidence against using the student here instead: it finds 51/61 only when trained on Teton labels; with no Teton labels it
  calls 52/61 snowy images bare (engine reports/student-v0-2026-11-30-i4-storm.md).
  ANSWERED YES 2026-11-30 12:53Z (owner: "sounds good"; asked why not Opus alone). Kept Sonnet-first: Opus is ~3x Sonnet per read
  ($0.0153 vs $0.0055) and alone it called 12/60 Teton storm-snow images bare; Sonnet catches snow (61/61), Opus confirms. Refinement
  (owner: "that's wasteful?"): Opus re-reads ONLY Sonnet's unsure readings (k < 0.7), in storm mode too; confident Sonnet readings
  get no Opus (replaces 'Opus re-reads every storm reading'); routine 10% audits stay only while under pace.

## Open questions
- D72 (2027-01-02 20:4xZ, operator; with D30) The Anthropic API key no longer works: since the 2026-12-31 ~18Z collect runs (last 'HTTP 400 credit balance is too low' at the 17:03Z run, first 'HTTP 401 invalid x-api-key' at the 18:50Z run; every run since) the key in the repo secret ANTHROPIC_API_KEY is refused as invalid (revoked, deleted or replaced). No effect on the site today: readings were already student-only (D30). But a credit top-up alone will not bring readings back. Did you retire that key on purpose? Recommend: when you top up (D30, 'revisit January'), make a new key and paste it into the ANTHROPIC_API_KEY repo secret the same day; the operator then checks the next collect log for 'read N/N' and re-pushes installment 8 (Q6a).
- D70 (2027-01-02 13:4xZ, operator, Q52; docs/research/us-remaining-terms-2027-01.md; our reading, not legal advice) All 22 states nobody had asked are now read: 4 say no in writing (Indiana, Arkansas cameras, Georgia, Connecticut), 3 have disclaimer-only terms (ME/NH/VT, your D57e), the rest are unclear or publish nothing. Ask Michigan (MDOT-ITS-Data@Michigan.gov: camera stills + Mi Drive conditions; 'mdot cameras' 33K searches/month) and Texas (TxDOT: DriveTexas road conditions + camera stills; 'txdot cameras' 12K) in writing, same letter as NC/VA, from hello@ (Claude in chat drafts, you send)? Recommend YES for both, after the NY/NC/VA replies are handled; Kentucky, New Mexico and Oklahoma later.
- D69 ANSWERED YES 2027-01-01 23:32Z (owner in chat, asked: set up IndexNow so Bing is told automatically about new and changed pages?). Q51.
- COLORADO answered 2026-12-30 21:04Z (CDOT vendor, case CDOTSR0006192): road-condition data yes, one API call every 30 minutes, "unrestricted, except for selling the data itself"; NO camera feed any more. Sign-up steps: cotrip.org/help/117 (not read yet). So Colorado pages would have official reports and forecast, no photos. Needs the owner's sign-up; the hidden pages must be reworked without photos; publish only on his OK.
- NORTH CAROLINA answered 2026-12-31 15:17Z (NCDOT, W05VR36831): commercial and non-commercial use of DriveNC APIs, screenshots, clips and other content permitted, credit "NCDOT / DriveNC.gov". Prohibited: live camera feeds mirrored, restreamed or continuously rebroadcast; scraping, bulk download or hotlinking of camera feeds; altered or misleading content; implied endorsement. Road reports: clear yes, through a DriveNC developer key (owner signs up). Camera stills refreshed every 15 min: UNCLEAR, ask before showing any. Build nothing with NC photos until answered. Question posted on NCDOT's response page 2027-01-01 12:36Z after the owner's yes (stills through the API every ~15 min); reply comes to hello@.
- D67a ANSWERED YES 2027-01-01 12:39Z (owner in chat, 'Yes to 1', asked as: let the nightly job delete old duplicate photo copies by itself, at most once a week, when space runs low; every current photo stays; the deleted copies can't be recovered). Build it before Jan 5. Was: D67 (2026-12-31 14:4xZ, operator, Q12) The photo archive on Hugging Face fills up again around Jan 5-11, before the next allowed history squash on Jan 22 (D16b: once a month). HF 'used' went 47.0 -> 53.3 -> 58.4 GB on 12-29/30/31 (+5 GB a day: new frames, plus packing and thinning, which leave old copies in history); HF refused uploads at 85.5 GB on 12-28 (D58). Sampling (Q44, on since 12-30) should slow it to about 2-3.5 GB a day: still ~85 GB around Jan 8-11. When full, pages keep working, but new photos stop being saved (3-hour photo strips, training images) and nightly packing fails. The nightly line at the top of docs/plan/archive-squash.md now shows the rate and date.
  - D67a Let the nightly archive run squash history by itself whenever 'used' passes 75 GB, at most once in 7 days (instead of once a month, and only when the operator pushes a request)? Same kind as your D58a yes: irreversible, but only old copies go (loose frames already packed, frames thinned away); every current file stays; 25 frames re-read after each squash. $0. Recommend YES. The other way out is D58b (HF PRO, $9/month, 1 TB); not needed if D67a is yes.
- D68a ANSWERED YES 2027-01-02 11:14Z (owner in chat: 'yes publish the december report'). CN_REPORTS=1 set in collect.yml by Claude in chat. Sending it to anyone stays a separate yes. Was: D68 (2027-01-01 08:4xZ, operator, Q47; D65 said publishing needs your yes on the final numbers) The December report is final (full-month run 2027-01-01 08:17Z, 58 passes, 743 of 744 hours, hidden: CN_REPORTS=1 only). Headline: of the closures we could confirm, Echo Summit (US 50) was closed longest, ~35 h in 5 closures (24 h from Dec 30 12:23 AM, then 'still closed' at the count's end Dec 31 4 PM PT); Monida Pass I-15 14 h (Dec 30-31, matches Idaho 511 to the minute); Donner 19 h confirmed. LEFT OUT: Donner's 26 h from Dec 29 5:44 PM PT (our truck-only misread, fixed 12-31; may hold real full closures, page says 'uncertain') + 5 earlier misreads, each with its reason. Snowiest: Loup Loup and Sherman 99%; chains most: Bennett Pass 361 h. News check: docs/research/month-2026-12-news-check.md. D68a Turn on /reports/ and /reports/mountain-passes-december-2026/ (+ CSV, sitemap, footer link) as is? Recommend YES. Sending it to anyone stays a separate yes. UPDATE 2027-01-01 14:5xZ (operator, the two fixes Claude in chat asked for): December now counted in Pacific time (Dec 1 12:00 AM to Jan 1 12:00 AM, 744 h; New Year's Eve closures get their last 8 hours). Donner's Dec 29 5:44 PM to Dec 30 7:53 PM hours SETTLED: at all 128 checks Caltrans's own chain-control checkpoints showed chain controls for cars, never 'Closed to traffic' (they did in both confirmed full closures, Dec 26 and Dec 31), so they were truck-only and stay out; the page no longer says 'uncertain' or 'of the closures we could confirm'. New figures: Echo Summit closed longest, ~37 h in 5 closures (longest single: Dec 30, ~24 h); Donner 27 h in 5; Monida 14 h; chains most: Bennett Pass 369 h; snowiest still Loup Loup and Sherman 99%. D68a question unchanged.
- INDEXING yes 2026-12-30 16:32Z (owner in chat): California, Ohio, Washington, Utah camera pages. Tried 16:40Z: Search Console daily quota already used up; Claude in chat retries 12-31 15:15Z. DONE 2026-12-31 15:16-15:20Z: all four accepted (Ohio and Utah were unknown to Google; California and Washington already indexed, re-read asked).
- D65 ANSWERED YES 2026-12-29 20:43Z (Claude in chat asked: build the Reports section now but keep it hidden until he approves the final December numbers?). Q47. Publishing and sending still need his yes.
- VIRGINIA replied 2026-12-29 19:49Z (Iteris, which runs VDOT's video accounts and SmarterRoads): our use "appears consistent" with SmarterRoads' published agreement; camera stills need a separate signed agreement (owner signs), then an account. Main condition: show the video in full with its attribution bar. BUILD NOTHING for Virginia until the owner has signed and has access. 2026-12-30 01:15Z: reply sent from hello@ after the owner's yes, asking three things before he signs (keep images and train on them; our reading beside the image and who owns it; signing as an individual and any limit on liability). NOT SIGNED. Terms: docs/research/east-terms-2026-12-28.md.
- D64 ANSWERED YES 2026-12-29 02:46Z (improve existing pages first: Q46) (2026-12-28 22:3xZ, Claude in chat; docs/research/competitors-2026-12-28.md) Rank check: we are in 0 of 30 plain-search top tens; MileCheck is in 13. Work a) and b) of
  that note (Lookout, Lolo, Lost Trail, Fourth of July webcam pages; "open?" and "snowy or icy now?" first on every pass page) next, ahead of new states? Recommend YES. Asked in chat.
  UPDATE 2026-12-29 00:5xZ: owner 'I like the idea of improving existing pages', but questioned b). See the note's correction; do not build b) until he answers.
  UPDATE 2026-12-29 02:4xZ: owner agrees weather moves up and pages are too dense. Draft + sketch: docs/plan/pass-page-simpler.md. Build after his OK on the sketch (asked in chat).
  FINAL 2026-12-29 02:46Z: owner 'No [A/B test] - let's pick the best layout for our users / persona and release that soon'. Layout picked by Claude in chat: docs/plan/pass-page-simpler.md.
- D63 (2026-12-28 21:5xZ, operator, Q45; our reading, not legal advice; docs/research/ads-terms-2026-12-28.md) Ads next to state data.
  Fine today: California, Ohio, NWS, Iowa DOT's CC BY layers (closures + the 6 Midwest hubs), Missouri; Washington and Oregon with their
  exact credit lines (WSDOT's new 12-09 policy: "Camera image provided by WSDOT"). Ask first: Arizona (ADOT disclaimer: not for
  advertising, permission may be needed), Idaho ("not to be sold ... resale as a value-added product"), Montana + Utah ("personal or
  informational use"), Iowa cameras/wording (site terms "noncommercial"; our 11-28 consent is silent on ads), Minnesota (no grant),
  Illinois, Kansas. Wisconsin: we told WisDOT "no ads". Not said: ND, NE, SD.
  (a) May Claude in chat add one sentence about ordinary display ads to the existing threads with ADOT, ITD, Iowa DOT and MnDOT
  (drafts in the doc; from hello@ only, per D59)? Recommend YES, before any ad goes on those states' pages.
  (b) May Claude in chat write MDT, UDOT, IDOT and KDOT the same one-line question? Recommend YES, lower priority (start ads on CA/OH/WA/OR pages first if wanted).
- D60 (2026-12-28 16:4xZ, operator, Q43 / D56) Next eastern tier read (docs/research/east-terms-2026-12-28.md 'Next tier', config/SOURCES.md). Any email from hello@conditionsnow.com (D59). One yes/no each:
  - D60a Maryland: may Claude in chat email CHART (MDOT SHA) asking whether a public site may show its open Weather Related Road Conditions and Snow Emergency Plans feeds, and a still from each camera (CHART offers video players only, 451 cameras)? Feeds need no key but the site says 'All rights reserved'. Recommend YES, after NY and NC (western MD I-68 is the snow case).
  - D60b Connecticut: may Claude in chat ask CTDOT for written permission to show CTroads data and camera stills? CTroads' terms forbid use 'on any other website'. Recommend YES, but after NY, NC and MD (lower winter demand).
  - D60c West Virginia: may Claude in chat ask WVDOT whether WV511 has a data feed a public site may show (road conditions, cameras)? None is published. Recommend YES, after MD.
  - D60d New Jersey: skip for now (no published feed; low winter-road demand)? Recommend YES (skip).
  - D60e Massachusetts: skip for now? The 2009 licence allows reuse with credit, but there is no road-conditions feed and cameras come only through TrafficLand's sales team. Recommend YES (skip).
- D58 ANSWERED (owner in chat 2026-12-28 16:21Z): D58a YES, 'yeah - lets delete the version history for now' (told first: thinned frames and old versions are gone for good, current files stay). D58b PRO: not now. Also: 'a lot of pics are same - we should keep pics from snowy days, but "bare" pics could be very similar - may be we should sample and store these?' -> see D61.
- D58 (2026-12-28 15:3xZ, operator, Q12; URGENT) The private image archive on Hugging Face is full: HF refused the 12-26 pack commit ('Private storage limit reached', free tier 100 GB; archive run 52307213168). HF counts history, and packing and thinning leave the old copies in it, so use grows about twice as fast as the files we keep. Camera saves still went through at 14:53Z, but each run adds ~30 MB, so saves will start failing soon (pages keep working; the 3-hour strips and new training images stop). One yes/no each:
  - D58a Run the first D16b monthly history squash now, instead of early January? Irreversible: the dataset's history is gone, every current file stays (packed days, labels, readings); HF says the quota updates within 36 h. Ready and tested: scripts/archive_squash.py, started by pushing ops/archive-request.json with "squash": {"go": true}. Auto mode stopped the operator from starting it on its own, so it waits for your yes. Recommend YES.
  - D58b Even after the squash, at 476 cameras the free 100 GB fills again in roughly two weeks (estimate: 20 days of full frames ~58 GB plus ~3 GB/day of history). Take HF PRO ($9/month, 1 TB private storage, extra $18/TB/month; huggingface.co/pricing and docs/hub/storage-limits, read 2026-12-28)? Fits D24 (<= $50/month; running cost now ~$0 while API credit is empty). The $0 alternative is a weekly squash and 10 days of full detail instead of 20 (fewer frames for training). Recommend PRO.
- D57 (2026-12-28 12:5xZ, operator, Q43 / D56) Eastern data terms read (docs/research/east-terms-2026-12-28.md, config/SOURCES.md). One yes/no each:
  - D57a New York: may Claude in chat fill 511NY's Data Feed Request Form (Google Form on 511ny.org/help/24) from hello@ for winter road conditions, events and camera inventory, asking in it whether camera images and the Thruway's cameras may be shown? Agreement (2026-09-18) allows redistribution with "powered by 511NY", data times and NYSDOT's disclaimer; no fee. Recommend YES (first: Thruway cameras 18K, Tug Hill 11K in winter).
  - D57b North Carolina: may Claude in chat email NCDOT's Office of Communications asking written OK to show DriveNC road conditions and camera stills (unaltered, credited, linked, ads later), and the owner sign up for a DriveNC key? NCDOT's site terms allow only non-commercial copying. Recommend YES.
  - D57c Virginia: may the owner open a SmarterRoads account and Claude in chat ask VDOT's SmarterRoads Manager whether a public site may show its road conditions and cameras? Its agreement limits use to operations/research "within the purview of User's official functions". Recommend YES, after NY and NC.
  - D57d Pennsylvania: may Claude in chat fill PennDOT's Data Feed Request Form for the RCRS feed (winter road conditions, incidents, roadwork) only? Terms allow redistribution, credit PennDOT, no fee. Cameras need a paid video licence (setup fee + monthly circuit): recommend NO to cameras for now (D24). Recommend YES to the road feed.
  - D57e New England (NH, VT, ME): build from New England 511 on its disclaimer-only terms (no grant, no restriction, like Illinois D53: credit each DOT, its disclaimer, link newengland511.org, take down at once if asked), after the owner opens a developer-portal account? Recommend YES.
- D55 DONE 2026-12-26 23:1xZ: Claude in chat registered GA custom dimension 'In app browser' (event scope, parameter in_app); GA fills it from now on.
- D55 (2026-12-26 14:3xZ, operator, Q9 owner ask 12-26) May Claude in chat register a GA4 custom dimension 'In-app browser' (event scope, parameter in_app) on property 571290093, as with time_bucket on 12-24? The tag sends it on page_view from 21e9ab5 (live 12-26 14:3xZ); GA fills it only from registration, so Direct-by-app needs it. Recommend YES.
- D54 Approved (owner 2026-12-25 12:38Z, 'we can go in another sprint to make these pages'): hourly sprint (odd hours too) extended to 2027-01-05 00:00Z. Order: Utah (UDOT_KEY: Cottonwood canyons, Parleys, I-80, I-15/I-70 passes + /states/utah/), Alaska (AK511_KEY), Ohio (OHGO_KEY), Missouri hub, Nevada/Arizona when keys arrive, then hidden Colorado pages (D50), then the Dec 26-27 measures and low-CTR pages. One state's build per run; the same QA, persona and live checks.
- D51/D52/D53 ANSWERED YES (owner 2026-12-25 07:32Z, 'Yes to all'):
  - D52: build Wisconsin, South Dakota and Nebraska road-condition hubs from Iowa DOT's CC BY 4.0 Midwest layer now (credit Iowa DOT and the state DOT, the state's disclaimer, link its 511 site, take a page down at once if the state asks). No state cameras until that state's own consent/feed.
  - D53: build /states/illinois/ from IDOT's own public ArcGIS road-conditions layer (credit IDOT, its disclaimer, link gettingaroundillinois.com, take down at once if asked).
  - D51 WI consent: SENT 2026-12-25 07:3xZ by Claude in chat via the 511wi.gov Contact Us form (type Question; reply to hello@): WisDOT written consent for camera stills (unaltered, <=15 min, WisDOT logo/caption + copyright + link) and road conditions. WI cameras stay off until WisDOT says yes.
  - Key sign-ups 2026-12-25 ~09:40-09:55Z (accounts hello@conditionsnow.com; owner typed passwords, Claude in chat confirmed the emails and filed the key requests with a reason naming routes, <=15 min polling, credit + link): Wisconsin APPROVED (key shown on 511wi.gov/developers/doc; WI data stays off pages until WisDOT's written consent), Utah APPROVED, Alaska APPROVED, Nevada PENDING NDOT review, Arizona PENDING ADOT approval, Ohio OHGO account confirmed (key shown after sign-in at publicapi.ohgo.com). Owner ADDED repo secrets 2026-12-25 ~10:25Z: UDOT_KEY, AK511_KEY, WI511_KEY, OHGO_KEY (names checked on the repo's Actions secrets page; NV511_KEY, AZ511_KEY when approved). Operator: build Utah, then Alaska, then Ohio now (read each state's terms page first; wire the secrets into collect.yml/discover.yml env); WI511_KEY stays unused until WisDOT's written consent.
- D54-Alaska ANSWERED YES (owner 2026-12-26 03:18Z); SENT 03:2xZ from apoorv20@gmail.com, cc hello@, to dot.webmanager@alaska.gov (thread 1a2b05bc9febfc80): written authorization for stills (unaltered, <=15 min, credit + link) and road conditions, starting Seward/Glenn/Parks/Thompson Pass; asked which image URL key holders should use (/map/Cctv 403s). Build nothing for Alaska before a yes.
- D54 (2026-12-25 12:4xZ, operator, OWNER line 161) Alaska: the AK511 key works (497 winter-road rows, 188 cameras), but Alaska DOT&PF's
  copyright notice (dot.alaska.gov/copyright.shtml, linked from 511.alaska.gov's disclaimer) says republishing its text, images or photographs
  needs prior written authorization (ask dot.webmanager@alaska.gov), and its camera images answer 403 (CloudFront) from GitHub runners, like Idaho.
  May Claude in chat email dot.webmanager@alaska.gov from hello@ asking written authorization to show Alaska 511 road conditions and camera
  stills (unaltered, <=15 min old, DOT&PF credit + link, take down on request) and which image URL API key holders should use? Recommend YES.
  Nothing for Alaska is built until DOT&PF says yes. Utah has no such limit (UDOT disclaimer only; images load from runners): the operator
  builds Utah now (docs/discovery/utah-alaska-2026-12-25.md), then Ohio.
- D53 (2026-12-25 06:3xZ, operator, D51) Illinois road conditions: Iowa DOT's CC BY copy shows Illinois ~6 h late with one word
  ('Seasonal'), so no hub from it. IDOT publishes the same report itself as a public ArcGIS layer (410 maintenance sections, IDOT's
  words Clear / Partly / Mostly Covered / Covered with ice or snow, updated within minutes; docs/discovery/il-mo-road-conditions-2026-12-25.md).
  Its only terms text is a no-warranty disclaimer: no grant, no restriction. Build /states/illinois/ from IDOT's own layer (credit
  IDOT, show its disclaimer, link gettingaroundillinois.com, take it down at once if IDOT asks)? Recommend YES: same IDOT data that
  Iowa already relicenses under CC BY, 6 h fresher. ('illinois road conditions' ~18K/month.) Missouri needs no question: the Missouri
  Data Policy allows use with a disclaimer (D23); its layer lacks road names, so the operator builds MO after naming its lines.
- D52 (2026-12-25 02:4xZ, operator, D51) D51 names Wisconsin, South Dakota and Nebraska for hubs from Iowa DOT's CC BY 4.0 Midwest road-conditions
  layer (licence confirmed, docs/discovery/midwest-road-conditions-2026-12-25.md). Older records say otherwise: D7b 'NE/SD stay off until a written yes',
  and WisDOT's Developers Access Agreement asks written consent for public use of 511wi data. Build WI, SD and NE from Iowa's copy now (credit Iowa DOT
  and the state DOT, the state's disclaimer, link its 511 site, take a page down at once if the state asks)? Recommend YES: the data comes to us under
  Iowa DOT's open licence, not the states' own feeds. Until then the operator builds Kansas, Illinois, Missouri only.
- D51 (2026-12-24 22:3xZ, operator, D50) Runner probe done: camera images load from GitHub runners for all 5 (NV, AZ, AK live JPEGs; WI, UT
  path open, sample Ids show only 'no image'); 22/22 HTTP 200. Wisconsin's Developers Access Agreement needs WisDOT's explicit written consent
  for public use (config/SOURCES.md WI). When Claude in chat signs up for the 511wi.gov key, may it also send WisDOT the consent request
  (same draft as D27: credit + direct link, stills only, no ads on pages)? Recommend YES; WI pages stay unbuilt until WisDOT says yes.
- D51 Approved (owner 2026-12-25 00:36Z, 'do as many states as we can, where there's decent demand'). Data routes found by Claude in chat 12-25:
  - Winter road conditions for IL, KS, MN, MO, NE, ND, SD, WI in ONE open dataset: data.iowa.gov 'RoadConditions' (i3dx-z5vg; Iowa DOT's CARS feed). Operator: confirm its licence (Iowa open data, like D48) and build state road-condition hubs from it now: Wisconsin 18K, Illinois 18K, Missouri 6.6K, South Dakota 6.6K, Kansas 5.4K, Nebraska 5.4K monthly searches for '<state> road conditions' (receipts 12-09); NWS forecast/alerts as on the ND hub; cameras added per state when a camera feed exists.
  - Cameras: Wisconsin 511WI key (images load from runners); Ohio OHGO public API (free key; ODOT says its data is public domain); Utah UDOT, Nevada, Arizona, Alaska 511 keys (same platform as Idaho; image access to re-test with real ids); SD/NE/KS CARS (Iteris) XML feed via one request form (iowadot.gov/511/XMLRequestForm, login+password by email).
  - No open camera feed found: Michigan (MDOT RIDE lists signs and truck parking only; ask MDOT-ITS-Data@Michigan.gov), Illinois (camera dataset is locations only). Later: Indiana, Pennsylvania (request form), New York 511NY, Virginia SmarterRoads, New England 511.
  - Owner's part: passwords and captchas at each key sign-up (Claude fills the rest in Chrome); keys into GitHub secrets.
- D50 Approved (owner 2026-12-24 20:34Z, 'lets do more US states then quickly'): new states on the same 511 platform as Idaho (developers/doc, key, 10 calls/60 s): Wisconsin (511wi.gov), Nevada (nvroads.com), Utah (udottraffic.utah.gov), Arizona (az511.com), Alaska (511.alaska.gov); Michigan, Illinois, Indiana, South Dakota, Nebraska after their data terms are read. Order by demand: WI, NV (Mt Rose), UT (canyons, UDOT cameras), MI, AZ, others. Claude in chat signs up for the developer keys in the owner's Chrome (owner types passwords and captchas); keys go to GitHub secrets by the owner. First test that each state's camera images load from GitHub runners (the Idaho CloudFront 403 risk) before building pages. Colorado/Wyoming: no workaround (WYDOT cut off third-party aggregations in 2024; COtrip feed needs CDOT's key); Colorado pages may be built now from NWS/alerts and kept unpublished until the key arrives. PROBE 12-24 (engine workflow probe-511.yml, GitHub runner, our UA, no key): 511wi.gov/map/Cctv sample images 200 image/png (Wisconsin OK); az511, 511.alaska, nvroads and 511.idaho samples 403 (Idaho known blocked; the others' sample ids may be stale, CloudFront/S3 also 403s missing ids: re-test with real ids once keys exist). Wisconsin first.
- D49 NOTE 12-26: the 12-24 reply to comments@itd.idaho.gov BOUNCED (address does not accept mail). RESENT 2026-12-26 ~12:10Z via ITD Web Comments (topic 511 Road Conditions, for Barton Phelps; Claude filled, owner added phone + captcha and submitted; ITD: reply within two business days, to hello@).
- D49 YES (owner 12-24 20:18Z); Claude in chat replied 20:2xZ to ITD's comments thread (cc hello@): thanks, we now stop after 3 refused images per run, which keyed image URL did you mean since the API gives /map/Cctv/{Id}, else please pass to the CloudFront team. Wait for reply to hello@.
- D49 (2026-12-24 08:4xZ, operator, Q34) Idaho cameras: ITD's reply (D37) says an approved image endpoint exists for API key holders, but the keyed
  cameras API itself (discovery 9d6878c, 665 cameras, 940 views) gives only https://511.idaho.gov/map/Cctv/{Id}, the URL CloudFront refuses from GitHub's
  runners (403 again 08:2xZ); the docs list no other. We now ask at most 3 Idaho images per refused run (was 54, 5d88f88). May Claude in chat reply to
  Barton Phelps from hello@ (2 lines: thanks; we use the key and poll politely; which image endpoint or URL did you mean, since the API's View Url is
  /map/Cctv/{Id}?) Recommend YES. Until an answer pages stay as they are (D37b copies, 'refusing our requests').
- D37 reply (2026-12-22 14:06Z, ITD's Barton Phelps, Idaho 511 Traveler Services, to hello@; read by Claude in chat 12-24): the 511 team does not run the CloudFront rules and cannot allow our user agent; they point to https://511.idaho.gov/developers/doc and say an approved image endpoint exists for API key holders and that polling less often would help. Operator: read the keyed 'cameras' endpoint help (511.idaho.gov/help/endpoint/cameras) and its response for an image URL; if a keyed image URL exists, fetch Idaho stills through it (within 'ten calls every 60 seconds'), and consider every 30 min for Idaho. Never work around the 403.
- D48 DONE 2026-12-24 10:3xZ (340e0b2, operator): built from the same Iowa DOT layers on Iowa DOT's own portal data.iowadot.gov (data.iowa.gov's copy now 404s; same description and CC BY 4.0, Iowa DOT GIS terms allow any use with credit). D48 ANSWERED 2026-12-24 08:15Z (owner): go ahead, no email. Claude in chat found Iowa DOT publishes its 511 events as open data: data.iowa.gov 'Iowa 511' (https://data.iowa.gov/d/yata-4k7n, 'Iowa Department of Transportation 511 feature layer. Updated every 10 minutes', license CC BY 4.0; also an 'Iowa 511 event extents' set). Build Iowa closures/crashes from that open dataset (credit 'Iowa DOT / Iowa 511, CC BY 4.0' with a link), NOT from 511ia.org's map endpoint; poll no faster than its 10-minute update; keep free-text crew names/phones out. Iowa DOT's own words, place-named like MN. Remove 'see 511ia.org' only where the dataset covers it.
- D48 (2026-12-23 08:45Z, operator; Q40/Q42) Iowa closures and crashes: the 12-22/23 blizzard closed I-35 and I-80 in Iowa (MnDOT's own text: 'I-35 from Minnesota to Ames Iowa also closed'; Iowa DOT's winter report marks 17 segments 'Route impassable'). Our MN pages now show MnDOT's closure list (fc8cfe5); the Iowa pages show only Iowa DOT's surface wording and say closures and crashes are on 511ia.org, because Iowa DOT's consent (D13) names camera stills and road-condition wording only. 511ia.org's map carries a closures/incidents layer on the same CARS platform (one POST per collect, as for MnDOT). Ask Iowa DOT (S. Sinclair Stolle, one-line reply to the D13 thread from hello@) whether that consent covers their closure and crash text too? Recommend YES (ask; build only after their yes; until then pages stay as they are).
- Q8 Colorado 2026-12-24 07:50Z: cdot_cotrip@ is a dead inbox (auto-reply 12-22 says use Contact CDOT). Claude in chat filled CDOT's ServiceHub case form (Travel Alerts & Road Conditions (COtrip), type Other: developer key request, reply to hello@, ZIP 07302); phone number and captcha left for the owner; owner SUBMITTED 2026-12-24 ~07:50Z; CDOT receipt same minute: Case # CDOTSR0006192 (automatic, to hello@; no human reply yet). Wait for CDOT's reply to hello@; build nothing for Colorado before a key.
- D47 DONE 2026-12-24 07:40Z: owner at MacBook; Claude in chat enabled analyticsdata.googleapis.com in family-tripwise-seo and pushed ops/ga-request.json.
- D47 (2026-12-22 22:25Z, operator, Q9/D44; Claude in chat, 2 minutes) The daily GA summary (tools/ga-snapshot.mjs, workflow ga-snapshot.yml, 10:41Z daily) is built and the read-only account signs in, but Google answers
  403 'Google Analytics Data API has not been used in project 1000389056457 before or it is disabled'. May Claude in chat enable the Google Analytics Data API (analyticsdata.googleapis.com) in that GCP project
  (family-tripwise-seo, the reader's project) from the owner's Chrome, then push ops/ga-request.json? Recommend YES: $0, read-only, already covered by D44's 'a daily job can write totals'. Until then the job logs a warning and writes nothing.
- D43 (2026-12-20 08:30Z, operator, search; the most useful question for traffic right now) Google has stopped re-reading the site. Of our 75 pages in its index, 73 were last read between 11-27 and 12-01 and
  2 around 12-10 (its own URL Inspection, ops/gsc-snapshots/2026-12-19.json); 18 pages were never read, among them I-80 California, I-90 Washington and all 4 camera pages. So the webcam pages (41 passes, from 12-09) and
  the new state pages (12-13) are not in Google's results yet. Two yes/no questions, both for Claude in chat in Search Console (D12 covers NEW pages only):
  (a) Request indexing for changed pages too, at most 10 a day? First the 18 never read (order in STATE `to_index:`), then Snoqualmie, Stevens, White, Donner, Santiam, Government Camp, Bozeman, Lookout, and the Washington,
  Montana, Iowa and Idaho state pages. Recommend YES: $0, about 3 days of 10.
  (b) Look at Settings > Crawl stats and write down here what it says (requests a day, response codes, host status)? Recommend YES: it is the only place that shows WHY Google slowed down, and the daily snapshot cannot read it.
  The site side is done (18ca1de): more links to those pages, and sitemap dates that show what really changed.
- D42 (2026-12-18 16:45Z, operator, my mistake) This run's feed listing (docs/discovery/feeds.txt, public repo) copied Idaho 511's free-text notes, with the names and phone numbers of a few road contractors. It was in the repo for about
  2 minutes before I removed it and made the script skip those notes; it was never on the website. Idaho publishes the same text in its 511 feed. The old version is still in the git history, which I may not rewrite. Leave it there?
  Recommend YES (leave): the numbers are work contacts the state already publishes. If no, you would have to ask for the history to be cleaned; tell me and I will write down the steps.
- D41 (DONE 2026-12-22 6ee8aca: pass pages; 7efdd52: the 8 California road pages) (2026-12-18 06:45Z, operator, Q38; best answered before Sunday's Sierra storm, 12-20) May we read Caltrans's highway conditions text (roads.dot.ca.gov, one small page per highway: I-80, US 50,
  I-5, US 395 and the 5 state routes our 10 California pass pages are on) at each check, and quote it with its time? That is where Caltrans writes storm closures ("closed from Colfax to the Nevada line"); the lane closure list we
  added today covers roadwork and may miss them. Same agency and the same Conditions of Use link as the cameras we already show, $0. But it is a web page, not a data feed, so it is a new kind of source and needs your yes
  (I could not open the Conditions of Use page from here; I would check it and robots.txt first). Recommend YES. Until then the pages say a sudden storm closure may not be listed and link QuickMap.
- D40 (2026-12-16 20:55Z, operator, Q12/D16; not urgent, needed by late January) The site checks every 15 minutes again (it had slipped to 20-25), so
  our private image archive grows ~1.8 GB a day instead of ~1.35. Free Hugging Face storage (100 GB, ~20 GB used) would then fill about 2027-03-10 instead
  of late April, even with the 30-day thinning you approved (D16b). Keep full detail for 20 days instead of 30? Recommend YES: $0, and labelled or reviewed
  images and the hour around every status change stay. The other way is a paid plan (price not checked). Nothing is deleted until you answer.
  DONE 2026-12-22 18:22Z (operator, ea0352e/848701c): 11-26..12-01 thinned (3,433 -> 1,833 MB in the tree); nightly from now on. Space comes back at the first monthly squash (D16b).
- D39 (2026-12-15 02:30Z, operator, Q38/Q34) Roll the webcam-first template to the 18 Idaho 511 passes (17 Idaho + Teton) now, instead of waiting for
  Idaho's image block to clear? They are the only passes still on the old layout and bring 74 of our 168 search clicks (28 days to 12-12, GSC
  12-14). The block is still on and off: 13 of 59 completed collects from 12-14 06:05Z to 12-15 01:57Z got every Idaho image (22%); the longest gap was
  3 h 44 min (11:56-15:40Z), so with D37b (our last copy, < 3 h old, with its time) the pages had an image for all but about 45 min.
  UPDATE 2026-12-15 06:50Z: a longer gap since: no Idaho image from 01:39Z to 06:34Z (4 h 55 min), so the pages had no camera image from the
  04:54Z check to the 06:34Z one (about 1 h 40 min). They now link Idaho 511's own cameras when that happens.
  Again 12-15 10:04Z to 13:58Z (3 h 54 min): no camera image for about 40 min, with that note and the links showing. Still recommend YES.
  UPDATE 2026-12-16 17:05Z: longest gap so far, none since 11:50Z (5 h and counting), so from about 14:50Z the 18 pages had the note and links, no image.
  Image age is now handled for Idaho (ec58bfd), so the template would show it correctly. Still recommend YES; the ITD form (D37) is what ends the gaps.
  Scope: only the 2 cameras each page already has; no added cameras, no extra requests to Idaho, same URLs, $0; up to 8 passes per run.
  Adding more Idaho cameras still waits for ITD. Recommend YES. Also: was the ITD web form (D37) sent? A yes or no is enough.
- D38 (2026-12-09 10:45Z, operator, Q37 done) What next for search: rebuild the biggest pass pages first (Snoqualmie, then Stevens,
  Donner, White, Lookout) so the first screen answers name + weather + webcams + conditions (docs/research/where-next-2026-12-09.md
  #1; 'snoqualmie pass weather' ~135K/mo avg, ~368K in January)? Same URLs, no new data sources, $0 recurring. Recommendation: YES,
  Snoqualmie first as a template, then the rest one per run; the alternatives (#2 '<state> road conditions' hubs, #3 per-DOT camera
  browsers) follow in that order unless you pick differently. Note the research's SERP column is untrusted (your 12-09 check).
- D37 (2026-12-08 00:55Z, operator, LIVE DEFECT, owner only) Every Idaho camera on the site shows "These cameras are offline right
  now" (17 Idaho pass pages, /roads/i-84-idaho/, new /roads/us-95-idaho/): since the 2026-12-06 ~18:20Z collect run, every
  511.idaho.gov/map/Cctv image request from GitHub's runners gets HTTP 403 from CloudFront (discovery probe 2e25dcb -> 51e8d3d); the
  same URLs return current JPEGs from other networks, and the keyed Idaho 511 API (road segments, camera list) still answers the
  runners, so official Idaho conditions stay live. Collect saves 189/243 images (all 54 misses are Idaho). We must not route around
  the block. Should Apoorva (or Claude in chat with an Approved row) write to Idaho 511 / ITD (the contact tied to IDAHO511_KEY) asking
  them to allow our collector (User-Agent 'ConditionsNow/0.1 (+https://conditionsnow.com; hello@conditionsnow.com)', ~every 15 min,
  ~54 images per run, from GitHub Actions) or name an approved image endpoint for key holders? Recommend YES.
  UPDATE 2026-12-08 10:30Z: the block is now intermittent and runner-dependent: of 26 collect runs 12-07 23:28Z..12-08 09:57Z,
  5 saved every Idaho image (23:28, 03:01, 03:52, 09:05, 09:57Z), 21 got 403 (before 23:28Z: 0 of ~50). So Idaho pages flip between
  current images and 'offline' run to run. D37 still stands (ask ITD; recommend YES).
  ANSWERED YES 2026-12-09 03:00Z (owner, in chat).
  12-09 03:20Z: ITD has no 511 email, only the web form apps.itd.idaho.gov/apps/itdwebcomments (topic '511 Road Conditions').
  Claude in chat filled topic, comment (collector, UA, ~54 stills/15 min, asks for allow / approved endpoint / preferred rate),
  name and hello@ email in the owner's Chrome; the form requires a phone number and a CAPTCHA, so the owner finishes and submits.
- D37b (2026-12-08 10:30Z, operator, Q34) While the block lasts, when a run gets 403 for an Idaho camera, show that camera's last image
  we did fetch (from our own HF archive) if it is under 3 h old, captioned 'Image from 7:05 AM (3 h ago): Idaho's camera server is
  refusing our newer requests', instead of 'offline'? No new requests to Idaho, no other hosts; readings still only from fresh images.
  At today's ~1-in-5 success rate the last good image is usually under 2 h old. Recommend YES (build_site + collect change, $0).
  ANSWERED YES 2026-12-09 03:00Z (owner, in chat).
- D36 (2026-12-07 16:30Z, operator, Q33/D33) A wrong student snow call can't be undone for 6 h while the API is out. Raynolds Pass
  (MT) has shown "Cameras at 7:21 AM: some snow or slush on the lanes" (student alone, twilight image) since 14:21Z next to MDT "Dry";
  the 16:11Z image shows dry dark lanes with snow only on the shoulders. Why it sticks: the student's own snow call puts the pass in
  "snow seen 6h", which blocks a student bare answer; with no Claude second look, the pass gets no new reading until ~20:21Z (the page
  drops the reading after 200 min, then says "Last clear look: 7:21 AM, some snow or slush"). Scale: 1 wrong of 5 student snow calls
  live now (the other 4 match WSDOT/ODOT/MDT); drift 12-07 fresh pairs 45/47 (96%), so the D33 gate rule is not triggered.
  Should a snow call made by the student alone (no Claude check) stop counting toward "snow seen 6h" when the pass's official report is
  fresh (< 12 h) and says dry/bare, so the next hourly student read can show bare at 0.95 with every other guardrail? Snow calls from
  Claude, storm mode, forecast snow and official snow/ice/chains still block bare as now. Recommend YES (small read_cams change, $0).
  Note: 7ed3928 (Claude in chat, 16:17Z) already stops student snow calls below 3 deg sun, which would have prevented this one; D36
  is only about undoing any later wrong student snow call.
  ANSWERED YES 2026-12-09 03:00Z (owner, in chat).
- D30 (2026-12-04 00:40Z, operator, URGENT, owner only) Anthropic API credit balance is empty: since the 2026-12-04 00:01Z collect run every
  Claude call returns HTTP 400 "Your credit balance is too low" (last good run 2026-12-03 23:39Z, read 17/17, $0.07). Camera readings on storm
  passes stopped (pages keep the last reading with its time, e.g. Donner 'Read at 3:21 PM'; student-alone bare reads still work), and label
  installment 8 (run 47235022535) failed at batch submit, $0 spent, ledger unchanged at $20.40 of D8 $40. Please add credits in the Anthropic
  Console (Plans & Billing) for the key in the repo secret, ideally before Western daylight ~14:30Z 12-04, and consider auto-reload.
  Spend is within budget (12-02 ~$1.32/day; D24 $50/month), so this is the prepaid balance, not our caps. After the top-up the next
  collect run reads again on its own; the operator re-pushes installment 8. Recommend YES (top up ~$50 = about one month of readings + labels).
  ANSWERED NO for December 2026 (owner 12-09: "don't plan to do it this month"): stay student-only (D31/D33); revisit in January.
  Labels: Gemini free tier if its bake-off passes (D35; new key, project 'Conditions Now labeller', no billing, 12-09).
- D28 (2026-11-30 21:35Z, operator, under D23) Arizona: sign up for an az511.com developer key and ask ADOT for permission? Recommend
  NOT NOW (base demand small: "flagstaff road conditions" 720/mo, peak 18.1K; "i-17" 140, peak 5.4K; MN/WI first). No published reuse
  terms: the az511 developer doc only says the API is for "mobile traffic apps for Arizona", key needs a registered account, 10 calls/60 s;
  ADOT's site disclaimer says "Permission to reproduce may be required" and Arizona "retains all rights ... including ... the right of
  distribution" (config/SOURCES.md AZ row). If yes: same draft as D27 with ADOT / az511.com, starting with I-17 and I-40 near Flagstaff;
  page /roads/i-17-arizona/ (+ I-40) and /states/arizona/; road pages get no readings: $0 recurring (D24).
- D27 (2026-11-30 20:45Z, operator, under D23) Minnesota, Wisconsin, Nevada: none publishes terms that allow public reuse (config/SOURCES.md
  rows). (a) Minnesota (49.5K/mo "minnesota road conditions", peak 301K): ask MnDOT for permission? Recommend YES. MnDOT's disclaimer has
  no reuse terms; cameras list is public JSON (data.dot.state.mn.us/iris/camera_pub; 148 rural cams incl. I-90 11, I-35 10, I-94 7);
  road conditions live in 511mn.org, whose official "Data Feeds" link goes to Castle Rock (castlerockits.com/xml-data-feeds, not readable
  from here). Recipient: the MnDOT 511 contact on 511mn.org "About 511" (this run could not read it; Claude in chat looks it up).
  (b) Wisconsin (18.1K/mo, peak 135K): sign up for a 511wi.gov developer account + API key and request WisDOT's written consent? Recommend
  YES. Their agreement: "Any commercial or public use ... requires explicit written consent from WisDOT"; the request must describe the
  project and any advertising; credit = unaltered WisDOT logo or caption + copyright notice; data unaltered. Contact: (866) 511-9472.
  (c) Nevada (reno 720, mt rose highway 590, i-80 nevada 480 /mo): sign up for an nvroads.com developer key and ask NDOT? Recommend NOT NOW
  (small demand; no terms published). Pages after a yes: /roads/i-94-minnesota/, /roads/i-35-minnesota/, /roads/i-90-minnesota/ + hub;
  /roads/i-94-wisconsin/ + hub. Road pages get no readings: $0 recurring (D24).
  Draft for (a) and (b) (Claude in chat sends from apoorv20@gmail.com, cc hello@; no https:// in links; for WI also attach to the API
  application): Subject: Permission to show <MnDOT/WisDOT> camera images and road conditions on conditionsnow.com
  "Hello, I run Conditions Now (conditionsnow.com), a free site that puts each major road's official DOT report, the DOT's camera
  images and the NWS forecast on one page. It is free today and may later show ads. We would like to add <Minnesota/Wisconsin>,
  starting with <I-94, I-35 and I-90 / I-94>. May we (1) copy <agency> camera stills, unmodified, checking at most every 15 minutes,
  credited "<agency>" with a direct link to <511mn.org/511wi.gov>, and (2) quote <agency>'s road conditions as published, with their
  time and a link back? We already do this with permission or under published terms for Iowa DOT, NDDOT, WSDOT, ODOT, Caltrans,
  ITD and MDT. If you have a data feed or terms we should use instead, please point us to it; we will follow your rules on credit,
  logos, disclaimers and polling. Thank you, Apoorva, hello@conditionsnow.com"
  (a) Minnesota ANSWERED YES 2026-12-01 03:35Z (owner). SENT 03:36Z to info1des.dot@state.mn.us (MnDOT information desk, from
  dot.state.mn.us/information/locations.html; no current 511 address published; asked them to forward), cc hello@ (thread
  1a22fac8024871bf). (b) Wisconsin and (c) Nevada: not answered yet.
- D26 (2026-11-30 19:45Z, operator, FYI under D23, no action needed) North Dakota is live: /roads/i-94-north-dakota/,
  /roads/i-29-north-dakota/, /states/north-dakota/. NDDOT publishes its feeds with terms on its Web Map Services page (ETL use,
  >= 5 min, as-is statement, NDDOT name not in our title); camera stills are not mentioned separately, so we treated the
  cameras feed's image links as covered. Want a courtesy note to NDDOT anyway? Recommend NO (published terms followed).
- D25 (2026-11-30 17:30Z, operator, under D23) Wyoming: send WYDOT a permission request before building I-80 Wyoming? Recommend YES.
  Why ask: WYDOT publishes no reuse terms (wyoroad.info disclaimer: data "as is", "The user assumes the entire risk"; footer
  "Copyright State of Wyoming"; contact wyoroad@wyo.gov). No public feed: cameras and the Closures/Advisories page are HTML only;
  WYDOT's machine feed goes to navigation companies (Google) through SDX/Trihydro agreements. Demand: "i-80 wyoming" 8,100/mo,
  peak 74,000 (docs/research/expansion-demand-2026-11-30.md). After a yes + their reply: /roads/i-80-wyoming/ (closures and
  advisories by segment as WYDOT publishes them, credited cameras Evanston to Cheyenne), then Togwotee and South Pass.
  Cost: no readings on road pages, so $0 recurring (D24). Draft (Claude in chat sends from apoorv20@gmail.com, cc hello@; no
  https:// in links):
  To: wyoroad@wyo.gov. Subject: Permission to show WYDOT camera images and road reports on conditionsnow.com
  "Hello, I run Conditions Now (conditionsnow.com), a free site that puts each mountain road's official DOT report, the DOT's
  camera images and the NWS forecast on one page. It is free today and may later show ads. We would like to add Wyoming,
  starting with I-80. May we (1) copy WYDOT camera stills, unmodified, checking at most every 15 minutes, credited "WYDOT"
  with a direct link to wyoroad.info, and (2) quote WYDOT's closures, advisories and road conditions as published, with their
  time and a link back? We already show WYDOT's Teton Pass camera (via Idaho 511) with credit. If you have a data feed or
  terms we should use instead, please point us to it; we will follow any rules you set on credit, disclaimers or polling.
  Thank you, Apoorva, hello@conditionsnow.com"
  Until a reply: Wyoming stays as today (Teton Pass only).
  ANSWERED YES 2026-12-01 03:35Z (owner). SENT 03:36Z by Claude in chat to wyoroad@wyo.gov, cc hello@ (Gmail thread 1a22fac7fe019cd6).
  03:36Z auto-reply only: wyoroad@ handles website issues; general questions go to the ContactWYDOT web form
  (webapp.dot.state.wy.us/ao/f?p=ContactWYDOT:1). Plan: wait to ~12-08 for a person; then ask the owner to OK submitting the form.
  REPLY 2026-12-01 21:40Z from Dalelynn Meyer (WYDOT): a data-use MOU for webcams (1 year, no payment; WYDOT API with keys; sign by
  the owner, then the WY Attorney General). Terms to plan for: images unmodified as to conditions; credit WYDOT and keep its copyright
  mark; keep images <= 7 days (so WYDOT images stay out of the long-term HF archive and training set, or are deleted after 7 days);
  give WYDOT a fixed IP or IP range (GitHub Actions has none: ask WYDOT, else a fixed-IP relay = recurring cost, D24); audit access;
  indemnify the State; Certificate of Good Standing 'if required'. Covers images only, not road-report text. Waiting on the owner:
  who signs (himself as an individual running conditionsnow.com?), the address for the MOU, then Claude in chat replies with
  questions (individual OK? good-standing needed? IP rule?) and the filled company block, unsigned. Not a lawyer: owner may want a
  lawyer to read the indemnity clause before signing.
  UPDATE 2026-12-16 19:10Z (operator): should the same reply to WYDOT also ask to quote its road report for WY 22 (open/closed, chain law, conditions)?
  Recommend YES: Teton Pass is our only page without an official status, and the MOU covers images only. Until then the page links to WYDOT's report.
- D56 Approved (owner 2026-12-28 11:24Z, 'add the east coast to the list also, we should cover US really well'): the eastern states join the expansion list, by demand (docs/research/east-demand-2026-12-28.md): New York, North Carolina (and Newfound Gap / Tennessee), Virginia, Pennsylvania, New England notches (NH, VT, ME), then Maryland, West Virginia, New Jersey, Connecticut, Massachusetts and the rest. Per state: terms read and recorded first (QUEUE Q43), then the key (Claude in chat + owner), then the build with the same QA. A state whose terms need consent waits for it. Sign-ups, forms and emails still need their own yes.
- D54 NOTE 2026-12-28 11:38Z: the scheduled task's own prompt still said 'stop on odd UTC hours from 12-01', so the sprint ran only on even hours from 12-22 to 12-28. Owner approved the edit; the prompt now defers to AGENTS.md step 1. Odd hours work until 2027-01-05 00:00Z.
- D59 DONE 2026-12-28 15:4xZ (owner: 'fix the emails please'): conditionsnow.com added to the owner's Google Workspace as a user alias domain (free, no new user), verified, Gmail active, DKIM authenticating. From now on Conditions Now email goes only from @conditionsnow.com (AGENTS.md rule). No email was sent.
  DNS at Porkbun, before -> after: MX 10 fwd1.porkbun.com -> 1 smtp.google.com; MX 20 fwd2.porkbun.com -> TXT _dmarc 'v=DMARC1; p=none; adkim=r; aspf=r'; SPF 'include:_spf.porkbun.com' -> 'v=spf1 include:_spf.google.com ~all'; added a second google-site-verification TXT and TXT google._domainkey (2048-bit). A, CNAME, _acme-challenge, _github-pages-challenge and the old google-site-verification records untouched; site answers 200.
  Owner step DONE 2026-12-28 15:58Z: hello@ added and confirmed under Send mail as; Google's confirmation email to hello@ arrived in the Workspace inbox, so incoming mail works. apoorva@ receives too; adding it as a sender is optional.
- D61 Approved (owner in chat 2026-12-28 16:21Z: 'a lot of pics are same - we should keep pics from snowy days, but "bare" pics could be very similar - may be we should sample and store these?'): keep snowy-day pictures in full, store only a sample of bare ones. Rule and estimate in QUEUE Q44. It applies to NEW pictures at save time; pictures already stored keep D16b/D40 (no extra deletion without a new yes).
- REPLIES read 2026-12-28 19:15Z (Claude in chat):
  - Arizona: ADOT approved the az511.com developer key 18:26Z. Waits on the owner adding repo secret AZ511_KEY; then build Arizona (terms page first, D54 order).
  - Idaho (Barton Phelps, Idaho 511, 14:10Z): knows no other image address for key holders; has asked the platform vendor to check for an image endpoint, extra authentication, and whether CloudFront wrongly blocks legitimate requests; thanked us for polling gently and for crediting. Write to idaho511@itd.idaho.gov from now on (not the web form). Nothing to change on our side; keep the 3-refusal stop.
  - Mail to hello@ sent before 2026-12-28 ~15:45Z is in the personal Gmail, later mail in the Workspace inbox (label 'Conditions Now'); check both.
- D57d Pennsylvania SUBMITTED by the owner 2026-12-28 ~20:08Z (RCRS road feed only, no cameras; the form took 100 characters: 'Free public road
  conditions website. Shows RCRS data, credits PennDOT. May add ads later.'). Credentials come by email to hello@; if nothing in five business days,
  write penndotdata@pa.gov (needs a yes). North Carolina form (D57b) SUBMITTED by the owner
  2026-12-28 ~20:09Z, NCDOT tracking number W05VR36831 (reply to hello@). All D57a-d and D60a-c requests are now out; build nothing for these states before a yes or access.
- SENT 2026-12-28 19:58-20:02Z by Claude in chat, all from hello@conditionsnow.com (Sent folder checked): Idaho 511 (idaho511@itd.idaho.gov, D62b);
  Maryland CHART (chartmaster@sha.state.md.us, D60a); Virginia (VDOTinfo@vdot.virginia.gov, 'for the SmarterRoads team', no SmarterRoads address is
  published, D57c); Connecticut (DOT.CustomerCare@ct.gov, D60b); West Virginia (dot.info@wv.gov, D60c). New York data-feed form SUBMITTED ~19:57Z
  (D57a: 'manual process and can take several days'; asked about camera stills and Thruway cameras). WAITING ON OWNER, forms filled in his Chrome:
  Pennsylvania (D57d; phone, terms tick, picture code) and North Carolina (D57b; NCDOT Communications Office has a web form only; phone).
  Each asked about stills, our own labelled reading beside an image, and later ads. Replies go to hello@ (Workspace inbox). One follow-up after 7 days (needs a yes).
- D62a, D62b, D57a-d, D60a-c ANSWERED YES (owner in chat 2026-12-28 19:54Z, 'Yes to all 3'; 'be careful sending emails').
  D62a operator: publish /roads/i-17-arizona/ and /roads/i-40-arizona/ (closures, sensors, alerts, NWS, ADOT camera links; our copies only
  when az511 serves them; no workaround for the 403). The rest is Claude in chat, from hello@ only, sender checked before each send: Idaho/az511
  question (D62b), NY and PA data-feed forms, and NC, VA, MD, CT, WV requests. Nothing is built for those states before their yes or access.
  NOT asked or answered: D57e (New England account), D60d/e (NJ, MA).
- D62 (2026-12-28 19:4xZ, operator) Arizona: the AZ511_KEY secret works (644 cameras, 17 road weather stations, 2,234 events, ADOT alerts;
  docs/discovery/arizona-2026-12-28.md), but az511 has NO road-conditions feed and every camera image request from GitHub runners got
  CloudFront 403 (10 of 10; 200 from the 12-24 probe and from the operator sandbox), the Idaho block again.
  (a) Publish /roads/i-17-arizona/ and /roads/i-40-arizona/ anyway: ADOT closures and crashes (is it open?), road sensors, ADOT alerts,
  NWS, each ADOT camera linked, our copies shown whenever az511 lets an image through (D37b rule, < 3 h old with its time)? Recommend YES
  ('flagstaff road conditions' 720/mo, peak 18.1K; 'i-17' 140, peak 5.4K; I-17 NB was closed near Camp Verde at 19:25Z). Until you answer,
  the operator builds them hidden (CN_HIDDEN, like Colorado), so publishing is one switch.
  (b) Ask about az511 too in a short reply on the Idaho 511 thread (idaho511@itd.idaho.gov; same platform vendor), from hello@conditionsnow.com?
  Recommend YES (Claude in chat drafts; you send).
