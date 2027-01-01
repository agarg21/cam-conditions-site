#!/usr/bin/env python3
"""archive_rows.merge_rows(): after archive.yml's `git pull -X ours` (a clash with another writer), every dated row of
main's copy of an archive report is put back, in time order, a 'squashed' row before its same-minute 'checked after'
row (OWNER D67a hold rows must survive; the 2027-01-01 13:48Z report was lost to a clash). No network. Run it after
touching scripts/archive_rows.py or archive.yml's Commit step."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import archive_rows as r  # noqa: E402

HEAD = "# Archive storage\n\nOutlook (BOT).\n\n| at | used | action |\n|---|---|---|\n"
A = "| 2026-12-31 12:44Z | 58.4 GB | measure only |"
SQ = "| 2027-01-04 05:00Z | 76.0 GB | squashed (automatic, D67a) |"
CK = "| 2027-01-04 05:00Z | 53.0 GB | checked after the squash | 24/25 |"
B = "| 2027-01-05 13:13Z | 60.0 GB | measure only |"
ours = HEAD + "\n".join([A, B]) + "\n"
theirs = HEAD.replace("BOT", "OPERATOR") + "\n".join([A, SQ, CK]) + "\n"
got = r.merge_rows(ours, theirs)
checks = [
    ("dropped rows put back in time order, squash before its check", got == HEAD + "\n".join([A, SQ, CK, B]) + "\n"),
    ("this run's header and outlook kept", "Outlook (BOT)." in got and "OPERATOR" not in got),
    ("nothing missing: text unchanged", r.merge_rows(got, theirs) == got),
    ("pack-style day rows sorted by day", r.merge_rows("h\n| 2026-12-29 | 1 |\n| 2026-12-31 | 3 |\n",
                                                       "h\n| 2026-12-30 | 2 |\n")
     == "h\n| 2026-12-29 | 1 |\n| 2026-12-30 | 2 |\n| 2026-12-31 | 3 |\n"),
    ("no table yet: rows appended", r.merge_rows("h\n", "h\n| 2026-12-30 | 2 |\n") == "h\n| 2026-12-30 | 2 |\n"),
    ("text after the table kept", r.merge_rows("h\n| 2026-12-29 | 1 |\n\n- note\n", "| 2026-12-30 | 2 |\n")
     == "h\n| 2026-12-29 | 1 |\n| 2026-12-30 | 2 |\n\n- note\n"),
    ("header rows are not dated rows", r.merge_rows(ours, "| at | used | action |\n|---|---|---|\n") == ours),
]
bad = 0
for name, ok in checks:
    bad += not ok
    print("ok " if ok else "BAD", name)
print("all right" if not bad else f"{bad} wrong")
sys.exit(1 if bad else 0)
