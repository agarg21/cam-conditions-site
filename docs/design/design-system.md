# Conditions Now design system v1 (2026-11-27)

**Who we design for:** drivers checking a mountain pass before they leave or at a gas stop: skiers, commuters, delivery and shuttle drivers. Mostly on phones, often at night or in bad light, in a hurry. They trust what they can see (the camera) and what is official (the DOT), not what sounds clever.

**Design idea: the road's own language.** Each pass page opens with a green highway summit sign (pass name, "Summit", elevation), real route shields, and the road-condition colours drivers already know. Everything else is quiet and plain so the answer and the camera image carry the page.

## Principles
1. **Answer first.** The first phone screen shows the pass, its status in one line, and the official wording. No banner, no promo above it.
2. **Proof beside every claim.** A status is always next to its source and time; cameras always show when they were checked.
3. **Status colour means status.** The five status colours are never used for decoration, links or branding.
4. **Honest unknowns.** Grey "no current report" or "no clear view" rather than a guess. California's chain-control feed says nothing about snow on the road, so it is labelled "No chain controls now", never "Clear road".
5. **One bold thing.** The summit sign is the only loud element on a page. Its uppercase lettering is the sign's own vernacular; uppercase is not used anywhere else.

## Tokens (source of truth: `:root` in `site/styles.css`)

Colour
| Token | Value | Use |
|---|---|---|
| `--c-sign` | #0f5c45 | highway guide-sign green: summit sign, links, focus ring, wordmark |
| `--c-sign-dark` | #0a4433 | hover, pass names in lists |
| `--c-sign-tint` | #e3efe9 | quiet green surface (reserved) |
| `--c-asphalt` | #1e2328 | text |
| `--c-asphalt-muted` | #4a535c | secondary text (≥ 7:1 on snow) |
| `--c-snow` | #f3f6f8 | page background (cool, not cream) |
| `--c-surface` | #ffffff | camera captions, forecast cells, row hover |
| `--c-line` | #d5dce2 | borders, dividers |

Road status (semantic only)
| Level | Class | Colour / tint | Label | Triggered by (official wording) |
|---|---|---|---|---|
| Closed | `.is-closed` | #2b1a3d / #ece6f3 | Closed | "closed", "closure" |
| Snow or ice | `.is-snowice` | #b42318 / #fde7e4 | Snow or ice on the road (Caltrans: Chain controls R-1 to R-3; it reports no road surface) | snow, ice, slush, chains required, R-1/R-2/R-3, chain control |
| Caution | `.is-caution` | #f5c400 / #fff6cc (ink #5c4500) | Wet road, take care | wet, standing water, traction tires, fog |
| Clear | `.is-clear` | #1f7a4d / #e2f2e9 | Clear road (CA: No chain controls now) | bare, dry, no chain controls |
| Unknown | `.is-unknown` | #6b7280 / #eceef1 | No current report | nothing usable |
Once camera readings ship, the model's read can raise a level (e.g. snow seen on a "bare and wet" report) but never lower an official restriction.

Type
- **Overpass** (Google Fonts, based on Highway Gothic, the US road-sign face) 700/800: headings, the sign, status labels, numbers.
- **Public Sans** (US Web Design System face) 400/600: body text.
| Token | Size | Use |
|---|---|---|
| `--t-xs` | 0.8125rem | sources, footer |
| `--t-sm` | 0.875rem | captions, status marks, notes |
| `--t-base` | 1rem | body |
| `--t-lg` | 1.1875rem | official wording, lead lines, pass names in lists |
| `--t-xl` | clamp(1.375rem, 3.4vw, 1.625rem) | section titles (h2) |
| `--t-status` | clamp(1.625rem, 6vw, 2.25rem) | status label in the verdict |
| `--t-sign` | clamp(1.75rem, 7.5vw, 3rem) | summit sign h1, home h1 |

Space `--s-1`…`--s-7`: 4, 8, 12, 16, 24, 32, 48 px. Radius: `--r-photo` 4px (camera frames, forecast), `--r-sign` 12px (summit sign only). Widths: `--w-page` 64rem, `--w-read` 60ch; sign and verdict cap at 40rem.

## Components
1. **Site header**: white bar, one row: mountain mark + wordmark "Conditions**Now**" + "All passes". The wordmark is one word: "Conditions" in asphalt at 700, "Now" in sign green at 800, so it reads as "Conditions Now" and never as "condition snow". Screen readers get "Conditions Now".
2. **Summit sign** (`.summit-sign`): green panel with an inset white border, uppercase pass name (`.summit-sign__name`), "Summit" and "Elev N ft". One per pass page. Above it (2026-11-28, SEO): a small breadcrumb (`.crumbs`, "All passes › {Pass}") and the h1 in plain text, "{Pass} road conditions" (`.page-title`, `--t-lg` 700), so the sign stays the visual and the h1 matches searches.
3. **Route line** (`.route-line`): route shield SVG + "US 2 between Everett and Leavenworth, Washington".
4. **Route shield** (`shield()` in build_site.py): interstate (red cap, blue body, white number) for I-xx; US shield (white, black outline) for US xx. State routes get a plain circle when added.
5. **Verdict** (`.verdict.is-*`): 10px status-colour rule on the left, tint background; status label (`--t-status`), then plain answers (`dl.answers`, 2026-11-27) under a small h2 "Is {Pass} open right now?" (`.verdict__ask`, 2026-11-28): Open? / Do I need chains? / Snow on the road?, each a bold short answer plus the official wording it came from (quoted, muted, `--t-sm`); anything the feed does not cover says "Not reported" (Caltrans' chain feed: "Not in this feed" for closures and road surface). Then weather, temperature, other restrictions, and "From the latest official {DOT} report, updated {time}". A report older than 12 h gets a bold line under the label ("Old report: {DOT} last updated it N hours ago…", `.verdict__stale`) and the board row says "Old report: N hours old" (`.pass-row__stale`); the colour still follows the official wording. Stacked below 640px.
5a. **Verdict top** (2026-11-28, owner): a small source line first ("Right now, from the official WSDOT report, updated 4:50 AM PST") so it is clear this is the main, official answer, then the status as the h2 at `--t-status`; the open question is the first answer row ("Is Snoqualmie Pass open?"). No question heading above a bigger answer.
5a-2. **Road up to the pass** (2026-12-18, Montana passes, `mdt_next` in config/passes.json): MDT reports a pass and the road on each side of it as separate sections. The verdict lists the joining ones ("Road up to the pass", MDT's words, `.answers__list`). When one has snow, ice or a closure and the pass itself is better, the status line adds a bold line (`.statusline__next`, "Worse next to the pass: Snow Covered, Avon to MacDonald Pass"), the board row a short one, and "Snow on the road?" answers "Next to the pass" ("Is it open?": "Closed next to the pass"). The status colour, label and history stay the pass's own report.
5b. **Camera reading** (`.camread.is-*`, 2026-11-28): under the verdict, quieter than it: white card, 1px line border, 4px status rule; small h2 "What the cameras show", label at `--t-lg`, smaller than the verdict ("Cameras show bare lanes" / "Can’t tell from cameras right now"), short bullet lines (center line, last clear look, snow falling, trend), then a muted note that it is our reading, not an official report. Status colour follows the reading (clear / snowice / unknown). Each camera caption gets a bold line `.cam__reading` ("Our reading at 2:40 PM: bare lanes"), then a small link to the agency's newest image ("Newest image from WSDOT").
5c. **Next 12 hours** (`.outlook`, 2026-11-29, Q15): under the camera reading, same white card but a neutral `--c-asphalt-muted` rule (a forecast is not a road status, so no status colour). Small h2 "Next 12 hours", one label at `--t-lg` (NWS alert, else snow amount, else freezing time, else "No new snow forecast"), then short lines from the NWS gridpoint forecast: alerts, new snow (under 1 in / about N in, start time), freezing rain, chance of rain or snow, snow level against the pass elevation (only when the chance is 30% or more), the 32°F crossing. Note: "National Weather Service forecast for this spot, updated {time}. A forecast, not a road report". Hidden when the gridpoint data is missing or more than 18 h old (12 until 2026-12-17). An alert that starts after these 12 hours is a "Later: NWS ... from ... to ..." line, never the headline, and the boards count it apart (2026-12-17). When the height NWS forecasts for is 300 ft or more from the pass's, the last line says so ("These numbers are for 6,457 ft. The pass is about 920 ft higher: usually colder, and rain can fall as snow there.") and the weather block's note says it too instead of "Summit forecast" (2026-12-17). Under each NWS alert, NWS's own "WHAT" sentence (snow amounts, wind speeds), quoted word for word with whom it is about: "NWS, for the whole alert area: …" (`.outlook__said`, body size, 2026-12-17); an alert without one shows its name and times only.
5c-2. **Weather alerts on a road** (2026-12-17): road pages cross many NWS zones, so under the verdict (13 report-list pages, and from later that day the 8 California chain-control pages) the same `.outlook` card lists each NWS alert with its times, the places on this road it covers (our cameras and pass pages, in road order, 6 at most; California: Caltrans checkpoints and cameras, `alert_places` in config/corridors.json) and NWS's own "WHAT" sentence; 8 alerts at most, then a link; snow and ice before wind at the same severity. With three or more such sentences only the first is open, the rest fold under "What NWS expects" (`.segments-more`). On the California pages the "Next 12 hours" card for one point then leaves alerts to this card; it keeps its own when these did not load for every place. No alert, or alerts that did not load: one `.note` line that says so and how many places were checked. Board rows add the first alert of each kind, two kinds at most, and how many more (`.pass-row__fc`); the intro counts them as "N roads". One NWS request per run for all roads (`nws.refresh_area()`).
5c-3. **Weather alerts in a state** (2026-12-17): the ND, MT and IA hubs (the ones with a statewide road report) put the same `.outlook` card under the verdict (`state_alerts_html()`, `#nws-alerts`): every NWS alert in the state, ranked as on a road, with NWS's own area names (up to 6, then "38 of North Dakota’s 58 NWS forecast areas" with the list folded) and the pass pages it includes. Four alerts in view, the rest under "N more alerts"; only the first NWS sentence is open. One line in the page intro names the first alert of the next 12 hours and the first later one, with a link to the card. None, not loaded and an old copy are each said. Same single NWS request per run as the road pages; zone names are asked for every 2 days.
6. **Status mark** (`.status-mark`): 14px colour square + label; used on the home board and tallies.
7. **Camera** (`.cam`): image at its natural aspect (DOT overlays stay visible), caption with camera name and "checked {time}". Grid: equal columns, min 19rem. Section title "{Pass} webcams"; alt "{Pass} webcam: {camera name}".
8. **Forecast** (`.forecast`, 2026-12-16): every NWS period for the next 7 days, none left out. First a bold line when NWS gives whole-inch amounts: "Most new snow in this forecast: 9 to 13 inches Friday Night." (`.forecast__peak`, NWS's own range, never a sum). Then the first 4 periods (now to tomorrow) as cells: name, big temperature, short text, and NWS's "New snow accumulation…" sentence when present; 2 columns on phones, 4 from 640px. Then "After that": one row per later period (`.forecast-later`: name, temperature, text, snow). Until 2026-12-16 only daytime Saturday and Sunday followed tomorrow, which hid Friday and the nights, the heaviest snow on 33 of 59 passes that day. Section title "{Pass} weather"; the note says "Summit forecast from the National Weather Service".
8a. **Last 24 hours** (`.history`, 2026-11-27): after the forecast. A lead line ("N changes in the official report"), a 14px strip of status colours across our checks (blank = no check for 50+ min; decorative, `aria-hidden`), then the changes newest first: time span, status mark with the label, and the chains and snow answers. Built only from the stored official answers (history.py); hidden until there are two checks. On passes with camera readings (2026-11-28, Q13) the strip gets a small label "Official report" and a second strip "Cameras (our reading)" on the same time axis (`.history__row-label`): green bare lanes, red snow or ice, grey can’t tell, blank dark or no reading; a note below names it our reading, not an official report, with counts. Camera items in the list (2026-11-29, Q17) show the image the reading came from: a `--w-thumb` (96 px) picture with `--r-photo` corners under the time (time first, as in every row; on phones the time is its own line and the picture sits left of the reading); tapping opens the 240 px copy. At most 6 per page, lazy-loaded; items whose image we do not have stay text only; the strip itself never gets pictures. The picture is the agency image scaled down (no crop, overlay kept), credited by the camera note above.
8b. **Facts** (`dl.facts`, "About {pass}"): elevation, highway, between, official reports link.
9. **Pass board** (home): grouped by state; each row = shield, pass name, status mark + official wording, camera thumbnail. A row whose official report changed in the last 24 hours adds "Changed {time}, was “{old label}”" (or "Chains changed {time} from “{old}” to “{new}”" when only an answer changed; `.pass-row__changed`), from the same history rows as the pass page's "Last 24 hours"; the intro adds "N passes changed their official report in the last 24 hours" (`.board-intro__changed`). Chain line (2026-12-16): a row whose official report carries a chain or traction-tire rule or advice that its status mark does not name adds "Chains and tires: “{agency wording}”" (`.pass-row__chains`, own line, semibold); ODOT road rows say "Chain or tire rules in N of M reports, “{wording}”" (the strictest when they differ); the intro adds "Chain or traction-tire rules or advice at N passes; chains required at {names}" (`.board-intro__chains`). Forecast note (2026-11-29, Q15): a row whose "Next 12 hours" card has an NWS alert, new snow or freezing rain adds that in plain text (`.pass-row__fc`, `--t-sm`, asphalt, no status colour: "NWS forecast: about 3 in of new snow in the next 12 h, starting around 4 PM" / "NWS Wind Advisory until 1 PM Mon"), from the same outlook() as the pass page; calm rows add nothing. Caltrans road-area rows (Big Bear, Lake Tahoe, US 395) add their NWS alerts (5c-2) and the new snow from their page's "Next 12 hours" card, with its place; Report-list road rows (Iowa too) add their NWS alerts (5c-2). The intro (home and hubs) adds "NWS alerts, snow or freezing rain in the next 12 hours at N passes and M roads" (either part only when non-zero; `.board-intro__fc`).
9b. **State hub** (`/states/<state>/`, 2026-11-28, states with ≥2 passes): breadcrumb "All passes › {State}", h1 "{State} mountain pass conditions", the board intro (lead, tally, changed line) and that state's board rows, then "Where this comes from" (DOT, camera credit, NWS); ODOT disclaimer on Oregon. Home board state headings link to the hub; pass-page breadcrumbs become "All passes › {State} › {Pass}".
9c. **Related passes** (`.related`, pass pages, 2026-11-28): "Other passes on {route}" (same highway, nearest first) and "Nearby passes" (up to 3 others within 300 km straight line), each a link, route and state, and the current official status mark on its own line. A page that lists an ODOT pass here also carries the ODOT disclaimer.
10. **Checklist** ("Before you go"): plain bullets, official link first.
11. **Footer**: DOT credit, "always check official closures", contact.

## Writing
- Plain verbs, sentence case, no hype. Name things as drivers do ("chains", "snow on the road"), not as feeds do ("R-2", "RWIS").
- The chain answer keeps who the rule applies to (`chain_answer`): "Required, except all-wheel drive", "Traction tires required; chains for some vehicles", "Carry chains or traction tires", "Traction tires advised". Never "chains advised" when the agency only named traction tires, nor "advised" for a rule.
- Quote official wording exactly and say whose it is and when.
- Errors give direction: "The official report did not load. Check WSDOT."

## Quality floor
Playwright screenshots at 390 and 1280 px for every changed template, no horizontal overflow, visible focus, alt text on every camera image, AA contrast (yellow status uses dark ink).
