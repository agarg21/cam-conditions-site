#!/usr/bin/env python3
"""archive_index.sample_lines(): the sampler's per-day tally in docs/plan/archive-measure.md (Q44, OWNER D61; no network).
Run after touching sample_lines() or the "log" that scripts/sample.apply() keeps."""
import os
import sys
from datetime import datetime, timezone

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import archive_index as ai  # noqa: E402

BAD = []


def check(name, ok):
    print(("ok   " if ok else "FAIL ") + name)
    if not ok:
        BAD.append(name)


NOW = datetime(2026, 12, 30, 4, 40, tzinfo=timezone.utc)
LOG = {
    "2026-12-28": {"runs": 26, "frames": 10700, "kept": 6600, "mb": 790.0, "kept_mb": 380.5,
                   "why": {"snow": 6000, "dropped": 4100, "strip": 400, "sample": 200}},
    "2026-12-29": {"runs": 96, "frames": 40000, "kept": 12000, "mb": 2900.0, "kept_mb": 900.0, "mode": "shadow",
                   "why": {"sample": 7000, "dropped": 28000, "snow": 5000}},
    "2026-12-30": {"runs": 19, "frames": 8000, "kept": 2000, "mb": 600.0, "kept_mb": 150.0, "mode": "on",
                   "why": {"dropped": 6000, "sample": 2000}},
}
L = ai.sample_lines(LOG, NOW, "on")
txt = "\n".join(L)
rows = [x for x in L if x.startswith("| 2026")]
check("empty log: no section", ai.sample_lines({}, NOW, "shadow") == [] and ai.sample_lines(None, NOW, "on") == [])
check("one row a day, in order", [r.split(" |")[0] for r in rows] == ["| 2026-12-28", "| 2026-12-29", "| 2026-12-30 (so far)"])
check("old rows without a mode read shadow", "| 2026-12-28 | shadow | 26 |" in txt)
check("mode on shown", "| 2026-12-30 (so far) | on | 19 |" in txt)
check("kept share of frames and of MB", "12,000 (30%)" in rows[1] and "900 MB (31%)" in rows[1])
check("dropped not listed as a reason, reasons by count", rows[1].endswith("sample 7,000, snow 5,000 |") and "dropped" not in rows[1])
check("GB above 1,000 MB", "2.90 GB" in rows[1])
check("latest full day is the last complete day with >= 80 runs", "- Latest full day 2026-12-29 (96 runs): 900 MB of 2.90 GB camera images kept, 12,000 of 40,000 frames." in txt)
check("mode now in the heading", "mode now: on)" in L[1])
check("no day with 80 runs: latest past day, not called full", "- Latest day 2026-12-28 (26 runs):" in "\n".join(ai.sample_lines({k: LOG[k] for k in ("2026-12-28", "2026-12-30")}, NOW, "on")))
check("bad entry does not crash", len(ai.sample_lines({"2026-12-29": None}, NOW, "shadow")) > 0)
agg = {"date": "2026-12-29", "runs": 96, "cams": 400, "frames": 40000, "img_bytes": 2.9e9, "json_files": 1000,
       "json_bytes": 7e7, "feeds": {"manifest.json": 2e7}, "dup": 3000, "dup_bytes": 3e8,
       "light": {"day": 1, "twilight": 1, "night": 1, "": 0}, "keep_hourly": 9000, "keep_change": 100,
       "keep_bytes": 6e8, "status_changes": 3}
real = ai.REPORT
ai.REPORT = os.path.join(os.environ.get("TMPDIR", "/tmp"), "archive-measure-test.md")
try:
    out = ai.report([agg], NOW, LOG, "shadow")
    check("report carries the section at the end", out[-1].startswith("- Latest full day 2026-12-29") and "## Latest complete day: 2026-12-29" in out)
    check("report without a log is unchanged", not any("Sampling" in x for x in ai.report([agg], NOW)))
    check("malformed tally: report still written", any("Latest complete day" in x for x in ai.report([agg], NOW, {"2026-12-29": {"frames": "x", "why": []}}, "on")))
finally:
    ai.REPORT = real
print(f"{len(BAD)} failed" if BAD else "all right")
sys.exit(1 if BAD else 0)
