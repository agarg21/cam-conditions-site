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

# Q5 Missouri P3 (2026-12-27): MoDOT's 'mostly clear' (a small ribbon of snow) is amber, never the red snow/ice box
def mo_rows(*codes):
    rows = [{"st": "MO", "route": f"US {60 + i}", "seg": "Daviess County", "head": c.capitalize(), "desc": "", "upd": None,
             "read": read, "code": c} for i, c in enumerate(codes)]
    return m.statewide({"rows": rows, "per_state": {"MO": {"total": len(codes) + 2, "current": len(codes) + 2, "read": read}},
                        "calm": [{"st": "MO", "route": "I-70", "read": read, "n": 2, "upd": None}]}, "MO", now)


none_clo = {"closures": []}
html, label, lv = b.midwest_hub_html(mo_rows("MOSTLY CLEAR", "MOSTLY CLEAR"), "MO", now, "", none_clo, None)
check(lv == "caution" and 'class="verdict is-caution"' in html, f"mostly clear alone: amber verdict ({lv})")
check(label == "Mostly clear, a small ribbon of snow on some roads", f"mostly clear alone: MoDOT's own definition ({label})")
check("is-snowice" not in html, "mostly clear alone: nothing red (rows, chips)")
check("mostly clear on 2 road sections" in html, "mostly clear alone: the focus line counts them")
html, label, lv = b.midwest_hub_html(mo_rows("MOSTLY CLEAR", "PARTLY COVERED", "MOSTLY CLEAR"), "MO", now, "", none_clo, None)
check(lv == "snowice" and label == "Snow or ice on parts of some roads", f"partly covered leads ({lv}, {label})")
check("partly covered on 1 road section" in html and "mostly clear on 2 road sections" in html,
      "partly covered and mostly clear counted apart in the focus line")
check(html.index(">Partly covered<") < html.index(">Mostly clear<"), "partly covered row before mostly clear")
segs = html.split('<ul class="segments">')[1]
check('<li class="is-snowice"><span class="status-mark">Partly covered' in segs
      and '<li class="is-caution"><span class="status-mark">Mostly clear' in segs, "row colours: partly covered red, mostly clear amber")
tally = html.split('<ul class="tally">')[1].split("</ul>")[0]
check('<li class="is-caution"><span class="status-mark">2 mostly clear' in tally
      and '<li class="is-snowice"><span class="status-mark">1 partly covered' in tally, f"chips: {tally}")
check(m.level("Mostly clear") == "mostly" and m.level("Partly covered") == "light", "MoDOT codes")
for st, w in [("KS", "Icy Spots"), ("IL", "Partly Covered with ice or snow"), ("WI", "Partly covered")]:
    check(m.level(w) == "light" and m.LEVEL_OF["light"] == "snowice", f"other states unchanged: {st} {w!r} still red")

# Kansas (live 2026-12-27 22:1xZ): Iowa DOT's whole copy of KDOT last read 12-23 19:31Z, 3 I-70 'Road Closed' rows. The hub said
# 'Closed roads reported' and 'KDOT's own words for 1 of the 1,029'. Stalled: no closure, no row, one line that says why.
ks_read = datetime(2026, 12, 23, 19, 31, tzinfo=timezone.utc).isoformat()
ks = {"rows": [{"st": "KS", "route": "I-70", "seg": "I-70, between A and B", "head": "Road Closed", "desc": "Road Closed",
                "upd": ks_read, "read": ks_read, "rank": 1}],
      "per_state": {"KS": {"total": 1029, "current": 3, "read": ks_read}}, "calm": []}
ksw = m.statewide(ks, "KS", datetime(2026, 12, 27, 22, 15, tzinfo=timezone.utc))
html, label, lv = b.midwest_hub_html(ksw, "KS", datetime(2026, 12, 27, 22, 15, tzinfo=timezone.utc))
check(lv == "unknown" and "Closed" not in label and "Road Closed" not in html, f"stalled Kansas copy: no closure ({label!r})")
check("Iowa DOT’s copy of KDOT’s report has not been updated since" in html and "Dec 23" in html, "stalled copy says since when")
check("own words for 0" not in html and "The other" not in html and "None of the 1,029 highway segments" in html,
      "stalled copy: no 'own words for 0', no 'The other'")
check("Worst roads first" not in html, "stalled copy: no worst-roads list")
fresh = m.statewide(ks, "KS", datetime(2026, 12, 23, 19, 40, tzinfo=timezone.utc))
html, label, lv = b.midwest_hub_html(fresh, "KS", datetime(2026, 12, 23, 19, 40, tzinfo=timezone.utc))
check(lv == "closed" and label == "Closed roads reported", "the same copy 9 min after its read: closed as before")

print("mo_hub:", "all right" if not bad else f"{bad} wrong")
sys.exit(1 if bad else 0)
