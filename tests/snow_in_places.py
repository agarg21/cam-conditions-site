#!/usr/bin/env python3
"""A report with snow or ice on part of the road heads its page and board row "Snow or ice in places", never "Snow or ice on the
road" (Lost Trail 2026-12-30: Idaho 511 "Icy Patches" under a headline that read as the whole road, answer "In places" below it).
The history rows keep comparing alike, so the new words alone never read as a change (no network).
Run after touching in_places(), own_label(), status_label(), hist_key() or snow_spread()."""
import os
import sys
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import build_site as b  # noqa: E402

bad = 0


def check(ok, msg):
    global bad
    if not ok:
        bad += 1
        print("WRONG", msg)


CASES = [  # state, surface, restrictions, in places?  Real wording first (2026-12-30), then made up.
    ("ID", "Icy Patches", [], True),                                        # Lost Trail
    ("ID", "Slush", [], False),                                             # Malad: the whole road
    ("ID", "Snow Covered", [], False),                                      # Monida
    ("ID", "Packed Snow Patches", [("Special conditions", "Drifting Snow")], False),  # drifting snow is no patch
    ("ID", "Wet", [("Special conditions", "Drifting Snow")], False),
    ("OR", "Spots of ice", [], True),
    ("OR", "Snow and ice in places", [("Chains", "Chains required, except four-wheel drive vehicles with traction tires")], True),
    ("WA", "Snow covered, compact snow and ice in places", [], False),     # snow_spread(): the whole road
    ("ID", "Wet", [], False),                                               # caution, not snow
    ("ID", "Dry", [("Special conditions", "Blowing Snow")], False),
]
for state, road, restr, want in CASES:
    st = {"road": road, "restrictions": restr}
    lv = b.classify(st)
    ans = {q: a for q, a, _ in b.answers(st, lv, state)[0]}
    got = b.in_places(st, lv, ans)
    check(got == want, f"{state} {road!r} {restr}: in_places {got}, not {want} (level {lv}, answer {ans.get('Snow on the road?')})")
    if got:
        st["in_places"] = True
    label = b.status_label(st, lv, state)
    want_label = b.SNOW_IN_PLACES if want else b.LEVELS[lv][1]
    check(label == want_label, f"{road!r}: label {label!r}, not {want_label!r}")

# Harsh words, or an old report (stale_worse() swaps only for a worse colour), keep the full headline
st = {"road": "Icy patches; travel not advised", "restrictions": []}
check(not b.in_places(st, "snowice", {"Snow on the road?": "In places"}), "harsh words got 'in places'")
st = {"road": "Icy Patches", "restrictions": [], "stale_h": 14.0}
check(not b.in_places(st, "snowice", {"Snow on the road?": "In places"}), "an old report got 'in places'")

# A label of its own wins (a closure, a chain rule, words we don't know): never replaced by "in places"
st = {"road": "Icy Patches", "restrictions": [], "label": "Closed eastbound"}
check(not b.in_places(st, "snowice", {"Snow on the road?": "In places"}), "a label of its own was replaced")
check(b.status_label(dict(st, in_places=True), "closed", "ID") == "Closed eastbound", "label lost to in_places")
check(b.own_label({"in_places": True}, "caution") == b.LEVELS["caution"][1], "in_places outside snowice")
check(b.own_label(None, "snowice") == b.LEVELS["snowice"][1], "no report")

# History: the first build with the new words is no change; a real change names the new headline
t0 = datetime(2026, 12, 30, 20, 0, tzinfo=timezone.utc)


def row(i, lv, lb, sn):
    return {"_t": t0 + timedelta(minutes=15 * i), "lv": lv, "lb": lb, "op": "No closure reported", "ch": "Not reported",
            "cx": "Not reported", "sn": sn, "wa": "", "road": "Icy Patches"}


old = b.LEVELS["snowice"][1]
rows = [row(0, "snowice", old, "In places"), row(1, "snowice", old, "In places"), row(2, "snowice", b.SNOW_IN_PLACES, "In places")]
check(b.last_change(rows) is None, f"the new words alone read as a change: {b.last_change(rows)}")
rows = [row(0, "snowice", old, "Yes"), row(1, "snowice", b.SNOW_IN_PLACES, "In places")]
ch = b.last_change(rows)
check(ch and ch[2:4] == (old, b.SNOW_IN_PLACES), f"whole road -> in places: {ch}")
rows = [row(0, "caution", "Wet road, take care", "None reported"), row(1, "snowice", b.SNOW_IN_PLACES, "In places")]
ch = b.last_change(rows)
check(ch and ch[2:4] == ("Wet road, take care", b.SNOW_IN_PLACES), f"wet -> in places: {ch}")
tag = b.changed_tag(ch, t0 + timedelta(hours=1), timezone.utc) if ch else ""
check("\u201cSnow or ice in places\u201d" in tag, f"board change note: {tag}")

# Not a headline change when only the chain rule changed beside the new words: the chain change is named
rows = [row(0, "snowice", old, "In places"), dict(row(1, "snowice", b.SNOW_IN_PLACES, "In places"), ch="Required", cx="Required")]
ch = b.last_change(rows)
check(ch and ch[1] == "Chains", f"chain change hidden by the new words: {ch}")

# The pass page's own 24-hour list names the newest row's words, same as the box
rows = [row(i, "snowice", old if i < 2 else b.SNOW_IN_PLACES, "In places") for i in range(4)]
h = b.history_html(rows, timezone.utc, "Idaho 511")
check("Idaho 511: Snow or ice in places" in h and "Idaho 511: Snow or ice on the road<" not in h, f"history list: {h[:300]}")
check(h.count("history__when") == 1, "the new words started a new span in the 24-hour list")

print(f"{'all' if not bad else bad} {'right' if not bad else 'wrong'}")
sys.exit(bool(bad))
