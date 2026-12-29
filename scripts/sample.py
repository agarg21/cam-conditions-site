#!/usr/bin/env python3
"""Store only a sample of bare-road pictures, every snowy one (Q44, OWNER D61, 2026-12-28).

Called by hf_push.py before its one commit. Decides, for each camera image this run saved in out/, whether it goes to
raw/ in the private HF dataset. The live pages are built from this run's out/, so they never change. JSON (manifest,
feeds), readings, thumbs and status are never dropped.

Keep (first rule that holds wins; the reason is counted):
  nosignal  a signal this run needs is missing or failed (readings or status pull, the pass's official row, sun height,
            the sampler's own state): save the frame (rule f). Not missing: Arizona's 'unknown' with ADOT's list loaded,
            and at night a Utah pass whose UDOT rows loaded but are past UDOT_MAX_AGE (UDOT's off hours)
  read      a readings row for this camera at this run (Claude or the student): the row points at this raw frame
  dup       DROPPED: same bytes (sha1) as the camera's last stored frame (rule e)
  change    within 1 h after the pass's official status changed (rule b)
  strip     summit camera of a webcam page, last stored >= STRIP_GAP ago (the 3-hour strip and last daylight view, rule b)
  snow      daylight/twilight and a snow hint now or in the last 3 h (rule a): official snow/ice/chains/closure, NWS storm
            window (readings/storms.json), a reading of snow or falling snow on the pass, or this camera's latest reading
            not confident
  sample    one frame per camera per 3 h (daylight bare, and night), one an hour at night while a hint holds, at a minute
            that rotates by camera and slot so the light varies (rules c, d)
Anything else is dropped. config/sample.json "mode": "off" | "shadow" (decide, log, keep the state, drop nothing) | "on".

State (HF dataset sample/state.json, private): per camera the last stored time and sha1 and last hint; per pass the
official signature, when it changed, and the last pass-level hint. A camera's "not sure" hint is its latest reading or
caption of the last 3 h. hf_push.py commits the state only together with raw/ (never claims frames it did not store).
"""
import hashlib
import json
import os
import re
from datetime import datetime, timedelta, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CFG = os.path.join(ROOT, "config", "sample.json")
SIGNALS = os.path.join(ROOT, ".sample-signals.json")  # written by build_site.py: road pages' official level (ROAD_STATUS)
STATE_PATH = "sample/state.json"

HINT_AFTER = timedelta(hours=3)
CHANGE_AFTER = timedelta(hours=1)
EVERY = timedelta(hours=3)
NIGHT_HINT_EVERY = timedelta(hours=1)
STRIP_GAP = timedelta(minutes=25)  # build_site.STRIP_STEP 30 min, runs every 15 min
NIGHT_SUN = -6.0                   # read_cams.MIN_SUN: civil twilight counts as daylight
READ_MATCH = timedelta(minutes=2)
SNOW_S = {"snow", "slush", "ice", "partly"}
CHAIN_RULES = {"Required", "Required for some vehicles", "Traction tires required", "Advised"}
SHOW_K = 0.7


def mode():
    try:
        return json.load(open(CFG)).get("mode", "off")
    except (OSError, ValueError, AttributeError):
        return "off"


def iso(t):
    return t.isoformat(timespec="seconds") if t else None


def parse(s):
    try:
        t = datetime.fromisoformat(str(s).replace("Z", "+00:00"))
        return t if t.tzinfo else t.replace(tzinfo=timezone.utc)
    except (TypeError, ValueError):
        return None


def snowy(r):
    """A reading row that says snow on the lanes (k >= 0.5) or snow falling (read_cams.snow6_set's test, widened)."""
    s = r.get("s")
    vals = s.values() if isinstance(s, dict) else ([s] if isinstance(s, str) else s or [])
    low = " ".join(str(v) for v in vals).lower()
    return r.get("f") in ("y", True) or (any(w in low for w in SNOW_S) and float(r.get("k") or 0) >= 0.5)


def unsure(r):
    return float(r.get("k") or 0) < SHOW_K


def official_sig(r):
    return "|".join(str(r.get(k)) for k in ("lv", "lb", "op", "ch", "sn"))


def official_hint(r):
    return (r.get("lv") in ("snowice", "closed") or r.get("sn") in ("Yes", "In places") or r.get("ch") in CHAIN_RULES)


def road_hint(level, label):
    return level in ("snowice", "closed") or bool(re.search(r"chain|snow|ice|traction|closed", label or "", re.I))


def slot_due(key, now, last, every, margin=timedelta(minutes=30)):
    """True when this camera has no stored frame in the current `every`-long slot and the slot's rotating minute has come."""
    secs = int(every.total_seconds())
    start = datetime.fromtimestamp(int(now.timestamp()) // secs * secs, timezone.utc)
    if last and last >= start:
        return False
    span = max(60, secs - int(margin.total_seconds()))
    off = int(hashlib.sha256(f"{key}|{start:%Y%m%d%H%M}".encode()).hexdigest(), 16) % span
    return now >= start + timedelta(seconds=off)


def decide(frames, now, sig, state, detail=None):
    """frames: manifest rows saved this run ({"pass", "cam", "sha1"}). sig: {"ok": bool (pulls worked), "official":
    {pass: history row}, "roads": {slug: [level, label]}, "storm": set, "rows": readings rows of the last 3 h,
    "captions": webcam caption rows (same shape), "pending": {(pass, cam)} of a readings batch still pending from this run, "lead": {(pass, cam)}, "sun": f(pass, cam) -> degrees or None}. state: as loaded (or None if it could not be read).
    detail: a dict filled with why each frame was kept, for the log (see why_line()): {(pass, cam): sub-reason}.
    Returns ({(pass, cam): reason or None}, new state)."""
    good_state = state is not None
    state = json.loads(json.dumps(state or {}))
    cams, passes = state.setdefault("cams", {}), state.setdefault("passes", {})
    rows = [dict(r, _cap=False) for r in sig.get("rows") or []] + [dict(r, _cap=True) for r in sig.get("captions") or []]
    read_now, cam_last, snow_pass = set(), {}, {}
    for r in sorted(rows, key=lambda r: r.get("t") or ""):
        t = parse(r.get("t"))
        if not t or r.get("p") is None or r.get("c") is None:
            continue
        k = (r["p"], int(r["c"]) if str(r["c"]).isdigit() else r["c"])
        if abs(t - now) <= READ_MATCH and not r["_cap"]:
            read_now.add(k)  # a readings row points at this raw frame; webcam captions (every run) do not count
        cam_last[k] = r
        if snowy(r) and now - t <= HINT_AFTER:
            snow_pass[r["p"]] = t  # the hint lasts 3 h from the reading's own time
    official, roads, storm = sig.get("official"), sig.get("roads"), sig.get("storm")
    # pass-level hints and official changes, once per pass
    pass_hint, pass_known, pass_src = {}, {}, {}
    for p in {f["pass"] for f in frames}:
        ps = passes.setdefault(p, {})
        if official is not None and p in official and official[p].get("lv") != "unknown":
            row, known = official[p], True
            s, hint = official_sig(row), official_hint(row)
        elif roads is not None and p in roads:
            level, label, answered = (roads[p] + [None, None, False])[:3] if isinstance(roads[p], list) else (roads[p], "", False)
            # no report = no signal; a road page's change is its level only: its label names sensor counts and places
            # that move every run (live 12-29: Ohio sensors, MnDOT segments kept ~70 frames an hour as 'change').
            # answered = the agency's list loaded but it publishes no road-conditions report (Arizona: 'unknown' with
            # nothing on ADOT's list), so 'unknown' is its answer, not a missing signal; NWS storms and readings still hint
            known, s, hint = level != "unknown" or answered is True, f"{level}", road_hint(level, label)
        elif p in (sig.get("stale") or ()):
            # UDOT's rows loaded but are past UDOT_MAX_AGE: UDOT restamps only on weekdays 7 am-6 pm, so every evening
            # the Utah passes say 'No current report' (live 12-29 01:51Z: 18 frames a run as 'nosignal'). That counts as
            # an answer at night only; in daylight (weekends, holidays) the frame is still kept as nosignal. No new
            # signature, so going stale and UDOT's next stamp open no 'change' window by themselves.
            known, s, hint = "night", None, False
        else:
            known, s, hint = False, None, False
        if known and s is not None and s != ps.get("sig"):
            if ps.get("sig") is not None and not str(ps["sig"]).startswith(f"{s}|"):  # level|label (before 12-29) = same level
                ps["chg"], ps["was"] = iso(now), ps["sig"]
            ps["sig"] = s
        src = "official" if hint else "storm" if (storm is not None and p in storm) else "reading" if p in snow_pass else "earlier"
        hint = hint or (storm is not None and p in storm)
        hint_t = now if hint else snow_pass.get(p)
        if hint_t and (parse(ps.get("hint")) is None or hint_t > parse(ps["hint"])):
            ps["hint"] = iso(hint_t)
        pass_hint[p] = hint or (parse(ps.get("hint")) is not None and now - parse(ps["hint"]) <= HINT_AFTER)
        pass_known[p] = known
        pass_src[p] = src
    out = {}
    for f in frames:
        p, c = f["pass"], f["cam"]
        key, kk = f"{p}/{c}", (p, c)
        cs, ps = cams.setdefault(key, {}), passes.get(p, {})
        last = parse(cs.get("t"))
        r = cam_last.get(kk)  # this camera's latest reading or caption of the last 3 h: not confident = a hint
        cam_hint = bool(r) and unsure(r) and now - parse(r.get("t")) <= HINT_AFTER
        hinted = pass_hint.get(p) or cam_hint
        try:
            sun = sig["sun"](p, c)
        except Exception:  # noqa: BLE001
            sun = None
        dup = bool(f.get("sha1")) and f.get("sha1") == cs.get("h")
        known = pass_known.get(p) is True or (pass_known.get(p) == "night" and sun is not None and sun < NIGHT_SUN)
        if not sig.get("ok") or not good_state or not known or sun is None or storm is None:
            why = "nosignal"
            sub = ("pulls" if not sig.get("ok") else "state" if not good_state else "storm" if storm is None
                   else "no sun" if sun is None else "stale (day)" if pass_known.get(p) == "night" else "no level")
        elif kk in read_now or kk in (sig.get("pending") or set()):
            why = "read"  # incl. a batch still pending: its rows (and the Opus second look) come later, for this frame
        elif kk in (sig.get("lead") or set()) and (not last or now - last >= STRIP_GAP):
            why = "strip"  # before the repeat skip: the strip and the daylight view look only at recent runs
        elif dup:
            why = None
        elif parse(ps.get("chg")) and now - parse(ps["chg"]) <= CHANGE_AFTER:
            why = "change"
        elif sun >= NIGHT_SUN and hinted:
            why = "snow"
        elif slot_due(key, now, last, NIGHT_HINT_EVERY if (sun < NIGHT_SUN and hinted) else EVERY):
            why = "sample"
        else:
            why = None
        if detail is not None and why in ("nosignal", "change", "snow"):
            detail[kk] = (sub if why == "nosignal" else f"{ps.get('was')} -> {ps.get('sig')}" if why == "change"
                          else pass_src.get(p) if pass_hint.get(p) else "camera unsure")
        out[kk] = why
        if why:
            cs["t"], cs["h"] = iso(now), f.get("sha1")
    # forget cameras not stored for 3 days (renamed or removed)
    for k in [k for k, v in cams.items() if not parse(v.get("t")) or now - parse(v["t"]) > timedelta(days=3)]:
        if k not in {f"{f['pass']}/{f['cam']}" for f in frames}:
            del cams[k]
    state["at"] = iso(now)
    return out, state


def why_line(keep, detail, width=70):
    """One log line naming the pages behind 'change' and 'nosignal' and what kept the 'snow' frames, so a day of
    shadow logs shows where storage goes (Q44: check before mode "on"). Official words are public; no readings."""
    from collections import Counter
    parts = []
    for why in ("change", "nosignal"):
        c = Counter((p, detail.get((p, cam), "?")) for (p, cam), v in keep.items() if v == why)
        if c:
            parts.append(f"{why}: " + "; ".join(f"{p} {n}" + (f" ({d[:width]})" if d else "")
                                               for (p, d), n in sorted(c.items(), key=lambda x: (-x[1], x[0]))))
    c = Counter(detail.get(k, "?") for k, v in keep.items() if v == "snow")
    if c:
        parts.append("snow by hint: " + ", ".join(f"{d} {n}" for d, n in sorted(c.items(), key=lambda x: (-x[1], x[0]))))
    return " | ".join(parts)


def load_signals(manifest, now):
    """The signals decide() needs, from what this run already has on disk. Never raises: a failed part is left out
    (None), which decide() treats as missing (the frames are kept)."""
    import sys
    sys.path.insert(0, os.path.join(ROOT, "scripts"))
    sig = {"ok": True}
    read_dir, hist_dir = os.path.join(ROOT, "readings"), os.path.join(ROOT, "history")
    if not os.path.exists(os.path.join(read_dir, ".pulled")) or not os.path.exists(os.path.join(hist_dir, ".pulled")):
        sig["ok"] = False
    try:
        import read_cams
        sig["rows"] = read_cams.load(now, hours=HINT_AFTER.total_seconds() / 3600 + 0.1)
        sig["storm"] = set(read_cams.storms_now(now))
        sig["pending"] = {(c.get("p"), c.get("c")) for e in read_cams.load_pending() if isinstance(e, dict)
                          and (t := parse(e.get("t"))) and abs(t - now) <= READ_MATCH for c in e.get("cams") or []}
        sig["captions"] = read_cams.load(now, hours=HINT_AFTER.total_seconds() / 3600 + 0.1, fname=read_cams.webcam_file)
    except Exception as ex:  # noqa: BLE001
        print("sample: readings signals failed:", type(ex).__name__, str(ex)[:120])
        sig["ok"], sig["storm"] = False, None
    try:
        import history
        last = {}
        for r in history.load(now, hours=1):
            last[r.get("p")] = r
        sig["official"] = last
    except Exception as ex:  # noqa: BLE001
        print("sample: status signals failed:", type(ex).__name__, str(ex)[:120])
        sig["ok"], sig["official"] = False, None
    try:
        d = json.load(open(SIGNALS))
        t = parse(d.get("t"))
        fresh = t and abs(t - now) <= READ_MATCH
        sig["roads"] = (d.get("roads") or {}) if fresh else {}  # another run's copy: unknown
        sig["stale"] = set(d.get("stale") or []) if fresh else set()
    except (OSError, ValueError, AttributeError, TypeError):
        sig["roads"], sig["stale"] = {}, set()
    passes, coords = {}, {}
    for fn in ("passes.json", "corridors.json"):
        try:
            for p in json.load(open(os.path.join(ROOT, "config", fn)))["ready"]:
                passes[p["slug"]] = p
        except (OSError, ValueError, KeyError):
            pass
    lead = set()
    for p in passes.values():
        if p.get("webcam") and p.get("cams"):
            lead.add((p["slug"], p["webcam"].get("lead", 0)))
        for i, c in enumerate(p.get("cams") or []):
            lat, lon = c.get("lat", p.get("lat")), c.get("lon", p.get("lon"))
            if lat is not None and lon is not None:
                coords[(p["slug"], i)] = (lat, lon)
    sig["lead"] = lead
    import bakeoff
    memo = {}

    def sun(p, c):
        ll = coords.get((p, c))
        if ll is None:
            return None
        if ll not in memo:
            memo[ll] = bakeoff.sun_elevation(ll[0], ll[1], now)
        return memo[ll]
    sig["sun"] = sun
    return sig


def apply(api, repo, raw, tmpdir, how):
    """hf_push.py's hook. raw: [(path_in_repo, local)]. Returns (raw to commit, extra files [(path_in_repo, local)])."""
    from collections import Counter
    runs = {}
    for r, l in raw:
        m = re.match(r"raw/(\d{4}-\d{2}-\d{2})/(\d{4})/manifest\.json$", r)
        if m:
            runs[f"raw/{m.group(1)}/{m.group(2)}"] = l
    if len(runs) != 1:
        print(f"sample: {len(runs)} run folders in out/; nothing sampled")
        return raw, []
    folder, mpath = next(iter(runs.items()))
    manifest = json.load(open(mpath))
    now = parse(manifest.get("fetched_at"))
    state = None
    try:
        from huggingface_hub import hf_hub_download
        state = json.load(open(hf_hub_download(repo, STATE_PATH, repo_type="dataset", token=api.token,
                                               local_dir=os.path.join(tmpdir, "dl"))))
    except Exception as ex:  # noqa: BLE001
        if "404" in str(ex) or type(ex).__name__ == "EntryNotFoundError":
            state = {}  # first run: no state yet
        else:
            print("sample: state not read, keeping every frame:", type(ex).__name__, str(ex)[:120])
    sig = load_signals(manifest, now)
    frames = [c for c in manifest.get("cams", []) if c.get("saved")]
    detail = {}
    keep, new_state = decide(frames, now, sig, state, detail)
    sizes = {f"{folder}/{c['pass']}/{c['cam']}.jpg": c.get("bytes") or 0 for c in frames}
    why = Counter(v or "dropped" for v in keep.values())
    kb = sum(sizes[f"{folder}/{p}/{c}.jpg"] for (p, c), v in keep.items() if v)
    print(f"sample ({how}): keep {sum(1 for v in keep.values() if v)}/{len(keep)} frames, "
          f"{kb / 1e6:.1f} of {sum(sizes.values()) / 1e6:.1f} MB; " + ", ".join(f"{k} {n}" for k, n in sorted(why.items())))
    try:
        line = why_line(keep, detail)
        if line:
            print(f"sample why: {line}")
    except Exception as ex:  # noqa: BLE001 (a log line never stops the push)
        print("sample why failed:", type(ex).__name__)
    day = now.strftime("%Y-%m-%d")
    log = new_state.setdefault("log", {})
    d = log.setdefault(day, {"runs": 0, "frames": 0, "kept": 0, "mb": 0.0, "kept_mb": 0.0, "why": {}})
    d["runs"] += 1
    d["mode"] = how if d.get("mode", how) == how else "mixed"
    d["frames"] += len(keep)
    d["kept"] += sum(1 for v in keep.values() if v)
    d["mb"] = round(d["mb"] + sum(sizes.values()) / 1e6, 1)
    d["kept_mb"] = round(d["kept_mb"] + kb / 1e6, 1)
    for k, n in why.items():
        d["why"][k] = d["why"].get(k, 0) + n
    for k in sorted(log)[:-14]:
        del log[k]
    spath = os.path.join(tmpdir, "state.json")
    json.dump(new_state, open(spath, "w"), separators=(",", ":"))
    extra = [(STATE_PATH, spath)] if state is not None else []  # never overwrite a state we could not read
    if how != "on":
        return raw, extra
    drop = {f"{folder}/{p}/{c}.jpg" for (p, c), v in keep.items() if not v}
    for c in manifest.get("cams", []):
        if (c["pass"], c["cam"]) in keep and not keep[(c["pass"], c["cam"])]:
            c["saved"], c["stored"] = False, False  # "stored" False = sampled out (not offline); archive readers (strip, daylight, stale copies) look for saved
    mcopy = os.path.join(tmpdir, "manifest.json")
    json.dump(manifest, open(mcopy, "w"), indent=1)
    out = [(r, mcopy if r == f"{folder}/manifest.json" else l) for r, l in raw if r not in drop]
    return out, extra
