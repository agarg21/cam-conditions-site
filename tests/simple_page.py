#!/usr/bin/env python3
"""Q46 / OWNER D64 simpler pass page (docs/plan/pass-page-simpler.md), made-up cases, no network: the order (status, newest photo,
small camera strip, weather, closed folds), and the cases the spec names: closed, chains, snow storm with an NWS warning, stale
official report, night, Idaho images refused, no image, one camera, 20+ cameras. Run after touching simple_pass_body(),
weather_now_html(), cam_strip_html(), small_when() or fold()."""
import json
import os
import re
import sys
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import build_site as b  # noqa: E402
import nws as weather  # noqa: E402

TZ = ZoneInfo("America/Los_Angeles")
NOW = datetime(2026, 12, 29, 19, 0, tzinfo=timezone.utc)
RULES = json.load(open(os.path.join(ROOT, "config", "chain-rules.json")))
fails = 0


def check(what, ok):
    global fails
    fails += not ok
    print(("ok  " if ok else "FAIL") + f" {what}")


def cam(i, mp, mins=5, **kw):
    return dict({"pass": "test-pass", "cam": i, "title": f"I-90 at MP {mp}: Place {i}", "url": f"https://example.org/{i}.jpg",
                 "site_url": f"/cams/test-pass/{i}.jpg", "lm": (NOW - timedelta(minutes=mins)).isoformat(), "mp": mp, "saved": True}, **kw)


def period(name, temp, short, detail=""):
    return {"name": name, "temperature": temp, "temperatureUnit": "F", "shortForecast": short, "detailedForecast": detail,
            "isDaytime": True, "startTime": NOW.isoformat(), "endTime": (NOW + timedelta(hours=12)).isoformat()}


def warning():
    t = NOW - timedelta(hours=1)
    return {"properties": weather.trimmed({"event": "Winter Storm Warning", "status": "Actual", "messageType": "Alert", "severity": "Severe",
                                           "onset": t.isoformat(), "sent": t.isoformat(), "ends": (NOW + timedelta(hours=20)).isoformat(),
                                           "expires": (NOW + timedelta(hours=20)).isoformat(),
                                           "description": "* WHAT...Heavy snow. Total snow accumulations 1 to 2 feet.\n\n* WHERE...Cascades."})}


def nws(alerts=()):
    return {"alerts": list(alerts), "periods": [period("Tonight", 28, "Snow"), period("Wednesday", 33, "Snow Likely"),
                                                 period("Wednesday Night", 25, "Cloudy")], "grid": None, "old": {}}


def report(road, restrictions=(), age_h=0.3):
    st = {"road": road, "weather": "", "temp": "", "restrictions": list(restrictions), "updated": NOW - timedelta(hours=age_h), "age_h": age_h}
    if age_h >= b.STALE_HOURS:
        st["stale_h"] = age_h
    return st


def page(n_cams=6, st="ok", alerts=(), night=False, refused=False, no_image=False, one=False, stuck=False, all_old_h=None, dl_h=3,
         state="WA", nxt=(), titles=None, name="Test Pass", no_lm=False, missing=()):
    p = {"slug": "test-pass", "name": "Test Pass", "route": "I-90", "state": state, "elev_ft": 3022, "between": "North Bend and Ellensburg",
         "lat": 47.42, "lon": -121.41, "webcam": {"lead": 0}, "official_url": "https://wsdot.wa.gov/travel/passes/snoqualmie"}
    p["cams"] = [{"title": titles[i] if titles else f"I-90 at MP {50 + i}: Place {i}", "mp": 50 + i, "image": f"https://example.org/{i}.jpg"}
                 for i in range(len(titles) if titles else 1 if one else n_cams)]
    cams = [] if refused or no_image else [cam(i, 50 + i, title=p["cams"][i]["title"]) for i in range(len(p["cams"]))]
    cams = [c for c in cams if c["cam"] not in missing]  # no usable image this check (not saved)
    if no_lm:  # an agency that gives no image time (Idaho 511, Iowa DOT)
        for c in cams:
            c.pop("lm")
    if stuck and cams:
        cams[0]["lm"] = (NOW - timedelta(hours=9)).isoformat()
    if all_old_h and cams:  # every camera the same photo for hours (Lolo Pass 2026-12-29): first copy `all_old_h` ago, no agency time
        for c in cams:
            c.pop("lm")
            c["since"] = (NOW - timedelta(hours=all_old_h)).isoformat()
    st = report("Bare and wet") if st == "ok" else st
    level = b.classify(st)
    ans = {q: a for q, a, _ in b.answers(st, level, state)[0]}
    lead = cams[0] if cams else None
    rest = cams[1:]
    stuck_t = b.stuck_lead(lead, rest, NOW)
    lead_word, credit = "summit", "WSDOT"
    none_html = ('<p class="note">Idaho 511 is refusing our requests for its camera images. <a href="https://example.org/0.jpg">Camera 0</a></p>'
                 if refused else "")
    if stuck_t:
        lead_html, lead = b.stuck_note(stuck_t, lead_word, credit, p["cams"][0]["image"], TZ, NOW, len(rest)), None
    elif lead:
        lead_html = b.webcam_fig(lead, 0, "Test Pass", "I-90", NOW, "11:00 AM PST", TZ, {}, credit, 50, ("west", "east"), True)
    else:
        lead_html = '<p class="note">We got no usable image from the summit camera this check.</p>'
    if refused:
        lead_html = none_html
    # as the real build: 'I-90 at Lookout Pass' -> 'Lookout Pass'; the site drops the view ('Lookout Pass, roadway' -> 'Lookout Pass')
    place = lambda c: re.sub(r"^I-90 (at|near) ", "", c["title"].split(": ", 1)[-1])
    site = lambda c: re.sub(r",\s*(looking \w+|(north|south|east|west)(bound)?|roadway|overpass|pullout|\w+ (curve|corner)|(second|pavement) view)$",
                            "", place(c), flags=re.I)  # build_site's own pattern
    dl = (f"/daylight/test-pass.jpg", 640, 360, NOW - timedelta(hours=dl_h), True) if night else None
    return b.simple_pass_body(
        p=p, name=name, one=one, trail=[("Home", "/"), ("Test Pass", None)], st=st, level=level, tz=TZ, ans=ans, last=None,
        late=None, nxt=list(nxt), lead=lead, rest=rest, stuck=stuck_t, stuck_cam=cams[0] if stuck_t else None, lead_html=lead_html, none_html=none_html,
        miss=b.missed_cams([q for i, q in enumerate(p["cams"]) if i in missing], credit, place), fetched=NOW, checked="11:00 AM PST", caps={}, short_credit=credit, credit=credit, ref_mp=50, sides=("west", "east"),
        anchor="the summit", lead_word=lead_word, daylight=dl, strip=[], nws=nws(alerts), now_utc=NOW, camread="", summit=True,
        dot_name="WSDOT", dot_link="https://wsdot.wa.gov/", hist="<h2>Last 24 hours</h2><section class=\"history\">x</section>",
        rules=b.rules_html("WA", RULES, "test-pass"), ski_part="", place=place, site=site, one_place=False,
        span=f"from {site(rest[0])} to {site(rest[-1])}" if len(rest) >= 2 else "")


def status(h):
    return re.search(r'<p class="statusline .*?</p>', h, re.S).group(0)


def at(h, needle):
    return h.find(needle)


def outside_folds(h):
    return re.sub(r"<details.*?</details>", "", h, flags=re.S)


def words(h):
    return len(re.sub(r"<[^>]+>", " ", outside_folds(h)).split())


h = page()
order = [at(h, x) for x in ('class="statusline', 'cam--lead', 'class="camstrip"', 'class="weather-now"', 'class="folds"')]
check("order: status, newest photo, strip, weather, folds", -1 not in order and order == sorted(order))
check("h1 keeps 'webcams and road conditions'", "Test Pass webcams and road conditions</h1>" in h)
check("route line: road and state, no 'between' sentence on top", "I-90, Washington</span>" in outside_folds(h).split('class="statusline')[0])
check("every fold closed on a calm day", ' open>' not in h and 'open"' not in h.split('class="folds"')[1])
check("'details' link has its fold (#report)", 'id="report"' in h and 'href="#report"' in h)
check("strip: 3 small photos, then 'See all 6 cameras'", h.count('cam--small') == 3 and "See all 6 cameras" in h)
check("strip photos in road order", [int(x) for x in re.findall(r'cam--small.*?alt="[^"]*milepost (\d+)', h)] == [51, 52, 53])
check("all cameras fold holds the other 5", h.split('id="cams"')[1].split("</details>")[0].count('<figure class="cam') == 5)
check("weather: two NWS periods, not the third", "Tonight" in h and "Wednesday</div>" in h and "Wednesday Night" not in outside_folds(h))
check("weather says it is a forecast", "A forecast, not a road report." in h)
check("About holds the 'between' fact and credit", "North Bend and Ellensburg" in h.split('id="about"')[1])
check("no 'open' word for a road without closure", "is open" not in outside_folds(h).lower())
check(f"visible words with folds closed <= 350 ({words(h)})", words(h) <= 350)

big = page(n_cams=22)
check("20+ cameras: still 3 small photos, 'See all 22 cameras'", big.count('cam--small') == 3 and "See all 22 cameras" in big)
check("20+ cameras: fold holds 21", big.split('id="cams"')[1].split("</details>")[0].count('<figure class="cam') == 21)
check(f"20+ cameras: visible words <= 350 ({words(big)})", words(big) <= 350)

shut = page(st=report("Closed. Pass closed due to spinouts"))
check("closed: status box says closed before the photo", 0 <= at(shut, "Closed") < at(shut, "cam--lead"))

chains = page(st=report("Snow and ice", [("Eastbound", "Chains required on all vehicles except all wheel drive")]))
check("chains: chain rules fold open", 'id="rules" open' in chains)
check("chains: the rule is in the status box", "hains" in status(chains))

storm = page(alerts=[warning()])
vis = outside_folds(storm)
check("storm: the warning is on top of the weather, not folded", "NWS Winter Storm Warning" in vis.split('class="weather-now"')[1])
check("storm: NWS's own words quoted", "1 to 2 feet" in vis)

stale = page(st=report("Bare and dry", age_h=14))
check("stale report: the status box says so", "(old report)" in status(stale))

night = page(night=True)
check("night: one line links the last daylight photo", 'href="#photos">See the last daylight photo' in night)
check("night: the daylight photo is in the fold, not on top", "Dark now: last daylight view" in night.split('id="photos"')[1]
      and "Dark now" not in outside_folds(night))

refused = page(refused=True)
check("Idaho refused: the note leads, no strip, no camera fold", "refusing our requests" in refused and "camstrip" not in refused and 'id="cams"' not in refused)

none = page(no_image=True)
check("no image: the note, no strip", "no usable image" in none and "camstrip" not in none)

one = page(one=True)
check("one camera: no strip, no camera fold", "camstrip" not in one and 'id="cams"' not in one and "webcam and road conditions" in one)

stuck = page(stuck=True)
check("stuck summit camera: note, then the nearest current camera large",
      "so we don’t show it" in stuck and 0 <= at(stuck, "so we don’t show it") < at(stuck, "cam--lead") < at(stuck, "camstrip"))
check("stuck: that camera is not repeated in the strip", "Place 1" not in stuck.split('class="camstrip"')[1].split("</section>")[0])

# every camera old (Lolo Pass 2026-12-29: both Idaho 511 views one daylight photo for 16 h, no camera current): the summit photo
# still leads, and its own daylight copy is not offered again as 'the last daylight photo'
frozen = page(night=True, all_old_h=16, dl_h=8)
check("all cameras old: the old summit photo still leads", "cam--lead" in frozen and "so we don’t show it" not in frozen)
check("all cameras old: no 'See the last daylight photo' for the same photo", "See the last daylight photo" not in frozen
      and "Dark now: last daylight view" not in frozen)
earlier = page(night=True, all_old_h=16, dl_h=17)
check("all cameras old: a different, earlier daylight photo is still offered", 'href="#photos">See the last daylight photo' in earlier)

# reviewer P0 (2026-12-29): a second module-level def of the same name silently replaced history_html's cam_strip_html
src = open(os.path.join(ROOT, "scripts", "build_site.py")).read()
defs = re.findall(r"^def (\w+)\(", src, re.M)
check("build_site: no function defined twice", len(defs) == len(set(defs)))
check("history_html's camera strip keeps its signature", list(b.inspect.signature(b.cam_strip_html).parameters)[:1] == ["reads"]
      if hasattr(b, "inspect") else "reads" in __import__("inspect").signature(b.cam_strip_html).parameters)

hrows = [dict(t=(NOW - timedelta(minutes=m)).isoformat(), _t=NOW - timedelta(minutes=m), p="x", lv="clear", lb="Clear", op="No closure reported",
              ch="None reported", cx="None reported", sn="None reported", up=None) for m in (60, 45, 30, 15, 0)]
hreads = [dict(_t=NOW - timedelta(minutes=20), t=(NOW - timedelta(minutes=20)).isoformat(), s="bare", c=0)]
check("history_html with 5 rows and a reading builds", "Last 24 hours" in b.history_html(hrows, TZ, "WSDOT", hreads, None, True, None))

# reviewer P2: the agency's credit words stay next to the images on top
check("credit under the strip", "Camera image provided by WSDOT." in h.split('class="camstrip"')[1].split("</section>")[0])
check("one camera: credit under the photo", "Camera image provided by WSDOT." in outside_folds(one).split('class="weather-now"')[0])

# reviewer P2: what only the full report shows is named in the status box
exp = page(st=dict(report("Bare and dry"), expired=True))
check("expired ODOT report: said in the status box", "past its expiry time" in status(exp) and 'href="#report">See details' in status(exp))
rest = page(st=report("Bare and wet", [("Trucks", "Oversize loads prohibited")]))
check("other restrictions: pointed to from the status box", "more from WSDOT: trucks" in status(rest))
check("calm report: no extra lines", "See details" not in status(h))

# Q46 P3 (live Teton Pass 2026-12-31): the box says we don't carry WYDOT's report, so its fold must not be 'Official road report in full'
wy = page(st=None, state="WY")
check("WY (report not carried): box says so", "We don\u2019t carry WYDOT\u2019s official report here" in status(wy))
check("WY: fold not called 'Official road report in full'", "Official road report in full" not in wy)
check("WY: fold names where to find WYDOT's report", 'id="report"><summary class="fold__title">Where to find WYDOT\u2019s report</summary>' in wy)
check("report_fold_title: road up named when there is one", b.report_fold_title({"state": "WY"}, [("x",)]) == "Where to find WYDOT\u2019s report, and the road up")
check("carried states keep 'Official road report in full'", 'id="report"><summary class="fold__title">Official road report in full</summary>' in h)
check("fold(): empty body = no fold", b.fold("x", "X", "") == "")
check("drop_h2 keeps the rest", b.drop_h2("<h2>Last 24 hours</h2><p>a</p>") == "<p>a</p>")
check("small_when: agency time", "min old" in b.small_when(cam(1, 51, mins=12), NOW, TZ))
# Q46 P3 (live Idaho pass pages and Iowa/Idaho/Utah/Arizona road pages 2026-12-31): an agency with no image time left its small
# photos with no time at all; one sentence under them says when we checked (not under each photo: it wrapped at 390 px)
no_lm = {k: v for k, v in cam(2, 52).items() if k != "lm"}
at = NOW.astimezone(TZ).strftime("%-I:%M %p %Z")
T = "apart from any printed on the photos."
check("small_when: no image time -> nothing under the photo", b.small_when(no_lm, NOW, TZ) == "")
check("untimed: no image time", b.untimed(no_lm, NOW))
check("untimed: same photo, not yet old", b.untimed(dict(no_lm, since=(NOW - timedelta(minutes=10)).isoformat()), NOW))
check("untimed: same photo for hours shows its age instead", not b.untimed(dict(no_lm, since=(NOW - timedelta(minutes=95)).isoformat()), NOW)
      and "min old" in b.small_when(dict(no_lm, since=(NOW - timedelta(minutes=95)).isoformat()), NOW, TZ))
check("untimed: our D37b copy says 'our copy' instead", not b.untimed(dict(no_lm, stale_t=NOW - timedelta(minutes=40)), NOW))
check("untimed: agency time", not b.untimed(cam(1, 51), NOW))
check("untimed_note: all untimed, kept out of search snippets", b.untimed_note([no_lm, no_lm], NOW, TZ)
      == f" <span data-nosnippet>These photos are from our check at {at}; the agency sends no image time apart from any printed on the photos.</span>")
check("untimed_note: one photo", b.untimed_note([no_lm], NOW, TZ).startswith(" <span data-nosnippet>This photo is from our check at "))
check("untimed_note: mixed", b.untimed_note([cam(1, 51), no_lm], NOW, TZ)
      == f" <span data-nosnippet>Photos with no time under them are from our check at {at}; their agency sends no image time apart from any printed on the photo.</span>")
# reviewer P3: a timed agency's re-stamped repeat (lm + older 'since', under 30 min) is not 'no image time'
check("untimed: a timed agency's re-stamped repeat is not counted", not b.untimed(cam(1, 51, since=(NOW - timedelta(minutes=25)).isoformat()), NOW))
check("untimed_note: all timed = nothing", b.untimed_note([cam(1, 51)], NOW, TZ) == "")
# Q46 P3 (live US 95 Idaho / I-80 Iowa 2026-12-31): the agency is named, and the time printed on the photo is allowed for (the
# note said 'the agency gives no image time' under a photo stamped '2026-12-31 00:20:58')
ida = dict(no_lm, url="https://511.idaho.gov/map/Cctv/1234")
iowa = dict(no_lm, url="https://atmsqf.iowadot.gov/snapshots/x.jpg")
udot = dict(no_lm, url="https://www.udottraffic.utah.gov/map/Cctv/5")
az = dict(no_lm, url="https://az511.com/map/Cctv/9")
check("untimed_by: by image host", [b.untimed_by(c) for c in (ida, iowa, udot, az, no_lm)] == ["Idaho 511", "Iowa DOT", "UDOT", "AZ511", ""])
check("untimed_by: another agency's camera keeps its own name", b.untimed_by(dict(ida, by_short="MDT")) == "MDT")
check("untimed_note: one named agency", b.untimed_note([iowa, iowa], NOW, TZ)
      == f" <span data-nosnippet>These photos are from our check at {at}; Iowa DOT sends no image time {T}</span>")
check("untimed_note: two named agencies", b.untimed_note([ida, udot], NOW, TZ)
      == f" <span data-nosnippet>These photos are from our check at {at}; Idaho 511 and UDOT send no image time {T}</span>")
check("untimed_note: mixed, named", b.untimed_note([cam(1, 51), az], NOW, TZ)
      == f" <span data-nosnippet>Photos with no time under them are from our check at {at}; AZ511 sends no image time apart from any printed on the photo.</span>")
check("untimed_note: a named and an unknown agency -> their agencies", "; their agencies send no image time" in b.untimed_note([ida, no_lm], NOW, TZ))
check("untimed_note: one unknown photo -> the agency, photo", "; the agency sends no image time apart from any printed on the photo.<" in b.untimed_note([no_lm], NOW, TZ))
check("untimed_note: three named agencies", f"; Idaho 511, UDOT and AZ511 send no image time {T}" in b.untimed_note([ida, udot, az], NOW, TZ))
check("untimed_note: a name is escaped", "A&amp;B sends" in b.untimed_note([dict(ida, by_short="A&B"), dict(ida, by_short="A&B")], NOW, TZ))
check("untimed_note: never 'gives no image time'", all("gives no image time" not in b.untimed_note(x, NOW, TZ)
                                                     for x in ([ida], [no_lm], [cam(1, 51), no_lm])))


def strip_of(h):
    return h.split('class="camstrip"')[1].split("</section>")[0]


idaho = page(no_lm=True)
check("Idaho-like pass page: the note under the small photos says when we checked",
      f"15 minutes. <span data-nosnippet>These photos are from our check at {at}; the agency sends no image time apart from any printed on the photos.</span></span>" in strip_of(idaho))
check("timed pass page: no such note", "from our check at" not in strip_of(page()))

# Q46 P3 (live Lookout Pass 2026-12-31): small photo captions repeated the place the big photo names ('Lookout Pass, looking west'
# / ', roadway' / ', looking east' under 'I-90 at Lookout Pass'): the views alone, the alt text keeps the full name
def captions(h):
    return re.findall(r'<span class="cam__title">([^<]*)</span>', h.split('class="camstrip"')[1].split("</section>")[0])


lk = page(titles=["I-90 at Lookout Pass", "Lookout Pass, looking west", "Lookout Pass, roadway", "Lookout Pass, looking east"],
          name="Lookout Pass")
check("one place: strip captions are the views", captions(lk) == ["Looking west", "Roadway", "Looking east"])
check("one place: alt text keeps the full name", 'alt="Lookout Pass webcam: I-90 at milepost 51, Lookout Pass, looking west"' in lk)
check("one place: the big photo keeps its title", '<span class="cam__title">I-90 at Lookout Pass</span>' in lk)
lt = page(titles=["I-90 at Lost Trail Pass", "Lost Trail Pass, second view"], name="Lost Trail Pass")
check("two views: 'Second view'", captions(lt) == ["Second view"])
bz = page(titles=["I-90 at Bozeman Pass", "Bozeman Pass, looking west", "Bozeman Pass, pullout", "Bozeman Pass, north curve"],
          name="Bozeman Pass")
check("weather-station views (pullout, curve) through the page", captions(bz) == ["Looking west", "Pullout", "North curve"])
# reviewer P2: a big photo from elsewhere (summit camera stuck) must not make the summit views read as views of that place
away = page(titles=["I-90 at Test Pass", "Bozeman, looking east", "Test Pass, looking west", "Test Pass, roadway", "Test Pass, pullout"],
            stuck=True)
check("big photo from elsewhere: the views keep their place", '<span class="cam__title">Bozeman, looking east</span>' in away.split('class="camstrip"')[0]
      and captions(away) == ["Test Pass, looking west", "Test Pass, roadway", "Test Pass, pullout"])
check("places along the road unchanged", captions(h) == ["Place 1", "Place 2", "Place 3"])
other = page(titles=["I-90 at Test Pass", "Kingvale, looking west", "Kingvale, looking east"])
check("another place's views keep their place", captions(other) == ["Kingvale, looking west", "Kingvale, looking east"])
lab = lambda c: c["t"]
mk = lambda *ts: [{"t": t} for t in ts]
check("view_labels: mixed places unchanged", b.view_labels(mk("A, roadway", "B, roadway"), lab, {"a"}) is lab)
check("view_labels: same view twice unchanged", b.view_labels(mk("A, roadway", "A, Roadway"), lab, {"a"}) is lab)
check("view_labels: no comma unchanged", b.view_labels(mk("A", "A, roadway"), lab, {"a"}) is lab)
vx = mk("A, north curve", "A, pullout")
check("view_labels: big photo's place counts", [b.view_labels(vx, lab, {"pass", "a"})(c) for c in vx] == ["North curve", "Pullout"])

# reviewer P3 (2026-12-31): every camera but the summit missing this check: the fold said '0 more WSDOT cameras on I-90'
def cams_fold(h):
    return h.split('id="cams"')[1].split("</details>")[0] if 'id="cams"' in h else ""


lo = page(titles=["I-90 at Test Pass", "Test Pass, second view"], missing=(1,))
check("others all missing: no '0 more' count", "0 more" not in lo and "0 cameras" not in lo)
check("others all missing: the fold names the missing camera and links it",
      "We got no usable image this check from" in cams_fold(lo) and 'href="https://example.org/1.jpg"' in cams_fold(lo))
check("others all missing: no image-time or greyed line over no images", "greyed" not in cams_fold(lo) and "image time" not in cams_fold(lo))
check("others all missing: the fold says where the shown camera is", "The summit camera is above. We got no usable image" in cams_fold(lo))
lo3 = page(n_cams=4, missing=(1, 2, 3))
check("three others missing: no '0 more', all three named", "0 more" not in lo3 and cams_fold(lo3).count("example.org/") == 3)
part = page(n_cams=4, missing=(2,))
check("one of three missing: count of the shown ones and the miss", "2 more WSDOT cameras on I-90" in part
      and "We got no usable image this check from" in cams_fold(part))
check("none missing: the count as before", "5 more WSDOT cameras on I-90" in page())

print("all right" if not fails else f"{fails} wrong")
sys.exit(1 if fails else 0)
