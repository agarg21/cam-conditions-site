# Archive thinning (Q12c, OWNER D16b + D40)

Updated 2026-12-26 11:37Z by scripts/archive_thin.py. Aggregates only. Days older than 20 days keep the frame nearest :00 per camera-hour, frames within 1 h of an official-status change, labelled/reviewed/read frames, frames with a snow hint, and all JSON; the rest is dropped from the packed shards (still in the dataset's git history until a squash).

| day | frames | kept | hourly | change | labelled | read | snow hint | size before | size after | sample re-read | at |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|
| 2026-11-26 | 45 | 45 (100%) | 45 | 0 | 0 | 0 | 0 | 1 MB | 1 MB | 25/25 | 2026-12-22 18:22Z |
| 2026-11-27 | 3,435 | 2,109 (61%) | 844 | 90 | 1,175 | 0 | 0 | 192 MB | 145 MB | 25/25 | 2026-12-22 18:22Z |
| 2026-11-28 | 5,308 | 3,501 (66%) | 1,345 | 439 | 1,277 | 34 | 406 | 337 MB | 261 MB | 25/25 | 2026-12-22 18:22Z |
| 2026-11-29 | 11,770 | 5,653 (48%) | 3,152 | 299 | 1,375 | 174 | 653 | 807 MB | 455 MB | 25/25 | 2026-12-22 18:22Z |
| 2026-11-30 | 13,989 | 6,322 (45%) | 3,973 | 438 | 727 | 199 | 985 | 837 MB | 433 MB | 25/25 | 2026-12-22 18:22Z |
| 2026-12-01 | 16,674 | 6,794 (41%) | 4,944 | 515 | 351 | 102 | 882 | 1,259 MB | 538 MB | 25/25 | 2026-12-22 18:22Z |
| 2026-12-02 | 16,472 | 6,949 (42%) | 4,944 | 550 | 283 | 112 | 1,060 | 1,235 MB | 497 MB | 25/25 | 2026-12-23 12:25Z |
| 2026-12-03 | 16,462 | 7,522 (46%) | 4,944 | 535 | 16 | 267 | 1,760 | 1,217 MB | 519 MB | 25/25 | 2026-12-24 12:15Z |
| 2026-12-04 | 16,881 | 9,067 (54%) | 4,944 | 890 | 5 | 0 | 3,228 | 1,226 MB | 612 MB | 25/25 | 2026-12-25 12:18Z |
| 2026-12-05 | 17,076 | 8,548 (50%) | 4,944 | 559 | 9 | 0 | 3,036 | 1,247 MB | 634 MB | 25/25 | 2026-12-26 11:37Z |
