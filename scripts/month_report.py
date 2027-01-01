#!/usr/bin/env python3
"""Month in review: what the official pass reports said at our checks, and where our camera readings differed.

Aggregates only (docs/research/month-<YYYY-MM>.md + .json). Official status rows come from status/<UTC date>.jsonl and
readings from readings/<UTC date>.jsonl in the private dataset (see drift.py, history.py). Nothing per image is written.
Time in a state = time from one check to the next, capped at GAP, so outages of ours are not counted.
A difference between a camera reading and a report is NOT proof the report was wrong: one camera sees one spot and our
model makes mistakes. The counts say how often a person should look.

Trigger: push ops/month-request.json {"month": "2026-12", "requested": "..."}. Env: HF_TOKEN.
"""
import json
import os
import re
import sys
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import drift  # noqa: E402
import bakeoff as b  # noqa: E402
import ca_roads  # noqa: E402  (the pages' some-vehicles rule, for checkpoint sentences)
import reports_page as rp  # noqa: E402  (stdlib-only: the leave_out rule the report page uses too)

GAP = timedelta(minutes=45)
CHAIN = re.compile(r"chain|traction|\bR-?[123]\b", re.I)
MUST = re.compile(r"required|\bR-?[123]\b|held for chains", re.I)
MILES_AWAY = re.compile(r"\b\d+ mi (north|south|east|west) of\b")  # the same pattern as reports_page.MILES_AWAY
LEVELS = ("closed", "closed_away", "closed_out", "snowice", "clear", "caution", "unknown")
NOCHAIN = re.compile(r"no chain|not reported|none reported|no restriction|unknown|not in this feed", re.I)
PT = ZoneInfo("America/Los_Angeles")  # the report counts the calendar month in Pacific time (Claude in chat 2027-01-01 12:5xZ)
CC_SHUT = re.compile(r"\bclosed\b|closure", re.I)  # build_site.cc_read(): a checkpoint sentence that closes the road


def month_window(y, m):
    """The calendar month in Pacific time, as UTC datetimes: December = Dec 1 08:00Z to Jan 1 08:00Z."""
    a = datetime(y, m, 1, tzinfo=PT)
    z = datetime(y + m // 12, m % 12 + 1, 1, tzinfo=PT)
    return a.astimezone(timezone.utc), z.astimezone(timezone.utc)


def in_window(v, a, z):
    """Checks from a (inclusive) to z (exclusive), sorted."""
    return sorted((r for r in v if a <= r["_t"] < z), key=lambda r: r["_t"])


def checkpoints(r):
    """What Caltrans's chain-control checkpoints said at one check, from the row's stored road words (build_site.caltrans_status()
    joins each active checkpoint's sentence). Independent of the highway text whose truck rules we misread until 2026-12-31:
    'closed' = some checkpoint sentence closed the road to all traffic; 'trucks' = every closed sentence is closed to a class of
    vehicles only (ca_roads.some(), the pages' own rule: 'closed to traffic due to an overturned truck' is a full closure);
    'rule' = chain controls or other checkpoint words, no closure; 'none' = no checkpoint words stored."""
    w = str(r.get("road") or "").strip()
    if not w:
        return "none"
    shut = [x for x in re.split(r"(?<=\.)\s+", w) if CC_SHUT.search(x)]
    if not shut:
        return "rule"
    def said(x):  # checkpoint words say 'Closed to ...' or 'Highway closed to ...': read from 'closed' as Caltrans's 'Is closed to ...'
        k = x.lower().find("closed")
        return x if ca_roads.SOME_TO.match(x) or k < 0 else "Is " + x[k:]
    full = [x for x in shut if not ca_roads.some({"said": said(x)})]
    return "closed" if full else "trucks"


def hrs(td):
    return td.total_seconds() / 3600


def away(r):
    """A 'closed' check whose words put the closure miles from the pass on the same highway ('I-5 closed southbound 17 mi south of
    Stage Road Pass', wa_alerts.label() past SUMMIT_MI): the road was closed elsewhere, not at the pass."""
    return (r.get("lv") or "") == "closed" and bool(MILES_AWAY.search(str(r.get("lb") or "")))


def closure_runs(v):
    """Each closure: indices of its checks, first and last time, wordings, away mark (a run of 'closed' checks with the same
    away mark and no gap over 2 h)."""
    shut, cur = [], None
    for i, r in enumerate(v):
        if (r.get("lv") or "") == "closed":
            far = away(r)
            if cur and cur["away"] == far and r["_t"] - cur["z"] <= timedelta(hours=2) and i and v[i - 1].get("lv") == "closed" \
                    and away(v[i - 1]) == far:
                cur["z"] = r["_t"]
                cur["i"].append(i)
            else:
                cur = {"a": r["_t"], "z": r["_t"], "w": [], "away": far, "i": [i], "out": False}
                shut.append(cur)
            if r.get("lb") not in cur["w"]:
                cur["w"].append(r.get("lb"))
        else:
            cur = None
    return shut


def tally(v, left_out=(), end=None):
    """One pass's checks (sorted by time) -> hours per state, episodes (times each began) and closures.
    A closure miles away counts as 'closed_away', never 'closed': the pass's own closed hours are only closures at the pass.
    left_out = this pass's config/reports.json leave_out entries ({"from": '2026-12-21T11:54'[, "to": ...]}, or the bare 'from'
    minute) of closures the report leaves out (our misreads, a conditional closure): their checks count as 'closed_out', never
    'closed' (marked "left_out"). One rule with the page: reports_page.leave_out_hit(); 'to' also catches a misread split in two."""
    left_out = [x if isinstance(x, dict) else {"from": x} for x in left_out]
    rp.check_leave_out([{"pass": "?", "why": "-", **x} for x in left_out])  # full minutes only (a prefix matched too much)
    shut = closure_runs(v)
    out_i = set()
    for x in shut:
        if any(rp.leave_out_hit(o, x["a"].astimezone(timezone.utc).isoformat()) for o in left_out):  # a misread can be 'miles away' too (Stage Road 12-21)
            x["out"] = True
            out_i.update(x["i"])
    h, ep, prev = Counter(), Counter(), {}
    for i, r in enumerate(v):
        dt = min(GAP, v[i + 1]["_t"] - r["_t"]) if i + 1 < len(v) else timedelta(minutes=15)
        if end is not None:  # the last check's time never runs past the window's end (Pacific month end)
            dt = max(timedelta(0), min(dt, end - r["_t"]))
        lv, txt = r.get("lv") or "unknown", " ".join(str(r.get(k) or "") for k in ("lb", "cx", "ch"))
        if i in out_i:
            lv = "closed_out"
        elif away(r):
            lv = "closed_away"
        fl = {"seen": True, lv: True, "chains": bool(CHAIN.search(txt) and not NOCHAIN.search(str(r.get("cx") or r.get("ch") or "")))}
        cw = str(r.get("cx") or r.get("ch") or "")
        fl["must"] = bool(MUST.search(cw) and not cw.lower().startswith("on part"))
        for k, on in fl.items():
            if on:
                h[k] += hrs(dt)
                if not prev.get(k):
                    ep[k] += 1
            prev[k] = on
        for k in LEVELS:
            if k != lv:
                prev[k] = False
    return h, ep, shut


def cc_breakdown(rows, v, idx, end):
    """One California closure's checks -> hours per checkpoints() kind, and runs of checks with the same stored words
    (from, to, n, kind, the checkpoint words, the chains answer, our label). Hours use tally()'s rule (to the next check, capped
    at GAP and at the window's end)."""
    h, runs = Counter(), []
    for i, r in zip(idx, rows):
        dt = min(GAP, v[i + 1]["_t"] - r["_t"]) if i + 1 < len(v) else timedelta(minutes=15)
        dt = max(timedelta(0), min(dt, end - r["_t"]))
        k = checkpoints(r)
        h[k] += hrs(dt)
        key = (k, str(r.get("road") or ""), str(r.get("cx") or ""), str(r.get("lb") or ""))
        if runs and runs[-1]["key"] == key:
            runs[-1]["z"], runs[-1]["n"] = r["_t"], runs[-1]["n"] + 1
        else:
            runs.append({"key": key, "kind": k, "road": key[1], "cx": key[2], "lb": key[3], "a": r["_t"], "z": r["_t"], "n": 1})
    return {"h": {k: round(h[k], 1) for k in ("closed", "trucks", "rule", "none")}, "runs": runs}


def unmatched(entries, closures):
    """config leave_out entries that name no closure in this month's data (closures: pass -> closure_runs()): they leave
    nothing out, so the report says so instead of silently counting the closure they meant (a mistyped minute)."""
    return [x for x in entries if not any(rp.leave_out_hit(x, c["a"].astimezone(timezone.utc).isoformat())
                                          for c in closures.get(x["pass"], []))]


def main():
    req = json.load(open(os.path.join(drift.ROOT, "ops", "month-request.json")))
    y, m = map(int, req["month"].split("-"))
    wa, wfull = month_window(y, m)
    wz = min(wfull, datetime.now(timezone.utc).replace(second=0, microsecond=0))  # a run before the month ends counts to now;
    # the Window line keeps the whole month, so the page's window_end() = min(Made, window end) says '(to <date>)' for it
    a, z = wa.date(), (wz - timedelta(microseconds=1)).date()
    ds = [(a + timedelta(days=i)).isoformat() for i in range((z - a).days + 1)]
    drift.pull(ds)
    cfg = json.load(open(os.path.join(drift.ROOT, "config", "passes.json")))
    plist = cfg if isinstance(cfg, list) else next(v for v in cfg.values() if isinstance(v, list) and v and "slug" in v[0])
    P = {p["slug"]: p for p in plist}
    rpath = os.path.join(drift.ROOT, "config", "reports.json")  # closures the report leaves out, each with its reason (Q47)
    OUT = json.load(open(rpath)).get("leave_out", []) if os.path.exists(rpath) else []
    rp.check_leave_out(OUT)  # a 'from' shorter than a minute, or no reason: stop before counting anything
    st, seen = defaultdict(list), set()
    for d in ds:
        for r in drift.rows(os.path.join(drift.HDIR, f"{d}.jsonl")):
            if (r["t"], r.get("p")) not in seen and wa <= r["_t"] < wz:
                seen.add((r["t"], r.get("p")))
                st[r.get("p")].append(r)
    span = hrs(wz - wa)
    out, lbs, cxs, closures = {}, Counter(), Counter(), {}
    age_by_state = defaultdict(list)
    for p, v in st.items():
        v.sort(key=lambda r: r["_t"])
        for r in v:
            lbs[(P.get(p, {}).get("state"), r.get("lb"))] += 1
            cxs[(P.get(p, {}).get("state"), str(r.get("cx") or r.get("ch"))[:60])] += 1
            up = drift.up_time(r)
            if up:
                age_by_state[P.get(p, {}).get("state")].append(max(0, hrs(r["_t"] - up)))
        h, ep, shut = tally(v, [x for x in OUT if x["pass"] == p], end=wz)
        closures[p] = shut
        if P.get(p, {}).get("state") == "CA":
            for x in shut:
                x["cc"] = cc_breakdown([v[i] for i in x["i"]], v, x["i"], wz)
        out[p] = {"state": P.get(p, {}).get("state"), "name": P.get(p, {}).get("name"), "route": P.get(p, {}).get("route"), "checks": len(v),
                  "first": v[0]["t"], "hours": {k: round(x, 1) for k, x in h.items()}, "episodes": {k: ep[k] for k in ("closed", "closed_away", "closed_out", "chains", "must", "snowice")},
                  "closures": [{"from": x["a"].astimezone(timezone.utc).isoformat(), "last_seen": x["z"].astimezone(timezone.utc).isoformat(), "hours": round(hrs(x["z"] - x["a"]), 1), "said": x["w"],
                                "away": x["away"], "left_out": x["out"], **({"checkpoints_h": x["cc"]["h"]} if x.get("cc") else {})} for x in shut]}
    # camera v report
    cam = {"by_state": defaultdict(Counter), "by_pass": defaultdict(Counter), "runs": Counter()}
    streak = defaultdict(list)
    reads = [r for d in ds for r in drift.rows(os.path.join(drift.RDIR, f"{d}.jsonl")) if wa <= r["_t"] < wz]
    reads.sort(key=lambda r: r["_t"])
    for r in reads:
        we, k = b.collapse_v2(r.get("s")), float(r.get("k") or 0)
        if we not in ("bare", "snow") or k < drift.SHOW_K:
            continue
        c = [s for s in st.get(r.get("p"), []) if abs(s["_t"] - r["_t"]) <= drift.PAIR_GAP]
        if not c:
            continue
        s = min(c, key=lambda s: abs(s["_t"] - r["_t"]))
        off = drift.official(s.get("road"))
        up = drift.up_time(s)
        age = hrs(r["_t"] - up) if up else None
        band = "no time" if age is None else "<=2h" if age <= 2 else "2-6h" if age <= 6 else "6-12h" if age <= 12 else ">12h"
        key = f"cam {we} / report {off}"
        cam["by_state"][P.get(r["p"], {}).get("state")][(key, band)] += 1
        cam["by_pass"][r["p"]][key] += 1
        g = streak[(r["p"], r.get("c"))]
        if g and g[-1]["k"] == key and r["_t"] - g[-1]["z"] <= timedelta(hours=5):
            g[-1]["z"] = r["_t"]; g[-1]["n"] += 1
        else:
            g.append({"k": key, "a": r["_t"], "z": r["_t"], "n": 1})
    ev = Counter()
    for g in streak.values():
        for x in g:
            if x["k"] in ("cam snow / report bare", "cam bare / report snow"):
                ev[(x["k"], "1 reading" if x["n"] == 1 else "2" if x["n"] == 2 else "3+")] += 1
    L = [f"# {req['month']}: official pass reports at our checks, and our cameras", "",
         f"Made {datetime.now(timezone.utc):%Y-%m-%d %H:%MZ} by scripts/month_report.py, {ds[0]} to {ds[-1]} (UTC days). Aggregates only. {__doc__.split('per image is written.')[1].split('Trigger')[0].strip()}", "",
         "## Per pass (hours at our checks; episodes = times it began)", "", "| pass | state | from | hours seen | closed at the pass h (times) | closed miles away on the same road h (times) | any chain word h | chains or traction tires required h (times) | snow/ice h | caution h | clear h | no report h |", "|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for p, x in sorted(out.items(), key=lambda q: -(q[1]["hours"].get("closed", 0) * 100 + q[1]["hours"].get("chains", 0) + q[1]["hours"].get("snowice", 0))):
        h = x["hours"]
        L.append(f"| {p} | {x['state']} | {x['first'][:10]} | {h.get('seen', 0):.0f} | {h.get('closed', 0):.1f} ({x['episodes']['closed']}) | {h.get('closed_away', 0):.1f} ({x['episodes']['closed_away']}) | {h.get('chains', 0):.0f} | {h.get('must', 0):.1f} ({x['episodes']['must']}) | {h.get('snowice', 0):.0f} | {h.get('caution', 0):.0f} | {h.get('clear', 0):.0f} | {h.get('unknown', 0):.0f} |")
    L += ["", "## Closures seen (UTC; first to last check that said it)", ""] + [f"- {p}: {x['a']:%m-%d %H:%M} to {x['z']:%m-%d %H:%M} ({hrs(x['z'] - x['a']):.1f} h{', miles from the pass: not counted as closed' if x['away'] else ', left out by config/reports.json: not counted as closed' if x['out'] else ''}): {'; '.join(map(str, x['w']))}" for p, s in closures.items() for x in s]
    miss = unmatched(OUT, closures)
    if miss:  # a config line that names no closure leaves nothing out: say so, never silently (Q47 P3 12-30)
        L += ["", "Left out by config/reports.json but matching no closure in this data (nothing left out for these): "
              + "; ".join(f"{x['pass']} from {x['from']}" + (f" to {x['to']}" if x.get("to") else "") for x in miss)]
        print("WARNING leave_out matched no closure:", ", ".join(f"{x['pass']} {x['from']}" for x in miss))
    for x in OUT:  # a 'to' window could also catch a real closure: say how many it left out, so a reader can check them
        if x.get("to"):
            n = sum(rp.leave_out_hit(x, c["a"].astimezone(timezone.utc).isoformat()) for c in closures.get(x["pass"], []))
            L += ["", f"Left out by one config/reports.json window ({x['pass']} {x['from']} to {x['to']}): {n} closures."]
    cc_lines = [f"- {p} closure from {x['a']:%m-%d %H:%M}{' (left out)' if x['out'] else ''}: "
                + "; ".join(f"{k} {hh:.1f} h" for k, hh in x["cc"]["h"].items() if hh) + "\n"
                + "\n".join(f"  - {s['a']:%m-%d %H:%M} to {s['z']:%m-%d %H:%M} ({s['n']} checks): {s['kind']}; checkpoints: {s['road'] or '(none stored)'}; "
                             f"chains answer: {s['cx']}; our label: {s['lb']}" for s in x["cc"]["runs"])
                for p, sh in closures.items() for x in sh if x.get("cc")]
    if cc_lines:  # evidence for splitting Donner's uncertain hours (Q47): what the checkpoint feed said beside each closed check
        L += ["", "## California closures: what Caltrans's chain-control checkpoints said at each closed check (UTC)", "",
              "closed = a checkpoint closed the road to all traffic; trucks = closed to trucks only; rule = chain controls or other "
              "checkpoint words, no closure; none = no checkpoint words stored. Our label came from Caltrans's highway text.", ""] + cc_lines
    L += ["", f"Window (UTC): {wa:%Y-%m-%dT%H:%MZ} to {wfull:%Y-%m-%dT%H:%MZ} (the calendar month in Pacific time; read UTC day files "
          f"{ds[0]} to {ds[-1]}).",
          "", f"Calendar hours in the window: {span:.0f}.", "", "## Age of the official report at each check (hours since its own update time)", "", "| state | checks with a time | median | 75% | 90% | over 6 h | over 12 h |", "|---|---:|---:|---:|---:|---:|---:|"]
    for s, v in sorted(age_by_state.items(), key=lambda q: str(q[0])):
        v.sort(); n = len(v)
        L.append(f"| {s} | {n} | {v[n//2]:.1f} | {v[n*3//4]:.1f} | {v[n*9//10]:.1f} | {sum(x > 6 for x in v)/n:.0%} | {sum(x > 12 for x in v)/n:.0%} |")
    L += ["", "## Confident camera readings (k >= 0.7) against the report at the same check", "", "| state | pair | report age | readings |", "|---|---|---|---:|"]
    for s, c in sorted(cam["by_state"].items(), key=lambda q: str(q[0])):
        for (k, bnd), n in sorted(c.items()):
            L.append(f"| {s} | {k} | {bnd} | {n} |")
    L += ["", "Stretches on one camera where readings and report differ (readings in a row):", ""] + [f"- {k}, {n}: {c}" for (k, n), c in sorted(ev.items())]
    L += ["", "| pass | cam snow / report bare | cam bare / report snow | same |", "|---|---:|---:|---:|"]
    for p, c in sorted(cam["by_pass"].items(), key=lambda q: -(q[1]["cam snow / report bare"])):
        L.append(f"| {p} | {c['cam snow / report bare']} | {c['cam bare / report snow']} | {c['cam snow / report snow'] + c['cam bare / report bare']} |")
    L += ["", "## Wording seen (to check the rules above)", ""] + [f"- {s}: {t} ({n})" for (s, t), n in lbs.most_common(70)] + ["", "Chain answers:", ""] + [f"- {s}: {t} ({n})" for (s, t), n in cxs.most_common(45)]
    od = os.path.join(drift.ROOT, "docs", "research")
    open(os.path.join(od, f"month-{req['month']}.md"), "w").write("\n".join(L) + "\n")
    json.dump(out, open(os.path.join(od, f"month-{req['month']}.json"), "w"), indent=1)
    print("\n".join(L[:12]))


if __name__ == "__main__":
    main()
