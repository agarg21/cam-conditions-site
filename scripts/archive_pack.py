#!/usr/bin/env python3
"""Pack complete days of raw/ into hourly tar shards (Q12, docs/plan/archive.md step 3; OWNER D16a approved).

For each day to pack (default: indexed complete days at least 2 days old that are not packed yet):
  1. list raw/<date>/ (path, size, hash) and download it (snapshot_download, that folder only)
  2. write raw-packed/<date>/<HH>.tar per UTC hour (uncompressed; member name = original raw/... path)
     and raw-packed/<date>/index.json {"files": {path: [shard, offset, size, hash]}}
  3. verify locally: every member read back at its offset equals the downloaded file and the listed size,
     and its sha256 equals the dataset's LFS sha256 where the listing has one. Any mismatch: stop, no commit.
  4. one HF commit per day: add the shards + index.json and (with --delete) delete the loose raw/<date>/ folder.
     Nothing is lost: the files are in the shards and still in the dataset's git history.
  5. after the commit, re-read a sample of 25 frames through scripts/hfraw.py and compare bytes.

  archive_pack.py [--days 2026-11-26,2026-11-27] [--delete] [--dry-run] [--max N]
Reads ops/archive-request.json keys "pack" (list of days) and "delete" when run from the workflow.
Writes docs/plan/archive-pack.md (aggregates only). Needs HF_TOKEN.
"""
import hashlib
import json
import os
import random
import re
import shutil
import sys
import tarfile
import tempfile
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import hfraw  # noqa: E402

REPO = hfraw.REPO
REPORT = os.path.join(ROOT, "docs", "plan", "archive-pack.md")
MIN_AGE_DAYS = 2  # leave yesterday loose a day longer for jobs started on old code


def content_hash(f):
    lfs = getattr(f, "lfs", None)
    sha = getattr(lfs, "sha256", None) or (lfs.get("sha256") if isinstance(lfs, dict) else None)
    return sha or getattr(f, "xet_hash", None) or f.blob_id, bool(sha)


def list_day(api, d):
    out = []
    for f in api.list_repo_tree(REPO, f"raw/{d}", recursive=True, repo_type="dataset"):
        if hasattr(f, "size"):
            h, is_sha = content_hash(f)
            out.append((f.path, f.size or 0, h, is_sha))
    return out


def build_shards(d, files, src, dst):
    """Write <dst>/<HH>.tar from files under src; return {path: [shard, off, size, hash]}, problems."""
    by_hour = defaultdict(list)
    for path, size, h, is_sha in files:
        hh = path.split("/")[2][:2]
        by_hour[hh].append((path, size, h, is_sha))
    index, problems = {}, []
    os.makedirs(dst, exist_ok=True)
    for hh, items in sorted(by_hour.items()):
        name = f"{hh}.tar"
        tpath = os.path.join(dst, name)
        with tarfile.open(tpath, "w", format=tarfile.GNU_FORMAT) as tar:
            for path, size, h, is_sha in sorted(items):
                local = os.path.join(src, path)
                if not os.path.exists(local):
                    problems.append(f"missing download {path}")
                    continue
                ti = tar.gettarinfo(local, arcname=path)
                ti.uid = ti.gid = 0
                ti.uname = ti.gname = ""
                ti.mode = 0o644
                with open(local, "rb") as f:
                    tar.addfile(ti, f)
        with tarfile.open(tpath, "r") as tar:
            offs = {m.name: (m.offset_data, m.size) for m in tar.getmembers()}
        with open(tpath, "rb") as t:
            for path, size, h, is_sha in sorted(items):
                if path not in offs:
                    continue
                off, n = offs[path]
                t.seek(off)
                data = t.read(n)
                orig = open(os.path.join(src, path), "rb").read()
                if data != orig or n != size:
                    problems.append(f"mismatch {path} (tar {n}, listed {size})")
                elif is_sha and hashlib.sha256(data).hexdigest() != h:
                    problems.append(f"sha256 differs {path}")
                index[path] = [name, off, n, h]
    return index, problems


def days_to_pack(api, today, req_days):
    if req_days:
        return sorted(req_days)
    have_raw = sorted(f.path.split("/")[1] for f in api.list_repo_tree(REPO, "raw", repo_type="dataset")
                      if re.fullmatch(r"raw/\d{4}-\d{2}-\d{2}", f.path))
    packed = set(hfraw.packed_days(api))
    from huggingface_hub import hf_hub_download
    try:
        indexed = {a["date"] for a in json.load(open(hf_hub_download(REPO, "index/days.json", repo_type="dataset",
                                                                      token=os.environ["HF_TOKEN"])))}
    except Exception:  # noqa: BLE001
        indexed = set()
    cut = (today - timedelta(days=MIN_AGE_DAYS)).isoformat()
    return [d for d in have_raw if d <= cut and d in indexed and d not in packed]


def report(rows, now, delete):
    lines = ["# Archive packing (Q12, OWNER D16a)", "",
             f"Updated {now:%Y-%m-%d %H:%MZ} by scripts/archive_pack.py. Aggregates only. Each day's raw/ folder becomes "
             "24 hourly tar shards under raw-packed/<date>/ plus index.json; jobs read frames through scripts/hfraw.py.", "",
             "| day | files | shards | size | loose files deleted | sample re-read | packed at |",
             "|---|---:|---:|---:|---|---|---|"]
    old = []
    if os.path.exists(REPORT):
        old = [x for x in open(REPORT).read().splitlines() if re.match(r"\| \d{4}-\d{2}-\d{2} \|", x)]
    new_days = {r["day"] for r in rows}
    keep = [x for x in old if x.split("|")[1].strip() not in new_days]
    add = [f"| {r['day']} | {r['files']:,} | {r['shards']} | {r['bytes'] / 1e6:,.0f} MB | {'yes' if r['deleted'] else 'no'} | "
           f"{r['sample']} | {r['at']} |" for r in rows]
    lines += sorted(keep + add)
    os.makedirs(os.path.dirname(REPORT), exist_ok=True)
    open(REPORT, "w").write("\n".join(lines) + "\n")


def main():
    args = sys.argv[1:]
    req = {}
    try:
        req = json.load(open(os.path.join(ROOT, "ops", "archive-request.json")))
    except (OSError, ValueError):
        pass
    # the request's day list applies to the push that carries it; the nightly cron picks days itself
    req_days = (req.get("pack") or []) if os.environ.get("GITHUB_EVENT_NAME", "push") == "push" else []
    if "--days" in args:
        req_days = [x for x in args[args.index("--days") + 1].split(",") if x]
    delete = "--delete" in args or bool(req.get("delete"))
    dry = "--dry-run" in args
    nmax = int(args[args.index("--max") + 1]) if "--max" in args else 3
    if not os.environ.get("HF_TOKEN"):
        print("HF_TOKEN not set")
        return 1
    from huggingface_hub import CommitOperationAdd, CommitOperationDelete, HfApi, snapshot_download
    api = HfApi(token=os.environ["HF_TOKEN"])
    now = datetime.now(timezone.utc)
    today = now.date()
    todo = [d for d in days_to_pack(api, today, req_days) if date.fromisoformat(d) < today - timedelta(days=1)][:nmax]
    print("to pack:", todo or "nothing", "delete" if delete else "keep loose", "(dry run)" if dry else "")
    rows = []
    for d in todo:
        files = list_day(api, d)
        if not files:
            print(d, "no loose files (already packed?)")
            continue
        work = tempfile.mkdtemp(prefix=f"pack-{d}-")
        src, dst = os.path.join(work, "src"), os.path.join(work, "dst")
        snapshot_download(REPO, repo_type="dataset", allow_patterns=[f"raw/{d}/**"], local_dir=src,
                          token=os.environ["HF_TOKEN"], max_workers=8)
        index, problems = build_shards(d, files, src, dst)
        nbytes = sum(e[2] for e in index.values())
        print(f"{d}: {len(files)} files listed, {len(index)} packed in {len({e[0] for e in index.values()})} shards, "
              f"{nbytes / 1e6:.0f} MB, problems {len(problems)}")
        if problems or len(index) != len(files):
            print("STOP", d, problems[:10])
            shutil.rmtree(work, ignore_errors=True)
            return 2
        json.dump({"v": 1, "day": d, "made": now.isoformat(timespec="seconds"), "files": index},
                  open(os.path.join(dst, "index.json"), "w"))
        ops = [CommitOperationAdd(f"{hfraw.PACKED}/{d}/{n}", os.path.join(dst, n)) for n in sorted(os.listdir(dst))]
        if delete:
            ops.append(CommitOperationDelete(path_in_repo=f"raw/{d}/", is_folder=True))
        row = {"day": d, "files": len(index), "shards": len(ops) - 1 - delete, "bytes": nbytes, "deleted": delete,
               "sample": "dry run", "at": now.strftime("%Y-%m-%d %H:%MZ")}
        if not dry:
            api.create_commit(repo_id=REPO, repo_type="dataset", operations=ops,
                              commit_message=f"pack raw/{d} into {row['shards']} hourly shards"
                                             + (" and remove loose files" if delete else ""))
            hfraw._index.pop(d, None)
            frames = [p for p in index if p.endswith(".jpg")]
            sample = random.Random(d).sample(frames, min(25, len(frames)))
            ok = 0
            for p in sample:
                try:  # through the uploaded shard itself, then the normal reader
                    shard = open(hfraw._from_shard(p, hfraw.packed_index(d)[p]), "rb").read()
                    ok += shard == hfraw.read(p) == open(os.path.join(src, p), "rb").read()
                except Exception as e:  # noqa: BLE001
                    print("re-read failed", p, type(e).__name__, e)
            row["sample"] = f"{ok}/{len(sample)}"
            print(d, "committed; sample re-read", row["sample"])
            if ok != len(sample):
                rows.append(row)
                report(rows, now, delete)
                return 3
        rows.append(row)
        shutil.rmtree(work, ignore_errors=True)
    if rows and not dry:
        report(rows, now, delete)
    return 0


if __name__ == "__main__":
    sys.exit(main())
