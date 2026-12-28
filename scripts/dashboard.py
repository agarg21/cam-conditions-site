#!/usr/bin/env python3
"""Owner dashboard data (owner 2026-12-27: "a small dashboard ... analytics + gsc, how many pages built and how are
they doing, model performance, what are the next set of things ... daily refresh ... really concise").

Writes small public-safe CSVs to ops/dashboard/ (aggregates only, like the snapshots they come from):
  kpi.csv        one row: headline numbers
  daily.csv      date, gsc_clicks, gsc_impressions, ga_sessions, ga_real (GA days from ops/ga-snapshots/*.json)
  page_types.csv type, live, indexed, clicks_28d, impressions_28d, views_yday, real_yday
  top_pages.csv  top 10 pages by Search clicks (28 d)
  channels.csv   where yesterday's visits came from
  model.csv      what our model answered yesterday + the latest test on the owner's labels (ops/model-eval.json)
  next.csv       ops/NEXT.md: next up and waiting on (kept current by the operator)
Inputs: latest ops/ga-snapshots + ops/gsc-snapshots, https://conditionsnow.com/sitemap.xml, HF readings/<yesterday>.jsonl
(HF_TOKEN; skipped without it). The Claude 'Conditions Now' dashboard artifact is refreshed from these files daily.
"""
import csv
import glob
import json
import os
import re
import urllib.request
from collections import Counter
from datetime import datetime, timedelta, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "ops", "dashboard")
BASE = "https://conditionsnow.com"
REAL_S = 2  # GA 'real' visit: engaged (10 s+, 2 views or a key event) - same as the snapshots' engagedSessions


def kind(path):
    path = path.replace(BASE, "") or "/"
    if path.startswith("/passes/"):
        return "Pass pages"
    if path.startswith("/roads/"):
        return "Road pages"
    if re.match(r"^/states/[^/]+/cameras/", path):
        return "State camera pages"
    if path.startswith("/states/"):
        return "State pages"
    if path == "/":
        return "Home"
    return "Other"


GA_KIND = {"pass": "Pass pages", "road": "Road pages", "state_cameras": "State camera pages", "state": "State pages",
           "home": "Home"}


def write(name, rows, cols):
    with open(os.path.join(OUT, name), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        for r in rows:
            w.writerow({c: r.get(c, "") for c in cols})


def latest(folder):
    fs = sorted(glob.glob(os.path.join(ROOT, "ops", folder, "*.json")))
    return json.load(open(fs[-1])) if fs else {}


def sitemap():
    try:
        with urllib.request.urlopen(BASE + "/sitemap.xml", timeout=30) as r:
            return re.findall(r"<loc>([^<]+)</loc>", r.read().decode())
    except Exception as ex:  # noqa: BLE001
        print("sitemap not read:", ex)
        return []


def readings(day):
    tok = os.environ.get("HF_TOKEN")
    if not tok:
        return None
    try:
        from huggingface_hub import hf_hub_download
        p = hf_hub_download("agarg20/conditionsnow-cams", f"readings/{day}.jsonl", repo_type="dataset", token=tok)
        return [json.loads(x) for x in open(p) if x.strip()]
    except Exception as ex:  # noqa: BLE001
        print("readings not read:", ex)
        return None


def answer(r):
    m = str(r.get("m") or "")
    who = "Our model" if m.startswith("student") else "Claude" if m else "Other"
    s = r.get("s")
    s = s.get("lanes") if isinstance(s, dict) else s
    if r.get("u") not in (None, "ok"):
        return who, "can't tell"
    if s == "bare":
        return who, "bare"
    if s in ("partly", "covered", "ice", "snow"):
        return who, "snow"
    return who, "can't tell"


def main():
    os.makedirs(OUT, exist_ok=True)
    now = datetime.now(timezone.utc)
    ga, gsc = latest("ga-snapshots"), latest("gsc-snapshots")
    g = gsc.get("gsc", {})
    perf, prev = g.get("performance", {}), g.get("previous_period", {})
    yd = ga.get("windows", {}).get("yesterday", {})
    tot = yd.get("totals", {})

    # daily
    days = {}
    for r in g.get("daily", []):
        days.setdefault(r["date"], {})["gsc_clicks"] = r.get("clicks")
        days[r["date"]]["gsc_impressions"] = r.get("impressions")
    for f in sorted(glob.glob(os.path.join(ROOT, "ops", "ga-snapshots", "*.json"))):
        w = json.load(open(f)).get("windows", {}).get("yesterday", {})
        if w.get("start") and w.get("start") == w.get("end"):
            t = w.get("totals", {})
            days.setdefault(w["start"], {}).update(ga_sessions=t.get("sessions"), ga_real=t.get("engagedSessions"))
    cutoff = (now - timedelta(days=28)).strftime("%Y-%m-%d")
    write("daily.csv", [dict(date=d, **v) for d, v in sorted(days.items()) if d >= cutoff],
          ["date", "gsc_clicks", "gsc_impressions", "ga_sessions", "ga_real"])

    # pages
    urls = sitemap()
    insp = {u["url"]: u.get("indexed") for u in g.get("priority_inspection", {}).get("urls", [])}
    pr = {r["url"]: r for r in perf.get("page_rows", [])}
    types = {}
    for u in urls:
        t = types.setdefault(kind(u), Counter())
        t["live"] += 1
        t["indexed"] += 1 if insp.get(u) else 0
        t["clicks_28d"] += pr.get(u, {}).get("clicks", 0)
        t["impressions_28d"] += pr.get(u, {}).get("impressions", 0)
    for k in yd.get("page_kinds", []):
        t = types.setdefault(GA_KIND.get(k["kind"], "Other"), Counter())
        t["views_yday"] += k.get("screenPageViews", 0)
        t["real_yday"] += k.get("engagedSessions", 0)
    order = ["Pass pages", "Road pages", "State camera pages", "State pages", "Home", "Other"]
    write("page_types.csv", [dict(type=k, **types[k]) for k in order if k in types],
          ["type", "live", "indexed", "clicks_28d", "impressions_28d", "views_yday", "real_yday"])
    top = sorted(perf.get("page_rows", []), key=lambda r: (-r["clicks"], -r["impressions"]))[:10]
    write("top_pages.csv", [{"page": r["url"].replace(BASE, "") or "/", "type": kind(r["url"]), "clicks_28d": r["clicks"],
                             "impressions_28d": r["impressions"], "position": round(r["average_position"], 1)} for r in top],
          ["page", "type", "clicks_28d", "impressions_28d", "position"])

    # channels
    write("channels.csv", [{"channel": c["sessionDefaultChannelGroup"], "sessions": c["sessions"],
                            "real": c["engagedSessions"]} for c in yd.get("channels", [])], ["channel", "sessions", "real"])

    # model
    rows = []
    yday = (now - timedelta(days=1)).strftime("%Y-%m-%d")
    rd = readings(yday)
    if rd is not None:
        c = Counter(answer(r) for r in rd)
        for (who, a), n in sorted(c.items()):
            rows.append({"group": f"Readings {yday}", "metric": f"{who}: {a}", "value": n, "note": ""})
    try:
        for e in json.load(open(os.path.join(ROOT, "ops", "model-eval.json"))):
            rows.append({"group": e["group"], "metric": e["metric"], "value": e["value"], "note": e.get("note", "")})
    except Exception as ex:  # noqa: BLE001
        print("model-eval not read:", ex)
    write("model.csv", rows, ["group", "metric", "value", "note"])

    # next
    nx = []
    try:
        sec = None
        for line in open(os.path.join(ROOT, "ops", "NEXT.md")):
            if line.startswith("## "):
                sec = line[3:].strip()
            elif line.startswith("- ") and sec:
                nx.append({"list": sec, "item": line[2:].strip()})
    except OSError:
        pass
    write("next.csv", nx, ["list", "item"])

    # kpi
    kpi = {"as_of": now.strftime("%Y-%m-%dT%H:%MZ"), "gsc_through": gsc.get("data_through", ""),
           "gsc_clicks_28d": perf.get("latest_known_clicks", ""), "gsc_impressions_28d": perf.get("latest_known_impressions", ""),
           "gsc_position_28d": perf.get("latest_known_average_position", ""), "gsc_clicks_prev_28d": prev.get("latest_known_clicks", ""),
           "ga_day": yd.get("start", ""), "ga_sessions_yday": tot.get("sessions", ""), "ga_real_yday": tot.get("engagedSessions", ""),
           "pages_live": len(urls), "pages_indexed": sum(1 for u in urls if insp.get(u))}
    write("kpi.csv", [kpi], list(kpi))
    print(json.dumps(kpi))


if __name__ == "__main__":
    main()
