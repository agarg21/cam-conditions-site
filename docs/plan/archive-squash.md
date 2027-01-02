# Archive storage and history squash (Q12, OWNER D16b)

Written by scripts/archive_squash.py (archive.yml). Aggregates only. 'used' = Hugging Face's used storage for the private dataset (history included); 'main' = the size of main's current files. A squash collapses history into one commit: current files stay, old copies (loose frames already packed, frames thinned away) stop counting. The nightly run squashes by itself once used reaches 75 GB, at most once in 7 days, and stops doing so if the check after a squash fails (OWNER D67a, 2027-01-01; was once in 25 days on a pushed request, D16b).

Outlook (written each run; a straight line, not a forecast): used grew 4.8 GB a day from 2026-12-30 to 2027-01-02 (53.3 -> 67.7 GB). At that rate it reaches 85.5 GB (where HF refused uploads on 2026-12-28; its free tier says 100 GB) about 2027-01-06. It reaches 75 GB, where the nightly run squashes by itself (D67a), about 2027-01-04. Next squash allowed from 2027-01-04 (7 days after 2026-12-28, D67a).

| at | used | main | used / main | refs besides main | action | sample re-read |
|---|---:|---:|---:|---|---|---|
| 2026-12-28 15:24Z | 85.5 GB | 43.5 GB | 1.96 | none | measure only | |
| 2026-12-28 16:22Z | 85.6 GB | 43.7 GB | 1.96 | none | squashed | |
| 2026-12-28 16:22Z | 85.6 GB | 43.7 GB | 1.96 | none | checked after the squash (used can take a while to settle) | 25/25 |
| 2026-12-29 13:05Z | 47.0 GB | 46.5 GB | 1.01 | none | measure only | |
| 2026-12-30 12:17Z | 53.3 GB | 48.2 GB | 1.11 | none | measure only | |
| 2026-12-31 12:44Z | 58.4 GB | 49.0 GB | 1.19 | none | measure only | |
| 2027-01-01 13:13Z | 63.6 GB | 49.9 GB | 1.27 | none | measure only | |
| 2027-01-02 11:46Z | 67.7 GB | 50.8 GB | 1.33 | none | measure only | |
