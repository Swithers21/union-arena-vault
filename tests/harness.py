"""Union Arena Vault in a real browser, with made-up card data: a copy of the app served on a free port, with
catalog.json and prices.json built by tools/build_data.py from a made-up TCGplayer file, and tournament decks in
decks.json's layout. (The cards' numbers are laid out as real ones are; the prices are made up.)
"""
import functools
import http.server
import json
import os
import shutil
import sys
import tempfile
import threading

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "tools"))
import build_data  # noqa: E402
import build_decks  # noqa: E402

try:
    from playwright.sync_api import sync_playwright
except ImportError:  # (the data builders' tests don't need a browser)
    sync_playwright = None

GROUPS = [[100, "UE01BT: BLEACH: Thousand-Year Blood War", "UE01BT", "2024-10-04"], [101, "UE01BT: BLEACH: Thousand-Year Blood War Release Event Cards", "UE01BT_RE", "2024-09-27"],
          [102, "UE01ST: BLEACH: Thousand-Year Blood War Starter Deck", "UE01ST", "2024-09-27"], [103, "UE22BT: CHAINSAW MAN", "UE22BT", "2026-07-31"],
          [104, "UEX08BT: BLEACH: Thousand-Year Blood War Vol.3", "UEX08BT", "2026-11-13"], [105, "Union Arena Promotion Cards", "UEPR", "2024-08-01"]]
RARITIES = ["C", "U", "R", "SR", "SR*", "SR**", "SR***", "AP", "AP*", "UR", ""]
C, U, R, SR, S1, S2, S3, AP, APS, UR, NONE = range(11)
SUBTYPES = ["Normal", "Foil"]


def price(m, low=None, d7=None, ed=0):
    return [ed, m, low if low is not None else m, m, d7 if d7 is not None else m, m]


def foil(m, low=None, d7=None):
    return price(m, low, d7, 1)


# [productId, group index, name, number, rarity index, prices, (sealed 1 or 0, no photo 1)]
PRODUCTS = [
    [1001, 0, "Toshiro Hitsugaya (085)", "UE01BT/BLC-1-085", SR, foil(9.5, 8, 10)],
    [1002, 0, "Toshiro Hitsugaya (085) (SR*)", "UE01BT/BLC-1-085", S1, foil(33)],
    [1003, 0, "Toshiro Hitsugaya (085) (SR**)", "UE01BT/BLC-1-085", S2, foil(252)],
    [1004, 0, "Toshiro Hitsugaya (084)", "UE01BT/BLC-1-084", U, price(0.2)],
    [1005, 0, "Rangiku Matsumoto", "UE01BT/BLC-1-089", C, price(0.1)],
    [1006, 0, "Bankai", "UE01BT/BLC-1-096", C, price(0.15)],
    [1007, 0, "Soul Society", "UE01BT/BLC-1-099", R, foil(0.3)],
    [1008, 0, "Action Point Card (AP01)", "UE01BT/BLC-1-AP01", AP, price(0.4) + foil(6)],
    [1009, 0, "Action Point Card (AP01*) (Serial Numbered)", "UE01BT/BLC-1-AP01*", APS, foil(900)],
    [1010, 0, "BLEACH: Thousand-Year Blood War Booster Box", "", NONE, price(178, 170, 170), 1],
    [1011, 0, "BLEACH: Thousand-Year Blood War Booster Pack", "", NONE, price(11), 1],
    [1101, 1, "Toshiro Hitsugaya (085) (Winner)", "UEPR/BLC-1-085", SR, foil(40)],
    [1102, 1, "Rangiku Matsumoto", "UE01BT/BLC-1-089", C, price(2)],
    [1201, 2, "Ichigo Kurosaki (110)", "UE01ST/BLC-1-110", R, price(1.5)],
    [1202, 2, "BLEACH: Thousand-Year Blood War Starter Deck", "", NONE, price(9.3), 1],
    [1301, 3, "Denji (006)", "UE22BT/CSM-1-006", R, foil(0.15)],
    [1302, 3, "Denji (003)", "UE22BT/CSM-1-003", C, price(0.11)],
    [1303, 3, "Makima (092) (SR***)", "UE22BT/CSM-1-092", S3, foil(2637.57)],
    [1304, 3, "Kon", "UE22BT/CSM-1-077", U, price(0.12)],
    [1305, 3, "Action Point Card (AP03) (Reze)", "UE22BT/CSM-1-AP03", AP, price(0.5)],
    [1306, 3, "CHAINSAW MAN Booster Box", "", NONE, price(120), 1],
    [1401, 4, "Kenpachi Zaraki (067)", "UEX08BT/BLC-4-067", SR, foil(12)],
    [1402, 4, "Shunsui Kyoraku (068)", "UEX08BT/BLC-4-068", SR, []],
    [1501, 5, "Reze (Release Event Winner)", "UEPR/CSM-1-027", C, foil(39)],
    [1502, 5, "Eren Jaeger (Attack Titan) (092) (Winner)", "UEPR/AOT-1-092", UR, foil(112)],
    [1503, 5, "Action Point Card (AP01) (Koenma)", "UEPR/YYH-AP01", AP, price(0.23) + foil(0.63)],
]
DETAILS = {"1001": ["Character", "Green"], "1002": ["Character", "Green"], "1003": ["Character", "Green"], "1004": ["Character", "Green"], "1005": ["Character", "Green"], "1006": ["Event", "Green"],
           "1007": ["Site", "Green"], "1008": ["Action Point", ""], "1101": ["Character", ""], "1102": ["Character", "Green"], "1201": ["Character", "Purple"], "1301": ["Character", "Purple"],
           "1302": ["Character", "Purple"], "1303": ["Character", "Yellow"], "1304": ["Event", "Purple"], "1401": ["Character", "Green"], "1402": ["Character", "Green"], "1501": ["Character", "Purple"],
           "1502": ["Character", "Green"]}


def tcg_data(products=PRODUCTS, groups=GROUPS):
    return {"format": 1, "generated": "2026-12-01T22:00:00Z", "history": {"d1": "2026-11-30", "d7": "2026-11-24", "d30": "2026-11-01"},
            "groups": groups, "rarities": RARITIES, "subtypes": SUBTYPES, "details": DETAILS, "products": products}


LATEST = [{"name": "Kenpachi Zaraki", "color": "Green", "place": 1, "event": "Harbor Games Weekly", "date": "2026-11-30", "url": "https://unionarenadecklists.com/decklists/kenpachi-zaraki-green/tournament-1st-1.html"},
          {"name": "Denji", "color": "Purple", "place": 2, "event": "Harbor Games Weekly", "date": "2026-11-30", "url": "https://unionarenadecklists.com/decklists/denji-purple/tournament-2nd-2.html"}]


def site(products=PRODUCTS, groups=GROUPS, decks=LATEST):
    """A copy of the app with the made-up data, served on a free port. Returns (url, stop)."""
    root = tempfile.mkdtemp(prefix="uav-")
    app = os.path.join(root, "union-arena-vault")
    shutil.copytree(ROOT, app, ignore=shutil.ignore_patterns("data", "tests", "tools", ".git", ".github", "work", "out", "_site", "__pycache__"))
    data = os.path.join(app, "data")
    catalog, prices = build_data.build(tcg_data(products, groups))
    build_data.write(data, catalog, prices)
    if decks is not None:
        build_decks.write(data, decks, "2026-12-01T22:10:00+00:00")
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass
    handler = functools.partial(Quiet, directory=root)
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()

    def stop():
        srv.shutdown()
        shutil.rmtree(root, ignore_errors=True)
    return "http://127.0.0.1:%d/union-arena-vault/" % srv.server_address[1], stop


def launch(pw):
    """The test browser (or, where Playwright's own isn't there, the Chrome that is)."""
    try:
        return pw.chromium.launch()
    except Exception:
        return pw.chromium.launch(channel="chrome")


def open_app(browser, url, width=673, height=957, errors=None, **kw):
    ctx = browser.new_context(viewport={"width": width, "height": height}, **kw)
    page = ctx.new_page()
    errs = errors if errors is not None else []
    page.on("pageerror", lambda e: errs.append(str(e)))
    # (TCGplayer's pictures aren't fetched in the tests, and nothing is asked of anyone)
    for host in ("tcgplayer-cdn.tcgplayer.com", "www.pricecharting.com", "www.googleapis.com", "accounts.google.com"):
        page.route("https://%s/**" % host, lambda r: r.abort())
    page.goto(url)
    page.wait_for_function("window.uav && window.uav.data.info.ready && window.uav.store.db.loaded", timeout=20000)
    return ctx, page, errs
