#!/usr/bin/env python3
"""Save everything a collect run produced to the private Hugging Face dataset in ONE commit (Q12a).

Replaces the 3-5 commits a run used to make (upload_hf.py raw/, read_cams.py push readings/ and thumbs/,
history.py push status/). HF degrades after a few thousand commits (docs/plan/archive.md), so one per run.

  raw/<date>/<HHMM>/...       every file collect.py wrote under out/
  readings/<file>             the readings files read_cams.py read appended to (only if its pull succeeded)
  thumbs/<date>/<pass>/...    this run's 240 px thumbnails (same condition)
  status/<date>.jsonl         the status file build_site.py appended to (only if history.py pull succeeded)
  sample/state.json           Q44 (OWNER D61): which frames scripts/sample.py stored; in mode "on" bare frames are sampled

Feed JSON (Q12b): the big public/keyed feeds (Idaho 511 is ~56 MB/day) go into raw/ once per UTC hour, by the
first run of the hour whose folder does not already have that feed; manifest.json and WSDOT's reports go every run.
The pages are built from this run's out/ either way, and official statuses are kept every run in status/.
If the hourly check cannot list the dataset, every feed is kept (never saves less than before).

If the single commit fails twice, it falls back to one commit per part, so a failure never saves less than
the old per-step uploads did. Needs HF_TOKEN (fine-grained, write access to the dataset only).
  hf_push.py            commit
  hf_push.py --dry-run  list what would be committed
"""
import os
import re
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPO = os.environ.get("HF_DATASET", "agarg20/conditionsnow-cams")
OUT = os.path.join(ROOT, "out")
READ = os.path.join(ROOT, "readings")
READ_PULLED, READ_DIRTY = os.path.join(READ, ".pulled"), os.path.join(READ, ".dirty")
THUMBS, THUMBS_DIRTY = os.path.join(READ, "thumbs"), os.path.join(READ, ".thumbs-dirty")
HIST = os.path.join(ROOT, "history")
HIST_PULLED, HIST_DIRTY = os.path.join(HIST, ".pulled"), os.path.join(HIST, ".dirty")


HOURLY = ("idaho_winterroads.json", "idaho_events.json", "iowa_winter_driving.json", "mn_winter_driving.json",
          "odot_rw_reports.json", "odot_rw_metadata.json", "odot_incidents.json", "mdt_road_conditions.json", "nd_roads.json",
          "udot_roadconditions.json", "udot_mountainpasses.json", "udot_events.json",  # UDOT (D54)
          "midwest_roads.json", "midwest_wi.json", "midwest_sd.json", "midwest_ne.json",  # Iowa DOT's Midwest copy (D51/D52)
          "midwest_il.json", "midwest_il_layer.json",  # IDOT's own layer (D53)
          "midwest_mo.json", "midwest_mo_closed.json",  # MoDOT's own map service (D54)
          "ohgo_wx.json", "ohgo_incidents.json",  # ODOT Ohio OHGO (D54)
          "az511_events.json", "az511_wx.json", "az511_alerts.json")  # ADOT az511 (D62a)
RUN_DIR = re.compile(r"raw/(\d{4}-\d{2}-\d{2})/(\d{4})/([^/]+)$")


def words(path):
    return open(path).read().split() if os.path.exists(path) else []


def parts():
    """{part: [(path_in_repo, local_path)]}; each part keeps the condition its old step had."""
    p = {"raw": [], "readings": [], "thumbs": [], "status": []}
    if os.path.isdir(OUT):
        for d, _, files in os.walk(OUT):
            for f in sorted(files):
                local = os.path.join(d, f)
                p["raw"].append(("raw/" + os.path.relpath(local, OUT).replace(os.sep, "/"), local))
    if os.path.exists(READ_PULLED) and os.path.exists(READ_DIRTY):
        p["readings"] = [(f"readings/{n}", os.path.join(READ, n)) for n in words(READ_DIRTY)]
        p["thumbs"] = [(f"thumbs/{r}", os.path.join(THUMBS, r)) for r in words(THUMBS_DIRTY)]
    if os.path.exists(HIST_PULLED) and os.path.exists(HIST_DIRTY):
        p["status"] = [(f"status/{n}", os.path.join(HIST, n)) for n in words(HIST_DIRTY)]
    for k in p:  # a listed file that is missing would fail the whole commit
        p[k] = [(r, l) for r, l in p[k] if os.path.isfile(l)]
    return p


def stored_this_hour(api, day, hhmm):
    """Feed names already in raw/<day>/<HH??>/ for earlier runs of this UTC hour; None if the listing fails."""
    try:
        runs = sorted(x.path.rsplit("/", 1)[-1] for x in api.list_repo_tree(REPO, f"raw/{day}", repo_type="dataset"))
        have = set()
        for r in runs:
            if r[:2] == hhmm[:2] and r < hhmm:
                have |= {x.path.rsplit("/", 1)[-1] for x in
                         api.list_repo_tree(REPO, f"raw/{day}/{r}", repo_type="dataset")}
        return have
    except Exception as ex:  # noqa: BLE001 (new day folder missing, network): keep everything
        if "404" in str(ex) or type(ex).__name__ in ("EntryNotFoundError", "RepositoryNotFoundError"):
            return set()
        print("hourly feed check failed, keeping all feeds:", type(ex).__name__, str(ex)[:120])
        return None


def hourly_feeds(api, raw):
    """Drop HOURLY feeds an earlier run this hour already stored. Returns (kept raw, dropped names)."""
    runs = {}
    for r, _ in raw:
        m = RUN_DIR.match(r)
        if m and m.group(3) in HOURLY:
            runs.setdefault((m.group(1), m.group(2)), set()).add(m.group(3))
    drop = set()
    for (day, hhmm), names in runs.items():
        have = stored_this_hour(api, day, hhmm)
        if have:
            drop |= {f"raw/{day}/{hhmm}/{n}" for n in names & have}
    return [(r, l) for r, l in raw if r not in drop], sorted(d.rsplit("/", 1)[-1] for d in drop)


def sampled(api, raw):
    """Q44 (OWNER D61): store only a sample of bare-road frames (scripts/sample.py; config/sample.json "mode"). Any
    failure here keeps every frame, as before."""
    try:
        import sample
        how = sample.mode()
        if how not in ("shadow", "on"):
            return raw
        import tempfile
        out, state = sample.apply(api, REPO, raw, tempfile.mkdtemp(prefix="sample-"), how)
        return out + state  # the state rides with raw/: if raw/ fails to commit, so does the state
    except Exception as ex:  # noqa: BLE001 (import, config, HF, anything): every frame, as before Q44
        print("sample failed, keeping every frame:", type(ex).__name__, str(ex)[:200])
        return raw


def commit(api, files, message):
    from huggingface_hub import CommitOperationAdd
    return api.create_commit(repo_id=REPO, repo_type="dataset", commit_message=message,
                             operations=[CommitOperationAdd(r, l) for r, l in files])


def main():
    p = parts()
    run = os.environ.get("GITHUB_RUN_ID", "local")
    api = None
    if os.environ.get("HF_TOKEN"):
        from huggingface_hub import HfApi
        api = HfApi(token=os.environ["HF_TOKEN"])
        p["raw"], dropped = hourly_feeds(api, p["raw"])
        if dropped:
            print("feeds already stored this hour, not re-saved:", ", ".join(dropped))
        p["raw"] = sampled(api, p["raw"])
    summary = ", ".join(f"{k} {len(v)}" for k, v in p.items())
    files = [x for v in p.values() for x in v]
    if "--dry-run" in sys.argv:
        print("would commit:", summary)
        for r, _ in files:
            print(" ", r)
        return 0
    if api is None:
        print("HF_TOKEN not set; skipping upload")
        return 0
    if not files:
        print("nothing to upload")
        return 0
    for attempt in (1, 2):
        try:
            info = commit(api, files, f"run {run}: {summary}")
            print("one commit:", summary, getattr(info, "oid", ""))
            return 0
        except Exception as ex:  # noqa: BLE001 (network, 5xx, rate limit)
            print(f"single commit failed (try {attempt}):", type(ex).__name__, str(ex)[:200])
            time.sleep(15)
    failed = []
    for k, v in p.items():  # old behaviour: one commit per part, each independent
        if not v:
            continue
        try:
            commit(api, v, f"{k} {run}")
            print("pushed", k, len(v))
        except Exception as ex:  # noqa: BLE001
            print(f"{k} push failed:", type(ex).__name__, str(ex)[:200])
            failed.append(k)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
