#!/usr/bin/env python3
"""summit_strips() picks its frames per pass (no network; fake HF). Idaho 511 refuses most runs: a pass whose summit image
was saved in only a few runs still gets those frames, even when another run lies nearer the 30-min target. Run after
touching summit_strips() or pick_strip_folders()."""
import json
import os
import sys
import tempfile
import types
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import build_site as b  # noqa: E402
import hfraw  # noqa: E402

tmp = tempfile.mkdtemp()
fetched = datetime(2026, 12, 22, 18, 57, tzinfo=timezone.utc)
# runs every 15 min, as collect does; the Idaho summit image saved only at 15:55 and 18:21 (an off-beat run)
runs = [fetched - timedelta(minutes=15 * k) for k in range(1, 15)] + [datetime(2026, 12, 22, 18, 21, tzinfo=timezone.utc),
                                                                     datetime(2026, 12, 22, 15, 55, tzinfo=timezone.utc)]
IDA = {datetime(2026, 12, 22, 18, 21, tzinfo=timezone.utc), datetime(2026, 12, 22, 15, 55, tzinfo=timezone.utc)}
files = {}
for t in runs:
    folder = f"raw/{t:%Y-%m-%d}/{t:%H%M}"
    cams = [{"pass": "wa", "cam": 0, "url": "https://images.wsdot.wa.gov/a.jpg", "saved": True,
             "lm": (t - timedelta(minutes=2)).isoformat()},
            {"pass": "id", "cam": 0, "url": "https://511.idaho.gov/map/Cctv/1", "saved": t in IDA}]
    files[f"{folder}/manifest.json"] = json.dumps({"fetched_at": t.isoformat(), "cams": cams})
    for c in cams:
        files[f'{folder}/{c["pass"]}/0.jpg'] = "jpg"


def local(path):
    p = os.path.join(tmp, "hf", path)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w") as fh:
        fh.write(files[path])
    return p


class Api:
    def __init__(self, token=None):
        pass

    def list_repo_tree(self, repo, path, repo_type=None):
        return [types.SimpleNamespace(path=f"{path}/{t:%H%M}") for t in runs if path.endswith(f"{t:%Y-%m-%d}")]


sys.modules["huggingface_hub"] = types.SimpleNamespace(HfApi=Api)
hfraw.local = local
b.SITE = os.path.join(tmp, "site")
b.card_file = lambda src, url: False
b.shrink_jpeg = lambda src, dst, w, quality=75: False
b.jpeg_size = lambda p: (240, 135)
os.environ["HF_TOKEN"] = "fake"
passes = [{"slug": "wa", "webcam": {"lead": 0}, "cams": [{"image": "https://images.wsdot.wa.gov/a.jpg"}]},
          {"slug": "id", "webcam": {"lead": 0}, "cams": [{"image": "https://511.idaho.gov/map/Cctv/1"}]},
          {"slug": "mt", "webcam": {"lead": 0}, "source": "mdt-rwis", "cams": [{"image": "https://mdt/x.jpg"}]}]
out = b.summit_strips(passes, fetched)
fail = 0


def check(what, got, want):
    global fail
    if got != want:
        fail += 1
        print("FAIL", what, "got", got, "want", want)


check("Idaho frames", [it[3].strftime("%H%M") for it in out.get("id", [])], ["1555", "1821"])
check("Idaho has no image time", [it[4] for it in out.get("id", [])], [False, False])
check("WSDOT 6 frames 30 min apart", len(out.get("wa", [])), 6)
check("WSDOT newest at 18:27 (target 18:27), not the off-beat 18:21",
      out["wa"][-1][3].strftime("%H%M") if out.get("wa") else None, "1825")
check("MDT never stripped", "mt" in out, False)
check("2 Idaho frames make a section", bool(b.strip_html(out.get("id", []), "X", "Idaho 511", timezone.utc)), True)
print("strip_pick:", "OK" if not fail else f"{fail} FAILED")
sys.exit(1 if fail else 0)
