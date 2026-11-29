# Image archive plan (Q12)

Written 2026-11-29 14:40Z by the operator. Plan only: nothing is thinned, packed or deleted yet.

## What we store today

Every collect run (cron every 15 min, plus pushes to main) uploads `out/` to the private Hugging Face
dataset `agarg20/conditionsnow-cams` under `raw/<UTC date>/<HHMM>/`: one JPEG per camera plus the run's
JSON (manifest, WSDOT, MDT, Iowa, Idaho and ODOT feeds). Other folders: `status/` (one JSONL per day,
re-uploaded each run), `readings/` (camera readings + Opus audits), `thumbs/` (240 px copy of each read
image, Q17), `labels/`, `student/`.

Measured on one local collect run, 2026-11-29 14:20Z (dawn in the West, so mostly low-light images):

| | value |
|---|---|
| cameras saved | 135 of 136 |
| images | 8.37 MB (mean 62 KB, median 41 KB, max 316 KB) |
| public JSON feeds + manifest | 0.51 MB (Iowa 403 KB, MDT 59 KB, manifest 38 KB, WSDOT 7 KB) |
| keyed feeds (Idaho, ODOT) | not measured locally (keys live in Actions only) |
| files per run | ~142 (135 JPEG + ~7 JSON) |
| HF commits per run | 3-5 (raw folder, status file, each dirty readings file, thumbs) |

Successful collect runs so far: 232 (GitHub API, 2026-11-29 14:02Z). Camera count grew from 36 to 136, so
the dataset holds roughly 20K raw files and ~1,000 commits (estimate; the operator has no HF token to list it).

## Projection (all frames kept, no thinning)

One sample run; daylight images are larger, so treat these as low estimates and re-measure from a full
day of HF manifests (they carry `bytes` per camera) before implementing.

| cameras | images/day | files/day | days to 100 GB |
|---|---|---|---|
| 136 (now) | 0.81 GB | ~13,700 | ~116 (about late March 2027) |
| 300 | 1.8 GB | ~29,500 | ~53 |
| 1,000 | 6.0 GB | ~97,000 | ~16 |

## Hugging Face limits (docs read 2026-11-29: huggingface.co/docs/hub/storage-limits)

- Private storage: 100 GB on a free account; PRO 1 TB included, then $18/TB/month.
- Recommended under 100K files per repo; hard cap 10K entries per folder; aim for 50-100 files per commit.
- No hard commit limit, but "the user experience on the Hub starts to degrade after a few thousand commits".
- Deleting files does not free quota while old versions stay in git history; only `super_squash_history`
  (whole history collapsed into one commit, irreversible) reclaims it, reflected within 36 hours.

**Storage is not the first wall. File count and commit count are.** At 136 cameras we pass 100K files
about 2026-12-05 and "a few thousand commits" in about the same week. Whole-repo listings
(`list_repo_files` in bakeoff.py; Q17 already had to avoid `snapshot_download` because the tree is huge)
get slower every day.

## Policy

1. **Keep every frame for 30 days**, then keep **1 frame per camera per hour** (the one nearest :00) plus
   **every frame within ±1 h of an official-status change** for that pass (from `status/`), forever.
   Labeled, audited or owner-reviewed images (labels/, review sets, storm sets) are always kept.
2. **Index**: `index/<YYYY-MM>.parquet`, one row per kept frame: time, pass, cam, sun elevation, official
   status at that check, bytes, sha1, shard path, keep reason (recent / hourly / status-change / labeled).
   This replaces walking the tree for every job (bake-off, student, storm, drift).
3. **Pack, don't keep loose files**: a nightly job writes yesterday's `raw/<date>/` into hourly tar shards
   `raw-packed/<date>/<HH>.tar` (~5,700 images at 136 cams ≈ 24 shards/day, WebDataset layout) and deletes
   the loose files in the same commit. Files/day drop from ~13,700 to ~25; jobs read via the index.
4. **One HF commit per collect run** (raw + status + readings + thumbs in one `create_commit`), not 3-5.
5. **Reclaim space** only by `super_squash_history`, at most monthly, after the month's thinning. It
   deletes the dataset's history (not the kept files): owner approval needed (OWNER D16).

With the policy at 136 cameras: 30 days of full frames ≈ 24 GB, plus ~0.2 GB/day of hourly frames
(change windows add a little) → about 12 months to 100 GB. At 300 cameras: 54 GB + 0.45 GB/day → ~3.5
months. At 1,000 cameras 30 days of full frames alone (~180 GB) exceed the free tier.

## When to move off the free tier

- Over ~250 cameras, or 80 GB used: ask the owner to choose HF PRO (1 TB private; monthly price not checked) or
  object storage such as Cloudflare R2 or Backblaze B2 (prices not checked). Paid storage needs an
  Approved row in OWNER.md first.
- Hugging Face Storage Buckets (mutable, no git history; the repo file/commit recommendations don't apply)
  may fit the raw frames better than a git dataset; check plan availability and price before proposing.

## Order of work

1. Q12a one commit per collect run (code only, no approval).
2. Q12b index + nightly pack job; first measure a full day from HF manifests and confirm this plan's numbers.
3. Q12c thinning at 30 days, then monthly squash once D16 is approved.
4. Drop the Iowa feed (403 KB/run, ~39 MB/day) from `raw/` uploads or store it only when it changes.
   Measured 2026-11-29 (docs/plan/archive-measure.md, 11-28): the Idaho 511 feed is the largest JSON (56 MB/day);
   store Idaho and Iowa feeds once an hour (or only when changed) rather than every run.
   Done 2026-11-29 (scripts/hf_push.py): Idaho, Iowa, ODOT (reports + metadata) and MDT feeds go into raw/ once per UTC
   hour (first run of the hour whose earlier same-hour folders lack that feed); manifest.json and WSDOT every run. Pages
   still build from each run's own out/, and status/ keeps every run's official status. Listing failure = keep all.

Step 2 index shipped 2026-11-29 (scripts/archive_index.py, daily 04:40Z): HF index/<YYYY-MM>.parquet and index/days.json.
