# Archive measurement (Q12b)

Made 2026-11-29 16:20Z by scripts/archive_index.py from the private dataset's file tree (sizes as stored) and status/ files. Aggregates only. Complete UTC days; frames = saved camera JPEGs.
Dup = the same picture as that camera's previous run (the DOT had not refreshed it). Kept after 30 days = what docs/plan/archive.md's policy would keep (frame nearest :00 per camera-hour, plus frames within 1 h of an official-status change); labeled and reviewed images are kept separately and not counted.

| day | runs | cameras | frames | images | mean | JSON files | JSON | dup frames | kept after 30 d | kept size |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 2026-11-26 | 3 | 15 | 45 | 1 MB | 27 KB | 6 | 0 MB | 0 (0%) | 45 (100%) | 1 MB |
| 2026-11-27 | 91 | 44 | 3,435 | 136 MB | 40 KB | 437 | 56 MB | 0 (0%) | 934 (27%) | 38 MB |
| 2026-11-28 | 98 | 110 | 5,308 | 267 MB | 50 KB | 521 | 70 MB | 42 (1%) | 1,784 (34%) | 92 MB |

## Latest complete day: 2026-11-28

- Light: day 2,144, twilight 612, night 2,552 frames; official-status changes that day: 63.
- Per camera per day: 2.4 MB of images; whole day 337 MB in 5,829 files.
- JSON by feed: idaho_winterroads.json 56 MB, odot_rw_reports.json 7 MB, iowa_winter_driving.json 4 MB, manifest.json 2 MB, mdt_road_conditions.json 1 MB, wsdot_pass_reports.json 1 MB.
- Duplicates: 42 frames (1%, 6 MB) repeat the previous run's picture.
- Unthinned, 100 GB lasts ~297 days at this rate (ignores growth and what is already stored).
- With the policy, a day older than 30 days shrinks to ~110 MB (34% of frames): 30 days full ≈ 10.12 GB, then +110 MB/day ≈ ~27 months more to 100 GB.
