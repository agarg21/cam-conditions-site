#!/usr/bin/env python3
"""A summit camera stuck on one picture never leads its pass page (2026-12-28: UDOT's Solitude camera kept sending one night
photo stamped 12/17 and led Big Cottonwood Canyon's page, greyed, 'at least 57 h old', in daylight, while Silver Fork's current
image sat below the forecast). From STUCK_LEAD_H hours old (agency time, or since when it sends the same photo) and only while
another camera of the pass is current: the note takes its place, says since when, links the agency's newest image; a D37b copy
keeps its own note (no network); the daylight view leaves out the stuck photo itself (same_stuck_photo). Run after touching stuck_lead(), stuck_note(), same_stuck_photo() or the webcam template's lead."""
import os
import sys
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import build_site as b  # noqa: E402

TZ = ZoneInfo("America/Denver")
NOW = datetime(2026, 12, 28, 0, 8, tzinfo=timezone.utc)
fails = 0


def check(what, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "FAIL") + f" {what}: {got!r}" + ("" if ok else f" (want {want!r})"))


def cam(i, since=None, lm=None, **kw):
    c = {"pass": "big-cottonwood-canyon", "cam": i, "title": f"cam {i}", "url": f"https://example.org/{i}"}
    if since:
        c["since"] = (NOW - since).isoformat()
    if lm:
        c["lm"] = (NOW - lm).isoformat()
    return dict(c, **kw)


fresh = cam(1)  # UDOT: no image time, a new photo this check
frozen = cam(0, since=timedelta(hours=57, minutes=34))
t, exact = b.stuck_lead(frozen, [fresh], NOW)
check("57 h same photo, fresh camera below: stuck", (t, exact), (NOW - timedelta(hours=57, minutes=34), False))
check("5 h same photo: still leads", b.stuck_lead(cam(0, since=timedelta(hours=5)), [fresh], NOW), None)
check("exactly 6 h: stuck", bool(b.stuck_lead(cam(0, since=timedelta(hours=6)), [fresh], NOW)), True)
check("agency time 8 h old: stuck", b.stuck_lead(cam(0, lm=timedelta(hours=8)), [fresh], NOW)[1], True)
check("every other camera old too: still leads", b.stuck_lead(frozen, [cam(1, since=timedelta(hours=2))], NOW), None)
check("no other camera: still leads", b.stuck_lead(frozen, [], NOW), None)
check("other camera only a D37b copy: still leads", b.stuck_lead(frozen, [cam(1, stale_t=NOW.isoformat())], NOW), None)
check("lead is a D37b copy: its own note", b.stuck_lead(cam(0, since=timedelta(hours=9), stale_t=NOW.isoformat()), [fresh], NOW), None)
check("no lead: nothing", b.stuck_lead(None, [fresh], NOW), None)
check("current lead: nothing", b.stuck_lead(cam(0), [fresh], NOW), None)

note = b.stuck_note((t, exact), "summit", "UDOT", "https://www.udottraffic.utah.gov/map/Cctv/179390", TZ, NOW, 1)
check("note: since when, with the day", "UDOT’s summit camera has sent us the same picture since 7:34 AM MST, Dec 25, so we don’t show it" in note, True)
check("note: one other camera", "the camera below is newer." in note, True)
check("note: links the newest image", 'href="https://www.udottraffic.utah.gov/map/Cctv/179390"' in note and "See UDOT’s newest summit image" in note, True)
lm_note = b.stuck_note((NOW - timedelta(hours=7), True), "Lebec", "Caltrans", "https://example.org/0", TZ, NOW, 3)
check("note: agency time, same day, place name", "Caltrans’s Lebec camera’s newest image is from 10:08 AM MST, so" in lm_note, True)
check("note: several other cameras", "a newer camera is below." in lm_note, True)
check("note: escaped", "<script" not in b.stuck_note((t, exact), "<script>", "UDOT", "x", TZ, NOW), True)

# the 'last daylight view' is the stuck photo itself: left out, with or without the agency's image time (P3 on 45705eb)
lm_stuck = (NOW - timedelta(hours=7), True)
check("daylight = agency-timed stuck photo: left out", b.same_stuck_photo(lm_stuck, ("/d.jpg", 640, 360, NOW - timedelta(hours=7), True)), True)
check("daylight older than agency-timed stuck photo: shown", b.same_stuck_photo(lm_stuck, ("/d.jpg", 640, 360, NOW - timedelta(hours=9), True)), False)
check("daylight copied after we first got the same photo: left out", b.same_stuck_photo((t, False), ("/d.jpg", 640, 360, NOW - timedelta(hours=30), False)), True)
check("daylight copied before the photo froze: shown", b.same_stuck_photo((t, False), ("/d.jpg", 640, 360, NOW - timedelta(hours=60), False)), False)
check("not stuck: daylight shown", b.same_stuck_photo(None, ("/d.jpg", 640, 360, NOW, True)), False)
check("stuck, no daylight copy: nothing to leave out", b.same_stuck_photo(lm_stuck, None), False)

print("all right" if not fails else f"{fails} wrong")
sys.exit(1 if fails else 0)
