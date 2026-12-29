# Simpler pass pages (spec; OWNER D64, approved 2026-12-28 21:46 ET)

Owner: "Our pages seem too much information dense, I think it's important to show information that right way"; weather moves up; no A/B test:
"let's pick the best layout for our users / persona and release that soon". Claude in chat picked the layout below.

## Who it is for
Main user: a driver on a phone who will cross this pass today or tomorrow and must decide: go now, wait, or take another way. Our working picture
(from searches and page use, not from interviews). Second: someone leaving tomorrow who needs the forecast. Third: a repeat visitor who only wants the photo.
Questions in order: Can I get over? What does the road look like? What will it be like when I get there?

## Evidence
GA 2026-12-22 to 12-28, pass pages, 683 sessions, share that reach a section (seconds there): road status 85% (18), summit photo 79% (17), our reading 31% (15),
photo history 30% (17), forecast 28% (18), other cameras 17% (24), 24-hour history 10% (11). Few reach the forecast or the other cameras; those who do stay.
Phone length 12-29: Lookout 8.5 screens / 1,139 words, Donner 15.8 / 1,656, Snoqualmie 18.7 / 1,700; 14-15 headings.

## Layout (phone first, same order on desktop)
1. Pass name + road and state on one line. H1 text and <title> keep "webcams and road conditions". The "is on I-90 between ..." sentence and elevation move to About.
2. **Status box**, one colour: the road state in plain words; one line: closure, chains, source, time. Say "No closure reported", never "open". Closed: say so first, with
   where and the official reopening time if given. A stale or missing official report says so here. Keep every existing safety rule (report ages, D36, stuck images, vehicle-class closures).
3. **Newest photo**, full width; under it one line: photo time/age, then our reading ("Our reading: bare lanes, 4:17 PM") or "Too dark for our reading". The separate
   "What the cameras show" box goes; its disclaimer moves to About, but "Our reading" + time stay by the photo.
4. **More cameras strip**: up to 3 small photos beside/below it (nearest useful views), then "See all N cameras" (opens the fold). No strip if there is only one camera.
5. **Weather**: an active NWS warning first, never folded. Then "Next 12 hours" in one sentence (the most important hazard), then two small boxes: the next two forecast periods (temp, sky, new snow).
6. **Folds** (native <details>, closed, text and links in the HTML, images lazy): All cameras; Photos from the last 3 hours (holds the last daylight view); 7-day forecast;
   Last 24 hours; Chain rules (closed unless chains are reported, then its key line is also in the status box); About this pass and how we read photos (sources, credits, disclaimers, elevation).
7. Nearby passes and same-road links, one short list. Nothing else.
At night: if the newest photo is dark, a one-line link "See the last daylight photo" under it, opening that fold. No second big photo on top.
Agency credit words that terms require next to an image stay next to it.

## Limits
- 390 px phone: name, status box, whole photo and its line on the first 844 px screen; weather sentence visible within 1.5 screens; page with folds closed: 4 screens or less, about 350 visible words or less.
- No new colours or sizes (design system). No new facts, no new requests to any agency. Works with JS off and with the keyboard.

## Release
Run 1: build on the one template behind a flag; check the real pages plus made-up cases: closed, chains, snow storm with NWS warning, stale official report, night, Idaho image refused, no image, one camera, 20+ cameras.
Tests, 320/390/1280, reviewer + the three-person review as usual. Then release to ALL pass pages at once. Road pages follow in the next transaction with the same order.
Keep the section_time events with the same section names (add "camera_strip", "weather_now", and an event when a fold opens) so before/after can be read.
Watch, no test: 7 days later compare reach of weather and cameras with the table above; and Search Console clicks to pass pages 14 days after Google re-reads them. If clicks fall by more than a third against road
and state pages, tell the owner and suggest what to bring back; do not roll back a layout for a quiet-weather dip.
Then: Lookout, Lolo, Lost Trail and Fourth of July webcam pages (docs/research/competitors-2026-12-28.md).
