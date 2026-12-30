"""Old image addresses of the same camera (config/passes.json camera "was": [old urls]).

UDOT renumbered its camera views between 2026-12-25 and 12-30; our Utah cameras moved to the new numbers on 2026-12-30
after each old and new address returned the same image bytes (checked one after the other). Photos saved before the move
carry the old address in their run's manifest. Code that only reuses an old photo when its address matches the camera's
current one (so a config edit that points an index at another camera never shows the old camera's photos) asks same() so
those photos still count for the same camera. Only addresses listed under "was" count; nothing is guessed.
The longest reuse window is keep/seen.json (2 days): a "was" entry can be removed after that (Utah: from 2027-01-02)."""
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_WAS = None


def load(passes=None):
    """{current image url: {old urls}} from passes (a list of pass dicts) or config/passes.json."""
    if passes is None:
        try:
            with open(os.path.join(ROOT, "config", "passes.json")) as f:
                d = json.load(f)
        except (OSError, ValueError):
            return {}
        passes = (d.get("ready") or []) + (d.get("pending") or []) if isinstance(d, dict) else d
    out = {}
    for p in passes if isinstance(passes, list) else []:
        for c in (p.get("cams") or []) if isinstance(p, dict) else []:
            if isinstance(c, dict) and c.get("image") and c.get("was"):
                out.setdefault(c["image"], set()).update(u for u in c["was"] if isinstance(u, str) and u)
    return out


def _was():
    global _WAS
    if _WAS is None:
        _WAS = load()
    return _WAS


def olds(now, was=None):
    """The old addresses listed for the camera now at `now` (sorted; empty when none)."""
    return sorted((_was() if was is None else was).get(now, ()))


def same(old, now, was=None):
    """True when an old manifest's address `old` is the camera now at `now`: equal, or listed under that camera's "was"."""
    if not old or not now:
        return False
    if old == now:
        return True
    return old in (_was() if was is None else was).get(now, ())
