#!/usr/bin/env python3
"""'Next 12 hours' says wet roads can ice whenever the NWS forecast holds 32 F or colder, not only when it drops through 32 F
later (2026-12-28: Snoqualmie, WSDOT 'Bare and dry, wet in places', 31-32 F all night: the card said '32 F or colder all 12
hours' and nothing about ice, while Echo Summit, crossing 32 F at 7 PM, said 'wet roads can ice'). The headline (label) is
unchanged: a plain cold night keeps 'No new snow forecast' and adds nothing to the home board (fc_note). No network.
Run after touching outlook_numbers()'s freezing line."""
import os
import sys
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import build_site as b  # noqa: E402

TZ = ZoneInfo("America/Los_Angeles")
NOW = datetime(2026, 12, 28, 2, 10, tzinfo=timezone.utc)  # 6:10 PM PST
fails = 0


def check(what, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "FAIL") + f" {what}: {got!r}" + ("" if ok else f" (want {want!r})"))


def nws(temps_c):
    """NWS-shaped bundle: one hourly temperature per value from the top of this hour, 0 snow, 5% chance."""
    t = NOW.replace(minute=0)
    hours = lambda vals: [{"validTime": f"{(t + timedelta(hours=i)).isoformat()}/PT1H", "value": v} for i, v in enumerate(vals)]
    n = len(temps_c)
    grid = {"updateTime": (NOW - timedelta(hours=2)).isoformat(),
            "temperature": {"values": hours(temps_c)},
            "snowfallAmount": {"values": hours([0] * n)},
            "probabilityOfPrecipitation": {"values": hours([5] * n)},
            "snowLevel": {"values": []}, "iceAccumulation": {"values": hours([0] * n)}, "weather": []}
    return {"grid": grid, "alerts": [], "forecast": None}


def run(temps_c):
    o = b.outlook(nws(temps_c), 3022, NOW, TZ)
    return o[0], [x for x in o[1] if "°F" in x], b.fc_note(o)


# below freezing all night (Snoqualmie 12-28: -0.6 to 0 C)
label, lines, note = run([0, -0.3, -0.6] * 5)
check("all-cold label unchanged", label, "No new snow forecast")
check("all-cold line says ice", lines, ["32°F or colder all 12 hours (31°F to 32°F): wet roads can ice."])
check("all-cold adds nothing to the board", note, ("", ""))

# below freezing now, above later
label, lines, note = run([-2] * 6 + [2] * 9)
check("cold-then-warm label unchanged", label, "No new snow forecast")
check("cold-then-warm line", lines, ["32°F or colder until around 12 AM: wet roads can ice. Then above freezing (up to 36°F)."])
check("cold-then-warm adds nothing to the board", note, ("", ""))

# unchanged neighbours: crossing later still heads the card; always above freezing stays plain
label, lines, _ = run([3] * 5 + [-1] * 10)
check("crossing label as before", label, "32°F or colder from around 11 PM: wet roads can ice")
label, lines, _ = run([4] * 15)
check("above freezing as before", (label, lines), ("No new snow forecast", ["Above freezing: 39°F to 39°F."]))

# a headline already set (freezing fog heads the card): the ice line still stands under it; crossing keeps its 'Down to' line
def fog(temps_c):
    n = nws(temps_c)
    t = NOW.replace(minute=0)
    n["grid"]["weather"] = [(f"{t.isoformat()}/PT6H", [("freezing_fog", "areas", None)])]
    return n


o = b.outlook(fog([-1] * 15), 3022, NOW, TZ)
check("all-cold under a fog headline", [x for x in o[1] if "°F" in x], ["32°F or colder all 12 hours (30°F to 30°F): wet roads can ice."])
o = b.outlook(fog([3] * 5 + [-1] * 10), 3022, NOW, TZ)
check("crossing under a fog headline", [x for x in o[1] if "°F" in x], ["Down to 32°F or colder around 11 PM: wet roads can ice."])

print("FAILED" if fails else "all ok", f"({fails} failing)")
sys.exit(1 if fails else 0)
