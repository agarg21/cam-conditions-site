#!/usr/bin/env python3
"""Idaho 511 refusing our runners (Q34, OWNER D37 reply 2026-12-24: ITD asked us to poll less; no network). After REFUSED_STOP
403s in a row from 511.idaho.gov, its other cameras are not asked this run and keep a 403 (pages say 'refusing our requests',
D37b copies as before), are not asked again in the second round, and other servers are untouched. A run where Idaho serves, or
mixes a 403 with images, asks every camera. Run after touching collect.camera(), Hosts or in_turn()."""
import os
import sys
import tempfile
import urllib.error

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import collect as c  # noqa: E402
import build_site as b  # noqa: E402

ID = "https://511.idaho.gov/map/Cctv/{}"
CA = "https://cwwp2.dot.ca.gov/data/d3/cctv/image/x{}/x.jpg"


def run(urls, refuse):
    asked = []

    def fetch(url, **k):
        asked.append(url)
        if refuse(url):
            raise urllib.error.HTTPError(url, 403, "Forbidden", {}, None)
        return 200, b"img", "image/jpeg"
    c.fetch, c.image_problem, c.photo_hash, c.last_modified = fetch, lambda body, url: None, lambda body, url: "h", lambda u: None
    out = tempfile.mkdtemp()
    os.makedirs(os.path.join(out, "p"))
    recs = [{"pass": "p", "cam": i, "title": f"cam {i}", "url": u} for i, u in enumerate(urls)]
    hosts = c.Hosts()
    later = c.in_turn(recs, lambda r: c.camera(r, out, hosts), gap=0, sleep=lambda s: None)
    return asked, recs, later, hosts


fails = 0


def check(name, ok):
    global fails
    print(("ok   " if ok else "FAIL ") + name)
    fails += not ok


idaho = [ID.format(n) for n in range(10)]
cal = [CA.format(n) for n in range(5)]

asked, recs, later, hosts = run(idaho + cal, lambda u: "idaho" in u)
check("all refused: 3 Idaho asked", sum("idaho" in u for u in asked) == c.REFUSED_STOP)
check("all refused: every Caltrans camera asked", sum("dot.ca.gov" in u for u in asked) == 5)
idr = [r for r in recs if "idaho" in r["url"]]
check("all refused: every Idaho record keeps an HTTP 403", all("HTTP Error 403" in r.get("error", "") and not r["saved"] for r in idr))
check("all refused: none is 'no answer' (pages would say 'did not answer')", not any(r.get("no_answer") for r in idr))
check("all refused: none goes to the second round", later == [])
check("all refused: build sees each as refused, not unanswered", all(b.refused_host(r) and not b.unanswered(r) for r in idr))
check("all refused: host report counts 7 not asked", hosts.of(ID.format(0))["skip"] == 7)
check("all refused: page note says refusing", "refusing our requests" in b.no_cams_html({"cams": idr}, "p"))

asked, recs, later, _ = run(idaho, lambda u: False)
check("Idaho serving: all 10 asked and saved", len(asked) == 10 and all(r["saved"] for r in recs))

asked, recs, _, _ = run(idaho, lambda u: u.endswith("/1") or u.endswith("/3") or u.endswith("/5"))
check("403s not in a row: all 10 asked", len(asked) == 10)

asked, recs, _, _ = run(idaho, lambda u: int(u.rsplit("/", 1)[1]) >= 4)
check("served then refused: 4 saved + 3 refused asked, 3 not asked", len(asked) == 7
      and sum(r["saved"] for r in recs) == 4 and sum("not asked this run" in r.get("error", "") for r in recs) == 3)

asked, recs, _, _ = run(cal * 2, lambda u: True)
check("other servers: a Caltrans 403 never stops the rest", len(asked) == 10)

print(f"{fails} failed" if fails else "all right")
sys.exit(1 if fails else 0)
