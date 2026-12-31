#!/usr/bin/env python3
"""'Traction devices' are chains, cables, socks or studs, never tires (no network). Until 2026-12-31 chain_answer() read UDOT's
"Traction devices required for vehicles" as 'traction tires required' (Little and Big Cottonwood Canyons, Logan Canyon: box,
board and the home line 'traction tires required at ...'), and Caltrans's "Chains or traction devices are required" as
'chains or traction tires required'. Utah history rows stored before the fix keep their old words without showing a change.
Run after touching chain_answer(), TIRES/DEVICES, chain_key(), chain_rank(), chain_line() or devices_then()."""
import json
import os
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import build_site as b  # noqa: E402

bad = 0


def check(name, got, want):
    global bad
    if got != want:
        bad += 1
        print(f"WRONG {name}: {got!r}, not {want!r}")


# 1. the plain answer
R2 = ("Chains or traction devices are required on all vehicles except four wheel / all wheel drive vehicles with snow-tread tires "
      "on all four wheels.  Four wheel / all wheel drive vehicles must carry traction devices in chain control areas.")
for words, want in (
        ("Traction devices required for vehicles", "Traction devices required"),  # UDOT, live 2026-12-31
        ("Traction Devices Required", "Traction devices required"),
        (R2, "Required, except four-wheel drive"),  # Caltrans R-2 wording
        ("Chains or traction devices are required.", "Required"),  # Caltrans R-3 wording
        ("Chains required. Traction devices allowed in place of chains", "Required"),
        ("Traction devices advised", "Advised"),
        # reviewer P3s: a vehicle class limits the rule; 'no traction devices' is no rule
        ("Traction devices required for vehicles over 10,000 lbs", "Traction devices required for some vehicles"),
        ("Traction devices required for vehicles with trailers", "Traction devices required for some vehicles"),
        ("No traction devices required", None),
        ("Chains required on vehicles with no traction tires", "Required"),  # 'no traction' alone skips nothing (cycle 2 P3)
        ("Traction devices required for passenger vehicles and light trucks", "Traction devices required"),
        # tires keep their answers (WSDOT, ODOT)
        ("Traction Tires Required", "Traction tires required"),
        ("Chains or Traction Tires Required", "Chains or traction tires required"),
        ("Traction Tires Advised, Oversize Vehicles Prohibited", "Traction tires advised"),
        ("Carry Chains or Traction Tires", "Carry chains or traction tires")):
    check(f"answer {words[:40]!r}", b.chain_answer([words]), want)
check("words", b.chain_words("Traction devices required"), "traction devices required")
check("one-way words", b.chain_words("Traction devices required, westbound only"), "traction devices required, westbound only")
check("history key: devices are chains", b.chain_key("Traction devices required"), "Required")
check("history key one way", b.chain_key("Traction devices required, westbound only"), "Required")
check("rank above traction tires", b.chain_rank("Traction devices required") > b.chain_rank("Traction tires required"), True)
check("rank below chains for all", b.chain_rank("Traction devices required") < b.chain_rank("Required"), True)
check("some vehicles ranks with tires", b.chain_rank("Traction devices required for some vehicles"), b.chain_rank("Traction tires required"))
check("some vehicles key", b.chain_key("Traction devices required for some vehicles"), "Required for some vehicles")
check("rank one way", b.chain_rank("Traction devices required, eastbound only"), b.chain_rank("Traction devices required"))

# 2. UDOT's report on a pass page (same fixture as tests/udot_status.py)
NOW = datetime(2026, 12, 31, 18, 20, tzinfo=timezone.utc)
T = int((NOW - timedelta(hours=1)).timestamp())


def ut(slug, name, restr=("Traction devices required for vehicles",) * 2, road="Snowy"):
    p = {"slug": slug, "name": name, "state": "UT", "tz": "America/Denver",
         "udot_road": {"segs": ["1", "2"], "search": name}}
    rows = [{"Id": i + 1, "RoadwayName": f"{name} ({w})", "RoadCondition": road, "WeatherCondition": "Snowing",
             "Restriction": r, "LastUpdated": T, "SourceId": str(i + 1)} for i, (w, r) in enumerate(zip(("EB", "WB"), restr))]
    with tempfile.TemporaryDirectory() as d:
        json.dump(rows, open(os.path.join(d, "udot_roadconditions.json"), "w"))
        json.dump([], open(os.path.join(d, "udot_mountainpasses.json"), "w"))
        st = b.udot_status(d, p, NOW)
    return p, st, b.classify(st)


p, st, lv = ut("big-cottonwood-canyon", "Big Cottonwood Canyon")
ans = {q: (a, d) for q, a, d in b.answers(st, lv, "UT")[0]}
check("UDOT answer", ans["Chains?"][0], "Traction devices required")
check("UDOT detail keeps UDOT's words", "\u201cTraction devices required for vehicles\u201d" in ans["Chains?"][1], True)
p1, st1, lv1 = ut("parleys-canyon", "Parleys Canyon", ("None", "Traction devices required for vehicles"))
check("UDOT one way", next(a for q, a, _ in b.answers(st1, lv1, "UT")[0] if q == "Chains?"), "Traction devices required, westbound only")

# 3. the board's intro line: never 'traction tires required at' (live home page 2026-12-31) nor 'chains required at'
items = [ut("little-cottonwood-canyon", "Little Cottonwood Canyon"), (p, st, lv), (p1, st1, lv1)]
line = b.chain_line(items)
check("intro line", line, '<p class="board-intro__chains">Chain or traction-tire rules or advice at 3 passes; traction devices '
      'required at Little Cottonwood Canyon, Big Cottonwood Canyon and Parleys Canyon (westbound only).</p>')
chains_pass = {"slug": "snoqualmie-pass", "name": "Snoqualmie Pass", "state": "WA"}
wa = {"road": "Snow", "restrictions": [("Eastbound", "Chains Required"), ("Westbound", "Chains Required")], "label": None}
line2 = b.chain_line(items[:1] + [(chains_pass, wa, b.classify(wa))])
some_p = {"slug": "x-pass", "name": "X Pass", "state": "UT"}
some_st = {"road": "Snowy", "restrictions": [("Restrictions", "Traction devices required for vehicles over 10,000 lbs")], "label": None}
both_st = {"road": "Snowy", "restrictions": [("Restrictions", "Traction devices required for vehicles. Chains required for vehicles over 10,000 lbs")], "label": None}
check("intro: devices for some vehicles", b.chain_line([(some_p, some_st, b.classify(some_st))]),
      '<p class="board-intro__chains">Chain or traction-tire rules or advice at 1 pass; traction devices required at X Pass (some vehicles).</p>')
line3 = b.chain_line([(some_p, both_st, b.classify(both_st))])
check("intro: devices plus chains for some keeps both", ("chains required at X Pass (some vehicles)" in line3,
                                                          "traction devices required at X Pass" in line3), (True, True))
check("devices and chains apart", ("chains required at Snoqualmie Pass" in line2, "traction devices required at Little Cottonwood Canyon" in line2,
                                   "chains required at Little" in line2), (True, True, False))

# 4. history rows stored before the fix are the same report, not a change
TZ = ZoneInfo("America/Denver")
SNOW = b.LEVELS["snowice"][1]


def row(t, cx, lb=SNOW, p="big-cottonwood-canyon"):
    return {"_t": t, "t": t.isoformat(), "p": p, "lv": "snowice", "lb": lb, "op": "No closure in its report", "ch": cx, "cx": cx,
            "sn": "Yes", "road": "Snowy", "wa": ""}


UTS = {"big-cottonwood-canyon"}
before = b.DEVICES_FROM - timedelta(minutes=30)
after = b.DEVICES_FROM + timedelta(minutes=15)
old = [b.devices_then(row(before - timedelta(minutes=15), "Traction tires required"), UTS),
       b.devices_then(row(before, "Traction tires required", "Traction tires required"), UTS)]
check("old answer read again", old[0]["ch"], "Traction devices required")
check("old label read again", old[1]["lb"], "Traction devices required")
new = row(after, "Traction devices required", "Traction devices required")
check("no change at the fix", b.last_change([dict(old[1], ch=old[1]["ch"]), new]), None)
one = b.devices_then(row(before, "Traction tires required, westbound only"), UTS)
check("old one-way answer", one["ch"], "Traction devices required, westbound only")
check("newer row untouched", b.devices_then(row(after, "Traction tires required"), UTS)["ch"], "Traction tires required")
check("other state untouched", b.devices_then(row(before, "Traction tires required", p="white-pass"), UTS)["ch"], "Traction tires required")
real = b.last_change([old[0], row(after, "Required")])
check("a real change still shows", b.changed_tag(real, after, TZ),
      f'<span class="pass-row__changed">Since {after.astimezone(TZ):%-I:%M %p}: chains required (was traction devices required)</span>')

print("traction_devices:", "all right" if not bad else f"{bad} wrong")
sys.exit(1 if bad else 0)
