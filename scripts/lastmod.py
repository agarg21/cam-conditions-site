#!/usr/bin/env python3
"""When each page last really changed, for <lastmod> in sitemap.xml.

Until 2026-12-20 every page carried the build date, so the sitemap said "all 93 pages changed today" every day. Google uses
lastmod only where it proves accurate, and by then it had fetched 1 of our pages again since 2026-12-01 (URL Inspection, ops/gsc-snapshots/).

A page has changed when
  - its frame did: title, description, h1, or the pages of ours it links to (a new section, a new page);
  - the official status shown on it did: level, words, chains, snow (one tuple per pass or road page);
  - a page it lists did (home, state hubs and camera pages: `members`).
New camera pictures, clock times and NWS's texts change at every check and are left out: they are no reason to say "changed".

Memory: keep/lastmod.json {path: {"f": frame hash, "s": status hash or null, "t": time}}, carried in the Actions cache.
No memory of a page (first run, lost cache) = now. A status we could not load is no change (`status` None keeps the last one).
"""
import hashlib
import json
import os
import re
from datetime import datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PATH = os.path.join(ROOT, "keep", "lastmod.json")


def sha(x):
    return hashlib.sha1(json.dumps(x, ensure_ascii=False).encode()).hexdigest()[:12]


def frame(page):
    """What stays the same between two checks of an unchanged page. Numbers do not count ("57 live WSDOT cameras" is 56 when
    one fails); the order of links does not either (boards and camera pages sort by the worst report)."""
    def one(rx):
        m = re.search(rx, page, re.S)
        return re.sub(r"\d[\d,]*", "#", re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", m.group(1)))).strip() if m else ""
    return sha([one(r"<title>(.*?)</title>"), one(r'<meta name="description" content="([^"]*)"'), one(r"<h1[^>]*>(.*?)</h1>"),
                sorted(set(re.findall(r'href="(/(?:passes|roads|states|sources|views|blooms|flower-farms)/[^"#?]*)', page)))])


def load(path=PATH):
    try:
        with open(path) as f:
            d = json.load(f)
        return {u: x for u, x in d.items() if datetime.fromisoformat(x["t"]).tzinfo and "f" in x}
    except Exception:  # noqa: BLE001 (no cache yet, or a broken one)
        return {}


def update(pages, status, members, now, path=PATH):
    """pages {url path: html}, status {url path: list of words, or None when the report did not load}, members {url path:
    [url paths it lists]} -> {url path: ISO time of its last real change}. Writes the memory."""
    old, new = load(path), {}
    stamp = now.replace(microsecond=0).isoformat()
    for u, page in pages.items():
        x, f = old.get(u), frame(page)
        st = status.get(u)
        s = sha(st) if st is not None else (x or {}).get("s")
        same = x and x["f"] == f and (x.get("s") == s or x.get("s") is None) and datetime.fromisoformat(x["t"]) <= now
        new[u] = {"f": f, "s": s, "t": x["t"] if same else stamp}
    out = {u: max([x["t"]] + [new[m]["t"] for m in members.get(u, ()) if m in new], key=datetime.fromisoformat)
           for u, x in new.items()}
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(new, f)
    os.replace(tmp, path)
    return out
