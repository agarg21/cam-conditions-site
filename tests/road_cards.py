#!/usr/bin/env python3
"""What a road page says of cameras whose agency sent its 'currently unavailable' card (no network). Run after touching
road_cards(), missed_cams() or no_cams_html()."""
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import build_site as b  # noqa: E402

W, C = "https://images.wsdot.wa.gov/", "https://cwwp2.dot.ca.gov/"
def cam(n, saved=False, problem="placeholder", host=W, **k):  # noqa: E302
    return dict({"pass": "r", "title": f"Cam {n}", "url": f"{host}{n}.jpg", "saved": saved}, **({} if saved else {"problem": problem}), **k)


def text(x):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", x)).strip()


ROAD = [
    ([cam(1, True), cam(2)], "WSDOT says this camera’s image is currently unavailable: Cam 2."),
    ([cam(1, True), cam(2), cam(3), cam(4)], "WSDOT says these cameras’ images are currently unavailable: Cam 2, Cam 3 and Cam 4."),
    ([cam(1, True)] + [cam(i) for i in range(2, 8)], "WSDOT says the images of 6 more cameras here are currently unavailable."),
    ([cam(1, True), cam(2, problem="too small")], ""), ([cam(1, True)], ""), ([cam(1), cam(2)], ""), ([], ""),
    ([cam(1, True), dict(cam(2), **{"pass": "other"})], ""),
]
NONE = [
    ([cam(1), cam(2)], "WSDOT says these cameras’ images are currently unavailable. See WSDOT’s newest: Cam 1. Cam 2."),
    ([cam(1, host=C)], "Caltrans says this camera’s image is currently unavailable. See Caltrans’s newest: Cam 1."),
    ([cam(1), cam(2, problem="too small")], "These cameras are offline right now."), ([], "These cameras are offline right now."),
    ([cam(1, host="https://511.idaho.gov/", problem=None, error="HTTP Error 403: Forbidden")],
     "We can’t show these cameras right now: Idaho 511’s camera server is refusing our requests. The cameras may still be working. See the newest image on Idaho 511:Cam 1"),
]
bad = 0
for fn, cases in ((lambda m: b.road_cards(m, "r", "WSDOT"), ROAD), (lambda m: b.no_cams_html(m, "r"), NONE)):
    for cams, want in cases:
        if (got := text(fn({"cams": cams}))) != want:
            bad += 1
            print(f"WRONG {got!r}, not {want!r}")
n = len(ROAD) + len(NONE)
print(f"{n - bad} of {n} right")
sys.exit(bool(bad))
