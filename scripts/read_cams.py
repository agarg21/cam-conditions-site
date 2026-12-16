#!/usr/bin/env python3
"""Our camera readings (Q13, owner D9): Claude Sonnet reads each camera of the passes marked "read": true in
config/passes.json, about once an hour, in daylight and twilight only.

Prompt pass-v4 (center line first). A reading is only shown as an answer when its confidence k >= 0.7
(owner check 2026-11-28: 39/40 right at k >= 0.7). Stored in the private HF dataset, readings/<UTC date>.jsonl,
one compact row per camera image:
  {"t": run time, "p": pass slug, "c": camera index, "s": lanes, "cl": center line, "b": beside road, "f": snow falling,
   "v": visibility, "u": image usable, "k": confidence, "m": model+prompt}
Spend: readings/ledger-<YYYY-MM>.json in the same dataset; stops at MONTH_CAP_USD (D11: up to $40/month).
Every ready pass is read unless it sets "read": false in config/passes.json (D11).

Opus re-reads (Q13 audit, Q14 storm check, Q22 second look) go to readings/audit-<UTC date>.jsonl, same row shape
plus "why" ("storm", "unsure" or "audit"), and Opus's lanes ride on the Sonnet row as "o"/"ou"/"ok". Storm mode (Q14):
while NWS has a winter storm / winter weather alert for the pass point, or forecasts >= 2 in of snow in the next 24 h,
and for 12 h after. Storm windows are kept in readings/storms.json. Q22 (D22): Opus re-reads only Sonnet's unsure
readings (k < SHOW_K): always in storm mode, and outside storms the unsure snow calls while the month's spend is under
pace; plus about AUDIT_SHARE of routine readings while under pace. The page shows "snow on the lanes" when Sonnet is
sure (k >= SHOW_K) or when Sonnet and Opus both say snow (two_say_snow); bare still needs Sonnet k >= SHOW_K or the
student. All count in the same D9 ledger.

  read_cams.py pull   download today's and yesterday's readings and this month's ledger (missing = empty)
  read_cams.py read   read the cameras that are due in the latest collector run, append rows
  read_cams.py push   upload what `read` changed, only if `pull` succeeded
  read_cams.py webcam per-camera captions on the webcam pages (Q38 run 2b, student only; see webcam())

Thumbnails (Q17, owner 2026-11-29): each reading also keeps the image it was read from as a 240 px wide JPEG
(aspect kept, no crop, agency overlay intact), readings/thumbs/<UTC date>/<pass>/<HHMM>-<cam>.jpg locally and
thumbs/... in the dataset (one commit per run). build_site.py shows a few of them in the 24 h history.

Cascade (Q21 step 2, owner D21): with "cascade": true in config/student.json our student model (SigLIP + heads, see
student_shadow.py) looks at every due camera first. It answers "bare" alone (row m="student-v0", no API call) only when
ALL hold: P(bare) >= bare_gate, P(usable) >= usable_min, confidence P(bare) x P(usable) >= SHOW_K (so the page shows it),
P(snow falling) < 0.5, the pass is in the allow-list (>= 30 confident teacher labels of its own, Q21b), not in storm mode,
no snow read on the pass in the last 6 h (k >= 0.5, or snow falling), and the latest official report has no snow, ice,
closure or chain rule (no official row = no student answer). Images it calls unusable (P(usable) < usable_min) get a
"can't tell" row with no API call, except in storm mode or after snow. A deterministic spot_check share of those still
goes to Sonnet (row "x": "spot"). Every Sonnet row the student saw carries "pb"/"pu" and "g" (the guardrail that sent it
to Sonnet), for the rollback check in D21. Any student failure = Sonnet reads everything, as before.

One camera on calm passes (Q21c step 1, owner 2026-12-01 for D24): outside storm mode and with no snow read on the pass in
the last 6 h, only the pass's first camera ("read_cams"[0], else camera 0) is read (student or Sonnet). The second camera
is read in the same run only when the first image comes back unusable or its reading fails; in storm mode or after snow
both are read as before. "one_cam": false in config/student.json turns this off. The page keeps every image; its reading
line names the camera the reading came from.

Batch API for calm reads (Q21c step 2, D24): Sonnet reads of calm passes (not in storm mode, no snow read in the last 3 h
or 6 h) go to the Message Batches API at half price ("batch_calm": false in config/student.json = all synchronous). The
run waits up to BATCH_WAIT_S for the batch; if it has not ended, readings/batch-pending.json keeps its id and the next
run collects it (rows keep the image's time "t" and carry "bt": 1; late rows get no Opus second look because the image
is not on that runner, so an unsure snow call there shows "can't tell" and, with k >= 0.5, makes the next run read both
cameras synchronously). A camera with a pending reading counts as read for the due check. Batch submit failing = the
same cameras are read synchronously.

Storm reads through batches too (D32, owner yes 2026-12-05 13:25Z; "batch_storm": false in config/student.json = old
behaviour): every Sonnet read goes into the run's one batch, storm and snow passes included, and the Opus second looks
(same second_look() rule) go into a second batch, half price each. When the Sonnet batch ends inside the run, the Opus
batch is sent with this run's images and waited for until the read step's cap; when it ends later, the next run sends
the Opus batch with the image read back from the dataset (raw/<date>/<HHMM>/<pass>/<cam>.jpg via hfraw, saved by
hf_push.py at the end of the run that fetched it). A Sonnet reading that waits for its Opus second look is held in
readings/batch-pending.json ({"kind": "opus", "cams": [{"id", "p", "c", "why", "row"}]}) and written once, with Opus's
lanes on it, when that batch ends (after 24 h without Opus: written as Sonnet read it). Batch Opus rows carry "bt": 1.
Opus submit failing = those second looks run synchronously, as before.
"""
import base64
import concurrent.futures as cf
import glob
import json
import os
import sys
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from collect import old_image  # noqa: E402  (stdlib only)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIR = os.path.join(ROOT, "readings")
REPO = os.environ.get("HF_DATASET", "agarg20/conditionsnow-cams")
PULLED, DIRTY = os.path.join(DIR, ".pulled"), os.path.join(DIR, ".dirty")
MODEL, PROMPT = "sonnet", "pass-v4"
MIN_GAP = timedelta(minutes=50)   # about hourly per camera when snow is forecast (storm mode) or seen
CALM_GAP = timedelta(minutes=170) # about every 3 hours otherwise (D11)
MIN_SUN = -6.0                    # read in day and civil twilight only
MONTH_CAP_USD = 40.0             # D11 (was D9: 15)
SHOW_K = 0.7                      # below this a reading is "can't tell" on the page
READ_CAMS = [0, 1]                # D9: 2 cameras per pass; a pass can name its two with "read_cams" in passes.json
AUDIT_MODEL = "opus"
AUDIT_SHARE = 0.03                # routine Opus re-reads outside storms (only while under pace); 0.10 -> 0.03 on 2026-12-01 for D24 (Opus audits were ~$0.6/day; daily drift vs official reports also watches quality)
UNSURE_DAY_MAX = 30               # Q22: Opus second looks at unsure snow calls outside storms, per UTC day (~$0.42/day max)
STORM_EVENTS = {"Winter Storm Warning", "Winter Weather Advisory", "Blizzard Warning", "Ice Storm Warning"}
STORM_SNOW_MM = 50.8              # NWS forecast of >= 2 in of snow in the next 24 h also starts storm mode
STORM_AFTER = timedelta(hours=12) # storm mode lasts this long after the last trigger
UA = "conditionsnow.com (hello@conditionsnow.com)"
STUDENT_CFG = os.path.join(ROOT, "config", "student.json")
STUDENT_BUDGET_S = 150            # student embeds within this; the rest go to Sonnet (read step timeout 6 min)
SNOW_LOOKBACK = timedelta(hours=6)
BATCH_WAIT_S = 120                # Q21c (2): wait this long for a calm-read batch, then leave it for the next run
BATCH_KEEP = timedelta(hours=24)  # batches expire after 24 h; drop older pending ids
SNOW_S = {"partly", "covered", "ice"}
CHAIN_RULES = {"Required", "Required for some vehicles", "Traction tires required", "Advised"}
WEBCAM_BUDGET_S = 60              # Q38 run 2b: student time for the webcam-page captions (~2 images/s on the runner)
OFFICIAL_DRY_FRESH = timedelta(hours=12)  # D36: a report updated within this long can undo a student-alone snow call


def day_file(d):
    return os.path.join(DIR, f"{d.isoformat()}.jsonl")


def ledger_file(now):
    return os.path.join(DIR, f"ledger-{now:%Y-%m}.json")


def audit_file(d):
    return os.path.join(DIR, f"audit-{d.isoformat()}.jsonl")


def webcam_file(d):
    """Q38 run 2b: student captions for the webcam-page cameras we never read; kept apart from the readings files so
    they never reach the pass summary, the snow/storm rules, drift, costs or the D9 ledger."""
    return os.path.join(DIR, f"webcam-{d.isoformat()}.jsonl")


STORMS = os.path.join(DIR, "storms.json")
THUMBS = os.path.join(DIR, "thumbs")
THUMBS_DIRTY = os.path.join(DIR, ".thumbs-dirty")
THUMB_W = 240
PENDING = os.path.join(DIR, "batch-pending.json")


def calm_split(due, busy):
    """Q21c step 2: (synchronous cameras, batch cameras). Batch = passes not in `busy` (storm mode, snow in 3 h or 6 h)."""
    return [c for c in due if c["pass"] in busy], [c for c in due if c["pass"] not in busy]


def base_row(t, p, c, r, model):
    """One readings row (Sonnet, Opus or the student's shape) for pass p, camera c at ISO time t."""
    return {"t": t, "p": p, "c": c, "s": r.get("s"), "cl": r.get("cl"), "b": r.get("b"), "f": r.get("f"),
            "v": r.get("v"), "u": r.get("u"), "k": round(float(r.get("k") or 0), 2), "m": f"{model}-{PROMPT}"}


def add_opus(row, opus):
    """Q22 (D22): Opus's second look rides on the Sonnet row, so the page can see when both say snow."""
    row.update(o=opus.get("s"), ou=opus.get("u"), ok=round(float(opus.get("k") or 0), 2))
    return row


def raw_rel(run_dir, p, c):
    """Dataset path of this run's camera image (hf_push.py: raw/ + the path under out/)."""
    rel = os.path.relpath(run_dir, os.path.join(ROOT, "out")).replace(os.sep, "/")
    return f"raw/{rel}/{p}/{c}.jpg"


def load_pending():
    try:
        x = json.load(open(PENDING))
        return x if isinstance(x, list) else []
    except (OSError, ValueError):
        return []



def thumb_rel(t, p, c):
    """Dataset-relative name of the thumbnail for the reading at time t (aware datetime) of pass p, camera c."""
    t = t.astimezone(timezone.utc)
    return f"{t:%Y-%m-%d}/{p}/{t:%H%M}-{c}.jpg"


def make_thumb(raw):
    from PIL import Image
    import io
    im = Image.open(io.BytesIO(raw)).convert("RGB")
    if im.width > THUMB_W:
        im = im.resize((THUMB_W, max(1, round(im.height * THUMB_W / im.width))), Image.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=80, optimize=True)
    return buf.getvalue()


def fetch_thumbs(rels, token=None):
    """Download missing thumbnails (dataset-relative names) into THUMBS; best effort, returns how many are local."""
    token = token or os.environ.get("HF_TOKEN")
    missing = [r for r in dict.fromkeys(rels) if not os.path.exists(os.path.join(THUMBS, r))]
    if missing and token:
        from huggingface_hub import hf_hub_download

        def get(rel):
            try:
                hf_hub_download(REPO, f"thumbs/{rel}", repo_type="dataset", token=token, local_dir=DIR)
                return 1
            except Exception:  # not there (older readings have none) or HF down: the item shows without a picture
                return 0
        with cf.ThreadPoolExecutor(8) as ex:
            got = sum(ex.map(get, missing))
        print(f"thumbs: {got} of {len(missing)} downloaded")
    return sum(os.path.exists(os.path.join(THUMBS, r)) for r in rels)


def nws(url):
    import urllib.request
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/geo+json"})
    with urllib.request.urlopen(req, timeout=10) as r:
        return json.loads(r.read())


def storm_trigger(p, now):
    """Why storm mode should be on for this pass right now, or "" (NWS alerts, then gridpoint snowfall)."""
    pt = f'{p["lat"]:.4f},{p["lon"]:.4f}'
    for f in nws(f"https://api.weather.gov/alerts/active?point={pt}").get("features", []):
        ev = f["properties"].get("event", "")
        if ev in STORM_EVENTS:
            return f'{ev} until {f["properties"].get("ends") or f["properties"].get("expires")}'
    grid = nws(nws(f"https://api.weather.gov/points/{pt}")["properties"]["forecastGridData"])
    mm = 0.0
    for v in grid["properties"].get("snowfallAmount", {}).get("values", []):
        start = datetime.fromisoformat(v["validTime"].split("/")[0])
        if now - timedelta(hours=1) <= start < now + timedelta(hours=24):
            mm += v.get("value") or 0.0
    return f"NWS forecast {mm / 25.4:.1f} in of snow in 24 h" if mm >= STORM_SNOW_MM else ""


def update_storms(passes, now):
    """Refresh readings/storms.json; returns {pass slug: reason} for passes in storm mode now (incl. the 12 h after)."""
    try:
        storms = json.load(open(STORMS))
    except (OSError, ValueError):
        storms = {}
    import concurrent.futures as cf

    def check(p):
        try:
            return storm_trigger(p, now)
        except Exception as ex:  # NWS down: keep what we knew
            return ex
    with cf.ThreadPoolExecutor(6) as ex:  # 3 requests per pass; one after another this was 90 s of every daylight run
        found = dict(zip(passes, ex.map(check, passes.values())))
    for slug, why in found.items():
        if isinstance(why, Exception):
            print("storm check failed:", slug, type(why).__name__)
            continue
        if not why:
            continue
        hist = storms.setdefault(slug, [])
        if hist and now - datetime.fromisoformat(hist[-1]["last"]) <= STORM_AFTER:
            hist[-1].update(last=now.isoformat(), why=why)
        else:
            hist.append({"since": now.isoformat(), "last": now.isoformat(), "why": why})
            print("storm mode on:", slug, why)
    os.makedirs(DIR, exist_ok=True)
    json.dump(storms, open(STORMS, "w"), indent=1)
    return storms_now(now, storms)


def storms_now(now, storms=None):
    """{pass slug: reason} for passes in storm mode now, from readings/storms.json as it stands (no NWS calls)."""
    if storms is None:
        try:
            storms = json.load(open(STORMS))
        except (OSError, ValueError):
            storms = {}
    return {slug: h[-1]["why"] for slug, h in storms.items()
            if h and now - datetime.fromisoformat(h[-1]["last"]) <= STORM_AFTER}


def spot_pick(now, c, share):
    """Deterministic spot-check sample of student answers (Q21): these still go to Sonnet."""
    import hashlib
    h = hashlib.sha256(f'spot|{now.isoformat()}|{c["pass"]}|{c["cam"]}'.encode()).digest()
    return h[0] < 256 * share


def official_block(now):
    """{pass: reason} from the latest official status row per pass (history/, pulled before reading): snow, ice, closure or
    chain rules block student answers. Passes with no row in the last hour are missing from the result (also blocked)."""
    import history
    last = {}
    for r in history.load(now, hours=1):
        last[r.get("p")] = r
    out = {}
    for p, r in last.items():
        why = ""
        if r.get("lv") in ("snowice", "closed"):
            why = f'official {r.get("lv")}'
        elif r.get("sn") in ("Yes", "In places"):
            why = "official snow"
        elif r.get("ch") in CHAIN_RULES:
            why = "official chains"
        out[p] = why
    return out


def road_bare(road):
    """D36: the report's road wording says bare, dry or wet with no snow or ice words (drift.official's words, plus frost)."""
    import re
    t = (road or "").lower()
    if not t or re.search(r"no report|chain control|closed|closure|seasonal", t):
        return False
    if re.search(r"\b(snow|ice|icy|compact(ed)?|slush|slushy|packed|frost)\b", t):
        return False
    return bool(re.search(r"\b(bare|dry|wet)\b", t))


def official_dry(now, rows=None):
    """D36 (owner 2026-12-09): passes whose latest official row (last hour) is fresh (the report's own updated time is
    under 12 h old) and says dry/bare, with no snow, ice, closure or chain answer. Reports without an updated time
    (MDT, Caltrans chain controls) never count as fresh."""
    if rows is None:
        import history
        rows = history.load(now, hours=1)
    last = {}
    for r in rows:
        last[r.get("p")] = r
    out = set()
    for p, r in last.items():
        try:
            up = datetime.fromisoformat(r["up"]) if r.get("up") else None
        except (TypeError, ValueError):
            up = None
        if up is None or up.tzinfo is None or not (timedelta(minutes=-10) <= now - up <= OFFICIAL_DRY_FRESH):
            continue
        if r.get("lv") in ("snowice", "closed") or r.get("sn") in ("Yes", "In places") or r.get("ch") in CHAIN_RULES:
            continue
        if road_bare(r.get("road")):
            out.add(p)
    return out


def snow6_set(rows, dry):
    """Passes with snow on the lanes (k >= 0.5) or falling snow in `rows`. D36: a student-alone snow call (m student-*)
    does not count on a pass in `dry` (fresh official dry/bare report); Claude's snow calls always count."""
    out = set()
    for r in rows:
        if not (r.get("f") == "y" or (r.get("s") in SNOW_S and float(r.get("k") or 0) >= 0.5)):
            continue
        if str(r.get("m") or "").startswith("student") and r.get("p") in dry:
            continue
        out.add(r["p"])
    return out


def cascade_split(due, run_dir, now, storm, snow6, cfg, answer_fn=None):
    """Q21: which due cameras the student answers alone. Returns (student rows, Sonnet cameras, {(p, c): extra fields for
    the Sonnet row}, summary Counter). Never raises: on any failure every camera goes to Sonnet."""
    from collections import Counter
    tally = Counter()
    try:
        if answer_fn is None:
            import student_shadow  # numpy/torch may be missing: then Sonnet reads all
            answer_fn = student_shadow.student_answers
        imgs = {(c["pass"], c["cam"]): os.path.join(run_dir, c["pass"], f'{c["cam"]}.jpg') for c in due}
        ans, allow, hname = answer_fn(imgs, cfg, STUDENT_BUDGET_S)
        off = official_block(now)
    except Exception as ex:  # torch missing, HF down, model error: read with Sonnet as before
        print("cascade: student unavailable, Sonnet reads all:", type(ex).__name__, str(ex)[:150])
        return [], list(due), {}, Counter(failed=len(due))
    gate, umin = float(cfg.get("bare_gate", 0.95)), float(cfg.get("usable_min", 0.5))
    share = float(cfg.get("spot_check", 0.10))
    # D33 (owner 2026-12-05: "let's start publishing when our model has decent confidence"): the student may also publish
    # snow on the lanes when P(snow) >= snow_gate (owner's 100 at 0.9: right 14/18, catches 14/20). A wrong snow call errs
    # toward caution, so no guardrail blocks it. On by default only while the API is unavailable (cfg["student_snow"]).
    snow_on, sgate = bool(cfg.get("student_snow")), float(cfg.get("snow_gate", 0.9))
    student, sonnet, extra = [], [], {}
    for c in due:
        a = ans.get((c["pass"], c["cam"]))
        if not a:
            sonnet.append(c)
            tally["no student answer"] += 1
            continue
        p = c["pass"]
        if snow_on and a["pu"] >= umin and 1 - a["pb"] >= sgate and sun_ok(p, now, float(cfg.get("snow_min_sun", 3.0))):
            tally["student snow"] += 1
            student.append((c, {"s": "partly", "u": "ok", "k": round(1 - a["pb"], 2), "cl": None, "b": None, "f": None,
                                "v": None, "pb": a["pb"], "pu": a["pu"], "pf": a.get("pf"), "h": hname, "ms": 1}))
            continue
        calm = p not in storm and p not in snow6
        if a["pu"] < umin:
            why = "" if calm else ("storm" if p in storm else "snow seen 6h")
            kind = "unusable"
        else:
            kind = "bare"
            if a["pb"] < gate:
                why = "p(bare)"
            elif a["pb"] * a["pu"] < SHOW_K:
                why = "confidence"
            elif a.get("pf") is not None and a["pf"] >= 0.5:
                why = "falling"
            elif p not in allow:
                why = "not in allow-list"
            elif p in storm:
                why = "storm"
            elif p in snow6:
                why = "snow seen 6h"
            elif p not in off:
                why = "no official row"
            elif off[p]:
                why = off[p]
            else:
                why = ""
        info = {"pb": a["pb"], "pu": a["pu"]}
        if why:
            tally[why] += 1
            sonnet.append(c)
            extra[(p, c["cam"])] = dict(info, g=why)
        elif spot_pick(now, c, share):
            tally["spot " + kind] += 1
            sonnet.append(c)
            extra[(p, c["cam"])] = dict(info, g="spot", x="spot")
        else:
            tally["student " + kind] += 1
            if kind == "bare":
                r = {"s": "bare", "u": "ok", "k": round(a["pb"] * a["pu"], 2)}
            else:
                r = {"s": None, "u": "no", "k": round(1 - a["pu"], 2)}
            student.append((c, dict(r, cl=None, b=None, f=None, v=None, pb=a["pb"], pu=a["pu"], pf=a.get("pf"), h=hname)))
    return student, sonnet, extra, tally


def first_cam(p):
    """The pass's primary camera (summit/first of "read_cams")."""
    return p.get("read_cams", READ_CAMS)[0]


def one_cam_hold(due, passes, busy, recent):
    """Q21c step 1 (owner 2026-12-01, D24 savings): on a calm pass (not in storm mode, no snow seen in the last 6 h) only
    the first camera is read. The other camera waits unless the first one's image is unusable: it is held when the first
    camera is due in this run (released after, by released(), if that image comes back unusable) and skipped when the first
    camera had a usable reading in the last 3 h (`recent` {pass: True/False}). Returns (cameras to read now, {pass: held})."""
    here = {c["pass"] for c in due if c["cam"] == first_cam(passes[c["pass"]])}
    now_list, held, skipped = [], {}, 0
    for c in due:
        p = passes[c["pass"]]
        if c["pass"] in busy or c["cam"] == first_cam(p) or len(p.get("read_cams", READ_CAMS)) < 2:
            now_list.append(c)
        elif c["pass"] in here:
            held.setdefault(c["pass"], []).append(c)
        elif recent.get(c["pass"]):
            skipped += 1
        else:  # first camera missing this run and no usable recent reading: read this one
            now_list.append(c)
    return now_list, held, skipped


def released(held, passes, results):
    """Held cameras whose pass's first camera came back unusable or failed this run. results: {(pass, cam): row or None}."""
    out = []
    for p, cams in held.items():
        r = results.get((p, first_cam(passes[p])))
        if not r or r.get("u") not in ("ok", None) or r.get("s") in (None, "u"):
            out += cams
    return out


def second_look(r, in_storm, routine_ok, picked, daylight=True, unsure_ok=True):
    """Why Opus re-reads this Sonnet reading, or "" (Q22, owner D22 2026-11-30). Only Sonnet's unsure readings
    (k < SHOW_K) get one: in storm mode always ("storm"); outside storms when Sonnet says snow on the lanes ("unsure"),
    in daylight only (sun >= 0: on the Teton storm set Opus confirmed 3/10 twilight snow images vs 45/51 by day), while
    the month's spend is under pace and today's unsure looks are under UNSURE_DAY_MAX. Confident Sonnet readings get no
    Opus, except the routine ~AUDIT_SHARE audit sample while under pace (drift check)."""
    if not r:
        return ""
    unsure = float(r.get("k") or 0) < SHOW_K
    if in_storm:
        return "storm" if unsure else ""
    if unsure and r.get("s") in SNOW_S and routine_ok and daylight and unsure_ok:
        return "unsure"
    return "audit" if routine_ok and picked else ""


def two_say_snow(r):
    """Q22 (D22): Sonnet's unsure reading and Opus's second look both see snow on the lanes, on a usable image."""
    return (r.get("s") in SNOW_S and r.get("o") in SNOW_S and r.get("u") in ("ok", None)
            and r.get("ou") in ("ok", None))


def audit_pick(now, c):
    """Deterministic ~AUDIT_SHARE sample of routine readings."""
    import hashlib
    h = hashlib.sha256(f'{now.isoformat()}|{c["pass"]}|{c["cam"]}'.encode()).digest()
    return h[0] < 256 * AUDIT_SHARE


def load(now, hours=24, fname=None):
    """Rows from the last `hours` before `now`, oldest first, de-duplicated by (time, pass, camera). fname: the file for
    a date (default the readings file; webcam_file for the Q38 captions)."""
    rows, seen = [], set()
    for d in sorted({(now - timedelta(hours=hours)).date(), now.date()}):
        try:
            with open((fname or day_file)(d)) as f:
                for line in f:
                    try:
                        r = json.loads(line)
                        t = datetime.fromisoformat(r["t"])
                    except (ValueError, KeyError):
                        continue
                    k = (r["t"], r.get("p"), r.get("c"))
                    if k in seen or not (now - timedelta(hours=hours) <= t <= now):
                        continue
                    seen.add(k)
                    r["_t"] = t
                    rows.append(r)
        except FileNotFoundError:
            pass
    rows.sort(key=lambda r: r["_t"])
    return rows


def pull():
    from huggingface_hub import hf_hub_download
    try:
        from huggingface_hub.errors import RemoteEntryNotFoundError as Missing
    except ImportError:
        from huggingface_hub.utils import EntryNotFoundError as Missing
    try:
        from huggingface_hub.errors import LocalEntryNotFoundError as Offline
    except ImportError:
        from huggingface_hub.utils import LocalEntryNotFoundError as Offline
    token = os.environ.get("HF_TOKEN")
    if not token:
        print("HF_TOKEN not set; no readings this run")
        return 0
    os.makedirs(DIR, exist_ok=True)
    now = datetime.now(timezone.utc)
    names = [f"{d.isoformat()}.jsonl" for d in (now.date() - timedelta(days=1), now.date())]
    names += [f"audit-{d.isoformat()}.jsonl" for d in (now.date() - timedelta(days=1), now.date())]
    names += [os.path.basename(webcam_file(d)) for d in (now.date() - timedelta(days=1), now.date())]
    names += [os.path.basename(ledger_file(now)), "storms.json", os.path.basename(PENDING)]
    for name in names:
        try:
            hf_hub_download(REPO, f"readings/{name}", repo_type="dataset", token=token, local_dir=DIR)
            os.replace(os.path.join(DIR, "readings", name), os.path.join(DIR, name))
            print("pulled", name)
        except Missing as ex:
            if isinstance(ex, Offline):
                raise
            print("none yet:", name)
    with open(PULLED, "w") as f:
        f.write(now.isoformat())
    return 0


def latest_run():
    runs = sorted(glob.glob(os.path.join(ROOT, "out", "*", "*", "manifest.json")))
    if not runs:
        return None, {}
    with open(runs[-1]) as f:
        return os.path.dirname(runs[-1]), json.load(f)


_PASSES = {}


def sun_ok(slug, now, min_sun):
    """D33 follow-up (12-07: Raynolds Pass called snow on dark twilight lanes while MDT said Dry): the student's snow call
    needs the sun at least min_sun degrees up. Unknown pass or error: allow (the bare path has its own rules)."""
    try:
        if not _PASSES:
            with open(os.path.join(ROOT, "config", "passes.json")) as f:
                _PASSES.update({x["slug"]: x for x in json.load(f)["ready"]})
        import bakeoff as b
        p = _PASSES[slug]
        return b.sun_elevation(p["lat"], p["lon"], now) >= min_sun
    except Exception:
        return True


def api_ok(b, key):
    """Owner 2026-12-04: when the Anthropic account is out of credit, keep going without it. One tiny probe per run that
    has cameras due (a 1-token Haiku text call, ~$0.00001). Only billing/auth refusals switch to no-API mode; anything
    else (timeouts, 5xx) counts as up, so one network blip never drops readings."""
    try:
        b.http("POST", b.API, key, {"model": b.MODELS["haiku"][0], "max_tokens": 1,
                                    "messages": [{"role": "user", "content": "ok"}]})
        return True
    except Exception as ex:
        msg = str(ex).lower()
        if any(w in msg for w in ("credit balance", "billing", "authentication", "x-api-key", "permission", "http 401", "http 403")):
            print("API unavailable, student-only readings this run:", str(ex)[:160])
            return False
        return True


def read():
    key = os.environ.get("ANTHROPIC_API_KEY")
    if not (key and os.path.exists(PULLED)):
        print("no API key or readings pull failed; not reading cameras")
        return 0
    import bakeoff as b
    run_dir, manifest = latest_run()
    if not run_dir:
        return 0
    now = datetime.fromisoformat(manifest["fetched_at"])
    with open(os.path.join(ROOT, "config", "passes.json")) as f:
        passes = {p["slug"]: p for p in json.load(f)["ready"] if p.get("read", True)}
    led_path = ledger_file(now)
    try:
        led = json.load(open(led_path))
    except (OSError, ValueError):
        led = {"month": f"{now:%Y-%m}", "budget_usd": MONTH_CAP_USD, "spent_usd": 0.0, "images": 0}
    if led["spent_usd"] >= MONTH_CAP_USD:
        print(f"monthly cap reached (${led['spent_usd']:.2f}); not reading")
        return 0
    import time as _time
    t0 = _time.time()
    pend, late, late_usd, pend0 = [], [], 0.0, load_pending()
    orows, oaudits, late_ausd = [], [], 0.0  # D32: held Sonnet rows whose Opus batch ended (or expired)
    for e in pend0:  # Q21c step 2: collect calm-read batches an earlier run left behind
        et = datetime.fromisoformat(e["t"])
        try:
            st = b.http("GET", f"{b.API}/batches/{e['id']}", key)
        except Exception as ex:
            print("batch status failed:", e["id"], type(ex).__name__)
            st = {}
        if st.get("processing_status") == "ended":
            try:
                res = b.batch_results(key, {"x": st}).get("x", {})
            except Exception as ex:
                print("batch results failed:", e["id"], type(ex).__name__)
                pend.append(e)
                continue
            if e.get("kind") == "opus":  # D32: Opus second looks for held Sonnet rows
                got = 0
                for cam in e["cams"]:
                    o = res.get(cam["id"], {"error": "missing", "usage": {}})
                    late_ausd += b.cost(AUDIT_MODEL, o.get("usage", {}), batch=True)
                    rw = dict(cam["row"])
                    if o.get("reading"):
                        got += 1
                        add_opus(rw, o["reading"])
                        oaudits.append(dict(base_row(rw["t"], rw["p"], rw["c"], o["reading"], AUDIT_MODEL),
                                            why=cam["why"], bt=1))
                    else:
                        print("opus batch reading failed:", rw["p"], rw["c"], o.get("error"))
                    orows.append(rw)
                print(f"opus batch {e['id']} from {e['t']} collected: {got}/{len(e['cams'])} second looks")
                continue
            for cam in e["cams"]:
                o = res.get(cam["id"], {"error": "missing", "usage": {}})
                late_usd += b.cost(MODEL, o.get("usage", {}), batch=True)
                if o.get("reading"):
                    late.append((et, cam, o["reading"]))
                else:
                    print("batch reading failed:", cam["p"], cam["c"], o.get("error"))
            print(f"batch {e['id']} from {e['t']} collected: {sum(1 for x in late if x[0] == et)}/{len(e['cams'])} readings")
        elif now - et < BATCH_KEEP:
            pend.append(e)
        else:
            if e.get("kind") == "opus":  # Opus never came back: keep Sonnet's reading as it was
                orows += [dict(cam["row"]) for cam in e["cams"]]
            print("batch dropped (older than 24 h):", e["id"])
    held_rows = [dict(r, _t=datetime.fromisoformat(r["t"])) for r in orows] + [
        dict(cam["row"], _t=datetime.fromisoformat(cam["row"]["t"])) for e in pend if e.get("kind") == "opus"
        for cam in e["cams"]]  # D32: rows written this run or still waiting for Opus count as read
    last, snowy = {}, set()
    for e in pend:  # a camera with a reading still in a batch counts as read
        for cam in e["cams"]:
            if e.get("kind") != "opus":
                last[(cam["p"], cam["c"])] = max(last.get((cam["p"], cam["c"]), datetime.fromisoformat(e["t"])),
                                                 datetime.fromisoformat(e["t"]))
    for et, cam, r in late:
        last[(cam["p"], cam["c"])] = max(last.get((cam["p"], cam["c"]), et), et)
        if r.get("f") == "y" or (r.get("s") in SNOW_S and float(r.get("k") or 0) >= SHOW_K):
            if now - et <= timedelta(hours=3):
                snowy.add(cam["p"])
    for r in load(now, hours=3) + [r for r in held_rows if now - r["_t"] <= timedelta(hours=3)]:
        last[(r["p"], r["c"])] = max(last.get((r["p"], r["c"]), r["_t"]), r["_t"])
        if r.get("f") == "y" or (r.get("s") in ("partly", "covered", "ice") and float(r.get("k") or 0) >= SHOW_K):
            snowy.add(r["p"])
    cand, too_old = [], []
    for c in manifest.get("cams", []):
        p = passes.get(c["pass"])
        if not p or not c.get("saved") or c["cam"] not in p.get("read_cams", READ_CAMS):
            continue
        if b.sun_elevation(p["lat"], p["lon"], now) < MIN_SUN:
            continue
        if old_image(c, now):  # a stuck camera: its photo says nothing about the road now
            too_old.append(f'{c["pass"]}/{c["cam"]}')
            continue
        if now - last.get((c["pass"], c["cam"]), now - 2 * CALM_GAP) < MIN_GAP:
            continue
        cand.append(c)
    if too_old:
        print("not read, image over 30 min old:", ", ".join(too_old))
    storm = update_storms({c['pass']: passes[c['pass']] for c in cand}, now) if cand else {}
    due = [c for c in cand if c["pass"] in storm or c["pass"] in snowy
           or now - last.get((c["pass"], c["cam"]), now - 2 * CALM_GAP) >= CALM_GAP]
    if not due:
        print("no cameras due" + (" (calm: every 3 h)" if cand else ""))
        if not (late or orows or pend != pend0):
            return 0
    cfg = {}
    try:
        cfg = json.load(open(STUDENT_CFG))
    except (OSError, ValueError):
        pass
    api = cfg.get("api", "auto")  # "auto" (probe), "on", or "off" (no Anthropic calls at all)
    no_api = bool(due) and (api == "off" or (api == "auto" and not api_ok(b, key)))
    if no_api:  # student answers bare where every guardrail is clear; everything else gets no new reading this run
        cfg = dict(cfg, cascade=True, spot_check=0.0, batch_calm=False,
                   student_snow=cfg.get("student_snow_no_api", True))  # D33: publish the student's confident snow too
    six = load(now, hours=SNOW_LOOKBACK.total_seconds() / 3600) + [r for r in held_rows if now - r["_t"] <= SNOW_LOOKBACK]
    try:
        dry = official_dry(now)
    except Exception as ex:  # history missing or odd: no release, as before D36
        print("official_dry failed:", type(ex).__name__)
        dry = set()
    snow6 = snow6_set(six, dry)
    snow6 |= snow6_set([dict(r, p=cam["p"]) for et, cam, r in late if now - et <= SNOW_LOOKBACK], dry)
    undo = snow6_set(six, set()) - snow6
    if undo:
        print("D36: student-alone snow call released by a fresh official dry/bare report:", ", ".join(sorted(undo)))
    recent = {}  # Q21c: was the first camera's latest reading in the last 3 h usable?
    for r in load(now, hours=3) + [dict(r, p=cam["p"], c=cam["c"], _t=et) for et, cam, r in late] + held_rows:
        if r["p"] in passes and r["c"] == first_cam(passes[r["p"]]):
            recent[r["p"]] = r.get("u") in ("ok", None) and r.get("s") not in (None, "u")
    for e in pend:  # first camera still in a batch: assume usable until it lands (then the next run decides)
        for cam in e["cams"]:
            if cam["p"] in passes and cam["c"] == first_cam(passes[cam["p"]]):
                recent.setdefault(cam["p"], True)
    held, skipped = {}, 0
    if cfg.get("one_cam", True):
        due, held, skipped = one_cam_hold(due, passes, set(storm) | snowy | snow6, recent)
    student, extra, tally = [], {}, None
    if cfg.get("cascade") and due:
        student, due, extra, tally = cascade_split(due, run_dir, now, storm, snow6, cfg)
    if no_api:
        print(f"no API: {len(due)} cameras get no new reading this run (student not sure, or a guardrail is up)")
        due, extra = [], {}
    month_days = ((now.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)).day
    pace = MONTH_CAP_USD * ((now.day - 1) + now.hour / 24) / month_days
    routine_ok = led["spent_usd"] < pace
    import threading
    lock, unsure_used = threading.Lock(), [0]
    try:  # Q22: today's unsure-snow second looks so far (the audit file was pulled with the readings)
        with open(audit_file(now.date())) as f:
            unsure_used[0] = sum(1 for line in f if '"why":"unsure"' in line)
    except OSError:
        pass

    def call(model, b64):
        try:
            return b.parse_msg(b.http("POST", b.API, key, b.v4_params(model, b64)))
        except Exception as ex:  # one camera failing must never stop the deploy
            return {"error": f"{type(ex).__name__}: {str(ex)[:150]}", "usage": {}}

    def b64_of(c):
        raw = open(os.path.join(run_dir, c["pass"], f'{c["cam"]}.jpg'), "rb").read()
        return base64.b64encode(b.shrink(raw)[0]).decode()

    batch_storm = bool(cfg.get("batch_storm", True))  # D32: storm reads and Opus second looks through batches too
    ohold = []  # D32: (camera, why, image b64, Sonnet row) waiting for an Opus second look in a batch

    def look(c, r, in_storm, when, daylight):
        """Why Opus re-reads this reading (second_look), counting today's unsure looks."""
        with lock:
            why = second_look(r, in_storm, routine_ok, audit_pick(when, c), daylight, unsure_used[0] < UNSURE_DAY_MAX)
            if why == "unsure":
                unsure_used[0] += 1
        return why

    def one(c, out=None, defer=False):  # out given = Sonnet already read it in a batch (Q21c step 2)
        b64 = b64_of(c)
        out = out if out is not None else call(MODEL, b64)
        p = passes[c["pass"]]
        why = look(c, out.get("reading"), c["pass"] in storm, now, b.sun_elevation(p["lat"], p["lon"], now) >= 0)
        if why and defer:  # D32: the Opus second look goes into a batch below
            return c, out, ("defer", why, b64)
        return c, out, (why, call(AUDIT_MODEL, b64)) if why else None

    def row(c, r, model, opus=None, t=None, ext=None):
        out = base_row((t or now).isoformat(), c["pass"], c["cam"], r, model)
        if model == MODEL:
            out.update(extra.get((c["pass"], c["cam"]), {}) if ext is None else ext)
            if opus:
                add_opus(out, opus)
        return out

    def keep_thumb(c):  # Q17: keep the image this reading came from, small
        try:
            rel = thumb_rel(now, c["pass"], c["cam"])
            os.makedirs(os.path.dirname(os.path.join(THUMBS, rel)), exist_ok=True)
            with open(os.path.join(THUMBS, rel), "wb") as f:
                f.write(make_thumb(open(os.path.join(run_dir, c["pass"], f'{c["cam"]}.jpg'), "rb").read()))
            thumbs.append(rel)
        except Exception as ex2:
            print("thumb failed:", c["pass"], c["cam"], type(ex2).__name__)

    rows, audits, usd, ausd, thumbs, srows, results = [], [], 0.0, 0.0, [], [], {}
    brows = []  # rows read through a batch (in this run or collected late)

    def run(sonnet_cams, student_rows, done=None):
        nonlocal usd, ausd
        bt = done is not None
        with cf.ThreadPoolExecutor(4) as ex:
            work = (ex.map(lambda c: one(c, done[(c["pass"], c["cam"])], defer=batch_storm), sonnet_cams) if bt
                    else ex.map(one, sonnet_cams))
            for c, out, aud in work:
                usd += b.cost(MODEL, out.get("usage", {}), batch=bt)
                r = out.get("reading")
                results[(c["pass"], c["cam"])] = r
                if not r:
                    print("reading failed:", c["pass"], c["cam"], out.get("error"))
                    continue
                if aud and aud[0] == "defer":  # D32: row held until its Opus batch answers
                    ohold.append((c, aud[1], aud[2], dict(row(c, r, MODEL), bt=1)))
                    continue
                opus = None
                if aud:
                    why, aout = aud
                    ausd += b.cost(AUDIT_MODEL, aout.get("usage", {}))
                    if aout.get("reading"):
                        opus = aout["reading"]
                        audits.append(dict(row(c, opus, AUDIT_MODEL), why=why))
                    else:
                        print("audit failed:", c["pass"], c["cam"], aout.get("error"))
                rows.append(dict(row(c, r, MODEL, opus), bt=1) if bt else row(c, r, MODEL, opus))
                if bt:
                    brows.append(rows[-1])
                else:
                    keep_thumb(c)  # batch cameras got their thumbnail when submitted
        for c, r in student_rows:  # Q21 cascade: the student's own answers, no API call
            results[(c["pass"], c["cam"])] = r
            srows.append({"t": now.isoformat(), "p": c["pass"], "c": c["cam"], **r, "m": "student-v0"})
            keep_thumb(c)

    def wait_batch(bid, deadline):
        """The batch's results ({custom_id: parsed}) once it has ended, or None at the deadline."""
        st = {}
        while True:
            try:
                st = b.http("GET", f"{b.API}/batches/{bid}", key)
            except Exception as ex:
                print("batch status failed:", type(ex).__name__)
                st = {}
            if st.get("processing_status") == "ended" or _time.time() > deadline:
                break
            _time.sleep(10)
        if st.get("processing_status") == "ended":
            try:
                return b.batch_results(key, {"x": st}).get("x", {})
            except Exception as ex:
                print("batch results failed:", type(ex).__name__)
        return None

    if not cfg.get("batch_calm", True):
        sync, batch_cams = due, []
    elif batch_storm:  # D32: storm and snow passes too
        sync, batch_cams = [], list(due)
    else:
        sync, batch_cams = calm_split(due, set(storm) | snowy | snow6)
    bid = None
    if batch_cams:  # Q21c step 2: Sonnet reads at batch (half) price
        try:
            reqs = [{"custom_id": f"r{i}", "params": b.v4_params(MODEL, b64_of(c))} for i, c in enumerate(batch_cams)]
            bid = b.http("POST", f"{b.API}/batches", key, {"requests": reqs})["id"]
            for c in batch_cams:
                keep_thumb(c)
        except Exception as ex:
            print("batch submit failed, reading synchronously:", type(ex).__name__, str(ex)[:150])
            sync, batch_cams = due, []
    run(sync, student)
    waiting = set()
    nstorm = sum(1 for c in batch_cams if c["pass"] in storm)
    if bid:
        res = wait_batch(bid, min(_time.time() + BATCH_WAIT_S, t0 + 270))  # read step timeout is 6 min
        if res is not None:
            run(batch_cams, [], done={(c["pass"], c["cam"]): res.get(f"r{i}", {"error": "missing", "usage": {}})
                                      for i, c in enumerate(batch_cams)})
            print(f"batch {bid}: {len(batch_cams)} reads ({nstorm} storm) ended in {_time.time() - t0:.0f} s of the read step")
        else:
            pend.append({"id": bid, "t": now.isoformat(), "cams": [
                dict(id=f"r{i}", p=c["pass"], c=c["cam"], x=extra.get((c["pass"], c["cam"]), {}),
                     raw=raw_rel(run_dir, c["pass"], c["cam"]), st=int(c["pass"] in storm),
                     d=int(b.sun_elevation(passes[c["pass"]]["lat"], passes[c["pass"]]["lon"], now) >= 0))
                for i, c in enumerate(batch_cams)]})
            waiting = {c["pass"] for c in batch_cams}
            print(f"batch {bid}: {len(batch_cams)} reads ({nstorm} storm) not ended after {_time.time() - t0:.0f} s; "
                  f"next run collects them")
    for et, cam, r in late:  # readings from an earlier run's batch (the image is in the dataset, not on this runner)
        c = {"pass": cam["p"], "cam": cam["c"]}
        rw = dict(row(c, r, MODEL, t=et, ext=cam.get("x") or {}), bt=1, lt=1)
        why = (look(c, r, bool(cam.get("st")), et, bool(cam.get("d")))
               if batch_storm and cam.get("raw") and cam["p"] in passes and not no_api else "")
        if why:  # D32: Opus second look from the dataset copy of the image
            try:
                import hfraw
                ohold.append((c, why, base64.b64encode(b.shrink(hfraw.read(cam["raw"]))[0]).decode(), rw))
                continue
            except Exception as ex:
                print("image for opus second look not found:", cam["raw"], type(ex).__name__)
        rows.append(rw)
        brows.append(rw)
    usd += late_usd
    for rw in orows:  # D32: held rows whose Opus batch ended (or expired) since the last run
        rows.append(dict(rw, lt=1))
        brows.append(rows[-1])
    audits += oaudits
    ausd += late_ausd
    if ohold:  # D32: Opus second looks at batch price; wait what is left of the read step, else the next run collects
        obid = None
        try:
            reqs = [{"custom_id": f"o{i}", "params": b.v4_params(AUDIT_MODEL, x[2])} for i, x in enumerate(ohold)]
            obid = b.http("POST", f"{b.API}/batches", key, {"requests": reqs})["id"]
        except Exception as ex:
            print("opus batch submit failed, second looks synchronously:", type(ex).__name__, str(ex)[:150])
        if obid:
            ores = wait_batch(obid, t0 + 270)
        else:
            with cf.ThreadPoolExecutor(4) as ex:
                ores = {f"o{i}": o for i, o in enumerate(ex.map(lambda x: call(AUDIT_MODEL, x[2]), ohold))}
        if ores is not None:
            for i, (c, why, b64, rw) in enumerate(ohold):
                o = ores.get(f"o{i}", {"error": "missing", "usage": {}})
                ausd += b.cost(AUDIT_MODEL, o.get("usage", {}), batch=bool(obid))
                if o.get("reading"):
                    add_opus(rw, o["reading"])
                    audits.append(dict(base_row(rw["t"], c["pass"], c["cam"], o["reading"], AUDIT_MODEL), why=why,
                                       **({"bt": 1} if obid else {})))
                else:
                    print("audit failed:", c["pass"], c["cam"], o.get("error"))
                rows.append(rw)
                brows.append(rw)
            print(f"opus second looks: {len(ohold)} ({'batch ' + obid if obid else 'synchronous'}) done in "
                  f"{_time.time() - t0:.0f} s of the read step")
        else:
            pend.append({"kind": "opus", "id": obid, "t": now.isoformat(), "cams": [
                dict(id=f"o{i}", p=c["pass"], c=c["cam"], why=why, row=rw) for i, (c, why, b64, rw) in enumerate(ohold)]})
            print(f"opus batch {obid}: {len(ohold)} second looks not ended; next run collects them (rows held until then)")
    again = released({p: v for p, v in held.items() if p not in waiting}, passes, results)  # Q21c: first image unusable -> read the other camera after all
    if again:
        s2 = []
        if cfg.get("cascade"):
            s2, again, x2, t2 = cascade_split(again, run_dir, now, storm, snow6, cfg)
            extra.update(x2)
            tally.update(t2)
        run([] if no_api else again, s2)
    if held or skipped:
        print(f"one camera: {sum(len(v) for v in held.values())} second cameras held on calm passes, "
              f"{len(released(held, passes, results))} read after all (first image unusable); {skipped} skipped "
              f"(first camera read in the last 3 h)")
    os.makedirs(DIR, exist_ok=True)
    days = sorted({datetime.fromisoformat(r["t"]).date() for r in rows + srows} | {now.date()})
    for d in days:
        with open(day_file(d), "a") as f:
            for r in rows + srows:
                if datetime.fromisoformat(r["t"]).date() == d:
                    f.write(json.dumps(r, separators=(",", ":")) + "\n")
    with open(os.path.join(DIR, ".read-now.jsonl"), "w") as f:  # Q21 shadow: what Sonnet read this run, and from which image
        for r in rows:
            if not r.get("lt"):  # late batch rows: their image is not on this runner
                f.write(json.dumps(dict(r, img=os.path.join(run_dir, r["p"], f'{r["c"]}.jpg')), separators=(",", ":")) + "\n")
    dirty = [os.path.basename(day_file(d)) for d in days] + [os.path.basename(led_path), os.path.basename(STORMS)]
    if pend != pend0:
        json.dump(pend, open(PENDING, "w"), indent=0)
        dirty.append(os.path.basename(PENDING))
    if audits:
        with open(audit_file(now.date()), "a") as f:
            for r in audits:
                f.write(json.dumps(r, separators=(",", ":")) + "\n")
        dirty.append(os.path.basename(audit_file(now.date())))
    led["spent_usd"] = round(led["spent_usd"] + usd + ausd, 4)
    led["images"] += len(rows)
    led["batch_images"] = led.get("batch_images", 0) + len(brows)
    led["student_images"] = led.get("student_images", 0) + len(srows)
    led["audit_usd"] = round(led.get("audit_usd", 0.0) + ausd, 4)
    led["audit_images"] = led.get("audit_images", 0) + len(audits)
    json.dump(led, open(led_path, "w"), indent=1)
    with open(DIRTY, "w") as f:
        f.write("\n".join(dirty))
    with open(THUMBS_DIRTY, "w") as f:
        f.write("\n".join(thumbs))
    if tally is not None:
        print(f"cascade: student answered {len(srows)} alone "
              f"({ {k: v for k, v in tally.items() if k.startswith('student ')} }); to Sonnet: "
              f"{ {k: v for k, v in tally.items() if not k.startswith('student ')} }")
    nlate = sum(1 for r in rows if r.get("lt"))  # written this run from an earlier run's batch
    print(f"read {len(rows) - nlate}/{len(due) + len(again)} cameras (batch {len(brows) - nlate}, late batch "
          f"{len(late)}, held rows written {len(orows)}, pending {sum(len(e['cams']) for e in pend)}), ${usd:.3f}; "
          f"opus re-reads {len(audits)} (storm: "
          f"{', '.join(sorted(storm)) or 'none'}), ${ausd:.3f}; month ${led['spent_usd']:.2f} of ${MONTH_CAP_USD:.0f}")
    return 0


def webcam():
    """Q38 run 2b (docs/plan/webcam-pages.md item 3): a caption under every camera of the webcam-first pass pages that
    `read` never reads (not in "read_cams"). Student model only: no API call, no cost, nothing in the D9 ledger. Same
    rules as the cascade's student answers (cascade_split, spot checks off): bare only when every guardrail is clear
    (no storm mode, no snow read on the pass in 6 h, latest official report without snow, ice, closure or chains,
    P(bare) >= bare_gate, confidence >= SHOW_K, no falling snow); snow when P(snow) >= snow_gate with the sun up (D33:
    the student is these cameras' only reader); anything else is a "can't tell" row with the guardrail in "g". Every
    run in daylight and twilight, so the caption reads the image the page shows. Rows go to readings/webcam-<date>.jsonl
    (hf_push.py uploads it with the readings); build_site.py shows them on the camera cards only."""
    if not os.path.exists(PULLED):
        print("webcam: readings pull failed; no captions this run")
        return 0
    run_dir, manifest = latest_run()
    if not run_dir:
        return 0
    import bakeoff as b
    from collections import Counter
    now = datetime.fromisoformat(manifest["fetched_at"])
    with open(os.path.join(ROOT, "config", "passes.json")) as f:
        passes = {p["slug"]: p for p in json.load(f)["ready"] if p.get("webcam") and p.get("read", True)}
    cams = [c for c in manifest.get("cams", []) if c["pass"] in passes and c.get("saved")
            and c["cam"] not in passes[c["pass"]].get("read_cams", READ_CAMS) and not old_image(c, now)
            and b.sun_elevation(passes[c["pass"]]["lat"], passes[c["pass"]]["lon"], now) >= MIN_SUN]
    if not cams:
        print("webcam: no unread webcam-page cameras in daylight this run")
        return 0
    try:
        cfg = json.load(open(STUDENT_CFG))
    except (OSError, ValueError):
        cfg = {}
    if not cfg.get("cascade") or cfg.get("webcam_captions") is False:
        print("webcam: student off; no captions")
        return 0
    cfg = dict(cfg, spot_check=0.0, student_snow=cfg.get("webcam_snow", True))
    try:
        dry = official_dry(now)
    except Exception as ex:
        print("webcam: official_dry failed:", type(ex).__name__)
        dry = set()
    snow6 = snow6_set(load(now, hours=SNOW_LOOKBACK.total_seconds() / 3600), dry)

    def answer(imgs, c, _budget):
        import student_shadow
        return student_shadow.student_answers(imgs, c, WEBCAM_BUDGET_S)

    student, rest, extra, tally = cascade_split(cams, run_dir, now, storms_now(now), snow6, cfg, answer)
    if tally.get("failed"):
        return 0
    t = now.isoformat()
    rows = [{"t": t, "p": c["pass"], "c": c["cam"], **r, "m": "student-v0", "w": 1} for c, r in student]
    rows += [{"t": t, "p": c["pass"], "c": c["cam"], "s": None, "u": None, "k": 0.0, "m": "student-v0", "w": 1,
              **extra.get((c["pass"], c["cam"]), {"g": "no student answer"})} for c in rest]
    os.makedirs(DIR, exist_ok=True)
    with open(webcam_file(now.date()), "a") as f:
        for r in rows:
            f.write(json.dumps(r, separators=(",", ":")) + "\n")
    name = os.path.basename(webcam_file(now.date()))
    have = open(DIRTY).read().split() if os.path.exists(DIRTY) else []
    if name not in have:
        with open(DIRTY, "a") as f:
            f.write(("\n" if have else "") + name)
    shown = Counter(r["s"] if r["s"] and float(r.get("k") or 0) >= SHOW_K and r.get("u") in ("ok", None) else "can't tell"
                    for r in rows)
    print(f"webcam: {len(rows)} captions on {len({r['p'] for r in rows})} passes {dict(shown)}; "
          f"guardrails { {k: v for k, v in tally.items() if not k.startswith('student ')} }")
    return 0


def push():
    if not (os.path.exists(PULLED) and os.path.exists(DIRTY)):
        print("nothing to upload")
        return 0
    from huggingface_hub import HfApi
    api = HfApi(token=os.environ["HF_TOKEN"])
    for name in open(DIRTY).read().split():
        api.upload_file(path_or_fileobj=os.path.join(DIR, name), path_in_repo=f"readings/{name}", repo_id=REPO,
                        repo_type="dataset", commit_message=f"readings {os.environ.get('GITHUB_RUN_ID', 'local')}")
        print("pushed", name)
    rels = open(THUMBS_DIRTY).read().split() if os.path.exists(THUMBS_DIRTY) else []
    if rels:
        from huggingface_hub import CommitOperationAdd
        try:  # one commit for this run's thumbnails; failing here must not hide the readings already pushed
            api.create_commit(repo_id=REPO, repo_type="dataset",
                              operations=[CommitOperationAdd(f"thumbs/{r}", os.path.join(THUMBS, r)) for r in rels],
                              commit_message=f"thumbs {os.environ.get('GITHUB_RUN_ID', 'local')}")
            print("pushed", len(rels), "thumbs")
        except Exception as ex:
            print("thumbs push failed:", type(ex).__name__)
    return 0


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    sys.exit({"pull": pull, "read": read, "push": push, "webcam": webcam}.get(cmd, lambda: print(__doc__) or 2)())
