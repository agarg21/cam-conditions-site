# Archive measurement (Q12b)

Made 2026-12-29 13:04Z by scripts/archive_index.py from the private dataset's file tree (sizes as stored) and status/ files. Aggregates only. Complete UTC days; frames = saved camera JPEGs.
Dup = the same picture as that camera's previous run (the DOT had not refreshed it). Kept after 20 days = what docs/plan/archive.md's policy would keep (frame nearest :00 per camera-hour, plus frames within 1 h of an official-status change); labelled, reviewed, read and snow-hinted frames are also kept (archive_thin.py) and not counted here.

| day | runs | cameras | frames | images | mean | JSON files | JSON | dup frames | kept after 20 d | kept size |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 2026-11-26 | 3 | 15 | 45 | 1 MB | 27 KB | 6 | 0 MB | 0 (0%) | 45 (100%) | 1 MB |
| 2026-11-27 | 91 | 44 | 3,435 | 136 MB | 40 KB | 437 | 56 MB | 0 (0%) | 934 (27%) | 38 MB |
| 2026-11-28 | 98 | 110 | 5,308 | 267 MB | 50 KB | 521 | 70 MB | 42 (1%) | 1,784 (34%) | 92 MB |
| 2026-11-29 | 90 | 136 | 11,770 | 722 MB | 61 KB | 535 | 84 MB | 314 (3%) | 3,451 (29%) | 203 MB |
| 2026-11-30 | 86 | 206 | 13,989 | 804 MB | 58 KB | 340 | 33 MB | 277 (2%) | 4,411 (32%) | 256 MB |
| 2026-12-01 | 81 | 206 | 16,674 | 1.22 GB | 73 KB | 466 | 39 MB | 416 (2%) | 5,459 (33%) | 395 MB |
| 2026-12-02 | 80 | 206 | 16,472 | 1.20 GB | 73 KB | 462 | 38 MB | 422 (3%) | 5,494 (33%) | 385 MB |
| 2026-12-03 | 80 | 206 | 16,462 | 1.18 GB | 71 KB | 464 | 41 MB | 366 (2%) | 5,479 (33%) | 377 MB |
| 2026-12-04 | 82 | 206 | 16,881 | 1.19 GB | 70 KB | 472 | 40 MB | 455 (3%) | 5,834 (35%) | 395 MB |
| 2026-12-05 | 83 | 206 | 17,076 | 1.21 GB | 71 KB | 476 | 40 MB | 590 (3%) | 5,503 (32%) | 380 MB |
| 2026-12-06 | 82 | 206 | 16,168 | 1.16 GB | 72 KB | 470 | 41 MB | 644 (4%) | 5,337 (33%) | 373 MB |
| 2026-12-07 | 79 | 233 | 13,750 | 1.01 GB | 74 KB | 454 | 36 MB | 433 (3%) | 4,910 (36%) | 345 MB |
| 2026-12-08 | 81 | 258 | 16,857 | 1.12 GB | 66 KB | 468 | 40 MB | 709 (4%) | 5,726 (34%) | 370 MB |
| 2026-12-09 | 78 | 300 | 17,635 | 1.10 GB | 62 KB | 456 | 39 MB | 663 (4%) | 6,184 (35%) | 391 MB |
| 2026-12-10 | 73 | 387 | 20,900 | 1.02 GB | 49 KB | 435 | 41 MB | 597 (3%) | 7,660 (37%) | 377 MB |
| 2026-12-11 | 71 | 386 | 23,326 | 1.03 GB | 44 KB | 428 | 41 MB | 948 (4%) | 9,283 (40%) | 414 MB |
| 2026-12-12 | 72 | 386 | 24,416 | 1.31 GB | 54 KB | 432 | 42 MB | 915 (4%) | 9,393 (38%) | 481 MB |
| 2026-12-13 | 72 | 386 | 24,633 | 1.31 GB | 53 KB | 432 | 42 MB | 1,055 (4%) | 9,694 (39%) | 492 MB |
| 2026-12-14 | 71 | 386 | 24,366 | 1.32 GB | 54 KB | 428 | 41 MB | 939 (4%) | 9,281 (38%) | 494 MB |
| 2026-12-15 | 70 | 386 | 23,907 | 1.28 GB | 53 KB | 424 | 41 MB | 1,043 (4%) | 9,821 (41%) | 504 MB |
| 2026-12-16 | 68 | 386 | 23,134 | 1.27 GB | 55 KB | 416 | 42 MB | 822 (4%) | 9,311 (40%) | 491 MB |
| 2026-12-17 | 96 | 385 | 32,393 | 1.77 GB | 55 KB | 528 | 50 MB | 1,735 (5%) | 10,618 (33%) | 528 MB |
| 2026-12-18 | 94 | 383 | 31,590 | 1.72 GB | 54 KB | 534 | 48 MB | 1,446 (5%) | 9,813 (31%) | 503 MB |
| 2026-12-19 | 96 | 383 | 32,242 | 1.73 GB | 54 KB | 576 | 53 MB | 1,574 (5%) | 10,082 (31%) | 524 MB |
| 2026-12-20 | 91 | 385 | 30,248 | 1.63 GB | 54 KB | 556 | 51 MB | 1,490 (5%) | 9,770 (32%) | 519 MB |
| 2026-12-21 | 109 | 382 | 34,566 | 1.90 GB | 55 KB | 628 | 56 MB | 3,688 (11%) | 10,313 (30%) | 512 MB |
| 2026-12-22 | 109 | 420 | 36,253 | 2.10 GB | 58 KB | 640 | 59 MB | 3,139 (9%) | 9,674 (27%) | 540 MB |
| 2026-12-23 | 107 | 425 | 39,504 | 2.24 GB | 57 KB | 723 | 64 MB | 3,015 (8%) | 10,483 (27%) | 572 MB |
| 2026-12-24 | 107 | 424 | 39,369 | 2.27 GB | 58 KB | 869 | 68 MB | 3,073 (8%) | 11,047 (28%) | 591 MB |
| 2026-12-25 | 108 | 436 | 40,103 | 2.41 GB | 60 KB | 1,109 | 71 MB | 3,447 (9%) | 11,797 (29%) | 641 MB |
| 2026-12-26 | 107 | 466 | 43,396 | 2.86 GB | 66 KB | 1,261 | 76 MB | 4,478 (10%) | 13,083 (30%) | 846 MB |
| 2026-12-27 | 104 | 472 | 42,427 | 2.83 GB | 67 KB | 1,256 | 74 MB | 3,785 (9%) | 13,111 (31%) | 843 MB |
| 2026-12-28 | 112 | 489 | 47,209 | 3.07 GB | 65 KB | 1,322 | 77 MB | 5,021 (11%) | 12,783 (27%) | 876 MB |

## Latest complete day: 2026-12-28

- Light: day 15,038, twilight 5,643, night 26,528 frames; official-status changes that day: 256.
- Per camera per day: 6.3 MB of images; whole day 3.15 GB in 48,531 files.
- JSON by feed: manifest.json 22 MB, idaho_winterroads.json 14 MB, iowa_winter_driving.json 11 MB, mn_winter_driving.json 5 MB, ia_events.json 4 MB, wsdot_road_alerts.json 3 MB.
- Duplicates: 5,021 frames (11%, 529 MB) repeat the previous run's picture.
- Unthinned, 100 GB lasts ~32 days at this rate (ignores growth and what is already stored).
- With the policy, a day older than 20 days shrinks to ~892 MB (27% of frames): 20 days full ≈ 63.02 GB, then +892 MB/day ≈ ~1 months more to 100 GB.

## Sampling at save time (Q44, OWNER D61; config/sample.json mode now: shadow)

Counted by scripts/sample.py in each collect run. Shadow = it decided and logged but still stored every frame, so 'kept' is what mode on would store. Why: first rule that kept the frame (snow hint, strip, read, change, sample, nosignal); dropped = not stored (in shadow: would not be). Camera images only: JSON, readings, status and thumbs are always stored.

| day | mode | runs | frames | kept | images | kept size | why kept |
|---|---|---:|---:|---:|---:|---:|---|
| 2026-12-28 | shadow | 30 | 12,572 | 8,636 (69%) | 917 MB | 510 MB (56%) | snow 6,428, change 1,286, sample 343, nosignal 278, strip 205, read 96 |
| 2026-12-29 (so far) | shadow | 63 | 26,650 | 8,041 (30%) | 1.61 GB | 415 MB (26%) | sample 3,089, change 2,382, snow 1,291, strip 1,139, nosignal 130, read 10 |

- Latest day 2026-12-28 (30 runs): 510 MB of 917 MB camera images kept, 8,636 of 12,572 frames.
