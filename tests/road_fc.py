#!/usr/bin/env python3
"""Q46 follow-up: a report-list road page (build_report_corridor, simple layout) gives the next 12 hours of NWS forecast at each
pass page on the road (config "related", road order, up to ROAD_FC_MAX), from the same outlook() as the pass page, and links that
page's 7-day forecast. A pass whose NWS numbers did not load says so (never 'no snow'); alerts the road's alert card already
covered are not repeated; a road without a pass page gets no card. Made-up NWS answers, no network. Run it after touching
road_fc_html(), outlook() or build_report_corridor()."""
import os
import re
import sys
from datetime import datetime, timedelta, timezone

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import build_site as b  # noqa: E402

NOW = datetime.now(timezone.utc).replace(microsecond=0)
fails = 0


def check(what, ok):
    global fails
    fails += not ok
    print(("ok  " if ok else "FAIL") + f" {what}")


def cam(i, slug):
    return {"pass": slug, "cam": i, "title": f"I-90 at Place {i}", "url": f"https://example.org/{i}.jpg", "saved": True,
            "site_url": f"/cams/{slug}/{i}.jpg", "lm": (NOW - timedelta(minutes=5)).isoformat()}


def seg(i):
    return {"mp": 10.0 * i, "mp2": 10.0 * i + 9, "dir": "", "where": f"Section {i}", "lon": 0.0, "cond": "Dry", "kind": "Dry",
            "lv": "clear", "updated": NOW - timedelta(minutes=20), "expired": False, "surface": ("clear", "Dry"), "chains": ""}


PASSES = {"pass-a": {"slug": "pass-a", "name": "Pass A", "lat": 46.1, "lon": -115.1, "elev_ft": 4725, "state": "MT"},
          "pass-b": {"slug": "pass-b", "name": "Pass B (I-90)", "lat": 45.9, "lon": -112.4, "elev_ft": 6403, "state": "MT"},
          "pass-c": {"slug": "pass-c", "name": "Pass C", "lat": 45.6, "lon": -110.8, "elev_ft": 5709, "state": "MT"}}
b.PASS_BY_SLUG.update(PASSES)
seen = []  # (lat, the nws dict outlook() got)
ANS = {}  # lat -> outlook() answer


def fake_bundle(lat, lon, now=None):
    return {"periods": [], "grid": {"x": 1}, "alerts": [{"a": 1}], "old": {}, "elev_ft": 4055 if lat == 46.1 else None}


def fake_outlook(nws, elev_ft, now, tz, place="the pass", there="at the top"):
    lat = next(p["lat"] for p in PASSES.values() if p["elev_ft"] == elev_ft)
    seen.append((lat, nws))
    return ANS.get(lat)


b.weather.bundle = fake_bundle
REAL_OUTLOOK = b.outlook
b.outlook = fake_outlook
UP = NOW - timedelta(hours=2)
ANS[46.1] = ("No new snow forecast", ["Dry: chance of rain or snow under 10%.", "32°F or colder until around 11 AM: wet roads can ice. Then above freezing (up to 35°F).",
                                      f"{b.AFTER}1 to 2 in of new snow possible Wednesday."], UP)
ANS[45.9] = ("About 3 in of new snow, starting around 4 PM", ["NWS High Wind Warning until 2 PM.", "Freezing rain: about 0.10 in of ice.", "Snow level 3,800 to 4,500 ft, below the pass (6,403 ft): any rain or snow falls as snow at the top.",
                                                              f"{b.LATER}Winter Storm Watch from Wednesday 4 PM."], UP - timedelta(minutes=30))
ANS[45.6] = None  # NWS's numbers did not load

CFG = {"slug": "i-90-test", "source": "mdt-rwis", "route": "I-90", "short": "I-90", "between": "Idaho line to Wyoming line",
       "tz": "America/Denver", "order": "west-east", "cams": [{}, {}],
       "related": [{"slug": "pass-a", "name": "Pass A (I-90)"}, {"slug": "pass-b", "name": "Pass <B> & Co"}, {"slug": "pass-c", "name": "Pass C"},
                   {"slug": "not-a-pass", "name": "Gone"}]}
cams = [cam(0, "i-90-test"), cam(1, "i-90-test")]


def page(cfg):
    seen.clear()
    h, _, _ = b.build_report_corridor(cfg, [seg(i) for i in range(3)], cams, NOW, (), {"cams": cams})
    return h


def at(h, needle):
    i = h.find(needle)
    return i if i >= 0 else 10 ** 9


h = page(CFG)
card = h[at(h, "Next 12 hours at the passes on I-90"):]
card = card[:card.find("</section>")]
text = re.sub(r"<[^>]+>", " ", card)
check("card: one heading for all passes", h.count("Next 12 hours at the passes on I-90") == 1)
check("card: after the photos, before the folds", at(h, 'class="camstrip"') < at(h, "Next 12 hours at the passes") < at(h, 'class="folds"'))
check("card: passes in the road's order, unknown slug skipped", at(card, "Pass A") < at(card, "Pass &lt;B&gt;") < at(card, "Pass C") < 10 ** 9 and "Gone" not in card)
check("card: each pass links its 7-day forecast, named for screen readers",
      all(f'href="/passes/{s}/#forecast"' in card for s in PASSES) and 'aria-label="Pass A 7-day forecast"' in card)
check("card: elevation beside each pass, one bracket", "Pass A</strong>, 4,725 ft" in card and "6,403 ft" in card)
check("card: the road page's own pass name, its '(I-90)' dropped under 'on I-90'", "(I-90)" not in card)
check("card: pass name escaped", "Pass &lt;B&gt; &amp; Co" in card and "<B>" not in card)
check("card: each headline shown when they differ", "No new snow forecast." in card and "About 3 in of new snow, starting around 4 PM." in card)
check("card: a second current alert kept", "NWS High Wind Warning until 2 PM." in card)
check("card: freezing rain kept", "Freezing rain: about 0.10 in of ice." in card)
check("card: ice line kept", "wet roads can ice" in card)
check("card: snow level and dry lines left to the pass page", "Snow level" not in card and "Dry: chance" not in card)
check("card: in-window lines before what comes after", at(card, "wet roads can ice") < at(card, "1 to 2 in of new snow possible Wednesday") < 10 ** 9)
check("card: alert that starts later kept", "Winter Storm Watch from Wednesday 4 PM" in card)
check("card: after-window and height lines muted", 'outlook__row-aside">These numbers are for 4,055 ft' in card
      and f'outlook__row-aside">{b.AFTER}1 to 2 in' in card)
check("card: numbers that did not load say so, never 'no snow'",
      re.search(r"Pass C</strong>.*?The NWS forecast for these hours did not load at our last check\..*?forecast\.weather\.gov", card, re.S) is not None)
# a time on an earlier day than the build carries its date ('9:49 PM MST, Dec 30'): the check failed after local midnight
check("card: updated from the oldest to the newest NWS time", re.search(r"updated \d+:\d\d [AP]M M[SD]T(, \w{3} \d+)? to \d+:\d\d [AP]M M[SD]T", card) is not None)
check("card: labelled a forecast, not a road report", "A forecast, not a road report" in card)
check("card: not in a fold, data-nosnippet", "data-nosnippet" in h[:at(h, "Next 12 hours at the passes")].rsplit("<section", 1)[1])
check("card: alerts kept when the road's alert card is missing", all(n["alerts"] for _, n in seen))

b.ROAD_NWS["i-90-test"] = {"alerts": [], "n": 5, "of": 5, "old": None}
_aw = b.alert_words
b.alert_words = lambda nws, now, tz, elev, cap=3: (["NWS Winter Storm Warning until 5 AM Wed", "NWS Wind Advisory until 2 PM"], [])
h2 = page(CFG)
check("covered: alerts left to the road's card", seen and all(n["alerts"] == [] for _, n in seen))
check("covered, alerts at every pass: one pointer under the heading, none per row",
      h2.count("NWS alerts at every pass: see the weather alerts above.") == 1 and "and 1 more: see the weather" not in h2)
_b = b.weather.bundle
b.weather.bundle = lambda lat, lon, now=None: dict(_b(lat, lon, now), alerts=[] if lat == 45.6 else [{"a": 1}])
h2b = page(CFG)
c2b = h2b[at(h2b, "Next 12 hours at the passes"):].split("</section>")[0]
check("covered, alerts at some passes: a pointer on those rows, first in the row",
      c2b.count("NWS Winter Storm Warning until 5 AM Wed and 1 more: see the weather alerts above.") == 2
      and at(c2b, "and 1 more: see the weather") < at(c2b, "No new snow forecast.") and "at every pass" not in c2b)
b.weather.bundle = _b
b.alert_words = _aw
b.ROAD_NWS["i-90-test"] = {"alerts": [], "n": 4, "of": 5, "old": None}
page(CFG)
check("not covered (a place missing): alerts kept", all(n["alerts"] for _, n in seen))
del b.ROAD_NWS["i-90-test"]

ANS[46.1] = ("NWS Winter Storm Warning until 5 AM Wed", [f"{b.LATER}NWS Blizzard Watch from Thursday 4 AM.",
             "The NWS snow and temperature forecast for these hours did not load."], None)
h3 = page(dict(CFG, related=[{"slug": "pass-a", "name": "Pass A"}]))
c3 = h3[at(h3, "Next 12 hours at the pass on I-90"):].split("</section>")[0]
check("one pass: 'at the pass' in heading and aria-label", "Next 12 hours at the pass on I-90" in h3 and 'NWS forecast at the pass on I-90"' in h3)
check("numbers missing: the alert, the later watch and one 'did not load' line",
      '<p class="outlook__label">NWS Winter Storm Warning until 5 AM Wed</p>' in c3 and "Blizzard Watch from Thursday" in c3 and c3.count("did not load") == 1)
check("meta names the time zone", re.search(r"Times are M[SD]T\.", c3) is not None)

ANS[46.1] = ANS[45.6] = ("No new snow forecast", ["32°F or colder all 12 hours (8°F to 28°F): wet roads can ice."], UP)
ANS[45.9] = ("No new snow forecast", [], UP)
h6 = page(CFG)
c6 = h6[at(h6, "Next 12 hours at the passes"):].split("</section>")[0]
check("same headline everywhere: said once on top", c6.lower().count("no new snow forecast") == 1 and "At all 3 passes: no new snow forecast" in c6)

h4 = page(dict(CFG, related=[]))
b.ROAD_NWS["i-90-test"] = {"alerts": [], "n": 5, "of": 5, "old": None}
_aw = b.alert_words
b.alert_words = lambda nws, now, tz, elev, cap=3: (["NWS Winter Weather Advisory until 4 AM Fri"], [])
h8 = page(dict(CFG, related=[{"slug": "pass-b", "name": "Pass B"}]))
c8 = h8[at(h8, "Next 12 hours at the pass on"):].split("</section>")[0]
check("one pass with an alert: the pointer above its headline", at(c8, "Winter Weather Advisory until 4 AM Fri: see the weather alerts above")
      < at(c8, 'class="outlook__label"') < 10 ** 9 and c8.count("see the weather alerts above") == 1)
b.alert_words = _aw
del b.ROAD_NWS["i-90-test"]
check("no pass page on the road: no card", "Next 12 hours at" not in h4)
h5 = page(dict(CFG, related=[{"slug": s, "name": "Pass A"} for s in ["pass-a"] * 6]))
check(f"at most {b.ROAD_FC_MAX} passes", h5.count('href="/passes/pass-a/#forecast"') == b.ROAD_FC_MAX)

# the real outlook() with a made-up NWS grid: new snow and freezing rain reach the road card
b.outlook = REAL_OUTLOOK
t0 = NOW.replace(minute=0, second=0)
hours = lambda vals: [{"validTime": f"{(t0 + timedelta(hours=i)).isoformat()}/PT1H", "value": v} for i, v in enumerate(vals)]
GRID = {"updateTime": (NOW - timedelta(hours=1)).isoformat(), "temperature": {"values": hours([-3] * 14)},
        "snowfallAmount": {"values": hours([8] * 14)}, "probabilityOfPrecipitation": {"values": hours([90] * 14)},
        "snowLevel": {"values": hours([600] * 14)}, "iceAccumulation": {"values": hours([0, 0, 2.5] + [0] * 11)}, "weather": []}
b.weather.bundle = lambda lat, lon, now=None: {"periods": [], "grid": GRID, "alerts": [], "old": {}, "elev_ft": None}
real = REAL_OUTLOOK(b.weather.bundle(0, 0), 6403, NOW, b.ZoneInfo("America/Denver"))
h7 = page(dict(CFG, related=[{"slug": "pass-b", "name": "Pass B"}]))
c7 = h7[at(h7, "Next 12 hours at the pass"):].split("</section>")[0]
check(f"real outlook: one pass, headline {real[0]!r} large as on the pass page", real and f'<p class="outlook__label">{b.e(real[0].rstrip("."))}</p>' in c7)
check("real outlook: snow amount on the card", "of new snow" in c7)
check("real outlook: freezing rain on the card", "Freezing rain" in c7)
check("real outlook: every hazard line of the pass card is on the road card",
      all(b.e(x) in c7 for x in real[1] if not x.startswith(b.ROAD_FC_SKIP)))

print(f"\n{'all ok' if not fails else f'{fails} FAILED'}")
sys.exit(1 if fails else 0)
