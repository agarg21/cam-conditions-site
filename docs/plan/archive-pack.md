# Archive packing (Q12, OWNER D16a)

Updated 2026-12-01 08:18Z by scripts/archive_pack.py. Aggregates only. Each day's raw/ folder becomes 24 hourly tar shards under raw-packed/<date>/ plus index.json; jobs read frames through scripts/hfraw.py.

| day | files | shards | size | loose files deleted | sample re-read | packed at |
|---|---:|---:|---:|---|---|---|
| 2026-11-26 | 51 | 2 | 1 MB | yes | 25/25 | 2026-11-30 04:22Z |
| 2026-11-27 | 3,872 | 22 | 192 MB | yes | 25/25 | 2026-11-30 04:22Z |
| 2026-11-28 | 5,829 | 24 | 337 MB | yes | 25/25 | 2026-11-30 16:12Z |
| 2026-11-29 | 12,305 | 24 | 807 MB | yes | 25/25 | 2026-12-01 08:18Z |
