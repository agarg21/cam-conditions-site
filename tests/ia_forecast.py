#!/usr/bin/env python3
"""Iowa DOT's 6-hour forecast against NWS's snow and ice alerts (no network). On 2026-12-23 Iowa DOT's forecast said 'Mostly
cloudy. Wind gusts of up to 14 mph' on I-35 segments it reported impassable with white-outs, under an NWS Blizzard Warning
(gusts to 50 mph), and the Iowa hub said 'mentions no snow, sleet or ice on any segment'. Run after touching snow_alerts(),
ia_fc_shown(), ia_fc_left_out() or the forecast lines of ia_statewide_html() / the Iowa road pages."""
import os
import sys
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import build_site as b  # noqa: E402

NOW = datetime(2026, 12, 23, 16, 0, tzinfo=timezone.utc)


def al(event, severity="Moderate", onset=None, status="Actual", mtype="Update"):
    return ({"properties": {"event": event, "severity": severity, "status": status, "messageType": mtype,
                            "onset": onset.isoformat() if onset else None}}, ["Dows"])


CALM = "Mostly cloudy. Wind gusts of up to 14 mph are expected."
SNOWY = "Snow likely. Wind gusts of up to 40 mph are expected."
bad = 0


def check(name, got, want):
    global bad
    if got != want:
        bad += 1
        print(f"WRONG {name}: {got!r}, not {want!r}")


n = 0
CASES = [
    ("no alerts loaded", None, []),
    ("no alerts", {"alerts": []}, []),
    ("blizzard first, each once", {"alerts": [al("Winter Storm Warning"), al("Blizzard Warning", "Severe"),
                                             al("Winter Storm Warning")]}, ["Blizzard Warning", "Winter Storm Warning"]),
    ("watch is not snow now", {"alerts": [al("Winter Storm Watch")]}, []),
    ("wind and cold are not snow", {"alerts": [al("Wind Advisory"), al("Extreme Cold Warning"), al("Freezing Fog Advisory")]}, []),
    ("starts in 3 h counts", {"alerts": [al("Winter Weather Advisory", "Minor", NOW + timedelta(hours=3))]}, ["Winter Weather Advisory"]),
    ("starts in 9 h does not", {"alerts": [al("Winter Weather Advisory", "Minor", NOW + timedelta(hours=9))]}, []),
    ("cancelled and tests do not", {"alerts": [al("Blizzard Warning", mtype="Cancel"), al("Blizzard Warning", status="Test")]}, []),
    ("freezing rain counts", {"alerts": [al("Ice Storm Warning"), al("Freezing Rain Advisory", "Minor")]},
     ["Ice Storm Warning", "Freezing Rain Advisory"]),
]
for name, got, want in CASES:
    n += 1
    check(name, b.snow_alerts(got, NOW), want)

snow = ["Blizzard Warning", "Winter Storm Warning"]
for name, got, want in [
    ("calm forecast under a blizzard", b.ia_fc_shown(CALM, snow), ""),
    ("snowy forecast under a blizzard", b.ia_fc_shown(SNOWY, snow), SNOWY),
    ("calm forecast, no alerts", b.ia_fc_shown(CALM, []), CALM),
    ("no forecast", b.ia_fc_shown("", snow), ""),
    ("'no snow' is not snow", b.ia_fc_shown("Cloudy, no snow expected.", snow), ""),
    ("sentence, two alerts", b.ia_fc_left_out(snow),
     "Iowa DOT’s 6-hour forecast is left out: it mentions no snow, sleet or ice, but NWS has a Blizzard Warning and 1 more "
     "snow or ice alert out for these hours (see NWS’s alerts)."),
    ("sentence, one alert, road page", b.ia_fc_left_out(snow[:1], " for these segments"),
     "Iowa DOT’s 6-hour forecast for these segments is left out: it mentions no snow, sleet or ice, but NWS has a Blizzard "
     "Warning out for these hours (see NWS’s alerts)."),
]:
    n += 1
    check(name, got, want)

# The hub: every segment calm under a blizzard -> no 'mentions no snow ... on any segment' and no Iowa DOT gusts
row = {"route": "I-35", "kind": "Route impassable", "cond": "The route is impassable", "seg": "", "where": "Between Exit 159 and Exit 176",
       "fc": CALM, "lv": "closed", "cls": "closed", "bbox": [-93.6, 42.7, -93.5, 42.9]}
sw = {"total": 2, "routes": 1, "cls": {"closed": 1, "normal": 1}, "rows": [row], "fc_bad": {}, "gust": 25, "calm": ""}
for name, sn, has, lacks in [
    ("hub under a blizzard", snow, ["is left out", "Blizzard Warning"], ["mentions no snow, sleet or ice on any segment", "25 mph", "14 mph"]),
    ("hub without alerts", [], ["mentions no snow, sleet or ice on any segment; wind gusts up to 25 mph", "14 mph"], ["is left out"]),
]:
    n += 1
    top, rest = b.ia_statewide_html(sw, "https://511ia.org/", fetched=NOW, snow=sn)
    page = top + rest
    miss = [x for x in has if x not in page] + [x for x in lacks if x in page]
    if miss:
        bad += 1
        print(f"WRONG {name}: {miss}")
print(f"{n - bad} of {n} right")
sys.exit(bool(bad))
