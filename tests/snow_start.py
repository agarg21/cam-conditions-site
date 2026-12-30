#!/usr/bin/env python3
"""Q46 P2 (persona, Lookout Pass 2026-12-29 11 AM PST): the short weather card said 'Next 12 hours: No new snow forecast' right
above NWS's 'Tonight: Mostly Cloudy then Light Snow Likely, around one inch', with nothing between: the snow was due at 4 AM,
after the 12 hours. Now, when nothing falls in the window, the 'After these 12 hours' line names when NWS's numbers start the
snow ('snow possible from around 4 AM Wednesday; ...') and the short card shows that line. A window with its own amount keeps its card as
before. No network. Run after touching outlook_numbers()'s AFTER line or weather_now_html()."""
import os
import sys
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import build_site as b  # noqa: E402

TZ = ZoneInfo("America/Los_Angeles")
NOW = datetime(2026, 12, 29, 19, 0, tzinfo=timezone.utc)  # 11 AM PST Tuesday
P = {"lat": 47.46, "lon": -115.69, "elev_ft": 4725}
fails = 0


def check(what, ok, got=""):
    global fails
    fails += not ok
    print(("ok  " if ok else "FAIL") + f" {what}" + ("" if ok else f": {got!r}"))


def period(name, start_h, hours, text, short):
    s = NOW.replace(minute=0) + timedelta(hours=start_h)
    return {"name": name, "startTime": s.isoformat(), "endTime": (s + timedelta(hours=hours)).isoformat(),
            "detailedForecast": text, "shortForecast": short, "temperature": 26, "temperatureUnit": "F"}


def nws(snow_mm, wx=()):
    """snow_mm: one value per hour from the top of this hour (40 hours); 2 C, 20% chance throughout. wx: (hour, hours, kind,
    coverage) for NWS's weather layer; None = a saved copy without that layer."""
    t = NOW.replace(minute=0)
    hours = lambda vals: [{"validTime": f"{(t + timedelta(hours=i)).isoformat()}/PT1H", "value": v} for i, v in enumerate(vals)]
    grid = {"updateTime": (NOW - timedelta(hours=1)).isoformat(),
            "temperature": {"values": hours([2] * 40)},
            "snowfallAmount": {"values": hours(snow_mm)},
            "probabilityOfPrecipitation": {"values": hours([20] * 40)},
            "snowLevel": {"values": []}, "iceAccumulation": {"values": hours([0] * 40)},
            "weather": None if wx is None else [(f"{(t + timedelta(hours=h)).isoformat()}/PT{n}H", [(k, c, None)]) for h, n, k, c in wx]}
    periods = [period("Today", -1, 8, "Mostly sunny, with a high near 35.", "Mostly Sunny"),
               period("Tonight", 7, 12, "Snow likely after 4am. Mostly cloudy. New snow accumulation of around one inch possible.",
                      "Mostly Cloudy then Light Snow Likely"),
               period("Wednesday", 19, 12, "Snow likely. New snow accumulation of 1 to 3 inches possible.", "Snow Likely")]
    return {"grid": grid, "alerts": [], "periods": periods, "old": {}}


# Lookout's case: nothing in the 12 hours, 25 mm from 4 AM PST (17 hours on)
snow = [0] * 17 + [25.4] + [0] * 5 + [2.5] + [0] * 16
o = b.outlook(nws(snow), P["elev_ft"], NOW, TZ)
after = [x for x in o[1] if x.startswith(b.AFTER)]
check("label unchanged", o[0] == "No new snow forecast", o[0])
check("after line names the start", after == ["After these 12 hours: snow possible from around 4 AM Wednesday; around 1 in of new snow possible tonight "
                                              "and 1 to 3 in on Wednesday."], after)
card = b.weather_now_html(nws(snow), P, NOW, TZ, "Lookout Pass")
check("short card shows it under the label", "<li>After these 12 hours: snow possible from around 4 AM Wednesday;" in card
      and card.index("outlook__label") < card.index("After these 12 hours") < card.index("Tonight"), card)

# the same day: snow from 10 PM... is inside the window (ends 11 PM): a trace there gives no start (it would contradict 'After')
snow2 = [0] * 11 + [0.2] + [0] * 5 + [25.4] + [0] * 22
o2 = b.outlook(nws(snow2), P["elev_ft"], NOW, TZ)
after2 = [x for x in o2[1] if x.startswith(b.AFTER)]
check("trace inside the window: no start named", after2 and "snow possible from around" not in after2[0], after2)

# start later today (no weekday): 7 AM, window to 7 PM, snow from 9 PM
snow3 = [0] * 10 + [25.4] + [0] * 29
o3 = b.outlook(nws(snow3), P["elev_ft"], NOW - timedelta(hours=4), TZ)
check("same day: no weekday", any(x.startswith(b.AFTER + "snow possible from around 9 PM; ") for x in o3[1]), o3[1])
late = NOW + timedelta(hours=2)  # 1 PM: window to 1 AM Wed; snow at 4 AM is still after it, and on another date
o4 = b.outlook(nws(snow), P["elev_ft"], late, TZ)
check("after midnight names the day", any("snow possible from around 4 AM Wednesday;" in x for x in o4[1]), o4[1])

# snow in the window: the card's own amount leads; the after line has no start and the short card does not add it
snow5 = [0] * 3 + [6] * 4 + [0] * 10 + [25.4] + [0] * 22
o5 = b.outlook(nws(snow5), P["elev_ft"], NOW, TZ)
check("window snow keeps its label", o5[0].startswith(("About 1 in of new snow", "Under 1 in of new snow")) or "of new snow" in o5[0], o5[0])
check("window snow: no start in the after line", not any("snow possible from around" in x for x in o5[1]), o5[1])
card5 = b.weather_now_html(nws(snow5), P, NOW, TZ, "Lookout Pass")
check("window snow: short card without the after line", "After these 12 hours" not in card5, card5)

# no snow at all ahead (numbers nor words): nothing added
dry = nws([0] * 40)
dry["periods"] = [{**x, "detailedForecast": "Mostly cloudy."} for x in dry["periods"]]
o6 = b.outlook(dry, P["elev_ft"], NOW, TZ)
check("no snow ahead: no after line", not any(x.startswith(b.AFTER) for x in o6[1]), o6[1])
check("no snow ahead: short card unchanged", "After these 12 hours" not in b.weather_now_html(dry, P, NOW, TZ, "Lookout Pass"))

# NWS's words name snow tonight, its numbers none: the words still show, with no start time
o7 = b.outlook(nws([0] * 40), P["elev_ft"], NOW, TZ)
check("words without numbers: line without a start", [x for x in o7[1] if x.startswith(b.AFTER)]
      == ["After these 12 hours: around 1 in of new snow possible tonight and 1 to 3 in on Wednesday."], o7[1])

# reviewer P2 (Little Cottonwood 12-29): a 6-hour amount block from 11 AM Wed, while NWS's weather layer has a chance of snow
# from 11 PM Tue: the earlier time is named, not the amounts' block
lcc = [0] * 24 + [3] * 6 + [0] * 10  # amounts only from 11 AM Wednesday (hourly here, as one 6-hour block)
o8 = b.outlook(nws(lcc, wx=[(12, 6, "snow", "chance"), (18, 6, "snow", "likely")]), P["elev_ft"], NOW, TZ)
check("weather layer earlier than the amounts: its time", any(x.startswith(b.AFTER + "snow possible from around 11 PM; ") for x in o8[1]), o8[1])
o9 = b.outlook(nws(lcc, wx=[(14, 6, "snow", "slight_chance"), (24, 6, "snow", "likely")]), P["elev_ft"], NOW, TZ)
check("a slight chance counts too (NWS's text says 'a chance' from it)", any(x.startswith(b.AFTER + "snow possible from around 1 AM Wednesday; ") for x in o9[1]), o9[1])
o10 = b.outlook(nws(lcc, wx=[(10, 4, "snow_showers", "chance")]), P["elev_ft"], NOW, TZ)
check("snow possible inside the window: no start", not any("possible from around" in x for x in o10[1]), o10[1])
o11 = b.outlook(nws(lcc, wx=None), P["elev_ft"], NOW, TZ)
check("no weather layer: no start", not any("possible from around" in x for x in o11[1]), o11[1])

# one real 6-hour amount block straddling the window end (9 PM to 3 AM, window to 11 PM): its start is inside, so none named
g = nws([0] * 40)
t = NOW.replace(minute=0)
g["grid"]["snowfallAmount"]["values"] = [{"validTime": f"{(t + timedelta(hours=10)).isoformat()}/PT6H", "value": 25.4}]
o12 = b.outlook(g, P["elev_ft"], NOW, TZ)
check("straddling block: no start", not any("possible from around" in x for x in o12[1]), o12)

# Q46 P3 (Willow Creek Summit, live 2026-12-29 1 PM MST): a 6-hour amount block from 11 PM, NWS's weather layer and text
# 'Snow likely after 4am', window to 1 AM: the card said '2 to 4 in of new snow possible tonight, starting around 11 PM' over
# 'Dry: chance of rain or snow under 10%'. The block now counts from the layer's first snow hour (layer_timed()).
def blocks(*bs):
    g = nws([0] * 40)
    t = NOW.replace(minute=0)
    g["grid"]["snowfallAmount"]["values"] = [{"validTime": f"{(t + timedelta(hours=h)).isoformat()}/PT{n}H", "value": v}
                                             for h, n, v in bs]
    return g


def wx_of(g, wx):
    t = NOW.replace(minute=0)
    g["grid"]["weather"] = [(f"{(t + timedelta(hours=h)).isoformat()}/PT{n}H", [(k, c, None)]) for h, n, k, c in wx]
    return g


willow = wx_of(blocks((10, 6, 10.16), (16, 6, 63.5)), [(15, 1, "snow", "slight_chance"), (16, 6, "snow", "likely")])
willow["periods"][1]["detailedForecast"] = "Snow likely after 4am. Mostly cloudy. New snow accumulation of 2 to 4 inches possible."
o13 = b.outlook(willow, P["elev_ft"], NOW, TZ)
check("block's snow after the window: no snow in the 12 hours", o13[0] == "No new snow forecast", o13)
check("block's snow after the window: start from the layer", any(x.startswith(b.AFTER + "snow possible from around 2 AM Wednesday; 2 to 4 in")
                                                                  for x in o13[1]), o13[1])
o14 = b.outlook(wx_of(blocks((4, 6, 10.16)), [(7, 3, "snow", "chance")]), P["elev_ft"], NOW, TZ)
check("inside the window: 'starting around' the layer's hour", "starting around 6 PM" in o14[0], o14[0])
o15 = b.outlook(wx_of(blocks((4, 6, 10.16)), [(12, 3, "snow", "chance")]), P["elev_ft"], NOW, TZ)
check("layer without snow in the block: the block keeps its start (Kings Hill)", "starting around 3 PM" in o15[0], o15[0])
o16 = b.outlook(wx_of(blocks((4, 6, 10.16)), [(4, 6, "snow", "likely")]), P["elev_ft"], NOW, TZ)
check("snow from the block's first hour: unchanged", "starting around 3 PM" in o16[0], o16[0])
g17 = blocks((4, 6, 10.16))
g17["grid"]["weather"] = None
o17 = b.outlook(g17, P["elev_ft"], NOW, TZ)
check("no weather layer: the block keeps its start", "starting around 3 PM" in o17[0], o17[0])
o18 = b.outlook(wx_of(blocks((-2, 6, 10.16)), [(2, 2, "snow", "likely")]), P["elev_ft"], NOW, TZ)
check("block begun before now: starts at the layer's later hour", "starting around 1 PM" in o18[0], o18[0])
o19 = b.outlook(wx_of(blocks((4, 6, 10.16)), [(4, 3, "rain", "likely"), (7, 3, "snow", "likely")]), P["elev_ft"], NOW, TZ)
check("rain first, then snow: from the snow hour", "starting around 6 PM" in o19[0], o19[0])
check("layer_timed: no layer, same series", b.layer_timed([(NOW, NOW + timedelta(hours=6), 5.0)], {"weather": None})
      == [(NOW, NOW + timedelta(hours=6), 5.0)])

# Q46 P3 (Raynolds, live 2026-12-29: '... starting around 11 PM' over 'Dry: chance of rain or snow under 10%'): NWS's amounts and
# its hourly chance disagree; the card never says 'Dry' while it names snow, ice or freezing rain/drizzle/sleet in these hours.
def low_pop(g, pct=5):
    for x in g["grid"]["probabilityOfPrecipitation"]["values"]:
        x["value"] = pct
    return g


def pop_lines(o):
    return [x for x in o[1] if x.startswith(("Dry", "Chance of rain or snow"))]


o20 = b.outlook(low_pop(wx_of(blocks((4, 6, 10.16)), [(12, 3, "snow", "chance")])), P["elev_ft"], NOW, TZ)
check("amount in the window, chance under 10%: no 'Dry'", "starting around 3 PM" in o20[0]
      and pop_lines(o20) == ["Chance of rain or snow: under 10%, though NWS\u2019s amounts show snow."], o20)
o21 = b.outlook(low_pop(nws([0] * 40, wx=[])), P["elev_ft"], NOW, TZ)
check("nothing falling, chance under 10%: 'Dry' as before", pop_lines(o21) == ["Dry: chance of rain or snow under 10%."], o21)
o22 = b.outlook(low_pop(nws([0] * 40, wx=[(3, 4, "fog", "areas")])), P["elev_ft"], NOW, TZ)
check("fog only (not falling; hazard loop reuses 'said'): 'Dry' as before", pop_lines(o22) == ["Dry: chance of rain or snow under 10%."], o22)
o23 = b.outlook(low_pop(nws([0] * 40, wx=[(3, 4, "freezing_drizzle", "patchy")])), P["elev_ft"], NOW, TZ)
check("freezing drizzle named, no amount: no 'Dry'", pop_lines(o23) == ["Chance of rain or snow: under 10%."], o23)
g24 = low_pop(nws([0] * 40, wx=[]))
g24["grid"]["iceAccumulation"]["values"][3]["value"] = 1.0
o24 = b.outlook(g24, P["elev_ft"], NOW, TZ)
check("ice amount, chance under 10%: no 'Dry'", pop_lines(o24) == ["Chance of rain or snow: under 10%, though NWS\u2019s amounts show ice."], o24)
o25 = b.outlook(wx_of(blocks((4, 6, 10.16)), [(12, 3, "snow", "chance")]), P["elev_ft"], NOW, TZ)
check("chance 10% or more: unchanged", pop_lines(o25) == ["Chance of rain or snow: up to 20%."], o25)

g26 = low_pop(wx_of(blocks((4, 6, 10.16)), [(12, 3, "snow", "chance")]))
g26["grid"]["iceAccumulation"]["values"][3]["value"] = 1.0
o26 = b.outlook(g26, P["elev_ft"], NOW, TZ)
check("snow and ice amounts: both named", pop_lines(o26) == ["Chance of rain or snow: under 10%, though NWS\u2019s amounts show snow and ice."], o26)

# Q46 P3 (reviewer 2026-12-30): nor 'Dry' beside a slight chance of snow or rain with no amount, or beside blowing snow
o27 = b.outlook(low_pop(nws([0] * 40, wx=[(3, 2, "snow", "slight_chance")])), P["elev_ft"], NOW, TZ)
check("slight chance of snow, no amount: no 'Dry'", pop_lines(o27) == ["Chance of rain or snow: under 10%."], o27)
check("slight chance of snow, no amount: label as before", o27[0] == "Little or no new snow forecast", o27[0])
o28 = b.outlook(low_pop(nws([0] * 40, wx=[(3, 4, "blowing_snow", "patchy")])), P["elev_ft"], NOW, TZ)
check("blowing snow named: no 'Dry'", pop_lines(o28) == ["Chance of rain or snow: under 10%."]
      and o28[0].startswith("Patchy blowing snow"), o28)
o29 = b.outlook(low_pop(nws([0] * 40, wx=[(3, 2, "rain_showers", "slight_chance")])), P["elev_ft"], NOW, TZ)
check("slight chance of rain showers: no 'Dry'", pop_lines(o29) == ["Chance of rain or snow: under 10%."], o29)
o30 = b.outlook(low_pop(nws([0] * 40, wx=[(3, 2, "snow", "slight_chance")]), pct=20), P["elev_ft"], NOW, TZ)
check("slight chance of snow at 20%: unchanged", pop_lines(o30) == ["Chance of rain or snow: up to 20%."], o30)
o31 = b.outlook(low_pop(nws([0] * 40, wx=[(3, 4, "fog", "areas"), (8, 2, "freezing_fog", "patchy")])), P["elev_ft"], NOW, TZ)
check("fog and freezing fog only: 'Dry' as before", pop_lines(o31) == ["Dry: chance of rain or snow under 10%."], o31)

print("FAILED" if fails else "all ok", f"({fails} failing)")
sys.exit(1 if fails else 0)
