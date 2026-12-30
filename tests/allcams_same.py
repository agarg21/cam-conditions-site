#!/usr/bin/env python3
"""Cameras an agency names alike on one road (Q48 P3, live 2026-12-30: WSDOT's 'I-5 at MP 2.35: 39th St' x5, one per view of
a signal; 96 Caltrans rows under 45 names) are told apart on the full camera pages: '1 of 5 with this name' beside each, in list
order, outside the link and the search text; a name used once gets nothing; the same name on another road or with another
'near' place is not counted (no network). Run it after touching allcams_html()."""
import os
import re
import sys
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import build_site as b  # noqa: E402
import ca_cams  # noqa: E402
import wa_cams  # noqa: E402

bad = 0


def check(got, want, what):
    global bad
    if got != want:
        bad += 1
        print(f"WRONG {what}: got {got!r}, want {want!r}")


def f(title, img, lat, lon):
    return {"attributes": {"CameraTitle": title, "ImageURL": img}, "geometry": {"x": lon, "y": lat}}


W = "https://images.wsdot.wa.gov/"
now = datetime(2026, 12, 30, 12, 0, tzinfo=timezone.utc)
LA = ZoneInfo("America/Los_Angeles")
feats = [f("I-5 at MP 2.35: 39th St", W + f"sw/005vc0023{k}.jpg", 45.6499, -122.6603) for k in range(5, 10)]
feats += [f("I-5 at MP 3.2: Main St", W + "sw/005vc00320.jpg", 45.66, -122.66),
          f("SR 14 at MP 2.35: 39th St", W + "sw/014vc00235.jpg", 45.62, -122.62)]
feats += [f(f"I-90 at MP {50 + k / 10}: Filler {k}", W + f"sc/f{k}.jpg", 47.4, -121.4) for k in range(1000)]  # MIN_ROWS
copy = wa_cams.merge(wa_cams.slim({"features": feats}), None, now)
find, html, n = b.allcams_html(copy, {}, now, LA, kind="wsdot")
lis = re.findall(r"<li>(.*?)</li>", html)
same = [x for x in lis if ">39th St (MP 2.35)<" in x and "005vc" in x]
check(len(same), 5, "five I-5 rows named 39th St")
check([re.search(r'class="allcams__view">([^<]*)<', x).group(1) if "allcams__view" in x else None for x in same],
      [f"{k} of 5 with this name" for k in range(1, 6)], "numbered in list order")
check(all(x.index("allcams__where") < x.index("allcams__view") for x in same), True, "after the 'near' place")
check(any("with this name" in re.search(r'<a class="allcams__cam"[^>]*>([^<]*)</a>', x).group(1) for x in same), False,
      "not in the link (its text is the search text and the image's alt)")
check(sum("allcams__view" in x for x in lis), 5, "names used once on their road (Main St; SR 14's 39th St) get nothing")

# Caltrans: same name and town on one highway (D7 'Alameda St', Burbank), a third with another town is not counted
def ca(n, i, p, lat, lon):
    return {"n": n, "p": p, "c": "Los Angeles", "r": "I-5", "lat": lat, "lon": lon,
            "i": f"https://cwwp2.dot.ca.gov/data/d7/cctv/image/{i}/{i}.jpg"}


rows = [ca("I-5 : Alameda St", "i555alamedast", "Burbank", 34.18, -118.31),
        ca("I-5 : Alameda St", "i536alamedast", "Burbank", 34.17, -118.30),
        ca("I-5 : Alameda St", "i500alamedast", "Commerce", 34.00, -118.15)]
rows += [ca(f"I-5 : Filler {k}", f"f{k}", "Glendale", 34.1 + k / 1e4, -118.2) for k in range(5)]
ccopy = ca_cams.merge({7: rows}, None, now)
find, html, n = b.allcams_html(ccopy, {}, now, LA, kind="caltrans")
lis = re.findall(r"<li>(.*?)</li>", html)
views = [re.search(r'class="allcams__view">([^<]*)<', x).group(1) for x in lis if "allcams__view" in x]
check(views, ["1 of 2 with this name", "2 of 2 with this name"], "Caltrans: two Burbank rows numbered, Commerce row not")
check(any("Commerce" in x and "allcams__view" in x for x in lis), False, "another town = another name")

# the search script reads the link, the 'near' place and our copy line only: never the view words
check("allcams__view" in b.ALLCAMS_JS, False, "search text leaves the view words out")

print("allcams_same: all right" if not bad else f"allcams_same: {bad} wrong")
sys.exit(1 if bad else 0)
