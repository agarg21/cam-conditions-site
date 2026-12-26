#!/usr/bin/env python3
"""Hidden Colorado pass pages (OWNER D50/D54 step 2; no network): built only into _hidden/ (never _site, which the deploy
uploads), noindex, CDOT's report and cameras named as not ours yet with a COtrip link, NWS failure said (never a made-up
forecast), the elevation's source shown, a tunnel never called a summit, and STATE_NAMES / STATE_ORDER (hub lists) left
without Colorado. Run after touching hidden_pages() or the Colorado entries in config/passes.json."""
import os
import sys
import tempfile
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
import build_site as b  # noqa: E402

bad = 0


def check(cond, what):
    global bad
    if not cond:
        bad += 1
        print("WRONG", what)


asked = []
b.weather.refresh = lambda pts, *a, **k: asked.append(pts)
b.weather.bundle = lambda lat, lon, now=None: {"periods": [], "grid": None, "alerts": None, "old": {}, "elev_ft": None}
now = datetime(2026, 12, 26, 12, 30, tzinfo=timezone.utc)
real_hidden = b.HIDDEN
b.HIDDEN = tempfile.mkdtemp()  # never overwrite the local build
out = b.hidden_pages(now=now, refresh=False)
paths = [p for p, _ in out]
check(len(out) == 6, f"six Colorado pages, got {paths}")
check(not asked, "refresh=False asks NWS nothing")
check(os.path.commonpath([real_hidden, b.SITE]) != b.SITE, "hidden folder is outside _site")
check("CO" not in b.STATE_NAMES and "CO" not in b.STATE_ORDER, "Colorado stays out of STATE_NAMES and hub lists")
for path, page in out:
    check('<meta name="robots" content="noindex">' in page, f"{path} noindex")
    check("We don’t have CDOT’s road report or cameras" in page and 'href="https://www.cotrip.org/"' in page, f"{path} says CDOT's report is not ours, links COtrip")
    check(page.count("did not load at our last check") == 1, f"{path} says once that the NWS forecast did not load")
    check("Clear road" not in page and "No current report" not in page, f"{path} claims no road state")
    check("/cams/" not in page and "<img" not in page, f"{path} shows no camera image")
    check("Colorado chain and traction tire rules" in page, f"{path} has CDOT's rules")
    check(os.path.exists(os.path.join(b.HIDDEN, path.strip("/"), "index.html")), f"{path} written into _hidden")
    check(not os.path.exists(os.path.join(b.SITE, path.strip("/"))), f"{path} not in _site")
    check("Fill up" not in page and "during storms" not in page.split("Before you go")[1], f"{path}: no unsourced or I-70-contradicting checklist line")
ej = dict(out)["/passes/i-70-eisenhower/"]
check("Summit elevation" not in ej and "<dt>Elevation</dt><dd>11,112 ft" in ej, "the tunnel is never a summit")
check("average elevation where it crosses the Continental Divide" in ej, "elevation shows its source")
vail = dict(out)["/passes/vail-pass/"]
check("CDOT’s posted figure may differ" in vail and "few feet" not in vail, "a sampled elevation says it may differ, without a made-up size")
src = open(os.path.join(HERE, "..", "scripts", "build_site.py")).read()
check('if os.environ.get("CN_HIDDEN") == "1":' in src, "build() makes hidden pages only on CN_HIDDEN=1")
print("co_hidden:", "all right" if not bad else f"{bad} wrong")
sys.exit(1 if bad else 0)
