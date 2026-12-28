#!/usr/bin/env python3
"""A Midwest hub's focus line names each route once (no network): Iowa DOT's copy names WisDOT's concurrent interstates
'I-39, I-90' and 'I-90, I-94', and the live Wisconsin hub read 'partially covered on 328 segments (I-39, I-90, I-41, I-43,
I-90, I-94, I-94 and 83 more routes)' on 2026-12-28. Run it after touching route_parts() or midwest_hub_html()'s focus line."""
import os
import re
import sys
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
import build_site as b  # noqa: E402
import midwest as m  # noqa: E402

bad = 0


def check(got, want, what):
    global bad
    if got != want:
        bad += 1
        print(f"WRONG {what}: got {got!r}, want {want!r}")


for name, want in [("I-39, I-90", ["I-39", "I-90"]), ("I-90, I-94", ["I-90", "I-94"]), ("US-10, WI-441", ["US-10", "WI-441"]),
                   ("I-794, WI-794", ["I-794", "WI-794"]), ("US-12, US-14, US-18, US-151", ["US-12", "US-14", "US-18", "US-151"]),
                   ("US-51-BR, US-51", ["US-51-BR", "US-51"]), ("I-39, I-90, I-94", ["I-39", "I-90", "I-94"]), ("US-14L, US-14A", ["US-14L", "US-14A"]), ("I-94", ["I-94"]),
                   ("I-70/US 40", ["I-70/US 40"]), ("NE 23A Spur", ["NE 23A Spur"]), ("Express lanes, I-70", ["Express lanes, I-70"]),
                   ("Road we could not name", ["Road we could not name"]), ("", [""]), (None, [None])]:
    check(b.route_parts(name), want, f"route_parts({name!r})")

now = datetime(2026, 12, 28, 8, 15, tzinfo=timezone.utc)
read = now.replace(minute=10).isoformat()


def row(route, seg, head="Partially Covered"):
    return {"st": "WI", "route": route, "seg": seg, "head": head, "desc": head, "upd": read, "read": read, "rank": 1}


rows = [row("I-39, I-90", "I-39/90, STH 11 to Illinois border (Driving)"), row("I-41", "Breezewood Ln. to STH 114 (Driving)"),
        row("I-43", "27th St. to National Ave. (Driving)"), row("I-90, I-94", "I-90/94, 24th Ave. to Sauk Co. line (Driving)"),
        row("I-94", "CTH BB to Dunn Co. line (Driving)"), row("I-94, I-894", "I-94/894, 25th St. to Lincoln Memorial Dr. (Driving)"),
        row("US-8", "Barron Co. line to STH 27"), row("US-10", "Durand to Pierce Co. line")]
d = {"rows": rows, "per_state": {"WI": {"total": 20, "current": 20, "read": read}}, "calm": []}
html, label, lv = b.midwest_hub_html(m.statewide(d, "WI", now), "WI", now)
focus = re.search(r'<p class="verdict__official">(.*?)</p>', html).group(1)
names = re.findall(r'<span class="route-name">([^<]*)</span>', focus)
check(names, ["I-39", "I-90", "I-41", "I-43", "I-94"], "focus line: each route once, concurrencies split")
check(len(names), len(set(names)), "focus line: no route twice")
check("and 3 more routes" in focus, True, f"focus line counts distinct routes left (I-894, US-8, US-10): {focus[-80:]!r}")
check("I-39, I-90: I-39/90, STH 11" in re.sub(r"<[^>]+>", "", html), True, "the row keeps WisDOT's own route name")

print("route_parts:", "all right" if not bad else f"{bad} wrong")
sys.exit(1 if bad else 0)
