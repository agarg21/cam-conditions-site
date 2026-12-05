#!/usr/bin/env python3
"""Drift check (Q18, owner 2026-11-29: "use such good ones to make sure our system doesn't drift or read too different").

Pairs each confident camera reading (Sonnet, k >= 0.7, lanes bare or snow; readings/<date>.jsonl in the private HF
dataset) with the official report for the same pass at the same collector check (status/<date>.jsonl, nearest row
within 30 min), and counts the pair as "fresh" only when the report says it was updated <= 2 h before the reading.
The report's road wording maps to lanes:
  bare    = bare / dry / wet wording with no snow or ice words ("Bare and wet", "Dry", "Bare and dry, wet in places")
  snow    = snow, ice, icy, compact, slush, packed ("Compact snow and ice", "Snow covered")
  partial = those words with "in places", "patches", "spots" ("Snow and ice in places", "Icy Patches"): reported
            separately; the report covers the whole pass and a camera one spot, so a bare camera is not an error
  skip    = anything else (no report, chain-control wording, frost only, closed)
Only reports that carry an updated time can be fresh: WSDOT, Idaho 511 and ODOT do; MDT and Caltrans chain controls
do not (shown under "all pairs" only).

Writes aggregates only (no per-image readings) to docs/bakeoff/drift-<YYYY-MM>.md, rolling DAYS days: snow and bare
precision / recall and the confusion table (Q19; every reading at any confidence, can't tell = a miss), per pass and per
camera agreement on fresh firm pairs, "we say snow / report bare", "we say bare / report snow", partial pairs, the
minutes the cameras led or trailed each report change, the Q21 cascade check (spot rows and shadow rows vs Sonnet; D21
rollback rule), and flags (pooled agreement < 85% over the last 3 days with
>= 10 pairs; one camera well below the other).

Trigger: push ops/drift-request.json (bump "requested"), or the daily schedule in .github/workflows/drift.yml.
Env: HF_TOKEN. DRIFT_LOCAL=1 skips the download and reads readings/ and history/ as they are (for tests).
"""
import json
import os
import re
import sys
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bakeoff as b  # noqa: E402  (collapse_v2; stdlib-only at import)
import read_cams  # noqa: E402  (Q22: the pages' "two readers agree" rule; stdlib-only at import)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPO = os.environ.get("HF_DATASET", "agarg20/conditionsnow-cams")
RDIR, HDIR = os.path.join(ROOT, "readings"), os.path.join(ROOT, "history")
SDIR = os.path.join(ROOT, "shadow")  # Q21 shadow rows (private HF shadow/<date>.jsonl), read for the cascade check only
DAYS = 7
SHOW_K = 0.7
FRESH = timedelta(hours=2)
PAIR_GAP = timedelta(minutes=30)
FLAG_PCT, FLAG_N, FLAG_DAYS = 0.85, 10, 3
LEAD_WINDOW = timedelta(hours=6)

SNOW = re.compile(r"\b(snow|ice|icy|compact(ed)?|slush|slushy|packed)\b")
PART = re.compile(r"\b(in places|patches|patchy|spots|spotty|areas)\b")
BARE = re.compile(r"\b(bare|dry|wet)\b")


def official(road):
    """Map one report's road wording to bare / snow / partial / skip (see the module docstring)."""
    t = (road or "").lower()
    if not t or re.search(r"no report|chain control|closed|closure|seasonal", t):
        return "skip"
    if SNOW.search(t):
        # "Bare and wet, with frost and ice in places" -> partial; "Snow and ice in places" -> partial
        return "partial" if PART.search(t) else "snow"
    if BARE.search(t):
        return "bare"
    return "skip"


def pull(ds):
    from huggingface_hub import hf_hub_download
    try:
        from huggingface_hub.errors import RemoteEntryNotFoundError as Missing
    except ImportError:
        from huggingface_hub.utils import EntryNotFoundError as Missing
    tok = os.environ["HF_TOKEN"]
    os.makedirs(RDIR, exist_ok=True)
    os.makedirs(HDIR, exist_ok=True)
    os.makedirs(SDIR, exist_ok=True)
    got = Counter()
    for d in ds:
        for path, local_dir, dest in ((f"readings/{d}.jsonl", RDIR, os.path.join(RDIR, f"{d}.jsonl")),
                                      (f"status/{d}.jsonl", HDIR, os.path.join(HDIR, f"{d}.jsonl")),
                                      (f"shadow/{d}.jsonl", SDIR, os.path.join(SDIR, f"{d}.jsonl"))):
            try:
                p = hf_hub_download(REPO, path, repo_type="dataset", token=tok, local_dir=local_dir)
                if os.path.abspath(p) != os.path.abspath(dest):
                    os.replace(p, dest)
                got[path.split("/")[0]] += 1
            except Missing:
                pass
    print("pulled", dict(got))


def rows(path):
    out = []
    try:
        for line in open(path):
            try:
                r = json.loads(line)
                r["_t"] = datetime.fromisoformat(r["t"])
                out.append(r)
            except (ValueError, KeyError, TypeError):
                pass
    except FileNotFoundError:
        pass
    return out


def up_time(r):
    try:
        return datetime.fromisoformat(r["up"]).astimezone(timezone.utc) if r.get("up") else None
    except (ValueError, TypeError):
        return None


def cam_title(passes, slug, c):
    cams = passes.get(slug, {}).get("cams", [])
    return cams[c].get("title", f"camera {c}") if isinstance(c, int) and 0 <= c < len(cams) else f"camera {c}"


def pct(a, n):
    return f"{a}/{n} ({a / n:.0%})" if n else "–"


def build(now, passes):
    a = now - timedelta(days=DAYS)
    ds = sorted({(a + timedelta(days=i)).date().isoformat() for i in range(DAYS + 1)} | {now.date().isoformat()})
    day_rows = [r for d in ds for r in rows(os.path.join(RDIR, f"{d}.jsonl")) if a <= r["_t"] <= now]
    reads = [r for r in day_rows if not str(r.get("m", "")).startswith("student")]  # Q21: student bare rows scored in cascade_check
    sreads = [r for r in day_rows if str(r.get("m", "")).startswith("student") and r.get("ms")]  # Q33: student snow (D33)
    stats = [r for d in ds for r in rows(os.path.join(HDIR, f"{d}.jsonl")) if a - PAIR_GAP <= r["_t"] <= now]
    by_pass = defaultdict(list)
    seen = set()
    for r in stats:
        if (r["t"], r.get("p")) in seen:
            continue
        seen.add((r["t"], r.get("p")))
        by_pass[r.get("p")].append(r)
    for v in by_pass.values():
        v.sort(key=lambda r: r["_t"])

    allp = []  # one per reading (any confidence) that found a status row; Q19 per-class tables use all of them
    n_conf = 0
    for r in reads:
        lanes = b.collapse_v2(r.get("s"))
        k = float(r.get("k") or 0)
        conf = k >= SHOW_K and lanes != "unknown"
        n_conf += conf
        cand = [s for s in by_pass.get(r.get("p"), []) if abs(s["_t"] - r["_t"]) <= PAIR_GAP]
        if not cand:
            continue
        s = min(cand, key=lambda s: abs(s["_t"] - r["_t"]))
        up = up_time(s)
        fresh = up is not None and timedelta(minutes=-10) <= r["_t"] - up <= FRESH
        allp.append({"p": r.get("p"), "c": r.get("c"), "t": r["_t"], "we": lanes, "k": k, "conf": conf,
                     "raw": r.get("s"), "off": official(s.get("road")), "fresh": fresh, "has_up": up is not None,
                     "two": k < SHOW_K and read_cams.two_say_snow(r), "opus": r.get("o") is not None})
    pairs = [x for x in allp if x["conf"]]  # the agreement tables score confident readings only, as before
    sp = []  # Q33: student snow calls (D33) paired the same way, kept out of the Sonnet tables above
    for r in sreads:
        cand = [s for s in by_pass.get(r.get("p"), []) if abs(s["_t"] - r["_t"]) <= PAIR_GAP]
        if not cand:
            continue
        s = min(cand, key=lambda s: abs(s["_t"] - r["_t"]))
        up = up_time(s)
        sp.append({"p": r.get("p"), "t": r["_t"], "off": official(s.get("road")),
                   "fresh": up is not None and timedelta(minutes=-10) <= r["_t"] - up <= FRESH})
    return reads, n_conf, pairs, by_pass, ds, allp, (len(sreads), sp)


GATES = ((SHOW_K, f"k >= {SHOW_K} (live)"), (0.5, "k >= 0.5"), (0.0, "no gate"))


def per_class(ps, gate):
    """Official firm wording as truth. Our answer at this gate: snow / bare, else can't tell (k below the gate or lanes
    unknown). Precision counts only answers; recall counts can't tell as a miss (Q19)."""
    firm = [x for x in ps if x["off"] in ("bare", "snow")]
    ans = lambda x: x["we"] if x["we"] in ("bare", "snow") and x["k"] >= gate else "cant"
    m = Counter((x["off"], ans(x)) for x in firm)
    out = {"n": len(firm), "m": m}
    for c in ("snow", "bare"):
        said = m[("snow", c)] + m[("bare", c)]
        truth = m[(c, "snow")] + m[(c, "bare")] + m[(c, "cant")]
        out[c] = (m[(c, c)], said, truth)
    out["answered"] = len(firm) - m[("snow", "cant")] - m[("bare", "cant")]
    return out


def class_section(title, ps):
    L = [f"### {title}", ""]
    firm = [x for x in ps if x["off"] in ("bare", "snow")]
    if not firm:
        return L + ["- No pairs with firm official wording yet.", ""]
    L += ["| gate | snow precision | snow recall | bare precision | bare recall | answered |",
          "|---|---:|---:|---:|---:|---:|"]
    for g, name in GATES:
        r = per_class(ps, g)
        (sh, ss, st), (bh, bs, bt) = r["snow"], r["bare"]
        L.append(f"| {name} | {pct(sh, ss)} | {pct(sh, st)} | {pct(bh, bs)} | {pct(bh, bt)} | {pct(r['answered'], r['n'])} |")
    m = per_class(ps, SHOW_K)["m"]
    L += ["", f"Confusion at the live gate (rows = official report, columns = our reading):", "",
          "| official \\ ours | snow | bare | can't tell |", "|---|---:|---:|---:|"]
    for o in ("snow", "bare"):
        L.append(f"| {o} | {m[(o, 'snow')]} | {m[(o, 'bare')]} | {m[(o, 'cant')]} |")
    return L + [""]


def agree_row(ps):
    firm = [x for x in ps if x["off"] in ("bare", "snow")]
    part = [x for x in ps if x["off"] == "partial"]
    return (len(firm), sum(x["we"] == x["off"] for x in firm),
            sum(x["we"] == "snow" and x["off"] == "bare" for x in firm),
            sum(x["we"] == "bare" and x["off"] == "snow" for x in firm),
            len(part), sum(x["we"] == "snow" for x in part))


def leads(slug, by_pass, reads):
    """Minutes from each official bare<->snow change to the cameras' own change to the same state (negative = cameras
    first). Official change time = the report's updated time when it has one, else the check that first saw it."""
    seq, last = [], None
    for s in by_pass.get(slug, []):
        v = official(s.get("road"))
        if v not in ("bare", "snow"):
            continue
        if last is not None and v != last:
            seq.append((up_time(s) or s["_t"], v))
        last = v
    runs = defaultdict(Counter)  # reading run -> confident lanes answers of its cameras
    for r in reads:
        if r.get("p") == slug and float(r.get("k") or 0) >= SHOW_K and b.collapse_v2(r.get("s")) != "unknown":
            runs[r["_t"].replace(second=0, microsecond=0)][b.collapse_v2(r.get("s"))] += 1
    cam = []  # one state per run: the cameras' majority; runs where they split are left out
    for t in sorted(runs):
        (w, n), *rest = runs[t].most_common()
        if not rest or rest[0][1] < n:
            cam.append((t, w))
    # a camera change counts once two runs in a row show the new state (one odd reading is not a change)
    flips = [(cam[i][0], cam[i][1]) for i in range(1, len(cam) - 1)
             if cam[i][1] != cam[i - 1][1] and cam[i + 1][1] == cam[i][1]]
    out = []
    for T, v in seq:
        near = [t for t, w in flips if w == v and abs(t - T) <= LEAD_WINDOW]
        if near:
            t = min(near, key=lambda t: abs(t - T))
            out.append((T, v, round((t - T).total_seconds() / 60)))
        else:
            before = [w for t, w in cam if T - LEAD_WINDOW <= t <= T]
            after = [w for t, w in cam if T < t <= T + LEAD_WINDOW]
            note = ("cameras already showed it" if before and all(w == v for w in before[-2:]) else
                    "no confident readings near it" if not before and not after else "cameras did not change to it")
            out.append((T, v, note))
    return out


def two_agree_section(allp):
    """Q22 (D22): readings the page shows as snow only because Sonnet was unsure (k < SHOW_K) and Sonnet and Opus both saw
    snow on the lanes. Scored against the official report like the rest: snow precision = report snow / (snow + bare)."""
    L = ["## Two readers agree (Q22, D22)", "",
         f"Readings shown as \"Cameras show snow on the lanes\" only because Sonnet was unsure (k < {SHOW_K}) and Sonnet and "
         "Opus both saw snow on a usable image. Without D22 the page would say \"can't tell\". Compared with confident Sonnet "
         "snow readings (k >= 0.7) on the same report wording.", "",
         "| readings | pairs | report snow | report bare | report partial | other/none | snow precision (firm) |",
         "|---|---:|---:|---:|---:|---:|---:|"]
    groups = (("two agree, fresh reports", [x for x in allp if x["two"] and x["fresh"]]),
              ("two agree, all reports", [x for x in allp if x["two"]]),
              ("Sonnet sure snow, fresh", [x for x in allp if x["conf"] and x["we"] == "snow" and x["fresh"]]),
              ("Sonnet sure snow, all", [x for x in allp if x["conf"] and x["we"] == "snow"]),
              ("Opus read, not two agree, all", [x for x in allp if x["opus"] and not x["two"] and not x["conf"]]))
    for name, g in groups:
        c = Counter(x["off"] for x in g)
        L.append(f"| {name} | {len(g)} | {c['snow']} | {c['bare']} | {c['partial']} | {c['skip']} | "
                 f"{pct(c['snow'], c['snow'] + c['bare'])} |")
    two = [x for x in allp if x["two"]]
    if two:
        days = Counter(x["t"].date().isoformat() for x in two)
        L += ["", "- Two-agree readings by UTC day: " + ", ".join(f"{d} {n}" for d, n in sorted(days.items()))
              + f"; passes: {len({x['p'] for x in two})}."]
    else:
        L += ["", "- No two-agree readings paired with a status check in the window."]
    return L + [""]


def student_snow_section(sn):
    """Q33 (D33): the student's own snow calls (P(snow) >= snow_gate, shown as "some snow or slush on the lanes") against the
    official report. Rule from the owner's D33 note: under 60% agree over 20+ fresh pairs -> raise snow_gate to 0.95."""
    n, sp = sn
    L = ["## Student snow calls (Q33, D33)", "",
         f"Our own image model's snow calls published without a second check ({n} in the window). Agree = report says snow or "
         "snow in places (partial). Rule: under 60% agree over 20+ fresh pairs -> raise snow_gate to 0.95.", "",
         "| pairs | n | report snow | report partial | report bare | other/none | agree (snow or partial, firm) |",
         "|---|---:|---:|---:|---:|---:|---:|"]
    for name, g in (("fresh reports", [x for x in sp if x["fresh"]]), ("all reports", sp)):
        c = Counter(x["off"] for x in g)
        L.append(f"| {name} | {len(g)} | {c['snow']} | {c['partial']} | {c['bare']} | {c['skip']} | "
                 f"{pct(c['snow'] + c['partial'], c['snow'] + c['partial'] + c['bare'])} |")
    if sp:
        days = Counter(x["t"].date().isoformat() for x in sp)
        L += ["", "- By UTC day: " + ", ".join(f"{d} {k}" for d, k in sorted(days.items()))
              + f"; passes: {len({x['p'] for x in sp})}."]
    return L + [""]


def cascade_check(now, ds, ucfg):
    """Q21 / D21 rollback check, aggregates only. Spot rows (Sonnet rows with x=spot) are a deterministic sample of the
    images the student would have answered alone: kind "bare" when P(usable) >= usable_min. A spot "bare" row where Sonnet
    says snow on the lanes with k >= SHOW_K is one the page would have shown bare. D21: roll back (cascade false) when that
    share passes 1% of student-bare answers. Shadow rows (student run on every Sonnet-read image) add a wider view: the
    student's confident bare (P(bare) >= bare_gate, confidence >= SHOW_K) vs Sonnet's confident lanes, before guardrails."""
    gate, umin = float(ucfg.get("bare_gate", 0.95)), float(ucfg.get("usable_min", 0.5))
    a = now - timedelta(days=DAYS)
    reads = [r for d in ds for r in rows(os.path.join(RDIR, f"{d}.jsonl")) if a <= r["_t"] <= now]
    shadow = [r for d in ds for r in rows(os.path.join(SDIR, f"{d}.jsonl")) if a <= r["_t"] <= now]
    days = sorted({r["_t"].date().isoformat() for r in reads if str(r.get("m", "")).startswith("student") or r.get("x")}
                  | {r["_t"].date().isoformat() for r in shadow})
    L = ["## Cascade check (Q21, D21 rollback rule)", "",
         f"Spot rows = Sonnet re-reads of a deterministic {float(ucfg.get('spot_check', 0.1)):.0%} of the images our student "
         "model would have answered alone. \"Snow shown bare\" = a spot row of kind bare where Sonnet says snow on the lanes "
         f"with k >= {SHOW_K}. D21: roll back (config/student.json \"cascade\": false) above 1%. Shadow = the student on every "
         f"image Sonnet read: its confident bare (P(bare) >= {gate}, confidence >= {SHOW_K}) vs Sonnet's confident lanes, before "
         "guardrails (allow-list, storm mode, official report), so it overstates what the page would show.", "",
         "| UTC day | student bare alone | student unusable | spot (bare) | spot bare: Sonnet snow | spot bare: Sonnet bare | "
         "shadow student-bare | of those Sonnet snow |", "|---|---:|---:|---:|---:|---:|---:|---:|"]
    flags, tot = [], Counter()
    for d in days:
        dr = [r for r in reads if r["_t"].date().isoformat() == d]
        sb = sum(str(r.get("m", "")).startswith("student") and r.get("s") == "bare" for r in dr)
        su = sum(str(r.get("m", "")).startswith("student") and r.get("s") != "bare" for r in dr)
        spot = [r for r in dr if r.get("x") == "spot" and float(r.get("pu") or 0) >= umin]
        conf = lambda r: float(r.get("k") or 0) >= SHOW_K
        ss = sum(b.collapse_v2(r.get("s")) == "snow" and conf(r) for r in spot)
        sk = sum(b.collapse_v2(r.get("s")) == "bare" and conf(r) for r in spot)
        sh = [r for r in shadow if r["_t"].date().isoformat() == d and r.get("a") == "bare"
              and float(r.get("pb") or 0) >= gate and float(r.get("q") or 0) >= SHOW_K]
        hs = sum(b.collapse_v2(r.get("s")) == "snow" and conf(r) for r in sh)
        for k_, v in (("sb", sb), ("su", su), ("sp", len(spot)), ("ss", ss), ("sk", sk), ("sh", len(sh)), ("hs", hs)):
            tot[k_] += v
        L.append(f"| {d} | {sb} | {su} | {len(spot)} | {ss} | {sk} | {len(sh)} | {hs} |")
    if not days:
        L.append("| (no cascade rows yet) | | | | | | | |")
    else:
        L.append(f"| **{DAYS}-day total** | {tot['sb']} | {tot['su']} | {tot['sp']} | {tot['ss']} | {tot['sk']} | {tot['sh']} | {tot['hs']} |")
    L.append("")
    if tot["sp"]:
        share = tot["ss"] / tot["sp"]
        L.append(f"- Snow shown bare, estimated from spot rows: {pct(tot['ss'], tot['sp'])} over {DAYS} days "
                 f"(D21 limit 1%; spot rows are a {float(ucfg.get('spot_check', 0.1)):.0%} sample, so small counts are noisy).")
        if share > 0.01:
            flags.append(f"Cascade: Sonnet says snow on {pct(tot['ss'], tot['sp'])} of bare spot checks (D21 roll-back limit 1%).")
    else:
        L.append("- No bare spot checks in the window yet.")
    if tot["sh"]:
        L.append(f"- Shadow (before guardrails): Sonnet says snow on {pct(tot['hs'], tot['sh'])} of the student's confident bare calls.")
    g = Counter(r.get("g") for r in reads if r.get("g"))
    if g:
        L.append("- Why the student sent images to Sonnet (row \"g\", 7 days): " + ", ".join(f"{k} {v}" for k, v in g.most_common()) + ".")
    gs = Counter(r.get("g") for r in reads if r.get("g") and float(r.get("pb") or 0) >= gate
                 and float(r.get("pb") or 0) * float(r.get("pu") or 0) >= SHOW_K)
    if gs:
        L.append(f"- Of those, images the student called bare with P(bare) >= {gate} and confidence >= {SHOW_K}: "
                 + ", ".join(f"{k} {v}" for k, v in gs.most_common()) + ".")
    return L, flags


def report(now, passes):
    reads, n_conf, pairs, by_pass, ds, allp, sn = build(now, passes)
    fresh = [x for x in pairs if x["fresh"]]
    L = [f"# Drift check: our camera readings vs official reports, {ds[0]} to {now:%Y-%m-%d %H:%MZ}", "",
         f"Rolling {DAYS} days, made {now:%Y-%m-%d %H:%MZ} by scripts/drift.py (Q18). Aggregates only; per-image readings "
         "stay in the private dataset. Readings run in daylight and twilight only.", "",
         "A pair = one confident reading (Sonnet pass-v4, k >= 0.7, lanes bare or snow) and the official report at the same "
         f"check. Fresh = the report says it was updated <= {FRESH.seconds // 3600} h before the reading. The report covers "
         "the whole pass and a camera one spot: partial wording (\"in places\", \"patches\") is listed apart, not scored.", "",
         "## Totals", "",
         f"- Readings in the window: {len(reads)}; confident: {n_conf}; paired with a status check: {len(pairs)}; "
         f"fresh: {len(fresh)}.",
         "- Official wording of fresh pairs: "
         + (", ".join(f"{k} {v}" for k, v in Counter(x["off"] for x in fresh).most_common()) or "none") + ".",
         "- Report wording of all pairs: "
         + (", ".join(f"{k} {v}" for k, v in Counter(x["off"] for x in pairs).most_common()) or "none") + ".", ""]
    n, ok, sb, bs, np_, ps = agree_row(fresh)
    L += [f"**Agreement on fresh firm pairs: {pct(ok, n)}** (we say snow / report bare {sb}; we say bare / report snow {bs}). "
          f"Partial wording: {np_} pairs, we said snow in {ps}.", ""]
    n2, ok2, sb2, bs2, _, _ = agree_row(pairs)
    L += [f"All pairs, fresh or not (includes MDT and stale reports): {pct(ok2, n2)} (snow/bare {sb2}, bare/snow {bs2}).", ""]

    L += ["## Per pass (fresh pairs)", "",
          "| pass | firm pairs | agree | we snow / report bare | we bare / report snow | partial pairs (we snow) | all pairs agree |",
          "|---|---:|---:|---:|---:|---:|---:|"]
    flags, stale_miss = [], []
    names = {p["slug"]: p["name"].split(" (")[0] for p in passes.values()}
    slugs = sorted({x["p"] for x in pairs}, key=lambda s: names.get(s, s))
    for slug in slugs:
        f_ = [x for x in fresh if x["p"] == slug]
        a_ = [x for x in pairs if x["p"] == slug]
        n, ok, sb, bs, np_, ps = agree_row(f_)
        n2, ok2, _, _, _, _ = agree_row(a_)
        if not f_:
            if n2 and ok2 < n2:
                stale_miss.append(f"{names.get(slug, slug)} {pct(ok2, n2)}")
            continue
        L.append(f"| {names.get(slug, slug)} | {n} | {pct(ok, n)} | {sb} | {bs} | {np_} ({ps}) | {pct(ok2, n2)} |")
        recent = [x for x in f_ if x["t"] >= now - timedelta(days=FLAG_DAYS)]
        rn, rok, *_ = agree_row(recent)
        if rn >= FLAG_N and rok / rn < FLAG_PCT:
            flags.append(f"{names.get(slug, slug)}: {pct(rok, rn)} on fresh firm pairs over the last {FLAG_DAYS} days "
                         f"(below {FLAG_PCT:.0%}).")
        cams = {}
        for c in sorted({x["c"] for x in f_}, key=str):
            cn, cok, *_ = agree_row([x for x in f_ if x["c"] == c])
            if cn:
                cams[c] = (cn, cok)
        good = {c: v for c, v in cams.items() if v[0] >= FLAG_N}
        if len(good) >= 2:
            rates = {c: v[1] / v[0] for c, v in good.items()}
            lo, hi = min(rates, key=rates.get), max(rates, key=rates.get)
            if rates[hi] - rates[lo] >= 0.20 and rates[lo] < FLAG_PCT:
                flags.append(f"{names.get(slug, slug)}: camera {lo} ({cam_title(passes, slug, lo)}) agrees {rates[lo]:.0%} vs {rates[hi]:.0%} "
                             "for the other: check its angle or lens.")
    if not fresh:
        L.append("| (no fresh pairs yet) | | | | | | |")
    L += ["", f"Passes with pairs but no fresh ones: {len({x['p'] for x in pairs} - {x['p'] for x in fresh})}"
          + (f"; their all-pairs misses: {', '.join(stale_miss)}." if stale_miss else ".")]
    L += ["", "## Per camera (fresh firm pairs)", "", "| pass | camera | pairs | agree |", "|---|---|---:|---:|"]
    for slug in slugs:
        for c in sorted({x["c"] for x in fresh if x["p"] == slug}, key=str):
            cn, cok, *_ = agree_row([x for x in fresh if x["p"] == slug and x["c"] == c])
            if cn:
                L.append(f"| {names.get(slug, slug)} | {cam_title(passes, slug, c)} | {cn} | {pct(cok, cn)} |")
    L += ["", "## Daily (fresh firm pairs, all passes)", "", "| UTC day | pairs | agree |", "|---|---:|---:|"]
    for d in ds:
        dn, dok, *_ = agree_row([x for x in fresh if x["t"].date().isoformat() == d])
        if dn:
            L.append(f"| {d} | {dn} | {pct(dok, dn)} |")
    L += ["", "## Per class: snow and bare (Q19)", "",
          "Every reading paired with a firm official report (bare or snow wording), at any confidence. Precision = of our "
          "snow (bare) answers, how many the report agrees with; recall = of the report's snow (bare) checks, how many we "
          "answered the same; \"can't tell\" counts as a miss. A report covers the whole pass and a camera one spot, so "
          "this is a check on drift, not ground truth. Partial wording is left out.", ""]
    L += class_section("Fresh pairs (report updated <= 2 h before)", [x for x in allp if x["fresh"]])
    L += class_section("All pairs (includes MDT and stale reports)", allp)
    L += two_agree_section(allp)
    L += student_snow_section(sn)
    L += ["## Lead time (official bare <-> snow changes)", ""]
    any_change = False
    for slug in sorted(by_pass, key=lambda s: names.get(s, s)):
        if slug not in names:
            continue
        for T, v, m in leads(slug, by_pass, reads):
            any_change = True
            when = f"{T:%Y-%m-%d %H:%MZ}"
            L.append(f"- {names[slug]}: report changed to {v} at {when}; "
                     + (f"cameras {abs(m)} min {'before' if m < 0 else 'after'}" if isinstance(m, int) else m) + ".")
    if not any_change:
        L.append("- No official change between bare and snow wording in the window.")
    try:
        ucfg = json.load(open(os.path.join(ROOT, "config", "student.json")))
    except (OSError, ValueError):
        ucfg = {}
    cl, cf_ = cascade_check(now, ds, ucfg)
    L += cl
    flags += cf_
    L += ["", "## Flags", ""] + ([f"- {f}" for f in flags] or ["- None."]) + [""]
    L += ["Agreeing fresh pairs are extra checks for the student model (Q6), not training labels.", ""]
    return L, flags


def main():
    now = datetime.now(timezone.utc)
    if os.environ.get("DRIFT_LOCAL") != "1":
        a = now - timedelta(days=DAYS)
        pull(sorted({(a + timedelta(days=i)).date().isoformat() for i in range(DAYS + 1)} | {now.date().isoformat()}))
    with open(os.path.join(ROOT, "config", "passes.json")) as f:
        passes = {p["slug"]: p for p in json.load(f)["ready"]}
    L, flags = report(now, passes)
    os.makedirs(os.path.join(ROOT, "docs", "bakeoff"), exist_ok=True)
    path = os.path.join(ROOT, "docs", "bakeoff", f"drift-{now:%Y-%m}.md")
    open(path, "w").write("\n".join(L) + "\n")
    print("\n".join(L))
    return 0


if __name__ == "__main__":
    sys.exit(main())
