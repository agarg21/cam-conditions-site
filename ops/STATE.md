# State
run: 2026-11-30T23:22Z Q20 ND hub statewide report
active: Q22 cost check from 12-01 docs/costs.md ('Opus unsure snow' column); Q21 daily spot-check (D21 rollback rule); Q6a (daily label installments); Q16 leftovers
live: 59 passes (WA 9, OR 14, CA 10, ID 17, MT 8, WY 1) + road pages /roads/{i-94-north-dakota,i-29-north-dakota,i-80-california,i-90-washington,i-80-iowa,i-35-iowa,big-bear,lake-tahoe,us-395-eastern-sierra,highway-50,highway-88,i-84-oregon,highway-26-oregon,i-5-oregon,i-84-idaho}/ + state hubs /states/{washington,oregon,california,idaho,montana,iowa,north-dakota}/ + /sources/; collector ~every 15 min; images mirrored; wordmark ConditionsNow.
data: 3,559 images by 2026-11-28 00:34Z (day 1,310, twilight 363, night 1,886); ~3,500/day (36 cams). Status history in HF status/ from 16:36Z.
to_index: /roads/i-94-north-dakota/, /roads/i-29-north-dakota/, /states/north-dakota/ (added 2026-11-30 ~19:45Z), /roads/i-90-washington/ (added 2026-11-30 ~15:45Z, after batch 3 was requested 15:35Z), /roads/i-80-california/ (added 2026-11-30 ~16:35Z) (D12: list only pages added in the last 24 h)
holds:
- Q8 Colorado: waiting for CDOT reply (sent 2026-11-27 09:40Z from apoorv20@gmail.com, cc hello@).
- Q9 Search Console: no cloud access.
- Q6a: installment 4 done 00:37Z 11-30 (1,000 labels, favour_snow 0.5, $2.61, audit 93%; ledger $11.94 of $40, 4,513 labelled; snow 243). Installment 5 due 2026-12-01: same request (mode 'label', favour_snow 0.5), bump 'requested', push. Student i4 retrained (owner's 100 at gate 0.9: 88% answering 70%, flat vs i3; false snow dominates; 11-30 study: it comes from class balancing, see QUEUE 00b).
- Q14: Teton final report + owner set done 05:17Z (review/storm-2026-11-28-teton-pass/, 98 images). Owner check page built by Claude in chat 07:09Z: artifact 7189e39a-5c45-41b0-8d7d-a42983d2eb7b ("Storm check: Teton Pass"; answers in its db, collection answers/<id> {road: bare|partly|covered|unknown, side}); owner will do it in 1-2 days. Finding: Sonnet sure on only 2/16 storm readings (Opus said snow 12/16; Sonnet and Opus agreed 13/16), so the k>=0.7 gate shows "can't tell" most of a storm. Proposal after the owner check: in storm mode show the reading when Sonnet and Opus agree.
- Q12: D16 yes to both. Pack live (11-26, 11-27 packed 04:25Z 11-30; nightly cron packs indexed days >=2 days old: 11-28 + 11-29 on 12-01 04:40Z, check docs/plan/archive-pack.md). Readers go through scripts/hfraw.py (engine student has its own fallback). Thinning (D16b) from ~12-27.
- Q6 student v0: DONE 2026-11-29 (HF_TOKEN added by owner; run 46221816174, reports/student-v0-2026-11-29.md in the engine repo). Owner's 100 day+twilight: 77% at gate 0.5, 90% at 0.9 answering 67% (Sonnet: 98% at k>=0.7 answering 63%). Only 68 confident snow labels: needs storm labels before it can replace Sonnet.
- Q20b Wyoming: waiting on owner D25 (send WYDOT permission request).
- Q20b MN/WI/NV: waiting on owner D27 (MN + WI permission asks drafted; NV not now). Arizona: owner D28 (not now recommended).
- Q10 new states: owner D7 (terms: IA consent, NE approval, SD none, MT informational use).
last_run: 2026-11-30T22:17-22:30Z Q20 ND mirror resize (8a752b6): NDDOT stills served at 960 px; live I-94 9 cams 874 KB (was ~2.5 MB); collect run 46526696169 green. Next: 12-01: Q6a installment 5, Q22 cost check, allow-list re-count; ND US 2/US 52 demand.
