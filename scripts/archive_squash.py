#!/usr/bin/env python3
"""Measure the private HF dataset's storage and, when asked, squash its history (Q12, OWNER D16b).

Why: Hugging Face counts every file still referenced by the dataset's git history against the private storage
limit. Packing (archive_pack.py) deletes the loose raw/<date>/ files and thinning (archive_thin.py) rewrites
shards, but the old copies stay in history, so used storage grows about twice as fast as the tree. On
2026-12-28 the 12-26 pack commit was refused: "Private storage limit reached". super_squash_history collapses
main's history into one commit: every current file stays, the old copies stop counting. It cannot be undone.

Every run: read used storage, main's size and the refs (branches, converts, tags, pull requests), append a row to
docs/plan/archive-squash.md (aggregates only).
Squash only when ALL hold:
  - the workflow was started by a push of ops/archive-request.json whose "squash" object has "go": true;
  - no squash in the last MIN_GAP_DAYS days (D16b: monthly), read from the report's own rows;
  (after a squash the request's "go" is set back to false in the same Actions commit, so a later push cannot reuse it)
  - used storage is at least MIN_RATIO x main's size (otherwise there is little to reclaim).
After a squash: re-read a sample of 25 frames (packed and loose) through scripts/hfraw.py and the refs again.
used storage can lag the squash; the next nightly row shows the settled figure.

  archive_squash.py [--dry-run]
Needs HF_TOKEN.
"""
import json
import os
import random
import re
import sys
from datetime import date, datetime, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import hfraw  # noqa: E402

REPO = hfraw.REPO
REPORT = os.path.join(ROOT, "docs", "plan", "archive-squash.md")
MIN_GAP_DAYS = 25
MIN_RATIO = 1.2
HEAD = ("# Archive storage and history squash (Q12, OWNER D16b)\n\n"
        "Written by scripts/archive_squash.py (archive.yml). Aggregates only. 'used' = Hugging Face's used storage for the "
        "private dataset (history included); 'main' = the size of main's current files. A squash collapses history into "
        "one commit: current files stay, old copies (loose frames already packed, frames thinned away) stop counting. "
        "At most once in 25 days (D16b monthly).\n\n"
        "| at | used | main | used / main | refs besides main | action | sample re-read |\n"
        "|---|---:|---:|---:|---|---|---|\n")
ROW = re.compile(r"^\| (\d{4}-\d{2}-\d{2}) \S+ \|.*\| (squashed[^|]*) \|")


def gb(n):
    return "?" if n is None else f"{n / 1e9:.1f} GB"


def last_squash(text):
    """Date of the newest row whose action starts with 'squashed', or None."""
    best = None
    for line in text.splitlines():
        m = ROW.match(line)
        if m:
            d = date.fromisoformat(m.group(1))
            best = d if best is None or d > best else best
    return best


def decide(req, event, used, main, last, today):
    """(squash?, reason) from the request, the event, the figures and the last squash date."""
    sq = req.get("squash") if isinstance(req.get("squash"), dict) else {}
    if event != "push" or not sq.get("go"):
        return False, "measure only"
    if last is not None and (today - last).days < MIN_GAP_DAYS:
        return False, f"not squashed: last squash {last.isoformat()} (< {MIN_GAP_DAYS} days)"
    if not used or not main:
        return False, "not squashed: storage figures missing"
    if used < MIN_RATIO * main:
        return False, f"not squashed: used only {used / main:.2f} x main"
    return True, "squash"


def refs_line(refs):
    out = []
    for kind in ("branches", "converts", "tags", "pull_requests"):
        for r in getattr(refs, kind, None) or []:
            if not (kind == "branches" and r.name == "main"):
                out.append(f"{kind[:-1] if kind != 'branches' else 'branch'} {r.name}")
    return ", ".join(out) or "none"


def figures(api):
    info = api.dataset_info(REPO, expand=["usedStorage", "mainSize"])
    return info.used_storage, info.main_size


def one_shard(index):
    """Frame paths of one shard of a packed day's index (one download reads them all)."""
    by = {}
    for p, ent in index.items():
        if p.endswith(".jpg"):
            by.setdefault(ent[0], []).append(p)
    return sorted(by.get(sorted(by)[len(by) // 2], [])) if by else []


def sample_frames(api):
    """8 frames from one shard of the oldest and of the newest packed day, 9 from the newest loose run."""
    rng, out = random.Random(0), []
    days = hfraw.packed_days(api)
    for d in sorted({days[0], days[-1]}) if days else ():
        paths = one_shard(hfraw.packed_index(d))
        out += rng.sample(paths, min(8, len(paths)))
    try:
        loose = sorted(f.path for f in api.list_repo_tree(REPO, "raw", repo_type="dataset")
                       if re.fullmatch(r"raw/\d{4}-\d{2}-\d{2}", f.path))
        runs = sorted(f.path for f in api.list_repo_tree(REPO, loose[-1], repo_type="dataset")
                      if re.fullmatch(r"raw/\d{4}-\d{2}-\d{2}/\d{4}", f.path)) if loose else []
        if runs:
            jpgs = [f.path for f in api.list_repo_tree(REPO, runs[-1], recursive=True, repo_type="dataset")
                    if f.path.endswith(".jpg")]
            out += rng.sample(jpgs, min(9, len(jpgs)))
    except Exception as e:  # noqa: BLE001
        print("loose listing failed", type(e).__name__)
    return out


def spend_request(path, now):
    """Set the request's squash "go" to false once used, so a later push for a pack or thin cannot squash again."""
    try:
        req = json.load(open(path))
        req["squash"] = {"go": False, "done": now.strftime("%Y-%m-%d %H:%MZ"),
                         "note": "set false by archive_squash.py after the squash; a new squash needs a new push with go true"}
        open(path, "w").write(json.dumps(req) + "\n")
    except (OSError, ValueError) as e:
        print("could not reset the request", type(e).__name__)


def report(row):
    text = open(REPORT).read() if os.path.exists(REPORT) else HEAD
    if not text.endswith("\n"):
        text += "\n"
    open(REPORT, "w").write(text + row + "\n")


def main():
    dry = "--dry-run" in sys.argv[1:]
    req = {}
    try:
        req = json.load(open(os.path.join(ROOT, "ops", "archive-request.json")))
    except (OSError, ValueError):
        pass
    if not os.environ.get("HF_TOKEN"):
        print("HF_TOKEN not set")
        return 1
    from huggingface_hub import HfApi
    api = HfApi(token=os.environ["HF_TOKEN"])
    now = datetime.now(timezone.utc)
    used, main_size = figures(api)
    refs = api.list_repo_refs(REPO, repo_type="dataset", include_pull_requests=True)
    last = last_squash(open(REPORT).read()) if os.path.exists(REPORT) else None
    go, why = decide(req, os.environ.get("GITHUB_EVENT_NAME", "manual"), used, main_size, last, now.date())
    ratio = f"{used / main_size:.2f}" if used and main_size else "?"
    print(f"used {gb(used)}, main {gb(main_size)}, ratio {ratio}, refs besides main: {refs_line(refs)}; {why}")
    stamp = now.strftime('%Y-%m-%d %H:%MZ')
    others = refs_line(refs)
    if go and others != "none":
        print("note: refs besides main keep their old copies after the squash:", others)
    if go and not dry:
        api.super_squash_history(repo_id=REPO, repo_type="dataset",
                                 commit_message=f"squash history {now.strftime('%Y-%m-%d')} (OWNER D16b)")
        # record the squash at once (the 25-day rule reads it), then check and record what came after
        report(f"| {stamp} | {gb(used)} | {gb(main_size)} | {ratio} | {others} | squashed | |")
        spend_request(os.path.join(ROOT, "ops", "archive-request.json"), now)
        hfraw._index.clear()
        ok, frames = 0, []
        try:
            frames = sample_frames(api)
            for p in frames:
                try:
                    ok += len(hfraw.read(p)) > 0
                except Exception as e:  # noqa: BLE001
                    print("re-read failed:", type(e).__name__)
            after, after_main = figures(api)
        except Exception as e:  # noqa: BLE001
            print("check after the squash failed:", type(e).__name__)
            after = after_main = None
        sample = f"{ok}/{len(frames)}"
        later = datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%MZ')
        report(f"| {later} | {gb(after)} | {gb(after_main)} | "
               f"{f'{after / after_main:.2f}' if after and after_main else '?'} | {others} | "
               f"checked after the squash (used can take a while to settle) | {sample} |")
        print("squashed; after:", gb(after), "main", gb(after_main), "sample re-read", sample)
        return 0 if frames and ok == len(frames) else 3
    if not dry:
        report(f"| {stamp} | {gb(used)} | {gb(main_size)} | {ratio} | {others} | {why} | |")
    return 0


if __name__ == "__main__":
    sys.exit(main())
