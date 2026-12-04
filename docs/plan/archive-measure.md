# Archive measurement (Q12b)

Made 2026-12-04 05:35Z by scripts/archive_index.py from the private dataset's file tree (sizes as stored) and status/ files. Aggregates only. Complete UTC days; frames = saved camera JPEGs.
Dup = the same picture as that camera's previous run (the DOT had not refreshed it). Kept after 30 days = what docs/plan/archive.md's policy would keep (frame nearest :00 per camera-hour, plus frames within 1 h of an official-status change); labeled and reviewed images are kept separately and not counted.

| day | runs | cameras | frames | images | mean | JSON files | JSON | dup frames | kept after 30 d | kept size |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 2026-11-26 | 3 | 15 | 45 | 1 MB | 27 KB | 6 | 0 MB | 0 (0%) | 45 (100%) | 1 MB |
| 2026-11-27 | 91 | 44 | 3,435 | 136 MB | 40 KB | 437 | 56 MB | 0 (0%) | 934 (27%) | 38 MB |
| 2026-11-28 | 98 | 110 | 5,308 | 267 MB | 50 KB | 521 | 70 MB | 42 (1%) | 1,784 (34%) | 92 MB |
| 2026-11-29 | 90 | 136 | 11,770 | 722 MB | 61 KB | 535 | 84 MB | 314 (3%) | 3,451 (29%) | 203 MB |
| 2026-11-30 | 86 | 206 | 13,989 | 804 MB | 58 KB | 340 | 33 MB | 277 (2%) | 4,411 (32%) | 256 MB |
| 2026-12-01 | 81 | 206 | 16,674 | 1.22 GB | 73 KB | 466 | 39 MB | 416 (2%) | 5,459 (33%) | 395 MB |
| 2026-12-02 | 80 | 206 | 16,472 | 1.20 GB | 73 KB | 462 | 38 MB | 422 (3%) | 5,494 (33%) | 385 MB |
| 2026-12-03 | 80 | 206 | 16,462 | 1.18 GB | 71 KB | 464 | 41 MB | 366 (2%) | 5,479 (33%) | 377 MB |

## Latest complete day: 2026-12-03

- Light: day 4,985, twilight 1,800, night 9,677 frames; official-status changes that day: 125.
- Per camera per day: 5.7 MB of images; whole day 1.22 GB in 16,926 files.
- JSON by feed: idaho_winterroads.json 14 MB, iowa_winter_driving.json 10 MB, manifest.json 5 MB, wsdot_road_alerts.json 4 MB, nd_roads.json 4 MB, odot_rw_reports.json 2 MB.
- Duplicates: 366 frames (2%, 80 MB) repeat the previous run's picture.
- Unthinned, 100 GB lasts ~82 days at this rate (ignores growth and what is already stored).
- With the policy, a day older than 30 days shrinks to ~389 MB (33% of frames): 30 days full ≈ 36.52 GB, then +389 MB/day ≈ ~5 months more to 100 GB.
