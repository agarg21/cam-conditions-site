#!/usr/bin/env python3
"""Q21 step 1, SHADOW (owner 2026-11-30): run our student model on every camera image Sonnet reads, and log its
answer next to Sonnet's. Nothing on the site changes; the readings, gates and API calls stay exactly as they are.

  student_shadow.py stage   collect job, after read_cams.py read: copy this run's read images + their Sonnet rows
                            (readings/.read-now.jsonl) to readings/shadow-in/; writes n=<count> to $GITHUB_OUTPUT
  student_shadow.py run     shadow job (collect.yml, after the deploy): SigLIP embedding + the pinned student heads
                            (config/student.json, private HF student/), one row per image appended to the private HF
                            dataset shadow/<UTC date>.jsonl (one commit per run)

Shadow row (per image, private HF only; the public repo gets aggregates in a later report):
  {"t", "p", "c": as the readings row, "h": heads file, "a": student answer bare|snow|cant_tell, "q": its confidence,
   "pb": P(bare | usable), "pu": P(usable), "pf": P(snow falling) or null, "s", "k": Sonnet's lanes and confidence}
The answer uses the same rule as the engine's answer_t(): cant_tell when P(usable) < 0.5, else snow when
P(snow) >= the heads' snow_t, confidence = P(chosen) x P(usable).

Private files are downloaded to a temp folder, never into the Actions cache (fork PR runs can restore caches; only the
public SigLIP weights and pip wheels are cached).

Q21 step 2, CASCADE (owner D21): read_cams.read() calls student_answers() on the cameras due for a reading, before any
API call, when config/student.json has "cascade": true. The guardrails that decide whether the student may answer alone
live in read_cams.py; this module only embeds images and applies the heads, within a time budget.

  student_shadow.py need    collect job: exit 0 when the cascade is on and some read pass is in daylight/twilight
                            (so the CPU torch install only happens when a reading can happen)
"""
import glob
import json
import os
import shutil
import sys
import tempfile
import time
from datetime import datetime

try:  # 'need' and 'stage' run on the runner's bare Python (no numpy); only embedding and the heads need it
    import numpy as np
except ImportError:  # pragma: no cover
    np = None

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIR = os.path.join(ROOT, "readings")
READ_NOW = os.path.join(DIR, ".read-now.jsonl")
IN = os.path.join(DIR, "shadow-in")
REPO = os.environ.get("HF_DATASET", "agarg20/conditionsnow-cams")
CONFIG = os.path.join(ROOT, "config", "student.json")


def stage():
    n = 0
    shutil.rmtree(IN, ignore_errors=True)
    rows = []
    if os.path.exists(READ_NOW):
        for line in open(READ_NOW):
            try:
                r = json.loads(line)
            except ValueError:
                continue
            img = r.pop("img", None)
            if not img or not os.path.exists(img):
                continue
            os.makedirs(IN, exist_ok=True)
            r["f_img"] = f'{r["p"]}-{r["c"]}.jpg'
            shutil.copyfile(img, os.path.join(IN, r["f_img"]))
            rows.append(r)
    if rows:
        with open(os.path.join(IN, "rows.jsonl"), "w") as f:
            for r in rows:
                f.write(json.dumps(r, separators=(",", ":")) + "\n")
        n = len(rows)
    print(f"shadow: staged {n} images")
    out = os.environ.get("GITHUB_OUTPUT")
    if out:
        with open(out, "a") as f:
            f.write(f"n={n}\n")
    return 0


def proba(head, X):
    """sklearn StandardScaler + LogisticRegression, from the engine's JSON export; X (n, d) -> (n, n_classes)."""
    Z = (X - np.asarray(head["mean"], dtype=np.float64)) / np.asarray(head["scale"], dtype=np.float64)
    W = np.asarray(head["coef"], dtype=np.float64)
    b = np.asarray(head["intercept"], dtype=np.float64)
    s = Z @ W.T + b
    if W.shape[0] == 1:  # binary: P(classes[1]) = sigmoid
        p1 = 1.0 / (1.0 + np.exp(-s[:, 0]))
        return np.stack([1 - p1, p1], axis=1)
    s = s - s.max(axis=1, keepdims=True)  # multinomial
    e = np.exp(s)
    return e / e.sum(axis=1, keepdims=True)


def p_of(heads, name, X, cls):
    h = heads.get(name)
    if not isinstance(h, dict) or cls not in h.get("classes", []):
        return None
    return proba(h, X)[:, h["classes"].index(cls)]


def answers(heads, X):
    """Same rule as the engine's answer_t(heads, heads['lanes'], snow_t, x)."""
    n = len(X)
    pu = p_of(heads, "usable", X, "ok")
    pu = np.ones(n) if pu is None else pu
    ps = p_of(heads, "lanes", X, "snow")
    pf = p_of(heads, "falling", X, "y")
    t = float(heads.get("snow_t", 0.5))
    out = []
    for i in range(n):
        if pu[i] < 0.5:
            a, q = "cant_tell", 1 - pu[i]
        elif ps[i] >= t:
            a, q = "snow", ps[i] * pu[i]
        else:
            a, q = "bare", (1 - ps[i]) * pu[i]
        out.append({"a": a, "q": round(float(q), 3), "pb": round(float(1 - ps[i]), 3), "pu": round(float(pu[i]), 3),
                    "pf": None if pf is None else round(float(pf[i]), 3)})
    return out


def embed(model_id, paths):
    import torch
    from PIL import Image
    from transformers import AutoImageProcessor, SiglipVisionModel
    torch.set_num_threads(os.cpu_count() or 2)
    proc = AutoImageProcessor.from_pretrained(model_id)
    model = SiglipVisionModel.from_pretrained(model_id).eval()
    vs = []
    for i in range(0, len(paths), 16):
        ims = [Image.open(p).convert("RGB") for p in paths[i:i + 16]]
        with torch.no_grad():
            vs.append(model(**proc(images=ims, return_tensors="pt")).pooler_output.numpy().astype(np.float32))
    v = np.concatenate(vs)
    return v / np.linalg.norm(v, axis=1, keepdims=True)


def load_heads(cfg, token, tmp):
    from huggingface_hub import hf_hub_download
    return json.load(open(hf_hub_download(REPO, cfg["heads"], repo_type="dataset", token=token, cache_dir=tmp)))


SNOW_S = {"partly", "covered", "ice"}


def lanes(s):
    """Engine rule (train/student_v0.py lanes()): Sonnet road state -> lanes class, or None."""
    return "bare" if s == "bare" else "snow" if s in SNOW_S else None


def label_passes(heads, token, tmp, min_n, kind="snow"):
    """Q21 allow-list: passes the student's heads were trained on, counted from labels/train/ files up to the heads'
    training date with the engine's rule (usable, lanes bare/snow, k >= kmin, or the Opus audit agrees on the lanes;
    day + twilight). kind "snow": confident snow labels only (first rule, 2026-11-30: QUEUE 00b storm test, on a pass
    with no labels of its own the student calls a snowy road bare). kind "confident": any confident lanes label (Q21b,
    D21 as approved: >= 30 confident teacher labels per pass = the 'seen passes' backtest population).
    Returns ({pass: n} for passes with n >= min_n, files read, passes counted)."""
    from huggingface_hub import HfApi, hf_hub_download
    api = HfApi(token=token)
    upto = str(heads.get("trained", ""))[:10]
    files = sorted(f.path for f in api.list_repo_tree(REPO, "labels/train", repo_type="dataset")
                   if f.path.endswith(".jsonl") and (not upto or os.path.basename(f.path)[:10] <= upto))
    kmin = float(heads.get("kmin", 0.7))
    n, seen = {}, set()
    for f in files:
        for x in open(hf_hub_download(REPO, f, repo_type="dataset", token=token, cache_dir=tmp)):
            if not x.strip():
                continue
            r = json.loads(x)
            rd = r.get("reading")
            if not rd or r.get("path") in seen:
                continue
            seen.add(r.get("path"))
            if r.get("light") not in (None, "day", "twilight"):
                continue
            lane = lanes(rd.get("s")) if rd.get("u") == "ok" else None
            if not lane or (kind == "snow" and lane != "snow"):
                continue
            aud = r.get("audit_opus")
            ok = (lanes(aud.get("s")) == lane) if aud else float(rd.get("k") or 0) >= kmin
            if ok:
                n[r["pass"]] = n.get(r["pass"], 0) + 1
    return {p: k for p, k in n.items() if k >= min_n}, len(files), len(n)


def allow_list(cfg, heads, token, tmp):
    """{pass: n} the cascade may answer bare on, from config/student.json "allow"."""
    mode = cfg.get("allow")
    if mode == "all":  # D35 (owner 2026-12-07: "keep using our model wherever we can"): every pass, guardrails still apply
        class _All(dict):
            def __contains__(self, k):
                return True
        print("cascade: allow-list all passes (D35)")
        return _All()
    if mode in ("snow_labelled", "confident_labelled"):
        kind = "snow" if mode == "snow_labelled" else "confident"
        mn = int(cfg.get("allow_min_snow", 3) if kind == "snow" else cfg.get("allow_min_conf", 30))
        allow, nf, npass = label_passes(heads, token, tmp, mn, kind)
        print(f"cascade: allow-list {len(allow)} passes with >= {mn} {kind} labels "
              f"(of {npass} passes with any; {nf} label files)")
        return allow
    return {p: None for p in (mode or [])}


def student_answers(images, cfg, budget_s=150, token=None):
    """Cascade (Q21 step 2): {key: answers()-row} for {key: image path}. Stops embedding when the budget is spent (the
    rest go to Sonnet as before). Returns (answers, allow {pass: snow labels}, heads name); raises if torch or HF fail."""
    if np is None:
        raise RuntimeError("numpy missing")
    token = token or os.environ.get("HF_TOKEN")
    if not token:
        raise RuntimeError("no HF_TOKEN")
    t0 = time.time()
    tmp = tempfile.mkdtemp(prefix="cascade-")
    try:
        heads = load_heads(cfg, token, tmp)
        allow = allow_list(cfg, heads, token, tmp)
        keys = list(images)
        out = {}
        mid = heads.get("model", "google/siglip-base-patch16-224")
        for i in range(0, len(keys), 16):
            if time.time() - t0 > budget_s:
                print(f"cascade: time budget spent after {len(out)} of {len(keys)} images; Sonnet reads the rest")
                break
            ks = keys[i:i + 16]
            X = EMBED(mid, [images[k] for k in ks])
            for k, a in zip(ks, answers(heads, X.astype(np.float64))):
                out[k] = a
        print(f"cascade: student read {len(out)} images in {time.time() - t0:.0f}s")
        return out, allow, os.path.basename(cfg["heads"]).removesuffix(".json")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


_MODELS = {}


def embed_cached(model_id, paths):
    """embed() without reloading SigLIP for every batch."""
    import torch
    from PIL import Image
    if model_id not in _MODELS:
        from transformers import AutoImageProcessor, SiglipVisionModel
        torch.set_num_threads(os.cpu_count() or 2)
        _MODELS[model_id] = (AutoImageProcessor.from_pretrained(model_id), SiglipVisionModel.from_pretrained(model_id).eval())
    proc, model = _MODELS[model_id]
    ims = [Image.open(p).convert("RGB") for p in paths]
    with torch.no_grad():
        v = model(**proc(images=ims, return_tensors="pt")).pooler_output.numpy().astype(np.float32)
    return v / np.linalg.norm(v, axis=1, keepdims=True)


EMBED = embed_cached  # tests swap this for a fake


def need():
    """Exit 0 when the cascade is on and a read pass has sun >= read_cams.MIN_SUN now (else 1: skip the torch install)."""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from datetime import timezone
    import bakeoff
    import read_cams
    if not json.load(open(CONFIG)).get("cascade"):
        print("cascade off")
        return 1
    now = datetime.now(timezone.utc)
    ready = json.load(open(os.path.join(ROOT, "config", "passes.json")))["ready"]
    lit = [p["slug"] for p in ready if p.get("read", True)
           and bakeoff.sun_elevation(p["lat"], p["lon"], now) >= read_cams.MIN_SUN]
    print(f"cascade on; {len(lit)} read passes in daylight/twilight")
    return 0 if lit else 1


def run():
    rows_path = os.path.join(IN, "rows.jsonl")
    if not os.path.exists(rows_path):
        print("shadow: nothing staged")
        return 0
    rows = [json.loads(x) for x in open(rows_path) if x.strip()]
    token = os.environ.get("HF_TOKEN")
    if not token:
        print("shadow: no HF_TOKEN; skipping")
        return 0
    from huggingface_hub import HfApi, hf_hub_download
    from huggingface_hub.utils import EntryNotFoundError
    cfg = json.load(open(CONFIG))
    tmp = tempfile.mkdtemp(prefix="shadow-")
    heads = json.load(open(hf_hub_download(REPO, cfg["heads"], repo_type="dataset", token=token, cache_dir=tmp)))
    t0 = time.time()
    X = embed(heads.get("model", "google/siglip-base-patch16-224"), [os.path.join(IN, r["f_img"]) for r in rows])
    print(f"shadow: embedded {len(rows)} in {time.time() - t0:.0f}s")
    hname = os.path.basename(cfg["heads"]).removesuffix(".json")
    new = []
    for r, s in zip(rows, answers(heads, X.astype(np.float64))):
        new.append({"t": r["t"], "p": r["p"], "c": r["c"], "h": hname, **s, "s": r.get("s"), "k": r.get("k")})
    byday = {}
    for r in new:
        byday.setdefault(datetime.fromisoformat(r["t"]).date().isoformat(), []).append(r)
    api = HfApi(token=token)
    from huggingface_hub import CommitOperationAdd
    ops = []
    for d, rs in byday.items():
        name = f"shadow/{d}.jsonl"
        try:
            old = open(hf_hub_download(REPO, name, repo_type="dataset", token=token, cache_dir=tmp)).read()
        except EntryNotFoundError:
            old = ""
        have = {(x.get("t"), x.get("p"), x.get("c")) for x in map(json.loads, filter(str.strip, old.splitlines()))}
        add = [r for r in rs if (r["t"], r["p"], r["c"]) not in have]
        if not add:
            continue
        body = old + ("" if not old or old.endswith("\n") else "\n") + "".join(json.dumps(r, separators=(",", ":")) + "\n" for r in add)
        ops.append(CommitOperationAdd(name, body.encode()))
    if ops:
        api.create_commit(REPO, repo_type="dataset", operations=ops,
                          commit_message=f"shadow {os.environ.get('GITHUB_RUN_ID', 'local')}")
    shutil.rmtree(tmp, ignore_errors=True)
    from collections import Counter
    print("shadow:", len(new), "rows;", dict(Counter((r["a"], r["s"]) for r in new)))
    return 0


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    sys.exit({"stage": stage, "run": run, "need": need}.get(cmd, lambda: print(__doc__) or 2)())
