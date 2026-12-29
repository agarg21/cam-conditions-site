#!/usr/bin/env python3
"""Q46 owner check 2026-12-29, the pass-page status box (no network):
a) an old report for the pass (stale_h) must not set a milder headline than a newer, worse report on the road up (Lolo Pass: 'Wet road,
   take care' from Idaho 511's ~25 h old report while MDT had 'Icy Patches' on the way up);
b) an NWS warning over the pass is one line in the box (name and time, linked to the weather part), not a watch, an advisory, one
   for heights the pass is not at, or a backcountry one;
c) 'no closure reported' in the box only where the 'Open?' answer below says exactly that.
d) boards, hubs, nearby lists and camera pages say what the box says (board_status(), stale_tag(), status_note()).
Run after touching stale_worse(), board_status(), stale_tag(), status_note(), status_line(), warn_line() or simple_pass_body()."""
import os
import sys
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import build_site as b  # noqa: E402

TZ = ZoneInfo("America/Los_Angeles")
NOW = datetime(2026, 12, 29, 14, 0, tzinfo=timezone.utc)
fails = 0


def check(what, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(("ok  " if ok else "FAIL") + f" {what}: {got!r}" + ("" if ok else f" (want {want!r})"))


def idaho(road, age_h):
    st = {"road": road, "weather": "", "temp": "", "restrictions": [], "where": "Lolo Pass", "updated": NOW - timedelta(hours=age_h),
          "age_h": age_h}
    if age_h >= b.STALE_HOURS:
        st["stale_h"] = age_h
    return st


def up(word, lv, **kw):
    return dict({"where": "Lolo Pass to Chain Up Area", "dot": "MDT", "own": False, "lv": lv, "word": word, "words": [word], "also": "",
                 "surface": word, "old_h": None, "late_t": None}, **kw)


old_wet, new_wet = idaho("Wet", 25), idaho("Wet", 1)
icy = [up("Icy Patches", "snowice")]
lv = b.classify(old_wet)
check("Lolo's report is 'caution'", lv, "caution")

# a) the headline
check("old report + newer icy road up: icy heads", b.stale_worse(old_wet, lv, icy), ("snowice", "Icy Patches on the road up"))
check("fresh report: the pass's own heads", b.stale_worse(new_wet, lv, icy), None)
check("road-up report old too: the pass's own heads", b.stale_worse(old_wet, lv, [up("Icy Patches", "snowice", old_h=30)]), None)
check("road-up report older than the pass's: the pass's own heads",
      b.stale_worse(old_wet, lv, [up("Icy Patches", "snowice", updated=NOW - timedelta(hours=26))]), None)
check("road-up report newer, with a time: icy heads",
      b.stale_worse(old_wet, lv, [up("Icy Patches", "snowice", updated=NOW - timedelta(hours=2))]), ("snowice", "Icy Patches on the road up"))
check("road up only wet: no change", b.stale_worse(old_wet, lv, [up("Wet", "caution")]), None)
check("road up closed beats icy", b.stale_worse(old_wet, lv, icy + [up("Road Closed", "closed")]), ("closed", "Closed on the road up"))
check("a new crash (hot) is not a road state", b.stale_worse(old_wet, lv, [up("Crash", "unknown", hot=True)]), None)
check("road-up feed not loaded this check (late): the pass's own heads",
      b.stale_worse(old_wet, lv, [up("Icy Patches", "snowice", late_t=NOW - timedelta(hours=30))]), None)
check("one-way closure keeps its direction", b.stale_worse(old_wet, lv, [up("Closed westbound", "closed")]),
      ("closed", "Closed westbound on the road up"))
check("pass already closed: its own closure heads", b.stale_worse(idaho("Closed", 25), "closed", [up("Road Closed", "closed")]), None)
check("old snowy pass, road up icy: no milder, no change", b.stale_worse(idaho("Snow", 25), "snowice", icy), None)
check("long words: plain words", b.stale_worse(old_wet, lv, [up("Snow and ice on the roadway, use extra caution near the summit", "snowice")]),
      ("snowice", "Snow or ice on the road up"))
check("no report at all: nothing to override", b.stale_worse(None, "unknown", icy), None)

line = b.status_line(old_wet, lv, "ID", TZ, "Not reported", nxt=icy, closure=True)
check("box headline", '<span class="status-mark">Icy Patches on the road up</span>' in line, True)
check("box colour follows the headline", 'class="statusline is-snowice"' in line, True)
check("the pass's own old words stay, said as the pass's", "At the pass: Wet road, take care. Official Idaho 511 report" in line, True)
check("still marked old", "(old report)" in line, True)
check("road-up line names where, not 'worse'", "On the road up to the pass: Icy Patches, Lolo Pass to Chain Up Area, MDT" in line, True)
check("no 'Worse on' under its own headline", "Worse on the road up" in line, False)
fresh = b.status_line(new_wet, lv, "ID", TZ, "Not reported", nxt=icy, closure=True)
check("fresh report: unchanged headline", '<span class="status-mark">Wet road, take care</span>' in fresh, True)
check("fresh report: 'Worse on' line kept", "Worse on the road up to the pass: Icy Patches" in fresh, True)
check("fresh report: no 'At the pass' prefix", "At the pass:" in fresh, False)

# c) no closure reported
check("closure: said with the chain words", ": no closure reported; chains not reported" in fresh, True)
check("closure: not without the flag (old layout)", "no closure reported" in b.status_line(new_wet, lv, "ID", TZ, "Not reported", nxt=icy), False)
shut_up = [up("Road Closed", "closed")]
check("closure: not when the road up is closed", "no closure reported" in b.status_line(new_wet, lv, "ID", TZ, "Not reported", nxt=shut_up, closure=True), False)
check("closure: not on a closed pass", "no closure reported" in b.status_line(idaho("Closed", 1), "closed", "ID", TZ, "Not reported", closure=True), False)
check("closure: not with no report", "no closure reported" in b.status_line(None, "unknown", "ID", TZ, None, closure=True), False)
check("closure: not on an 'ask' page (its own line says it)",
      b.status_line(new_wet, lv, "MT", TZ, "Not reported", nxt=icy, ask="Bozeman Pass", closure=True).count("o closure reported"), 1)
check("closure: without chain words", ": no closure reported ·" in b.status_line(new_wet, lv, "ID", TZ, None, closure=True), True)
row = {q: a for q, a, _ in b.next_answers(icy, b.answers(new_wet, lv, "ID")[0])}
check("closure: same as the Open? row", row["Open?"], "No closure reported")
utah = b.status_line({"road": "Dry", "weather": "", "temp": "", "restrictions": [], "where": "x", "updated": NOW}, "clear", "UT", TZ,
                     "Not reported", closure=True)
check("closure: a caveated answer (Utah) is not shortened", "no closure reported" in utah, False)


D = "Idaho 511's road report doesn't mention a closure"
check("closure_sure: report only", b.closure_sure(("Open?", "No closure reported", "MDT's report doesn't mention a closure.")), True)
check("closure_sure: report and a clean list", b.closure_sure(("Open?", "No closure reported",
      f"{D}, and its event list, checked 6:00 AM PST, has no closure on US 12 between Kooskia and the Montana line.")), True)
check("closure_sure: WSDOT 'has none'", b.closure_sure(("Open?", "No closure reported",
      "WSDOT's pass report doesn't mention a closure, and its alert list, checked 6:00 AM PST, has none on I-90.")), True)
check("closure_sure: list did not load", b.closure_sure(("Open?", "No closure reported",
      "WSDOT's pass report doesn't mention a closure. Its list of crashes and closures did not load at this check.")), False)
check("closure_sure: one listed for later", b.closure_sure(("Open?", "No closure reported",
      f"{D}, and its event list, checked 6:00 AM PST, has none on US 12 right now. One is listed for other hours or days, below.")), False)
check("closure_sure: a notice in the agency's words", b.closure_sure(("Open?", "No closure reported",
      "WSDOT\u2019s pass report: \u201cClosure planned Thursday night\u201d.")), False)
check("closure_sure: other answers", b.closure_sure(("Open?", "No closure listed", "x doesn't mention a closure.")), False)
check("closure_sure: none", b.closure_sure(None), False)

ends = dict(new_wet, ends=["US 95 at the end of this road is closed at Lapwai (Idaho 511 event)."])
check("closure: not beside a closure where the road ends", "no closure reported" in b.status_line(ends, lv, "ID", TZ, "Not reported", closure=True), False)

# b) the warning line
def alert(event, hours=10, **kw):
    return {"properties": dict({"event": event, "status": "Actual", "messageType": "Alert", "severity": "Severe",
                                "ends": (NOW + timedelta(hours=hours)).isoformat()}, **kw)}


P = {"elev_ft": 7056}
check("blizzard warning: named, timed, linked", b.warn_line({"alerts": [alert("Blizzard Warning")]}, P, NOW, TZ),
      '<a href="#weather-h">NWS Blizzard Warning until 4 PM</a>')
check("watch: none", b.warn_line({"alerts": [alert("Winter Storm Watch")]}, P, NOW, TZ), "")
check("advisory: none", b.warn_line({"alerts": [alert("Winter Weather Advisory", severity="Moderate")]}, P, NOW, TZ), "")
check("warning above the pass's height: none", b.warn_line({"alerts": [alert("Winter Storm Warning", height=[8000, None])]}, P, NOW, TZ), "")
check("warning down to the pass's height: named", b.warn_line({"alerts": [alert("Winter Storm Warning", height=[7000, None])]}, P, NOW, TZ),
      '<a href="#weather-h">NWS Winter Storm Warning until 4 PM</a>')
check("backcountry avalanche warning: none", b.warn_line({"alerts": [alert("Avalanche Warning", backcountry=True)]}, P, NOW, TZ), "")
check("warning starting in two days: none", b.warn_line({"alerts": [alert("Winter Storm Warning", hours=60,
                                                                               onset=(NOW + timedelta(hours=40)).isoformat())]}, P, NOW, TZ), "")
check("two warnings in one line", b.warn_line({"alerts": [alert("Blizzard Warning"), alert("High Wind Warning", hours=4)]}, P, NOW, TZ).count("Warning"), 2)
# the weather part names 3 alerts; NWS ranks watches and backcountry avalanche warnings as high as a warning and they sort
# first by name, so a Winter Storm Warning 4th in line was dropped from the box (Q46 P3)
crowd = [alert("Avalanche Warning", backcountry=True), alert("High Wind Watch"), alert("Wind Chill Watch"), alert("Winter Storm Warning")]
check("warning 4th behind watches and a backcountry warning: named", b.warn_line({"alerts": crowd}, P, NOW, TZ),
      '<a href="#weather-h">NWS Winter Storm Warning until 4 PM</a>')
check("the weather part still names 3", len(b.alert_words({"alerts": crowd}, NOW, TZ, P["elev_ft"])[0]), 3)
check("no alerts loaded: none", b.warn_line({"alerts": None}, P, NOW, TZ), "")
check("broken bundle: none", b.warn_line({}, {}, NOW, TZ), "")

# d) boards, hubs, nearby lists and camera pages say what the box says (board_status; Q46 P3 2026-12-29)
LOLO = {"slug": "lolo-pass", "name": "Lolo Pass", "route": "US 12", "state": "ID", "lat": 46.63, "lon": -114.58, "tz": "America/Los_Angeles"}
q, bst, blv = b.board_status(LOLO, old_wet, lv, icy)
check("board: icy road up heads the row", (blv, b.status_label(bst, blv, "ID")), ("snowice", "Icy Patches on the road up"))
check("board: the pass's own report is untouched", "up_own" in old_wet or old_wet.get("label"), None)
check("board: old-report tag names the pass's own words", b.stale_tag(bst),
      '<span class="pass-row__stale">At the pass: Wet road, take care (old report: 25 hours old)</span>')
check("board: own words in the tag", "At the pass: " + b.e(b.status_label(old_wet, lv, "ID")) in b.stale_tag(bst), True)
check("nearby/camera note names the pass's own words", b.status_note(bst, TZ).startswith("at the pass: " + b.status_label(old_wet, lv, "ID") + " (old report: 25"), True)
check("board: road-up tag not repeated under the same words", b.next_tag(icy, bst, blv, "ID"), "")
check("board: fresh report unchanged", b.board_status(LOLO, new_wet, lv, icy), (LOLO, new_wet, lv))
check("board: old report, nothing worse up: unchanged (old tag as before)",
      b.stale_tag(b.board_status(LOLO, old_wet, lv, [up("Wet", "caution")])[1]), '<span class="pass-row__stale">Old report: 25 hours old</span>')
check("board: not loaded stays not loaded", b.board_status(LOLO, b.NotLoaded(), "unknown", icy)[2], "unknown")
check("board: no report stays", b.board_status(LOLO, None, "unknown", icy), (LOLO, None, "unknown"))
near = b.related_html(dict(LOLO, slug="lost-trail-pass", name="Lost Trail Pass", lat=45.69, lon=-113.94), [(q, bst, blv)])
check("nearby list: icy label, own old words in the note", ("Icy Patches on the road up" in near, "At the pass: Wet" in near, "is-snow" in near or b.LEVELS["snowice"][0] in near), (True, True, True))

# e) daylight rescore 12-29: the box gives a fresh report's age beside the photo's; the page JS keeps it true (data-ago)
aged = b.status_line(idaho("Wet", 4.5), lv, "ID", TZ, "Not reported", closure=True)
check("age: fresh report's age in the box", ' (<span data-ago="' in aged and ">4 hours ago</span>)" in aged, True)
check("age: under an hour", ">under an hour ago</span>" in b.status_line(idaho("Wet", 0.3), lv, "ID", TZ, "Not reported"), True)
check("age: 1 hour, singular", ">1 hour ago</span>" in b.status_line(idaho("Wet", 1.2), lv, "ID", TZ, "Not reported"), True)
check("age: an old report keeps '(old report)', no 'hours ago'", ("data-ago" in line, "(old report)" in line), (False, True))
check("age: no report, no age", "data-ago" in b.status_line(None, "unknown", "ID", TZ, None), False)
check("age: the fold's words are the box's", b.ago_text(4.5), "4 hours ago")

# f) a reading the model is unsure of gets no caption ('can't tell' under every clear daylight photo read as broken)
PASS = {"slug": "lookout-pass", "lat": 47.457, "lon": -115.697}
DAY = datetime(2026, 12, 29, 18, 5, tzinfo=timezone.utc)
cams = [{"cam": 2, "title": "looking west"}, {"cam": 3, "title": "roadway"}]
rows = [{"c": 2, "_t": DAY - timedelta(minutes=2), "s": "bare", "k": 0.1, "u": "ok"},
        {"c": 3, "_t": DAY - timedelta(minutes=2), "s": "bare", "k": 0.99, "u": "ok"}]
caps = b.webcam_caps(dict(PASS, read_cams=[0, 1]), rows, cams, DAY, TZ, {})
check("caption: unsure reading says nothing", 2 in caps, False)
check("caption: sure reading kept", caps.get(3), "Our reading at 10:03 AM: bare lanes")
rows = [dict(r, t=r["_t"].isoformat()) for r in rows]
_, rc = b.camread_html(dict(PASS, read_cams=[2, 3]), rows, cams, DAY, TZ, "")
NIGHT = datetime(2026, 12, 29, 2, 0, tzinfo=timezone.utc)
dusk = [dict(r, _t=NIGHT - timedelta(minutes=20), t=(NIGHT - timedelta(minutes=20)).isoformat()) for r in rows]
check("dark: an unsure reading still gives 'Too dark'", b.webcam_caps(dict(PASS, read_cams=[0, 1]), dusk, cams, NIGHT, TZ, {}).get(2),
      "Too dark for our reading")
check("dark: read camera, unsure reading, 'Too dark'", b.camread_html(dict(PASS, read_cams=[2, 3]), dusk, cams, NIGHT, TZ, "")[1].get(2),
      "Too dark for our reading")
y = idaho("Wet", 11)
y["updated"] = datetime(2026, 12, 29, 5, 58, tzinfo=timezone.utc)  # 9:58 PM PST Dec 28, read 11 h later
check("age: a fresh report from yesterday keeps its day and age", ", Dec 28 (<span data-ago=" in b.status_line(y, lv, "ID", TZ, None), True)
check("notes no longer promise a 'can't tell' caption", "can’t tell” unless" in open(b.__file__).read(), False)
check("read camera: unsure reading says nothing", (2 in rc, rc.get(3)), (False, "Our reading at 10:03 AM: bare lanes"))

print("FAIL" if fails else "all ok", f"({fails} failed)" if fails else "")
sys.exit(1 if fails else 0)
