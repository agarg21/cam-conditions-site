# State
run: 2026-11-28T22:18Z operator (scheduled)
active: Q6a (daily label installments); Q14 storm report after the Teton window (~06:00Z 11-29)
live: 46 passes (WA 7, OR 14, CA 5, ID 13, MT 6, WY 1) + Iowa corridors /roads/{i-80-iowa,i-35-iowa}/ + state hubs /states/{washington,oregon,california,idaho,montana,iowa}/ + /sources/; collector ~every 15 min; images mirrored; wordmark ConditionsNow.
data: 3,559 images by 2026-11-28 00:34Z (day 1,310, twilight 363, night 1,886); ~3,500/day (36 cams). Status history in HF status/ from 16:36Z.
to_index: /passes/bozeman-pass/ /passes/homestake-pass/ /passes/macdonald-pass/ /passes/rogers-pass/ /passes/kings-hill-pass/ /passes/raynolds-pass/ /states/montana/ /passes/lewiston-hill/ /passes/horseshoe-bend-hill/ /passes/malad-summit/ /passes/sweetzer-summit/ /passes/pine-creek-pass/ /passes/fish-creek-summit/ /passes/georgetown-summit/ /passes/geneva-summit/ /passes/sexton-summit/ /passes/stage-road-pass/ /passes/canyon-creek-pass/ /passes/bennett-pass/ /passes/ochoco-pass/ /passes/battle-mountain-summit/ /passes/tombstone-pass/ /passes/stinkingwater-pass/ /states/iowa/ /roads/i-80-iowa/ /roads/i-35-iowa/ (D12: Claude in chat requests indexing and clears)
holds:
- Q8 Colorado: waiting for CDOT reply (sent 2026-11-27 09:40Z from apoorv20@gmail.com, cc hello@).
- Q9 Search Console: no cloud access.
- Q6a: next label installment when the unlabeled day+twilight pool is ≥1,000 (about 2026-11-28 evening ET).
- Q14: Teton Pass storm mode on since 16:39Z 11-28 (Winter Storm Warning to 11:00 MST); report once the window closes.
- Q6 student v0: code ready in cam-conditions-engine (6ed3432); its Actions has no HF_TOKEN secret (run 141057455735: "HF_TOKEN missing"). Owner D12.
- Q10 new states: owner D7 (terms: IA consent, NE approval, SD none, MT informational use).
last_run: 2026-11-28T21:17-21:50Z Q16 Iowa (D13): /states/iowa/ hub + I-80 and I-35 corridor pages (Iowa DOT winter driving segments as published, 6 Iowa DOT camera stills each, direct 511ia.org links); collect.py fetches the Iowa CARS GraphQL feed (one POST) and corridor cameras. Next sprint run: Q6 student step if D12 answered, else a Caltrans or WSDOT batch.
