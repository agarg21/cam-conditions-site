#!/usr/bin/env python3
"""The home board's line for a Midwest hub (midwest_home_note(); no network): ': no current report' when the hub has none, naming
whose copy stopped since when, as the hub does: Iowa DOT's copy (Kansas, last read 2026-12-23 19:31Z; live 2027-01-01 still under
the plain link 'Statewide road conditions from KDOT'; never 'KDOT stopped') or IDOT's own map data (Illinois, its edit time);
never our own read time (Missouri); nothing while any report is current. `python3 tests/hub_home_line.py _site` also reads a
built home page. Run it after touching midwest_home_note() or the home board's Midwest hub lines."""
import os
import sys
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
import build_site as b  # noqa: E402
import midwest as m  # noqa: E402

bad = 0


def check(got, want, what):
    global bad
    if got != want:
        bad += 1
        print(f"WRONG {what}: got {got!r}, want {want!r}")


def att(head, read, status="ACTIVE-CURRENT", route="I-70"):
    return {"attributes": {"ROUTE_NAME": route, "SEGMENT_NAME": f"{route}, between A and B", "HEADLINE": head,
                           "DESCRIPTION": head, "REPORT_UPDATED": read, "FMEDATA_READ": read, "STATUS": status,
                           "SOURCE": "Kansas DOT"}}


last = datetime(2026, 12, 23, 19, 31, tzinfo=timezone.utc)  # Iowa DOT's newest read of Kansas, live
ms = int(last.timestamp() * 1000)
d = m.slim({"features": [att("Road Closed", ms), att("Icy Spots", ms, route="I-135"), att(None, None, "INACTIVE-STALE")]})

# Live 2027-01-01 16:11Z: the copy 9 days old, the hub 'No current KDOT report in Iowa DOT's copy', the home link said nothing.
# Review P2: the note names Iowa DOT's copy (KDOT's own kandrive.gov may be current), as the hub does.
now = datetime(2027, 1, 1, 16, 11, tzinfo=timezone.utc)
sw = m.statewide(d, "KS", now)
check((sw["stalled"], sw["reports"]), (True, 0), "fixture: Kansas copy stalled")
note = b.midwest_home_note(sw, "KS", now)
check(note, ": no current report (Iowa DOT’s copy not updated since 1:31 PM CST, Dec 23)", "stalled copy: Iowa DOT's copy, since")
check("KDOT" in note, False, "never says KDOT stopped reporting")

fresh = m.statewide(d, "KS", last + timedelta(minutes=5))
check(fresh["reports"], 2, "fixture: fresh copy has reports")
check(b.midwest_home_note(fresh, "KS", last + timedelta(minutes=5)), "", "a current report: the link alone, as before")
check(b.midwest_home_note(fresh, "KS", last + timedelta(hours=2)), "", "a copy read 2 h ago: not stalled, nothing added")

same_day = m.statewide(d, "KS", last + timedelta(hours=4))
check(b.midwest_home_note(same_day, "KS", last + timedelta(hours=4)),
      ": no current report (Iowa DOT’s copy not updated since 1:31 PM CST)", "stalled the same day (Central time): the time alone")

# No row with a read time but the copy itself not stalled: no report, and no 'since' (no one time to name)
blank = {"reports": 0, "stalled": False, "read": last.isoformat(), "total": 5}
check(b.midwest_home_note(blank, "KS", now), ": no current report", "no current row, copy not stalled: no 'since'")
check(b.midwest_home_note({**sw, "read": "not a time"}, "KS", now), ": no current report", "unreadable time: no 'since', no error")


# Illinois (OWNER D53, 'via' + meta_file): IDOT's own layer; statewide()'s 'stale' rule (3 h) empties the hub, and the layer's
# own edit time is the 'since', as the hub's 'IDOT has not updated its road-conditions map data since ...'
def il(name, cond):
    return {"attributes": {"DIST": "7", "WrcMntSectionName": name, "COUNTY_NAM": "X", "Condition": cond}}


ild = m.slim({"features": [il("I 57 - EFFINGHAM (EFFINGHAM)", "Partly Covered with ice or snow"),
                           il("I 70 - EFFINGHAM (EFFINGHAM)", "Clear")]})
t0 = datetime(2027, 1, 1, 13, 2, tzinfo=timezone.utc)
ok = m.statewide(ild, "IL", t0 + timedelta(minutes=20), t0.isoformat())
check(b.midwest_home_note(ok, "IL", t0 + timedelta(minutes=20)), "", "IDOT layer current: nothing added")
old = m.statewide(ild, "IL", now, t0.isoformat())
check(old["reports"], 0, "fixture: IDOT layer 3 h+ old")
check(b.midwest_home_note(old, "IL", now), ": no current report (IDOT’s map data not updated since 7:02 AM CST)",
      "IDOT's layer stale: since its own last edit")
nt = m.statewide(ild, "IL", now, None)
check(b.midwest_home_note(nt, "IL", now), ": no current report", "IDOT's layer time missing: no 'since'")

# Missouri ('via', no meta_file): its read time is ours, never an agency's 'since' (review P3)
check(b.midwest_home_note({"reports": 0, "stalled": False, "read": now.isoformat(), "total": 9}, "MO", now),
      ": no current report", "MoDOT: our own read time is never a 'since'")
check(b.midwest_home_note(None, "KS", now), "", "no hub answer: nothing (the line is not built then)")

# A built site (python3 tests/hub_home_line.py _site): the note sits right after its hub's link, nowhere else
if len(sys.argv) > 1:
    import re
    home = open(os.path.join(sys.argv[1], "index.html"), encoding="utf-8").read()
    lines = re.findall(r'<p class="board__cams"><a href="/states/([a-z-]+)/">Statewide road conditions from [^<]+</a>([^<]*)</p>', home)
    check(len(lines) >= 6, True, f"built home: the Midwest hub lines ({len(lines)})")
    for slug, tail in lines:
        check(tail in ("",) or tail.startswith(": no current report"), True, f"built home: {slug} line tail {tail!r}")
    print("built home notes:", [(s, t) for s, t in lines if t])

print("hub_home_line:", "all right" if not bad else f"{bad} wrong")
sys.exit(1 if bad else 0)
