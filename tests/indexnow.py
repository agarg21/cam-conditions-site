#!/usr/bin/env python3
"""scripts/indexnow.py (Q51): which pages are pinged, when, and what stops it (no network: a fake site and fake answers)."""
import json
import os
import sys
import tempfile
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
import indexnow  # noqa: E402

B = indexnow.BASE
T0 = datetime(2027, 1, 2, 1, 0, tzinfo=timezone.utc)
KEY = indexnow.cfg()["key"]
n = bad = 0


def check(name, got, want):
    global n, bad
    n += 1
    if got != want:
        bad += 1
        print(f"FAIL {name}: got {got!r}, want {want!r}")


def iso(d):
    return d.replace(microsecond=0).isoformat()


def sitemap(pages):
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
            + "".join(f"<url><loc>{B}{u}</loc>{f'<lastmod>{lm}</lastmod>' if lm else ''}</url>" for u, lm in pages.items())
            + "</urlset>\n")


def make_site(pages, noindex=()):
    site = tempfile.mkdtemp()
    for u in pages:
        d = os.path.join(site, u.strip("/"))
        os.makedirs(d, exist_ok=True)
        meta = '<meta name="robots" content="noindex">' if u in noindex else ""
        with open(os.path.join(d, "index.html"), "w") as f:
            f.write(f"<html><head>{meta}</head><body>{u}</body></html>")
    with open(os.path.join(site, "sitemap.xml"), "w") as f:
        f.write(sitemap(pages))
    indexnow.write_key(site)
    return site


class Net:
    """Fake web: the live site serves `live` (default: what was built), the API answers `code`."""
    def __init__(self, site, code=200, live=None, key_ok=True, dead=()):
        self.site, self.code, self.live, self.key_ok, self.dead, self.posts = site, code, live, key_ok, set(dead), []

    def __call__(self, url, method="GET", body=None, timeout=20):
        if method == "POST":
            self.posts.append(json.loads(body))
            return (self.code, "") if self.code else (None, "URLError: down")
        path = url.split("?")[0][len(B):]
        if path == f"/{KEY}.txt":
            return (200, KEY) if self.key_ok else (404, "")
        if path == "/sitemap.xml":
            if self.live is not None:
                return 200, sitemap(self.live)
            with open(os.path.join(self.site, "sitemap.xml")) as f:
                return 200, f.read()
        return (404 if url in self.dead else 200), ""


def run(pages, now, state_path, **kw):
    site = make_site(pages, kw.pop("noindex", ()))
    net = Net(site, **kw)
    line = indexnow.send(now, site, state_path, net)
    return line, net, indexnow.load_state(state_path)


def urls(net):
    return sorted(u[len(B):] for p in net.posts for u in p["urlList"])


def main():
    st = os.path.join(tempfile.mkdtemp(), "indexnow", "state.json")
    a, b, h = "/passes/a/", "/roads/b/", "/states/x/"
    lm0 = iso(T0 - timedelta(days=1))
    pages = {"/": lm0, a: lm0, b: lm0, h: None}

    # key file, written by the build, holds only the key
    site = make_site(pages)
    with open(os.path.join(site, f"{KEY}.txt")) as f:
        check("key file body", f.read(), KEY)
    check("key shape", len(KEY) == 32 and all(c in "0123456789abcdef" for c in KEY), True)

    # first run: every sitemap URL once, one POST with host, key and keyLocation
    line, net, s = run(pages, T0, st)
    check("first run sends all", urls(net), sorted(pages))
    check("one POST", len(net.posts), 1)
    check("POST body", {k: net.posts[0][k] for k in ("host", "key", "keyLocation")},
          {"host": "conditionsnow.com", "key": KEY, "keyLocation": f"{B}/{KEY}.txt"})
    check("memory kept", sorted(s["sent"]), sorted(B + u for u in pages))

    # unchanged pages: nothing, no POST
    line, net, s = run(pages, T0 + timedelta(hours=7), st)
    check("unchanged sends nothing", net.posts, [])

    # a real change (newer lastmod) after 6 h: only that page
    p2 = dict(pages, **{a: iso(T0 + timedelta(hours=6, minutes=50))})
    line, net, s = run(p2, T0 + timedelta(hours=7), st)
    check("real change sent", urls(net), [a])

    # a new page: sent at once, even 1 minute after the last ping
    p3 = dict(p2, **{"/passes/new/": iso(T0 + timedelta(hours=7))})
    line, net, s = run(p3, T0 + timedelta(hours=7, minutes=1), st)
    check("new page at once", urls(net), ["/passes/new/"])

    # a change inside 6 h of the page's last ping waits, then goes after 6 h with the newest lastmod
    p4 = dict(p3, **{a: iso(T0 + timedelta(hours=8))})
    line, net, s = run(p4, T0 + timedelta(hours=8, minutes=15), st)
    check("change within 6 h waits", net.posts, [])
    check("waiting counted", "1 changed within 6 h" in line, True)
    line, net, s = run(p4, T0 + timedelta(hours=13), st)
    check("change after 6 h goes", urls(net), [a])
    check("newest lastmod remembered", s["sent"][B + a]["m"], p4[a])

    # a page without lastmod (dates failed) that was already sent: no reason to ping
    check("no lastmod, already sent: nothing", h in urls(net), False)

    # hidden pages are not in the sitemap; a noindex page in the sitemap is still never sent; other hosts never
    st2 = os.path.join(tempfile.mkdtemp(), "s.json")
    p5 = {"/": lm0, "/reports/x/": lm0}
    line, net, s = run(p5, T0, st2, noindex=("/reports/x/",))
    check("noindex never sent", urls(net), ["/"])
    check("other host dropped", indexnow.pick({"https://example.com/a/": lm0}, {}, T0, indexnow.cfg())[0], [])

    # not live yet: key file missing -> nothing; live sitemap older than the build -> that page waits; page 404 -> waits
    st3 = os.path.join(tempfile.mkdtemp(), "s.json")
    line, net, s = run(pages, T0, st3, key_ok=False)
    check("no key file, no POST", (net.posts, s), ([], {}))
    line, net, s = run(pages, T0, st3, live={"/": lm0, a: iso(T0 - timedelta(days=2)), b: lm0})
    check("only pages live as built", urls(net), ["/", b])
    line, net, s = run(pages, T0 + timedelta(minutes=15), st3, dead=(B + h,))
    check("404 page waits", urls(net), [a])

    # API errors: 429/403 stop 24 h, 422 6 h, no answer 1 h; nothing marked sent; nothing POSTed while stopped
    for code, hours in ((429, 24), (403, 24), (422, 6), (None, 1)):
        stx = os.path.join(tempfile.mkdtemp(), "s.json")
        line, net, s = run(pages, T0, stx, code=code)
        check(f"{code}: not marked sent", s["sent"], {})
        check(f"{code}: stop", s["stop"]["until"], iso(T0 + timedelta(hours=hours)))
        if code in (403, 429):
            check(f"{code}: says STOP", "STOP" in line, True)
        line, net, s = run(pages, T0 + timedelta(hours=hours) - timedelta(minutes=1), stx)
        check(f"{code}: paused", (net.posts, "paused" in line), ([], True))
        line, net, s = run(pages, T0 + timedelta(hours=hours), stx)
        check(f"{code}: resumes", urls(net), sorted(pages))

    # 200 a day in all: 250 new pages -> 200 now, the other 50 after 24 h
    st4 = os.path.join(tempfile.mkdtemp(), "s.json")
    big = {f"/p/{i:03d}/": lm0 for i in range(250)}
    line, net, s = run(big, T0, st4)
    check("day cap", len(urls(net)), 200)
    line, net, s = run(big, T0 + timedelta(hours=23), st4)
    check("cap holds 24 h", net.posts, [])
    line, net, s = run(big, T0 + timedelta(hours=24), st4)
    check("rest after 24 h", len(urls(net)), 50)

    # new pages go before changes when the cap binds
    used = {"sent": {B + u: {"t": iso(T0 - timedelta(days=1)), "m": lm0} for u in big},
            "log": [[iso(T0 - timedelta(hours=1)), 199]]}
    changed = {u: iso(T0 - timedelta(hours=2)) for u in big}
    changed["/p/new/"] = iso(T0)
    got, info = indexnow.pick({B + u: x for u, x in changed.items()}, used, T0, indexnow.cfg(), make_site({}))
    check("new first under the cap", (got, info["over"]), ([B + "/p/new/"], 250))

    # a page missing from one build keeps its record (7 days): back next run it is no 'new' page
    st5 = os.path.join(tempfile.mkdtemp(), "s.json")
    run(pages, T0, st5)
    line, net, s = run({k: v for k, v in pages.items() if k != a} | {"/passes/n2/": lm0}, T0 + timedelta(minutes=15), st5)
    check("missing page kept", B + a in s["sent"], True)
    line, net, s = run(pages, T0 + timedelta(minutes=30), st5)
    check("returning page not re-sent", net.posts, [])
    line, net, s = run({"/passes/n3/": lm0}, T0 + timedelta(days=8), st5)
    check("record dropped after 7 days", B + a in s["sent"], False)

    # the page checks stop at their time limit; the rest wait
    ticks = iter(range(0, 1000, 30))
    got = indexnow.live_only([B + u for u in pages], {B + u: x for u, x in pages.items()},
                             {B + u: x for u, x in pages.items()}, lambda u: 200, 60, lambda: next(ticks))
    check("time limit on page checks", len(got), 2)

    # a broken memory file = first run
    bad_path = os.path.join(tempfile.mkdtemp(), "s.json")
    with open(bad_path, "w") as f:
        f.write("{not json")
    check("broken memory", indexnow.load_state(bad_path), {})

    print(f"indexnow: {n - bad}/{n} right")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
