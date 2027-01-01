#!/usr/bin/env python3
"""Q47 Reports section (OWNER D65): hidden unless CN_REPORTS=1, and every figure from the month report files (no network).

Off (the normal build): reports_page.write() writes nothing and returns no URL, and the footer has no Reports link.
On: /reports/, the December page and its CSV; the figures are the JSON's (made-up data checks the counting rules: a closure
miles from the pass on the same highway is left out, a config leave_out is named with its reason, hours without a report count
neither way). Run it after touching scripts/reports_page.py, config/reports.json or the reports lines in build_site.py.
"""
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.join(HERE, "..", "scripts")
sys.path.insert(0, SCRIPTS)
os.environ.pop("CN_REPORTS", None)
import reports_page as r  # noqa: E402

bad = 0


def check(ok, what):
    global bad
    if not ok:
        bad += 1
        print("WRONG", what)


def run(code, flag):
    env = dict(os.environ)
    env.pop("CN_REPORTS", None)
    if flag:
        env["CN_REPORTS"] = "1"
    return subprocess.run([sys.executable, "-c", code], cwd=SCRIPTS, env=env, capture_output=True, text=True)


PROBE = """
import sys, os, json
import build_site as b, reports_page as r
d = sys.argv[1] if len(sys.argv) > 1 else None
"""

# 1. Off: nothing written, no URL, no footer link, and page_type knows nothing to send.
with tempfile.TemporaryDirectory() as td:
    check(r.on() is False, "flag is off by default")
    check(r.write(td, lambda *a: "", "", lambda x: "", {}) == [], "off: write() returns no URL")
    check(os.listdir(td) == [], "off: write() creates no file")
    p = run("import build_site as b; print('/reports/' in b.FOOT)", False)
    check(p.stdout.strip() == "False", f"off: footer has no Reports link ({p.stdout.strip()} {p.stderr[-300:]})")

# 2. On: the real December files.
with tempfile.TemporaryDirectory() as td:
    code = ("import build_site as b, reports_page as r, json; "
            f"print(json.dumps([r.write({td!r}, b.head, b.FOOT, b.crumbs_html, b.STATE_NAMES), '/reports/' in b.FOOT]))")
    p = run(code, True)
    try:
        urls, foot = json.loads(p.stdout.strip().splitlines()[-1])
    except Exception:
        urls, foot = [], False
        print(p.stderr[-800:])
    cfg = r.load_config()
    check(urls == ["/reports/", f"/reports/{cfg['slug']}/"], f"on: urls {urls}")
    check(foot, "on: footer links Reports")
    page = os.path.join(td, "reports", cfg["slug"], "index.html")
    check(os.path.exists(page) and os.path.exists(os.path.join(td, "reports", "index.html")), "on: both pages")
    csv_p = os.path.join(td, "reports", cfg["slug"], f"{cfg['slug']}.csv")
    data = json.load(open(os.path.join(r.ROOT, cfg["data"])))
    check(os.path.exists(csv_p) and len(open(csv_p).read().strip().splitlines()) == len(data) + 1, "on: CSV has every pass")
    html = open(page).read() if os.path.exists(page) else ""
    f = r.figures(data, cfg, open(os.path.join(r.ROOT, cfg["data"][:-5] + ".md")).read(), {
        "WA": "Washington", "OR": "Oregon", "CA": "California", "ID": "Idaho", "MT": "Montana", "WY": "Wyoming", "UT": "Utah"})
    check(f"What {len(f['full'])} mountain passes" in html, "title counts the full-month passes")
    mc = f["most_closed"]
    check(f"about {round(data[mc]['hours']['closed'])} hours over" in html, "lead hours = the JSON's closed hours")
    check(all(r.MILES_AWAY.search(" ".join(c["said"])) is None for c in f["kept"]), "no miles-away closure in the table")
    check(all(x["why"] in html for x in cfg.get("leave_out", [])) and
          ("closures left out" in html) == (len(cfg.get("leave_out", [])) > 1), "the config's left-out closures are named with their reasons")
    check("teton-pass" not in f["full"] and "logan-canyon" not in f["full"], "no-report and late-start passes left out")
    check("<script" not in html.split("</main>")[0].split("<main", 1)[1], "no script in the report body")

# 2b. On, but the report cannot be shown (month data and config disagree, or a file is missing): no footer link to a
# /reports/ page that is never written (P3 2026-12-30: the footer linked /reports/ while write() was skipped -> 404).
with tempfile.TemporaryDirectory() as td:
    os.makedirs(os.path.join(td, "config"))
    real_cfg = r.load_config()
    with open(os.path.join(td, "config", "reports.json"), "w") as fh:
        json.dump(dict(real_cfg, data="docs/research/no-such-month.json"), fh)
    out = os.path.join(td, "site")
    os.makedirs(out)
    code = ("import reports_page as r, json; " f"r.ROOT = {td!r}; "
            "import build_site as b\n"
            "try:\n    urls = r.write(" f"{out!r}" ", b.head, b.FOOT, b.crumbs_html, b.STATE_NAMES)\n"
            "except Exception:\n    urls = 'raised'\n"
            "print(json.dumps(['/reports/' in b.FOOT, urls]))")
    p = run(code, True)
    try:
        foot, urls = json.loads(p.stdout.strip().splitlines()[-1])
    except Exception:
        foot, urls = True, None
        print(p.stderr[-800:])
    check(foot is False, "on but the report fails: footer has no Reports link")
    check(urls == "raised" and os.listdir(out) == [], f"on but the report fails: nothing written ({urls})")
    check("reports section skipped, no footer link" in p.stdout, "the skip is said in the build log")
    # the other way a report is refused: a leave_out line that is not a full UTC minute (ValueError)
    with open(os.path.join(td, "config", "reports.json"), "w") as fh:
        json.dump(dict(real_cfg, leave_out=[{"pass": "x", "from": "2026-12-21T1", "why": "bad"}]), fh)
    p = run("import reports_page as r; " f"r.ROOT = {td!r}; " "import build_site as b; print('/reports/' in b.FOOT)", True)
    check(p.stdout.strip().splitlines()[-1:] == ["False"] and "ValueError" in p.stdout,
          f"on but leave_out refused: footer has no Reports link ({p.stdout[-200:]} {p.stderr[-300:]})")
    os.environ["CN_REPORTS"] = "1"
    try:
        check(r.ready({"WA": "Washington", "OR": "Oregon", "CA": "California", "ID": "Idaho",
                                    "MT": "Montana", "WY": "Wyoming", "UT": "Utah"}) is True, "on: the real report is ready")
    finally:
        os.environ.pop("CN_REPORTS", None)
    check(r.ready({}) is False, "off: never ready")

# 3. Made-up data: the counting rules.
mk = lambda st, h, closures=(), first="2026-12-01T00:15:00+00:00": {  # noqa: E731
    "name": f"{st} Pass (X-1)", "route": "X-1", "state": st, "first": first, "checks": 100, "episodes": {},
    "hours": h, "closures": list(closures)}
cl = lambda a, b, hours, said: {"from": a, "last_seen": b, "hours": hours, "said": said}  # noqa: E731
fake = {
    "a": mk("WA", {"seen": 100, "snowice": 45, "unknown": 10, "closed": 3}, [
        cl("2026-12-05T10:00:00+00:00", "2026-12-05T13:00:00+00:00", 3.0, ["Closed eastbound"])]),
    "b": mk("OR", {"seen": 100, "snowice": 20, "closed": 1}, [
        cl("2026-12-06T10:00:00+00:00", "2026-12-06T11:00:00+00:00", 1.0, ["X-1 closed southbound 17 mi south of B Pass"])]),
    "c": mk("OR", {"seen": 100, "snowice": 90, "must": 40}, [
        cl("2026-12-07T10:00:00+00:00", "2026-12-07T15:00:00+00:00", 5.0, ["Closed"])]),
    "late": mk("UT", {"seen": 20, "snowice": 20}, first="2026-12-25T00:00:00+00:00"),
    "dark": mk("WY", {"seen": 100, "unknown": 100}),
}
cfg = {"month": "2026-12", "slug": "x", "leave_out": [{"pass": "c", "from": "2026-12-07T10:00", "why": "place unsure"}]}
names = {"WA": "Washington", "OR": "Oregon", "UT": "Utah", "WY": "Wyoming"}
f = r.figures(fake, cfg, "", names)
check(sorted(f["full"]) == ["a", "b", "c"], f"full month: {sorted(f['full'])}")
check(abs(f["shares"]["a"] - 0.5) < 1e-9, "hours without a report count neither way (45 of 90)")
check([c["slug"] for c in f["kept"]] == ["a"], "kept: only the closure at the pass")
check([c["slug"] for c in f["away"]] == ["b"], "miles away: b")
check([c["slug"] for c in f["held"]] == ["c"] and f["held"][0]["why"] == "place unsure", "held: c with its reason")
check(f["most_closed"] == "a", "most closed = a pass whose every closure was at the pass")
check(r.direction(["Closed eastbound"]) == " eastbound" and r.direction(["Closed", "Closed eastbound"]) == "", "direction")
check(f["over"] == ["c"], "over 80%")
body = r.page_body(cfg, f, names, lambda x: "")
check("Washington" in body and "Utah" not in body.split("How we counted")[0], "states named are the full-month ones")
check("Oregon 2" not in body and "cameras fill the gap" not in body, "no age section without the .md table")
check(r.md_meta("Made x by scripts/month_report.py, 2026-12-01 to 2026-12-29 (UTC days).\nCalendar hours in the window: 696.\n"
                "## Age of the official report\n\n| state | n | median |\n|---|---:|---:|\n| OR | 5 | 2.4 |\n\n## Next")
      == {"days": ("2026-12-01", "2026-12-29"), "calendar_h": 696, "made": None, "age": {"OR": 2.4}, "window": None}, "md_meta")
# A file with a 'Window (UTC)' line (Pacific month, 2027-01-01) ends there, and the page says it in Pacific time.
mw = r.md_meta("Made 2027-01-01 15:00Z by scripts/month_report.py, 2026-12-01 to 2027-01-01 (UTC days).\n"
               "Window (UTC): 2026-12-01T08:00Z to 2027-01-01T08:00Z (the calendar month in Pacific time).\nCalendar hours in the window: 744.\n")
check(mw["window"] == ("2026-12-01T08:00:00+00:00", "2027-01-01T08:00:00+00:00"), f"window line {mw}")
check(r.window_end(mw).isoformat() == "2027-01-01T08:00:00+00:00", f"window end {r.window_end(mw)}")
mw2 = r.md_meta("Made 2026-12-16 03:00Z by scripts/month_report.py, 2026-12-01 to 2026-12-16 (UTC days).\n"
                "Window (UTC): 2026-12-01T08:00Z to 2027-01-01T08:00Z (the calendar month in Pacific time; read UTC day files x).\n")
check(r.window_end(mw2).isoformat() == "2026-12-16T03:00:00+00:00", "a mid-month run ends when it was made")
# The window ends when the .md was made (a mid-day run), else at the end of its last UTC day.
m = r.md_meta("Made 2026-12-29 16:17Z by scripts/month_report.py, 2026-12-01 to 2026-12-29 (UTC days).")
check(r.window_end(m).isoformat() == "2026-12-29T16:17:00+00:00", "window ends at the made time")
m = r.md_meta("Made 2027-01-01 09:00Z by scripts/month_report.py, 2026-12-01 to 2026-12-31 (UTC days).")
check(r.window_end(m).isoformat() == "2027-01-01T00:00:00+00:00", "a later run ends the window at the month's end")
# Passes whose closed hours mix in other places get no figure of their own, on the page and in the CSV.
check(r.at_pass_closed(cfg, "b", fake["b"]) is None and r.at_pass_closed(cfg, "c", fake["c"]) is None
      and r.at_pass_closed(cfg, "a", fake["a"]) == 3, "at_pass_closed")
rows = r.csv_text(fake, cfg).splitlines()
col = r.CSV_COLS.index("closed_h_at_pass")
got = {x.split(",")[0]: x.split(",")[col] for x in rows[1:]}
check(got["WA Pass"] == "3" and got["OR Pass"] == "", f"CSV at-pass hours {got}")
check("elsewhere too" in body, "full table says 'elsewhere too' for mixed passes")
check("Not counted:" in body and "checked only from Dec 25" in body and "no official report most of the time" in body,
      "passes left out are named with the reason")
# month_report.py marks closures "away" (2026-12-29): the pass's 'closed' hours are then its own, 'closed_away' the rest.
new = dict(fake, b=dict(fake["b"], name="B Pass (X-1)", hours={"seen": 100, "snowice": 20, "closed": 2, "closed_away": 1}, closures=[
    dict(cl("2026-12-06T10:00:00+00:00", "2026-12-06T11:00:00+00:00", 1.0, ["X-1 closed southbound 17 mi south of B Pass"]), away=True),
    dict(cl("2026-12-08T10:00:00+00:00", "2026-12-08T12:00:00+00:00", 2.0, ["Closed"]), away=False)]))
f2 = r.figures(new, cfg, "", names)
check(r.at_pass_closed(cfg, "b", new["b"]) == 2, "marked file: the pass's own closed hours stand")
check([c["slug"] for c in f2["away"]] == ["b"] and sorted(c["slug"] for c in f2["kept"]) == ["a", "b"], "marked: away v kept")
check(f2["most_closed"] == "a", "most closed among at-pass hours (a 3 h > b 2 h)")
rows2 = {x.split(",")[0]: x.split(",") for x in r.csv_text(new, cfg).splitlines()[1:]}
c_at, c_away = r.CSV_COLS.index("closed_h_at_pass"), r.CSV_COLS.index("closed_h_miles_away")
check(rows2["B Pass"][c_at] == "2" and rows2["B Pass"][c_away] == "1", f"CSV b: at pass 2, miles away 1 {rows2['B Pass']}")
check(not r.is_away({"said": ["X-1 closed 17 mi south of B Pass"], "away": False}) and r.is_away({"said": ["Closed"], "away": True}),
      "the mark wins over the words")
cfg0 = dict(cfg, leave_out=[])
body2 = r.page_body(cfg0, r.figures(new, cfg0, "", names), names, lambda x: "")
check("elsewhere too" not in body2 and "closures within 10 miles of the pass, without" in body2, "no 'elsewhere too' when every pass has its own figure")
ca = dict(fake, a=dict(fake["a"], state="CA"))
body_ca = r.page_body(cfg, r.figures(ca, cfg, "", dict(names, CA="California")), dict(names, CA="California"), lambda x: "")
check("snow or ice reported 50%" not in body_ca and "chains required" not in body_ca.split("<h2")[0],
      "California lead line never gives the chain-control share as snow or ice (no 'must' hours: no chain figure)")
ca2 = dict(fake, a=dict(fake["a"], state="CA", hours=dict(fake["a"]["hours"], must=18)))
body_ca2 = r.page_body(cfg, r.figures(ca2, cfg, "", dict(names, CA="California")), dict(names, CA="California"), lambda x: "")
check("chains required 20% of the time (18 hours)" in body_ca2, "California lead: chains-required share of reported hours (Donner 19%, not 17%)")

# Reviewer 2026-12-30: the window in Pacific time from the UTC start; '(to Dec 29)' while the month is not over.
md = ("Made 2026-12-29 22:30Z by scripts/month_report.py, 2026-12-01 to 2026-12-29 (UTC days).\nCalendar hours in the window: 696.\n")
fw = r.figures(fake, cfg, md, names)
bw = r.page_body(cfg, fw, names, lambda x: "")
check("from Nov 30, 4:00 PM to Dec 29, 2:30 PM Pacific" in bw and "of the 694 hours" in bw and "from from" not in bw,
      "window said in Pacific from its UTC start")
check("in December (to Dec 29):" in bw, "lead says the month is not over")
fe = r.figures(fake, cfg, md.replace("2026-12-29 22:30Z", "2027-01-01 09:00Z").replace("to 2026-12-29", "to 2026-12-31"), names)
be = r.page_body(cfg, fe, names, lambda x: "")
check("to Dec 31, 4:00 PM Pacific" in be and "(to Dec" not in be, "whole month: no '(to ...)'")
# States with no chain rule: '–' on the page, blank in the CSV, never 0.
nc = dict(fake, d=mk("ID", {"seen": 100, "snowice": 50}))
bn = r.page_body(cfg, r.figures(nc, cfg, "", dict(names, ID="Idaho")), dict(names, ID="Idaho"), lambda x: "")
check(">–<" in bn and "Idaho reports give no chain rule" in bn, "no-chain state: dash and note")
rn = {x.split(",")[1]: x.split(",") for x in r.csv_text(nc, cfg).splitlines()[1:]}
ci = r.CSV_COLS.index("chains_or_traction_required_h")
rno = [x.split(",") for x in r.csv_text(nc, cfg).splitlines()[1:] if x.split(",")[1] == "OR"]
check(rn["ID"][ci] == "" and sorted(x[ci] for x in rno) == ["0", "40"], f"CSV chains blank for ID, a number for OR {rn['ID'][ci]!r}")
# month_report.py marks left-out closures (2026-12-30): 'closed' is the pass's own, the left-out hours have their own column.
mk_c = dict(fake, c=dict(fake["c"], hours={"seen": 100, "snowice": 90, "must": 40, "closed": 1, "closed_out": 5}, closures=[
    dict(cl("2026-12-07T10:00:00+00:00", "2026-12-07T15:00:00+00:00", 5.0, ["Closed"]), away=False, left_out=True),
    dict(cl("2026-12-09T10:00:00+00:00", "2026-12-09T11:00:00+00:00", 1.0, ["Closed"]), away=False, left_out=False)]))
check(r.at_pass_closed(cfg, "c", mk_c["c"]) == 1, "marked left-out: the pass's own closed hours stand")
rc = {x.split(",")[0]: x.split(",") for x in r.csv_text(mk_c, cfg).splitlines()[1:]}
check(rc["OR Pass"][c_at] in ("", "1") and "5" in [x.split(",")[r.CSV_COLS.index("closed_h_left_out")] for x in r.csv_text(mk_c, cfg).splitlines()[1:]],
      "CSV: left-out hours in their own column")
bm = r.page_body(cfg, r.figures(mk_c, cfg, "", names), names, lambda x: "")
check("1 closure left out" in bm and "place unsure" in bm, "left-out closures in a fold with their reasons")

# Q47 P3 (2026-12-30): leave_out entries are full UTC minutes with a reason; the month file's mark and the config must agree.
for bad_e in ({"pass": "c", "from": "2026-12-07T10", "why": "w"}, {"pass": "c", "from": "2026-12-07T10:00"},
              {"pass": "c", "from": "2026-12-07T10:00", "to": "2026-12-07", "why": "w"}):
    try:
        r.check_leave_out([bad_e])
        check(False, f"leave_out entry accepted: {bad_e}")
    except ValueError:
        pass
wide = {"leave_out": [{"pass": "c", "from": "2026-12-07T10:00", "to": "2026-12-07T20:00", "why": "split misread"}]}
check(r.left_out(wide, "c", {"from": "2026-12-07T13:05:00+00:00"}) == "split misread"
      and r.left_out(wide, "c", {"from": "2026-12-07T20:01:00+00:00"}) is None, "'to' window by the minute (unmarked file)")
try:
    r.left_out(cfg, "c", {"from": "2026-12-09T10:00:00+00:00", "left_out": True})
    check(False, "a marked left-out closure the config does not name was shown as kept or left out")
except ValueError:
    pass
try:
    r.left_out(cfg, "c", {"from": "2026-12-07T10:00:00+00:00", "left_out": False})
    check(False, "a config line the month file did not apply was shown as left out")
except ValueError:
    pass
# the repo's own config and month file agree (every leave_out names a closure, every mark matches the config)
real = r.load_config()
with open(os.path.join(r.ROOT, real["data"])) as fh:
    rdata = json.load(fh)
for x in real.get("leave_out", []):
    check(any(r.leave_out_hit(x, c["from"]) and c.get("left_out") for c in rdata.get(x["pass"], {}).get("closures", [])),
          f"reports.json leave_out {x['pass']} {x['from']} matches a left-out closure in {real['data']}")
for slug, rr in rdata.items():
    for c in rr.get("closures", []):
        r.left_out(real, slug, c)  # raises on disagreement

# a closure still on when the count ended says so, never a reopening at its last check (Echo Summit Dec 31, 01-01 run)
from datetime import datetime as _dt  # noqa: E402
_end = _dt.fromisoformat("2027-01-01T00:00:00+00:00")
_on = {"from": "2026-12-31T17:28:24+00:00", "last_seen": "2026-12-31T23:58:30+00:00"}
_off = {"from": "2026-12-30T08:23:40+00:00", "last_seen": "2026-12-31T08:05:34+00:00"}
check(r.span(_on, _end) == "Dec 31, 9:28 AM to 4:00 PM, still closed when our count ended", f"open at end: {r.span(_on, _end)}")
check(r.span(_off, _end) == "Dec 30, 12:23 AM to Dec 31, 12:05 AM", f"ended closure: {r.span(_off, _end)}")
check(r.span(_on) == "Dec 31, 9:28 AM to 3:58 PM", "no window end given: last check")

# an 'unsure' left-out closure that could overturn the winner: every 'longest' claim says 'we could confirm' (Donner Dec 29-30)
_names = {"WA": "Washington", "OR": "Oregon", "CA": "California", "ID": "Idaho", "MT": "Montana", "WY": "Wyoming", "UT": "Utah"}
_cfg = {"month": "2026-12", "leave_out": [{"pass": "b", "from": "2026-12-10T00:00", "why": "misread", "unsure": True}]}
def _mk(cl):
    return {"state": "CA", "name": "P", "route": "I-80", "checks": 1, "first": "2026-12-01", "closures": cl,
            "hours": {"seen": 700, "closed": sum(c["hours"] for c in cl if not c.get("left_out")), "snowice": 10, "clear": 600}}
_a = [{"from": "2026-12-05T00:00:00+00:00", "last_seen": "2026-12-05T20:00:00+00:00", "hours": 20.0, "said": ["Closed"], "away": False, "left_out": False}]
_b = [{"from": "2026-12-10T00:00:00+00:00", "last_seen": "2026-12-11T02:00:00+00:00", "hours": 26.0, "said": ["Closed"], "away": False, "left_out": True}]
_f = r.figures({"a": _mk(_a), "b": _mk(_b)}, _cfg, "", _names)
check(_f["most_closed"] == "a" and not _f["most_sure"] and not _f["longest_sure"], "unsure 26 h could overturn a 20 h winner")
_cfg2 = dict(_cfg, leave_out=[dict(_cfg["leave_out"][0], unsure=False)])
_f2 = r.figures({"a": _mk(_a), "b": _mk(_b)}, _cfg2, "", _names)
check(_f2["most_sure"] and _f2["longest_sure"], "a known misread (not unsure) leaves the winner sure")
_real = r.render(_names, lambda xs: "")
# 2027-01-01: Donner's Dec 29-30 hours settled from Caltrans's checkpoint words (trucks only), so nothing is 'unsure' any more:
# the real page says plainly that Echo Summit was closed the longest, and names the checkpoint evidence in the left-out fold
check("could confirm" not in _real[4] and "uncertain" not in _real[4] and "could confirm" not in _real[6]
      and 'echo-summit/">Echo Summit</a> was closed the longest in December' in _real[4] and "never ‘Closed to traffic’" in _real[4]
      and "from Dec 1, 12:00 AM to Jan 1, 12:00 AM Pacific" in _real[4],
      "December page: Echo Summit closed the longest, no 'uncertain' wording, Pacific calendar month")

print("reports_hidden:", "all right" if not bad else f"{bad} wrong")
sys.exit(1 if bad else 0)
