#!/usr/bin/env python3
"""Which camera frames scripts/sample.py stores (Q44, OWNER D61; no network). Made-up runs every 15 min over a day:
snowy frames in daylight are never dropped, bare ones are sampled, and a missing signal keeps everything. Run after
touching decide(), slot_due() or the hint rules."""
import os
import sys
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import sample as s  # noqa: E402

T0 = datetime(2026, 12, 28, 0, 0, tzinfo=timezone.utc)
BAD = []


def check(name, ok):
    print(("ok   " if ok else "FAIL ") + name)
    if not ok:
        BAD.append(name)


def bare_row(p="calm"):
    return {"lv": "clear", "lb": "Dry", "op": "Yes", "ch": "None reported", "sn": "None reported", "p": p}


def sig(now, official=None, rows=(), storm=(), day=True, lead=(), ok=True, captions=()):
    return {"ok": ok, "official": official if official is not None else {"calm": bare_row(), "snowy": bare_row("snowy")},
            "roads": {"road-x": ["clear", "Dry"]}, "storm": set(storm), "rows": list(rows), "captions": list(captions),
            "lead": set(lead), "sun": (lambda p, c: 20.0 if day else -30.0)}


def frames(n, sha=lambda p, c, i: f"{p}{c}{i}", passes=("calm",)):
    return lambda i: [{"pass": p, "cam": c, "sha1": sha(p, c, i)} for p in passes for c in range(n)]


def run_day(make_frames, make_sig, runs=96, state=None):
    state, kept, why = state if state is not None else {}, [], {}
    for i in range(runs):
        now = T0 + timedelta(minutes=15 * i)
        keep, state = s.decide(make_frames(i), now, make_sig(now, i), state)
        for k, v in keep.items():
            why[v] = why.get(v, 0) + 1
            if v:
                kept.append((now, k, v))
    return kept, why, state


# 1. calm daylight all day: one frame per camera per 3 h (8 a day), spread over the slot
kept, why, _ = run_day(frames(4), lambda now, i: sig(now))
per_cam = {}
for t, k, v in kept:
    per_cam.setdefault(k, []).append(t)
check("calm day: 8 frames per camera (one per 3 h)", all(len(v) == 8 for v in per_cam.values()) and len(per_cam) == 4)
check("calm day: 96 runs x 4 cams, 32 kept", sum(why.get(x, 0) for x in why if x) == 32 and why.get(None) == 96 * 4 - 32)
mins = {t.minute + 60 * (t.hour % 3) for v in per_cam.values() for t in v}
check("calm day: the sample minute rotates", len(mins) > 3)

# 2. official snow all day: every daylight frame kept
kept, why, _ = run_day(frames(3), lambda now, i: sig(now, official={"calm": dict(bare_row(), lv="snowice", lb="Snow")}))
check("official snow/ice: every daylight frame kept", len(kept) == 96 * 3 and why.get(None, 0) == 0)

# 3. chains required (level caution) is a hint too
kept, _, _ = run_day(frames(2), lambda now, i: sig(now, official={"calm": dict(bare_row(), lv="caution", ch="Required")}), runs=8)
check("official chain rule: every daylight frame kept", len(kept) == 16)

# 4. NWS storm window
kept, _, _ = run_day(frames(2), lambda now, i: sig(now, storm={"calm"}), runs=8)
check("NWS storm window: every daylight frame kept", len(kept) == 16)

# 5. a snow reading at run 10 keeps every frame for 3 h, then sampling resumes
def snow_once(now, i):
    rows = [{"t": (T0 + timedelta(minutes=150)).isoformat(), "p": "calm", "c": 0, "s": "snow", "k": 0.9}] if now >= T0 + timedelta(minutes=150) else []
    return sig(now, rows=[r for r in rows if now - s.parse(r["t"]) <= s.HINT_AFTER + timedelta(minutes=6)])
kept, _, _ = run_day(frames(2), snow_once, runs=40)
window = [x for x in kept if T0 + timedelta(minutes=150) <= x[0] <= T0 + timedelta(minutes=150) + s.HINT_AFTER]
check("snow reading: all frames of both cams for 3 h after it", len(window) == 13 * 2)
later = [x for x in kept if x[0] > T0 + timedelta(minutes=150) + s.HINT_AFTER + timedelta(minutes=15)]
check("snow reading: sampled again after 3 h", len(later) <= 2 * 2)

# 6. falling snow is a hint
kept, _, _ = run_day(frames(1), lambda now, i: sig(now, rows=[{"t": now.isoformat(), "p": "calm", "c": 0, "s": "bare", "f": "y", "k": 0.9}]), runs=6)
check("falling snow: kept", len(kept) == 6)

# 7. the student not sure about one camera (caption k < 0.7): that camera kept, the other sampled
def unsure(now, i):
    return sig(now, captions=[{"t": now.isoformat(), "p": "calm", "c": 1, "s": "can't tell", "k": 0.4}])
kept, _, _ = run_day(frames(2), unsure, runs=12)
check("student not sure: that camera kept every run", sum(1 for x in kept if x[1] == ("calm", 1)) == 12)
check("student not sure: the other camera sampled", sum(1 for x in kept if x[1] == ("calm", 0)) <= 1)

# 8. a frame with a readings row this run is kept even when calm and even when a repeat
def read_every(now, i):
    return sig(now, rows=[{"t": now.isoformat(), "p": "calm", "c": 0, "s": "bare", "k": 0.95}])
kept, why, _ = run_day(frames(1, sha=lambda p, c, i: "same"), read_every, runs=8)
check("read frame: kept even as a repeat", len(kept) == 8 and why.get("read") == 8)

# 9. repeats (same bytes as the last stored frame) are dropped, also when snowy
kept, _, _ = run_day(frames(1, sha=lambda p, c, i: "stuck"), lambda now, i: sig(now, storm={"calm"}), runs=8)
check("stuck camera in a storm: only the first frame stored", len(kept) == 1)

# 10. an official change keeps every frame for 1 h
def change(now, i):
    lv = "clear" if i < 20 else "caution"
    return sig(now, official={"calm": dict(bare_row(), lv=lv, lb="Wet" if i >= 20 else "Dry")})
kept, why, _ = run_day(frames(2), change, runs=40)
chg = [x for x in kept if x[2] == "change"]
check("official change: every frame for 1 h after it", len(chg) == 5 * 2 and min(x[0] for x in chg) == T0 + timedelta(minutes=300))

# 11. summit strip camera: about every 30 min
kept, _, _ = run_day(frames(2), lambda now, i: sig(now, lead={("calm", 0)}))
lead = sorted(x[0] for x in kept if x[1] == ("calm", 0))
gaps = [(b - a) for a, b in zip(lead, lead[1:])]
check("strip camera: a frame at least every 30 min", len(lead) == 48 and max(gaps) <= timedelta(minutes=30))

# 12. night: one per 3 h; one an hour while a hint holds; never every frame
kept, _, _ = run_day(frames(2), lambda now, i: sig(now, day=False))
check("night calm: 8 per camera", len(kept) == 16)
kept, _, _ = run_day(frames(2), lambda now, i: sig(now, day=False, storm={"calm"}))
check("night storm: one an hour per camera", len(kept) == 48)

# 13. missing signals keep every frame: failed pull, no official row for the pass, no sun, unreadable state, no storm file
kept, why, _ = run_day(frames(2), lambda now, i: sig(now, ok=False), runs=8)
check("pull failed: every frame kept", len(kept) == 16 and why == {"nosignal": 16})
kept, _, _ = run_day(frames(2, passes=("unlisted",)), lambda now, i: sig(now), runs=8)
check("no official row for the pass: every frame kept", len(kept) == 16)
x = sig(T0)
x["sun"] = lambda p, c: None
k, _ = s.decide(frames(2)(0), T0, x, {})
check("no sun height: kept", all(v == "nosignal" for v in k.values()))
k, st = s.decide(frames(2)(0), T0, sig(T0), None)
check("state not readable: kept", all(v == "nosignal" for v in k.values()))
x = sig(T0)
x["storm"] = None
k, _ = s.decide(frames(2)(0), T0, x, {})
check("storm file not readable: kept", all(v == "nosignal" for v in k.values()))

# 14. road pages use the build's road status: snowice keeps, clear samples
def road(level):
    def f(now, i):
        x = sig(now)
        x["roads"] = {"road-x": [level, "Snow" if level == "snowice" else "Dry"]}
        return x
    return f
kept, _, _ = run_day(frames(2, passes=("road-x",)), road("snowice"), runs=8)
check("road page snow/ice: every frame kept", len(kept) == 16)
kept, _, _ = run_day(frames(2, passes=("road-x",)), road("clear"), runs=96)
check("road page clear: sampled", len(kept) == 16)

# 15. a stormy day stores far more than a calm one, a calm day far less than everything
calm, _, _ = run_day(frames(4, passes=("calm", "snowy")), lambda now, i: sig(now))
storm, _, _ = run_day(frames(4, passes=("calm", "snowy")), lambda now, i: sig(now, storm={"snowy"}, day=12 <= now.hour < 24))
check(f"calm day stores {len(calm)} of 768 frames (<= 10%)", len(calm) <= 77)
check(f"stormy day stores {len(storm)}, all of the snowy pass's daylight frames", sum(1 for x in storm if x[1][0] == "snowy" and 12 <= x[0].hour) == 48 * 4)

# 16. slot_due: no second frame in a slot, and the rotating minute always falls before the slot's last 30 min
start = T0 + timedelta(hours=3)
check("slot: not due twice", not s.slot_due("a/0", start + timedelta(minutes=170), start + timedelta(minutes=5), s.EVERY))
check("slot: always due by its last 30 min", all(s.slot_due(f"p/{c}", start + timedelta(minutes=150), None, s.EVERY) for c in range(200)))

# 17. a readings batch still pending from this run: its frames are kept (the rows and the Opus look come next run)
x = sig(T0)
x["pending"] = {("calm", 1)}
k, _ = s.decide(frames(2)(0), T0, x, {"cams": {"calm/0": {"t": T0.isoformat()}, "calm/1": {"t": T0.isoformat()}}})
check("pending batch frame kept as read", k[("calm", 1)] == "read" and k[("calm", 0)] is None)

# 18. a stuck summit camera still gives the strip a frame every ~30 min
kept, _, _ = run_day(frames(1, sha=lambda p, c, i: "stuck"), lambda now, i: sig(now, lead={("calm", 0)}), runs=8)
check("stuck strip camera: kept every other run", len(kept) == 4)

# 19. hf_push: any failure in the sampler keeps every frame; shadow commits every frame plus the state
import hf_push  # noqa: E402
RAW = [("raw/2026-12-28/0000/manifest.json", "m"), ("raw/2026-12-28/0000/calm/0.jpg", "j")]
real_mode, real_apply = s.mode, s.apply
s.mode = lambda: "on"
s.apply = lambda *a: (_ for _ in ()).throw(RuntimeError("boom"))
check("sampler error: hf_push keeps every frame", hf_push.sampled(None, RAW) == RAW)
s.mode = lambda: (_ for _ in ()).throw(AttributeError("bad config"))
check("bad config: hf_push keeps every frame", hf_push.sampled(None, RAW) == RAW)
s.mode = lambda: "shadow"
s.apply = lambda api, repo, raw, tmp, how: (raw, [("sample/state.json", "st")])
check("shadow: every frame + state in the raw part", hf_push.sampled(None, RAW) == RAW + [("sample/state.json", "st")])
s.mode = lambda: "off"
check("off: unchanged", hf_push.sampled(None, RAW) == RAW)
s.mode, s.apply = real_mode, real_apply

# 20. a report that did not load ("unknown") is no signal: keep
k, _ = s.decide(frames(1)(0), T0, sig(T0, official={"calm": dict(bare_row(), lv="unknown")}), {"cams": {"calm/0": {"t": T0.isoformat()}}})
check("official unknown: kept", k[("calm", 0)] == "nosignal")
x = sig(T0)
x["roads"] = {"road-x": ["unknown", "Report not loaded"]}
k, _ = s.decide(frames(1, passes=("road-x",))(0), T0, x, {"cams": {"road-x/0": {"t": T0.isoformat()}}})
check("road report not loaded: kept", k[("road-x", 0)] == "nosignal")

# 21. the log line names the pages behind 'change' and 'nosignal' and what kept 'snow' (Q44 check before "on")
st = {}
_, st = s.decide(frames(2)(0), T0, sig(T0), st)
d = {}
x = sig(T0 + timedelta(minutes=15), official={"calm": dict(bare_row(), lv="snowice", lb="Snow"), "snowy": bare_row("snowy")})
x["roads"] = {"road-x": ["unknown", "Report not loaded"]}
fr = frames(2, passes=("calm", "road-x"))(1)
k, st = s.decide(fr, T0 + timedelta(minutes=15), x, st, d)
line = s.why_line(k, d)
check("why line: change names the page and old -> new", k[("calm", 0)] == "change" and "change: calm 2 (clear|Dry|" in line and "-> snowice|Snow|" in line)
check("why line: nosignal names the page and why", "nosignal: road-x 2 (no level)" in line)
d = {}
snow = {"calm": dict(bare_row(), lv="snowice", lb="Snow")}
k, st = s.decide(frames(1)(2), T0 + timedelta(hours=2), sig(T0 + timedelta(hours=2), official=snow), st, d)
check("why line: snow by its hint (official)", k[("calm", 0)] == "snow" and s.why_line(k, d) == "snow by hint: official 1")
d = {}
k, _ = s.decide(frames(1, passes=("snowy",))(2), T0 + timedelta(hours=2), sig(T0 + timedelta(hours=2), storm=("snowy",)), {"cams": {"snowy/0": {"t": T0.isoformat()}}}, d)
check("why line: snow by its hint (NWS storm)", k[("snowy", 0)] == "snow" and s.why_line(k, d) == "snow by hint: storm 1")
k2, _ = s.decide(frames(1)(3), T0 + timedelta(hours=2), sig(T0 + timedelta(hours=2)), st)
check("detail is optional (old callers)", ("calm", 0) in k2)

# 22. a road page's label moving at the same level is no change; its level moving is
st = {}
x = sig(T0)
x["roads"] = {"road-x": ["caution", "Road sensors read wet roads in places (3 of 9)"]}
_, st = s.decide(frames(1, passes=("road-x",))(0), T0, x, st)
x = sig(T0 + timedelta(minutes=15))
x["roads"] = {"road-x": ["caution", "Road sensors read wet roads in places (4 of 9)"]}
k, st = s.decide(frames(1, passes=("road-x",))(1), T0 + timedelta(minutes=15), x, st)
check("road label moved, same level: not 'change'", k[("road-x", 0)] != "change")
x = sig(T0 + timedelta(minutes=30))
x["roads"] = {"road-x": ["clear", "Dry at every road sensor reporting now"]}
k, st = s.decide(frames(1, passes=("road-x",))(2), T0 + timedelta(minutes=30), x, st)
check("road level moved: 'change'", k[("road-x", 0)] == "change")
k, _ = s.decide(frames(1, passes=("road-x",))(3), T0 + timedelta(hours=3), dict(sig(T0 + timedelta(hours=3)), roads={"road-x": ["clear", "Dry"]}),
               {"passes": {"road-x": {"sig": "clear|Dry at every road sensor"}}, "cams": {"road-x/0": {"t": (T0 + timedelta(hours=3)).isoformat()}}})
check("old level|label state, same level: not 'change'", k[("road-x", 0)] != "change")

# 23. Arizona: ADOT publishes no road-conditions report, so 'unknown' with ADOT's list loaded (3rd element True) is its
# answer, not a missing signal: bare frames are sampled, an NWS storm still keeps them; not loaded is still nosignal
x = sig(T0)
x["roads"] = {"road-x": ["unknown", "No road closure or crash on ADOT’s list", True]}
k, st = s.decide(frames(1, passes=("road-x",))(0), T0, x, {"cams": {"road-x/0": {"t": T0.isoformat()}}})
check("AZ answered 'unknown', calm: sampled, not nosignal", k[("road-x", 0)] is None)
x = sig(T0, storm=("road-x",))
x["roads"] = {"road-x": ["unknown", "No road closure or crash on ADOT’s list", True]}
k, _ = s.decide(frames(1, passes=("road-x",))(1), T0, x, {"cams": {"road-x/0": {"t": T0.isoformat()}}})
check("AZ answered 'unknown', NWS storm: snow", k[("road-x", 0)] == "snow")
x = sig(T0)
x["roads"] = {"road-x": ["unknown", "ADOT closure list not loaded"]}
k, _ = s.decide(frames(1, passes=("road-x",))(2), T0, x, {"cams": {"road-x/0": {"t": T0.isoformat()}}})
check("AZ list not loaded (no 3rd element): nosignal", k[("road-x", 0)] == "nosignal")
x = sig(T0 + timedelta(minutes=15))
x["roads"] = {"road-x": ["caution", "1 crash on ADOT’s list", True]}
k, _ = s.decide(frames(1, passes=("road-x",))(3), T0 + timedelta(minutes=15), x, st)
check("AZ unknown -> caution: change", k[("road-x", 0)] == "change")

# 24. Utah: UDOT's rows loaded but past UDOT_MAX_AGE (UDOT restamps weekdays 7 am-6 pm; live 12-29 01:51Z every Utah
# pass 'no level', 18 frames a run). At night that is an answer (sampled; NWS storm still hourly); in daylight still
# nosignal; going stale and coming back with the same level open no 'change' window; not in 'stale' = nosignal
def ut(now, day, stale=True, lv="unknown", storm=()):
    x = sig(now, official={"ut": dict(bare_row("ut"), lv=lv)}, day=day, storm=storm)
    x["stale"] = {"ut"} if stale else set()
    return x
k, st = s.decide(frames(1, passes=("ut",))(0), T0, ut(T0, day=False), {"cams": {"ut/0": {"t": T0.isoformat()}}})
check("UT stale at night, calm: sampled, not nosignal", k[("ut", 0)] is None)
k, _ = s.decide(frames(1, passes=("ut",))(1), T0, ut(T0, day=True), {"cams": {"ut/0": {"t": T0.isoformat()}}})
check("UT stale in daylight: nosignal", k[("ut", 0)] == "nosignal")
k, _ = s.decide(frames(1, passes=("ut",))(2), T0, ut(T0, day=False, stale=False), {"cams": {"ut/0": {"t": T0.isoformat()}}})
check("UT unknown, not stale (feed failed): nosignal", k[("ut", 0)] == "nosignal")
kept, _, _ = run_day(frames(2, passes=("ut",)), lambda now, i: ut(now, day=False, storm={"ut"}), runs=8)
check("UT stale at night, NWS storm: one an hour", len(kept) == 4)
st = {"passes": {"ut": {"sig": s.official_sig(dict(bare_row("ut"), lv="clear"))}}, "cams": {"ut/0": {"t": T0.isoformat()}}}
k, st = s.decide(frames(1, passes=("ut",))(3), T0 + timedelta(minutes=15), ut(T0, day=False), st)
k, st = s.decide(frames(1, passes=("ut",))(4), T0 + timedelta(hours=13), dict(ut(T0, day=True, stale=False, lv="clear")), st)
check("UT stale -> same level next morning: no 'change'", k[("ut", 0)] != "change")
k, _ = s.decide(frames(1, passes=("ut",))(5), T0 + timedelta(hours=13, minutes=15), ut(T0, day=True, stale=False, lv="snowice"), st)
check("UT clear -> snowice: change", k[("ut", 0)] == "change")

# 25. apply() end to end in "on" mode (Q44 before switching on): dropped frames leave the commit list, the manifest copy
# marks them saved/stored False, kept frames, JSON and thumbs stay, the state rides along; shadow drops nothing; a state
# that could not be read keeps every frame and is not overwritten
import json as _json  # noqa: E402
import tempfile  # noqa: E402
import types  # noqa: E402


def apply_case(how, state_mode="ok"):
    d = tempfile.mkdtemp(prefix="sample-test-")
    fold = "raw/2026-12-28/1200"
    cams = [{"pass": "calm", "cam": c, "saved": True, "sha1": f"h{c}", "bytes": 1000} for c in range(3)]
    cams.append({"pass": "calm", "cam": 9, "saved": False})  # offline this run: never in keep
    man = os.path.join(d, "m.json")
    _json.dump({"fetched_at": "2026-12-28T12:00:00Z", "cams": cams}, open(man, "w"))
    raw = [(f"{fold}/manifest.json", man)] + [(f"{fold}/calm/{c}.jpg", f"j{c}") for c in range(3)] + \
          [(f"{fold}/calm/thumbs/0.jpg", "t0"), (f"{fold}/status.json", "st")]
    st_path = os.path.join(d, "state.json")
    t = "2026-12-28T11:45:00+00:00"
    _json.dump({"cams": {"calm/0": {"t": t}, "calm/1": {"t": t}, "calm/2": {"t": "2026-12-28T11:00:00+00:00"}}}, open(st_path, "w"))

    def dl(repo, path, repo_type=None, token=None, local_dir=None):
        if state_mode == "error":
            raise RuntimeError("503 server error")
        return st_path
    sys.modules["huggingface_hub"] = types.SimpleNamespace(hf_hub_download=dl)
    real = s.load_signals
    s.load_signals = lambda manifest, now: sig(now, lead={("calm", 2)})
    try:
        return s.apply(types.SimpleNamespace(token="x"), "r", raw, d, how), raw, fold
    finally:
        s.load_signals = real
        del sys.modules["huggingface_hub"]


(out, extra), raw, fold = apply_case("on")
paths = [r for r, _ in out]
check("on: calm frames 0/1 (sampled 15 min ago) not committed", f"{fold}/calm/0.jpg" not in paths and f"{fold}/calm/1.jpg" not in paths)
check("on: strip camera 2 (last stored 1 h ago) committed", f"{fold}/calm/2.jpg" in paths)
check("on: thumbs and status JSON always committed", f"{fold}/calm/thumbs/0.jpg" in paths and f"{fold}/status.json" in paths)
mrow = [l for r, l in out if r == f"{fold}/manifest.json"]
mm = _json.load(open(mrow[0])) if mrow else {"cams": []}
by = {c["cam"]: c for c in mm["cams"]}
check("on: manifest copy marks dropped frames saved/stored False",
      len(mrow) == 1 and by[0]["saved"] is False and by[0]["stored"] is False and by[1]["stored"] is False)
check("on: kept and offline rows untouched", by[2]["saved"] is True and "stored" not in by[2] and by[9]["saved"] is False and "stored" not in by[9])
check("on: state file rides along", [r for r, _ in extra] == [s.STATE_PATH])
check("on: the run's own manifest (live pages) unchanged", all(c.get("saved") is not False or c["cam"] == 9 for c in _json.load(open(raw[0][1]))["cams"]))
(out, extra), raw, _ = apply_case("shadow")
check("shadow: every file committed, manifest unchanged", out == raw and len(extra) == 1)
(out, extra), raw, _ = apply_case("on", state_mode="error")
check("on, state unreadable: every frame committed, state not overwritten", [r for r, _ in out] == [r for r, _ in raw] and extra == [])

print(f"{len(BAD)} failed" if BAD else "all right")
sys.exit(1 if BAD else 0)
