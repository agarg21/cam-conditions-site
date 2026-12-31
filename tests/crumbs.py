#!/usr/bin/env python3
"""Breadcrumb root and header link (Q46 P3, 2026-12-31): the home board lists road pages and state hubs too, so
'All passes' misnamed it on road-only pages (live: 'All passes > Ohio > Cameras', 'All passes > Iowa > I-80', and
the same name in each page's BreadcrumbList, which Google can show in results). Every breadcrumb starts 'Home' and the
header link says 'Passes and roads'. Pass a built _site folder as the first argument to check every built page too.
Run it after touching crumbs_html(), crumbs_ld(), head() or any page's trail (no network)."""
import glob
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
import build_site as b  # noqa: E402

bad = 0


def check(ok, what):
    global bad
    if not ok:
        bad += 1
        print(f"WRONG {what}")


h = b.head("T", "D", "/roads/i-70-ohio/")
check('<nav><a href="/#passes">Passes and roads</a></nav>' in h, "header link says 'Passes and roads'")
check("All passes" not in h, "header has no 'All passes'")
c = b.crumbs_html([(b.HOME_CRUMB, "/"), ("Ohio", "/states/ohio/"), ("I-70", None)])
check(c.startswith('<nav class="crumbs" aria-label="Breadcrumb"><a href="/">Home</a>'), "visible crumbs start Home")
ld = b.crumbs_ld([(b.HOME_CRUMB, f"{b.BASE}/"), ("Ohio", f"{b.BASE}/states/ohio/")])
check(ld["itemListElement"][0]["name"] == "Home", "BreadcrumbList starts Home")

# No page's trail is typed by hand with the old root (source of both scripts that write pages).
for f in ("build_site.py", "reports_page.py"):
    src = open(os.path.join(HERE, "..", "scripts", f)).read()
    check(not re.search(r'\("All passes"', src), f"{f} has no ('All passes', ...) trail")
    check(">All passes<" not in src, f"{f} has no 'All passes' link text")

# Optional: every built page.
if len(sys.argv) > 1:
    pages = glob.glob(os.path.join(sys.argv[1], "**", "*.html"), recursive=True)
    check(len(pages) > 50, f"built site has pages ({len(pages)})")
    crumbed = 0
    for p in pages:
        t = open(p, encoding="utf-8").read()
        rel = os.path.relpath(p, sys.argv[1])
        hdr = re.search(r'<header class="site-header">(.*?)</header>', t, re.S)
        check(not hdr or ">All passes<" not in hdr.group(1), f"{rel} header still says 'All passes'")
        m = re.search(r'<nav class="crumbs" aria-label="Breadcrumb">(.*?)</nav>', t)
        if m:
            crumbed += 1
            check(m.group(1).startswith('<a href="/">Home</a>'), f"{rel} crumbs start Home")
        for blob in re.findall(r'<script type="application/ld\+json">(.*?)</script>', t, re.S):
            try:
                data = json.loads(blob)
            except ValueError:
                continue
            stack = [data]
            while stack:
                d = stack.pop()
                if isinstance(d, dict):
                    if d.get("@type") == "BreadcrumbList":
                        check(d["itemListElement"][0]["name"] == "Home", f"{rel} BreadcrumbList starts Home")
                    stack.extend(d.values())
                elif isinstance(d, list):
                    stack.extend(d)
    check(crumbed > 50, f"pages with crumbs ({crumbed})")
    print(f"{len(pages)} built pages read, {crumbed} with crumbs")

print("crumbs: all right" if not bad else f"crumbs: {bad} wrong")
sys.exit(1 if bad else 0)
