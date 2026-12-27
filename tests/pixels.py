#!/usr/bin/env python3
"""The camera-card checks (Caltrans, ODOT, WSDOT) read pixels through collect.pixels(), not Image.getdata(): Pillow 12.1
deprecated getdata() and removes it in Pillow 14 (2027-10-15); the workflows install Pillow unpinned and each check swallows
errors, so a removed getdata() would have silently shown dead-camera cards as fresh photos. Also the North Dakota hub's
old-segment line ('1 of 749 was ... trusting it'). No network. Run after touching collect.pixels() or statewide_html()."""
import io
import os
import sys
import warnings
from datetime import datetime, timezone

from PIL import Image, ImageDraw

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
import build_site  # noqa: E402
import collect  # noqa: E402

bad = n = 0


def check(name, got, want):
    global bad, n
    n += 1
    if got != want:
        bad += 1
        print("WRONG", name, "got", repr(got), "want", repr(want))


def jpg(im):
    b = io.BytesIO()
    im.save(b, "JPEG", quality=85)
    return b.getvalue()


def wsdot_card():
    """WSDOT's 'currently unavailable' card, as in tests/wsdot_card.py."""
    im = Image.new("RGB", (320, 239), (255, 255, 255))
    d = ImageDraw.Draw(im)
    d.rectangle((120, 36, 296, 181), fill=(62, 101, 142))
    d.ellipse((18, 36, 168, 181), fill=(0, 51, 102))
    d.ellipse((33, 51, 153, 166), fill=(255, 255, 255))
    d.line((48, 62, 140, 156), fill=(0, 51, 102), width=14)
    return jpg(im)


def odot_card():
    """ODOT's 'This image is currently unavailable.' card: 328 wide, white panel, black words."""
    im = Image.new("RGB", (328, 300), (255, 255, 255))
    d = ImageDraw.Draw(im)
    for y in range(120, 180, 16):
        d.rectangle((40, y, 288, y + 3), fill=(0, 0, 0))
    b = io.BytesIO()
    im.save(b, "JPEG", quality=95)
    return b.getvalue()


def caltrans_card():
    """Caltrans' 'Temporarily Unavailable' card: 320x260, white with dark-blue words, grey time bar."""
    im = Image.new("RGB", (320, 260), (255, 255, 255))
    d = ImageDraw.Draw(im)
    for y in range(80, 150, 16):
        d.rectangle((30, y, 290, y + 5), fill=(20, 30, 140))
    d.rectangle((0, 226, 320, 260), fill=(120, 120, 120))
    return jpg(im)


WS, OD, CT = wsdot_card(), odot_card(), caltrans_card()
real = Image.new("RGB", (3, 2))
real.putdata([(1, 2, 3), (4, 5, 6), (7, 8, 9), (10, 11, 12), (13, 14, 15), (16, 17, 18)])
WANT = [(1, 2, 3), (4, 5, 6), (7, 8, 9), (10, 11, 12), (13, 14, 15), (16, 17, 18)]


def cards(tag):
    check(f"{tag}: pixels", collect.pixels(real), WANT)
    check(f"{tag}: WSDOT card", collect.wsdot_placeholder(WS), True)
    check(f"{tag}: ODOT card", collect.odot_placeholder(OD), True)
    check(f"{tag}: Caltrans card", collect.caltrans_placeholder(CT), True)


# this Pillow, with its deprecation warnings as errors: no getdata() call left
with warnings.catch_warnings():
    warnings.simplefilter("error", DeprecationWarning)
    cards("this Pillow")

# Pillow 14: getdata() gone
old_getdata = getattr(Image.Image, "getdata", None)
if old_getdata:  # Pillow 14 has none: the first block already ran without it
    try:
        del Image.Image.getdata
        cards("no getdata (Pillow 14)")
    finally:
        Image.Image.getdata = old_getdata

# Pillow before 12.1: no get_flattened_data()
flat = getattr(Image.Image, "get_flattened_data", None)
if flat:
    try:
        del Image.Image.get_flattened_data
        cards("no get_flattened_data (old Pillow)")
    finally:
        Image.Image.get_flattened_data = flat

# North Dakota hub: one old segment is singular
t = datetime(2026, 12, 27, 18, 0, tzinfo=timezone.utc)


def nd(old):
    sw = {"total": 749, "rows": [], "alerts": [], "cls": {"normal": 749}, "routes": 82, "newest": t, "old": old, "old_h": 6, "vis": {}, "slow": 0}
    top = build_site.statewide_html(sw, "North Dakota", "https://travel.dot.nd.gov/", fetched=t)
    return top[0] if isinstance(top, tuple) else top


one, two = nd(1), nd(2)
check("ND one old", "1 of 749 was last updated more than 6 hours ago" in one and "before trusting it." in one, True)
check("ND one old: no plural", " were last updated" in one or "trusting them" in one, False)
check("ND two old", "2 of 749 were last updated more than 6 hours ago" in two and "before trusting them." in two, True)
check("ND none old", "last updated more than" in nd(0), False)
print(f"{n - bad}/{n} right")
sys.exit(1 if bad else 0)
