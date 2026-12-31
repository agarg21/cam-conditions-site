"""Q48 search box on the full state camera pages (ALLCAMS_JS in build_site.py), run in headless Chromium on a small
made-up list (no network). Street + cross-street number ('bangerter 7000'), a route kind the state does not use
('sr 101' where only US 101 exists: said so, then US 101), and a route number never matching a longer number
('sr 2' is not SR 20), and agency shorthand typed into the box ('POE', 'RWIS') finding the rows we spell out
('port of entry', 'weather station'; Q48 P3 2026-12-31), only when the typed letters match nothing. Skips (exit 0, says so) when Python Playwright is not installed."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import build_site as b  # noqa: E402

try:
    from playwright.sync_api import sync_playwright
except ImportError:  # CI without a browser: the string checks in tests/ut_cams.py still run
    print("skip: Python Playwright not installed")
    sys.exit(0)

FAILS = 0


def check(got, want, what):
    global FAILS
    ok = got == want
    FAILS += not ok
    print(("ok   " if ok else "FAIL ") + what + ("" if ok else f"\n     got  {got!r}\n     want {want!r}"))


ROUTES = {
    "I-5": [("S 38th St (MP 132)", "near Tacoma"), ("Main St (MP 279)", "near Lehi")],
    "US 2": [("Big Windy (MP 63)", "near Skykomish"), ("Coles Corner (MP 84.5)", "near Leavenworth")],
    "US 101": [("Astoria-Megler Bridge (MP 0.5)", "near Long Beach")],
    "SR 20": [("Winthrop - Rader Rd (MP 192.5)", "")],
    "SR 207": [("Lake Wenatchee (MP 4)", "near Leavenworth")],
    "SR 154": [("Bangerter Hwy at 7000 S, NB", "near West Jordan"), ("Bangerter Hwy at 7100 S", "near West Jordan"),
               ("Bangerter Hwy at 17000 S", "near Bluffdale")],
    "SR 48": [("7000 S at 1300 W", "near West Jordan")],
    "I-90": [("Tinkham Road (MP 45.2)", "near North Bend", "Snoqualmie Pass")],
    "US 12": [("7th St (MP 3)", "near Aberdeen")],
    "I-84": [("North of the port of entry, NB (MP 4.5)", "near St. George"), ("Off-ramp at 10600 S / SR-151, NB (MP 293.62)", "near South Jordan")],
    "SR 30": [("Portable weather station 4", "near Logan")],
}


def page(routes=None):
    folds = ""
    for r, rows in (routes or ROUTES).items():
        lis = "".join(f'<li><a class="allcams__cam" href="https://example.invalid/{abs(hash(x[0]))}.jpg">{x[0]}</a>'
                      f'{f"""<span class="allcams__where">{x[1]}</span>""" if x[1] else ""}'
                      f'{f"""<span class="allcams__ours">Copied every 15 minutes on <a href="/p/">{x[2]}</a></span>""" if len(x) > 2 else ""}</li>'
                      for x in rows)
        folds += (f'<details class="fold allcams__route" id="all-{r.lower().replace(" ", "-")}" data-r="{r}">'
                  f'<summary>{r}</summary><ul class="allcams__list">{lis}</ul></details>')
    return ('<!doctype html><html><body><div class="allcams__find" hidden data-agency="WSDOT" data-credit="Credit." '
            'data-nomatch="No camera matches." data-narrow="Narrow it."><input id="allcams-q" type="search">'
            '<p id="allcams-said"></p><ul id="allcams-res"></ul></div>'
            f'<section class="allcams">{folds}</section>{b.ALLCAMS_JS}</body></html>')


def ask(pg, q):
    pg.fill("#allcams-q", q)
    pg.wait_for_timeout(250)
    names = pg.eval_on_selector_all("#allcams-res > li a.allcams__cam", "ls => ls.map(a => a.textContent)")
    return pg.inner_text("#allcams-said"), names


with sync_playwright() as p:
    br = p.chromium.launch()
    pg = br.new_page()
    errs = []
    pg.on("pageerror", lambda ex: errs.append(str(ex)))
    pg.set_content(page())
    said, names = ask(pg, "bangerter 7000")
    check(names, ["Bangerter Hwy at 7000 S, NB"], "'bangerter 7000': street + cross-street number (not 17000, not 7100)")
    said, names = ask(pg, "7000 s")
    check(sorted(names), ["7000 S at 1300 W", "Bangerter Hwy at 7000 S, NB"], "'7000 s': text, whole number only")
    said, names = ask(pg, "sr 101")
    check(names, ["Astoria-Megler Bridge (MP 0.5)"], "'sr 101' with only US 101: US 101's cameras")
    check(said.startswith("No SR 101 on this list; showing US 101. 1 camera matches"), True, "'sr 101' says it shows US 101")
    said, names = ask(pg, "sr 2")
    check(names, ["Big Windy (MP 63)", "Coles Corner (MP 84.5)"], "'sr 2': US 2 only, never SR 20 or SR 207")
    check(said.startswith("No SR 2 on this list; showing US 2."), True, "'sr 2' says it shows US 2")
    said, names = ask(pg, "us 2")
    check((said, names), ("2 cameras match.", ["Big Windy (MP 63)", "Coles Corner (MP 84.5)"]), "'us 2': no 'No ...' note")
    said, names = ask(pg, "5 tacoma")
    check(names, ["S 38th St (MP 132)"], "'5 tacoma': route + town as before")
    said, names = ask(pg, "20")
    check(names, ["Winthrop - Rader Rd (MP 192.5)"], "'20': SR 20 only")
    said, names = ask(pg, "i 154")
    check((said, names), ("No I-154 on this list; showing SR 154. 3 cameras match.",
                          ["Bangerter Hwy at 7000 S, NB", "Bangerter Hwy at 7100 S", "Bangerter Hwy at 17000 S"]),
          "'i 154': the kind falls back too, and says so")
    said, names = ask(pg, "hwy 999")
    check((said, names), ("No camera matches.", []), "'hwy 999': no match message")
    said, names = ask(pg, "leavenworth")
    check(sorted(names), ["Coles Corner (MP 84.5)", "Lake Wenatchee (MP 4)"], "a town as before")
    said, names = ask(pg, "15 snoqualmie")
    check(names, [], "'15 snoqualmie': never our own 'Copied every 15 minutes' words")
    said, names = ask(pg, "2 north bend")
    check(names, [], "'2 north bend': never the '.2' of a milepost")
    said, names = ask(pg, "snoqualmie")
    check(names, ["Tinkham Road (MP 45.2)"], "our page name still searchable")
    said, names = ask(pg, "th st")
    check(sorted(names), ["7th St (MP 3)", "S 38th St (MP 132)"], "'th st': letters still match inside a word ('7th')")
    said, names = ask(pg, "15")
    check(names, [], "'15' (no route 15 here): never our own 'Copied every 15 minutes' words")
    said, names = ask(pg, "minutes")
    check(names, [], "'minutes': our 'Copied every ...' line is not camera text")
    said, names = ask(pg, "sr 101 long beach")
    check((said, names), ("No SR 101 on this list; showing US 101. 1 camera matches.", ["Astoria-Megler Bridge (MP 0.5)"]),
          "'sr 101 long beach': the kind falls back with a town too, and says so")
    said, names = ask(pg, "us 12 aberdeen")
    check((said, names), ("1 camera matches.", ["7th St (MP 3)"]), "'us 12 aberdeen': right kind, no note")
    said, names = ask(pg, "i 154 west jordan")
    check(said.startswith("No I-154 on this list; showing SR 154. 2 cameras match."), True, "'i 154 west jordan': note names SR 154")
    said, names = ask(pg, "bangerter 7100")
    check((said, names), ("1 camera matches.", ["Bangerter Hwy at 7100 S"]), "'bangerter 7100': a bare number gets no route note")
    said, names = ask(pg, "sr 101 sr 101 long beach")
    check(said, "No SR 101 on this list; showing US 101. 1 camera matches.", "the same swapped route is said once")
    said, names = ask(pg, "poe")
    check((said, names), ("Showing \u2018port of entry\u2019 for POE. 1 camera matches.", ["North of the port of entry, NB (MP 4.5)"]),
          "'poe': UDOT's shorthand finds the row we spell out, and says so")
    said, names = ask(pg, "i 84 poe")
    check((said, names), ("Showing \u2018port of entry\u2019 for POE. 1 camera matches.", ["North of the port of entry, NB (MP 4.5)"]),
          "'i 84 poe': route + shorthand")
    said, names = ask(pg, "RWIS")
    check((said, names), ("Showing \u2018weather station\u2019 for RWIS. 1 camera matches.", ["Portable weather station 4"]),
          "'RWIS': weather station rows")
    said, names = ask(pg, "ofr 10600")
    check((said, names), ("Showing \u2018off-ramp\u2019 for OFR. 1 camera matches.", ["Off-ramp at 10600 S / SR-151, NB (MP 293.62)"]),
          "'ofr 10600': Caltrans's off-ramp shorthand + a number")
    said, names = ask(pg, "poe logan")
    check((said, names), ("No camera matches.", []), "'poe logan': shorthand spelled out, still no match, no note")
    said, names = ask(pg, "port of entry")
    check((said, names), ("1 camera matches.", ["North of the port of entry, NB (MP 4.5)"]), "the words themselves: no note")
    said, names = ask(pg, "constructor")
    check((said, names), ("No camera matches.", []), "'constructor': no shorthand lookup on the object's own keys (no page error)")
    pg.set_content(page({**ROUTES, "SR 900": [("Poe Rd (MP 9)", "near Everett")]}))
    said, names = ask(pg, "poe")
    check((said, names), ("1 camera matches.", ["Poe Rd (MP 9)"]), "'poe' that a row's own words match: that row, never the shorthand")
    check(errs, [], "no page errors")
    br.close()

print("\nall ok" if not FAILS else f"\n{FAILS} FAILED")
sys.exit(1 if FAILS else 0)
