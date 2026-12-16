#!/usr/bin/env python3
"""Anthropic API bill for Conditions Now (owner 2026-11-30: "the only important part is we know our setup and steady state
bill for anthropic API usage").

Reads the private HF dataset's readings/<date>.jsonl (Sonnet live readings), readings/audit-<date>.jsonl (Opus re-reads,
"why" = storm | unsure | audit) and readings/ledger-<YYYY-MM>.json (dollars actually spent, from API usage), plus the repo's
docs/bakeoff/label-ledger.json (training labels and tests). Writes docs/costs.md: aggregates only, no per-image rows.

Per-read prices come from this month's ledger (dollars / reads); the model's usage-based cost is what the ledger adds up,
so the daily dollars here are estimates that sum to the ledger. Projection = mean of the last 7 complete UTC days x 30.

Run daily from .github/workflows/drift.yml. Env: HF_TOKEN. COSTS_LOCAL=1 reads readings/ as it is (tests).
"""
import json
import os
from collections import Counter
from datetime import datetime, timedelta, timezone

import read_cams  # Q22: the same "two readers agree" rule the pages use (stdlib only)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPO = os.environ.get("HF_DATASET", "agarg20/conditionsnow-cams")
RDIR = os.path.join(ROOT, "readings")
DAYS = 14
SONNET_READ, OPUS_READ = 0.0055, 0.0153   # fallback USD per read (measured 2026-11-29: 8 reads $0.044, 3 re-reads $0.046)
CAP = 40.0                                 # D11 readings cap, USD/month (scripts/read_cams.py MONTH_CAP_USD)
TOTAL_CAP = 50.0                           # D24 owner: recurring (steady-state) running cost <= $50/month; one-time costs separate


def settings_since():
    """First full UTC day at today's reading settings (config/student.json "settings_since"; bump it whenever a change to what
    gets read, or how, ships). The D24 projection uses only full days from then on, so older settings do not inflate it."""
    try:
        return datetime.strptime(json.load(open(os.path.join(ROOT, "config", "student.json")))["settings_since"], "%Y-%m-%d").date()
    except Exception:
        return None


def window(now):
    """Days to read back: at least DAYS, and always the whole month so far, because the price per read is the month's
    ledger dollars divided by the month's reads (a shorter window drops early reads and inflates the price)."""
    return max(DAYS, now.day - 1)


def pull(now):
    if os.environ.get("COSTS_LOCAL"):
        return
    from huggingface_hub import hf_hub_download
    os.makedirs(RDIR, exist_ok=True)
    names = []
    for k in range(window(now) + 1):
        d = (now - timedelta(days=k)).date()
        names += [f"{d.isoformat()}.jsonl", f"audit-{d.isoformat()}.jsonl"]
    months = {f"{now:%Y-%m}", f"{(now.replace(day=1) - timedelta(days=1)):%Y-%m}"}
    names += [f"ledger-{m}.json" for m in months]
    for n in names:
        try:
            p = hf_hub_download(REPO, f"readings/{n}", repo_type="dataset", token=os.environ["HF_TOKEN"], local_dir=ROOT)
        except Exception:
            continue  # missing day = nothing read


def rows(name):
    p = os.path.join(RDIR, name)
    if not os.path.exists(p):
        return []
    out = []
    for line in open(p):
        line = line.strip()
        if line:
            try:
                out.append(json.loads(line))
            except ValueError:
                pass
    return out


def main():
    now = datetime.now(timezone.utc)
    pull(now)
    days = [(now - timedelta(days=k)).date() for k in range(window(now), -1, -1)]
    per = {}
    for d in days:
        s = rows(f"{d.isoformat()}.jsonl")
        st = [r for r in s if str(r.get("m", "")).startswith("student")]  # Q21 cascade: no API call
        s = [r for r in s if not str(r.get("m", "")).startswith("student")]
        a = rows(f"audit-{d.isoformat()}.jsonl")
        why = Counter(r.get("why", "audit") for r in a)
        # Q22: Sonnet unsure (k < SHOW_K) but Sonnet and Opus both see snow -> the page shows "Two of our readers agree"
        two = [r for r in s if float(r.get("k") or 0) < read_cams.SHOW_K and read_cams.two_say_snow(r)]
        per[d] = {"sonnet": len(s), "batch": sum(1 for r in s if r.get("bt")), "student": len(st), "storm": why.get("storm", 0), "unsure": why.get("unsure", 0),
                  "obatch": sum(1 for r in a if r.get("bt")),  # D32: Opus second looks through batches (half price)
                  "audit": why.get("audit", 0), "two": len(two), "two_passes": len({r.get("p") for r in two}),
                  "passes": len({r.get("p") for r in s}), "storm_passes": len({r.get("p") for r in a if r.get("why") == "storm"})}

    led = {}
    p = os.path.join(RDIR, f"ledger-{now:%Y-%m}.json")
    if os.path.exists(p):
        led = json.load(open(p))
    month = [d for d in days if d.strftime("%Y-%m") == f"{now:%Y-%m}"]
    m_s = sum(per[d]["sonnet"] for d in month)
    m_o = sum(per[d]["storm"] + per[d]["unsure"] + per[d]["audit"] - per[d]["obatch"] / 2 for d in month)
    spent, a_usd = float(led.get("spent_usd", 0)), float(led.get("audit_usd", 0))
    m_b = sum(per[d]["batch"] for d in month)  # Q21c step 2: batch reads cost half (Message Batches)
    s_read = (spent - a_usd) / (m_s - m_b / 2) if m_s and spent else SONNET_READ
    o_read = a_usd / m_o if m_o and a_usd else OPUS_READ

    def usd(d):
        x = per[d]
        return (x["sonnet"] - x["batch"] / 2) * s_read + (x["storm"] + x["unsure"] + x["audit"] - x["obatch"] / 2) * o_read

    paid = [d for d in days if d < now.date() and per[d]["sonnet"]]  # full days with paid reads
    full = [d for d in days if d < now.date() and (per[d]["sonnet"] or per[d]["student"])]  # student-only days cost $0
    # Student-only mode (API credit empty, D30/D31): the newest full day has readings but no paid read. Then the projection is
    # a true $0; otherwise it averages paid days only, so $0 days before a top-up never understate the bill after it.
    off = bool(full) and not per[full[-1]]["sonnet"]
    full = [d for d in full if not paid or d > paid[-1]] if off else paid
    last7 = full[-7:]
    since = settings_since()
    cur = [d for d in full if since is None or d >= since][-7:]  # full days at today's settings
    basis = cur or last7
    avg = sum(usd(d) for d in basis) / len(basis) if basis else 0.0
    old7 = [d for d in paid if since is not None and d < since][-7:]
    old_avg = sum(usd(d) for d in old7) / len(old7) if old7 else 0.0
    storm_days = [d for d in basis if per[d]["storm"]]
    calm_days = [d for d in basis if not per[d]["storm"]]
    if off:
        how = f"last {len(basis)} full day(s), no paid reads"
    elif cur or since is None:
        how = f"last {len(basis)} full day(s) at today's settings" + (f" (from {since.isoformat()})" if since else "")
    else:
        how = (f"last {len(basis)} full day(s) at OLDER settings, so it overstates; first full day at today's settings is "
               f"{since.isoformat()}, reported the next morning")

    paid7 = paid[-7:]
    paid_avg = sum(usd(d) for d in paid7) / len(paid7) if paid7 else 0.0
    off_note = (f"- **Nothing is being billed now:** every reading after {max(paid).isoformat()} came from our own model. "
                f"When reads were last paid for ({paid7[0].isoformat()} to {paid7[-1].isoformat()}, {len(paid7)} full day(s), "
                f"{sum(1 for d in paid7 if per[d]['storm'])} with a storm) they cost ${paid_avg:.2f}/day, about ${paid_avg * 30:.0f}/month; "
                f"expect a bill again only after an API top-up (D30)." if off and paid7 else
                "- **Nothing is being billed now:** every reading comes from our own model." if off else "")

    lab = {}
    lp = os.path.join(ROOT, "docs", "bakeoff", "label-ledger.json")
    if os.path.exists(lp):
        lab = json.load(open(lp))
    jobs = lab.get("jobs", [])
    lab_month = sum(float(j.get("usd", 0)) + float(j.get("usd_main", 0)) + float(j.get("usd_audit", 0))
                    for j in jobs if str(j.get("date", "")).startswith(f"{now:%Y-%m}"))

    L = [f"# Anthropic API bill, Conditions Now ({now:%Y-%m-%d %H:%MZ})", "",
         "Aggregates only. Live readings = our student model first, then Sonnet when it is unsure (D21); 1 camera per calm pass every",
         "3 h in daylight (Q21c; calm Sonnet reads go through the Message Batches API at half price), 2 cameras about hourly when snow is seen or a winter alert is up; Opus re-reads Sonnet's unsure",
         "readings (k < 0.7) in storms, its unsure snow calls outside storms, and ~3% of calm ones (the last two only while spend is",
         "under pace) (D22, D24).",
         f"Readings stop for the month at the ${CAP:.0f} cap (D11). Training labels and tests are a separate ${lab.get('budget_usd', 40):.0f} total budget (D8).", "",
         "## This month", "",
         f"- Live readings: **${spent:.2f}** of ${CAP:.0f} (Opus re-reads ${a_usd:.2f}), {m_s} Sonnet reads ({m_b} at batch half price), {m_o} Opus re-reads.",
         f"- Measured price per read: Sonnet ${s_read:.4f} (batch ${s_read / 2:.4f}), Opus ${o_read:.4f}.",
         f"- Labels and tests this month: ${lab_month:.2f}; all time ${float(lab.get('spent_usd', 0)):.2f} of ${float(lab.get('budget_usd', 40)):.0f}.", "",
         f"- **Recurring running cost (live readings) projected: ${avg * 30:.0f}/month of the ${TOTAL_CAP:.0f} ceiling** (D24; {how})"
         + (": OVER, optimise before adding spend." if avg * 30 > TOTAL_CAP else "."),
         *([off_note] if off_note else []),
         f"- One-time costs (labels, tests) are outside the ceiling; any single one over $5 needs the owner's OK (D24).", "",
         "## Steady state", "",
         f"- {how[0].upper() + how[1:]}: **${avg:.2f}/day, about ${avg * 30:.0f}/month** for live readings.",
         (f"- Before {since.isoformat()} (older settings, last {len(old7)} full days): ${old_avg:.2f}/day, about ${old_avg * 30:.0f}/month."
          if cur and old7 else "- Older settings: none in the last 14 days." if cur and since else ""),
         (f"- Calm days ({len(calm_days)}): ${sum(usd(d) for d in calm_days) / len(calm_days):.2f}/day." if calm_days and not off else "- Calm days: none paid for at today's settings." if off else "- Calm days: none yet."),
         (f"- Days with a storm ({len(storm_days)}): ${sum(usd(d) for d in storm_days) / len(storm_days):.2f}/day." if storm_days else "- Storm days: none paid for at today's settings." if off else "- Storm days: none yet."),
         (f"- At that rate the ${CAP:.0f} cap is reached around day {int(CAP / avg) + 1} of a month; after that pages show no camera reading."
          if avg * 30 > CAP else f"- That fits under the ${CAP:.0f} cap."), "",
         f"- Snow shown because two readers agree (Sonnet unsure, Sonnet and Opus both see snow; D22), last {len(last7)} full days: "
         f"{sum(per[d]['two'] for d in last7)} readings on {sum(1 for d in last7 if per[d]['two'])} day(s).", "",
         "## By day (UTC)", "",
         "| day | passes read | Sonnet reads | of which batch (half price) | student alone (free) | Opus storm | Opus unsure snow | Opus audit | two agree (passes) | est. USD |",
         "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for d in days:
        x = per[d]
        if x["sonnet"] or x["student"] or x["storm"] or x["unsure"] or x["audit"]:
            L.append(f"| {d.isoformat()} | {x['passes']} | {x['sonnet']} | {x['batch']} | {x['student']} | {x['storm']} | {x['unsure']} | {x['audit']} | {x['two']} ({x['two_passes']}) | {usd(d):.2f} |")
    os.makedirs(os.path.join(ROOT, "docs"), exist_ok=True)
    open(os.path.join(ROOT, "docs", "costs.md"), "w").write("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
