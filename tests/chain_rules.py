#!/usr/bin/env python3
"""config/chain-rules.json on pass pages (no network). Every state entry and every pass entry has a read date and official https
sources; a pass with its own entry (the Cottonwood Canyons' Class 3 traction law, 2026-12-25) shows it instead of its state's
section; Utah's other passes keep the statewide rule; a {lead, items} rule is a line with its own short list. Run after touching
rules_html(), rule_li() or config/chain-rules.json."""
import json
import os
import sys
from datetime import date

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import build_site as b  # noqa: E402

with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "config", "chain-rules.json")) as f:
    RULES = json.load(f)
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "config", "passes.json")) as f:
    SLUGS = {p["slug"]: p["state"] for p in json.load(f)["ready"]}

bad = 0
n = 0


def check(name, ok):
    global bad, n
    n += 1
    if not ok:
        bad += 1
        print(f"WRONG {name}")


entries = [(k, v) for k, v in RULES.items() if not k.startswith("_") and k != "passes"]
entries += [(k, v) for k, v in RULES.get("passes", {}).items() if not k.startswith("_") and not isinstance(v, str)]
for k, v in RULES.get("passes", {}).items():
    if isinstance(v, str) and not k.startswith("_"):
        check(f"{k}: alias to an entry", isinstance(RULES["passes"].get(v), dict))
for k, v in entries:
    check(f"{k}: read date", date.fromisoformat(v["checked"]) <= date.today())
    check(f"{k}: sources", v["sources"] and all(u.startswith("https://") for _, u in v["sources"]))
    check(f"{k}: rules", v["rules"] and all(isinstance(r, str) or (r.get("lead") and r.get("items")) for r in v["rules"]))
for slug in RULES.get("passes", {}):
    if not slug.startswith("_"):
        check(f"{slug}: a live pass", slug in SLUGS)

lcc = b.rules_html("UT", RULES, "little-cottonwood-canyon")
check("LCC: own title", "<h2>Cottonwood Canyons traction law</h2>" in lcc)
check("LCC: not the statewide section", "Utah chain and traction tire rules" not in lcc)
check("LCC: links UDOT's Cottonwood page", 'href="https://cottonwoodcanyons.udot.utah.gov/traction-law/"' in lcc)
check("LCC: 5/32 in a nested list", "need one of these:<ul><li>" in lcc and "5/32 inch" in lcc)
check("LCC: own 'today' line", "The canyon beacons" in lcc and "The signs on the road and the official report" not in lcc)
check("BCC: same section", "Cottonwood Canyons traction law" in b.rules_html("UT", RULES, "big-cottonwood-canyon"))
parleys = b.rules_html("UT", RULES, "parleys-canyon")
check("LCC: enforcement as UDOT says it", "Police may check vehicles whenever the rules are in effect" in lcc)
check("Parleys: statewide Utah rule", "<h2>Utah chain and traction tire rules</h2>" in parleys and "5/32" not in parleys)
check("Donner: California unchanged", "<h2>California chain and traction tire rules</h2>" in b.rules_html("CA", RULES, "donner-pass"))
check("no slug: state section", "Utah chain and traction tire rules" in b.rules_html("UT", RULES))
check("no entry: nothing", b.rules_html("MT", RULES, "kings-hill-pass") == "")
print(f"{n - bad}/{n} right")
sys.exit(1 if bad else 0)
