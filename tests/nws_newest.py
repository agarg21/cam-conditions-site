#!/usr/bin/env python3
"""scripts/nws.py: an older NWS forecast never replaces a newer one, whatever order NWS's servers answer in (no network: the
answers are made up). Run after touching refresh(), _fetch() or newer()."""
import os
import sys
import tempfile
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
import nws  # noqa: E402

PT = (47.4245, -121.4116)
NOW = datetime.now(timezone.utc).replace(microsecond=0)
EVENING, MORNING = ((NOW - timedelta(hours=h)).isoformat() for h in (9, 1))


def main():
    nws.DIR = tempfile.mkdtemp()
    nws.REUSE = {p: timedelta(seconds=-1) for p in nws.REUSE}  # every refresh() asks again
    bad = n = 0

    def run(made, name):
        """One refresh in which NWS answers with the forecast made at `made`; what the pages then get."""
        def get(url, timeout):
            if "/alerts/" in url:
                return {"features": [{"properties": {"event": f"{name} Advisory", "status": "Actual", "ends": None}}]}
            if "/points/" in url:
                return {"properties": {"forecastGridData": "https://x/grid", "forecast": "https://x/forecast"}}
            if url.endswith("/grid"):
                return {"properties": {"updateTime": made, "elevation": {"value": 900}, "temperature": {"values": [name]}}}
            return {"properties": {"updateTime": made, "periods": [{"name": name, "endTime": (NOW + timedelta(hours=5)).isoformat()}]}}
        nws._get = get
        nws.refresh([PT])
        b = nws.bundle(*PT)
        return b["grid"]["temperature"]["values"][0], b["periods"][0]["name"], b["alerts"][0]["properties"]["event"], b["old"]

    for what, made, name, want in (
            ("first answer", EVENING, "a", ("a", "a", "a Advisory", {})),
            ("newer forecast", MORNING, "b", ("b", "b", "b Advisory", {})),
            ("the older one again: not used; alerts always new", EVENING, "c", ("b", "b", "c Advisory", {})),
            ("same issue, asked again", MORNING, "d", ("d", "d", "d Advisory", {})),
            ("a time still to come is taken", (NOW + timedelta(hours=9)).isoformat(), "e", ("e", "e", "e Advisory", {})),
            ("and does not block the next", MORNING, "f", ("f", "f", "f Advisory", {}))):
        n += 1
        got = run(made, name)
        if got != want:
            bad += 1
            print(f"WRONG {what}: {got} != {want}")
    # the words are new, the numbers come from an old copy twice, then from a server that has the new ones
    nws.DIR, asked = tempfile.mkdtemp(), []
    run(MORNING, "x")
    inner = nws._get

    def lagging(url, timeout):
        a = inner(url, timeout)
        if url.endswith("/grid"):
            asked.append(1)
            if len(asked) < 3:
                a["properties"].update(updateTime=EVENING, temperature={"values": ["old"]})
        return a
    nws.DIR, nws._get = tempfile.mkdtemp(), lagging
    nws.refresh([PT])
    n += 1
    if (got := (nws.bundle(*PT)["grid"]["temperature"]["values"][0], len(asked))) != ("x", 3):
        bad += 1
        print(f"WRONG numbers behind the words: {got}")
    print(f"{n - bad}/{n} right")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
