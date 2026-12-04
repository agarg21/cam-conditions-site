# Queue items done, 2026-12

00. **Q31 Verify no-API mode (D31) at the first daylight collect, ~14:30Z 12-04.** open, first. Expect in the read step log: 'API
   unavailable, student-only readings this run', 'cascade: student answered N alone', 'no API: M cameras get no new reading'. If the
   read step errors instead (it is continue-on-error, so pages still deploy): fix it, or set config/student.json "api": "off" and say
   so. Check a pass page shows the student's bare reading or no current reading, never a stale one as current.
   DONE 2026-12-04 14:36Z (operator): collect 14:08Z (47350854491) and 14:27Z (47354082139) both green. Read step: 'API unavailable, student-only readings this run: HTTP 400 ... credit balance is too low', 'cascade: allow-list 49 passes', 'student read 33 images in 19s', 'no API: 29 cameras get no new reading this run'; student answered 8 alone (all unusable = can't-tell rows), 0 bare (p(bare) below gate 18, storm 13, falling 1, official snow/ice 1, confidence 1). No API call made. Live pages (teton-pass, geneva-summit, bozeman-pass, lolo-pass): 'Can't tell from cameras right now' or 'Too dark', with 'Last clear look: <time> yesterday', never a stale reading as current. Log nit: 'read 0/5 cameras' counts released second cameras that no-API mode skips (cosmetic, no call). No fix needed; api stays auto.
