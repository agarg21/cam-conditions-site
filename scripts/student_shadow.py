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
"""
import glob
import json
import os
import shutil
import sys
import tempfile
import time
from datetime import datetime

import numpy as np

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
    sys.exit({"stage": stage, "run": run}.get(cmd, lambda: print(__doc__) or 2)())
