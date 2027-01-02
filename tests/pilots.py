#!/usr/bin/env python3
"""Pilot sections (Q53, scripts/pilots.py): bloom call, rain sums, cloud hours, farm dates, old and broken photos, home block (no network).
Run it after touching scripts/pilots.py or config/pilots.json."""
import os
import sys
import tempfile
from datetime import date, datetime, timedelta, timezone

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
import build_site as bs  # noqa: E402
import pilots  # noqa: E402

U = timezone.utc
past = {"2024": {"2024-03-10": 166}, "2025": {"2025-03-10": 15}, "2026": {"2026-03-10": 605}}


def call(counts, today):
    return pilots.bloom_call(counts, past, today)[0]


# bloom call: needs a quarter of the median best week (166 -> 41.5), whatever this small season's own best is
assert call({}, date(2027, 1, 2)) == "quiet"
assert call({"2027-01-01": 12}, date(2027, 1, 2)) == "some"
assert call({"2027-03-01": 60}, date(2027, 3, 2)) == "good"
assert call({"2027-03-01": 100, "2027-03-20": 20}, date(2027, 3, 21)) == "fading"
assert call({"2027-03-01": 60}, date(2027, 3, 8)) == "fading", "a day 7 days back is not in the last 7"
assert pilots.season_year(date(2026, 12, 31)) == pilots.season_year(date(2027, 5, 1)) == 2027
assert sum(pilots.weeks({"2026-12-01": 2, "2027-05-31": 9, "2027-02-01": 3}, 2027)) == 14

# rain: trace is 0, a missing day is counted and takes its normal out too, flags are dropped
r = pilots.add_rain([["2026-10-01", "0.50", "0.10"], ["2026-10-02", "T", "0.10"], ["2026-10-03", "M", "0.10"], ["2026-10-04", "0.10A", "0.10"]])
assert r == {"sum": 0.6, "normal": 0.3, "missing": 1, "last": "2026-10-04"}, r

# cloud hours
h = pilots.expand([{"validTime": "2027-01-03T06:00:00+00:00/PT3H", "value": 40}, {"validTime": "2027-01-03T09:00:00+00:00/P1DT1H", "value": 9},
                   {"validTime": "2027-01-04T10:00:00+00:00/PT1H", "value": None}])
assert len(h) == 28 and h[datetime(2027, 1, 3, 8, tzinfo=U)] == 40
now = datetime(2027, 1, 2, 18, tzinfo=U)
hrs = {now.replace(hour=0) + timedelta(hours=i): 90 for i in range(96)}
for i in (6, 7, 8):  # clear at night: never the answer
    hrs[datetime(2027, 1, 3, i, tzinfo=U)] = 0
for i in (20, 21, 22):
    hrs[datetime(2027, 1, 3, i, tzinfo=U)] = 20
b = pilots.best_spell(hrs, 46.79, -121.74, now)
assert b[0] == datetime(2027, 1, 3, 20, tzinfo=U) and b[2] == 20
assert pilots.best_spell(hrs, 46.79, -121.74, now)[0] > now, "never an hour that is over"

# sunset at Yosemite on Feb 20 (timeanddate-style value about 5:43 PM)
from zoneinfo import ZoneInfo  # noqa: E402
s = pilots.sun_times(37.729, -119.628, date(2027, 2, 20), ZoneInfo("America/Los_Angeles"))[1]
assert (s.hour, abs(s.minute - 43) <= 3) == (17, True), s

with tempfile.TemporaryDirectory() as d:
    bs.SITE, pilots.DIR = d, os.path.join(d, "keep")
    os.makedirs(os.path.join(pilots.DIR, "img"))
    pg = pilots.Pages(bs, now)
    v = pg.cfg["views"][0]
    c = v["cams"][0]
    open(os.path.join(pilots.DIR, "img", "mount-rainier-mountain.jpg"), "wb").write(b"x")
    ok = {"lm": (now - timedelta(minutes=20)).isoformat(), "w": 4, "h": 3}
    assert "20 min old" in pg.figure(v, c, ok, True)[0]
    fig, miss = pg.figure(v, c, {**ok, "lm": (now - timedelta(days=3)).isoformat()}, True)
    assert fig is None and "Not updating" in miss
    assert pg.figure(v, c, {**ok, "bad": "broken"})[0] is None, "a half-sent photo is never shown"
    # farms move on by their own dates
    f = pg.cfg["farms"][0]["farms"][0]
    assert pg.farm_now(f, date(2027, 1, 10)).startswith("Open now") and not pg.farm_now(f, date(2027, 1, 11)).startswith("Open")
    da = pg.cfg["farms"][1]["farms"][2]
    assert pg.farm_now(da, date(2027, 3, 1)) == "Open until April 4, by its own schedule" and "Ended" in pg.farm_now(da, date(2027, 4, 5))
    # every page builds with nothing fetched, and says so
    for v in pg.cfg["views"]:
        pg.view(v, {}, {}, {})
    assert pg.firefall({}, {}, {}).startswith("Not yet")
    for b in pg.cfg["blooms"]:
        assert pg.bloom(b, {}, past, {}, {}).startswith("Unknown")
    for f in pg.cfg["farms"]:
        pg.farm(f)
    assert len(pg.urls) == 11
    # the chart names last season's busiest chart week without a count: it is not the box's best 7 days in a row (605 here)
    split = {"2026": {"2026-03-01": 300, "2026-03-03": 305, "2026-04-20": 7}}
    assert pilots.best_week(split["2026"])[0] == 605
    cap = pg.bars({}, split, 2027).split("<figcaption>")[1]
    assert "Last season: 612, most sightings in the week of March 2.</span>" in cap and "305" not in cap, cap
    assert "Last season: 0 in our record.</span>" in pg.bars({}, {}, 2028), "no week named when last season had none"
    page = open(os.path.join(d, "views", "mount-rainier", "index.html")).read()
    assert "did not load" in page and "has no current photo" in page and "state transportation departments" not in page
    for u in pg.urls:
        t = open(os.path.join(d, u.strip("/"), "index.html")).read()
        assert t.count("<h1") == 1 and "None" not in t.split("</head>")[1].split("<script")[0], u
        assert bs.page_type(u) in ("view", "bloom", "farm")
    evening = pilots.Pages(bs, datetime(2027, 2, 20, 20, tzinfo=U))
    sk = {pilots.nws.key(37.729, -119.628): {"h": {datetime(2027, 2, 20, 0, tzinfo=U) + timedelta(hours=i): 10 for i in range(200)}, "u": "2027-02-20T18:00:00+00:00"}}
    assert evening.firefall({}, sk, {}) == "In the usual window now"
    t = open(os.path.join(d, "views", "yosemite-firefall", "index.html")).read()
    assert t.count("Good chance of a clear sunset") == 6
assert pilots.home_block([]) == "" and "/blooms/" in pilots.home_block(["/blooms/"]) and "/views/" not in pilots.home_block(["/blooms/"])
print("pilots: ok")
