#!/usr/bin/env python3
"""A pass whose searchers ask 'is it open?' (config "ask": "open", D54 low-CTR: Bozeman Pass 'closed / open' queries, 169 impr
at pos 9.2, 0 clicks, GSC 12-26): its title asks it and its status line answers it from the same 'open?' row as the page's
answers further down. A closed headline already says so; a report that did not load is 'Unknown', never 'open'; never on a pass
whose agency report we don't carry (no network). Run after touching ask_open(), open_line() or status_line()."""
import os
import sys
from zoneinfo import ZoneInfo

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import build_site as b  # noqa: E402

TZ = ZoneInfo("America/Denver")
NAME = "Bozeman Pass"
fails = 0


def check(what, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "FAIL") + f" {what}: {got!r}" + ("" if ok else f" (want {want!r})"))


def st(road):
    return {"road": road, "weather": "", "temp": "", "restrictions": [], "where": "over Bozeman Pass", "updated": None}


clear = st("Dry")
check("clear report: no closure", b.open_line(clear, b.classify(clear), "MT", NAME), "Is Bozeman Pass open? No closure reported.")
shut = st("Road Closed")
check("closed report: the label says it", b.open_line(shut, "closed", "MT", NAME), "")
check("no report: unknown with why", b.open_line(None, "unknown", "MT", NAME), "Is Bozeman Pass open? Unknown: No current official report.")
check("report not loaded: unknown with why", b.open_line(b.NotLoaded() if callable(b.NotLoaded) else None, "unknown", "MT", NAME), "Is Bozeman Pass open? Unknown: MDT\u2019s report did not load.")
check("a caveat stays (Utah, no event list)", b.open_line(st("Dry"), "clear", "UT", NAME).startswith("Is Bozeman Pass open? No closure in its report: "), True)
check("not asked: nothing", b.open_line(clear, "clear", "MT", ""), "")

line = b.status_line(clear, b.classify(clear), "MT", TZ, "Not reported", ask=NAME)
check("status line carries it", "Is Bozeman Pass open? No closure reported." in line, True)
check("status line stays out of snippets", "data-nosnippet" in line, True)
check("status line without ask unchanged", "open?" in b.status_line(clear, b.classify(clear), "MT", TZ, "Not reported"), False)

base = {"slug": "x", "webcam": {"lead": 0}, "state": "MT", "ask": "open"}
check("ask_open: MT webcam page", bool(b.ask_open(base)), True)
check("ask_open: not where we carry no report (WY)", bool(b.ask_open(dict(base, state="WY"))), False)
check("ask_open: not on the old template", bool(b.ask_open(dict(base, webcam=None))), False)
check("ask_open: only when asked", bool(b.ask_open(dict(base, ask=None))), False)

ready = b.json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "config", "passes.json")))["ready"]
check("passes.json: asks are 'open' only", all(p["ask"] == "open" for p in ready if "ask" in p), True)
check("passes.json: Bozeman asks", [p["slug"] for p in ready if p.get("ask")], ["bozeman-pass"])

print("all right" if not fails else f"{fails} wrong")
sys.exit(1 if fails else 0)
