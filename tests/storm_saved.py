#!/usr/bin/env python3
"""Storm check sets after sampling at save time (Q44, OWNER D61): scripts/storm_report.py export() must pick only frames our
archive really holds. Since 2026-12-30 09Z the collector drops most confidently bare frames (manifest 'saved' False), and
the old export built every camera's path for every run, so a picked frame that was never stored counted as 'missing' and
the owner's 100-image check set came out short. Here: made-up run folders and manifests (no network), a fake Hugging Face
module; the set holds only stored frames, misses nothing, and a run without a readable manifest still offers every camera
(as before). Run it after touching export() or saved_cams() in scripts/storm_report.py."""
import json
import os
import sys
import tempfile
import types
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
import storm_report as sr  # noqa: E402

bad = 0


def check(got, want, what):
    global bad
    if got != want:
        bad += 1
        print(f"WRONG {what}: got {got!r}, want {want!r}")


tmp = tempfile.mkdtemp()
files = {}  # path in the dataset -> local file


def put(path, data):
    loc = os.path.join(tmp, "hf", path)
    os.makedirs(os.path.dirname(loc), exist_ok=True)
    if isinstance(data, (dict, list)):
        json.dump(data, open(loc, "w"))
    else:
        from PIL import Image
        Image.new("RGB", (64, 48), data).save(loc)
    files[path] = loc


def fake_local(path):
    if path not in files:
        raise FileNotFoundError(path)
    return files[path]


# 1) saved_cams(): manifest rules
put("raw/2026-12-30/1000/manifest.json", {"cams": [
    {"pass": "donner-pass", "cam": 0, "saved": True},
    {"pass": "donner-pass", "cam": 1, "saved": False, "stored": False},  # sampled out
    {"pass": "donner-pass", "cam": 2, "saved": False},  # offline
    {"pass": "donner-pass", "cam": 7, "saved": True},  # not in config any more
    {"pass": "echo-summit", "cam": 1, "saved": True}]})
put("raw/2026-12-30/1015/manifest.json", {"fetched_at": "x"})  # no cams list
sr.hfraw.local = fake_local
check(sr.saved_cams("raw/2026-12-30/1000", "donner-pass", 3), [0], "only the stored camera of this pass")
check(sr.saved_cams("raw/2026-12-30/1000", "echo-summit", 2), [1], "other pass")
check(sr.saved_cams("raw/2026-12-30/1000", "lookout-pass", 2), [], "pass not in the run")
check(sr.saved_cams("raw/2026-12-30/1015", "donner-pass", 3), [0, 1, 2], "manifest without cams: every camera")
check(sr.saved_cams("raw/2026-12-30/1030", "donner-pass", 3), [0, 1, 2], "no manifest: every camera")

# 2) export(): 12 runs x 2 cameras, a third of the frames stored; one run without a manifest
start = datetime(2026, 12, 29, 18, 0, tzinfo=timezone.utc)
folders, stored = [], set()
for i in range(12):
    t = start + timedelta(minutes=15 * i)
    f = f"raw/2026-12-29/{t:%H%M}"
    folders.append(f)
    if i == 11:  # older-style run: no manifest, both images there
        for c in (0, 1):
            put(f"{f}/snoqualmie-pass/{c}.jpg", (90, 90, 90))
            stored.add(f"{f}/snoqualmie-pass/{c}.jpg")
        continue
    cams = []
    for c in (0, 1):
        keep = (i + c) % 3 == 0
        cams.append({"pass": "snoqualmie-pass", "cam": c, "saved": keep})
        if keep:
            put(f"{f}/snoqualmie-pass/{c}.jpg", (120, 120, 120))
            stored.add(f"{f}/snoqualmie-pass/{c}.jpg")
    put(f"{f}/manifest.json", {"cams": cams})

hub = types.ModuleType("huggingface_hub")
hub.HfApi = lambda token=None: object()
hub.hf_hub_download = lambda *a, **k: None
sys.modules["huggingface_hub"] = hub
os.environ["HF_TOKEN"] = "test"
sr.raw_folders = lambda api, d: list(folders) if d.isoformat() == "2026-12-29" else []
sr.ROOT = tmp
w = {"pass": "snoqualmie-pass", "since": start, "end": start + timedelta(hours=3)}
passes = {"snoqualmie-pass": {"lat": 47.42, "lon": -121.41, "cams": [{}, {}]}}
import io  # noqa: E402
import contextlib  # noqa: E402
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    n, c, _ = sr.export(w, passes, [], "test-set")
items = json.load(open(os.path.join(tmp, "review", "test-set", "items.json")))
check(n, len(stored), "every stored frame offered (fewer than 100 here)")
check(sorted(x["path"] for x in items), sorted(stored), "only stored frames in the set")
check("missing 0" in buf.getvalue(), True, f"no missing images ({buf.getvalue().strip()})")

print("storm_saved:", "all right" if not bad else f"{bad} wrong")
sys.exit(1 if bad else 0)
