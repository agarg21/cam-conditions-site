#!/usr/bin/env python3
"""When scripts/archive_squash.py may squash the private dataset's history (no network). It is irreversible: the nightly
run does it by itself only once used storage reaches 75 GB (OWNER D67a, 2027-01-01), a push only when its request says
"squash": {"go": true}; either at most once in 7 days (D67a; was 25, D16b), only when history holds enough old copies to
matter, and the nightly run never again after a squash whose check failed (held()). The 12-26 pack was refused on
2026-12-28 with 'Private storage limit reached'. Run after touching decide(), held(), last_squash(), outlook(),
tell_next(), one_shard(), history_start() or history_gap()."""
import os
import sys
from datetime import date

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import archive_squash as s  # noqa: E402

T = date(2026, 12, 28)
GO = {"squash": {"go": True}}
G = 1e9
CASES = [
    # nightly cron (D67a): by itself at 75 GB, at most once in 7 days, never held, never without figures
    ("nightly under 75 GB only measures", ({}, "schedule", 74.9 * G, 50 * G, None, T), False, "measure only"),
    ("nightly under 75 GB only measures, even with go true", (GO, "schedule", 60 * G, 40 * G, None, T), False,
     "measure only"),
    ("nightly at 75 GB squashes by itself", ({}, "schedule", 75 * G, 50 * G, date(2026, 12, 21), T), True, "automatic"),
    ("nightly over 75 GB, last squash 6 days ago", ({}, "schedule", 80 * G, 50 * G, date(2026, 12, 22), T), False,
     "< 7 days"),
    ("nightly over 75 GB, last squash 7 days ago", ({}, "schedule", 80 * G, 50 * G, date(2026, 12, 21), T), True,
     "automatic"),
    ("nightly, used unreadable", ({}, "schedule", None, 50 * G, None, T), False, "figures missing"),
    ("nightly, main unreadable", ({}, "schedule", 80 * G, None, None, T), False, "figures missing"),
    ("nightly over 75 GB but held", ({}, "schedule", 80 * G, 50 * G, None, T, "no check recorded"), False, "held"),
    ("nightly over 75 GB, little to reclaim", ({}, "schedule", 80 * G, 70 * G, None, T), False, "used only 1.14 x main"),
    ("manual dispatch never squashes", (GO, "workflow_dispatch", 100 * G, 50 * G, None, T), False, "measure only"),
    ("a push without go does not squash at 100 GB", ({}, "push", 100 * G, 50 * G, None, T), False, "measure only"),
    ("go 'true' (a string) is not go", ({"squash": {"go": "true"}}, "push", 100 * G, 50 * G, None, T), False,
     "measure only"),
    ("pushed go true squashes even when held", (GO, "push", 100 * G, 50 * G, None, T, "the squash failed"), True,
     "pushed request"),
    ("push without the request only measures", ({}, "push", 100 * G, 50 * G, None, T), False, "measure only"),
    ("go false only measures", ({"squash": {"go": False}}, "push", 100 * G, 50 * G, None, T), False, "measure only"),
    ("squash: true (not an object) only measures", ({"squash": True}, "push", 100 * G, 50 * G, None, T), False,
     "measure only"),
    ("first squash, history twice the tree", (GO, "push", 100 * G, 50 * G, None, T), True, "squash"),
    ("pushed, squashed 5 days ago", (GO, "push", 100 * G, 50 * G, date(2026, 12, 23), T), False, "< 7 days"),
    ("pushed, squashed 7 days ago", (GO, "push", 100 * G, 50 * G, date(2026, 12, 21), T), True, "squash"),
    ("little to reclaim", (GO, "push", 55 * G, 50 * G, None, T), False, "used only 1.10 x main"),
    ("figures missing", (GO, "push", None, 50 * G, None, T), False, "figures missing"),
]

REPORT = s.HEAD + "\n".join([
    "| 2026-12-03 04:51Z | 90.0 GB | 40.0 GB | 2.25 | none | squashed | |",
    "| 2026-12-03 04:58Z | 41.0 GB | 40.0 GB | 1.02 | none | checked after the squash (used can take a while to settle) | 25/25 |",
    "| 2026-12-10 04:51Z | 60.0 GB | 45.0 GB | 1.33 | none | measure only | |",
    "| 2026-12-28 15:40Z | 99.9 GB | 47.0 GB | 2.13 | none | not squashed: last squash 2026-12-03 (< 7 days) | |",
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
        ("next squash 7 days after the last", "allowed from 2027-01-04" in line),
        ("says when it reaches 75 GB (automatic squash)", "reaches 75 GB" in line and "about 2027-01-03" in line),
        ("no warning: the wall (01-05) comes after the next allowed squash (01-04)", "WARNING" not in line),
        ("warns when the wall comes first", "WARNING" in (s.outlook(live.replace("58.4 GB | 49.0", "80.0 GB | 49.0")) or "")),
        ("not held after a 25/25 check", "HELD" not in line),
        ("says when held", "HELD" in (s.outlook(live.replace("| 25/25 |", "| 24/25 |")) or "")),
        ("one settled row is too few", s.outlook(live.rsplit("| 2026-12-31", 1)[0]) is None),
        ("past the wall says so, no future date", "Already at or past 85.5 GB" in (s.outlook(live.replace("58.4 GB | 49.0", "90.0 GB | 49.0")) or "")),
        ("no warning when the limit is after the next squash",
         "WARNING" not in (s.outlook(live.replace("58.4 GB | 49.0", "53.5 GB | 49.0")) or "WARNING")),
        ("no 75 GB date once past it", "reaches 75 GB" not in (s.outlook(live.replace("58.4 GB | 49.0", "76.0 GB | 49.0")) or "reaches 75 GB")),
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
    # held(): automatic squashes stop after a squash whose check failed or is missing (D67a: stop and report)
    sq = "| 2027-01-04 05:00Z | 76.0 GB | 52.0 GB | 1.46 | none | squashed (automatic, D67a) | |"
    chk = "| 2027-01-04 05:09Z | 53.0 GB | 52.0 GB | 1.02 | none | checked after the squash (used can take a while to settle) | {} |"
    later = "| 2027-01-05 05:00Z | 56.0 GB | 53.0 GB | 1.06 | none | measure only | |"
    base = live.rstrip("\n") + "\n"
    checks += [
        ("held: none before any squash", s.held(s.HEAD) is None),
        ("held: live report (25/25) is not held", s.held(live) is None),
        ("held: squash with no check row", "no check" in (s.held(base + sq + "\n" + later + "\n") or "")),
        ("held: 24/25 re-read", "24/25" in (s.held(base + sq + "\n" + chk.format("24/25") + "\n") or "")),
        ("held: 0/0 re-read", s.held(base + sq + "\n" + chk.format("0/0") + "\n") is not None),
        ("held: empty sample", s.held(base + sq + "\n" + chk.format("") + "\n") is not None),
        ("held: figures not read after", "storage" in (s.held(base + sq + "\n" + chk.format("25/25").replace(
            "53.0 GB | 52.0 GB | 1.02", "? | ? | ?") + "\n") or "")),
        ("held: squash call failed", "failed" in (s.held(base + "| 2027-01-04 05:00Z | 76.0 GB | 52.0 GB | 1.46 | none | "
                                                           "squash failed: HfHubHTTPError | |\n") or "")),
        ("not held: newest squash checked 25/25 though an older one failed",
         s.held(base.replace("| 25/25 |", "| 3/25 |") + sq + "\n" + chk.format("25/25") + "\n" + later + "\n") is None),
        ("held: lifted by a 'hold lifted' row after the failed check",
         s.held(base + sq + "\n" + chk.format("24/25") + "\n| 2027-01-05 09:00Z | ? | ? | ? | none | hold lifted: re-read "
                "by hand 25/25 | |\n") is None),
        ("held: a 'hold lifted' row before the newest squash does not lift its failed check",
         s.held(base + "| 2027-01-01 09:00Z | ? | ? | ? | none | hold lifted: x | |\n" + sq + "\n" + chk.format("24/25")
                + "\n") is not None),
        ("nightly, held and under 75 GB: measure only", s.decide({}, "schedule", 60 * G, 50 * G, None, T, "x")
         == (False, "measure only")),
        ("automatic squash row counts for the 7-day rule", s.last_squash(base + sq + "\n") == date(2027, 1, 4)),
        ("a failed squash is no squash for the 7-day rule", s.last_squash(base + "| 2027-01-04 05:00Z | 76.0 GB | 52.0 GB "
                                                                          "| 1.46 | none | squash failed: X | |\n") == date(2026, 12, 28)),
    ]
    # history_gap()/history_start(): the 7-day rule read from HF's own history too (the 2027-01-01 13:48Z report
    # commit was lost to a merge clash; a lost 'squashed' row must not allow a second squash the next night)
    from datetime import datetime, timezone, timedelta
    auto = (True, "squash (automatic: used 80.0 GB >= 75 GB, D67a)")

    class C:
        def __init__(self, when):
            self.created_at = when

    class Api:
        def __init__(self, commits=None, fail=False):
            self.commits, self.fail = commits or [], fail

        def list_repo_commits(self, repo, repo_type=None):
            if self.fail:
                raise OSError("down")
            return self.commits

    j4 = date(2027, 1, 4)
    sq_at = datetime(2027, 1, 4, 5, 0, tzinfo=timezone.utc)
    hist = [C(sq_at + timedelta(hours=h)) for h in (30, 20, 0)]  # newest first, as HF lists them
    checks += [
        ("HF history start = its oldest commit (the squash)", s.history_start(Api(hist)) == j4),
        ("HF history start in UTC (a -08:00 stamp late on Jan 3 is Jan 4 UTC)",
         s.history_start(Api([C(datetime(2027, 1, 3, 21, 0, tzinfo=timezone(timedelta(hours=-8))))])) == j4),
        ("HF history not read -> None", s.history_start(Api(fail=True)) is None),
        ("no commits -> None", s.history_start(Api([])) is None),
        ("report row lost: HF history from yesterday stops the squash",
         s.history_gap(*auto, date(2027, 1, 4), date(2027, 1, 5)) == (False, "not squashed: HF history starts "
                                                                      "2027-01-04 (a squash then; < 7 days)")),
        ("HF history 6 days back stops it", not s.history_gap(*auto, date(2026, 12, 29), date(2027, 1, 4))[0]),
        ("HF history 7 days back lets it go", s.history_gap(*auto, date(2026, 12, 28), date(2027, 1, 4)) == auto),
        ("HF history not read: no squash", "HF history not read" in s.history_gap(*auto, None, date(2027, 1, 4))[1]
         and not s.history_gap(*auto, None, date(2027, 1, 4))[0]),
        ("a pushed request is held to HF's history too", not s.history_gap(True, "squash (pushed request)",
                                                                          date(2027, 1, 3), date(2027, 1, 4))[0]),
        ("no squash decided: reason kept, history not needed", s.history_gap(False, "measure only", None, j4)
         == (False, "measure only")),
    ]
    # tell_next(): one line at the top of 'Waiting on', once; other lines kept
    nx = os.path.join(d, "NEXT.md")
    open(nx, "w").write("# Next\n\n## Next up\n- a\n\n## Waiting on\n- Owner: D68\n- b\n")
    s.tell_next("Archive: check failed", nx)
    s.tell_next("Archive: check failed", nx)
    got = open(nx).read()
    checks.append(("NEXT.md gets the line once, first under Waiting on, others kept",
                   got == "# Next\n\n## Next up\n- a\n\n## Waiting on\n- Archive: check failed\n- Owner: D68\n- b\n"))
    # in the workflow the line waits in NEXT_LINE_FILE until the report is pushed, then --apply-next adds it
    lf = os.path.join(d, "next-line.txt")
    os.environ["NEXT_LINE_FILE"] = lf
    open(nx, "w").write("# Next\n\n## Waiting on\n- b\n")
    oldn, s.NEXT = s.NEXT, nx
    s.tell_next("Archive: squash failed")
    untouched = open(nx).read() == "# Next\n\n## Waiting on\n- b\n"
    s.apply_later(lf)
    applied = open(nx).read() == "# Next\n\n## Waiting on\n- Archive: squash failed\n- b\n"
    s.NEXT = oldn
    del os.environ["NEXT_LINE_FILE"]
    checks.append(("workflow: NEXT.md untouched until --apply-next, then the line is added", untouched and applied))
    checks.append(("no line file: --apply-next does nothing", s.apply_later(os.path.join(d, "none.txt")) == 0))
    for name, ok in checks:
        bad += not ok
        print("ok " if ok else "BAD", name)
    print("all right" if not bad else f"{bad} wrong")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
