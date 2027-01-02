#!/usr/bin/env python3
"""Q50: ops/dashboard/sources.csv rows from a GA snapshot's 'sources' (no network).
Run after touching source_rows() in scripts/dashboard.py or sourceRows() in tools/ga-snapshot.mjs."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import dashboard  # noqa: E402

ok = fail = 0


def check(name, got, want):
    global ok, fail
    if got == want:
        ok += 1
    else:
        fail += 1
        print(f"FAIL {name}: got {got!r}, want {want!r}")


snap = {"windows": {
    "yesterday": {"start": "2027-01-02", "end": "2027-01-02", "sources": [
        {"source": "google", "kind": "search", "sessions": 30, "engagedSessions": 20},
        {"source": "chatgpt.com", "kind": "assistant", "sessions": 12, "engagedSessions": 9},
        {"source": "direct", "kind": "direct", "sessions": 40, "engagedSessions": 10}]},
    "to_date": {"start": "2026-12-22", "end": "2027-01-03", "sources": [
        {"source": "direct", "kind": "direct", "sessions": 400, "engagedSessions": 100},
        {"source": "google", "kind": "search", "sessions": 300, "engagedSessions": 200},
        {"source": "bing", "kind": "search", "sessions": 90, "engagedSessions": 70},
        {"source": "chatgpt.com", "kind": "assistant", "sessions": 350, "engagedSessions": 250},
        {"source": "other", "kind": "other", "sessions": 5, "engagedSessions": 3}]}}}
rows = dashboard.source_rows(snap)
check("order: search, assistant, direct, other; most sessions first", [r["source"] for r in rows],
      ["google", "bing", "chatgpt.com", "direct", "other"])
bing = next(r for r in rows if r["source"] == "bing")
check("a source with no visit yesterday is 0, not blank", (bing["sessions_yday"], bing["real_yday"]), (0, 0))
g = next(r for r in rows if r["source"] == "google")
check("google both windows", (g["sessions_yday"], g["real_yday"], g["sessions_to_date"], g["real_to_date"], g["from_date"]),
      (30, 20, 300, 200, "2026-12-22"))
check("every column named", all(set(dashboard.SOURCE_COLS) <= set(r) for r in rows), True)
check("snapshot from before Q50: no rows", dashboard.source_rows({"windows": {"yesterday": {"channels": []}, "to_date": {}}}), [])
check("no snapshot: no rows", dashboard.source_rows({}), [])
skipped = {"windows": {"yesterday": {"start": "2027-01-02", "sources": [
    {"source": "google", "kind": "search", "sessions": 3, "engagedSessions": 2}]},
    "to_date": {"start": "2026-12-22", "sources_skipped": "GA refused the query (400)"}}}
r = dashboard.source_rows(skipped)
check("a window GA refused stays blank, never 0 (reviewer P2)", (r[0]["sessions_yday"], r[0]["sessions_to_date"], r[0]["real_to_date"]),
      (3, "", ""))
empty = {"windows": {"yesterday": {"start": "2027-01-02", "sources": []},
    "to_date": {"start": "2026-12-22", "sources": [{"source": "google", "kind": "search", "sessions": 3, "engagedSessions": 2}]}}}
check("a measured window with no sessions is 0", dashboard.source_rows(empty)[0]["sessions_yday"], 0)
print(f"dashboard_sources: {ok} ok, {fail} failed")
sys.exit(1 if fail else 0)
