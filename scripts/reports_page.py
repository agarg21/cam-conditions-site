#!/usr/bin/env python3
"""Reports section (Q47, OWNER D65; docs/plan/reports-section.md): /reports/ and one page per report, plus its CSV.

Built ONLY when CN_REPORTS=1 (off by default). While off, build_site.py writes no page, no CSV, no sitemap entry and no
footer or home link (tests/reports_hidden.py proves it). Turning it on needs the owner's yes on the final numbers.

Every figure comes from the month report files written by scripts/month_report.py (docs/research/month-<YYYY-MM>.json and
the window, calendar hours and report-age table of the .md beside it). Nothing here is typed by hand: config/reports.json
only names the report and lists closures left out, each with its reason.
"""
import csv
import io
import json
import os
import re
from datetime import datetime, timedelta
from html import escape as e
from zoneinfo import ZoneInfo

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
PT = ZoneInfo("America/Los_Angeles")
MILES_AWAY = re.compile(r"\b\d+ mi (north|south|east|west) of\b")  # 'I-5 closed southbound 17 mi south of Stage Road Pass'
SNOWY = 0.80  # 'more than 80% of the time'
TOP = 6       # rows in the closure and chain tables
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
          "November", "December"]


def on():
    """The section's flag: off unless CN_REPORTS=1."""
    return os.environ.get("CN_REPORTS") == "1"


def load_config():
    with open(os.path.join(ROOT, "config", "reports.json")) as f:
        cfg = json.load(f)
    check_leave_out(cfg.get("leave_out", []))
    return cfg


MINUTE = re.compile(r"\d{4}-\d\d-\d\dT\d\d:\d\d")  # a full UTC minute, '2026-12-21T11:54'


def check_leave_out(entries):
    """config/reports.json leave_out entries name a closure by its first check's UTC minute ('from'); 'to', when given, leaves
    out every closure of that pass that starts from 'from' to 'to' (one misread our checks split in two, e.g. by a gap over 2 h).
    A shorter 'from' ('2026-12-21T1') would match every closure that hour or day, and an entry without a reason can't be
    shown: both refused (ValueError), so month_report.py and this page never disagree on what was left out (Q47 P3 12-30)."""
    for x in entries:
        for k in ("from", "to"):
            if k in x and not MINUTE.fullmatch(str(x[k])):
                raise ValueError(f"reports.json leave_out {x.get('pass')}: '{k}' must be a full UTC minute like 2026-12-21T11:54, not {x[k]!r}")
        if "from" not in x or not x.get("pass") or not str(x.get("why") or "").strip():
            raise ValueError(f"reports.json leave_out entry needs pass, from and why: {x!r}")
        if "to" in x and x["to"] < x["from"]:
            raise ValueError(f"reports.json leave_out {x['pass']}: 'to' {x['to']} is before 'from' {x['from']}")


def leave_out_hit(x, start):
    """Does leave_out entry x name the closure whose first check was at start (ISO UTC, '2026-12-21T11:54:58+00:00')?
    The one rule month_report.tally() and this page both use."""
    m = str(start)[:16]
    return x["from"] <= m <= x["to"] if x.get("to") else m == x["from"]


def md_meta(md_text):
    """Window, calendar hours and report age by state from month_report.py's .md (its own output, not typed)."""
    out = {"days": None, "calendar_h": None, "made": None, "age": {}, "window": None}
    m = re.search(r"Made (\d{4}-\d{2}-\d{2}) (\d{2}:\d{2})Z by scripts/month_report", md_text)
    if m:
        out["made"] = f"{m.group(1)}T{m.group(2)}:00+00:00"
    m = re.search(r"by scripts/month_report\.py, (\d{4}-\d{2}-\d{2}) to (\d{4}-\d{2}-\d{2}) \(UTC days\)", md_text)
    if m:
        out["days"] = (m.group(1), m.group(2))
    m = re.search(r"Window \(UTC\): (\d{4}-\d{2}-\d{2}T\d{2}:\d{2})Z to (\d{4}-\d{2}-\d{2}T\d{2}:\d{2})Z", md_text)
    if m:  # since 2027-01-01 the month is counted in Pacific time: Dec 1 08:00Z to Jan 1 08:00Z
        out["window"] = (m.group(1) + ":00+00:00", m.group(2) + ":00+00:00")
    m = re.search(r"Calendar hours in the window: (\d+)", md_text)
    if m:
        out["calendar_h"] = int(m.group(1))
    sect = md_text.split("## Age of the official report", 1)
    if len(sect) == 2:
        for line in sect[1].split("\n## ", 1)[0].splitlines():
            c = [x.strip() for x in line.strip().strip("|").split("|")]
            if len(c) >= 3 and re.fullmatch(r"[A-Z]{2}", c[0] or "") and re.fullmatch(r"[\d.]+", c[2] or ""):
                out["age"][c[0]] = float(c[2])
    return out


def window_end(meta):
    """The window ends when the .md was made, or at the end of its last UTC day if made later (the final whole-month run).
    month_report.py's 'Calendar hours' count the whole last day, which overstates what a mid-day run could see.
    A file with a 'Window (UTC)' line (the Pacific month) ends at that window's end."""
    d1 = (datetime.fromisoformat(meta["window"][1]) if meta.get("window")
          else datetime.fromisoformat(meta["days"][1] + "T00:00:00+00:00") + timedelta(days=1))
    made = datetime.fromisoformat(meta["made"]) if meta.get("made") else d1
    return min(made, d1)


def short(name):
    return name.split(" (")[0]


def share(r):
    """Share of reported time with snow or ice: hours with no report are not counted either way."""
    h = r["hours"]
    base = h.get("seen", 0) - h.get("unknown", 0)
    return h.get("snowice", 0) / base if base > 0 else None


def full_month(data, month):
    """Passes checked from the month's first day that had a report most of the time (Teton: WYDOT's report not carried)."""
    keep = {}
    for slug, r in data.items():
        h = r["hours"]
        if r["first"][:10] == f"{month}-01" and h.get("seen") and h.get("unknown", 0) < 0.5 * h["seen"]:
            keep[slug] = r
    return keep


def is_away(c):
    """A closure miles from the pass on the same highway. month_report.py marks it ("away") since 2026-12-29; older files only
    by its words."""
    return c["away"] if "away" in c else any(MILES_AWAY.search(x or "") for x in c.get("said", []))


def at_pass_closed(cfg, slug, r):
    """Closed hours of the pass itself; None when the report's closed hours mix in other places (shown as such, never as the
    pass's own): a closure left out by config/reports.json, or, in a file older than the "away" mark, one miles away.
    Since 2026-12-30 month_report.py marks left-out closures ("left_out") and counts them apart ('closed_out'), so a marked
    file's 'closed' is always the pass's own."""
    if any("left_out" in c for c in r.get("closures", [])):
        return r["hours"].get("closed", 0)
    for c in r.get("closures", []):
        if left_out(cfg, slug, c) or ("away" not in c and is_away(c)):
            return None
    return r["hours"].get("closed", 0)


def closed_all(r):
    """Closed hours including closures miles away on the same highway ('closed_away' since the "away" mark)."""
    return r["hours"].get("closed", 0) + r["hours"].get("closed_away", 0)


def left_out(cfg, slug, c):
    """The reason config/reports.json gives for leaving closure c out, else None. A file month_report.py marked ("left_out")
    decides by its mark, so the hours and the closure list come from one record; a marked closure the config no longer names
    means the data is older than the config: refused (ValueError), re-run the month report."""
    why = next((x["why"] for x in cfg.get("leave_out", []) if x["pass"] == slug and leave_out_hit(x, c["from"])), None)
    if "left_out" not in c:
        return why
    if c["left_out"] != bool(why):
        raise ValueError(f"{slug} closure from {c['from']}: month data says left_out={c['left_out']}, reports.json says "
                         f"{'left out' if why else 'kept'}; re-run scripts/month_report.py")
    return why


def no_chain_states(data):
    """States whose reports, as month_report.py reads them, never gave a chain rule (Idaho, Montana): their chain hours are
    'not reported', never 0."""
    seen = {}
    for r in data.values():
        seen[r["state"]] = seen.get(r["state"], False) or r["hours"].get("must", 0) > 0
    return {st for st, any_must in seen.items() if not any_must}


def closures(data, cfg):
    """(kept, miles_away, held): kept = closures at the pass; miles_away = the same highway miles from it (not the pass);
    held = left out by config/reports.json with its reason."""
    kept, away, held = [], [], []
    for slug, r in data.items():
        for c in r.get("closures", []):
            row = dict(c, slug=slug, r=r)
            why = left_out(cfg, slug, c)
            if why:
                held.append(dict(row, why=why, unsure=any(x.get("unsure") for x in cfg.get("leave_out", [])
                                                          if x["pass"] == slug and leave_out_hit(x, c["from"]))))
            elif is_away(c):
                away.append(row)
            else:
                kept.append(row)
    kept.sort(key=lambda c: -c["hours"])
    return kept, away, held


def unsure_note(f):
    """One sentence naming the left-out closures whose hours are unknown, e.g. 'Donner Pass’s 26 hours from Dec 29, 5:44 PM
    are uncertain: they may include real full closures (see the closures left out, below).'"""
    parts = [f'{link_plain(h)}’s {round(h["hours"])} hours from {pt_time(h["from"])}' for h in f["unsure"]]
    return e(f'{" and ".join(parts)} are uncertain: they may include real full closures (see the closures left out, below).')


def link_plain(h):
    return short(h["r"]["name"])


def direction(said):
    ways = {m.group(1) for s in said for m in [re.search(r"\b(northbound|southbound|eastbound|westbound)\b", s)] if m}
    plain = any(not re.search(r"bound\b", s) for s in said)
    return f" {ways.pop()}" if len(ways) == 1 and not plain else ""


def pt_time(iso, day=True):
    t = datetime.fromisoformat(iso).astimezone(PT)
    clock = t.strftime("%I:%M %p").lstrip("0")
    return f"{MONTHS[t.month - 1][:3]} {t.day}, {clock}" if day else clock


OPEN_AT_END = timedelta(minutes=45)  # month_report.GAP: a closure last seen this close to the window's end was still on at the end


def span(c, end=None):
    """'Dec 30, 12:23 AM to Dec 31, 12:05 AM' (Pacific). A closure still on when the count ended (last check within
    OPEN_AT_END of end) says so, never a made-up reopening at its last check."""
    a, b = datetime.fromisoformat(c["from"]).astimezone(PT), datetime.fromisoformat(c["last_seen"]).astimezone(PT)
    if end is not None and end - datetime.fromisoformat(c["last_seen"]) <= OPEN_AT_END:
        z = end.astimezone(PT)
        return f"{pt_time(c['from'])} to {pt_time(end.isoformat(), day=a.date() != z.date())}, still closed when our count ended"
    return f"{pt_time(c['from'])} to {pt_time(c['last_seen'], day=a.date() != b.date())}"


def pct(x):
    return f"{round(100 * x)}%"


def bar(x):
    """The share as text, with a thin snow-or-ice bar under it (design review 2026-12-30; the number stays the text)."""
    return (f'{pct(x)}<span class="rpt-bar is-snowice" aria-hidden="true"><span style="width: {round(100 * x)}%"></span>'
            f'</span>')


def hrs(x):
    return f"{x:.1f}"


def names_join(xs):
    return xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " and " + xs[-1]


def figures(data, cfg, md_text, state_names):
    """Everything the page says, as numbers and names (tests read this too)."""
    month = cfg["month"]
    full = full_month(data, month)
    kept, away, held = closures(full, cfg)
    shares = {s: share(r) for s, r in full.items() if share(r) is not None}
    top = max(round(100 * v) for v in shares.values())
    snowiest = sorted([s for s, v in shares.items() if round(100 * v) == top], key=lambda s: full[s]["name"])
    over = [s for s, v in shares.items() if v > SNOWY]
    at_pass = {s: at_pass_closed(cfg, s, r) for s, r in full.items() if r.get("closures")}
    at_pass = {s: h for s, h in at_pass.items() if h is not None}
    most_closed = max(at_pass, key=at_pass.get) if at_pass else None
    # leave_out entries marked "unsure" may hide real closure hours: a winner they could overturn is named only as
    # 'of the closures we could confirm' (Donner's 26 h from Dec 29: truck-only misreads mixed with possible full closures)
    unsure = [h for h in held if h.get("unsure")]
    unsure_h = {}
    for h in unsure:
        unsure_h[h["slug"]] = unsure_h.get(h["slug"], 0) + h["hours"]
    most_sure = bool(most_closed) and all(at_pass.get(s, 0) + x <= at_pass[most_closed] for s, x in unsure_h.items())
    longest_sure = not kept or all(h["hours"] <= kept[0]["hours"] for h in unsure)
    by_state = {}
    for s, v in shares.items():
        by_state.setdefault(full[s]["state"], []).append((round(100 * v), s))
    state_top = []
    for st, xs in by_state.items():
        best = max(p for p, _ in xs)
        state_top.append((best, st, sorted([full[s]["name"] for p, s in xs if p == best])))
    state_top.sort(key=lambda q: (-q[0], q[1]))
    must = sorted([(r["hours"].get("must", 0), s) for s, r in full.items() if r["hours"].get("must", 0) > 0], reverse=True)
    meta = md_meta(md_text)
    states = sorted({r["state"] for r in full.values()}, key=lambda st: list(state_names).index(st))
    return {"month": month, "data": data, "full": full, "kept": kept, "away": away, "held": held, "shares": shares, "top": top,
            "snowiest": snowiest, "over": over, "most_closed": most_closed, "most_sure": most_sure,
            "longest_sure": longest_sure, "unsure": unsure, "state_top": state_top, "must": must,
            "meta": meta, "states": states, "seen": max(r["hours"]["seen"] for r in full.values())}


CSV_COLS = ["pass", "state", "route", "checked_from_utc", "hours_checked", "hours_without_report", "snow_or_ice_share",
            "snow_or_ice_h", "caution_h", "clear_h", "closed_h_at_pass", "closed_h_miles_away", "closed_h_left_out", "closures",
            "chains_or_traction_required_h", "times_required", "any_chain_word_h"]


def csv_text(data, cfg):
    out = io.StringIO()
    w = csv.writer(out, lineterminator="\n")
    w.writerow(CSV_COLS)
    nochain = no_chain_states(data)
    cls = [c for x in data.values() for c in x.get("closures", [])]
    marked = any("left_out" in c for c in cls)  # month_report.py counts left-out closures apart (once per file)
    away_marked = any("away" in c for c in cls)  # older files: miles-away hours sit inside 'closed', so no figure
    for slug, r in sorted(data.items(), key=lambda q: (q[1]["state"], q[1]["name"])):
        h, ep, s = r["hours"], r.get("episodes", {}), share(r)
        chain = r["state"] not in nochain
        w.writerow([short(r["name"]), r["state"], r["route"], r["first"][:10], round(h.get("seen", 0), 1),
                    round(h.get("unknown", 0), 1), "" if s is None else round(s, 3), round(h.get("snowice", 0), 1),
                    round(h.get("caution", 0), 1), round(h.get("clear", 0), 1),
                    "" if at_pass_closed(cfg, slug, r) is None else round(h.get("closed", 0), 1), round(h.get("closed_away", 0), 1) if away_marked else "",
                    round(h.get("closed_out", 0), 1) if marked else "", ep.get("closed", 0),
                    round(h.get("must", 0), 1) if chain else "", ep.get("must", 0) if chain else "",
                    round(h.get("chains", 0), 1) if chain else ""])
    return out.getvalue()


STYLE = """<style>
.rpt-table { width: 100%; max-width: 48rem; border-collapse: collapse; background: var(--c-surface); font-size: var(--t-sm); }
.rpt-table th, .rpt-table td { text-align: left; padding: var(--s-2); border-bottom: 1px solid var(--c-line); vertical-align: top; }
.rpt-table th { font: 700 var(--t-sm)/1.3 var(--f-display); }
.rpt-table .num { text-align: right; white-space: nowrap; }
.rpt-table th.num { white-space: normal; }
.rpt-bar { display: block; height: var(--s-1); margin-top: var(--s-1); background: var(--status-tint); }
.rpt-bar > span { display: block; height: 100%; background: var(--status); }
@media (max-width: 359px) { .rpt-table th, .rpt-table td { padding: var(--s-2) var(--s-1); } }
.rpt-wide { overflow-x: auto; max-width: 100%; }
.rpt-lead { padding-left: var(--s-5); }
.rpt-lead li { margin: var(--s-2) 0; font-size: var(--t-lg); }
</style>"""


def table(head, rows, nums=()):
    num = ' class="num"'
    th = "".join(f'<th scope="col"{num if i in nums else ""}>{e(h)}</th>' for i, h in enumerate(head))
    tr = "".join("<tr>" + "".join(f'<td{num if i in nums else ""}>{c}</td>' for i, c in enumerate(r)) + "</tr>"
                 for r in rows)
    return f'<div class="rpt-wide"><table class="rpt-table"><thead><tr>{th}</tr></thead><tbody>{tr}</tbody></table></div>'


def month_title(cfg, f):
    y, m = cfg["month"].split("-")
    return f"What {len(f['full'])} mountain passes went through in {MONTHS[int(m) - 1]} {y}"


def page_body(cfg, f, state_names, crumbs_html):
    """The report page's <main> content."""
    full, link = f["full"], (lambda s: f'<a href="/passes/{s}/">{e(short(f["full"][s]["name"]))}</a>')
    y, m = cfg["month"].split("-")
    mon = MONTHS[int(m) - 1]
    st_words = names_join([state_names[s] for s in f["states"]])
    days, cal = f["meta"]["days"], None
    if days:
        win = f["meta"].get("window")
        d0 = datetime.fromisoformat(win[0] if win else days[0] + "T00:00:00+00:00")
        end = window_end(f["meta"])
        cal = round((end - d0).total_seconds() / 3600)
        last = datetime.fromisoformat(win[1]) if win else datetime.fromisoformat(days[1] + "T00:00:00+00:00") + timedelta(days=1)
        # said in Pacific time: an old file's UTC days start Nov 30, 4:00 PM Pacific; a 'Window' file's month starts Dec 1, 12:00 AM
        window = f"from {pt_time(d0.isoformat())} to {pt_time(end.isoformat())} Pacific"
        upto = "" if end == last else f" (to {pt_time(end.isoformat()).split(',')[0]})"
    else:
        window, upto = f"from {mon} 1 onward", ""
    lead = []
    mc = f["most_closed"]
    if mc:
        n = len([c for c in f["kept"] if c["slug"] == mc])
        lead_line = (f'{"" if f["most_sure"] else "Of the closures we could confirm, "}{link(mc)} was closed the longest in {mon}{e(upto)}: '
                     f'about {round(full[mc]["hours"]["closed"])} hours over {n} closure{"s" if n != 1 else ""}.'
                     + ("" if f["most_sure"] else " " + unsure_note(f)))
    else:
        lead_line = f"No pass we follow was reported closed in {mon}."
    sn = f["snowiest"]
    lead.append(f'<li><strong>{names_join([link(s) for s in sn])}, '
                f'{e(names_join(sorted({state_names[full[s]["state"]] for s in sn})))}:</strong> '
                f'snow or ice reported {f["top"]}% of the time</li>')
    lead.append(f'<li><strong>{len(f["over"])} of the {len(full)} passes</strong> had snow or ice reported more than '
                f'{round(100 * SNOWY)}% of the time</li>')
    if mc:
        hm = full[mc]["hours"]
        base = hm.get("seen", 0) - hm.get("unknown", 0)
        if full[mc]["state"] == "CA" and hm.get("must", 0) > 0 and base > 0:  # CA reports chain controls, not the surface
            what = f'chains required {pct(hm["must"] / base)} of the time ({round(hm["must"])} hours)'
        else:
            what = (f'chain controls on {pct(f["shares"][mc])} of the time' if full[mc]["state"] == "CA"
                    else f'snow or ice reported {pct(f["shares"][mc])} of the time')
        lead.append(f'<li><strong>{link(mc)}, {e(state_names[full[mc]["state"]])}:</strong> {what}, '
                    f'yet the most {"" if f["most_sure"] else "confirmed "}hours closed</li>')
    kept = f["kept"][:TOP]
    rows = [[f'{link(c["slug"])}, {e(c["r"]["state"])}<br><span class="note">{e(c["r"]["route"] + direction(c.get("said", [])))}</span>',
             e(span(c, window_end(f["meta"]) if f["meta"].get("days") else None)), hrs(c["hours"])] for c in kept]
    closures_html = ""
    if kept:
        k0 = kept[0]
        closures_html = (f'<h2>The longest closures</h2><p>The longest single closure '
                         f'{"" if f["longest_sure"] else "we could confirm "}was {e(k0["r"]["route"])} at '
                         f'{link(k0["slug"])}, about {round(k0["hours"])} hours from {e(pt_time(k0["from"]))}. '
                         + ("" if f["longest_sure"] or not f["most_sure"] else unsure_note(f) + " ")
                         + f'Times are Pacific, from the first to the last check that showed the road closed.</p>'
                         + table(["Pass and road", "When (Pacific)", "Hours"], rows, nums=(2,)))
        if f["away"]:
            closures_html += (f'<p class="note">A closure counts when the closed stretch came within 10 miles of the pass, as on '
                              f'our pass pages. {len(f["away"])} closures further away on the same highway are not counted.</p>')
        if f["held"]:
            n = len(f["held"])
            closures_html += (f'<details class="fold"><summary class="fold__title">{n} closure{"s" if n != 1 else ""} left out'
                              f'</summary><div class="fold__body"><ul class="checklist">'
                              + "".join(f'<li>{link(h["slug"])}, {e(pt_time(h["from"]))}: {e(h["why"])}.</li>' for h in f["held"])
                              + '</ul></div></details>')
    slug_of = {r["name"]: s for s, r in full.items()}
    st_rows = [[e(state_names[st]), names_join([link(slug_of[n]) for n in ns]), bar(p / 100)] for p, st, ns in f["state_top"]]
    ca = "CA" in f["states"]
    st_html = ('<h2>The snowiest pass in each state</h2><p>Share of the time the official report said snow or ice was on '
               'the road.</p>' + table(["State", "Pass", "Snow or ice"], st_rows, nums=(2,))
               + ('<p class="note">California is not directly comparable: its feed reports chain controls rather than '
                  'the road surface, so we count snow or ice only while chain controls are on and the road is open (chain hours also count closed hours).</p>' if ca else ""))
    must = f["must"][:TOP]
    must_html = ""
    if must:
        no_rules = [state_names[s] for s in f["states"] if not any(full[p]["state"] == s for _, p in f["must"])]
        must_html = (f'<h2>Where chains or traction tires were required most</h2><p>{link(must[0][1])} had the most hours '
                     f'with chains or traction tires required for at least some vehicles.</p>'
                     + table(["Pass", "Hours"], [[f'{link(s)}, {e(full[s]["state"])}', f"{h:.0f}"] for h, s in must],
                             nums=(1,))
                     + (f'<p class="note">{e(names_join(no_rules))} {"is" if len(no_rules) == 1 else "are"} left out: '
                        f'their reports, as we read them, give no chain rule.</p>' if no_rules else ""))
    age = {s: v for s, v in f["meta"]["age"].items() if s in f["states"]}
    age_html = ""
    if age:
        no_time = [state_names[s] for s in f["states"] if s not in age]
        age_html = ('<h2>Between official updates, cameras fill the gap</h2><p>Typical age of the official report when we '
                    'checked (median): ' + e(", ".join(f"{state_names[s]} {v:.1f} hours" for s, v in sorted(age.items(), key=lambda q: q[1])))
                    + (f'. {e(names_join(no_time))} give no update time' if no_time else "") + '.</p>'
                    '<p>That is normal: crews report on their rounds. Each pass page shows the newest camera photo, with its '
                    'time, beside the report.</p>')
    missed = (f'{round(f["seen"])} of the {cal} hours {window}' if cal else f'{round(f["seen"])} hours {window}')
    other = [s for s in f["data"] if s not in full]
    late = [s for s in other if f["data"][s]["first"][:10] != f"{cfg['month']}-01"]
    dark = [s for s in other if s not in late]
    outside = ""
    if late:
        firsts = sorted({f["data"][s]["first"][:10] for s in late})
        outside += (f'<li><strong>Not counted:</strong> {e(names_join([short(f["data"][s]["name"]) for s in late]))} '
                    f'(checked only from {e(", ".join(f"{mon[:3]} {int(d[8:])}" for d in firsts))})')
        outside += (f'; {e(names_join([short(f["data"][s]["name"]) for s in dark]))} (no official report most of the time)'
                    if dark else "") + '.</li>'
    elif dark:
        outside += (f'<li><strong>Not counted:</strong> {e(names_join([short(f["data"][s]["name"]) for s in dark]))} '
                    f'(no official report most of the time).</li>')
    csv_name = f'{cfg["slug"]}.csv'
    nochain = no_chain_states(f["data"])
    all_rows = [[f'{link(s)}, {e(r["state"])}', bar(f["shares"][s]) if s in f["shares"] else "unknown",
                 "elsewhere too" if at_pass_closed(cfg, s, r) is None else hrs(r["hours"].get("closed", 0)),
                 "–" if r["state"] in nochain else f'{r["hours"].get("must", 0):.0f}']
                for s, r in sorted(full.items(), key=lambda q: (q[1]["state"], q[1]["name"]))]
    nc = [state_names[st] for st in f["states"] if st in nochain]
    elsewhere_note = ('<p class="note">“Elsewhere too”: the report’s closed hours for that pass include a closure more than 10 miles '
                      'away on the same highway or one left out above, so we give no figure for the pass itself.</p>'
                      if any(x[2] == "elsewhere too" for x in all_rows) else
                      '<p class="note">Closed (h): closures within 10 miles of the pass, without the ones left out above. '
                      'The CSV also gives hours closed further away on the same highway.</p>')
    if nc:
        elsewhere_note += (f'<p class="note">Chains (h): hours with chains or traction tires required. “–”: '
                           f'{e(names_join(nc))} reports give no chain rule.</p>')
    return f"""
{crumbs_html([("Home", "/"), ("Reports", "/reports/"), (f"{mon} {y}", None)])}
<div class="board-intro"><h1>{e(month_title(cfg, f))}</h1>
<p>{lead_line}</p></div>
<ul class="rpt-lead">{"".join(lead)}</ul>
<p>Conditions Now copied the official road reports for these {len(full)} passes in {e(st_words)} about every 15 minutes, day
and night, {e(window)}.</p>
<p class="note">Each pass name links to its live page: today’s report, chain rules and cameras.</p>
{closures_html}
{st_html}
{must_html}
{age_html}
<h2>How we counted</h2>
<ul class="checklist">
<li><strong>Source:</strong> each state transportation department’s public road report, copied about every 15 minutes:
{e(missed)}.</li>
<li><strong>Hours are approximate.</strong> Each check counts until the next one, up to 45 minutes, so a pass’s total runs a
little past its closures’ last checks. A closure shorter than 15 minutes can be missed.</li>
<li><strong>Shares are of the hours with a report.</strong> Hours without one count neither way.</li>
<li><strong>States word things differently.</strong> Compare passes within a state first.</li>
{outside}
<li><strong>These are not official totals.</strong> Transportation departments keep their own records.</li>
</ul>
<details class="fold" id="all-passes"><summary class="fold__title">All {len(full)} passes</summary><div class="fold__body">
{table(["Pass", "Snow/ice", "Closed (h)", "Chains (h)"], all_rows, nums=(1, 2, 3))}
{elsewhere_note}
</div></details>
<p><a href="/reports/{cfg["slug"]}/{csv_name}" download>Download the pass-by-pass figures (CSV)</a>. Free to use with credit
to Conditions Now.</p>
"""


def index_body(cfg, f, crumbs_html):
    y, m = cfg["month"].split("-")
    mc = f["most_closed"]
    summary = (f'<br><span class="note">{e(short(f["full"][mc]["name"]))} was closed the longest'
               f'{"" if f["most_sure"] else " of the closures we could confirm"}; '
               f'{len(f["over"])} of {len(f["full"])} passes had snow or ice more than {round(100 * SNOWY)}% of the time.</span>'
               if mc else "")
    return f"""
{crumbs_html([("Home", "/"), ("Reports", None)])}
<div class="board-intro"><h1>Reports</h1>
<p>What our checks of official road reports and cameras add up to. Published only when there is a finding.</p></div>
<ul class="related"><li><a href="/reports/{cfg["slug"]}/">{e(month_title(cfg, f))}</a>{summary}</li></ul>
"""


def render(state_names, crumbs_html):
    """Everything write() puts on disk, without writing: (cfg, title, desc, page path, report body, CSV, index body).
    Raises when the report must not be shown (a config/data disagreement, a missing file)."""
    cfg = load_config()
    with open(os.path.join(ROOT, cfg["data"])) as fh:
        data = json.load(fh)
    md_path = os.path.join(ROOT, cfg["data"][:-5] + ".md")
    md_text = open(md_path).read() if os.path.exists(md_path) else ""
    f = figures(data, cfg, md_text, state_names)
    title = month_title(cfg, f)
    desc = (f"Closures, snow and ice, and chain rules on {len(f['full'])} mountain passes, counted from official road "
            f"reports checked about every 15 minutes.")
    page = f"/reports/{cfg['slug']}/"
    return cfg, title, desc, page, page_body(cfg, f, state_names, crumbs_html), csv_text(data, cfg), index_body(cfg, f, crumbs_html)


def ready(state_names):
    """True when the flag is on AND the report renders. build_site.py links Reports in the footer only then, so a report
    that is skipped (it raises) never leaves a footer link to a /reports/ page that was not written."""
    if not on():
        return False
    try:
        render(state_names, lambda items: "")
        return True
    except Exception as ex:
        print(f"reports section skipped, no footer link: {type(ex).__name__}: {ex}")
        return False


def write(site, head, foot, crumbs_html, state_names):
    """Write /reports/, the report page and its CSV into site; return the new URL paths. Only when on()."""
    if not on():
        return []
    cfg, title, desc, page, body, csv_out, index = render(state_names, crumbs_html)
    os.makedirs(os.path.join(site, "reports", cfg["slug"]), exist_ok=True)
    with open(os.path.join(site, "reports", cfg["slug"], "index.html"), "w") as fh:
        fh.write(head(f"{title} | Conditions Now", desc, page) + STYLE + body + foot)
    with open(os.path.join(site, "reports", cfg["slug"], f"{cfg['slug']}.csv"), "w") as fh:
        fh.write(csv_out)
    with open(os.path.join(site, "reports", "index.html"), "w") as fh:
        fh.write(head("Reports | Conditions Now", "Findings from our checks of official road reports and cameras.", "/reports/")
                 + index + foot)
    return ["/reports/", page]
