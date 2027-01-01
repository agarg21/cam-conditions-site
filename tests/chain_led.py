#!/usr/bin/env python3
"""A snow-coloured pass report whose colour comes only from its chain rule is headed by the rule, never 'Snow or ice on the road'
over a surface the report calls bare or wet or does not give (chain_led()). Willamette Pass 2027-01-01 11:03 PST: ODOT's surface
'No Report' with 'Chains Required. Traction tires allowed ...' headed 'Snow or ice on the road' while 'Snow on the road?' below
said 'Not reported'. The history treats the new headline as the same report (chain_led_row() in hist_key()), the board row does
not say the rule twice (chain_tag()), and 'Snow on the road? Not reported' names snow on the road up (next_answers()). No network.
Run after touching chain_led(), chain_led_row(), hist_key(), chain_tag() or next_answers()."""
import os
import sys
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import build_site as b  # noqa: E402

ODOT_REQ = "Chains Required. Traction tires allowed in place of chains on vehicles under 10,000 GVW and not towing. Vehicles towing must use chains"
bad = 0


def check(name, got, want):
    global bad
    if got != want:
        bad += 1
        print(f"WRONG {name}: {got!r}, not {want!r}")


def led(road, chains, state="OR", label=None):
    st = {"road": road, "restrictions": [("Chains and tires", chains)] if chains else []}
    if label:
        st["label"] = label
    level = b.classify(st)
    ans = {q: a for q, a, _ in b.answers(st, level, state)[0]}
    return level, ans, b.chain_led(st, level, ans, state)


# surface, chain wording, state, label already set -> level, snow answer, headline from the rule (None = the level's own)
CASES = [
    ("No Report", ODOT_REQ, "OR", None, "snowice", "Not reported", "Chains or traction tires required"),  # Willamette, live 2027-01-01
    ("", ODOT_REQ, "OR", None, "snowice", "Not reported", "Chains or traction tires required"),
    ("Bare and wet", "Chains required", "WA", None, "snowice", "None reported", "Chains required"),  # the rule before today
    ("Packed Snow", ODOT_REQ, "OR", None, "snowice", "Yes", None),  # the report names snow: its own headline
    ("Spots of Ice", ODOT_REQ, "OR", None, "snowice", "In places", None),
    ("No Report", "Carry Chains or Traction Tires", "OR", None, "caution", "Not reported", None),  # advice is not snow-coloured
    ("No Report", ODOT_REQ, "OR", "Hazardous", "snowice", "Not reported", None),  # a label of its own stays
]
for road, chains, state, label, lv, snow, want in CASES:
    level, ans, got = led(road, chains, state, label)
    check(f"level {road!r} {chains[:20]!r}", level, lv)
    check(f"snow answer {road!r}", ans.get("Snow on the road?"), snow)
    check(f"headline {road!r} {chains[:20]!r} {state}", got, want)
check("Caltrans keeps its labels", b.chain_led({"road": "R-2", "restrictions": []}, "snowice",
                                                {"Snow on the road?": "Not reported", "Chains?": "Required"}, "CA"), None)

# history: the release that gives the new headline is no change; a real change of the report still is, named by its headlines
t0 = datetime(2027, 1, 1, 19, 3, tzinfo=timezone.utc)
cx = "Chains or traction tires required"
base = {"p": "willamette-pass", "lv": "snowice", "op": "No closure reported", "ch": cx, "cx": cx, "wa": "", "road": "No Report"}
old = dict(base, lb=b.LEVELS["snowice"][1], sn="Not reported", _t=t0)
new = dict(base, lb=cx, sn="Not reported", _t=t0 + timedelta(minutes=15))
check("release is no change", b.differs(old, new), False)
check("release: no 'Changed' note", b.last_change([old, new]), None)
snowy = dict(base, lb=b.LEVELS["snowice"][1], sn="Yes", road="Packed Snow", _t=t0 - timedelta(minutes=15))
got = b.last_change([snowy, new])
check("real change: time and headlines", got and (got[0], got[2], got[3]), (new["_t"], b.LEVELS["snowice"][1], cx))
back = dict(base, lb=b.LEVELS["snowice"][1], sn="Yes", road="Packed Snow", _t=t0 + timedelta(minutes=30))
got = b.last_change([old, new, back])
check("snow back: headlines", got and (got[0], got[2], got[3]), (back["_t"], cx, b.LEVELS["snowice"][1]))
check("a Caltrans label is not read as one", b.chain_led_row(dict(base, lb="Chain controls R-2", cx="Required")), False)

# the pass page's 24-hour list shows the rule as the headline, as the page's top does (reviewer P1: it showed the filed key)
wa = {"p": "x", "lv": "snowice", "op": "No closure reported", "ch": "Required", "cx": "Required", "wa": "", "road": "Bare and wet"}
wrows = [dict(wa, lb="Chains required", sn="None reported", _t=t0 + timedelta(minutes=15 * i)) for i in range(4)]
h = b.history_html(wrows, timezone.utc, "WSDOT")
check("history list: the rule", "WSDOT: Chains required" in h and "WSDOT: Snow or ice on the road" not in h, True)
h = b.history_html([old, new], timezone.utc, "ODOT TripCheck")
check("history list across the release: newest headline, one span", (h.count("ODOT TripCheck: "), "ODOT TripCheck: " + cx in h), (1, True))
# UDOT one way: the headline and the stored key agree
check("one way headline", b.chain_head("Required, westbound only"), "Chains required, westbound only")
check("one way row", b.chain_led_row(dict(base, lb="Chains required, westbound only", cx="Required, westbound only", sn="Not reported")), True)

# board row: the headline already is the rule
st = {"road": "No Report", "restrictions": [("Chains and tires", ODOT_REQ)]}
level = b.classify(st)
st["label"] = b.chain_led(st, level, {q: a for q, a, _ in b.answers(st, level, "OR")[0]}, "OR")
check("board row says the rule once", b.chain_tag(st, level, "OR"), "")
st2 = {"road": "Packed Snow", "restrictions": [("Chains and tires", ODOT_REQ)]}
check("snow headline keeps the rule line", "Chains and tires: chains or traction tires required" in b.chain_tag(st2, b.classify(st2), "OR"), True)

# 'Snow on the road? Not reported' at the pass, snow on the road up: said
nxt = [{"dot": "ODOT", "lv": "snowice", "surface": "Packed Snow", "word": "Packed Snow"}]
rows = b.answers(st, level, "OR")[0]
up = next((a, d) for q, a, d in b.next_answers(nxt, rows) if q == "Snow on the road?")
check("road up answer", up[0], "On the road up")
check("road up detail", "\u201cNo Report\u201d at the pass. ODOT has \u201cPacked Snow\u201d on the road up to it, below." in up[1], True)
clean = [{"dot": "ODOT", "lv": "caution", "surface": "Wet", "word": "Wet"}]
bare = {"road": "", "restrictions": [("Chains and tires", ODOT_REQ)]}  # no surface words at all: our sentence, not ODOT's, at the pass
brows = b.answers(bare, b.classify(bare), "OR")[0]
up = next((a, d) for q, a, d in b.next_answers(nxt, brows) if q == "Snow on the road?")
check("road up, no surface words", up, ("On the road up", "ODOT has “Packed Snow” on the road up to the pass, below."))
check("no snow up: unchanged", next(a for q, a, _ in b.next_answers(clean, rows) if q == "Snow on the road?"), "Not reported")

print("chain_led: " + ("all right" if not bad else f"{bad} wrong"))
sys.exit(1 if bad else 0)
