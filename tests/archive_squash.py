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
    print("all right" if not bad else f"{bad} wrong")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
