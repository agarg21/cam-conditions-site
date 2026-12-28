#!/usr/bin/env python3
"""Swipe labelling batches (owner 2026-12-22: "a tinder like app ... last time labels were from the same pass, so it got
repetitive ... we will need diverse labels").

export  -> review/<set>/img/<id>.jpg (640 px) + review/<set>/items.json (id, path, pass, state, cam, when).
           Picks daylight images (sun >= 5 deg) from the last DAYS days of the private HF dataset, spread out on purpose:
           every pass gets a turn before any pass gets a second, at most PER_CAM per camera and PER_PASS per pass,
           never two images of one camera within 6 hours, spread over dates and hours, and weighted toward what
           teaches the student most: images it was unsure about (reading confidence k < 0.85), images it or Claude
           called snow, and storm days. Images already in an earlier review/ set are skipped.
           Model readings are NOT written to the repo (they stay in the private dataset).
Labels never enter this public repo (AGENTS: no per-image labels): the swipe app keeps them in its own store and Claude in
chat copies them to the private engine repo (cam-conditions-engine labels/human/<set>.jsonl).

Labels: bare | snow | partly | cant_tell (swipe right | left | down | up in the app).
Env: HF_TOKEN. Trigger: push ops/swipe-request.json {"mode": "export", "set": "...", "n": 200}.
"""
import glob
import io
import json
import os
import random
import sys
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hfraw  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPO = "agarg20/conditionsnow-cams"
DAYS = 21
PER_CAM = 2
PER_PASS = 6
MIN_SUN = 5.0
LABELS = {"bare", "snow", "partly", "cant_tell"}


def passes():
    with open(os.path.join(ROOT, "config", "passes.json")) as f:
        return {x["slug"]: x for x in json.load(f)["ready"]}


def sun(p, when):
    import bakeoff as b
    return b.sun_elevation(p["lat"], p["lon"], when)


def seen_paths():
    out = set()
    for f in glob.glob(os.path.join(ROOT, "review", "*", "items.json")):
        try:
            out.update(it.get("path") for it in json.load(open(f)))
        except Exception:
            pass
    return out


def day_readings(d):
    """Rows of readings/<d>.jsonl (student and Claude), or [] when the day has none."""
    from huggingface_hub import hf_hub_download
    try:
        p = hf_hub_download(REPO, f"readings/{d}.jsonl", repo_type="dataset", token=os.environ["HF_TOKEN"])
    except Exception:
        return []
    rows = []
    for line in open(p):
        try:
            rows.append(json.loads(line))
        except Exception:
            pass
    return rows


def storms():
    from huggingface_hub import hf_hub_download
    try:
        p = hf_hub_download(REPO, "readings/storms.json", repo_type="dataset", token=os.environ["HF_TOKEN"])
        return json.load(open(p))
    except Exception:
        return {}


def snowy(r):
    s = r.get("s")
    vals = s.values() if isinstance(s, dict) else ([s] if isinstance(s, str) else s or [])
    txt = " ".join(str(v) for v in vals).lower() + " " + str(r.get("o") or "").lower()
    return any(w in txt for w in ("snow", "slush", "ice", "partly"))


def candidates(ps, now):
    seen = seen_paths()
    out = []
    for i in range(DAYS):
        d = (now - timedelta(days=i + 1)).strftime("%Y-%m-%d")
        for r in day_readings(d):
            p, c, t = r.get("p"), r.get("c"), r.get("t")
            if p not in ps or c is None or not t:
                continue
            try:
                when = datetime.fromisoformat(t.replace("Z", "+00:00"))
            except Exception:
                continue
            if when.tzinfo is None:
                when = when.replace(tzinfo=timezone.utc)
            path = f"raw/{when:%Y-%m-%d}/{when:%H%M}/{p}/{c}.jpg"
            if path in seen or sun(ps[p], when) < MIN_SUN:
                continue
            k = float(r.get("k") or 0)
            out.append({"path": path, "pass": p, "state": ps[p].get("state", ""), "cam": c, "when": when,
                        "unsure": k < 0.85, "snow": snowy(r), "day": d})
    return out


def pick(cands, n, rnd, storm_days):
    """Round-robin over passes; inside a pass prefer unsure > snow > storm day > the rest; caps keep it varied."""
    def weight(x):
        return (2 if x["unsure"] else 0) + (2 if x["snow"] else 0) + (1 if x["day"] in storm_days else 0) + rnd.random()
    by_pass = defaultdict(list)
    for x in cands:
        by_pass[x["pass"]].append(x)
    for v in by_pass.values():
        v.sort(key=weight, reverse=True)
    chosen, per_cam, per_pass, last = [], Counter(), Counter(), {}
    order = list(by_pass)
    while len(chosen) < n:
        rnd.shuffle(order)
        added = False
        for p in order:
            if per_pass[p] >= PER_PASS:
                continue
            for x in by_pass[p]:
                key = (x["pass"], x["cam"])
                if per_cam[key] >= PER_CAM:
                    continue
                if key in last and abs((x["when"] - last[key]).total_seconds()) < 6 * 3600:
                    continue
                chosen.append(x); per_cam[key] += 1; per_pass[p] += 1; last[key] = x["when"]
                by_pass[p].remove(x); added = True
                break
            if len(chosen) >= n:
                break
        if not added:
            break
    rnd.shuffle(chosen)
    return chosen


def export(set_name, n):
    from PIL import Image
    ps = passes()
    now = datetime.now(timezone.utc)
    st = storms()
    storm_days = {str(v.get("start", ""))[:10] for v in (st.values() if isinstance(st, dict) else []) if isinstance(v, dict)}
    cands = candidates(ps, now)
    print(f"{len(cands)} daylight candidates from {len({c['pass'] for c in cands})} passes over {DAYS} days")
    chosen = pick(cands, n, random.Random(set_name), storm_days)
    out = os.path.join(ROOT, "review", set_name)
    os.makedirs(os.path.join(out, "img"), exist_ok=True)
    items = []
    for x in chosen:
        try:
            im = Image.open(io.BytesIO(hfraw.read(x["path"]))).convert("RGB")
        except Exception as ex:
            print("skip", x["path"], str(ex)[:80]); continue
        im.thumbnail((640, 640))
        iid = f"{len(items) + 1:03d}"
        im.save(os.path.join(out, "img", f"{iid}.jpg"), quality=80)
        items.append({"id": iid, "path": x["path"], "pass": x["pass"], "state": x["state"], "cam": x["cam"],
                      "when": x["when"].isoformat()})
    json.dump(items, open(os.path.join(out, "items.json"), "w"), indent=1)
    print(f"exported {len(items)} images: passes {len({i['pass'] for i in items})}, states "
          f"{dict(Counter(i['state'] for i in items))}, days {len({i['when'][:10] for i in items})}, "
          f"unsure {sum(x['unsure'] for x in chosen)}, snow {sum(x['snow'] for x in chosen)}")


def uncertain_candidates(ps, now, days, n_embed, rnd):
    """Batch 2+ (owner 2026-12-27: label where the model is unsure). Since the API outage, images the student is unsure
    about get no readings row at all, so sample the raw archive instead: packed days, a few UTC hours per day (one run
    folder per hour), daylight only, never an image from an earlier review set; spread round-robin over passes."""
    import hfraw
    from huggingface_hub import HfApi
    seen = seen_paths()
    api = HfApi(token=os.environ["HF_TOKEN"])
    pdays = [d for d in hfraw.packed_days(api) if d >= (now - timedelta(days=days)).strftime("%Y-%m-%d")]
    by_pass = defaultdict(list)
    for d in pdays:
        idx = hfraw.packed_index(d)
        folders = defaultdict(list)
        for path in idx:
            parts = path.split("/")
            if len(parts) == 5 and parts[4].endswith(".jpg"):
                folders[parts[2]].append(path)
        hours = defaultdict(list)
        for hhmm in folders:
            hours[hhmm[:2]].append(hhmm)
        for hh in rnd.sample(sorted(h for h in hours if 15 <= int(h) <= 23), k=min(3, sum(1 for h in hours if 15 <= int(h) <= 23))):
            hhmm = rnd.choice(hours[hh])
            for path in folders[hhmm]:
                _, d_, _, p, cf = path.split("/")
                if p not in ps or path in seen:
                    continue
                when = datetime.strptime(d_ + hhmm, "%Y-%m-%d%H%M").replace(tzinfo=timezone.utc)
                if sun(ps[p], when) < MIN_SUN:
                    continue
                by_pass[p].append({"path": path, "pass": p, "state": ps[p].get("state", ""), "cam": int(cf[:-4]) if cf[:-4].isdigit() else cf[:-4],
                                   "when": when, "day": d_})
    out, order = [], list(by_pass)
    for v in by_pass.values():
        rnd.shuffle(v)
    while len(out) < n_embed and any(by_pass.values()):
        for p in order:
            if by_pass[p] and len(out) < n_embed:
                out.append(by_pass[p].pop())
    print(f"uncertain: {len(pdays)} packed days, {len(out)} images to score from {len({x['pass'] for x in out})} passes")
    return out


def score_student(cands):
    """Adds pb, pu (pinned student heads, config/student.json) and flags: unsure = the site would give no answer or it
    sits near a line (0.1 <= P(bare) < 0.97, or 0.3 <= P(usable) < 0.7); snow = P(snow) >= 0.5."""
    import tempfile
    import numpy as np
    import hfraw
    import student_shadow as ss
    cfg = json.load(open(os.path.join(ROOT, "config", "student.json")))
    heads = ss.load_heads(cfg, os.environ["HF_TOKEN"], tempfile.mkdtemp())
    mid = heads.get("model", "google/siglip-base-patch16-224")
    ok = []
    for x in cands:
        try:
            x["local"] = hfraw.local(x["path"])
            from PIL import Image
            Image.open(x["local"]).convert("RGB")
            ok.append(x)
        except Exception as ex:
            print("skip", x["path"], str(ex)[:60])
    for i in range(0, len(ok), 16):
        ch = ok[i:i + 16]
        for x, a in zip(ch, ss.answers(heads, ss.embed_cached(mid, [x["local"] for x in ch]).astype(np.float64))):
            x["pb"], x["pu"] = a["pb"], a["pu"]
            x["unsure"] = (0.1 <= a["pb"] < 0.97 and a["pu"] >= 0.5) or (0.3 <= a["pu"] < 0.7)
            x["snow"] = a["pb"] <= 0.5
        if i % 160 == 0:
            print(f"  scored {i + len(ch)}/{len(ok)}", flush=True)
    return ok


def export_uncertain(set_name, n, prefix, days=14, n_embed=1400):
    from PIL import Image
    ps = passes()
    now = datetime.now(timezone.utc)
    rnd = random.Random(set_name)
    cands = score_student(uncertain_candidates(ps, now, days, n_embed, rnd))
    print(f"scored {len(cands)}: unsure {sum(x['unsure'] for x in cands)}, model-snow {sum(x['snow'] for x in cands)}")
    chosen = pick(cands, n, rnd, set())
    out = os.path.join(ROOT, "review", set_name)
    os.makedirs(os.path.join(out, "img"), exist_ok=True)
    items = []
    for x in chosen:
        im = Image.open(x["local"]).convert("RGB")
        im.thumbnail((640, 640))
        iid = f"{prefix}{len(items) + 1:03d}"
        im.save(os.path.join(out, "img", f"{iid}.jpg"), quality=80)
        items.append({"id": iid, "path": x["path"], "pass": x["pass"], "name": ps[x["pass"]].get("name", x["pass"]),
                      "state": x["state"], "cam": x["cam"], "when": x["when"].isoformat()})
    json.dump(items, open(os.path.join(out, "items.json"), "w"), indent=1)
    print(f"exported {len(items)} images: passes {len({i['pass'] for i in items})}, states "
          f"{dict(Counter(i['state'] for i in items))}, days {len({i['when'][:10] for i in items})}, "
          f"unsure {sum(x['unsure'] for x in chosen)}, model-snow {sum(x['snow'] for x in chosen)}")


if __name__ == "__main__":
    req = json.load(open(os.path.join(ROOT, "ops", "swipe-request.json")))
    if req["mode"] == "export":
        export(req["set"], int(req.get("n", 200)))
    elif req["mode"] == "uncertain":
        export_uncertain(req["set"], int(req.get("n", 200)), req.get("prefix", ""), int(req.get("days", 14)),
                         int(req.get("n_embed", 1400)))
