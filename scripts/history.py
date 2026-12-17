#!/usr/bin/env python3
"""Official status history: what each pass's DOT report said at every collector run.

Stored as compact JSONL in the private Hugging Face dataset (status/<UTC date>.jsonl), one row per pass per run:
  {"t": run time, "p": pass slug, "lv": level, "lb": label, "op": open?, "ch": chains?, "cx": exact chain answer (from 2026-12-17; "ch" stays
   the coarse one), "sn": snow?, "road": wording, "up": report updated time}
Only official wording and our plain answers derived from it; no camera readings or per-image labels.

  history.py pull   download today's and yesterday's files into history/ (missing file = empty day)
  history.py push   upload the file build_site.py appended to, only if the pull succeeded
                    (so a failed pull can never overwrite a day's history with one row)

When Hugging Face can't be reached, pull uses the copy the last run left in keep/ (scripts/keep.py) so the pages keep
their 24 h history; nothing is uploaded that run. The next pull that works puts the rows saved only in keep/ back.
"""
import json
import os
import sys
from datetime import datetime, timedelta, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HIST = os.path.join(ROOT, "history")
REPO = os.environ.get("HF_DATASET", "agarg20/conditionsnow-cams")
PULLED = os.path.join(HIST, ".pulled")
DIRTY = os.path.join(HIST, ".dirty")
KEPT = os.path.join(ROOT, "keep", "status")


def day_file(d):
    return os.path.join(HIST, f"{d.isoformat()}.jsonl")


def load(now, hours=24):
    """Rows from the last `hours` before `now`, oldest first, de-duplicated by (time, pass)."""
    rows, seen = [], set()
    for d in sorted({(now - timedelta(hours=hours)).date(), now.date()}):
        try:
            with open(day_file(d)) as f:
                for line in f:
                    try:
                        r = json.loads(line)
                        t = datetime.fromisoformat(r["t"])
                    except (ValueError, KeyError):
                        continue
                    if (r["t"], r.get("p")) in seen or not (now - timedelta(hours=hours) <= t <= now):
                        continue
                    seen.add((r["t"], r.get("p")))
                    r["_t"] = t
                    rows.append(r)
        except FileNotFoundError:
            pass
    rows.sort(key=lambda r: r["_t"])
    return rows


def append(now, rows):
    """Add this run's rows to today's file (skipping a run already recorded) and mark the file for upload."""
    os.makedirs(HIST, exist_ok=True)
    path = day_file(now.date())
    have = {(r["t"], r.get("p")) for r in load(now, hours=1)}
    new = [r for r in rows if (r["t"], r["p"]) not in have]
    with open(path, "a") as f:
        for r in new:
            f.write(json.dumps(r, separators=(",", ":")) + "\n")
    mark(os.path.basename(path))
    return len(new)


def mark(name):
    """List a day file for upload (hf_push.py and push() read the names)."""
    names = open(DIRTY).read().split() if os.path.exists(DIRTY) else []
    with open(DIRTY, "w") as f:
        f.write("\n".join(dict.fromkeys(names + [name])))


def rows_of(path):
    """{(time, pass): line} of a day file, skipping broken lines; {} when there is none."""
    out = {}
    if os.path.isfile(path):
        with open(path) as f:
            for line in f:
                try:
                    r = json.loads(line)
                    datetime.fromisoformat(r["t"])
                    out.setdefault((r["t"], r["p"]), line.rstrip("\n"))
                except (ValueError, KeyError, TypeError):
                    continue
    return out


def restore(name):
    """Add the rows of keep/ that history/<name> lacks (a run whose upload failed), in time order. Returns how many."""
    path = os.path.join(HIST, name)
    have, kept = rows_of(path), rows_of(os.path.join(KEPT, name))
    lost = {k: v for k, v in kept.items() if k not in have}
    if lost:
        rows = sorted({**have, **lost}.items(), key=lambda kv: kv[0][0])  # stable: a run's passes keep their order
        with open(path + ".part", "w") as f:
            f.write("".join(v + "\n" for _, v in rows))
        os.replace(path + ".part", path)
    return len(lost)


def pull():
    from huggingface_hub import hf_hub_download
    try:  # only "the file isn't there" counts as an empty day; a network failure must stop the push
        from huggingface_hub.errors import RemoteEntryNotFoundError as Missing
    except ImportError:
        from huggingface_hub.utils import EntryNotFoundError as Missing
    try:
        from huggingface_hub.errors import LocalEntryNotFoundError as Offline
    except ImportError:
        from huggingface_hub.utils import LocalEntryNotFoundError as Offline
    token = os.environ.get("HF_TOKEN")
    if not token:
        print("HF_TOKEN not set; no history this run")
        return 0
    os.makedirs(HIST, exist_ok=True)
    today = datetime.now(timezone.utc).date()
    failed = False
    for d in (today - timedelta(days=1), today):
        name = f"{d.isoformat()}.jsonl"
        try:
            if failed:  # one refusal is enough: each try costs ~25 s of retries
                raise ConnectionError("skipped after the first failure")
            hf_hub_download(REPO, f"status/{name}", repo_type="dataset", token=token, local_dir=HIST)
            os.replace(os.path.join(HIST, "status", name), os.path.join(HIST, name))
            print("pulled", name)
        except Exception as ex:  # noqa: BLE001
            if isinstance(ex, Missing) and not isinstance(ex, Offline):
                print("no history yet for", name)
            else:
                failed = True
                print(f"could not pull {name}:", type(ex).__name__, str(ex)[:120])
        n = restore(name)
        if n:
            print(f"{n} rows of {name} taken from the last run's copy")
            mark(name)
    if failed:  # no .pulled: the dataset's files are never overwritten from a copy we could not check against them
        print("history comes from the last run's copy; nothing will be uploaded this run")
        return 0
    with open(PULLED, "w") as f:
        f.write(today.isoformat())
    return 0


def push():
    if not (os.path.exists(PULLED) and os.path.exists(DIRTY)):
        print("pull did not succeed or nothing appended; not uploading history")
        return 0
    from huggingface_hub import HfApi
    for name in open(DIRTY).read().split():
        HfApi(token=os.environ["HF_TOKEN"]).upload_file(
            path_or_fileobj=os.path.join(HIST, name), path_in_repo=f"status/{name}", repo_id=REPO,
            repo_type="dataset", commit_message=f"status {os.environ.get('GITHUB_RUN_ID', 'local')}")
        print("pushed", name)
    return 0


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    sys.exit({"pull": pull, "push": push}.get(cmd, lambda: print(__doc__) or 2)())
