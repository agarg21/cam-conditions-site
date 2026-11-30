# Bake-off humantest, 2026-11-30

Collected images: **20392** (day 6565, twilight 2204, night 11623)

| pass | day | twilight | night |
|---|---:|---:|---:|
| battle-mountain-summit | 78 | 28 | 132 |
| bennett-pass | 39 | 15 | 65 |
| big-hole-pass | 54 | 20 | 88 |
| black-butte-summit | 64 | 26 | 126 |
| blewett-pass | 87 | 34 | 177 |
| border-summit | 58 | 18 | 126 |
| bozeman-pass | 90 | 28 | 136 |
| brockway-summit | 32 | 13 | 63 |
| canyon-creek-pass | 82 | 30 | 126 |
| conway-summit | 116 | 26 | 126 |
| deadman-pass | 176 | 60 | 342 |
| deadman-summit | 116 | 26 | 126 |
| donner-pass | 700 | 189 | 1190 |
| echo-summit | 204 | 52 | 338 |
| fish-creek-summit | 88 | 26 | 134 |
| flesher-pass | 54 | 20 | 88 |
| fourth-of-july-pass | 168 | 66 | 344 |
| fredonyer-pass | 64 | 28 | 124 |
| geneva-summit | 88 | 28 | 132 |
| georgetown-summit | 88 | 28 | 132 |
| government-camp | 174 | 64 | 340 |
| hatchet-mountain-pass | 31 | 14 | 63 |
| highland-valley-summit | 56 | 18 | 128 |
| homestake-pass | 88 | 32 | 134 |
| horseshoe-bend-hill | 88 | 28 | 132 |
| kings-hill-pass | 86 | 30 | 138 |
| lewiston-hill | 84 | 32 | 132 |
| lolo-pass | 172 | 64 | 342 |
| lookout-pass | 168 | 64 | 346 |
| lost-trail-pass | 176 | 60 | 342 |
| loup-loup-pass | 57 | 26 | 124 |
| macdonald-pass | 88 | 32 | 134 |
| malad-summit | 88 | 26 | 134 |
| manastash-ridge | 27 | 11 | 66 |
| midvale-hill | 56 | 18 | 128 |
| monida-pass | 180 | 62 | 336 |
| ochoco-pass | 40 | 14 | 65 |
| pine-creek-pass | 86 | 28 | 134 |
| raynolds-pass | 92 | 28 | 134 |
| rogers-pass | 88 | 30 | 136 |
| santiam-pass | 180 | 60 | 338 |
| satus-pass | 124 | 49 | 246 |
| sexton-summit | 82 | 30 | 126 |
| sherman-pass | 112 | 56 | 251 |
| siskiyou-summit | 186 | 58 | 334 |
| snoqualmie-pass | 176 | 66 | 353 |
| snowmans-hill-summit | 32 | 13 | 63 |
| stage-road-pass | 82 | 30 | 126 |
| stevens-pass | 174 | 66 | 353 |
| stinkingwater-pass | 80 | 28 | 130 |
| sweetzer-summit | 90 | 26 | 132 |
| tejon-pass | 122 | 24 | 122 |
| teton-pass | 184 | 58 | 336 |
| tollgate | 174 | 62 | 342 |
| tombstone-pass | 40 | 15 | 64 |
| wauconda-pass | 26 | 11 | 66 |
| white-pass | 90 | 32 | 176 |
| willamette-pass | 184 | 58 | 336 |
| willow-creek-summit | 56 | 20 | 126 |

## Human-check re-test 2026-11-30: sonnet, prompts v4, set storm-2026-11-28-teton-pass

98 images the owner answered. Cost $0.21 (Message Batches). Failed readings: {'v4': 0}.

| light | prompt | agrees (person sure) | says snow, person bare | says bare, person snow | model unknown, person sure |
|---|---|---:|---:|---:|---:|
| day | v4 | 51/51 (100%) | 0 | 0 | 0 |
| twilight | v4 | 10/10 (100%) | 0 | 0 | 0 |
| night | v4 | 15/19 (79%) | 0 | 0 | 4 |

Snow beside the road, lanes bare (person), 0 images; model says snow on lanes:
- v4: 0/0 (0%)

Day + twilight, person sure: answer only when confidence k >= threshold, else "can't tell":

| prompt | k >= | answered | right when answered | says snow, person bare |
|---|---:|---:|---:|---:|
| v4 | 0.0 | 61/61 | 61/61 (100%) | 0 |
| v4 | 0.6 | 33/61 | 33/33 (100%) | 0 |
| v4 | 0.7 | 10/61 | 10/10 (100%) | 0 |
| v4 | 0.8 | 4/61 | 4/4 (100%) | 0 |
| v4 | 0.9 | 0/61 | 0/1 (0%) | 0 |

v4 center line (cl) vs the person's lane answer, all lights:

| cl | person bare | person snow | person can't tell |
|---|---:|---:|---:|
| vis | 0 | 0 | 0 |
| part | 0 | 1 | 0 |
| hid | 0 | 12 | 0 |
| none | 0 | 65 | 17 |
| u | 0 | 2 | 1 |

## Human-check re-test 2026-11-30: opus, prompts v4, set storm-2026-11-28-teton-pass

98 images the owner answered. Cost $0.60 (Message Batches). Failed readings: {'v4': 0}.

| light | prompt | agrees (person sure) | says snow, person bare | says bare, person snow | model unknown, person sure |
|---|---|---:|---:|---:|---:|
| day | v4 | 45/51 (88%) | 0 | 6 | 0 |
| twilight | v4 | 3/10 (30%) | 0 | 6 | 1 |
| night | v4 | 11/19 (58%) | 0 | 0 | 8 |

Snow beside the road, lanes bare (person), 0 images; model says snow on lanes:
- v4: 0/0 (0%)

Day + twilight, person sure: answer only when confidence k >= threshold, else "can't tell":

| prompt | k >= | answered | right when answered | says snow, person bare |
|---|---:|---:|---:|---:|
| v4 | 0.0 | 60/61 | 48/60 (80%) | 0 |
| v4 | 0.6 | 46/61 | 39/46 (85%) | 0 |
| v4 | 0.7 | 23/61 | 22/23 (96%) | 0 |
| v4 | 0.8 | 16/61 | 16/16 (100%) | 0 |
| v4 | 0.9 | 0/61 | 0/1 (0%) | 0 |

v4 center line (cl) vs the person's lane answer, all lights:

| cl | person bare | person snow | person can't tell |
|---|---:|---:|---:|
| vis | 0 | 0 | 0 |
| part | 0 | 1 | 0 |
| hid | 0 | 34 | 1 |
| none | 0 | 0 | 0 |
| u | 0 | 45 | 17 |
