"""WSDOT's 'This image is currently unavailable' card is never a camera picture (2026-12-21: 17 of 21 at Snoqualmie)."""
import io
import os
import random
import sys

from PIL import Image, ImageDraw

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
import build_site  # noqa: E402
import collect  # noqa: E402

URL = "https://images.wsdot.wa.gov/sc/090VC05200.jpg"
bad = n = 0


def jpg(im):
    b = io.BytesIO()
    im.save(b, "JPEG", quality=85)
    return b.getvalue()


def card(w, h, title=True):
    """The card's own colours and layout, as measured on 20 real ones."""
    im = Image.new("RGB", (w, h), (255, 255, 255))
    d = ImageDraw.Draw(im)
    s = w / 320
    d.rectangle((120 * s, 36 * s, 296 * s, 181 * s), fill=(62, 101, 142))
    d.ellipse((18 * s, 36 * s, 168 * s, 181 * s), fill=(0, 51, 102))
    d.ellipse((33 * s, 51 * s, 153 * s, 166 * s), fill=(255, 255, 255))
    d.line((48 * s, 62 * s, 140 * s, 156 * s), fill=(0, 51, 102), width=round(14 * s))
    if title:
        d.rectangle((0, h - 20, w, h), fill=(255, 255, 255))
        d.text((4, h - 16), "(c) WSDOT  Dec 21, 2026 10:26 AM PST", fill=(0, 0, 0))
    return jpg(im)


def photo(top, low, noise=12, seed=1):
    r = random.Random(seed)
    im = Image.new("RGB", (320, 239))
    im.putdata([tuple(max(0, min(255, c + r.randint(-noise, noise))) for c in (top if i < 320 * 110 else low)) for i in range(320 * 239)])
    return jpg(im)


def check(name, got, want):
    global bad, n
    n += 1
    if got != want:
        bad += 1
        print("WRONG", name, "got", repr(got), "want", repr(want))


for size in ((320, 239), (320, 284), (335, 249)):
    check(f"card {size}", collect.image_problem(card(*size), URL), "placeholder")
check("card from another agency's address is not judged here", collect.image_problem(card(320, 239), "https://mt.cdn.iteris-atis.com/x.jpg"), None)
check("whiteout", collect.image_problem(photo((250, 250, 252), (252, 252, 252), 4), URL), None)
check("blue dusk over snow", collect.image_problem(photo((62, 102, 146), (150, 180, 215)), URL), None)
check("blue dusk, white snow", collect.image_problem(photo((62, 102, 146), (250, 250, 250), 5), URL), None)

cams = [{"title": f"I-90 at MP {50 + i}: Place {i}", "image": f"https://images.wsdot.wa.gov/{i}.jpg"} for i in range(7)]
place = lambda c: c["title"].split(": ")[1]  # noqa: E731
url = [c["image"] for c in cams]
check("none", build_site.missed_cams([], "WSDOT", place, set()), "")
check("many", build_site.missed_cams(cams, "WSDOT", place, set(url)), "WSDOT says the images of 7 more cameras here are currently unavailable.")
check("one", build_site.missed_cams(cams[:1], "WSDOT", place, set(url)),
      f'WSDOT says this camera’s image is currently unavailable: <a href="{url[0]}" rel="noopener">Place 0</a>.')
mix = build_site.missed_cams(cams[:6], "WSDOT", place, set(url[:5]))
check("mixed", mix.startswith("WSDOT says the images of 5 more cameras here are currently unavailable. We got no usable image this check from <a "), True)
check("no card, as before", build_site.missed_cams(cams[:5], "WSDOT", place), "We got no usable image from 5 cameras this check.")
print(f"{n - bad}/{n} right")
sys.exit(1 if bad else 0)
