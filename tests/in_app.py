#!/usr/bin/env python3
"""The coarse in-app browser tag on page_view (owner 2026-12-26, 'how can direct be 101 real?'; no network, needs node).
Links opened inside Facebook, Instagram, Reddit, LINE, Snapchat, the Google app or WhatsApp often reach us without a referrer,
so GA files them as Direct. The tag sends only the app's name (or 'none') as in_app, never the user agent.
Run after touching IN_APPS, in_app_js() or analytics_tag()."""
import json
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import build_site as b  # noqa: E402

UAS = {  # sample user agents of each app's own browser (shapes as the apps publish them), then plain browsers
    "facebook": "Mozilla/5.0 (iPhone; CPU iPhone OS 17_1 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Mobile/15E148 [FBAN/FBIOS;FBAV/440.0.0.31.105;FBBV/1]",
    "facebook ": "Mozilla/5.0 (Linux; Android 14; Pixel 7; wv) AppleWebKit/537.36 (KHTML, like Gecko) Version/4.0 Chrome/120.0 Mobile Safari/537.36 [FB_IAB/FB4A;FBAV/445.0.0.34.118;]",
    "instagram": "Mozilla/5.0 (iPhone; CPU iPhone OS 17_1 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Mobile/15E148 Instagram 307.0.2.17.104 (iPhone14,5; iOS 17_1; en_US; FBAV/1)",
    "reddit": "Mozilla/5.0 (iPhone) Mobile/15E148 Reddit/Version 2023.45.0/Build 1234/iOS Version 17.1",
    "line": "Mozilla/5.0 (iPhone) AppleWebKit/605.1.15 Mobile/15E148 Safari Line/13.20.0",
    "snapchat": "Mozilla/5.0 (iPhone) Mobile/15E148 Snapchat/12.60.0.38 (like Safari/8617.1.17.10.9)",
    "google_app": "Mozilla/5.0 (iPhone) AppleWebKit/605.1.15 (KHTML, like Gecko) GSA/290.0.584960245 Mobile/15E148 Safari/604.1",
    "whatsapp": "Mozilla/5.0 (Linux; Android 13) Chrome/120 Mobile Safari/537.36 WhatsApp/2.23",
    "none": "Mozilla/5.0 (iPhone; CPU iPhone OS 17_1 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.1 Mobile/15E148 Safari/604.1",
    "none ": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36",
    "none  ": "SomeTool Pipeline/1.0 Online/2",
    "none   ": "",
}


def main():
    tag = b.analytics_tag("/passes/snoqualmie-pass/")
    m = re.search(r'window\.CN_APP=(.*?);gtag\("js"', tag)
    assert m, "the tag sets window.CN_APP before gtag js"
    assert 'gtag("config","G-GX6CFY3E89",{in_app:window.CN_APP})' in tag, "in_app rides the config (page_view)"
    assert "userAgent" not in tag.split("gtag(\"js\"")[1], "the user agent itself is never sent"
    script = ("const f=new Function('navigator','return '+%s);const u=%s;"
              "console.log(JSON.stringify(Object.fromEntries(Object.entries(u).map(([k,v])=>[k,f({userAgent:v})]))));"
              "console.log(JSON.stringify(f({})));") % (json.dumps(m.group(1)), json.dumps(UAS))
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout.splitlines()
    got = json.loads(out[0])
    bad = {k: v for k, v in got.items() if v != k.strip()}
    assert not bad, bad
    assert json.loads(out[1]) == "none", "no user agent -> none"
    print(f"in_app: {len(got) + 1} user agents right")


if __name__ == "__main__":
    main()
