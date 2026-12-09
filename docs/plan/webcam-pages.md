# Webcam-first pass pages (owner 2026-12-09: "lets do the webcam focused rebuild, think about what value will we provide")

Why: "<pass> webcam/cameras" searches are big (snoqualmie pass webcam 33K/mo avg, stevens 22K, donner 15K; 3-5x in winter) and held by camera directories and social posts (Seattle-mobile SERP check, docs/research/where-next-2026-12-09.md). coloradowebcam.net gets ~23K organic visits a month from CDOT cameras alone (DataForSEO, competitors-2026-12-09.md), so the model works. We rank 30+ on these passes because the pages are not built for this search.

## Who searches and what they need in 5 seconds
Drivers about to cross (is the road white, is traffic moving, chains?), skiers heading up (road plus is it snowing up top), families, truckers. They want: the freshest picture of the summit, how old it is, and whether the road is covered.

## What others give
A grid or list of DOT images, often without a time, no reading of the road, ads, one page per camera. OpenSnow shows ski-area cams. Nobody tells you what the pictures show or how they changed.

## What we give (only what we can honestly deliver)
1. **Every DOT camera on the pass, in road order** (west, summit, east), not just 1-2. Label each with place, milepost/elevation and direction. Snoqualmie and Stevens have only 2 cameras today; add the rest of WSDOT's I-90/US-2 cameras between the listed towns.
2. **Age on every image** from the DOT's own timestamp ("4 min ago"). Images older than 30 min greyed with "old image". After dark: "Dark now, last daylight view 4:12 pm" with that image.
3. **Our reading under each camera** (bare / wet / snow on road / can't tell), labelled "our reading" with confidence, plus one summary line at the top. New cameras use the student model only (no new API cost, D24); Claude keeps reading the existing ones.
4. **Official status on the same screen**: the DOT pass report (restrictions, chains, closure) in one line at the top, credited and linked.
5. **Last 3 hours at the summit camera**: 6 small thumbnails, every 30 min, answering "is it getting worse?". Nobody else has this. Keep only small thumbnails (~10 KB) for 3 h; check repo/site size before shipping.
6. **Next 12 hours**: one NWS line (snow amount, wind) for the summit.
7. **Ski-area cams**: link out to the resort's own cams (Summit at Snoqualmie, Stevens Pass resort); we do not host them.
8. **Fast on a phone**: the first camera image is on the first screen; refresh every 5 min; no autoplay.

## Search basics
- Same URLs (/passes/<slug>/); no new pages, so nothing competes with the existing page.
- Title: "<Pass> Webcams: Live <Route> Cameras & Road Conditions". H1: "<Pass> webcams and road conditions".
- Alt text per camera: "<Pass>, <route> at milepost <n>, looking <dir>". Camera names in visible text.

## Scope
v1: Snoqualmie, Stevens, White, Blewett (WSDOT, D3) and Donner (Caltrans, D3). Lookout waits for the Idaho image block (Q34); Mt Rose needs Nevada terms. Then roll the template to every pass.

## Measure
Baseline now from GSC (28 days, queries with webcam/camera/cam, per page). Recheck at 14 and 28 days. Goal: Snoqualmie and Stevens in the top 10 for "<pass> webcam" by early January.

## Rules
Honesty labels as always ("our reading", "unknown" beats a guess), credit WSDOT/Caltrans on the page, mirror images (no hotlinking), design tokens only, Playwright 390/1280 px, persona check: "what is the road like right now?" answered from the first screen.
