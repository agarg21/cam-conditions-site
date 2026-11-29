# State
run: 2026-11-29T19:20Z Q6a installment 3 (cloud operator)
active: Q6a (daily label installments); Q16 leftovers
live: 59 passes (WA 9, OR 14, CA 10, ID 17, MT 8, WY 1) + road pages /roads/{i-80-iowa,i-35-iowa,big-bear,lake-tahoe,us-395-eastern-sierra}/ + state hubs /states/{washington,oregon,california,idaho,montana,iowa}/ + /sources/; collector ~every 15 min; images mirrored; wordmark ConditionsNow.
data: 3,559 images by 2026-11-28 00:34Z (day 1,310, twilight 363, night 1,886); ~3,500/day (36 cams). Status history in HF status/ from 16:36Z.
to_index: (cleared 2026-11-29 15:45Z; D12: list only pages added in the last 24 h, older ones Google finds on its own)
holds:
- Q8 Colorado: waiting for CDOT reply (sent 2026-11-27 09:40Z from apoorv20@gmail.com, cc hello@).
- Q9 Search Console: no cloud access.
- Q6a: installment 2 done 22:34Z (1,000 labels, $2.61, audit 90%; ledger $6.76 of $40, 2,513 labelled). Installment 3 DUE: pool 3,403 unlabeled day+twilight (2,274 day, 1,129 twilight) at 18:19Z count; next run: set ops/bakeoff-request.json mode 'label', bump 'requested', push.
- Q14: Teton final report + owner set done 05:17Z (review/storm-2026-11-28-teton-pass/, 98 images). Owner check page built by Claude in chat 07:09Z: artifact 7189e39a-5c45-41b0-8d7d-a42983d2eb7b ("Storm check: Teton Pass"; answers in its db, collection answers/<id> {road: bare|partly|covered|unknown, side}); owner will do it in 1-2 days. Finding: Sonnet sure on only 2/16 storm readings (Opus said snow 12/16; Sonnet and Opus agreed 13/16), so the k>=0.7 gate shows "can't tell" most of a storm. Proposal after the owner check: in storm mode show the reading when Sonnet and Opus agree.
- Q12: plan done; D16 open (pack/thin/squash). Q12a shipped; Q12b index shipped (daily 04:40Z); feed JSON hourly in raw/ (bb2a714, 18:0x run saved them: raw 143); bakeoff inventory from the index (2c954a8); packing waits for D16(a).
- Q6 student v0: DONE 2026-11-29 (HF_TOKEN added by owner; run 46221816174, reports/student-v0-2026-11-29.md in the engine repo). Owner's 100 day+twilight: 77% at gate 0.5, 90% at 0.9 answering 67% (Sonnet: 98% at k>=0.7 answering 63%). Only 68 confident snow labels: needs storm labels before it can replace Sonnet.
- Q10 new states: owner D7 (terms: IA consent, NE approval, SD none, MT informational use).
last_run: 2026-11-29T18:20-18:30Z Q12b bakeoff inventory from the index (2c954a8): inventory() reads index/<YYYY-MM>.parquet for complete days + one tree listing per un-indexed day (today), labels/ listed alone, full-listing fallback; count mode now reports the unlabeled pool. Live count run 46294570907: 19 s, 3 days from index, 16,249 images, pool 3,403. 18:0x collect saved the hourly feeds (raw 143). Next: Q6a installment 3 (due now).
