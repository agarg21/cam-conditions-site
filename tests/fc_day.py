#!/usr/bin/env python3
"""The pass page's NWS forecast names a day with its date when the name alone could mean the wrong day (live 2026-12-28 at
Little Cottonwood, read Sunday 11 PM MST: 'Most new snow in this forecast: 7 to 11 inches Saturday.' over a list running
Tonight ... Saturday, Saturday Night, Sunday, a week out). fc_day(): list rows from 6 days out, the peak line for every period
after the big cells; names stay as NWS wrote them; a period with no start time keeps its name. No network.
Run after touching fc_day() or forecast_html()."""
import html
import os
import re
import sys
from datetime import datetime, timedelta

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import build_site as b  # noqa: E402

fails = 0


def check(what, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "FAIL") + f" {what}: {got!r}" + ("" if ok else f" (want {want!r})"))


def week(snow=None, start="2026-12-27T18:00:00-07:00", names=None):
    """14 NWS periods from Sunday 6 PM MST (Tonight ... Sunday), as on 2026-12-28 at Alta; snow = {index: 'a to b'}."""
    t0 = datetime.fromisoformat(start)
    names = names or ["Tonight", "Monday", "Monday Night", "Tuesday", "Tuesday Night", "Wednesday", "Wednesday Night",
                      "Thursday", "Thursday Night", "New Year's Day", "Friday Night", "Saturday", "Saturday Night", "Sunday"]
    out = []
    for i, n in enumerate(names):
        st = t0 + timedelta(hours=12 * i)
        amt = (snow or {}).get(i)
        out.append({"name": n, "startTime": st.isoformat(), "endTime": (st + timedelta(hours=12)).isoformat(),
                    "isDaytime": "Night" not in n and n != "Tonight", "temperature": 20, "temperatureUnit": "F",
                    "shortForecast": "Snow" if amt else "Partly Sunny",
                    "detailedForecast": f"Snow. New snow accumulation of {amt} inches possible." if amt else "Partly sunny."})
    return out


def peak(h):
    m = re.search(r'<p class="forecast__peak">(.*?)</p>', h)
    return m.group(1) if m else None


def rows(h):
    return [html.unescape(x) for x in re.findall(r'<li><span class="forecast__name">(.*?)</span>', h)]


# 2026-12-28 at Alta: heaviest period Saturday (index 11), 6 days after Sunday night.
p = week({5: "1 to 3", 6: "3 to 5", 7: "2 to 4", 10: "3 to 7", 11: "7 to 11", 12: "3 to 5"})
h = b.forecast_html(p)
check("peak names Saturday with its date", peak(h), "Most new snow in this forecast: 7 to 11 inches Saturday, Jan 2.")
r = rows(h)
check("rows 1-5 days out keep NWS's names", r[:7], ["Tuesday Night", "Wednesday", "Wednesday Night", "Thursday", "Thursday Night",
                                                   "New Year's Day", "Friday Night"])
check("rows from 6 days out carry the date", r[7:], ["Saturday, Jan 2", "Saturday Night, Jan 2", "Sunday, Jan 3"])
check("big cells unchanged", re.findall(r'<div class="forecast__name">(.*?)</div>', h), ["Tonight", "Monday", "Monday Night", "Tuesday"])

# Peak in a period 3 days out: dated in the peak line, not in its row.
h = b.forecast_html(week({7: "4 to 8"}))
check("peak 3 days out dated", peak(h), "Most new snow in this forecast: 4 to 8 inches Thursday, Dec 31.")
check("its row keeps the name", rows(h)[3], "Thursday")

# Peak in the big cells: tonight keeps its name; tomorrow too (1 day out).
check("peak tonight", peak(b.forecast_html(week({0: "2 to 4"}))), "Most new snow in this forecast: 2 to 4 inches Tonight.")
check("peak tomorrow", peak(b.forecast_html(week({1: "2 to 4"}))), "Most new snow in this forecast: 2 to 4 inches Monday.")

# Two equal peaks: both dated.
check("two equal peaks", peak(b.forecast_html(week({7: "3 to 5", 11: "3 to 5"}))),
      "Most new snow in this forecast: 3 to 5 inches each: Thursday, Dec 31, and Saturday, Jan 2.")
check("two equal peaks, first undated", peak(b.forecast_html(week({0: "1 to 2", 1: "1 to 2"}))),
      "Most new snow in this forecast: 1 to 2 inches each, Tonight and Monday.")

# Peak 2 days out (Tuesday, a big cell): dated in the peak line, not in its cell.
h = b.forecast_html(week({3: "2 to 4"}))
check("peak 2 days out dated", peak(h), "Most new snow in this forecast: 2 to 4 inches Tuesday, Dec 29.")
check("its cell keeps the name", re.findall(r'<div class="forecast__name">(.*?)</div>', h)[3], "Tuesday")

# Different offsets (a DST change inside the week): each period keeps its own local date.
check("own offset", b.fc_day({"name": "Sunday", "startTime": "2027-03-14T06:00:00-06:00"}, {"startTime": "2027-03-08T06:00:00-07:00"}), "Sunday, Mar 14")
check("first without startTime", b.fc_day({"name": "Saturday", "startTime": "2027-01-02T06:00:00-07:00"}, {"name": "Tonight"}), "Saturday")

# Morning list (Today ... Saturday Night, read Sunday morning): only Saturday and Saturday Night are 6 days out.
mn = ["Today", "Tonight", "Monday", "Monday Night", "Tuesday", "Tuesday Night", "Wednesday", "Wednesday Night", "Thursday",
      "Thursday Night", "Friday", "Friday Night", "Saturday", "Saturday Night"]
h = b.forecast_html(week(start="2026-12-27T06:00:00-07:00", names=mn))
check("morning list: rows dated only 6+ days out", rows(h), ["Tuesday", "Tuesday Night", "Wednesday",
      "Wednesday Night", "Thursday", "Thursday Night", "Friday", "Friday Night", "Saturday, Jan 2", "Saturday Night, Jan 2"])

# The date is the period's own local date, not UTC's (Saturday 6 AM MST = 13:00Z; Saturday 6 PM MST = Sunday 01:00Z).
x = {"name": "Saturday Night", "startTime": "2027-01-02T18:00:00-07:00"}
check("local date of a night period", b.fc_day(x, {"startTime": "2026-12-27T18:00:00-07:00"}), "Saturday Night, Jan 2")

# No start time (older saved answers): the name alone, no error.
check("no startTime", b.fc_day({"name": "Saturday"}, {"name": "Tonight"}), "Saturday")
check("bad startTime", b.fc_day({"name": "Saturday", "startTime": "soon"}, {"startTime": "2026-12-27T18:00:00-07:00"}), "Saturday")

print("all right" if not fails else f"{fails} FAILED")
sys.exit(1 if fails else 0)
