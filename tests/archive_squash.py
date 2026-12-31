#!/usr/bin/env python3
"""When scripts/archive_squash.py may squash the private dataset's history (no network). It is irreversible, so only on a
push whose request says "squash": {"go": true}, at most once in 25 days (D16b monthly) and only when history holds
enough old copies to matter. The 12-26 pack was refused on 2026-12-28 with 'Private storage limit reached'. Run after
touching decide(), last_squash() or one_shard()."""
import os
import sys
from datetime import date

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import archive_squash as s  # noqa: E402

T = date(2026, 12, 28)
GO = {"squash": {"go": True}}
G = 1e9
CASES = [
    ("nightly cron only measures", (GO, "schedule", 100 * G, 50 * G, None, T), False, "measure only"),
    ("push without the request only measures", ({}, "push", 100 * G, 50 * G, None, T), False, "measure only"),
    ("go false only measures", ({"squash": {"go": False}}, "push", 100 * G, 50 * G, None, T), False, "measure only"),
    ("squash: true (not an object) only measures", ({"squash": True}, "push", 100 * G, 50 * G, None, T), False,
     "measure only"),
    ("first squash, history twice the tree", (GO, "push", 100 * G, 50 * G, None, T), True, "squash"),
    ("squashed 10 days ago", (GO, "push", 100 * G, 50 * G, date(2026, 12, 18), T), False, "< 25 days"),
    ("squashed 25 days ago", (GO, "push", 100 * G, 50 * G, date(2026, 12, 3), T), True, "squash"),
    ("little to reclaim", (GO, "push", 55 * G, 50 * G, None, T), False, "used only 1.10 x main"),
    ("figures missing", (GO, "push", None, 50 * G, None, T), False, "figures missing"),
]

REPORT = s.HEAD + "\n".join([
    "| 2026-12-03 04:51Z | 90.0 GB | 40.0 GB | 2.25 | none | squashed | |",
    "| 2026-12-03 04:58Z | 41.0 GB | 40.0 GB | 1.02 | none | checked after the squash (used can take a while to settle) | 25/25 |",
    "| 2026-12-10 04:51Z | 60.0 GB | 45.0 GB | 1.33 | none | measure only | |",
    "| 2026-12-28 15:40Z | 99.9 GB | 47.0 GB | 2.13 | none | not squashed: last squash 2026-12-03 (< 25 days) | |",
])


def main():
    bad = 0
    for name, args, want_go, want_why in CASES:
        go, why = s.decide(*args)
        ok = go == want_go and want_why in why
        bad += not ok
        print("ok " if ok else "BAD", name, "->", go, why)
    got = s.last_squash(REPORT)
    ok = got == date(2026, 12, 3)
    bad += not ok
    print("ok " if ok else "BAD", "last squash from the report's rows (a 'not squashed' row is not one) ->", got)
    ok = s.last_squash(s.HEAD) is None
    bad += not ok
    print("ok " if ok else "BAD", "no squash yet -> None")
    idx = {"raw/2026-12-01/0000/a/1.jpg": ["00.tar", 0, 1, "h"], "raw/2026-12-01/0100/a/1.jpg": ["01.tar", 0, 1, "h"],
           "raw/2026-12-01/0115/a/2.jpg": ["01.tar", 9, 1, "h"], "raw/2026-12-01/0115/manifest.json": ["01.tar", 5, 1, "h"],
           "raw/2026-12-01/0200/a/1.jpg": ["02.tar", 0, 1, "h"]}
    got = s.one_shard(idx)
    ok = got == ["raw/2026-12-01/0100/a/1.jpg", "raw/2026-12-01/0115/a/2.jpg"]
    bad += not ok
    print("ok " if ok else "BAD", "sample frames come from one shard, JSON left out ->", got)
    ok = s.one_shard({}) == []
    bad += not ok
    print("ok " if ok else "BAD", "empty index -> no frames")
    # outlook line (2026-12-31): growth since the squash settled, limit date, next allowed squash
    live = s.HEAD + "\n".join([
        "| 2026-12-28 15:24Z | 85.5 GB | 43.5 GB | 1.96 | none | measure only | |",
        "| 2026-12-28 16:22Z | 85.6 GB | 43.7 GB | 1.96 | none | squashed | |",
        "| 2026-12-28 16:22Z | 85.6 GB | 43.7 GB | 1.96 | none | checked after the squash (used can take a while to settle) | 25/25 |",
        "| 2026-12-29 13:05Z | 47.0 GB | 46.5 GB | 1.01 | none | measure only | |",
        "| 2026-12-30 12:17Z | 53.3 GB | 48.2 GB | 1.11 | none | measure only | |",
        "| 2026-12-31 12:44Z | 58.4 GB | 49.0 GB | 1.19 | none | measure only | |"]) + "\n"
    line = s.outlook(live) or ""
    checks = [
        ("rate from settled rows only (squash rows and rows < 36 h after it left out)",
         "5.0 GB a day from 2026-12-30 to 2026-12-31" in line),
        ("wall date at that rate, wall = where HF refused (85.5 GB)", "85.5 GB" in line and "about 2027-01-05" in line),
        ("says it is a straight line", "straight line" in line),
        ("next squash 25 days after the last", "allowed from 2027-01-22" in line),
        ("warns when full comes first", "WARNING" in line),
        ("one settled row is too few", s.outlook(live.rsplit("| 2026-12-31", 1)[0]) is None),
        ("past the wall says so, no future date", "Already at or past 85.5 GB" in (s.outlook(live.replace("58.4 GB | 49.0", "90.0 GB | 49.0")) or "")),
        ("no warning when the limit is after the next squash",
         "WARNING" not in (s.outlook(live.replace("58.4 GB | 49.0", "53.5 GB | 49.0")) or "WARNING")),
        ("falling says fell, not a negative growth", "fell 4.8 GB a day" in (s.outlook(live.replace("58.4 GB | 49.0", "48.4 GB | 49.0")) or "")),
        ("not growing: no limit date", "Not growing" in (s.outlook(live.replace("58.4 GB | 49.0", "46.0 GB | 49.0")) or "")),
        ("rate window: at most 3 days back", "from 2026-12-31 to 2027-01-03" in (s.outlook(live + "\n".join([
            "| 2027-01-01 12:44Z | 60.0 GB | 49.0 GB | 1.2 | none | measure only | |",
            "| 2027-01-02 12:44Z | 62.0 GB | 49.0 GB | 1.2 | none | measure only | |",
            "| 2027-01-03 12:44Z | 64.0 GB | 49.0 GB | 1.2 | none | measure only | |"])) or "")),
    ]
    once = s.with_outlook(s.with_outlook(live))
    checks += [
        ("outlook sits above the table, once, after rewrites", once.count(s.OUTLOOK) == 1
         and once.index(s.OUTLOOK) < once.index("| at | used |") and "\n\n\n" not in once),
        ("rows kept byte for byte", once.split("| at | used |")[1] == live.split("| at | used |")[1]),
        ("no outlook without enough rows", s.with_outlook(s.HEAD) == s.HEAD),
    ]
    # report() must never empty the file when the outlook fails (a hand-edited bad time used to raise mid-write)
    import tempfile
    d = tempfile.mkdtemp()
    old, s.REPORT = s.REPORT, os.path.join(d, "r.md")
    open(s.REPORT, "w").write(live.replace("2026-12-30 12:17Z", "2026-12-30 24:00Z"))
    s.report("| 2027-01-01 12:00Z | 60.0 GB | 49.0 GB | 1.22 | none | measure only | |")
    kept = open(s.REPORT).read()
    s.REPORT = old
    checks.append(("a bad row: report keeps every row and adds the new one", kept.count("measure only") == 5
                   and "2027-01-01 12:00Z" in kept))
    for name, ok in checks:
        bad += not ok
        print("ok " if ok else "BAD", name)
    print("all right" if not bad else f"{bad} wrong")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
