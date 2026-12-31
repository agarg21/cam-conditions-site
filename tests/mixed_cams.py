#!/usr/bin/env python3
"""A pass page with two agencies' cameras (Q46 webcam pages, 2026-12-29: Lookout Pass gets MDT's five weather-station cameras on
the Montana side of the summit next to Idaho 511's two, which Idaho's server has refused since 12-06). Made-up cases, no network:
each camera links its own agency's newest image; the credit and image-time words name both agencies; an old copy of the summit
camera (D37b) or a missing one gives the top to a current camera of the pass. Run after touching publishers(), image_time_words(),
webcam_fig(), simple_pass_body()'s lead choice or a camera's "by" in config/passes.json."""
import json
import os
import re
import sys
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import build_site as b  # noqa: E402

TZ = ZoneInfo("America/Los_Angeles")
NOW = datetime(2026, 12, 29, 19, 0, tzinfo=timezone.utc)
fails = 0


def check(what, ok):
    global fails
    fails += not ok
    print(("ok  " if ok else "FAIL") + f" {what}")


VIEWS = ["looking west", "roadway", "looking east", "east corner", "overpass"]
P = {"slug": "lookout-test", "name": "Lookout Pass (I-90)", "state": "ID", "source": "idaho-511", "route": "I-90", "elev_ft": 4725,
     "between": "Wallace, Idaho and Superior, Montana", "lat": 47.46, "lon": -115.69, "webcam": {"sides": ["west", "east"]},
     "cams": [{"title": "I-90 at Lookout Pass", "image": "https://511.idaho.gov/map/Cctv/518"},
              {"title": "I-90 at Lookout Pass, second view", "image": "https://511.idaho.gov/map/Cctv/519"}]
     + [{"title": f"I-90 at Lookout Pass, {v}", "image": f"https://mt.cdn.iteris-atis.com/rwis_images/{i}.jpg", "by": "mdt-rwis"}
        for i, v in enumerate(VIEWS)]}


def rec(i, copy=False, mins=5):
    q = P["cams"][i]
    c = {"pass": P["slug"], "cam": i, "title": q["title"], "url": q["image"], "site_url": f"/cams/{P['slug']}/{i}.jpg", "saved": True}
    if q.get("by"):
        c["by_short"] = b.SHORT_CREDIT[q["by"]]
        c["lm"] = (NOW - timedelta(minutes=mins)).isoformat()
    elif copy:  # D37b: our last copy, no agency time
        c.update(stale_t=NOW - timedelta(hours=2), stale_src="/tmp/x.jpg", got=(NOW - timedelta(hours=2)).isoformat())
    else:
        c["got"] = (NOW - timedelta(minutes=3)).isoformat()
    return c


def page(cams, lead_html=None):
    short, credit_all = "Idaho 511", " and ".join(dict.fromkeys(cr for cr, _ in b.publishers(P, cams)))
    lead = next((c for c in cams if c["cam"] == 0), None)
    rest = [c for c in cams if c is not lead]
    if lead_html is None:
        lead_html = b.webcam_fig(lead, 0, "Lookout Pass", "I-90", NOW, "11:00 AM PST", TZ, {}, short, None, ("west", "east"), True)
    site = lambda c: re.sub(r",\s*(looking \w+|roadway|overpass|\w+ (curve|corner)|second view)$", "", c["title"].replace("I-90 at ", ""))
    st = {"road": "Snow or ice", "weather": "", "temp": "", "restrictions": [], "updated": NOW - timedelta(hours=1), "age_h": 1.0}
    level = b.classify(st)
    ans = {q: a for q, a, _ in b.answers(st, level, "ID")[0]}
    nws = {"alerts": [], "periods": [], "grid": None, "old": {}}
    return b.simple_pass_body(
        p=P, name="Lookout Pass", one=False, trail=[("Home", "/"), ("Lookout Pass", None)], st=st, level=level, tz=TZ, ans=ans,
        last=None, late=None, nxt=[], lead=lead, rest=rest, stuck=None, stuck_cam=None, lead_html=lead_html, none_html="", miss="",
        fetched=NOW, checked="11:00 AM PST", caps={}, short_credit=short, credit=credit_all, ref_mp=None, sides=("west", "east"),
        anchor="the summit", lead_word="summit", daylight=None, strip=[], nws=nws, now_utc=NOW, camread="", summit=True,
        dot_name="Idaho 511", dot_link="https://511.idaho.gov/", hist="", rules="", ski_part="", place=site, site=site,
        one_place=True, span="at Lookout Pass")


def top(h):
    return re.sub(r"<details.*?</details>", "", h, flags=re.S)


def lead_fig(h):
    return re.search(r'<figure class="cam cam--lead.*?</figure>', h, re.S).group(0)


check("publishers: the pass's own agency first, then MDT", [s for _, s in b.publishers(P)] == ["Idaho 511", "MDT"])
check("publishers of what is shown: Idaho only", [s for _, s in b.publishers(P, [rec(0), rec(1)])] == ["Idaho 511"])
check("publishers of what is shown: MDT alone when no Idaho image is shown", [s for _, s in b.publishers(P, [rec(2)])] == ["MDT"])
check("publishers of nothing shown: the pass's own agency", [s for _, s in b.publishers(P, [])] == ["Idaho 511"])
check("image_time_words: each agency its own clause",
      b.image_time_words(["Idaho 511", "MDT"], [rec(1), rec(2)]) ==
      "Idaho 511 sends no image time, so the times under its images are when we got them; MDT’s images show MDT’s own time")

# Idaho refusing: our 2 h old copies of its two cameras (D37b), MDT's five current
copies = [rec(0, copy=True), rec(1, copy=True), rec(2, mins=20)] + [rec(i, mins=3) for i in range(3, 7)]
h = page(copies)
lf = lead_fig(h)
check("old Idaho copy gives up the top: MDT's current camera large", "Lookout Pass, roadway" in lf and "Our copy" not in lf)
check("the large MDT photo links MDT's newest image", "Newest image from MDT" in lf and "mt.cdn.iteris-atis.com" in lf)
check("the large photo is the newest MDT view (roadway, 3 min) over an older one (looking west, 20 min)", "roadway" in lf)
check("the large MDT photo shows MDT's own time", "Image " in lf and "min old" in lf and rec(3, mins=3)["lm"] in lf)
strip = h.split('class="camstrip"')[1].split("</section>")[0]
check("strip: 3 small photos, all current MDT views first", strip.count("cam--small") == 3 and "our copy" not in strip)
check("strip credit names both agencies", "Idaho Transportation Department (Idaho 511) and Montana Department of Transportation (MDT)" in strip)
fold = h.split('id="cams"')[1].split("</details>")[0]
check("cameras fold: the other 6, Idaho copies among them", fold.count('<figure class="cam') == 6 and fold.count("Our copy") == 2)
check("cameras fold: Idaho copies link Idaho 511, MDT views link MDT",
      fold.count("Newest image from Idaho 511") == 2 and fold.count("Newest image from MDT") == 4)
check("cameras fold note: '6 more cameras', no 'Idaho 511 camera' for MDT's", "6 more cameras on I-90" in fold and "more Idaho 511 camera" not in fold)
check("cameras fold note: no 'summit camera above' (the old copy is in the fold)", "camera above" not in fold)
check("cameras fold note: both agencies' image times",
      "Idaho 511 sends no image time, so the times under its images are when we got them; MDT’s images show MDT’s own time" in fold)
check("about: credit names both agencies", "Idaho Transportation Department (Idaho 511) and Montana Department of Transportation (MDT)" in h.split('id="about"')[1])
check("order: status, large photo, strip, folds", 0 <= h.find('class="statusline') < h.find("cam--lead") < h.find('class="camstrip"') < h.find('class="folds"'))

# Idaho's summit camera missing (refused, copy too old): its note stays, then MDT's camera large
miss = page([rec(i) for i in range(2, 7)], lead_html='<p class="note">We got no usable image from the summit camera this check. '
                                                      '<a href="https://511.idaho.gov/map/Cctv/518">See Idaho 511’s newest image</a></p>')
check("missing summit camera: its note, then MDT's camera large", 0 <= miss.find("No image from Idaho 511’s summit camera this check") < miss.find("cam--lead"))
check("missing summit camera: no 'no usable image' line right above a summit photo", "no usable image" not in top(miss))
check("missing summit camera: the note says whose camera is below", "Below: MDT’s camera at the summit." in miss)
check("missing summit camera: the fold's time words name MDT only", "Each image shows MDT’s own time" in miss.split('id="cams"')[1]
      and "Idaho 511 sends no image time" not in miss.split('id="cams"')[1])
check("missing summit camera: only MDT's credit shown",
      "Montana Department of Transportation (MDT)" in top(miss) and "Idaho Transportation Department" not in miss.split("cam--lead")[1].split('class="weather-now"')[0])

# Idaho back: its current summit camera keeps the top, MDT's views in the strip
back = page([rec(0), rec(1)] + [rec(i) for i in range(2, 7)])
lf = lead_fig(back)
check("Idaho current: its summit camera leads, links Idaho 511", "Newest image from Idaho 511" in lf and "second view" not in lf)
check("Idaho current: 'summit camera above' in the fold note", "summit camera above" in back.split('id="cams"')[1])

# config "pick" (owner check 2026-12-29 d: Lookout's big photo was MDT's 'roadway' close-up because it was newest): among equally
# near current cameras the lowest pick leads and fills the strip first; an old picked view never beats a current one
P_saved = P
P = dict(P, cams=P["cams"][:2] + [dict(q, pick=k) for q, k in zip(P["cams"][2:], [1, 9, 3, 9, 2])])
pk = page([rec(0, copy=True), rec(1, copy=True), rec(2, mins=10)] + [rec(i, mins=3) for i in range(3, 7)])
check("pick: looking west (pick 1, 10 min) leads over the newer roadway close-up (3 min)", "looking west" in lead_fig(pk))
pk_strip = pk.split('class="camstrip"')[1].split("</section>")[0]
check("pick: strip shows overpass (2) and looking east (3) before the unpicked views",
      "overpass" in pk_strip and "looking east" in pk_strip and "east corner" not in pk_strip and pk_strip.count("cam--small") == 3)
old_w = page([rec(0, copy=True), rec(1, copy=True), rec(2, mins=50)] + [rec(i, mins=3) for i in range(3, 7)])
check("pick: an old picked view (50 min) never leads over a current one", "looking west" not in lead_fig(old_w) and "overpass" in lead_fig(old_w))
# reviewer-free live catch 2026-12-29: a picked view 29 min old at the build read 'Old image' on top; only views <= 15 min are ranked
stale_w = page([rec(0, copy=True), rec(1, copy=True), rec(2, mins=29)] + [rec(i, mins=12) for i in range(3, 7)])
check("pick: a 29-min picked view gives the top to a fresh one (overpass, pick 2, 12 min)", "overpass" in lead_fig(stale_w))
fresh_w = page([rec(0, copy=True), rec(1, copy=True), rec(2, mins=14)] + [rec(i, mins=1) for i in range(3, 7)])
check("pick: a 14-min picked view still leads over 1-min ones", "looking west" in lead_fig(fresh_w))
P = P_saved
check("no pick: unchanged (newest leads)", "roadway" in lead_fig(page(copies)))

# a missed camera is named with its own agency (reviewer P2: an MDT camera credited to Idaho 511)
place = lambda q: q["title"].replace("I-90 at ", "")
mb = b.missed_by(P, [P["cams"][1], P["cams"][3]], "Idaho 511", place, set())
check("missed cameras: Idaho's links Idaho 511, MDT's links MDT", "Idaho 511’s newest" in mb and "MDT’s newest" in mb and mb.count("<a ") == 2)
check("missed cameras, one agency: as before", b.missed_by(P, P["cams"][:2], "Idaho 511", place, set()) == b.missed_cams(P["cams"][:2], "Idaho 511", place))
check("several agencies: 'not the agencies’'", b.theirs("A and B") == "the agencies’" and b.theirs("WSDOT") == "WSDOT’s")
check("about: 'not the agencies’', never 'not X and Y’s'", "not the agencies’" in h and "(MDT)’s" not in h)

# a one-agency pass whose summit camera is missing: the nearest current camera now takes the top, with the note
one_p = dict(P, slug="one-test", cams=P["cams"][:2], source="idaho-511")
P_saved, P = P, one_p
solo = page([dict(rec(1), lm=(NOW - timedelta(minutes=4)).isoformat())], lead_html='<p class="note">x</p>')
check("one agency, summit camera missing: the other camera large, 'another camera' note",
      "Below: another camera at the summit." in solo and 0 <= solo.find("Below:") < solo.find("cam--lead"))
# reviewer P2 (cycle 2): a camera with no milepost at another place is never called 'at the summit' (Brockway: Kings Beach)
far_p = dict(one_p, cams=[P_saved["cams"][0], {"title": "SR 28 at Kings Beach", "image": "https://example.org/k.jpg"}])
P = far_p
far = page([dict(rec(1), title="SR 28 at Kings Beach", lm=(NOW - timedelta(minutes=4)).isoformat())], lead_html='<p class="note">x</p>')
check("missing summit camera, other place without milepost: named by its title, never 'at the summit'",
      "elsewhere on the road: SR 28 at Kings Beach" in far and "camera at the summit" not in far)
card = page([dict(rec(1), title="SR 28 at Kings Beach", lm=(NOW - timedelta(minutes=4)).isoformat())],
            lead_html='<p class="note">Idaho 511 says this camera’s image is currently unavailable.</p>')
check("missing summit camera with the agency's card: its words kept", "currently unavailable" in card and "No image from" not in card)
P = P_saved

# a one-agency page is unchanged: no 'and', the old note words
one = dict(P, cams=P["cams"][:2])
check("one agency: publishers() one entry", len(b.publishers(one)) == 1)

# config: Lookout Pass's MDT cameras are MDT's own weather-station images, flagged with "by"
cfg = next(p for p in json.load(open(os.path.join(ROOT, "config", "passes.json")))["ready"] if p["slug"] == "lookout-pass")
mdt = [c for c in cfg["cams"] if c.get("by")]
check("config: Lookout keeps Idaho's two first (indices, lead 0)", all("511.idaho.gov" in c["image"] for c in cfg["cams"][:2]))
check("config: MDT cameras are rwis_images only (MDT's own, never its copies of other agencies')",
      len(mdt) == 5 and all(c["by"] == "mdt-rwis" and "/rwis_images/" in c["image"] for c in mdt))
check("config: a 'by' camera is never a lead or a read camera (camread credits the pass's own agency)",
      all(not p["cams"][(p.get("webcam") or {}).get("lead", 0)].get("by") and not any(p["cams"][i].get("by") for i in p.get("read_cams", [0, 1]) if i < len(p["cams"]))
          for p in json.load(open(os.path.join(ROOT, "config", "passes.json")))["ready"] if p.get("cams")))
check("config: every pick is a whole number", all(type(c["pick"]) is int for p in json.load(open(os.path.join(ROOT, "config", "passes.json")))["ready"]
                                                for c in p.get("cams") or [] if "pick" in c))
check("config: Lookout's picks are distinct numbers on MDT views only", sorted(c["pick"] for c in cfg["cams"] if "pick" in c) ==
      sorted(set(c["pick"] for c in cfg["cams"] if "pick" in c)) and all(c.get("by") for c in cfg["cams"] if "pick" in c))
check("config: every 'by' is a known publisher", all(c["by"] in b.CAM_CREDIT for p in json.load(open(os.path.join(ROOT, "config", "passes.json")))["ready"]
                                                     for c in p["cams"] if c.get("by")))

print("all right" if not fails else f"{fails} wrong")
sys.exit(1 if fails else 0)
