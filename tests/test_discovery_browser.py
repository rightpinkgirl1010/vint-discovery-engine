import functools
import http.server
import json
import pathlib
import threading
import unittest

from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *_args):
        pass


class DiscoveryBrowserTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        handler = functools.partial(QuietHandler, directory=str(ROOT))
        cls.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.base = f"http://127.0.0.1:{cls.server.server_port}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=2)

    def test_radar_and_face_off_load_and_use_shared_save_api(self):
        saved = set()
        page_errors = []
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page(viewport={"width": 1280, "height": 900})
            page.on("pageerror", lambda error: page_errors.append(str(error)))
            page.add_init_script("""
                localStorage.setItem("ar-passport-v1", JSON.stringify({
                    profiles: { me: { id: "me", name: "Test profile", topSize: "L", bottomSize: "16", dressSize: "18", shoe: "10" } },
                    passes: {}, bought: {}, likes: {}
                }));
                localStorage.setItem("ar-profile", "me");
            """)

            def worker(route):
                request = route.request
                path = request.url.split("/api/", 1)[-1]
                if path.startswith("favorites/toggle") and request.method == "POST":
                    payload = json.loads(request.post_data or "{}")
                    item_id = payload.get("id")
                    if item_id:
                        saved.add(item_id)
                    route.fulfill(json={"ids": sorted(saved), "saved": True})
                elif path.startswith("favorites"):
                    route.fulfill(json={"ids": sorted(saved), "updatedAt": "2026-12-31T00:00:00Z"})
                elif path.startswith("notifications/read"):
                    route.fulfill(json={"readIds": []})
                else:
                    route.fulfill(json={})

            page.route("https://attic-radar-api.attic-radar-feedback.workers.dev/**", worker)

            # Keep Radar filter/swipe tests independent of the changing production inventory.
            fixture_listings = [
                {
                    "id": f"browser-coach-{i}",
                    "title": f"Vintage Coach shoulder bag {i}",
                    "brand": "Coach",
                    "price": str(80 + i),
                    "category": "handbag",
                    "active": True,
                    "platform": "Fixture",
                    "url": f"https://example.com/coach/{i}",
                    "image": "https://example.com/coach.jpg",
                    "description": "Vintage leather shoulder bag",
                    "sim": 0.9 - i * 0.01,
                }
                for i in range(4)
            ]
            fixture_listings.append({
                "id": "browser-excluded-akademiks",
                "title": "Excluded Akademiks jeans",
                "brand": "Akademiks",
                "price": "20",
                "category": "clothing",
                "active": True,
                "platform": "Fixture",
                "url": "https://example.com/excluded",
                "image": "https://example.com/excluded.jpg",
            })
            page.route("**/data/listings.json*", lambda route: route.fulfill(json={"listings": fixture_listings}))
            page.route("**/data/geocoded_sales.json*", lambda route: route.fulfill(json={"events": []}))

            page.goto(self.base + "/radar.html", wait_until="domcontentloaded")
            page.wait_for_function("document.querySelector('#count').textContent.includes('finds')", timeout=20000)
            self.assertFalse(page.locator("#fitFilter").is_disabled())
            self.assertIn("Test profile", page.locator("#fitStatus").inner_text())
            page.locator("#modeNear").click()
            self.assertTrue(page.locator("#saleRadius").is_visible())
            self.assertTrue(page.locator("#nearHint").is_visible())
            self.assertIn("geocoded public sales within 50 miles", page.locator("#count").inner_text())
            page.locator("#saleRadius").select_option("100")
            self.assertIn("within 100 miles", page.locator("#count").inner_text())
            page.locator("#modeFinds").click()
            self.assertFalse(page.locator("#saleRadius").is_visible())
            page.locator("#brandFilter").fill("Coach")
            page.wait_for_function("parseInt(document.querySelector('#count').textContent, 10) > 0")
            page.locator("#brandFilter").fill("Dooney")
            page.wait_for_function("document.querySelector('#count').textContent.startsWith('0 finds')")
            page.locator("#brandFilter").fill("")
            page.locator("#toggleView").click()
            self.assertTrue(page.locator("#cards").is_visible())
            page.locator("#search").fill("Coach")
            page.locator("#category").select_option("bags")
            page.locator("#maxPrice").fill("50")
            page.get_by_role("button", name="Clear filters").click()
            self.assertEqual(page.locator("#search").input_value(), "")
            self.assertEqual(page.locator("#category").input_value(), "")
            self.assertEqual(page.locator("#maxPrice").input_value(), "500")
            self.assertTrue(page.locator("#swipeHint").is_visible())
            swipe_card = page.locator("#cards .card").first
            swipe_box = swipe_card.bounding_box()
            if swipe_box:
                swipe_id = swipe_card.get_attribute("data-id")
                y = swipe_box["y"] + swipe_box["height"] / 2
                page.mouse.move(swipe_box["x"] + 20, y)
                page.mouse.down()
                page.mouse.move(swipe_box["x"] + 130, y, steps=5)
                page.mouse.up()
                page.wait_for_function("(id) => JSON.parse(localStorage.getItem('arx') || '{}').p?.Me?.[id] === 'Wanted'", arg=swipe_id)
                page.get_by_role("button", name="Undo").click()
                page.wait_for_function("(id) => !JSON.parse(localStorage.getItem('arx') || '{}').p?.Me?.[id]", arg=swipe_id)
                swipe_card = page.locator("#cards .card").first
                swipe_box = swipe_card.bounding_box()
                if swipe_box:
                    y = swipe_box["y"] + swipe_box["height"] / 2
                    page.mouse.move(swipe_box["x"] + 130, y)
                    page.mouse.down()
                    page.mouse.move(swipe_box["x"] + 20, y, steps=5)
                    page.mouse.up()
                    page.wait_for_function("(id) => JSON.parse(localStorage.getItem('arx') || '{}').p?.Me?.[id] === 'No'", arg=swipe_id)
                    page.get_by_role("button", name="Undo").click()
                    page.wait_for_function("(id) => !JSON.parse(localStorage.getItem('arx') || '{}').p?.Me?.[id]", arg=swipe_id)
            if page.get_by_role("button", name="Details").count():
                page.get_by_role("button", name="Details").first.click()
                self.assertTrue(page.locator("#detail.open").count())
                before_hide = int(page.locator("#count").inner_text().split(" finds")[0])
                page.get_by_role("button", name="Hide this find").click()
                page.wait_for_function("document.querySelector('#hideToast').hidden === false")
                after_hide = int(page.locator("#count").inner_text().split(" finds")[0])
                self.assertLess(after_hide, before_hide)
                page.get_by_role("button", name="Undo").click()
                page.wait_for_function("document.querySelector('#hideToast').hidden === true")
                self.assertEqual(int(page.locator("#count").inner_text().split(" finds")[0]), before_hide)
                page.get_by_role("button", name="Details").first.click()
                page.get_by_role("button", name="Wanted").click()
                page.get_by_role("button", name="Close").click()
                page.wait_for_function("document.querySelector('#openTrunk').textContent.includes('(1)')")
                page.locator("#openTrunk").click()
                self.assertIn("My trunk", page.locator("#detail").inner_text())
                self.assertIn("Wanted (1)", page.locator("#detail").inner_text())
                page.get_by_role("button", name="Close").click()
                page.locator("#search").fill("Coach")
                page.get_by_role("button", name="Keep listening").click()
                page.locator("#openTrunk").click()
                self.assertIn("Saved hunts (1)", page.locator("#detail").inner_text())
                self.assertIn("Coach", page.locator("#detail").inner_text())
                page.locator("#detail .trunk-section").filter(has_text="Saved hunts").get_by_role("button", name="Run").first.click()
                self.assertEqual(page.locator("#search").input_value(), "Coach")
                page.get_by_role("button", name="Details").first.click()
                page.get_by_role("button", name="Not for me").click()
                page.locator("#openTrunk").click()
                self.assertIn("Not for me (1)", page.locator("#detail").inner_text())
                page.get_by_role("button", name="Restore to Radar").click()

            page.goto(self.base + "/face-off.html", wait_until="domcontentloaded")
            page.wait_for_function(
                "document.querySelector('#pair').textContent !== 'Loading finds…'",
                timeout=20000,
            )
            if page.locator(".choice").count() == 2:
                page.locator(".choice").first.click()
                self.assertIn("Your pick:", page.locator("#winnerTitle").inner_text())
                self.assertFalse(page.locator("#trunkWinner").is_disabled())
                page.locator("#trunkWinner").click()
                trunk_state = page.evaluate("JSON.parse(localStorage.getItem('arx'))")
                self.assertIn("Wanted", trunk_state["p"]["Me"].values())
                page.locator("#keep").click()
                page.wait_for_function("document.querySelector('#status').textContent.includes('Saved')")
                self.assertTrue(saved)

            page.goto(self.base + "/price-watch.html", wait_until="domcontentloaded")
            page.wait_for_function("document.querySelector('#tracked').textContent !== '—'", timeout=10000)
            self.assertEqual(page.locator("#tracked").inner_text(), "0")
            self.assertIn("asking prices", page.locator(".intro").inner_text().lower())

            page.set_viewport_size({"width": 390, "height": 844})
            for route, ready in [
                ("/radar.html", "document.querySelector('#count').textContent.includes('finds')"),
                ("/face-off.html", "document.querySelector('#pair').textContent !== 'Loading finds…'"),
                ("/price-watch.html", "document.querySelector('#tracked').textContent !== '—'"),
            ]:
                page.goto(self.base + route, wait_until="domcontentloaded")
                page.wait_for_function(ready, timeout=20000)
                width_ok = page.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1")
                self.assertTrue(width_ok, route + " overflows a 390px viewport")

            browser.close()
        self.assertEqual(page_errors, [], "Browser JavaScript errors: " + "; ".join(page_errors))


if __name__ == "__main__":
    unittest.main()
