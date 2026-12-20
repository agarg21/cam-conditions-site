#!/usr/bin/env python3
"""scripts/lastmod.py: which changes move a page's <lastmod> in the sitemap (no network)."""
import os
import sys
import tempfile
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
import lastmod  # noqa: E402

T0 = datetime(2026, 12, 20, 8, 0, 1, 99, tzinfo=timezone.utc)
P, Q, HUB = "/passes/a/", "/passes/b/", "/states/x/"


def page(title="A", links=("/passes/b/", "/states/x/"), body="Image 8:00 AM"):
    return (f'<title>{title}</title><meta name="description" content="d"><h1 class="x">{title}</h1><p>{body}</p>'
            + "".join(f'<a href="{u}">x</a>' for u in links))


def main():
    path = os.path.join(tempfile.mkdtemp(), "keep", "lastmod.json")
    n = bad = 0

    def run(i, a, b, pg=None, hub=None):
        return lastmod.update({P: pg or page(), Q: page("B"), HUB: hub or page("X", (P, Q))}, {P: a, Q: b}, {HUB: [P, Q]},
                              T0 + timedelta(minutes=15 * i), path)

    def check(name, got, want):
        nonlocal n, bad
        n += 1
        if got != want:
            bad += 1
            print(f"WRONG {name}: {got} != {want}")

    def at(i):
        return (T0 + timedelta(minutes=15 * i)).replace(microsecond=0).isoformat()

    wet, snow = ["caution", "Wet"], ["snowice", "Snow"]
    check("first run: no memory is now", run(0, wet, wet), {P: at(0), Q: at(0), HUB: at(0)})
    check("new picture and clock only", run(1, wet, wet, page(body="Image 8:15 AM")), {P: at(0), Q: at(0), HUB: at(0)})
    check("status change moves the pass and its hub", run(2, snow, wet), {P: at(2), Q: at(0), HUB: at(2)})
    check("report not loaded is no change", run(3, None, wet), {P: at(2), Q: at(0), HUB: at(2)})
    check("and the same report back is none", run(4, snow, wet), {P: at(2), Q: at(0), HUB: at(2)})
    check("links in another order", run(5, snow, wet, page(links=("/states/x/", "/passes/b/"))), {P: at(2), Q: at(0), HUB: at(2)})
    check("a new link moves only that page and its hub", run(6, snow, wet, page(links=("/passes/b/", "/states/x/", "/roads/r/"))),
          {P: at(6), Q: at(0), HUB: at(6)})
    check("a new title", run(7, snow, wet, page("A2")), {P: at(7), Q: at(0), HUB: at(7)})
    check("the hub's own frame", run(8, snow, wet, page("A2"), page("X2", (P, Q))), {P: at(7), Q: at(0), HUB: at(8)})
    run(8, snow, wet, page("57 cams"), page("X2", (P, Q)))
    check("numbers in a title", run(9, snow, wet, page("56 cams"), page("X2", (P, Q))), {P: at(8), Q: at(0), HUB: at(8)})
    with open(path, "w") as f:
        f.write("{broken")
    check("broken memory is now", run(9, snow, wet), {P: at(9), Q: at(9), HUB: at(9)})
    check("a memory from the future is not used", run(2, snow, wet), {P: at(2), Q: at(2), HUB: at(2)})
    print(f"lastmod: {n - bad} of {n} right")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
