#!/usr/bin/env python3
"""State hub NWS card in a steady order (no network). NWS lists its alerts in a different order from one question to the
next; build() asks again on every build, so two builds of one run (2026-12-24) put 'Southern High Plains: ...' before and
after 'Eastern Glacier ...: ...' in one Winter Weather Advisory on /states/montana/, which can move the page's <lastmod>.
Run after touching state_alerts(), state_alerts_html() or area_words()."""
import os
import sys
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import build_site as b  # noqa: E402

bad = 0


def check(name, got, want):
    global bad
    if got != want:
        bad += 1
        print(f"WRONG {name}: {got!r}, not {want!r}")


now = datetime(2026, 12, 24, 2, 0, tzinfo=timezone.utc)
tz = ZoneInfo("America/Denver")
end = (now + timedelta(hours=30)).isoformat()


def alert(what, ev="Winter Weather Advisory"):
    return {"properties": {"event": ev, "status": "Actual", "messageType": "Alert", "severity": "Moderate", "onset": None,
            "ends": end, "expires": end, "what": what, "height": None, "open_end": False, "backcountry": False}}


A = (alert("Snow. Additional snow accumulations of 2 to 4 inches."),
     [["public", "Southern High Plains"]], ["Rogers Pass"])
B = (alert("Snow and blowing snow. Additional snow accumulations of 1 to 3 inches."),
     [["public", "Eastern Glacier, Western Toole, and Central Pondera"], ["public", "Northern High Plains"]],
     ["Kings Hill Pass", "Flesher Pass"])
C = (alert("Snow. Additional snow accumulations of 2 to 4 inches."),  # the same text again, another office's zones
     [["public", "Gallatin Valley"]], ["Bozeman Pass"])
W = (alert("Heavy snow. Total snow accumulations of 8 to 14 inches.", "Winter Storm Warning"),
     [["public", "Lolo Pass"]], ["Lookout Pass"])


def page(order):
    b.STATE_NWS["MT"] = {"alerts": [(f, list(a), list(p)) for f, a, p in order], "old": None, "zones": 50,
                         "counties": False, "county_names": set()}
    return b.state_alerts_html("MT", now, tz)


one = page([A, B, C, W])
for order in ([B, A, C, W], [W, C, B, A], [C, W, A, B], [B, W, C, A]):
    check(f"same card for order {[x[0]['properties']['what'][:12] for x in order]}", page(order), one)

card, line = one
check("warning first", card.index("Winter Storm Warning") < card.index("Winter Weather Advisory"), True)
check("both advisory texts quoted once each", (card.count("2 to 4 inches"), card.count("1 to 3 inches")), (1, 1))
check("texts by their areas: Eastern Glacier's before Gallatin's", card.index("1 to 3 inches") < card.index("2 to 4 inches"), True)
check("places by name", card.index("Bozeman Pass") < card.index("Flesher Pass") < card.index("Kings Hill Pass") < card.index("Rogers Pass"), True)
check("top line", "Winter Storm Warning until 1 AM Fri, and 1 more." in line, True)

print(f"state_alerts_order: {'all right' if not bad else f'{bad} wrong'}")
sys.exit(1 if bad else 0)
