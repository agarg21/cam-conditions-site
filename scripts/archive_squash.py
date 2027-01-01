#!/usr/bin/env python3
"""Measure the private HF dataset's storage and squash its history when it runs low (Q12, OWNER D16b, D58a, D67a).

Why: Hugging Face counts every file still referenced by the dataset's git history against the private storage
limit. Packing (archive_pack.py) deletes the loose raw/<date>/ files and thinning (archive_thin.py) rewrites
shards, but the old copies stay in history, so used storage grows about twice as fast as the tree. On
2026-12-28 the 12-26 pack commit was refused: "Private storage limit reached". super_squash_history collapses
main's history into one commit: every current file stays, the old copies stop counting. It cannot be undone.

Every run: read used storage, main's size and the refs (branches, converts, tags, pull requests), append a row to
docs/plan/archive-squash.md (aggregates only) and rewrite its 'Outlook' line: used growth per day since the last squash
settled, the date it would reach the storage wall at that straight-line rate (85.5 GB, where HF refused uploads on
2026-12-28), and the next allowed squash date (WARNING when
the limit comes first).
Squash only when ALL hold:
  - EITHER the nightly cron run (event "schedule") reads used storage at or above AUTO_AT (75 GB, OWNER D67a
    2027-01-01: "by itself, at most once a week, when space runs low") and automatic squashes are not held (below),
    OR the workflow was started by a push of ops/archive-request.json whose "squash" object has "go": true
    (after such a squash "go" is set back to false in the same Actions commit, so a later push cannot reuse it);
  - no squash in the last MIN_GAP_DAYS days (D67a: 7; was 25, D16b monthly), read from the report's own rows AND from
    HF's history (its oldest commit is the newest squash), so a report commit that never reached GitHub cannot
    allow a second squash;
  - used storage and main's size were both read, and used is at least MIN_RATIO x main (else little to reclaim).
Held: automatic squashes stop while the newest squash has no 'checked after' row, or that row re-read fewer frames
than it sampled (or none), or could not read the storage figures, or the squash call itself failed. To lift a hold after
checking, add a row whose action starts with 'hold lifted' (e.g. '| 2027-01-12 09:00Z | ? | ? | ? | none | hold lifted:
re-read by hand 25/25 | |'), or push a request with go true (a pushed request is never held).
The 7 days are calendar days (UTC dates), so a squash late on day 0 allows the next early on day 7.
After a squash: re-read a sample of 25 frames (packed and loose) through scripts/hfraw.py and the refs again; any
failure (squash call, figures, a frame) also adds a line to ops/NEXT.md for the operator and the owner; in the
workflow (NEXT_LINE_FILE set) the line goes to that file first and archive.yml adds it to ops/NEXT.md only after the
report itself is pushed, so a clash on NEXT.md can never lose the report's hold rows.
used storage can lag the squash; the next nightly row shows the settled figure.

  archive_squash.py [--dry-run]
Needs HF_TOKEN.
"""
import json
import os
import random
import re
import sys
from datetime import date, datetime, timedelta, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import hfraw  # noqa: E402

REPO = hfraw.REPO
REPORT = os.path.join(ROOT, "docs", "plan", "archive-squash.md")
MIN_GAP_DAYS = 7  # OWNER D67a (2027-01-01): at most once in 7 days (was 25, D16b monthly)
MIN_RATIO = 1.2
AUTO_AT = 75e9  # OWNER D67a: the nightly run squashes by itself once used storage reaches this
NEXT = os.path.join(ROOT, "ops", "NEXT.md")
LIMIT = 100e9  # HF free tier private storage, as HF's pricing page states it
WALL = 85.5e9  # where HF actually refused uploads: 2026-12-28 pack commit, 'Private storage limit reached' (D58)
SETTLE_H = 36  # HF: used storage settles within 36 h of a squash; rows sooner after one are left out of the rate
RATE_DAYS = 3  # outlook rate: newest row against the oldest settled row at most this many days before it
HEAD = ("# Archive storage and history squash (Q12, OWNER D16b)\n\n"
        "Written by scripts/archive_squash.py (archive.yml). Aggregates only. 'used' = Hugging Face's used storage for the "
        "private dataset (history included); 'main' = the size of main's current files. A squash collapses history into "
        "one commit: current files stay, old copies (loose frames already packed, frames thinned away) stop counting. "
        "The nightly run squashes by itself once used reaches 75 GB, at most once in 7 days, and stops doing so if the "
        "check after a squash fails (OWNER D67a).\n\n"
        "| at | used | main | used / main | refs besides main | action | sample re-read |\n"
        "|---|---:|---:|---:|---|---|---|\n")
ROW = re.compile(r"^\| (\d{4}-\d{2}-\d{2}) \S+ \|.*\| (squashed[^|]*) \|")


MEAS = re.compile(r"^\| (\d{4}-\d{2}-\d{2}) (\d{2}):(\d{2})Z \| ([\d.]+) GB \|[^|]*\|[^|]*\|[^|]*\| ([^|]*?) \|")
OUTLOOK = "Outlook ("


def rows(text):
    """[(datetime, used bytes, action)] from the report's table rows, oldest first."""
    out = []
    for line in text.splitlines():
        m = MEAS.match(line)
        if m:
            t = datetime.fromisoformat(f"{m.group(1)}T{m.group(2)}:{m.group(3)}:00+00:00")
            out.append((t, float(m.group(4)) * 1e9, m.group(5)))
    return sorted(out, key=lambda r: r[0])


def outlook(text):
    """One plain line: how fast 'used' grows since the last squash settled, when it would reach the storage wall at
    that straight-line rate, and when the next squash is allowed (MIN_GAP_DAYS after the last). None when there are too
    few settled rows. Rows within SETTLE_H hours after a squash are left out (HF settles the figure within 36 h)."""
    last = last_squash(text)
    allr = rows(text)
    sq = [r[0] for r in allr if r[2].startswith("squashed")]
    settled = (max(sq) + timedelta(hours=SETTLE_H)) if sq else None
    rs = [r for r in allr if not r[2].startswith(("squashed", "checked after"))
          and (settled is None or r[0] >= settled) and (last is None or r[0].date() > last)]
    if len(rs) < 2:
        return None
    t1, u1, _ = rs[-1]
    first = [r for r in rs if (t1 - r[0]).total_seconds() <= RATE_DAYS * 86400 + 3 * 3600]
    t0, u0, _ = first[0]
    days = (t1 - t0).total_seconds() / 86400
    if days < 0.8:
        return None
    rate = (u1 - u0) / days
    nxt = (last + timedelta(days=MIN_GAP_DAYS)) if last else None
    line = (f"{OUTLOOK}written each run; a straight line, not a forecast): used {'grew' if rate >= 0 else 'fell'} {abs(rate) / 1e9:.1f} GB a day "
            f"from {t0:%Y-%m-%d} to {t1:%Y-%m-%d} ({u0 / 1e9:.1f} -> {u1 / 1e9:.1f} GB).")
    wall = f"{WALL / 1e9:.1f} GB (where HF refused uploads on 2026-12-28; its free tier says {LIMIT / 1e9:.0f} GB)"
    if u1 >= WALL:
        full = t1.date()
        line += f" Already at or past {wall}."
    elif rate <= 0:
        return line + " Not growing; no date for the wall."
    else:
        full = (t1 + timedelta(days=(WALL - u1) / rate)).date()
        line += f" At that rate it reaches {wall} about {full.isoformat()}."
    if u1 < AUTO_AT and rate > 0:
        auto = (t1 + timedelta(days=(AUTO_AT - u1) / rate)).date()
        line += f" It reaches {AUTO_AT / 1e9:.0f} GB, where the nightly run squashes by itself (D67a), about {auto.isoformat()}."
    if nxt:
        line += f" Next squash allowed from {nxt.isoformat()} ({MIN_GAP_DAYS} days after {last.isoformat()}, D67a)."
        if full < nxt:
            line += " WARNING: the wall comes before the next allowed squash; uploads would be refused."
    why = held(text)
    if why:
        line += f" HELD: no automatic squash ({why})."
    return line


def with_outlook(text):
    """The report with its outlook line (above the table) replaced by a fresh one, or removed when there is none."""
    lines = [l for l in text.split("\n") if not l.startswith(OUTLOOK)]
    text = "\n".join(lines).replace("\n\n\n| at | used |", "\n\n| at | used |")
    line = outlook(text)
    if line and "\n| at | used |" in text:
        text = text.replace("\n| at | used |", f"\n{line}\n\n| at | used |", 1)
    return text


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


def held(text):
    """Why automatic squashes are stopped, or None: the newest squash has no 'checked after' row, or that row read
    fewer frames than it sampled (or none), or has no storage figures."""
    cells = [[c.strip() for c in l.strip().strip("|").split("|")] for l in text.splitlines()
             if re.match(r"^\| \d{4}-\d{2}-\d{2} ", l)]
    cells = [c for c in cells if len(c) >= 6]
    sq = [i for i, c in enumerate(cells) if c[5].startswith("squashed") or c[5].startswith("squash failed")]
    if not sq:
        return None
    i = sq[-1]
    when = cells[i][0]
    if any(c[5].startswith("hold lifted") for c in cells[i + 1:]):
        return None
    if cells[i][5].startswith("squash failed"):
        return f"the squash at {when} failed"
    after = [c for c in cells[i + 1:] if c[5].startswith("checked after")]
    if not after:
        return f"no check recorded after the squash at {when}"
    c = after[0]
    m = re.fullmatch(r"(\d+)/(\d+)", c[6] if len(c) > 6 else "")
    if not m or m.group(1) != m.group(2) or m.group(2) == "0":
        return f"the check after the squash at {when} re-read {c[6] if len(c) > 6 and c[6] else 'no'} frames"
    if c[1] == "?":
        return f"the check after the squash at {when} could not read the storage figures"
    return None


def decide(req, event, used, main, last, today, hold=None):
    """(squash?, reason) from the request, the event, the figures, the last squash date and held()'s reason.
    A nightly run (event 'schedule') squashes by itself at AUTO_AT unless held; a push squashes only with go true."""
    sq = req.get("squash") if isinstance(req.get("squash"), dict) else {}
    pushed = event == "push" and sq.get("go") is True
    if not pushed:
        if event != "schedule":
            return False, "measure only"
        if not used or not main:
            return False, "not squashed: storage figures missing"
        if used < AUTO_AT:
            return False, "measure only"
        if hold:
            return False, f"not squashed: automatic squash held ({hold})"
    if last is not None and (today - last).days < MIN_GAP_DAYS:
        return False, f"not squashed: last squash {last.isoformat()} (< {MIN_GAP_DAYS} days)"
    if not used or not main:
        return False, "not squashed: storage figures missing"
    if used < MIN_RATIO * main:
        return False, f"not squashed: used only {used / main:.2f} x main"
    if pushed:
        return True, "squash (pushed request)"
    return True, f"squash (automatic: used {used / 1e9:.1f} GB >= {AUTO_AT / 1e9:.0f} GB, D67a)"


def history_start(api):
    """UTC date of the oldest commit on the dataset's main, or None when HF does not answer. A squash leaves one new
    commit at the bottom of history, so this is the newest squash's date (or the repo's first commit if none ever ran).
    It comes from HF itself, so the 7-day rule holds even when the report's 'squashed' row never reached GitHub (the
    2027-01-01 13:48Z report commit was lost to a merge clash)."""
    try:
        commits = api.list_repo_commits(REPO, repo_type="dataset")
        return min(c.created_at for c in commits).astimezone(timezone.utc).date() if commits else None
    except Exception as e:  # noqa: BLE001
        print("HF history not read:", type(e).__name__)
        return None


def history_gap(go, why, start, today):
    """(squash?, reason) after decide(): no squash unless HF's own history reaches MIN_GAP_DAYS back (start = its oldest
    commit's date; None = not read, so no squash)."""
    if not go:
        return go, why
    if start is None:
        return False, "not squashed: HF history not read (the 7-day rule is checked there too)"
    if (today - start).days < MIN_GAP_DAYS:
        return False, f"not squashed: HF history starts {start.isoformat()} (a squash then; < {MIN_GAP_DAYS} days)"
    return go, why


def refs_line(refs):
    out = []
    for kind in ("branches", "converts", "tags", "pull_requests"):
        for r in getattr(refs, kind, None) or []:
            if not (kind == "branches" and r.name == "main"):
                out.append(f"{kind[:-1] if kind != 'branches' else 'branch'} {r.name}")
    return ", ".join(out) or "none"


def figures(api):
    """(used, main) in bytes; (None, None) when HF does not answer (then nothing is squashed)."""
    try:
        info = api.dataset_info(REPO, expand=["usedStorage", "mainSize"])
        return info.used_storage, info.main_size
    except Exception as e:  # noqa: BLE001
        print("storage figures not read:", type(e).__name__)
        return None, None


def tell_next(line, path=None):
    """Put one line at the top of ops/NEXT.md's 'Waiting on' list (the owner's dashboard reads it). With NEXT_LINE_FILE
    set (archive.yml) and no path given, append the line to that file instead; the workflow applies it after the
    report's own commit is pushed."""
    later = os.environ.get("NEXT_LINE_FILE")
    if path is None and later:
        try:
            with open(later, "a") as f:
                f.write(line + "\n")
        except OSError as e:
            print("could not write the NEXT line file", type(e).__name__)
        return
    path = path or NEXT
    try:
        text = open(path).read()
        if line in text:
            return
        head = "## Waiting on\n"
        text = text.replace(head, f"{head}- {line}\n", 1) if head in text else text.rstrip("\n") + f"\n\n{head}- {line}\n"
        open(path, "w").write(text)
    except OSError as e:
        print("could not write ops/NEXT.md", type(e).__name__)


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
    text += row + "\n"
    try:
        text = with_outlook(text)
    except Exception as e:  # noqa: BLE001  (the rows matter more than the outlook line)
        print("outlook line skipped:", type(e).__name__)
    open(REPORT, "w").write(text)


def apply_later(path):
    """archive.yml, after the report is pushed: add each line of the NEXT line file to ops/NEXT.md."""
    if not path or not os.path.exists(path):
        return 0
    for line in open(path).read().splitlines():
        if line.strip():
            tell_next(line.strip(), NEXT)
    return 0


def main():
    if sys.argv[1:2] == ["--apply-next"]:
        return apply_later(os.environ.get("NEXT_LINE_FILE"))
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
    text = open(REPORT).read() if os.path.exists(REPORT) else HEAD
    last = last_squash(text)
    go, why = decide(req, os.environ.get("GITHUB_EVENT_NAME", "manual"), used, main_size, last, now.date(), held(text))
    if go:
        go, why = history_gap(go, why, history_start(api), now.date())
    ratio = f"{used / main_size:.2f}" if used and main_size else "?"
    print(f"used {gb(used)}, main {gb(main_size)}, ratio {ratio}, refs besides main: {refs_line(refs)}; {why}")
    stamp = now.strftime('%Y-%m-%d %H:%MZ')
    others = refs_line(refs)
    if go and others != "none":
        print("note: refs besides main keep their old copies after the squash:", others)
    if go and not dry:
        auto = "automatic" in why
        try:
            api.super_squash_history(repo_id=REPO, repo_type="dataset",
                                     commit_message=f"squash history {now.strftime('%Y-%m-%d')} "
                                                    f"({'OWNER D67a, automatic' if auto else 'OWNER D16b'})")
        except Exception as e:  # noqa: BLE001  (whether HF squashed is unknown: hold until someone looks)
            report(f"| {stamp} | {gb(used)} | {gb(main_size)} | {ratio} | {others} | squash failed: {type(e).__name__} | |")
            spend_request(os.path.join(ROOT, "ops", "archive-request.json"), now)
            tell_next(f"Archive: the history squash on {stamp} failed ({type(e).__name__}); automatic squashes "
                      "stopped until checked (docs/plan/archive-squash.md)")
            print("squash failed:", type(e).__name__)
            return 3
        # record the squash at once (the 7-day rule reads it), then check and record what came after
        report(f"| {stamp} | {gb(used)} | {gb(main_size)} | {ratio} | {others} | "
               f"{'squashed (automatic, D67a)' if auto else 'squashed'} | |")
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
        if not frames or ok != len(frames) or after is None:
            tell_next(f"Archive: the check after the history squash on {stamp} failed (frames re-read {sample}"
                      f"{', storage not read' if after is None else ''}); automatic squashes stopped until checked "
                      "(docs/plan/archive-squash.md)")
            return 3
        return 0
    if not dry:
        report(f"| {stamp} | {gb(used)} | {gb(main_size)} | {ratio} | {others} | {why} | |")
    return 0


if __name__ == "__main__":
    sys.exit(main())
