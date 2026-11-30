#!/usr/bin/env python3
"""Read raw camera files from the private HF dataset whether they are loose or packed (Q12, OWNER D16a).

Loose: raw/<date>/<HHMM>/<pass>/<cam>.jpg (and the run's JSON) as collect.py saved them.
Packed (scripts/archive_pack.py): raw-packed/<date>/<HH>.tar (uncompressed tar, member name = the original
raw/... path) plus raw-packed/<date>/index.json {"files": {path: [shard, offset, size, hash]}}.

  local(path)        local file with that raw file's bytes (hf_hub_download when loose, else cut from the shard)
  read(path)         its bytes
  packed_days(api)   dates under raw-packed/ (sorted strings)
  packed_paths(d)    every raw path in that day's shards ([] if the day is not packed)
  run_folders(d)     sorted raw/<d>/<HHMM> folders from the packed index (what list_repo_tree(raw/<d>) gave)

Shards are downloaded whole (one hour, ~10-30 MB) and cached by hf_hub_download, so many frames of the same
hour cost one download. Stdlib only at import; huggingface_hub is imported on use.
"""
import json
import os
import re
import tempfile

REPO = os.environ.get("HF_DATASET", "agarg20/conditionsnow-cams")
PACKED = "raw-packed"
DAY = re.compile(r"raw/(\d{4}-\d{2}-\d{2})/")
_index = {}
_cut = None


def _tok():
    return os.environ.get("HF_TOKEN")


def _dl(path):
    from huggingface_hub import hf_hub_download
    return hf_hub_download(REPO, path, repo_type="dataset", token=_tok())


def packed_index(d):
    """{path: [shard, offset, size, hash]} for day d ('YYYY-MM-DD'); {} when the day is not packed."""
    if d not in _index:
        try:
            _index[d] = json.load(open(_dl(f"{PACKED}/{d}/index.json")))["files"]
        except Exception:  # noqa: BLE001 (404 = not packed; anything else: treat as not packed, caller re-raises)
            _index[d] = {}
    return _index[d]


def _from_shard(path, ent):
    global _cut
    shard, off, size = ent[0], int(ent[1]), int(ent[2])
    d = DAY.match(path).group(1)
    _cut = _cut or tempfile.mkdtemp(prefix="hfraw-")
    dest = os.path.join(_cut, path)
    if not os.path.exists(dest) or os.path.getsize(dest) != size:
        local = _dl(f"{PACKED}/{d}/{shard}")
        with open(local, "rb") as f:
            f.seek(off)
            data = f.read(size)
        if len(data) != size:
            raise IOError(f"short read {path} from {shard}: {len(data)} of {size}")
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        with open(dest + ".part", "wb") as g:
            g.write(data)
        os.replace(dest + ".part", dest)
    return dest


def local(path):
    """Local file path holding raw file `path`. Loose first; on any failure, the packed copy if the day has one."""
    m = DAY.match(path)
    if m and m.group(1) in _index and path in _index[m.group(1)]:
        return _from_shard(path, _index[m.group(1)][path])  # day already known packed: skip the 404 round trip
    try:
        return _dl(path)
    except Exception:
        if not m:
            raise
        ent = packed_index(m.group(1)).get(path)
        if ent is None:
            raise
        return _from_shard(path, ent)


def read(path):
    with open(local(path), "rb") as f:
        return f.read()


def packed_days(api):
    try:
        return sorted(f.path.split("/")[1] for f in api.list_repo_tree(REPO, PACKED, repo_type="dataset")
                      if re.fullmatch(PACKED + r"/\d{4}-\d{2}-\d{2}", f.path))
    except Exception:  # noqa: BLE001 (folder absent before the first pack)
        return []


def packed_paths(d):
    return sorted(packed_index(d))


def run_folders(d):
    return sorted({p.rsplit("/", 2)[0] if p.count("/") >= 4 else p.rsplit("/", 1)[0] for p in packed_index(d)})
