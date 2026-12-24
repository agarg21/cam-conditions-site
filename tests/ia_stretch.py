#!/usr/bin/env python3
"""An Iowa road page's headline names where its worst wording holds: 'Route impassable, Exit 111 (near Ames) to the Minnesota
Border', never a bare 'Route impassable' for all of I-35 (blizzard 2026-12-23/24: 9 of 21 segments, Ames to Minnesota, while
Des Moines and the south were covered but open; no network). Run after touching ia_stretch_label(), ia_ends() or hot_rank()."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import build_site as b  # noqa: E402

IMP, NOT, COV = ("closed", "Route impassable"), ("closed", "Travel is not advised"), ("snowice", "Roadway is completely covered with snow")


def seg(where, k):
    lv, kind = k
    return {"where": where, "lv": lv, "kind": kind, "cond": kind}


# Iowa DOT's own wording and places, I-35 south to north, read live 2026-12-24 04:1xZ
I35 = [seg("Between Exit 65: County Roads G4R and G14 (near Cumming) and Exit 68 (West Des Moines)", COV),
       seg("Between Exit 96: County Road F22 (near Ankeny) and Exit 111 (near Ames)", NOT),
       seg("Between Exit 111 (near Ames) and Exit 128: County Road D65 (2 miles north of the Story City area)", IMP),
       seg("Between Exit 159: County Road C47 (6 miles south of the Coulter area) and Exit 176: County Road C13 (2 miles north of the Latimer area)", IMP),
       seg("Between Exit 170: County Road C25 (2 miles north of the Latimer area) and Exit 188: County Road B43 (9 miles south of the Clear Lake area)", IMP),
       seg("Between Exit 203: IA 9 and the Minnesota Border (8 to 23 miles north of the Clear Lake area)", IMP)]
I80 = [seg("Between I-35 (Clive) and Exit 137A (near Ankeny)", COV),
       seg("Between Exit 137A (near Ankeny) and Exit 141 (near Altoona)", NOT),
       seg("Between Exit 141 (near Altoona) and Exit 155 (near Colfax)", NOT),
       seg("Between Exit 155 (near Colfax) and Exit 168: Iowa Speedway Drive (Newton)", COV)]
CASES = [
    (I35, "Route impassable", "Route impassable, Exit 111 (near Ames) to the Minnesota Border"),
    (I80, "Travel is not advised", "Travel is not advised, Exit 137A (near Ankeny) to Exit 155 (near Colfax)"),
    # two runs with a milder segment between them: no single place
    (I80[:2] + I80[3:] + [seg("Between Exit 168: Iowa Speedway Drive (Newton) and Exit 173", NOT)], "Travel is not advised",
     "Travel is not advised in 2 stretches"),
    # the cut between the two places is not certain: keep Iowa DOT's words alone
    ([seg("Between Exit 1 and Smith and Jones Road", IMP)], "Route impassable", "Route impassable"),
    ([seg("Exit 1 to Exit 4", IMP)], "Route impassable", "Route impassable"),
    # nothing closed: the label is not touched
    ([I35[0]], "Roadway is completely covered with snow", "Roadway is completely covered with snow"),
    # two worst wordings at one rank: not one headline wording, so not touched
    ([seg("Between Exit 1 and Exit 4", IMP), seg("Between Exit 4 and Exit 9", ("closed", "Road closed"))], "Closed", "Closed"),
    # a 'the ...' end keeps no miles; the start of the road too
    ([seg("Between the start of I-35 (3 miles south of the Lamoni area) and Exit 4 (near Lamoni)", IMP)], "Route impassable",
     "Route impassable, the start of I-35 to Exit 4 (near Lamoni)"),
]
ENDS = [("Between Exit 65: County Roads G4R and G14 (near Cumming) and Exit 68 (West Des Moines)",
         ("Exit 65: County Roads G4R and G14 (near Cumming)", "Exit 68 (West Des Moines)")),
        ("Between I-80 - Nebraska; the Missouri River bridge (Omaha) and South Expressway (Council Bluffs)",
         ("I-80 - Nebraska; the Missouri River bridge (Omaha)", "South Expressway (Council Bluffs)")),
        ("Between Exit 92 and Exit 96: County Road F22 (near Ankeny)", ("Exit 92", "Exit 96: County Road F22 (near Ankeny)")),
        ("", None)]
bad = 0
for segs, label, want in CASES:
    if (got := b.ia_stretch_label(segs, label)) != want:
        bad += 1
        print(f"WRONG {got!r}, not {want!r}")
for where, want in ENDS:
    if (got := b.ia_ends(where)) != want:
        bad += 1
        print(f"WRONG ends {got!r}, not {want!r}")
n = len(CASES) + len(ENDS)
print(f"{n - bad} of {n} right")
sys.exit(bool(bad))
