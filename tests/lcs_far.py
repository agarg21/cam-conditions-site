#!/usr/bin/env python3
"""Caltrans lane closure list (closures.py) on a pass page: a full closure miles from the summit does not close the pass (no network).

Live 2027-01-01 17:01-18:12Z: Caltrans listed US 395 'Gorge Road to Route 395/203 Grade Separation' (MP 232.975-259.188) closed; it
reaches the start of Deadman Summit's stretch (Mammoth Lakes, MP 259.0) but ends 11 mi south of the summit (MP 270.43). The page
headed 'Closed' / 'Is Deadman Summit open? Closed' and the home counted it, while the road from Mammoth Lakes over the summit to
Lee Vining was open, and month_report (MILES_AWAY) would count those hours as closed at the pass. wa_alerts.label()'s rule
(SUMMIT_MI = 10) now applies: 'US 395 closed 11 to 37 mi south of Deadman Summit'. Run after touching closures.label(),
closures.at_pass(), lcs_shut(), shut_words(), shut_src(), closures_html() or answers()."""
import os
import re
import sys
import types
from datetime import datetime, timezone

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import build_site as b  # noqa: E402
import closures  # noqa: E402
import month_report  # noqa: E402

NOW = datetime(2027, 1, 1, 18, 0, tzinfo=timezone.utc)
fails = 0


def check(what, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "FAIL") + f" {what}: {got!r}" + ("" if ok else f" (want {want!r})"))


def row(a, z, mps, dirs=("northbound", "southbound"), rank=0, work="Emergency Closure Storm Event"):
    return {"rank": rank, "lanes": set() if rank != 2 else {"1"}, "of": 2, "dirs": list(dirs), "from": a, "to": z, "mp": list(mps),
            "start": NOW, "end": None, "work": work, "delay": 0, "shifts": False, "at": []}


def found(*rows, ref=270.43, **kw):
    return dict({"ok": True, "t": NOW, "now": list(rows), "planned": [], "ref": ref, "sides": ("south", "north"), "anchor": "the summit",
                 "road": "US 395 between Mammoth Lakes and Lee Vining", "route": "US 395", "name": "Deadman Summit"}, **kw)


GORGE = row("Gorge Road", "Route 395/203 Grade Separation", (232.975, 259.188))
TO182 = row("Gorge Road", "Route 182", (232.975, 309.842))
NEAR = row("Crestview", "June Lake", (262.0, 268.0))          # ends 2.4 mi south of the summit
TEN = row("A", "B", (250.0, 260.43))                          # ends exactly 10 mi south: still the pass's
NOMP = row("Somewhere", "", ())                                # matched by map point only: distance unknown
SB = row("Gorge Road", "Route 395/203 Grade Separation", (232.975, 259.188), dirs=("southbound",))

# closures.label / at_pass
check("far closure names the road and the miles", closures.label(found(GORGE)), "US 395 closed 11 to 37 mi south of Deadman Summit")
check("far: not at the pass", closures.at_pass(found(GORGE)), False)
check("over the summit: Closed", closures.label(found(TO182)), "Closed")
check("2 mi away: Closed", closures.label(found(NEAR)), "Closed")
check("exactly 10 mi: Closed", closures.label(found(TEN)), "Closed")
check("no mileposts: Closed", closures.label(found(NOMP)), "Closed")
check("no summit milepost: Closed", closures.label(found(GORGE, ref=None)), "Closed")
check("old caller without route/name: Closed", closures.label({k: v for k, v in found(GORGE).items() if k not in ("route", "name")}), "Closed")
check("far + near: Closed", closures.label(found(GORGE, NEAR)), "Closed")
check("far one way", closures.label(found(SB)), "US 395 closed southbound 11 to 37 mi south of Deadman Summit")
north = row("Lee Vining", "Bridgeport", (285.0, 309.0))
check("far north side", closures.label(found(north)), "US 395 closed 15 to 39 mi north of Deadman Summit")
check("nearest far one named", closures.label(found(north, GORGE)), "US 395 closed 11 to 37 mi south of Deadman Summit")
check("lanes only: None", closures.label(found(row("A", "B", (269.0, 271.0), rank=2))), None)
check("month_report reads it as miles away", month_report.away({"lv": "closed", "lb": closures.label(found(GORGE))}), True)
check("month_report: plain Closed stays at the pass", month_report.away({"lv": "closed", "lb": closures.label(found(TO182))}), False)
check("history key keeps the far label apart", b.closed_key(closures.label(found(GORGE))), "US 395 closed 11 to 37 mi south of Deadman Summit")

# one end without a milepost (matched by map point near the summit): distance unknown, so 'Closed' (reviewer P1)
HALF = dict(row("Gorge Road", "", (240.0,)), mp_gap=True)
check("one milepost missing: Closed", closures.label(found(HALF)), "Closed")


def lcs_row(bm, em, blat="37.5", blon="-118.6", elat="37.75", elon="-119.0"):
    return {"travelFlowDirection": "North / South", "beginRoute": "US-395", "beginLocationName": "Gorge Road", "beginLatitude": blat,
            "beginLongitude": blon, "beginMilepost": bm, "endLocationName": "", "endLatitude": elat, "endLongitude": elon, "endMilepost": em,
            "closureStartEpoch": str(NOW.timestamp() - 3600), "closureEndEpoch": "", "isClosureEndIndefinite": "true", "typeOfClosure": "Full",
            "typeOfWork": "Emergency Closure Storm Event", "estimatedDelay": "", "lanesClosed": "", "totalExistingLanes": "2", "isCode1097": "true"}


P = {"lcs": {"districts": [9], "mp": [259.0, 285.5], "km": 15}, "cc_route": "US-395", "lat": 37.75, "lon": -119.0}
LISTS = {"9": {"t": str(NOW.timestamp()), "routes": ["US-395"], "data": [lcs_row("240", "")]}}
got = closures.on_pass(P, LISTS, NOW, b.km)
check("on_pass: one-milepost row matched by its end at the summit", len(got["now"]), 1)
check("on_pass -> label: Closed", closures.label(dict(found(), **{k: got[k] for k in ("ok", "t", "now", "planned")})), "Closed")
LISTS2 = {"9": {"t": str(NOW.timestamp()), "routes": ["US-395"], "data": [lcs_row("232.975", "259.188")]}}
got2 = closures.on_pass(P, LISTS2, NOW, b.km)
check("on_pass -> label: the 2027-01-01 Gorge Road row", closures.label(dict(found(), **{k: got2[k] for k in ("ok", "t", "now", "planned")})),
      "US 395 closed 11 to 37 mi south of Deadman Summit")

# the page's 'Open?' answer and the closure line
b.REPORTS = types.SimpleNamespace(fetched=NOW, run_dir=None)


def st_of(lcs, hw=None, label=None):
    st = {"road": "R-2", "weather": "", "temp": "", "restrictions": [], "updated": NOW, "chain_points": 3, "lcs": lcs, "level": "closed",
          "label": label or closures.label(lcs)}
    if hw:
        st["hw"] = hw
    return st


st = st_of(found(GORGE))
opened = {q: (a, d) for q, a, d in b.answers(st, "closed", "CA")[0]}["Open?"]
check("answer: the far label", opened[0], "US 395 closed 11 to 37 mi south of Deadman Summit")
check("answer: Caltrans's place and miles", bool(re.search(r"Gorge Road to Route 395/203 Grade Separation \(11 to 37 mi south of the summit\)", opened[1])), True)
check("shut_src lcs", b.shut_src(st), "lcs")
check("closures_html: no far row repeated", "Gorge Road" in b.closures_html(st), False)

# a far lane-list closure yields to a closure Caltrans's highway text names
HW = {"t": NOW, "shut": [{"said": "Is closed from 17 mi north of Bishop to the Jct of SR 203", "way": "", "hwy": "395"}], "said": [],
      "route": "US 395", "hwy": "395", "some": []}
st2 = st_of(found(GORGE), HW, label="US 395 closed")
check("lcs_shut: no (highway text names a closure)", b.lcs_shut(st2), False)
check("shut_src hw", b.shut_src(st2), "hw")
check("shut_words: highway text", "17 mi north of Bishop" in b.shut_words(st2), True)
check("closures_html: far lane-list closure still listed", "Gorge Road to Route 395/203 Grade Separation" in b.closures_html(st2), True)
st3 = st_of(found(NEAR), HW)
check("near lane-list closure keeps the lead", (b.lcs_shut(st3), b.shut_src(st3)), (True, "lcs"))
check("closures_html: near full closure not in roadwork", "Crestview" in b.closures_html(st3), False)

print("FAILED" if fails else "all ok", f"({fails} failed)")
sys.exit(1 if fails else 0)
