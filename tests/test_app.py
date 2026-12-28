"""Union Arena Vault in a real browser, with made-up card data (harness.py): every screen opens without an error; finding
a card however its number is typed, by name, anime, color, rarity and version; adding a copy; a card's page; a master set
with its parallels, Action Point cards, their foils and what goes with it; checklists from rules; sorting and filtering;
moving copies; the binder rearranged; placeholders; opening a box and a starter deck; the market; a deck pasted in and
its rules; tournament decks; the themes all readable; phone and Duo sizes; and the Google sign-in page.
Run: cd tests && python -m unittest discover
"""
import unittest
import urllib.parse

from harness import site, open_app, launch, sync_playwright

ITEM = "Object.assign({id: 'i%s', pid: %s, ed: '%s', cond: 'NM', qty: %s, paid: null, place: '%s', stock: false, note: '', added: '2026-12-0%s'}, %s)"


def item(pid, qty=1, ed="Foil", place="Binder A", n=1, more="{}"):
    return ITEM % (str(pid) + ed + str(n), pid, ed, qty, place, n, more)


MASTER = "{id: 'blc', kind: 'set', setId: 100, code: 'UE01BT', name: 'BLEACH: Thousand-Year Blood War', stars: true, aps: true, foils: true, extras: [], extra: [], skip: [], added: '2026-12-01'}"


@unittest.skipIf(sync_playwright is None, "Playwright isn't installed")
class App(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.url, cls.stop = site()
        cls.pw = sync_playwright().start()
        cls.browser = launch(cls.pw)

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.pw.stop()
        cls.stop()

    def open(self, items=(), lists=(), decks=(), hash=None, **kw):
        ctx, page, errs = open_app(self.browser, self.url, **kw)
        self.addCleanup(ctx.close)
        self.addCleanup(lambda: self.assertEqual(errs, []))
        for store, recs in (("items", items), ("lists", lists), ("decks", decks)):
            if recs:
                page.evaluate("() => { window.uav.store.put('%s', [%s]); }" % (store, ",".join(recs)))
        if hash:
            self.go(page, hash)
        return page

    def go(self, page, hash):
        page.evaluate("h => { location.hash = '#/' + h; }", hash)
        page.wait_for_timeout(250)

    def search(self, page, q):
        return page.evaluate("async q => (await window.uav.data.search(q)).items.map(p => p.id)", q)

    def text(self, page, sel="main"):
        return " ".join(page.inner_text(sel).split())

    # ---------- every screen ----------
    def test_every_screen_opens(self):
        page = self.open(items=[item(1001, 2), item(1010, 1, "Normal")], lists=[MASTER])
        for tab in ["cards", "sets", "set/blc", "print/blc", "decks/mine", "decks/latest", "market", "market/103", "hunt", "shop", "add", "scans", "settings", "appearance", "new-set/set", "new-set/custom",
                    "insights", "insights/movers", "insights/grading", "insights/openings", "spares", "show", "wrapped/2026", "card/1001", "card/1008", "card/1010", "card/1402"]:
            self.go(page, tab)
            self.assertGreater(len(page.inner_text("#app").strip()), 20, tab)
            # (nothing left of the games the app came from)
            for word in ("Yu-Gi", "Magic:", "Commander", "Scryfall", "1st Edition", "Field center", "undefined", "NaN", "[object"):
                self.assertNotIn(word, page.inner_text("#app"), "%s on %s" % (word, tab))
        self.assertEqual(page.title(), "Union Arena Vault")

    def test_nothing_wider_than_the_screen(self):
        for w, h in ((390, 844), (461, 678), (957, 673), (1440, 900)):
            page = self.open(items=[item(1001, 2), item(1303, 1, n=2)], lists=[MASTER], width=w, height=h)
            for tab in ["cards", "sets", "set/blc", "decks/latest", "market", "market/100", "hunt", "shop", "add", "settings", "appearance", "new-set/set", "new-set/custom", "card/1003", "card/1010"]:
                self.go(page, tab)
                self.assertLessEqual(page.evaluate("Math.max(document.documentElement.scrollWidth, document.querySelector('.shell').scrollWidth)"), w, "%s at %d" % (tab, w))
                big = page.evaluate("[...document.querySelectorAll('svg.ico')].filter(s => s.getBoundingClientRect().width > 64).length")
                self.assertEqual(big, 0, "an icon stretched on %s at %d" % (tab, w))

    # ---------- finding cards ----------
    def test_finding_by_number(self):
        page = self.open()
        for q in ["UE01BT/BLC-1-085", "BLC-1-085", "blc 1 85", "blc1-085", "blc 1-85", "ue01bt 85", "blc 85", "85 blc", "hitsugaya 85", "UE01BT BLC-1-085"]:
            self.assertEqual(self.search(page, q)[:3], [1001, 1002, 1003], q)
        self.assertEqual(self.search(page, "UEPR/BLC-1-085")[0], 1101, "the promo first, when it's the one asked for")
        self.assertEqual(self.search(page, "blc-1-ap01")[:2], [1008, 1009])
        self.assertEqual(self.search(page, "ue22bt ap03")[0], 1305)
        self.assertEqual(self.search(page, "yyh-ap01"), [1503])

    def test_finding_by_words(self):
        page = self.open()
        self.assertEqual(self.search(page, "hitsugaya sr**"), [1003])
        self.assertEqual(self.search(page, "hitsugaya sr★"), [1002])
        self.assertEqual(set(self.search(page, "toshiro hitsugaya")), {1001, 1002, 1003, 1004, 1101})
        self.assertEqual(self.search(page, "hitsugaya winner"), [1101], "only the printing that says so")
        self.assertEqual(self.search(page, "serial numbered"), [1009])
        self.assertEqual(self.search(page, "chainsaw purple event")[0], 1304)
        self.assertEqual(self.search(page, "attack titan"), [1502])
        self.assertEqual(self.search(page, "action point koenma"), [1503])
        sets = page.evaluate("async () => (await window.uav.data.search('bleach')).sets.map(s => s.code)")
        self.assertEqual(set(sets), {"UEX08BT", "UE01BT", "UE01BT RE", "UE01ST"})

    def test_a_printing(self):
        page = self.open()
        p = page.evaluate("async () => (await window.uav.data.products([1003]))[0]")
        self.assertEqual((p["number"], p["code"], p["short"], p["rarity"], p["stars"], p["color"], p["type"], p["titleName"]),
                         ("UE01BT/BLC-1-085", "BLC-1-085", "085", "SR★★", 2, "Green", "Character", "BLEACH: Thousand-Year Blood War"))
        self.assertEqual(p["prices"]["Foil"]["m"], 252)
        names = page.evaluate("""async () => { const N = await import('./js/numbers.js'); return ['Toshiro Hitsugaya (085) (SR**)', 'Eren Jaeger (Attack Titan) (092) (Winner)', 'Action Point Card (AP01) (Koenma)', 'Tomura Shigaraki (P-002) (R*)', 'Reze (Release Event Winner)'].map(n => [N.cleanName(n), N.versionOf(n)]); }""")
        self.assertEqual(names, [["Toshiro Hitsugaya", ""], ["Eren Jaeger (Attack Titan)", "Winner"], ["Action Point Card (Koenma)", ""], ["Tomura Shigaraki", ""], ["Reze", "Release Event Winner"]])

    def test_adding_a_card(self):
        page = self.open(hash="add")
        page.fill("input[type=search]", "blc 1 85")
        page.locator(".tile", has_text="SR★★").click()
        page.wait_for_selector(".sheet")
        self.assertIn("UE01BT/BLC-1-085", self.text(page, ".sheet"))
        page.locator(".sheet button", has_text="Add to collection").click()
        got = page.evaluate("window.uav.store.db.items.map(x => [x.pid, x.ed, x.qty])")
        self.assertEqual(got, [[1003, "Foil", 1]])
        self.go(page, "cards")
        self.assertIn("$252.00", self.text(page, ".worth"))

    def test_card_page(self):
        page = self.open(hash="card/1002")
        page.wait_for_selector(".slab-code")
        self.assertEqual(self.text(page, ".slab-name"), "Toshiro Hitsugaya")
        self.assertIn("UE01BT/BLC-1-085 · SR★", self.text(page, ".slab-code"))
        main = self.text(page)
        self.assertIn("Green · Character · Super Rare, one star", main)
        self.assertIn("Parallels and other printings", main)
        self.assertIn("SR · Winner", main)
        self.assertEqual(page.get_attribute("a:has-text('TCGplayer')", "href"), "https://www.tcgplayer.com/product/1002")
        # (an Action Point card has two finishes to choose between)
        self.go(page, "card/1008")
        page.locator(".seg .chip", has_text="Foil").click()
        self.assertEqual(self.text(page, ".price-big"), "$6.00")

    # ---------- master sets and checklists ----------
    def test_master_set(self):
        page = self.open(items=[item(1001), item(1008, 1, "Normal"), item(1005, 1, "Normal")], hash="new-set/set")
        self.assertIn("6 sets from 2 anime and games", self.text(page))
        heads = [t.strip() for t in page.locator(".set-year-h").all_inner_texts()]
        self.assertEqual(heads, ["BLEACH: Thousand-Year Blood War", "CHAINSAW MAN", "Every anime"])
        page.fill("input[type=search]", "ue01bt")
        page.locator(".row", has_text="BLEACH: Thousand-Year Blood War").filter(has_not_text="Release Event").first.click()
        page.wait_for_selector(".pocket")
        # (9 printings, and the Action Point card's foil: a plain one doesn't fill the foil's pocket)
        self.assertIn("3 of 10", self.text(page, ".worth"))
        tags = [" ".join(t.split()) for t in page.locator(".pocket .pocket-tag").all_inner_texts()]
        self.assertEqual([t.split(" $")[0] for t in tags], ["084 U", "085 SR", "085 SR★", "085 SR★★", "089 C", "096 C", "099 R", "AP01 AP", "AP01 AP Foil", "AP01 AP★"])
        def of(n):
            page.wait_for_function("n => document.querySelector('.worth').innerText.includes('of ' + n)", arg=n)
        chip = lambda t: page.locator(".seg .chip", has_text=t).first.click()
        chip("Foil Action Points"); of(9)
        chip("Parallels"); of(7)
        chip("Action Points"); of(5)
        chip("Release Event cards"); of(7)
        chip("Starter deck"); of(8)
        self.assertEqual(page.evaluate("(({stars, aps, foils, extras}) => [stars, aps, foils, extras])(window.uav.store.db.lists[0])"), [False, False, False, [101, 102]])
        self.go(page, "hunt/missing")
        self.assertIn("BLEACH", self.text(page))

    def test_checklists_from_rules(self):
        page = self.open()
        rules = lambda r: page.evaluate("async r => (await window.uav.data.ruleCards(r)).items.map(p => p.id)", r)
        self.assertEqual(set(rules({"rarities": ["SR★★", "SR★★★"]})), {1003, 1303})
        self.assertEqual(set(rules({"numbers": "BLC-1-084-089"})), {1001, 1002, 1003, 1004, 1005, 1101, 1102})
        self.assertEqual(set(rules({"numbers": "UE01BT/BLC-1-085, CSM-1-AP03"})), {1001, 1002, 1003, 1101, 1305})
        self.assertEqual(set(rules({"words": "winner"})), {1101, 1501, 1502})
        self.assertEqual(set(rules({"titles": ["CSM"], "colors": ["Purple"]})), {1301, 1302, 1304, 1501})
        self.go(page, "new-set/custom")
        page.locator(".chip", has_text="Every Union Rare").click()
        page.wait_for_function("document.querySelector('.rules-found') && document.querySelector('.rules-found').innerText.includes('1 printing')")
        page.locator("button", has_text="Make the checklist").click()
        page.wait_for_selector(".pocket")
        self.assertIn("Every UR.", self.text(page))
        self.assertIn("0 of 1", self.text(page, ".worth"))

    def test_the_binder_your_way(self):
        page = self.open(lists=[MASTER], hash="set/blc")
        page.wait_for_selector(".pocket")
        page.click("[aria-label='Binder layout']")
        page.locator(".sheet button", has_text="Arrange").first.click()
        # (tap a pocket, then the pocket it goes in)
        page.locator(".pocket").nth(4).click()
        page.locator(".pocket").nth(0).click()
        self.assertEqual(page.evaluate("window.uav.store.db.lists[0].layout.slice(0, 2)"), [1005, 1004])
        # (an Action Point card to decorate with: this set's first, any anime's to find)
        page.click("[aria-label='Add pack art or an empty spot']")
        page.locator(".hold-add button, .arrange-bar button", has_text="Action Point").first.click()
        page.wait_for_selector("#pointTitle")
        page.wait_for_selector(".pack-pick .pocket")
        page.fill(".sheet input[type=search]", "koenma")
        page.wait_for_function("document.querySelectorAll('.pack-pick .pocket').length === 1")
        page.locator(".pack-pick .pocket").click()
        page.locator(".pocket").nth(0).click()
        keys = page.evaluate("window.uav.store.db.lists[0].layout.map(String)")
        self.assertTrue(keys[0].startswith("point:1503:"), keys[:3])
        self.assertIn("Koenma", self.text(page, ".pocket-point"))

    def test_flipping_through_it(self):
        page = self.open(lists=[MASTER.replace("added:", "view: 'flip', added:")], items=[item(1001)], hash="set/blc", width=957, height=673)
        page.wait_for_selector(".flip-nav")
        page.locator(".pocket").nth(1).click()
        page.wait_for_selector(".zoom")
        self.assertIn("BLC-1-085", self.text(page, ".zoom"))
        page.click(".zoom [aria-label='Next pocket']")
        self.assertIn("SR★", self.text(page, ".zoom"))

    def test_placeholders(self):
        page = self.open(lists=[MASTER], hash="print/blc")
        page.wait_for_selector(".ph-cell .ph-code")
        self.assertIn("10 placeholders on 2 sheets", self.text(page, ".ph-tools >> nth=1"))
        self.assertEqual(page.locator(".ph-code").first.inner_text(), "UE01BT/BLC-1-084")
        self.assertEqual([t for t in page.locator(".ph-rarity").all_inner_texts()][2:4], ["SR★", "SR★★"])

    # ---------- your cards ----------
    def test_sorting_and_filtering(self):
        page = self.open(items=[item(1001), item(1301, 3), item(1303, 1), item(1008, 1, "Normal")], hash="cards")
        order = lambda: page.locator(".cards .tile-sub").all_inner_texts()
        self.assertEqual([t.split(" · ")[0] for t in order()], ["CSM-1-092", "BLC-1-085", "BLC-1-AP01", "CSM-1-006"])
        page.locator("button", has_text="Sort:").click()
        page.locator(".sort-row", has_text="Color").click()
        page.locator(".sheet button", has_text="Done").click()
        self.assertEqual([t.split("\n")[0].strip() for t in page.locator(".cards-group-h, .fold-h, .group-h").all_inner_texts()][:4] or ["?"], ["Green", "Yellow", "Purple", "Action Points"])
        page.locator("button", has_text="Filter").first.click()
        page.locator(".filter-sheet .chip", has_text="CHAINSAW MAN").click()
        page.locator(".filter-foot .btn-ink").click()
        self.assertEqual(len(order()), 2)
        self.assertEqual(page.evaluate("window.uav.store.db.settings.cardsFilter"), {"title": ["CHAINSAW MAN"]})

    def test_moving_copies(self):
        page = self.open(items=[item(1001, 4)], hash="card/1001")
        page.locator(".copies-move").click()
        page.click(".move-sheet [aria-label='One fewer']")
        page.select_option(".move-sheet select", "\u0000new")
        page.fill(".move-sheet [aria-label='New place']", "Deck box")
        page.locator(".move-sheet .btn-ink").click()
        self.assertEqual(sorted(page.evaluate("window.uav.store.db.items.map(x => [x.place, x.qty])")), [["Binder A", 1], ["Deck box", 3]])

    # ---------- opening boxes ----------
    def test_opening_a_box(self):
        page = self.open(items=[item(1010, 1, "Normal", "Shelf", more="{id: 'box', paid: 160}")], hash="card/1010?copy=box")
        page.locator("button", has_text="Open it").click()
        page.wait_for_selector(".sheet .btn-ink:not([disabled])")
        self.assertEqual(page.input_value("[aria-label='Packs in it']"), "16")
        self.assertEqual(page.input_value("[aria-label='Cards in a pack']"), "12")
        self.assertIn("the usual for Union Arena", self.text(page, ".sheet"))
        page.fill("[aria-label='Cards in a pack']", "2")
        page.locator(".sheet .btn-ink").click()
        page.wait_for_selector(".open-worth")
        def pull(q, sub):
            page.fill("input[aria-label='Find a card you pulled']", q)
            page.locator(".pull-found .row", has_text=sub).first.click()
        pull("85", "SR★★")
        pull("89", "BLC-1-089")
        self.assertIn("Pack 2", self.text(page, ".pack-now"))     # (full: on to the next by itself)
        page.locator(".chip", has_text="Next one's a foil Action Point").click()
        pull("ap01", "BLC-1-AP01")
        page.locator("button", has_text="Done opening").click()
        page.wait_for_function("window.uav.store.db.breaks[0].done")
        got = {(x[0], x[1]): x[2] for x in page.evaluate("window.uav.store.db.items.map(x => [x.pid, x.ed, x.qty])")}
        self.assertEqual(got, {(1003, "Foil"): 1, (1005, "Normal"): 1, (1008, "Foil"): 1, (1011, "Normal"): 14}, "the pulls, and the packs not opened")

    def test_opening_a_starter_deck(self):
        page = self.open(items=[item(1202, 1, "Normal", "Shelf", more="{id: 'st'}")], hash="card/1202?copy=st")
        page.locator("button", has_text="Open it").click()
        page.wait_for_selector(".sheet .btn-ink:not([disabled])")
        self.assertEqual((page.input_value("[aria-label='Packs in it']"), page.input_value("[aria-label='Cards in a deck']")), ("0", "53"))

    # ---------- the market ----------
    def test_market(self):
        page = self.open(hash="market")
        page.wait_for_selector(".market-row")
        self.assertIn("UE22BT CHAINSAW MAN Jul 31, 2026 · Box $120.00 $2,637.57", self.text(page))
        page.fill("input[type=search]", "bleach")
        self.assertEqual(page.locator(".market-row").count(), 1)
        self.go(page, "market/100")
        page.wait_for_selector(".chase-row")
        text = self.text(page)
        self.assertIn("Booster Box $178.00", text)
        self.assertIn("Case 16 booster boxes $2,848.00", text)
        self.assertIn("1 Action Point Card BLC-1-AP01 · AP★ $900.00", text)

    # ---------- decks ----------
    LIST = "Characters (10)\n4 UE22BT/CSM-1-006 Denji\n4x CSM-1-003\nUE22BT_CSM-1-027 2x\n3 Kon\n2 Denji\n1 CSM-1-999\n3 CSM-1-AP03"

    def test_a_pasted_deck(self):
        page = self.open(items=[item(1301, 3), item(1501, 1, n=2)], hash="decks/mine")
        page.locator("button", has_text="Paste a deck").first.click()
        page.fill("textarea.deck-paste", self.LIST)
        page.wait_for_function("document.querySelector('.sheet').innerText.includes('Read as')")
        self.assertIn("Read as Purple · CHAINSAW MAN · 13 cards + 3 Action Points, and 2 lines not found.", self.text(page, ".sheet"))
        page.locator(".sheet button", has_text="Add the deck").click()
        page.wait_for_selector(".deck-have")
        self.assertEqual(page.evaluate("window.uav.store.db.decks[0].name"), "Purple CHAINSAW MAN")
        self.assertIn("4 of 16 cards are yours", self.text(page, ".deck-have"))      # (a Winner promo counts for its card)
        unread = self.text(page, ".deck-unknown >> nth=0")
        self.assertIn("2 cards have that name", unread)
        self.assertIn("No card has the number CSM-1-999", unread)
        self.assertIn("Need 1 more (you have 3 of 4)", self.text(page))
        page.locator("button", has_text="Add what's missing to your want list").click()
        self.assertEqual(page.evaluate("window.uav.store.db.wants.length"), 5)
        self.go(page, "card/1301")
        page.wait_for_selector(".in-deck-row")
        self.assertIn("Purple CHAINSAW MAN ×4", self.text(page))

    def test_a_decks_rules(self):
        page = self.open()
        notes = page.evaluate("async t => (await window.uav.data.listDeck(t, [])).notes", "5 BLC-1-085\n4 CSM-1-006\n4 BLC-1-AP01")
        self.assertEqual(len(notes), 4)
        self.assertIn("5 copies of Toshiro Hitsugaya (BLC-1-085): a deck can have 4", notes)
        self.assertIn("Cards from 2 titles (BLC, CSM): a deck's cards all come from one", notes)
        self.assertIn("9 cards: a deck has exactly 50", notes)

    def test_reading_lists(self):
        page = self.open()
        read = lambda t: page.evaluate("async t => (await import('./js/decklist.js')).parseList(t).map(x => [x.key || x.name, x.n])", t)
        e = "eva-1-20"
        for t in ("4 UE15BT/EVA-1-020", "4x EVA-1-020 Rei Ayanami", "UE15BT_EVA-1-020 4x", "EVA-1-020 x4", "Rei Ayanami (EVA-1-020) ×4", "Rei Ayanami 4 EVA-1-020", "4\tUE15BT/EVA-1-020\tRei"):
            self.assertEqual(read(t), [[e, 4]], t)
        self.assertEqual(read("UE15BT_EVA-1-020 4x UE15BT_EVA-1-023 2x Total: 50 cards"), [[e, 4], ["eva-1-23", 2]])
        self.assertEqual(read("4x EVA-1-020 2x EVA-1-021"), [[e, 4], ["eva-1-21", 2]])
        self.assertEqual(read("4 Kaiju No. 8 KJ8-1-054"), [["kj8-1-54", 4]])
        self.assertEqual(read("Characters (37)\nTotal: 50 cards\n// a note\n\n2 Some Name"), [["Some Name", 2]])

    def test_tournament_decks(self):
        page = self.open(hash="decks/latest")
        page.wait_for_selector(".latest-row")
        self.assertEqual(page.locator(".latest-row").count(), 2)
        self.assertEqual(page.get_attribute(".latest-row a", "href"), "https://unionarenadecklists.com/decklists/kenpachi-zaraki-green/tournament-1st-1.html")
        self.assertTrue(page.get_attribute(".deck-bandai a", "href").startswith("https://www.unionarena-tcg.com/na/decks/"))
        page.locator(".chip", has_text="Purple").click()
        self.assertEqual(page.locator(".latest-row").count(), 1)
        page.locator(".latest-row button").click()
        self.assertEqual(page.input_value(".sheet input.input"), "Denji, 2nd, Harbor Games Weekly")

    # ---------- looks, keys, sign-in ----------
    def test_every_theme_reads(self):
        page = self.open()
        bad = page.evaluate("""() => { const L = window.uav.looks, bad = [], c = L.contrast;
          for (const t of L.THEMES) for (const dark of [false, true]) { const p = L.palette(t, dark);
            for (const [what, got, min] of [['ink', c(p.ink, p.case), 7], ['page', c(p.ink, p.acrylic), 7], ['ink-2', c(p.ink2, p.case), 4.5], ['ink-3', c(p.ink3, p.case), 4.5], ['ink-3 page', c(p.ink3, p.acrylic), 4.5],
              ['accent', c(p.accent, p.case), 4.5], ['on accent', c(p.onAccent, p.accent), 4.5], ['gain', c(p.gain, p.case), 4.5], ['loss', c(p.loss, p.case), 4.5]]) if (got < min) bad.push([t.id, dark, what, got]); }
          return bad; }""")
        self.assertEqual(bad, [])
        self.go(page, "appearance")
        page.locator(".look-swatch", has_text="Purple").first.click()
        self.assertEqual(page.evaluate("JSON.parse(localStorage.getItem('uav.look')).id || JSON.parse(localStorage.getItem('uav.look')).look || JSON.stringify(JSON.parse(localStorage.getItem('uav.look')))").count("purple"), 1)

    def test_the_page_stays_still(self):
        page = self.open(items=[item(1001 + i % 9, 1, "Foil", "Box %d" % i, 1, "{id: 'c%d'}" % i) for i in range(90)], width=461, height=678, hash="cards")
        page.evaluate("document.querySelector('.shell').scrollTo(0, 900)")
        page.wait_for_timeout(200)
        bar = page.evaluate("(() => { const r = document.querySelector('.tabbar').getBoundingClientRect(); return [scrollY, Math.round(r.bottom), innerHeight]; })()")
        self.assertEqual(bar[0], 0)
        self.assertEqual(bar[1], bar[2])

    def test_pricecharting_key_from_card_vault(self):
        ctx = self.browser.new_context()
        self.addCleanup(ctx.close)
        page = ctx.new_page()
        page.route("https://tcgplayer-cdn.tcgplayer.com/**", lambda r: r.abort())
        page.goto(self.url + "manifest.webmanifest")
        page.evaluate("localStorage.setItem('cvn.pcKey', 'abc123')")
        page.goto(self.url)
        page.wait_for_function("window.uav && window.uav.data.info.ready")
        self.assertEqual(page.evaluate("localStorage.getItem('uav.pcKey')"), "abc123")
        # (removed here: it stays removed, and Card Vault keeps its own)
        page.evaluate("async () => (await import('./js/pricecharting.js')).setPcKey('')")
        page.reload()
        page.wait_for_function("window.uav && window.uav.data.info.ready")
        self.assertEqual(page.evaluate("[localStorage.getItem('uav.pcKey'), localStorage.getItem('cvn.pcKey')]"), [None, "abc123"])

    def test_matching_pricecharting(self):
        page = self.open()
        got = page.evaluate("""async () => { const {matchItem} = await import('./js/pricecharting.js'); const [a, b, ap] = await window.uav.data.products([1001, 1003, 1008]);
          const items = [{id: 1, 'console-name': 'Union Arena Bleach', 'product-name': 'Toshiro Hitsugaya #BLC-1-085'}, {id: 2, 'console-name': 'Union Arena Bleach', 'product-name': 'Toshiro Hitsugaya [SR**] #BLC-1-085'},
            {id: 3, 'console-name': 'Bleach TCG', 'product-name': 'Toshiro #BLC-1-085'}, {id: 4, 'console-name': 'Union Arena Bleach', 'product-name': 'Action Point [Foil] #BLC-1-AP01'}, {id: 5, 'console-name': 'Union Arena Bleach', 'product-name': 'Action Point #BLC-1-AP01'}];
          return [matchItem(items, a, 'Foil'), matchItem(items, b, 'Foil'), matchItem(items, ap, 'Foil'), matchItem(items, ap, 'Normal'), matchItem(items.slice(2, 3), a, 'Foil')].map(x => x && x.id); }""")
        self.assertEqual(got, [1, 2, 4, 5, None])

    def test_own_google_sign_in_page(self):
        ctx = self.browser.new_context()
        self.addCleanup(ctx.close)
        page = ctx.new_page()
        page.goto(self.url + "manifest.webmanifest")
        page.evaluate("localStorage.setItem('uav.gdriveState', 's1'); localStorage.setItem('uav.gdrivePending', 'resume')")
        # (the app, open in another window, is told: this app's own message, not one the other vaults listen for)
        app = ctx.new_page()
        app.goto(self.url + "manifest.webmanifest")
        app.evaluate("() => { window.heard = []; for (const n of ['unionarenavault-google', 'mtgvault-google', 'cardvault-google']) { const c = new BroadcastChannel(n); c.onmessage = e => heard.push([n, e.data.ok]); } }")
        page.goto(self.url + "oauth.html#access_token=tok123&expires_in=3600&state=s1")
        page.wait_for_url(self.url, timeout=10000)
        app.wait_for_function("heard.length > 0")
        self.assertEqual(app.evaluate("heard"), [["unionarenavault-google", True]])
        self.assertEqual(page.evaluate("JSON.parse(localStorage.getItem('uav.gdriveToken')).token"), "tok123")
        # (one that didn't come from here on this device isn't kept)
        page.evaluate("localStorage.removeItem('uav.gdriveToken'); localStorage.setItem('uav.gdriveState', 's2')")
        page.goto(self.url + "oauth.html#access_token=evil&expires_in=3600&state=nope")
        page.wait_for_timeout(500)
        self.assertIsNone(page.evaluate("localStorage.getItem('uav.gdriveToken')"))
        page.goto(self.url)
        page.wait_for_function("window.uav && window.uav.sync")
        self.assertIn("redirect_uri=" + urllib.parse.quote(self.url + "oauth.html", safe=""), page.evaluate("window.uav.sync.signInAddress()"))

    def test_every_file_is_kept_offline(self):
        """sw.js's list has every file the app loads, and no others."""
        import os
        import re
        from harness import ROOT
        with open(os.path.join(ROOT, "sw.js"), encoding="utf-8") as f:
            listed = set(re.findall(r'"(js/[^"]+\.js)"', f.read()))
        there = {os.path.relpath(os.path.join(d, n), ROOT).replace(os.sep, "/") for d, _, ns in os.walk(os.path.join(ROOT, "js")) for n in ns}
        self.assertEqual(listed, there)


if __name__ == "__main__":
    unittest.main()
