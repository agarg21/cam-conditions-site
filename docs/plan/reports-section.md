# Reports section (draft plan; owner 2026-12-29 11:14 ET: "We can draft the report. Where will we put it in our website? ... I think we can report on tech things as well")

## Where
`/reports/` ("Reports"), linked from the home page and every footer, plus one line on the pass pages a report names. One page per report, no posting schedule, not a blog: publish only when there is a finding.
First: /reports/mountain-passes-december-2026/ with a CSV of the per-pass figures. Draft doc: https://claude.ai/artifact/EKMqcZP7YqscGAEXjHs468 (private to the owner). Figures: docs/research/month-2026-12.{md,json} by scripts/month_report.py.
Publish after 2027-01-01 with the whole month (a Sierra blizzard runs to Jan 2). Nothing is published or sent before the owner's OK.

## Report 1: December on the passes
Checked against local news on 12-29: Donner 12-26, I-84 12-21 and 12-26, US 26 12-21. Open: where on US 26 the 12-21 closure was; which closures "on the same highway" to leave out.

## Report 2: How a small model learned to read road cameras (teacher v student)
Teacher labels came from Claude; the student copies them on a small image model. Known so far: 96% agreement with the teacher on unseen passes, but on 200 hand-picked hard photos the owner agreed with the site 58%;
no photo he called snowy was shown as bare (0 of 62), 37 of 106 bare ones were shown as snow or partly. So agreement with a teacher is not accuracy: that is the story.
Needs 1,000 human labels, most of them a RANDOM draw (batches 1 and 2 were picked to be hard, so they can't give an accuracy figure). Plan: batch 2 (200, waiting) -> batch 3 (report v camera cases, below) -> batches 4-5 random.
Then score teacher models, the student and the pages' rules on the same photos, per class, with ranges. Costs API credit (last time about $2.60 per 1,000 photos for one model); ask the owner first.
Prior work to cite: University at Albany + NYSDOT, 81.5% on unseen cameras (arXiv 2510.06440); Clear Roads synthesis 24-S1 on automating road reports; Iowa DOT TPF-4(435).

## Report 3: When cameras and road reports differ
December, confident readings, firm wording only (bare v snow; "in places" left out), WA+OR+ID+MT: 3,086 pairs, 2,923 the same (95%), 163 differ: 139 camera snow / report bare, 24 camera bare / report snow. By state same: WA 99%, OR 96%, ID 94%, MT 92%.
This does NOT say the reports were wrong 163 times: (1) our model over-calls snow; (2) one camera sees one spot; (3) the site holds back some lone snow calls when a fresh report says dry (D36), so the pairs are not a fair sample.
Do: a person looks at the 163 (batch 3) without seeing either answer, plus as many random matching cases, using readings before the hold-back rule. Publish only what that supports.
Tone: we ask 11 agencies for access now. Write it as "how cameras can help crews between reports", show states the result first, no ranking of states by error.
Report age at our checks (median hours): OR 2.4, WA 2.5, ID 5.8, UT 1.4 (from 12-25); MT and CA give no time. Age is not error.

## Update 2026-12-30: batch 2 labelled, retrain not used
400 owner labels (236 bare, 84 partly, 29 snow, 51 can't tell). Engine report student-2026-12-30-swipe2.md: 90 mixes of old and new parts, accept rule fixed before the run (no more snow shown bare than today's model, storm snow still caught). None passed.
A plain retrain got 146 of 236 bare photos right (today's model 110), but caught 34 of 80 Teton storm photos as snow (today 50) and showed 3 as bare (today 0). So the shortage is SNOW labels: only 29 of 400 are full snow.
Next batch: storm photos (the Sierra storm of late December) + the 163 camera-v-report cases + random photos, answers hidden.
Labelling rule (told to the owner 12-30): label what is in the driving lanes, never lean to the safe side; any snow, slush or ice in the lanes = partly; snow only on shoulders = bare; can't make it out = can't tell. The caution belongs in the model's thresholds, and leaning would spoil the accuracy figures.

Batch 3 loaded 2026-12-30 (review/swipe-2026-12-30, ids b3-): 54 photos where camera and report differ (76 separate daylight stretches behind the 163 pairs), 30 random where they agree, 116 storm photos; 60 passes. Why each was picked is kept from the labeller (private dataset labels/swipe-why/). Some storm photos come from the late-December storms.

## Idea to test next (owner asked 12-30: do we find the road first?)
No: the model sees the whole photo shrunk to 224 x 224 pixels, so lanes can be a few pixels and roadside snow counts as much as road snow. Cameras mostly don't move, so: mark each camera's road once on its clear-day photo (a ready-made street-scene model, checked by eye), cut that area out, and give the model road crop + whole photo. Test on the owner's labels with passes held out, same accept rule. Cameras that turn need a check that the view matches first.

## Road close-up test, result 2026-12-31 (engine report road-test-2026-12-31.md): it helps; NOT LIVE
158 of 194 cameras have a road outline (street model, snow-white parts removed, 82 redrawn by eye); the other 36 fall back to the whole photo. Features: whole photo + close-up with everything but the road greyed out + the average of the road's own image patches.
On the owner's 400 hard photos, passes held out (236 bare, 113 snow or partly), today's model v whole-photo retrain on the same labels (W w=10 C=0.05) v road close-up (WMT w=10 C=0.01):
- bare photos called bare: 110 v 145 v 147; snowy photos called snow: 57 v 64 v 75; bare called snow: 15 v 15 v 6; snowy shown as bare: 1 v 4 v 1
- Teton storm (80 snowy): called snow 50 v 34 v 48; shown as bare 0 v 3 v 0. Ranking score (AUC) 0.881 v 0.920 v 0.942
- owner's first 100: snowy called snow 18 v 13 v 16 of 24; bare called bare 31 v 34 v 36 of 67; shown bare 2 v 2 v 2
A plain cut-out alone (C, M) does not help: what helps is the road's own patches (T) next to the whole photo.
Caveat: 32 variants were tried on these sets and 3 passed the rule, so batch 3 (200 photos nothing has trained on) is the final exam; heads saved privately as student/road-2026-12-31.json. Rule: no more snow shown bare than today's model, and more right answers.
Before going live: outlines for cameras added later, a check that a camera still points the same way (else whole photo), and the run time per photo.
