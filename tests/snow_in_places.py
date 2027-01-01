#!/usr/bin/env python3
"""A report with snow or ice on part of the road heads its page and board row "Snow or ice in places", never "Snow or ice on the
road" (Lost Trail 2026-12-30: Idaho 511 "Icy Patches" under a headline that read as the whole road, answer "In places" below it).
The history rows keep comparing alike, so the new words alone never read as a change (no network).
Run after touching in_places(), newer_up(), stale_worse(), own_label(), status_label(), hist_key() or snow_spread()."""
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

# Harsh words keep the full headline
st = {"road": "Icy patches; travel not advised", "restrictions": []}
check(not b.in_places(st, "snowice", {"Snow on the road?": "In places"}), "harsh words got 'in places'")

# An old report keeps "in places" unless a newer report on the road up has snow or ice on all of the road, or a closure
# (stale_worse() swaps only for a worse colour). Lost Trail 2027-01-01 09:10Z: Idaho 511 "Icy Patches" 13 h old, MDT "Icy Patches"
# on the road up (MDT gives no report time): the box read "Snow or ice on the road" over its own answer "In places".
IP = {"Snow on the road?": "In places"}
up = datetime(2027, 1, 1, 9, 0, tzinfo=timezone.utc)
st = {"road": "Icy Patches", "restrictions": [], "stale_h": 13.3, "updated": up - timedelta(hours=13.3)}
mdt = {"where": "Lost Trail Pass to Sula", "dot": "MDT", "own": False, "words": ["Icy Patches"], "lv": "snowice", "word": "Icy Patches", "surface": "Icy Patches"}
check(b.in_places(st, "snowice", IP), "an old report with nothing newer lost 'in places'")
check(b.in_places(st, "snowice", IP, [mdt]), "Lost Trail: old 'Icy Patches' + MDT 'Icy Patches' on the road up lost 'in places'")
check(b.in_places(st, "snowice", IP, [dict(mdt, words=["Packed Snow Patches", "Icy Patches"], word="Packed Snow Patches", surface="Packed Snow Patches")]),
      "road up with patches only lost 'in places'")
check(b.in_places(st, "snowice", IP, [dict(mdt, words=["Wet"], lv="caution", word="Wet", surface="Wet")]), "a wet road up lost 'in places'")
whole = dict(mdt, words=["Icy Patches", "Snow Covered"], word="Snow Covered", surface="Snow Covered")
check(not b.in_places(st, "snowice", IP, [whole]), "an old 'Icy Patches' headed a newer 'Snow Covered' on the road up milder")
check(not b.in_places(st, "snowice", IP, [dict(mdt, words=["Icy Patches", "Snow Covered"])]), "a whole-road word among the words was missed")
check(not b.in_places(st, "snowice", IP, [dict(mdt, lv="closed", word="Closed", words=["Closed"], surface="")]), "a newer closure on the road up")
check(not b.in_places(st, "snowice", IP, [dict(mdt, lv="snowice", word="Drifting", words=["Drifting"], surface="")]), "snow-level words we can't read count as the whole road")
# ... but a road-up report that is older than the pass's own, old itself, a crash, or from a feed that did not load is no newer report
idr = {"where": "Salmon", "dot": "Idaho 511", "own": True, "words": ["Snow Covered"], "lv": "snowice", "word": "Snow Covered", "surface": "Snow Covered"}
check(b.in_places(st, "snowice", IP, [dict(idr, updated=st["updated"] - timedelta(hours=1))]), "an older road-up report took 'in places' away")
check(b.in_places(st, "snowice", IP, [dict(whole, hot=True)]), "a crash row took 'in places' away")
check(b.in_places(st, "snowice", IP, [{"where": "", "dot": "MDT", "own": False, "lost": True, "words": [], "also": "", "lv": "unknown", "word": ""}]),
      "a lost road-up feed took 'in places' away")
check(b.in_places(st, "snowice", IP, [{"dot": "Idaho 511", "own": False, "lv": "unknown", "word": "", "surface": "", "line": "No closure listed"}]),
      "an event-list line took 'in places' away")
# ... an old road-up report newer than the pass's own, or a late feed's last answer, still keeps the fuller headline (reviewer 2027-01-01)
check(not b.in_places(st, "snowice", IP, [dict(idr, updated=st["updated"] + timedelta(hours=6), old_h=7.3)]),
      "an old road-up 'Snow Covered' newer than the pass's own report was skipped")
check(not b.in_places(st, "snowice", IP, [dict(whole, late_t=up)]), "a late MDT feed's last 'Snow Covered' was skipped")
# ... harsh words or snow in Idaho 511's special conditions on the road up say more than patches
severe = dict(mdt, words=["Severe Driving Conditions", "Icy Patches"], word="Severe Driving Conditions", surface="Severe Driving Conditions")
check(not b.in_places(st, "snowice", IP, [severe]), "MDT 'Severe Driving Conditions' beside 'Icy Patches' read as patches")
check(not b.in_places(st, "snowice", IP, [dict(idr, updated=up, words=["Icy Patches"], word="Icy Patches", surface="Icy Patches", special="Drifting Snow")]),
      "Idaho 511 'Drifting Snow' on the road up read as patches")
check(not b.in_places(st, "snowice", IP, [dict(idr, updated=up, words=["Icy Patches"], word="Icy Patches", surface="Icy Patches", special="Travel Not Advised")]),
      "Idaho 511 'Travel Not Advised' on the road up read as patches")
check(b.in_places(st, "snowice", IP, [dict(idr, updated=up, words=["Icy Patches"], word="Icy Patches", surface="Icy Patches", special="Animals on Roadway, Rock Fall")]),
      "Lost Trail's own kind of special conditions took 'in places' away")
check(not b.in_places(st, "snowice", IP, [{"where": "x", "dot": "ODOT", "own": False, "words": ["Icy patches"], "lv": "snowice", "word": "Icy patches",
                                            "surface": "Icy patches", "also": "Travel not advised"}]), "ODOT notes 'Travel not advised' on the road up missed")
# ... a fresh report keeps "in places" whatever the road up says (stale_worse() and the road-up lines speak for it there)
fresh = {"road": "Icy Patches", "restrictions": [], "updated": up}
check(b.in_places(fresh, "snowice", IP, [whole]), "a fresh report lost 'in places' to the road up")
check(not b.in_places(st, "snowice", IP, [dict(idr, updated=up)]), "a newer Idaho 511 'Snow Covered' on the road up was missed")
# stale_worse() reads the same newer reports as before
check(b.stale_worse(dict(st, road="Wet"), "caution", [whole]) == ("snowice", "Snow Covered on the road up"), "stale_worse changed")
check(b.stale_worse(dict(st, road="Wet"), "caution", [dict(idr, updated=st["updated"] - timedelta(hours=1))]) is None, "stale_worse took an older report")
check(b.stale_worse(st, "snowice", [whole]) is None, "stale_worse swapped for the same colour")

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
