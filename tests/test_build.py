"""The nightly data builders, on made-up data: card numbers and the card each one is, colors and types, set names and
their titles, what goes with a set, the order sets come in; what TCGplayer's products are read as; the newest
tournament decks from the feed.  Run: cd tests && python -m unittest discover
"""
import json
import os
import shutil
import tempfile
import unittest
from datetime import date

from harness import build_data, build_decks, tcg_data, GROUPS
import update_tcgcsv


class CardNumbers(unittest.TestCase):
    def test_numbers(self):
        n = build_data.card_number
        self.assertEqual(n("UE01BT/BLC-1-085"), "UE01BT/BLC-1-085")
        self.assertEqual(n(" ue01bt/blc-1-085 "), "UE01BT/BLC-1-085")
        self.assertEqual(n("UEX08BT/BLC-4-AP01*"), "UEX08BT/BLC-4-AP01")
        self.assertEqual(n("UEPRSLG-1-018"), "UEPR/SLG-1-018", "the slash TCGplayer left out")
        self.assertEqual(n("UEPR/2026-AP04"), "UEPR/2026-AP04")
        self.assertEqual(n(""), "")

    def test_which_card(self):
        k = build_data.card_key
        self.assertEqual(k("UE01BT/BLC-1-085"), k("UEPR/BLC-1-085"), "a promo is the same card")
        self.assertNotEqual(k("UE01BT/BLC-1-085"), k("UEX01BT/BLC-2-085"))
        self.assertNotEqual(k("UE01BT/BLC-1-001"), k("UE01BT/BLC-1-AP01"))
        self.assertEqual(k("UE25BT/MHA-P-003"), ("MHA", "P", "", 3))
        self.assertEqual(k("UEPR/YYH-AP01"), ("YYH", "", "AP", 1))
        self.assertIsNone(k("Booster Box"))

    def test_names(self):
        self.assertEqual(build_data.set_name("UE22BT: CHAINSAW MAN"), "CHAINSAW MAN")
        self.assertEqual(build_data.set_name("Union Arena Promotion Cards"), "Union Arena Promotion Cards")
        self.assertEqual(build_data.set_code("UE22BT_RE", ""), "UE22BT RE")
        self.assertEqual(build_data.set_code("", "UE26BT: GURREN LAGANN"), "UE26BT", "from its name, where TCGplayer gives none")
        t = build_data.title_name
        self.assertEqual(t("UEX08BT: BLEACH: Thousand-Year Blood War Vol.3"), "BLEACH: Thousand-Year Blood War")
        self.assertEqual(t("UEX07BT: Attack on Titan Vol. 2"), "Attack on Titan")
        self.assertEqual(t("UE25BT: My Hero Academia Special Booster"), "My Hero Academia")
        self.assertEqual(t("UE24BT: Re:ZERO -Starting Life in Another World-"), "Re:ZERO -Starting Life in Another World-")


class Catalog(unittest.TestCase):
    def setUp(self):
        self.cat, self.prices = build_data.build(tcg_data())
        self.c = self.cat["cards"]
        self.row = {pid: i for i, pid in enumerate(self.c["id"])}

    def get(self, pid, col):
        return self.c[col][self.row[pid]]

    def test_printings(self):
        self.assertEqual(self.cat["rarities"][self.get(1003, "rar")], "SR★★")
        self.assertEqual([self.get(p, "kind") & 3 for p in (1001, 1008, 1009, 1010, 1503)], [0, 2, 2, 1, 2])
        self.assertEqual(self.get(1009, "num"), "UE01BT/BLC-1-AP01")
        self.assertEqual(self.get(1010, "num"), "")
        color = lambda p: self.cat["colors"][self.get(p, "color")]
        self.assertEqual(color(1003), "Green")
        self.assertEqual(color(1101), "Green", "one with no color yet: its card's other printings say")
        self.assertEqual(color(1008), "", "an Action Point card has none")
        self.assertEqual(self.cat["types"][self.get(1006, "type")], "Event")
        self.assertEqual(self.prices["editions"], ["Normal", "Foil"])

    def test_sets(self):
        sets = {s[2]: s for s in self.cat["sets"]}
        codes = [s[2] for s in self.cat["sets"]]
        self.assertEqual(codes[:2], ["UEX08BT", "UE22BT"], "newest first")
        self.assertEqual(codes[-1], "UEPR", "the promos, added to all the time, last")
        self.assertEqual(sets["UEPR"][3], "")
        self.assertEqual(sets["UE01BT"][1], "BLEACH: Thousand-Year Blood War")
        self.assertEqual((sets["UE01BT"][4], sets["UE01BT"][5]), (9, 2))
        self.assertEqual([sets[k][6] for k in ("UE01BT", "UE01BT RE", "UE22BT", "UEPR")], ["BLC", "BLC", "CSM", ""])
        self.assertEqual(self.cat["titles"], {"BLC": "BLEACH: Thousand-Year Blood War", "CSM": "CHAINSAW MAN"})

    def test_what_goes_with_a_set(self):
        self.assertEqual(self.cat["extras"], {"100": [101, 102]}, "its Release Event cards, then its starter deck")
        g = GROUPS + [[110, "UE10BT: Attack on Titan", "UE10BT", "2025-08-29"], [111, "UE10DC: Bleach Advanced Deck", "UE10DC", "2026-11-06"], [112, "UE01ST: BLEACH Super Pre-Release Starter Deck", "UE01ST_PRE", "2024-08-23"]]
        links = build_data.links(g, ["BLC", "BLC", "BLC", "CSM", "BLC", "", "AOT", "BLC", "BLC"])
        self.assertNotIn("110", links, "a Bleach deck numbered like an Attack on Titan set isn't its")
        self.assertEqual(links["102"], [112])

    def test_written_files(self):
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d)
        v = build_data.write(d, self.cat, self.prices)
        with open(os.path.join(d, "version.json")) as f:
            self.assertEqual(json.load(f), v)
        build_decks.write(d, [], "2026-12-01T00:00:00+00:00")
        again = build_data.write(d, self.cat, self.prices)
        self.assertIn("decks", again, "the decks stay when the prices are written again")
        self.assertEqual(again["catalog"], v["catalog"])


class Products(unittest.TestCase):
    def ext(self, **k):
        return [{"name": a, "value": b} for a, b in k.items()]

    def test_what_tcgplayer_says(self):
        rows = update_tcgcsv.compact_products([
            {"productId": 5, "name": "Denji (006)", "extendedData": self.ext(Rarity="R", Number="UE22BT/CSM-1-006", CardType="Character", ActivationEnergy="Purple", GeneratedEnergy="P")},
            {"productId": 6, "name": "Two colors", "imageCount": 0, "extendedData": self.ext(Rarity="U", Number="UE22BT/CSM-1-050", CardType="Character", ActivationEnergy="Red;Purple")},
            {"productId": 7, "name": "Makes energy", "extendedData": self.ext(Rarity="C", Number="UE22BT/CSM-1-051", CardType="Character", GeneratedEnergy="YY")},
            {"productId": 8, "name": "CHAINSAW MAN Booster Box", "extendedData": self.ext(Description="A box")}, {"productId": 9, "name": ""}])
        self.assertEqual(rows, [[5, "Denji (006)", "UE22BT/CSM-1-006", "R", "Character", "Purple", 0, 0], [6, "Two colors", "UE22BT/CSM-1-050", "U", "Character", "Red", 0, 1],
                                [7, "Makes energy", "UE22BT/CSM-1-051", "C", "Character", "Yellow", 0, 0], [8, "CHAINSAW MAN Booster Box", "", "", "", "", 1, 0]])

    def test_the_whole_night(self):
        """update_tcgcsv.py against a pretend TCGCSV, twice: the prices, then how they moved."""
        import http.server
        import threading
        day = {"stamp": "2026-12-01T20:05:00+0000", "price": 10}
        group = {"groupId": 24642, "name": "UE22BT: CHAINSAW MAN", "abbreviation": "UE22BT", "publishedOn": "2026-07-31T00:00:00", "modifiedOn": "x"}
        asked = []

        class H(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                asked.append(self.path)
                out = {"/last-updated.txt": day["stamp"], "/tcgplayer/81/groups": {"results": [group]},
                       "/tcgplayer/81/24642/products": {"results": [{"productId": 5, "name": "Denji (006)", "extendedData": [{"name": "Rarity", "value": "SR*"}, {"name": "Number", "value": "UE22BT/CSM-1-006"}]}]},
                       "/tcgplayer/81/24642/prices": {"results": [{"productId": 5, "subTypeName": "Foil", "marketPrice": day["price"], "lowPrice": 8}]}}.get(self.path)
                body = (out if isinstance(out, str) else json.dumps(out)).encode()
                self.send_response(200 if out else 404)
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *a):
                pass
        srv = http.server.HTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.shutdown)
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d)
        old = update_tcgcsv.BASE_URL, update_tcgcsv.PAUSE_SECONDS, update_tcgcsv.say
        self.addCleanup(lambda: [setattr(update_tcgcsv, k, v) for k, v in zip(("BASE_URL", "PAUSE_SECONDS", "say"), old)])
        update_tcgcsv.BASE_URL, update_tcgcsv.PAUSE_SECONDS, update_tcgcsv.say = "http://127.0.0.1:%d" % srv.server_address[1], 0, lambda *a: None
        self.assertEqual(update_tcgcsv.main(["x", d]), 0)
        day.update(stamp="2026-12-02T20:05:00+0000", price=12)
        self.assertEqual(update_tcgcsv.main(["x", d]), 0)
        with open(os.path.join(d, "tcgplayer-data.json"), encoding="utf-8") as f:
            data = json.load(f)
        self.assertEqual(data["products"][0][5][:4], [0, 12, 8, 10], "today's price, the lowest listing, and yesterday's")
        self.assertEqual(asked.count("/tcgplayer/81/24642/products"), 1, "a set's list isn't fetched again until it changes")
        cat, _ = build_data.build(data)
        self.assertEqual(cat["rarities"][cat["cards"]["rar"][0]], "SR★")


FEED = """<?xml version="1.0"?><rss version="2.0"><channel><title>Lists</title>
<item><title>Kenpachi Zaraki (Green)</title><link>https://unionarenadecklists.com/decklists/kenpachi-zaraki-green/tournament-1st-bleach-9.html</link><pubDate>Wed, 16 Dec 2026 00:00:00 +0000</pubDate><description>Tournament list from BCM 12/15, submitted by Somebody.</description></item>
<item><title>Denji (Purple)</title><link>https://unionarenadecklists.com/decklists/denji-purple/tournament-12th-csm-3.html</link><pubDate>Tue, 15 Dec 2026 00:00:00 +0000</pubDate><description>&lt;p&gt;Tournament list from Harbor Games Weekly by Player77.&lt;/p&gt;</description></item>
<item><title>Red Hood (Purple)</title><link>https://unionarenadecklists.com/decklists/red-hood-purple/exburst-snow.html</link><pubDate>Wed, 16 Dec 2026 00:00:00 +0000</pubDate><description>Community list</description></item>
<item><title>Elsewhere (Red)</title><link>https://example.com/tournament-1st-x.html</link><pubDate>Wed, 16 Dec 2026 00:00:00 +0000</pubDate><description>Tournament list from Nowhere</description></item>
</channel></rss>""".encode()


class Decks(unittest.TestCase):
    def test_the_feed(self):
        got = build_decks.read_feed(FEED)
        self.assertEqual([(d["name"], d["color"], d["place"], d["event"], d["date"]) for d in got],
                         [("Kenpachi Zaraki", "Green", 1, "BCM 12/15", "2026-12-16"), ("Denji", "Purple", 12, "Harbor Games Weekly", "2026-12-15")])
        self.assertNotIn("Somebody", json.dumps(got), "players' names are left out")
        self.assertNotIn("Player77", json.dumps(got))
        with self.assertRaises(ValueError):
            build_decks.read_feed(b'<?xml version="1.0"?><!DOCTYPE x [<!ENTITY a "b">]><rss/>')

    def test_the_front_page(self):
        row = lambda href, text: '<li><a class="r" href="%s"><img alt="Mirko Union Arena decklist"><i>%s list</i><span><b>%s</b></a> <a href="/go/tcgplayer/1.html">TCGplayer</a></li>' % (href, "event" if "/event-" in href else "tournament", text)
        page = "<html><ul>" + "".join([
            row("/decklists/mirko-red/tournament-3rd-mha-1.html", "Mirko (Red)</b><span>tournament list · Bear Cave CCG Local · Somebody · 2026-12-26</span></span><time>2026-12-26</time>"),
            row("/decklists/eren-jaeger-attack-titan-red/event-1st-aot-2.html", "Eren Jaeger (Attack Titan) (Red)</b><span>event list · Hotkei Weekly | 12/23/26 · [X] Player77 · 2026-12-23</span></span>"),
            row("/decklists/rem-blue/contender-consensus.html", "Rem (Blue)</b><span>consensus 50 · 2026-12-27 · 2026-12-27</span></span>"),
            row("https://example.com/decklists/x-red/tournament-1st-3.html", "X (Red)</b><span>tournament list · Nowhere · Somebody · 2026-12-26</span></span>")]) + "</ul></html>"
        got = build_decks.read_front(page)
        self.assertEqual([(d["name"], d["color"], d["place"], d["event"], d["date"], d["url"]) for d in got], [
            ("Mirko", "Red", 3, "Bear Cave CCG Local", "2026-12-26", build_decks.SITE + "decklists/mirko-red/tournament-3rd-mha-1.html"),
            ("Eren Jaeger (Attack Titan)", "Red", 1, "Hotkei Weekly | 12/23/26", "2026-12-23", build_decks.SITE + "decklists/eren-jaeger-attack-titan-red/event-1st-aot-2.html")])
        self.assertNotIn("Player77", json.dumps(got))
        # (the same deck there twice: once)
        twice = got + [dict(got[0], url=build_decks.SITE + "decklists/mirko-red/event-3rd-mha-9.html")]
        self.assertEqual(len(build_decks.merge(twice, [], date(2026, 12, 28))), 2)

    def test_what_the_site_allows(self):
        kept = build_decks.fetch
        self.addCleanup(lambda: setattr(build_decks, "fetch", kept))
        build_decks.fetch = lambda url: b"User-agent: *\nDisallow: /private/\n\nUser-agent: UnionArenaVault\nDisallow: /feed.xml"
        may = build_decks.allowed()
        self.assertFalse(may(build_decks.FEED))
        build_decks.fetch = lambda url: b"User-agent: *\nAllow: /"
        may = build_decks.allowed()
        self.assertTrue(may(build_decks.FEED) and may(build_decks.SITE))

    def test_kept_from_before(self):
        d = lambda i, day, place=1: {"name": "D%d" % i, "color": "", "place": place, "event": "", "date": day, "url": build_decks.SITE + str(i)}
        got = build_decks.merge([d(1, "2026-12-16", 2), d(2, "2026-12-16", 1)], [d(1, "2026-12-16", 8), d(3, "2026-12-01"), d(4, "2026-01-01"), {"url": "https://example.com/x", "date": "2026-12-16"}], date(2026, 12, 17))
        self.assertEqual([x["name"] for x in got], ["D2", "D1", "D3"], "the newest first, the best placed first; the old and the strange left out")
        self.assertEqual(got[1]["place"], 2)


if __name__ == "__main__":
    unittest.main()
