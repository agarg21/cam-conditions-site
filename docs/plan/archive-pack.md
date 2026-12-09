# Archive packing (Q12, OWNER D16a)

Updated 2026-12-09 18:27Z by scripts/archive_pack.py. Aggregates only. Each day's raw/ folder becomes 24 hourly tar shards under raw-packed/<date>/ plus index.json; jobs read frames through scripts/hfraw.py.

| day | files | shards | size | loose files deleted | sample re-read | packed at |
|---|---:|---:|---:|---|---|---|
| 2026-11-26 | 51 | 2 | 1 MB | yes | 25/25 | 2026-11-30 04:22Z |
| 2026-11-27 | 3,872 | 22 | 192 MB | yes | 25/25 | 2026-11-30 04:22Z |
| 2026-11-28 | 5,829 | 24 | 337 MB | yes | 25/25 | 2026-11-30 16:12Z |
| 2026-11-29 | 12,305 | 24 | 807 MB | yes | 25/25 | 2026-12-01 08:18Z |
| 2026-11-30 | 14,329 | 24 | 837 MB | yes | 25/25 | 2026-12-03 04:20Z |
| 2026-12-01 | 17,140 | 24 | 1,259 MB | yes | 25/25 | 2026-12-03 04:20Z |
| 2026-12-02 | 16,934 | 24 | 1,235 MB | yes | 25/25 | 2026-12-04 05:35Z |
| 2026-12-03 | 16,926 | 24 | 1,217 MB | yes | 25/25 | 2026-12-05 13:45Z |
| 2026-12-04 | 17,353 | 24 | 1,226 MB | yes | 25/25 | 2026-12-06 13:57Z |
| 2026-12-05 | 17,552 | 24 | 1,247 MB | yes | 25/25 | 2026-12-07 16:17Z |
| 2026-12-06 | 16,638 | 24 | 1,202 MB | yes | 25/25 | 2026-12-08 15:56Z |
| 2026-12-07 | 14,204 | 23 | 1,048 MB | yes | 25/25 | 2026-12-09 18:27Z |
