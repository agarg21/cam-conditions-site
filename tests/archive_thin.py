#!/usr/bin/env python3
"""Offline check of scripts/archive_thin.py (Q12c, D16b + D40): what a day keeps, and that rebuilt shards hold exactly
the kept frames + every JSON, byte for byte. No network. Run: python3 tests/archive_thin.py"""
import os
import sys
import tempfile
from datetime import date, datetime, timedelta, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import archive_index as ai  # noqa: E402
import archive_pack as ap  # noqa: E402
import archive_thin as at  # noqa: E402
import bakeoff as b  # noqa: E402

D = "2026-11-30"
fails = 0


def check(cond, msg):
    global fails
    if not cond:
        fails += 1
        print("FAIL", msg)


work = tempfile.mkdtemp()
src, old = os.path.join(work, "src"), os.path.join(work, "old")
files = []
t0 = datetime(2026, 11, 30, 0, 5, tzinfo=timezone.utc)
for i in range(0, 8 * 4):  # 8 hours, every 15 min, 2 passes x 2 cams (07:50 is the 08:00 frame: 9 camera-hours)
    t = t0 + timedelta(minutes=15 * i)
    hhmm = t.strftime("%H%M")
    for p in ("aa-pass", "bb-pass"):
        for c in (0, 1):
            path = f"raw/{D}/{hhmm}/{p}/{c}.jpg"
            data = f"{path}-{i}".encode() * 50
            os.makedirs(os.path.dirname(os.path.join(src, path)), exist_ok=True)
            open(os.path.join(src, path), "wb").write(data)
            files.append((path, len(data), f"h{path}", False))
    j = f"raw/{D}/{hhmm}/manifest.json"
    os.makedirs(os.path.dirname(os.path.join(src, j)), exist_ok=True)
    open(os.path.join(src, j), "wb").write(b'{"x": 1}')
    files.append((j, 8, f"h{j}", False))
idx, problems = ap.build_shards(D, files, src, old)
check(not problems and len(idx) == len(files), f"old shards {problems}")

# official status: bb-pass changes at 03:50 -> frames 02:50..04:50 of bb-pass are 'change'
st = {"bb-pass": [(datetime(2026, 11, 30, h, m, tzinfo=timezone.utc), ("bare" if (h, m) < (3, 50) else "snow", 1, 0))
                  for h in range(0, 8) for m in (5, 20, 35, 50)]}
frames, _ = ai.index_day(date.fromisoformat(D), [(p, s, h) for p, s, h, _ in files], st, {})
labelled = {f"raw/{D}/0620/aa-pass/1.jpg"}
reads = at.read_times([{"t": f"{D}T05:35:10+00:00", "p": "aa-pass", "c": 0, "m": "sonnet-pass-v4"},
                       {"t": f"{D}T06:35:10+00:00", "p": "aa-pass", "c": 1, "m": "student-v0"}])
storm = datetime(2026, 11, 30, 7, 10, tzinfo=timezone.utc).timestamp()
hints = ({}, {}, {"aa-pass": [(storm, storm + 1200)]})
keep, why = at.plan_day(frames, labelled, reads, hints, b.hint_of)
check(all(r["path"] in keep for r in frames if r["keep"]), "every hourly/change frame kept")
check(keep.get(f"raw/{D}/0620/aa-pass/1.jpg") == "labelled", f"labelled kept {keep.get(f'raw/{D}/0620/aa-pass/1.jpg')}")
check(keep.get(f"raw/{D}/0535/aa-pass/0.jpg") == "read", f"Claude-read kept {keep.get(f'raw/{D}/0535/aa-pass/0.jpg')}")
check(f"raw/{D}/0635/aa-pass/1.jpg" not in keep, "student reading alone does not keep a frame")
check(keep.get(f"raw/{D}/0720/aa-pass/0.jpg") == "snow-storm", "storm-window frame kept")
check(keep.get(f"raw/{D}/0320/bb-pass/1.jpg") == "change", "status-change window kept")
check(f"raw/{D}/0120/aa-pass/0.jpg" not in keep, "ordinary :20 frame dropped")
hourly = sum(r["keep"] == "hourly" for r in frames)
check(hourly == 9 * 4, f"one hourly frame per camera-hour ({hourly})")
check(why["dropped"] > 0 and sum(why.values()) == len(frames), f"counts {dict(why)}")

new, problems = at.rebuild(idx, set(keep), old, os.path.join(work, "s2"), os.path.join(work, "dst"))
check(not problems, f"rebuild problems {problems[:3]}")
want = {p for p in idx if not p.endswith(".jpg") or p in keep}
check(set(new) == want, f"new shards hold kept + JSON ({len(new)} vs {len(want)})")
for p, e in new.items():
    got = at.cut(os.path.join(work, "dst", e[0]), e[1], e[2])
    check(got == open(os.path.join(src, p), "rb").read(), f"bytes {p}")
    check(e[3] == idx[p][3], f"hash carried {p}")
print("archive_thin:", "ok" if not fails else f"{fails} failed", f"(kept {len(keep)} of {len(frames)}: {dict(why)})")
sys.exit(1 if fails else 0)
