#!/usr/bin/env python3
"""Questions under a full state camera list (Q48 plan item 5, docs/plan/full-camera-pages.md; build_site.allcams_faq_html()):
six short questions in our own words on the California, Ohio, Washington and Utah camera pages; facts only from the agency's
own list (its size and time, how often we ask) or from what the page itself does; links only to the agency's own map and
reports; chain controls only in California; nothing without a full list. Run it after touching allcams_faq_html()."""
import os
import re
import sys
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import build_site as b  # noqa: E402

bad = 0


def check(got, want, what):
    global bad
    if got != want:
        bad += 1
        print(f"WRONG {what}: got {got!r}, want {want!r}")


import json  # noqa: E402

with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "config", "camera-pages.json")) as f:
    CFG = json.load(f)

T = "2026-12-30T08:00:00+00:00"
COPIES = {"caltrans": {"d": {"3": {"t": T, "cams": []}, "7": {"t": "2026-12-30T07:00:00+00:00", "cams": []}}},
          "ohgo": {"t": T, "cams": []}, "wsdot": {"t": T, "cams": []}, "udot": {"t": T, "cams": []}}
TZ = {"CA": "America/Los_Angeles", "OH": "America/New_York", "WA": "America/Los_Angeles", "UT": "America/Denver"}

for st, sc in CFG.items():
    if st.startswith("_") or sc.get("all") not in b.ALLCAMS_SPEC:
        continue
    kind, ag = sc["all"], b.ALLCAMS_SPEC[sc["all"]]["agency"]
    tz = ZoneInfo(TZ[st])
    h = b.allcams_faq_html(kind, st, sc, 1234, 57, COPIES[kind], tz)
    check(h.count("<h3>"), 6, f"{st} six questions")
    check(f"Questions about {ag} cameras" in h, True, f"{st} heading names the agency")
    check(({"caltrans": "1,234 in-service cameras", "wsdot": "minus other owners’ webcams: 1,234 cameras"}.get(kind, "1,234 cameras")) in h, True,
          f"{st} list size from the list (WSDOT: its own cameras, other owners' webcams left out)")
    check("57 cameras on our own pages" in h, True, f"{st} our cameras count")
    check("every 6 hours" in h, True, f"{st} how often we ask, from the module")
    check(("chain" in h), kind in ("caltrans", "wsdot"), f"{st} chains only where our pages show chain rules (CA, WA)")
    links = [x for x in re.findall(r'href="([^"]+)"', h) if x != "#roads"]
    check('href="#roads"' in h, True, f"{st} names our board section")
    check(sorted(set(links)), sorted({sc["all_url"], b.DOT_NAMES[st][1]}), f"{st} links only to the agency's map and reports")
    # the list time is the oldest district (Caltrans) or the list's own time, in the page's zone
    want = datetime.fromisoformat("2026-12-30T07:00:00+00:00" if kind == "caltrans" else T).astimezone(tz).strftime("%b %-d, %-I:%M %p %Z")
    check(f"as of {want}" in h, True, f"{st} list time {want}")
    check("here live video?" in h and "No. Tapping a camera here shows a still picture" in h, True, f"{st} not called video")
    check("“" not in h and f"come from {ag}: see " in h, True, f"{st} our own words, reports from the agency")
    check("for example " in h, True, f"{st} search example")
    # every paragraph stays short (design: no paragraph over ~45 words), read as with the script and as without it
    for p in re.findall(r"<p>(.*?)</p>", h):
        for way, cut in (("script", r'<span class="allcams__nojs">.*?</span>'), ("no script", r'<span class="allcams__js" hidden>.*?</span>')):
            words = len(re.sub(r"<[^>]+>", "", re.sub(cut, "", p)).split())
            if words > 45:
                check(words, "<= 45", f"{st} answer length ({way}): {p[:60]}")
    # Q48 P3 (no script): the search box and the 'we say so' line exist only with the page's script, so their words are
    # hidden until it runs and plain words stand in (the rows are links straight to the agency's image either way)
    nojs = re.sub(r"<[^>]+>", "", re.sub(r'<span class="allcams__js" hidden>.*?</span>', "", h))
    withjs = re.sub(r'<span class="allcams__nojs">.*?</span>', "", h)
    check(withjs.count("allcams__js"), 2, f"{st} two script-only parts")
    withjs = re.sub(r"<[^>]+>", "", withjs)
    check("search box" in nojs or "we say so" in nojs, False, f"{st} no script: no search box, no 'we say so'")
    check("Open a highway in the list: its cameras run roughly in order" in nojs, True, f"{st} no script: open a highway")
    check(f"{ag} may have no image for a camera you open." in nojs, True, f"{st} no script: no picture answer")
    check("search box at the top" in withjs and "we say so under the row" in withjs, True, f"{st} script: search box + we say so")
    check("From WSDOT" in h, False, f"{st} no 'From WSDOT’s own camera list:' fragment")
    check("Caltrans marks as in service" in h, kind == "caltrans", f"{st} 'in service' only where the list says it")
    check("does not say which cameras work" in h, kind != "caltrans", f"{st} no working claim where the list has none")

# no full list: nothing (a page without the list never answers questions about it)
check(b.allcams_faq_html("caltrans", "CA", CFG["CA"], 0, 57, COPIES["caltrans"], ZoneInfo(TZ["CA"])), "", "no list, no questions")
check(b.allcams_faq_html("other", "CA", CFG["CA"], 10, 57, COPIES["caltrans"], ZoneInfo(TZ["CA"])), "", "unknown kind, nothing")
# a copy without a time leaves the time out, never a made-up one
h = b.allcams_faq_html("ohgo", "OH", CFG["OH"], 1121, 30, {"cams": []}, ZoneInfo(TZ["OH"]))
check(" as of " in h, False, "no list time: no 'as of'")
check("1,121 cameras." in h, True, "no list time: size still said")
# one camera of ours: singular
h = b.allcams_faq_html("udot", "UT", CFG["UT"], 2097, 1, COPIES["udot"], ZoneInfo(TZ["UT"]))
check("only the 1 camera on our own pages" in h, True, "one camera singular")

print("allcams_faq: " + ("all right" if not bad else f"{bad} wrong"))
sys.exit(1 if bad else 0)
