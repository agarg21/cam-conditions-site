#!/usr/bin/env python3
"""The Missouri hub (OWNER D54, build 1; no network): MoDOT's words in the tally chips are escaped, an empty word is never a bare
number, 'clear on every section we could name' leaves out an interstate with a closure row, and a closure list that did not load
(None, error) says so, never 'no closures'. Run after touching midwest_hub_html() or mo_closures_html()."""
import os
import sys
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
import build_site as b  # noqa: E402
import midwest as m  # noqa: E402

bad = 0


def check(cond, what):
    global bad
    if not cond:
        bad += 1
        print("WRONG", what)


now = datetime(2026, 12, 26, 8, 30, tzinfo=timezone.utc)
read = now.replace(minute=25).isoformat()
d = {"rows": [{"st": "MO", "route": "US 69", "seg": "Daviess County", "head": "<b>X</b>", "desc": "", "upd": None, "read": read,
               "code": "PARTLY COVERED"},
              {"st": "MO", "route": "US 36", "seg": "Daviess County", "head": "", "desc": "", "upd": None, "read": read, "code": ""}],
     "per_state": {"MO": {"total": 4, "current": 4, "read": read}},
     "calm": [{"st": "MO", "route": "I-70", "read": read, "n": 1, "upd": None},
              {"st": "MO", "route": "I-44", "read": read, "n": 1, "upd": None}]}
sw = m.statewide(d, "MO", now)
clo = {"closures": [{"road": "Express lanes, I-70", "state_road": True, "county": "City of St. Louis", "kind": "traffic",
                     "type": "utility damage", "ways": ["eastbound"], "text": "Closed.", "since": None}]}
html, label, lv = b.midwest_hub_html(sw, "MO", now, "", clo, None)
check("<b>X</b>" not in html and "&lt;b&gt;X&lt;/b&gt;" in html, "MoDOT word escaped in the chips and rows")
check('status-mark">1 </span>' not in html, "an empty MoDOT word is never a bare number")
check("I-44" in html.split("we could name on")[1][:200] and "I-70" not in html.split("we could name on")[1][:200],
      "an interstate with a closure row is not said clear")
for c, want in [(None, "did not load"), ({"error": "x"}, "did not load"), ({"closures": []}, "lists no road closed")]:
    h = b.mo_closures_html(c, m.STATES["MO"], now, m.MO_TZ)
    check(want in h, f"closures {c!r}: {want}")
print("mo_hub:", "all right" if not bad else f"{bad} wrong")
sys.exit(1 if bad else 0)
