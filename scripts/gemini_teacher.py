#!/usr/bin/env python3
"""Gemini as a cheaper labeller (owner 2026-12-07: "Why are we not able to significantly get down the cost of teacher
model?"; GEMINI_API_KEY added by the owner). Same pass-v4 prompt and schema as Sonnet (scripts/bakeoff.py), scored against
the owner's own answers exactly like bakeoff humantest.

  python3 scripts/gemini_teacher.py probe           list models, one test call
  python3 scripts/gemini_teacher.py humantest       request in ops/gemini-request.json: {"sets": [...], "models": [...]}

Per-image readings -> private HF labels/humancheck/<set>-gemini-<model>-v4.jsonl; aggregates -> docs/bakeoff/<date>-gemini.md.
The key is read from the environment only and never printed.
"""
import base64
import json
import os
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bakeoff as b  # noqa: E402
import hfraw  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = "https://generativelanguage.googleapis.com/v1beta"


def key():
    k = os.environ.get("GEMINI_API_KEY", "")
    if not k:
        sys.exit("GEMINI_API_KEY is not set")
    return k


def call(url, body=None, tries=4):
    for t in range(tries):
        req = urllib.request.Request(url, method="POST" if body is not None else "GET",
                                     data=json.dumps(body).encode() if body is not None else None,
                                     headers={"content-type": "application/json", "x-goog-api-key": key()})
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            msg = " ".join(e.read().decode().split())[:400]
            if e.code in (429, 500, 503) and t < tries - 1:
                time.sleep(min(60, 8 * (t + 1)))
                continue
            raise RuntimeError(f"HTTP {e.code}: {msg}")


def schema():
    s = json.loads(json.dumps(b.TOOL_V4["input_schema"]))

    def strip(x):  # Gemini's response schema: drop keys it may not accept
        if isinstance(x, dict):
            x.pop("additionalProperties", None)
            for v in x.values():
                strip(v)
        elif isinstance(x, list):
            for v in x:
                strip(v)
    strip(s)
    return s


def read(model, jpeg_b64):
    """Try the full JSON schema (responseJsonSchema), then the OpenAPI subset (responseSchema), then plain JSON mode with
    the schema written into the prompt; remember which one the model accepts."""
    base = {"systemInstruction": {"parts": [{"text": b.SYSTEM_V4}]},
            "contents": [{"role": "user", "parts": [{"inline_data": {"mime_type": "image/jpeg", "data": jpeg_b64}},
                                                    {"text": "Read this camera image. Answer with the JSON object only."}]}]}
    full = b.TOOL_V4["input_schema"]
    modes = [MODE.get(model)] if MODE.get(model) else ["json_schema", "schema", "prompt"]
    last = None
    for m in modes:
        gc = {"responseMimeType": "application/json", "temperature": 0}
        body = json.loads(json.dumps(base))
        if m == "json_schema":
            gc["responseJsonSchema"] = full
        elif m == "schema":
            gc["responseSchema"] = schema()
        else:
            body["contents"][0]["parts"][1]["text"] += " Use exactly this JSON schema: " + json.dumps(full)
        body["generationConfig"] = gc
        try:
            out = call(f"{BASE}/models/{model}:generateContent", body)
        except RuntimeError as e:
            last = e
            if "HTTP 400" in str(e) and len(modes) > 1:
                continue
            raise
        MODE[model] = m
        text = "".join(p.get("text", "") for p in out["candidates"][0]["content"]["parts"])
        return json.loads(text), out.get("usageMetadata", {})
    raise last


MODE = {}


def probe():
    ms = call(f"{BASE}/models?pageSize=200")["models"]
    names = [m["name"].split("/")[-1] for m in ms if "generateContent" in m.get("supportedGenerationMethods", [])]
    print("models with generateContent:", ", ".join(n for n in names if "flash" in n or "lite" in n) or names[:20])
    rdir = os.path.join(ROOT, "review", "2026-11-28")
    it = json.load(open(os.path.join(rdir, "items.json")))[0]
    img = base64.b64encode(b.shrink(open(hfraw.local(it["path"]), "rb").read())[0]).decode()
    pick = json.load(open(os.path.join(ROOT, "ops", "gemini-request.json"))).get("models") or [n for n in names if "flash" in n][:1]
    for m in pick:
        try:
            r, u = read(m, img)
            print(f"{m}: ok via {MODE.get(m)}, reading {json.dumps(r)}; tokens in {u.get('promptTokenCount')} out {u.get('candidatesTokenCount')} thoughts {u.get('thoughtsTokenCount')}")
        except Exception as e:
            print(f"{m}: FAILED {str(e)[:200]}")


def humantest():
    req = json.load(open(os.path.join(ROOT, "ops", "gemini-request.json")))
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    lines = [f"# Gemini as labeller, {today} (pass-v4 prompt, scored against the owner's answers)", ""]
    from huggingface_hub import HfApi
    api = HfApi(token=os.environ["HF_TOKEN"])
    gap = float(req.get("gap_s", 4.5))  # free tier: stay under the per-minute request limit
    for set_name in req.get("sets", ["2026-11-28"]):
        rdir = os.path.join(ROOT, "review", set_name)
        items = {x["id"]: x for x in json.load(open(os.path.join(rdir, "items.json")))}
        human = json.load(open(os.path.join(rdir, "human.json")))
        ids = sorted(i for i in human if i in items)
        imgs = {i: base64.b64encode(b.shrink(open(hfraw.local(items[i]["path"]), "rb").read())[0]).decode() for i in ids}
        for m in req.get("models", []):
            got, err, tin, tout, t0 = {}, 0, 0, 0, time.time()
            for i in ids:
                try:
                    r, u = read(m, imgs[i])
                    got[i] = r
                    tin += u.get("promptTokenCount", 0)
                    tout += u.get("candidatesTokenCount", 0) + u.get("thoughtsTokenCount", 0)
                except Exception as e:
                    err += 1
                    print(f"{set_name} {m} {i}: {str(e)[:160]}")
                time.sleep(gap)
            tmp = f"/tmp/gem-{set_name}-{m}.jsonl"
            with open(tmp, "w") as f:
                for i in ids:
                    f.write(json.dumps({"id": i, "path": items[i]["path"], "light": items[i]["light"], "human": human[i],
                                        "v4": {"reading": got.get(i)}}) + "\n")
            api.upload_file(path_or_fileobj=tmp, repo_id=b.REPO, repo_type="dataset",
                            path_in_repo=f"labels/humancheck/{set_name}-gemini-{m}-v4.jsonl", commit_message="gemini re-test")

            def g(i, kmin=0.0):
                r = got.get(i)
                if not r:
                    return "error"
                c = b.collapse_v2(r.get("s"))
                return c if (c == "unknown" or float(r.get("k") or 0) >= kmin) else "unknown"
            lines += [f"## {m} on set {set_name}", "",
                      f"{len(ids)} images, {err} failed, {time.time() - t0:.0f} s. Tokens: {tin} in, {tout} out "
                      f"({tin / max(len(got), 1):.0f} in per image).", "",
                      "| light | k >= | answered | agrees (person sure) | says snow, person bare | says bare, person snow |",
                      "|---|---:|---:|---:|---:|---:|"]
            for light in (("day", "twilight"), ("night",)):
                sure = [i for i in ids if items[i]["light"] in light and human[i]["road"] != "unknown"]
                for kmin in (0.0, 0.7):
                    ans = [i for i in sure if g(i, kmin) in ("snow", "bare")]
                    a = sum(g(i, kmin) == human[i]["road"] for i in ans)
                    fs = sum(g(i, kmin) == "snow" and human[i]["road"] == "bare" for i in sure)
                    ms = sum(g(i, kmin) == "bare" and human[i]["road"] == "snow" for i in sure)
                    lines.append(f"| {'+'.join(light)} ({len(sure)} sure) | {kmin} | {len(ans)} | {a}/{len(ans)} | {fs} | {ms} |")
            dt = [i for i in ids if items[i]["light"] in ("day", "twilight") and human[i]["road"] != "unknown"]
            sn = [i for i in dt if human[i]["road"] == "snow"]
            said = [i for i in dt if g(i) == "snow"]
            lines += ["", f"Snow, day + twilight, no confidence bar: precision {sum(human[i]['road'] == 'snow' for i in said)}/{len(said)}, "
                      f"recall {sum(g(i) == 'snow' for i in sn)}/{len(sn)}.", ""]
    out = os.path.join(ROOT, "docs", "bakeoff", f"{today}-gemini.md")
    open(out, "w").write("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    {"probe": probe, "humantest": humantest}[sys.argv[1]]()
