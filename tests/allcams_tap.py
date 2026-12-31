#!/usr/bin/env python3
"""Q48 P3 (seen 2026-12-30 on the Utah list): tapping a camera we also copy showed 'Not copied or read by us' right under
'Copied every 15 minutes on <our page>'. The tapped image's caption now says it is not our copy and that we copy and check
this camera on the page linked above; every other camera keeps 'Not copied or read by us'. Checked on a real allcams_html()
build (WSDOT, made-up list, no network) in headless Chromium, in a highway fold and in search results. Skips the browser
part (exit 0, says so) without Python Playwright."""
import os
import re
import sys
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import build_site as b  # noqa: E402
import wa_cams  # noqa: E402

bad = 0


def check(got, want, what):
    global bad
    ok = got == want
    bad += not ok
    print(("ok    " if ok else "WRONG ") + what + ("" if ok else f"\n      got  {got!r}\n      want {want!r}"))


def f(title, img, lat, lon):
    return {"attributes": {"CameraTitle": title, "ImageURL": img}, "geometry": {"x": lon, "y": lat}}


W = "https://images.wsdot.wa.gov/"
now = datetime(2026, 12, 30, 12, 0, tzinfo=timezone.utc)
LA = ZoneInfo("America/Los_Angeles")
OURS = W + "sc/090vc05200.jpg"
feats = [f("I-90 at MP 52: Snoqualmie Summit", OURS, 47.42, -121.41), f("I-90 at MP 47: Denny Creek", W + "sc/090vc04700.jpg", 47.41, -121.44)]
feats += [f(f"I-5 at MP {100 + k / 10}: Filler {k}", W + f"sw/f{k}.jpg", 47.0, -122.9) for k in range(1000)]  # MIN_ROWS
copy = wa_cams.merge(wa_cams.slim({"features": feats}), None, now)
find, html, n = b.allcams_html(copy, {OURS: [("Snoqualmie Pass", "/passes/snoqualmie-pass/")]}, now, LA, kind="wsdot")
cr = re.search(r'data-credit="([^"]*)"', find).group(1)
co = re.search(r'data-credit-ours="([^"]*)"', find).group(1)
check("Not copied or read by us." in cr, True, "other cameras keep 'Not copied or read by us.'")
check("Not copied or read by us" in co, False, "a camera we copy never says 'Not copied or read by us'")
check("not our copy" in co and "our page is linked above" in co and "The tapped image can be old" in co and co.startswith("Camera image provided by WSDOT"), True,
      "ours: WSDOT's own credit words, not our copy, our page above")
ca = b.ALLCAMS_CREDIT
check("Not copied or read by us." in ca, True, "Caltrans credit still has the sentence the ours line replaces")

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    print("skip browser part: Python Playwright not installed")
    sys.exit(1 if bad else 0)

# image loads would hit the network: route every image to an empty answer (onerror only adds a 'sent no image' line before)
with sync_playwright() as p:
    br = p.chromium.launch()
    pg = br.new_page()
    errs = []
    pg.on("pageerror", lambda ex: errs.append(str(ex)))
    pg.route("**/*.jpg", lambda r: r.fulfill(status=200, content_type="image/gif",
                                              body=bytes.fromhex("47494638396101000100800000000000ffffff21f90401000000002c00000000010001000002024401003b")))
    pg.set_content(f"<!doctype html><html><body>{find}{html}</body></html>")

    def cap_after(sel):
        pg.click(sel)
        pg.wait_for_timeout(150)
        return pg.inner_text(f"{sel} ~ figure figcaption") if pg.query_selector(f"{sel} ~ figure") else None

    pg.evaluate("document.querySelectorAll('details.allcams__route').forEach(d => d.open = true)")
    ours = cap_after(f'.allcams__folds a.allcams__cam[href="{OURS}"]')
    other = cap_after(f'.allcams__folds a.allcams__cam[href="{W}sc/090vc04700.jpg"]')
    check(ours is not None and "not our copy" in ours and "Not copied" not in ours, True, "fold: our camera's caption says not our copy")
    check(other is not None and "Not copied or read by us." in other, True, "fold: another camera keeps 'Not copied or read by us.'")
    pg.fill("#allcams-q", "snoqualmie")
    pg.wait_for_timeout(300)
    res = cap_after(f'#allcams-res a.allcams__cam[href="{OURS}"]')
    check(res is not None and "not our copy" in res and "Not copied" not in res, True, "search result: our camera's caption says not our copy")
    check(errs, [], "no page errors")
    # Q48 P3 (no script): the questions come AFTER the script on the page; with the script they name the search box and the
    # 'we say so' line, without it plain words stand in (set_content runs the script while parsing, as a real page load)
    faq = b.allcams_faq_html("wsdot", "WA", {"all_url": "https://wsdot.com/travel/real-time/map/"}, n, 1, copy, LA)
    doc = f"<!doctype html><html><body>{find}{html}{faq}</body></html>"
    for js in (True, False):
        ctx = br.new_context(java_script_enabled=js)
        q = ctx.new_page()
        q.route("**/*.jpg", lambda r: r.abort())
        q.set_content(doc)
        t = q.inner_text("#questions")
        check(("search box at the top" in t, "we say so under the row" in t, "Open a highway in the list" in t,
               "may have no image for a camera you open" in t), (js, js, not js, not js),
              f"questions {'with' if js else 'without'} the script: search box / we say so / plain words")
        ctx.close()
    br.close()

print("all right" if not bad else f"{bad} wrong")
sys.exit(1 if bad else 0)
