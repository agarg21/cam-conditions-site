# Simpler pass pages (draft, 2026-12-28 ET; owner has seen a sketch, not approved it yet)

Owner in chat 2026-12-28 21:40 ET: "We could move it to the top" (read as: the weather) and "Our pages seem too much information dense, I think it's important to show information that right way".

Evidence (ops/ga-snapshots/2026-12-28.json, 2026-12-22 to 12-28, pass pages, 683 sessions). Share of sessions that reach each section, seconds spent there:
road status 85% (18 s), summit photo 79% (17 s), our reading 31% (15 s), photo history 30% (17 s), forecast 28% (18 s), other cameras 17% (24 s), 24-hour history 10% (11 s).
So few reach the forecast, but those who do stay as long as on the status. Phone length on 12-29: Lookout 8.5 screens / 1,139 words, Donner 15.8 / 1,656, Snoqualmie 18.7 / 1,700; 14-15 headings.

Sketch: 1) one status box (road state, closure, chains, source time) 2) newest photo + our reading, one line 3) next 12 hours + tonight + tomorrow.
Then closed rows: more cameras, photo history, 7-day forecast, chain rules, about + how we read. All text stays in the HTML (for no-JS and search). Never say "open"; say "no closure reported" with source and time.
On webcam-led pages the photo stays on the first screen and the title keeps "webcams".

## A/B test: possible, big differences only
About 98 pass-page sessions a day (683 in 7 days). 80% power, 5% level, both versions together: 30% -> 36% needs ~1,900 sessions (~3 weeks); 30% -> 33% needs ~7,500 (~11 weeks).
Pool all pass pages, one test (old vs new page), split by visitor so both groups see the same storms, end date and measure fixed before the start.
Time on page is a bad measure: a clearer page can make people leave sooner. Candidate: share of sessions that open a camera or a closed row, and a Yes/No "Did this page answer your question?".
Search ranking cannot be tested this way (Google sees one page).
