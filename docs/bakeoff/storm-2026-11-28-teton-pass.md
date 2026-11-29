# Storm check: Teton Pass (WY 22), 2026-11-28 16:39Z to 2026-11-29 05:08Z

Trigger: Winter Storm Warning until 2026-11-28T11:00:00-07:00. Storm mode from 16:39Z Nov 28, last trigger 17:08Z Nov 28, window (+12 h) closed at 05:08Z Nov 29. Report made 2026-11-29 05:17Z.
Aggregates only; per-image readings stay in the private dataset. Readings run in daylight and twilight only.

## Our readings (Sonnet, prompt pass-v4)

- Readings: 16 (day 12, twilight 4), 8 reading runs.
- Answered (k >= 0.7, lanes bare or snow): 2/16 (12%).
- Sure readings: snow 2; snow falling seen in 2 of 16.

## Sonnet vs Opus re-read (storm mode re-reads every reading)

| set | pairs | same lanes answer | Sonnet snow, Opus bare | Sonnet bare, Opus snow | snow falling agrees |
|---|---:|---:|---:|---:|---:|
| all readings | 16 | 13/16 (81%) | 3 | 0 | 5/16 (31%) |
| Sonnet sure (k >= 0.7) | 2 | 2/2 (100%) | 0 | 0 | 1/2 (50%) |

Opus lanes on all pairs: snow 12, bare 3, unknown 1. Readings without a re-read: 0 (re-read failed or ran out of budget pace).

## Official report in the window

- Checks: 49; wording seen: “No current report” 49x.
- Report updated 0 time(s) in the window.
- Changes: 0.

## Lead time (cameras vs official report)

- Snow on the lanes: cameras first 17:08Z Nov 28; official report never said snow or ice.
- Bare again: cameras not seen; official not seen.

Note: the official report covers the whole pass and a camera one spot; “snow in places” vs one bare camera is not an error.

## Owner check set

review/storm-2026-11-28-teton-pass/: 98 images (day 52, night 36, twilight 10), 16 of them are images we read; model readings are not in the set (compare after the owner answers).

