# Agent instructions: Conditions Now (conditionsnow.com)

## Product
Live mountain-pass and road conditions in one place: the official DOT report, the DOT's own camera images (served from our
copies), the NWS forecast, and soon our own reading of each camera image. Free site first; revenue later from search traffic
(affiliate, ads) and small data sales. The moat is a cheap, accurate camera-reading model (labels and training live in the
private repo `agarg21/cam-conditions-engine`; raw images and per-image labels live in the private HF dataset
`agarg20/conditionsnow-cams`). Plan and decisions: Claude project docs `claude/conditionsnow-plan.md` and
`claude/design-ml-costs.md` (summarised in this repo's `ops/STATE.md`).

## What users ask (search intent, 2026-11-27)
Right now / today; open or closed; snow on the road or falling; chains or traction rules; cameras; accidents and traffic;
tomorrow / this weekend; elevation, drive time, map; summer: smoke, fires, construction. Pages answer these in that order,
with "unknown" rather than a guess. Details: `docs/research/` and `docs/bakeoff/`.

## Repo map
- `scripts/collect.py` (every ~15 min via `.github/workflows/collect.yml`, self-chaining), `scripts/build_site.py`,
  `scripts/hf_push.py` (one HF commit per collect run; upload_hf.py kept for manual use), `scripts/keep.py` (public-only copy carried between runs in the Actions cache: never put readings or labels in it), `scripts/nws.py` (all api.weather.gov requests, shared by the storm check and the build; last answers in `keep/nws/`), `scripts/reports.py` (official report feeds: last good answers in `keep/reports/`, shown up to 60 min with their check time, then "Report not loaded"; a failed check is never "No current report" and adds no status row), `scripts/closures.py` (Caltrans lane closures on the 10 California passes and 8 California road pages, config `lcs`), `scripts/ca_roads.py` (Caltrans's highway conditions text, roads.dot.ca.gov, OWNER D41: statements that name a California pass's or road page's places, config `ca_roads` in passes.json and corridors.json; storm closures are written there first), `scripts/signs.py` (Caltrans roadside signs that say why traffic is held; asked only while a checkpoint holds all traffic), `scripts/wa_alerts.py` (WSDOT crashes and closures on the 9 Washington passes, config `wsdot_road`), `scripts/or_incidents.py` (the same from ODOT incidents on the 14 Oregon passes, config `odot_road`), `scripts/id_events.py` (the same from Idaho 511 events on the 17 Idaho passes, config `idaho_road`, `config/id-roads.json`), `scripts/discover.py` (+ discover.yml), `scripts/bakeoff.py` (+ bakeoff.yml; trigger by pushing
  `ops/bakeoff-request.json`).
- `tests/wa_pass_report.py`: WSDOT report texts and whether they close the road (no network). Run it after touching `scripts/wa_alerts.py`; add WSDOT's own words when a page misread them.
- `tests/wa_dropped_notice.py`: a WSDOT notice with a time that left the report before that time (no network). Run it too after touching `scripts/wa_alerts.py`.
- `tests/wa_blocked_lanes.py`: alerts that block a direction without the closed flag ("blocking northbound lanes"; no network). Run it after touching `says_shut()` or `blocked_now()` in `scripts/wa_alerts.py`.
- `tests/odot_incidents.py`, `tests/idaho_events.py`: which ODOT incidents and Idaho 511 events close a road (no network). Run them after touching `scripts/or_incidents.py`, `scripts/id_events.py` or `scripts/wa_alerts.py`.
- `tests/nws_alert_end.py`: the end of an NWS alert whose `ends` field is empty (avalanche warnings), and its words (no network). Run it after touching `trimmed()` / `stated_end()` in `scripts/nws.py` or `alert_span()`.
- `tests/nws_storm.py`: what a snow squall warning or storm statement says of its hazard, impact and highways (they have no "* WHAT"), and that it leads the alerts while it is on (no network). Run it after touching `storm_says()` / `opening()` / `said()` in `scripts/nws.py` or `alert_span()`.
- `tests/nws_newest.py`: an older NWS forecast never replaces a newer one (made-up answers, no network). Run it after touching `refresh()` in `scripts/nws.py`.
- `tests/mdt_codes.py`, `tests/surface_words.py`: MDT's codes, and the colour and headline of every agency's road words (no network). Run them after touching `classify()`, `snow_spread()` or the MDT functions.
- `tests/special_snow.py`: Idaho 511's "Drifting Snow" beside a "Wet" surface: colour, answer and board row agree (no network). Run it after touching `special_snow()`, `answers()`, `classify()` or `report_words()`.
- `tests/road_cards.py`: what a road page says of cameras whose agency sent its 'unavailable' card (no network). Run it after touching `road_cards()`, `missed_cams()` or `no_cams_html()`.
- `tests/closed_segments.py`: a road page whose agency's road report marks sections closed says where and which way ('I-94 closed westbound, Richardton to Antelope'), never a bare 'Closed' (no network). Run it after touching `closed_label()` or `hot_rank()`.
- `tests/mn_segments.py`: MnDOT 511 winter-driving wording -> level and verdict order, MnDOT's 'Between A and B' as 'A to B', I-94 rows west to east, I-35 rows south to north with its I-35E/I-35W branches (`mn_routes`) and the closed headline (no network). Run it after touching `mn_level()`, `mn_rank()`, `mn_where()` or `mn_segments()`.
- `tests/mn_events.py`: MnDOT's closures and crashes (`scripts/mn_events.py`, `mn_events.json`, one POST per collect to classic.511mn.org) on the MN road pages and hub: which close the road, place, branches, planned work, later starts, private sentences (no network). Run it after touching `scripts/mn_events.py` or `mn_road_rows()`.
- `tests/ia_forecast.py`: Iowa DOT's 6-hour forecast is left out where it names no snow or ice while NWS has a snow or ice alert out there (blizzard 2026-12-23; no network). Run it after touching `snow_alerts()`, `ia_fc_shown()` or the Iowa forecast lines.
- `tests/ia_classes.py`: the Iowa hub's classes from Iowa DOT's titles ('Travel is not advised.' is travel not advised, never 'wording we can place'; blizzard 2026-12-24; no network). Run it after touching `IA_CLASSES`, `ia_class()`, `ia_statewide()` or `ia_statewide_html()`.
- `tests/ia_stretch.py`: an Iowa road page's and board row's headline names where 'Route impassable' or 'Travel is not advised' holds ('Route impassable, Exit 111 (near Ames) to the Minnesota Border'; 'in N stretches' when split; blizzard 2026-12-24; no network). Run it after touching `ia_stretch_label()`, `ia_ends()` or `hot_rank()`.
- `tests/nd_lapsed.py`: an NDDOT closure alert past its own end time is kept while NDDOT's road report still says closed there (no network). Run it after touching `nd_still_closed()`, `nd_alert_rows()` or `nd_statewide()`.
- `tests/ca_roads.py`: which statements of Caltrans's highway text a pass page quotes and which close the road (no network). Run it after touching `scripts/ca_roads.py`, `hw_none()`, `highway_html()`, `shut_words()`, `road_closures_html()` or `hw_road_none()`.
- `tests/caltrans_spread.py`: how a California road row says where its chain controls are, and that only a gate Caltrans lists as "Winter Closure" gives up the headline (no network). Run it after touching `cc_winter()`, `cc_spread()`, `cc_roads()`, `cc_at()` or `CC_CODES`.
- `tests/caltrans_names.py`: Caltrans's checkpoint names in plain words, signs that never ask for chains, two chain rules on one road, one direction held (no network). Also how strict a headline's rule is (`cc_strict()`: the California camera index and its 'worst on our pages' put R-2 before R-1). Run it after touching `cc_way()`, `cc_held()`, `cc_strict()`, `cc_plain()`, `cc_places()`, `cc_shared()`, `caltrans_segments()` or `caltrans_status()`.
- `scripts/midwest.py` + `tests/midwest_words.py`: state hubs from Iowa DOT's CC BY 4.0 Midwest winter road conditions (OWNER D51/D52; `/states/{kansas,wisconsin,south-dakota,nebraska}/`, one GET and one file per state, normal rows kept as counts): the class comes from the state's own words, never Iowa DOT's 0-3 remap; stale, blank and rows Iowa DOT's copy stopped reading (2 h behind its newest read) are 'no current report', never clear or closed (no network). Illinois (OWNER D53, `/states/illinois/`) comes from IDOT's own public layer instead (`STATES['IL']`, `slim_idot()`, `il_row()`): no time per row, so the layer's lastEditDate from a second file (`midwest_il_layer.json`) is every row's time, and 3 h without a rewrite makes every row 'no current report'. Run it after touching `scripts/midwest.py` or `midwest_hub_html()`.
- `tests/udot_status.py`: UDOT's road report on the Utah passes (OWNER D54; `udot_status()`, config `udot_road` segment Ids + `udot_rwis` MountainPassId; feeds `udot_roadconditions.json` + `udot_mountainpasses.json`, 2 keyed calls per collect, UDOT_KEY): both directions in one line, 'None' = no restriction, the road sensor only while < 2 h old and never coloured, 'No Report' = no report (no network). Run it after touching `udot_status()`, `udot_said()` or `udot_rwis()`. UDOT's offline card is a PNG, so `image_problem()` already refuses it ('not_jpeg'); Brighton's camera is an animated GIF and is left out.
- `tests/chain_rules.py`: config/chain-rules.json on pass pages: every entry has a read date and official https sources; a pass's own entry under `passes` (the Cottonwood Canyons' Class 3 traction law, a string value = another pass's entry) replaces its state's section; `{lead, items}` = a line with its short list (no network). Run it after touching `rules_html()`, `rule_li()` or config/chain-rules.json.
- `tests/board_change.py`: the board row's "Changed" note names the old and the new headline (no network). Run it after touching `last_change()` or `changed_tag()`.
- `scripts/lastmod.py` + `tests/lastmod.py`: `<lastmod>` per page in the sitemap = its last real change (own frame, official status, or a page it lists), memory in `keep/lastmod.json`. Never put the build date back.
- `tests/ut_events.py`: UDOT events on the 7 Utah passes: road-name variants, rows past a canyon mouth or naming the route only as a cross street stay off, and slim() keeps no contact, phone, email or link (no network). Run it after touching `scripts/ut_events.py`, `id_events.py` or config/ut-roads.json.
- `scripts/oh_ohgo.py` + `tests/oh_ohgo.py`: ODOT Ohio OHGO (OWNER D54; key OHGO_KEY in the Authorization header only): `ohgo_wx.json` (165 RWIS sites; missing codes -9999999/-1/'None' -> None; sensor times are Ohio local, no zone: `local_time()`) and `ohgo_incidents.json` (no phone/email/link sentence, no 'Contact:' tail, no named crew; a 200 error body is no answer, never 'no incidents'), 2 calls per collect; `statewide()` for /states/ohio/ (D54 build 1b: ODOT has no statewide road report, so closures + RWIS point readings, whole-word sensor classes, 'Watch' = amber never ice, 'Unknown' or > 3 h = no current reading, never dry; `ohio_hub_html()` in build_site.py); `statewide(route='I-70')` for the Ohio road pages /roads/i-{70,71,75}-ohio/ (build 1c, corridors.json source 'ohgo': the route's sensor sites and incidents only, `ohgo_road_page()`; never 'I-71 northbound closed' as a headline, ODOT's sentence says where; partial closures are a caution chip and on the road label; `nothing()` keeps the hub up when OHGO did not load) (no network). Run it after touching either, `ohio_hub_html()` or `ohgo_road_page()`.
- `scripts/mo_names.py` + `tests/mo_names.py`: names MoDOT's winter road-condition lines once, by hand (D54 Missouri; docs/discovery/missouri-names-2026-12-26.md): MoDOT's WRC levels 1-4 are disjoint (1,164 lines; add them up), DATA_ID = Iowa DOT's SEGMENT_ID (route from Iowa's CC BY copy, 'MO AW' -> 'Route AW', a designation MoDOT lacks swapped: US 5 -> MO 5), else MoDOT's road layer under 2 of 3 points ('I-70/US 40'), counties + nearest city per end from MoDOT's map layers -> `config/mo-segments.json` (no conditions; the collect reads those live). Run the test after touching either.
- Missouri hub (D54 build 1, `/states/missouri/`): `midwest.STATES['MO']` reads MoDOT's own map service (`slim_modot()`: names from config/mo-segments.json, our read time since MoDOT gives none; `slim_closures()`: one `find` over closed layers 13/14/17, both directions one row, no staff ids or private sentences; a closure error is no answer) and `mo_closures_html()` in build_site.py; tests in `tests/midwest_words.py` and `tests/mo_hub.py` (escaped chips, closure list failures; run after touching `midwest_hub_html()` or `mo_closures_html()`).
- `tests/refused_stop.py`: after 3 Idaho 511 image 403s in a row a collect stops asking Idaho for that run (ITD asked us to poll less, D37 reply); the rest keep the 403, other servers untouched (no network). Run it after touching `camera()`, `Hosts` or `in_turn()` in `scripts/collect.py`.
- `tests/strip_pick.py`: the 3-hour summit strip picks its frames per pass, so a pass whose image was saved in only a few runs (Idaho 511 refusing most) still gets them (fake HF, no network). Run it after touching `summit_strips()` or `pick_strip_folders()`.
- `tests/archive_thin.py`: the D16b/D40 thinning keeps hourly, status-change, labelled/reviewed, Claude-read and snow-hinted frames plus all JSON, and rebuilt shards match the old bytes (no network). Run it after touching `scripts/archive_thin.py`, `archive_index.index_day()` or `archive_pack.build_shards()`.
- `tools/gsc-snapshot.mjs` + `.github/workflows/gsc-snapshot.yml`: daily read-only Search Console snapshot (pages, indexing) to
  `ops/gsc-snapshots/`; query rows only in the private HF dataset `gsc/`. Read it instead of opening Search Console.
- `config/passes.json` (ready passes), `config/SOURCES.md`, `docs/design/design-system.md` (tokens; no raw colours or sizes).
- Secrets: ANTHROPIC_API_KEY, WSDOT_ACCESS_CODE, HF_TOKEN, IDAHO511_KEY, ODOT_KEY, UDOT_KEY, GSC_SERVICE_ACCOUNT_JSON (read-only Search Console). Never print, commit or move them.

## Operator cycle (scheduled task: every 2 hours from 2026-11-27; hourly 2026-11-28 to 2026-12-01 for the expansion sprint, D10)
1. Lock: if `ops/STATE.md` `run:` is not `none` and started < 55 min ago, stop. Older = previous run died; take over its item and
   say so. From 2026-12-01 00:00Z the task still fires hourly: on odd UTC hours, stop at once (back to every 2 hours). EXCEPT the D45
   sprint: from 2026-12-22 to 2027-01-05 00:00Z run on odd hours too (owner: "sprint mode to do them faster"; extended by D54); order in OWNER D54.
2. Claim: set `run:`, commit "ops: claim run", push fast-forward.
3. Pick: continue `active:` or take the first unblocked item in `ops/QUEUE.md`. Live-site defect first. Never invent work.
4. Do one bounded piece (about 45 min). Expansion sprint (D10): adding passes from one already-approved feed counts as one
   piece, up to 8 passes per run (verify every camera image and status source; same QA). Check the live site after any site change (`release` = the collect workflow
   deploys on push; confirm the change on https://conditionsnow.com). Run `python3 -m py_compile scripts/*.py`, a local
   `build_site.py` against a sample run, and Playwright at 390 and 1280 px (no horizontal overflow, no console errors)
   before pushing site changes.
5. Record: update QUEUE (≤15 items; move finished items verbatim to ops/queue-done-YYYY-MM.md), STATE (≤6 KB: active, holds, last run; add new public URLs to `to_index:` (D12); set `run: none` when done), append ≤6 lines to `ops/runs/YYYY-MM.md`,
   real questions to `ops/OWNER.md` as yes/no with a recommendation. Commit, push fast-forward
   (if rejected: `git pull --no-rebase` once; bots also commit docs/discovery and docs/bakeoff).
6. Final message (owner's phone): ≤4 short lines: what shipped (URL), what was learned (one number), any owner question.

## Rules that never relax
- Email (Claude in chat only): the Gmail connector rewrites EVERY link or bare domain into a google.com/url redirect, in plain
  text and in <a href> alike (re-tested 2026-12-01: 'conditionsnow.com' without a scheme was rewritten too). So send htmlBody, where
  the reader sees only the link text (the domain), and write domains in the plain-text part as 'conditionsnow[.]com'. Check the
  sent copy.
- External actions need an Approved row in `ops/OWNER.md`: emails, outreach, posting, accounts, sign-ups, form submissions,
  Search Console changes, purchases, paid API spend beyond approved budgets, new data-source terms.
- Data sources: credit every agency; ODOT terms: mirror images (never hotlink) and keep ODOT's disclaimer on Oregon pages and
  /sources/. Poll keyed APIs within their limits (Idaho 511: 10 calls/60 s). Never bypass blocks, robots.txt or CAPTCHAs.
- Budget (D24): recurring running cost <= $50/month (readings cap $40, D11); check docs/costs.md before anything that adds
  recurring spend and optimise first if it would pass $50. One-time costs are fine, but any new one over $5 needs the owner's yes.
  New states per D23. Owner questions: write them in OWNER.md; Claude in chat pings the owner on WhatsApp (his own chat).
- Honesty: never present a model reading as an official report; label it "our reading" with its confidence. Never invent
  conditions, closures, elevations or numbers; every figure has a source and date. "Unknown" beats a guess.
- The repo is public: no secrets, no per-image labels, no personal data. Feeds' free-text fields can hold road crews' names and phone
  numbers (Idaho 511 `Comment`, ODOT `comments`): never commit or show them unfiltered, also not in a discovery listing. Aggregates only in `docs/`.
- Git: never force-push, rebase, reset or rewrite history. Do not create, change or delete scheduled tasks.
- Never use the owner's computer or browsers (no remote-device, Claude in Chrome or built-in browser tools).
