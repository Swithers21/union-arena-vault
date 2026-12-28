"""Reading a card's number with the camera: the reader itself (cardread.js) on made-up cards (fake_card.py) held level,
crooked, upside down and in poor focus, among every real-looking number near it; what's read matched to the nearest
real number, allowing for what the reader mixes up; and the whole of it in the app: a photo chosen, the card found, and
the printing picked from the ones with that number.  Run: cd tests && python -m unittest discover
"""
import io
import os
import shutil
import tempfile
import unittest

from harness import site, open_app, launch, sync_playwright
try:
    import fake_card
    from PIL import Image, ImageFilter
except ImportError:
    fake_card = Image = None

# (the numbers a card could be: two hundred of each of these, and their Action Points)
KNOWN = [f"{p}/{t}-{v}-{n:03d}" for p, t, v in (("UE01BT", "BLC", 1), ("UEX01BT", "BLC", 2), ("UE22BT", "CSM", 1), ("UE12BT", "KJ8", 1), ("UE17BT", "SLG", 1), ("UEPR", "BLC", 1), ("UE20BT", "TSK", 1)) for n in range(1, 201)]
KNOWN += [f"{p}/{t}-1-AP{n:02d}" for p, t in (("UE01BT", "BLC"), ("UE22BT", "CSM"), ("UE17BT", "SLG")) for n in range(1, 13)]


def png(im):
    b = io.BytesIO()
    im.save(b, "PNG")
    return b.getvalue()


@unittest.skipIf(sync_playwright is None or Image is None, "Playwright or Pillow isn't installed")
class Camera(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.url, cls.stop = site()
        cls.dir = tempfile.mkdtemp(prefix="uacam-")
        cls.pw = sync_playwright().start()
        cls.browser = launch(cls.pw)

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.pw.stop()
        cls.stop()
        shutil.rmtree(cls.dir, ignore_errors=True)

    def open(self):
        ctx, page, errs = open_app(self.browser, self.url, width=390, height=844)
        self.addCleanup(ctx.close)
        self.addCleanup(lambda: self.assertEqual(errs, []))
        self.images = {}
        page.route("**/test-pictures/*", lambda r: r.fulfill(status=200, content_type="image/png", body=self.images[r.request.url.rsplit("/", 1)[1]]))
        page.evaluate("async known => { window.R = await import('./js/cardread.js'); window.KNOWN = new Set(known); }", KNOWN)
        return page

    def read(self, page, im):
        """What the reader makes of a picture lined up with the outline."""
        self.images["c.png"] = png(im)
        return page.evaluate("""async () => { const im = new Image(); im.src = '/test-pictures/c.png?' + Math.random(); await im.decode();
          const r = await R.readCard(R.guided(im, {x: 0, y: 0, w: im.width, h: im.height}), KNOWN); return [r.code, r.maybe, r.tried.slice(0, 4)]; }""")

    def test_reading_cards(self):
        page = self.open()
        page.unroute("**/test-pictures/*")
        page.route("**/test-pictures/**", lambda r: r.fulfill(status=200, content_type="image/png", body=self.images["c.png"]))
        for number, how, im in (
                ("UE01BT/BLC-1-085", "held a little crooked", fake_card.held(fake_card.card("UE01BT/BLC-1-085"), 2)),
                ("UE22BT/CSM-1-006", "level", fake_card.held(fake_card.card("UE22BT/CSM-1-006", "R", seed=5), 0)),
                ("UE17BT/SLG-1-118", "crooked the other way", fake_card.held(fake_card.card("UE17BT/SLG-1-118", "C", seed=7, kind="event"), -4)),
                ("UE12BT/KJ8-1-054", "a little out of focus", fake_card.held(fake_card.card("UE12BT/KJ8-1-054", seed=9), 1).filter(ImageFilter.GaussianBlur(1.2))),
                ("UE22BT/CSM-1-AP03", "an Action Point card", fake_card.held(fake_card.card("UE22BT/CSM-1-AP03", "", seed=11, kind="ap"), 2)),
                ("UE17BT/SLG-1-181", "on a dark border, turned", fake_card.held(fake_card.card("UE17BT/SLG-1-181", "R", seed=4, border=(30, 60, 140)), 4)),
                ("UEX01BT/BLC-2-118", "on a black border", fake_card.held(fake_card.card("UEX01BT/BLC-2-118", "R", seed=6, border=(10, 10, 15)), -2)),
                ("UEPR/BLC-1-066", "on a white one", fake_card.held(fake_card.card("UEPR/BLC-1-066", "R", seed=8, border=(245, 240, 230)), 1)),
                ("UE01BT/BLC-1-042", "upside down", fake_card.held(fake_card.card("UE01BT/BLC-1-042", seed=13), 1).rotate(180))):
            with self.subTest(how):
                got = self.read(page, im)
                self.assertEqual(got[0], number, "%s: %s" % (how, got))

    def test_the_nearest_number(self):
        page = self.open()
        near = lambda t: page.evaluate("t => R.nearestCodes(t, KNOWN, 3.2)", t)
        self.assertEqual(near("UE01BT/BLC-1-085")[0], {"code": "UE01BT/BLC-1-085", "cost": 0})
        got = near("UEO1BT/BLC-I-O85")       # (0 as O, 1 as I)
        self.assertEqual(got[0]["code"], "UE01BT/BLC-1-085")
        self.assertGreater(got[1]["cost"], got[0]["cost"] + .2)
        self.assertEqual(near("UE22BT CSM-1-006 R")[0]["code"], "UE22BT/CSM-1-006")
        self.assertEqual(near("2000BP CHARACTER"), [])
        # (the product before the slash not read: the cards with the rest of it, alike)
        got = near("BT/BLC-1-085")
        self.assertEqual({got[0]["code"], got[1]["code"]}, {"UE01BT/BLC-1-085", "UEPR/BLC-1-085"})
        self.assertGreater(got[2]["cost"], got[1]["cost"] + .2)

    def test_in_the_app(self):
        page = self.open()
        photo = os.path.join(self.dir, "photo.jpg")
        fake_card.on_table(fake_card.card("UE01BT/BLC-1-085")).save(photo, quality=90)
        page.evaluate("location.hash = '#/add'")
        page.click(".search-cam")
        page.wait_for_selector(".cam-nocam")
        page.set_input_files(".cam-photo input", photo)
        page.wait_for_selector(".cam-result b", timeout=90000)
        self.assertEqual(page.inner_text(".cam-result b.num"), "UE01BT/BLC-1-085")
        picks = [" ".join(t.split()) for t in page.locator(".cam-pick").all_inner_texts()]
        self.assertEqual([p.rsplit("Hitsugaya ", 1)[1] for p in picks], ["SR · UE01BT $9.50", "SR★ · UE01BT $33.00", "SR★★ · UE01BT $252.00", "SR · Winner · UE01BT RE $40.00"])
        page.locator(".cam-pick").nth(2).click()
        page.wait_for_selector(".sheet #addTitle")
        self.assertIn("$252.00", page.inner_text(".sheet"))


if __name__ == "__main__":
    unittest.main()
