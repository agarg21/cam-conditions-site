# Utah and Alaska from the new 511 keys (2026-12-25, operator)

Listing: docs/discovery/feeds.txt (discover run on 7fa8132, GitHub runner, 12:18Z). Keys UDOT_KEY and AK511_KEY from repo secrets, never printed.

## Terms (read 2026-12-25)
- UDOT (udottraffic.utah.gov/developers/doc, /about/disclaimer, /about/privacy, /about/faq): API offered so developers can
  build traffic apps; 'Ten calls every 60 seconds'. Only text is a disclaimer: information published automatically, accuracy
  or timeliness not guaranteed, site monitored Mon-Fri 7 am-6 pm, listings are no guarantee UDOT plowed or salted, use at own risk.
  No reuse limit found. Fits D23 + the owner's 12-25 'build Utah now'. Show UDOT's disclaimer on Utah pages and /sources/.
- Alaska DOT&PF (511.alaska.gov/about/disclaimer links dot.alaska.gov/copyright.shtml): 'any unauthorized copying, downloading,
  republication ... without the prior written authorization of DOT&PF, is strictly prohibited' (text, images, photographs);
  authorization case by case via dot.webmanager@alaska.gov. So no Alaska cameras or copied text before a written yes (OWNER D54).

## Utah (UDOT API, 3 calls)
- mountainpasses: 78 passes, each with UDOT's own name, max elevation and an RWIS station (surface status and temp, air temp,
  precipitation, snowfall rate, wind, visibility, LastUpdated). 27 have no RWIS or a reading days old. Sample 12:10Z: all Dry/blank.
- cameras: 2,096 (Source 'ADX' for all), one view each at udottraffic.utah.gov/map/Cctv/{viewId}.
  Runner image probe 12:18Z: 8 of 8 views HTTP 200 image/jpeg 115-232 KB, Last-Modified the same minute (no CloudFront block,
  unlike Idaho and Alaska).
- roadconditions: 280 segments named by UDOT ('I-80 (I-84 Echo Junction to Wyoming Stateline) (EB)'), RoadCondition /
  WeatherCondition / Restriction. All 280 'Dry / Fair / None' with one shared LastUpdated 08:09Z (4 h old at 12:18Z on a
  holiday; UDOT says it monitors weekdays): treat a stale stamp as 'no current report', never dry.
- First batch (one feed, D10 rule, up to 8; views nearest the pass, all Enabled):
  - Little Cottonwood Canyon SR-210 (pass 98, 8,771 ft, RWIS White Pine): views 178136 Alta WB, 178421 Alta Bypass, 178864 Upper White Pine, 170413 Entry 2.
  - Big Cottonwood Canyon SR-190 (pass 97, 8,775 ft, RWIS Cardiff): 177322 Brighton, 179390 Solitude, 179316 Silver Fork.
  - Parleys Summit I-80 (pass 94, 7,016 ft): 180169 WB summit, 179362 EB summit, 180174 Summit Park, 171859 Parleys Canyon.
  - Daniels Summit US-40 (pass 104, 8,020 ft): 177863 summit, 172463 Lodge Pole.
  - Soldier Summit US-6 (pass 105, 7,490 ft; its RWIS reading is weeks old): 179837 summit WB, 179736 MP 212, 179545 Gilluly.
  - Logan Summit US-89 (pass 89, 7,800 ft): 179561 RWIS Logan Summit, 177497 MP 496.
  - Provo Canyon US-189 (pass 102, 5,440 ft): 179403 MP 19.1, 177619 Deer Creek Dam, 172358 MP 21.6.
  - Mayflower Summit US-40 (pass 96, 6,900 ft) or Wahsatch Summit I-80 (pass 95, RWIS reading 2 weeks old): 178964 / 177349.
  Demand (12-09 receipts): Little/Big Cottonwood and Parleys are the Utah terms with searches (110-260/month each).

## Alaska (2 calls)
- winterroads: 497 rows (Fair 350, No Report 78, Good 40, No Winter Maintenance 25, Difficult 3 on the Dalton, Road closure 1);
  newest 11:27Z. Has a free-text 'Comments' field (not printed; would need filtering).
- cameras: 188 (ADOT&PF 138, 'USER' 50). Runner probe: 2 of 2 views HTTP 403 from CloudFront (like Idaho since 12-06).
- So Alaska needs DOT&PF's written authorization AND an image path that loads from runners. Nothing built.
