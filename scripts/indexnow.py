#!/usr/bin/env python3
"""Q51 (OWNER D69): tell IndexNow (Bing, Yandex and others; Google does not take part) about new and really changed pages.

  build_site.py     writes _site/<key>.txt (write_key) so every deploy serves the key file
  indexnow.py send  in collect.yml AFTER a successful deploy, never from the build; always exits 0 (a failure never fails a run)

What is sent (rules from docs at indexnow.org/documentation, read 2027-01-02: POST JSON host/key/keyLocation/urlList to
api.indexnow.org/indexnow; 200 = received, 202 = received, key check pending; 400 bad format; 403 key not valid; 422 wrong
host; 429 too many requests):
  - a sitemap URL we never sent (a new page; the first run sends every sitemap URL once);
  - a sitemap URL whose <lastmod> (scripts/lastmod.py: real changes only, never the 15-minute pictures) is newer than the
    lastmod we last sent, at most once per URL per 6 hours;
  - at most 200 URLs in any 24 hours, new pages first, then the changes waiting longest.
  Never: a page not in the sitemap (hidden pages, reports while hidden), a page carrying noindex, another host.
Only URLs the live site already serves go out: the key file answers 200 with the key, the live sitemap (fetched past the CDN
cache) has the same lastmod as this build, and the page answers 200. Anything not live yet waits for the next run.
After 403 or 429 nothing is sent for 24 hours (the log line says so; the operator notes it in ops/NEXT.md); after 400 or
422 for 6 hours; after a network error or a 5xx for 1 hour. No retry inside a run.

Memory: indexnow/state.json {"sent": {url: {"t": sent at, "m": lastmod sent}}, "log": [[time, n]], "stop": {"until", "why"}}
carried in its own Actions cache (collect.yml), saved after the ping. Losing it = every page counts as new once (<= 200).
"""
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CFG_PATH = os.path.join(ROOT, "config", "indexnow.json")
STATE_PATH = os.path.join(ROOT, "indexnow", "state.json")
SITE = os.path.join(ROOT, "_site")
HOST = "conditionsnow.com"
BASE = f"https://{HOST}"
UA = "ConditionsNow-IndexNow/1 (+https://conditionsnow.com/sources/)"


def cfg():
    with open(CFG_PATH) as f:
        c = json.load(f)
    if not re.fullmatch(r"[A-Za-z0-9-]{8,128}", c["key"]):
        raise ValueError("IndexNow key must be 8-128 of a-z A-Z 0-9 -")
    return c


def write_key(site):
    """The key file at the site root (option 1 of the docs). Returns its name."""
    key = cfg()["key"]
    with open(os.path.join(site, f"{key}.txt"), "w", encoding="utf-8") as f:
        f.write(key)
    return f"{key}.txt"


def t(s):
    d = datetime.fromisoformat(s)
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def parse_sitemap(xml):
    """{url: lastmod or None}, in sitemap order."""
    out = {}
    for block in re.findall(r"<url>(.*?)</url>", xml, re.S):
        loc = re.search(r"<loc>\s*(.*?)\s*</loc>", block, re.S)
        lm = re.search(r"<lastmod>\s*(.*?)\s*</lastmod>", block, re.S)
        if loc:
            out[loc.group(1)] = lm.group(1) if lm else None
    return out


def noindex(url, site=SITE):
    path = url[len(BASE):].lstrip("/")
    f = os.path.join(site, path, "index.html") if not path or path.endswith("/") else os.path.join(site, path)
    try:
        with open(f, encoding="utf-8") as fh:
            return bool(re.search(r'<meta name="robots" content="[^"]*noindex', fh.read(20000)))
    except OSError:
        return False


def stopped(state, now):
    s = state.get("stop") or {}
    return bool(s.get("until")) and now < t(s["until"])


def pick(built, state, now, c, site=SITE):
    """-> (urls to send now, {"new": n, "changed": n, "waiting": n held by the 6 h rule, "over": n held by the day cap})"""
    info = {"new": 0, "changed": 0, "waiting": 0, "over": 0}
    if stopped(state, now):
        return [], info
    sent = state.get("sent", {})
    used = sum(n for when, n in state.get("log", []) if now - t(when) < timedelta(hours=24))
    budget = max(0, c.get("per_day", 200) - used)
    new, changed = [], []
    for u, lm in built.items():
        if not u.startswith(BASE + "/") or noindex(u, site):
            continue
        x = sent.get(u)
        if x is None:
            new.append(u)
        elif lm and t(lm) > t(x.get("m") or x["t"]):
            if now - t(x["t"]) >= timedelta(hours=c.get("per_url_hours", 6)):
                changed.append(u)
            else:
                info["waiting"] += 1
    changed.sort(key=lambda u: t(sent[u]["t"]))
    want = new + changed
    out = want[:budget]
    info.update(new=sum(1 for u in out if u not in sent), changed=sum(1 for u in out if u in sent),
                over=len(want) - len(out))
    return out, info


def live_only(urls, built, live_map, status_of, seconds=60, clock=time.monotonic):
    """Keep the URLs the live site already serves as this build made them. The page checks stop after `seconds` (the
    rest wait for the next run), so this step can never push the collect job near its time limit."""
    keep, end = [], clock() + seconds
    for u in urls:
        if u not in live_map or live_map[u] != built[u]:
            continue
        if clock() > end:
            break
        if status_of(u) == 200:
            keep.append(u)
    return keep


def record(state, urls, built, now, code, why=""):
    """The state after one POST answered `code` (None = no answer)."""
    st = {"sent": dict(state.get("sent", {})), "stop": None,
          "log": [x for x in state.get("log", []) if now - t(x[0]) < timedelta(hours=24)]}
    stamp = now.replace(microsecond=0).isoformat()
    if code in (200, 202):
        for u in urls:
            st["sent"][u] = {"t": stamp, "m": built.get(u)}
        st["log"].append([stamp, len(urls)])
    else:
        hours = 24 if code in (403, 429) else 6 if code in (400, 422) else 1
        st["stop"] = {"until": (now + timedelta(hours=hours)).replace(microsecond=0).isoformat(),
                      "why": f"HTTP {code}" if code else (why or "no answer")}
    # a page gone from the sitemap keeps its record 7 days: one missed build must not make it 'new' and skip the 6 h rule
    st["sent"] = {u: x for u, x in st["sent"].items() if u in built or now - t(x["t"]) < timedelta(days=7)}
    return st


def load_state(path=STATE_PATH):
    try:
        with open(path) as f:
            s = json.load(f)
        return s if isinstance(s.get("sent"), dict) else {}
    except Exception:  # noqa: BLE001 (first run or lost cache)
        return {}


def save_state(st, path=STATE_PATH):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + ".tmp", "w") as f:
        json.dump(st, f)
    os.replace(path + ".tmp", path)


def http(url, method="GET", body=None, timeout=20):
    """-> (status or None, text)"""
    req = urllib.request.Request(url, data=body, method=method, headers={"User-Agent": UA, **(
        {"Content-Type": "application/json; charset=utf-8"} if body is not None else {})})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read(5_000_000).decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, ""
    except Exception as ex:  # noqa: BLE001
        return None, f"{type(ex).__name__}: {str(ex)[:100]}"


def send(now=None, site=SITE, path=STATE_PATH, net=http):
    now = now or datetime.now(timezone.utc)
    c = cfg()
    state = load_state(path)
    with open(os.path.join(site, "sitemap.xml"), encoding="utf-8") as f:
        built = parse_sitemap(f.read())
    if stopped(state, now):
        s = state["stop"]
        return f"indexnow: paused until {s['until']} after {s['why']}; nothing sent"
    urls, info = pick(built, state, now, c, site)
    if not urls:
        return (f"indexnow: nothing to send ({len(built)} sitemap URLs; {info['waiting']} changed within 6 h of their last "
                f"ping, {info['over']} over the 24 h cap)")
    cb = int(now.timestamp())
    code, text = net(f"{BASE}/{c['key']}.txt?cb={cb}")
    if code != 200 or text.strip() != c["key"]:
        return f"indexnow: key file not live yet (HTTP {code}); nothing sent"
    code, text = net(f"{BASE}/sitemap.xml?cb={cb}")
    if code != 200:
        return f"indexnow: live sitemap HTTP {code}; nothing sent"
    ready = live_only(urls, built, parse_sitemap(text), lambda u: net(u, "HEAD", None, 8)[0])
    if not ready:
        return f"indexnow: {len(urls)} to send but none live as built yet; next run"
    body = json.dumps({"host": HOST, "key": c["key"], "keyLocation": f"{BASE}/{c['key']}.txt",
                       "urlList": ready}).encode()
    code, text = net(c["endpoint"], "POST", body, 30)
    save_state(record(state, ready, built, now, code, text if code is None else ""), path)
    n_new = sum(1 for u in ready if u not in state.get("sent", {}))
    line = (f"indexnow: POST {len(ready)} URLs ({n_new} new, {len(ready) - n_new} changed; "
            f"{len(urls) - len(ready)} not live yet, {info['waiting']} within 6 h, {info['over']} over the cap) -> "
            f"{'HTTP ' + str(code) if code else 'no answer ' + text}")
    if code in (403, 429):
        line += " STOP: nothing more for 24 h (Q51: note it in ops/NEXT.md)"
        print(f"::warning title=IndexNow stopped::HTTP {code}: no pings for 24 h (Q51)")
    return line


def main():
    if sys.argv[1:] != ["send"]:
        print(__doc__)
        return 2
    try:
        print(send())
    except Exception as ex:  # noqa: BLE001 (never fails the run)
        print(f"indexnow: failed: {type(ex).__name__}: {str(ex)[:150]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
