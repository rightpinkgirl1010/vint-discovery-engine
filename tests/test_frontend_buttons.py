import functools
import json
import pathlib
from datetime import date, timedelta
import threading
import unittest
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *_args):
        pass


def listing(index):
    item = {
        "id": f"fixture-{index}",
        "title": f"Vintage test handbag {index:03d}",
        "brand": "Coach",
        "price": str(120 - index),
        "price_currency": "USD",
        "platform": "Depop",
        "source": "Fixture source",
        "category": "handbag",
        "condition": "Good",
        "active": True,
        "availability_status": "active",
        "image": "https://example.com/photo.jpg",
        "url": f"https://example.com/listing/{index}",
        "description": "A fixture listing for browser interaction tests.",
      "signals": {"opportunity_score": 25 if index == 1 else 65, "score_breakdown": {"fixture": "test data"}},
    }
    if index == 0:
        item["pinMatches"] = [{
            "title": "Brown vintage shoulder bag",
            "section": "Bags Baby",
            "board": "Bags Baby",
            "sim": 0.81,
            "qualified_visual_match": True,
            "image_reuse_warning": False,
            "src": "Pins/bags-baby/reference.jpg",
        }]
    return item


class AtticRadarButtonSmokeTests(unittest.TestCase):
    def test_discovery_currency_availability_and_import_validation_guards(self):
        source = (pathlib.Path(__file__).resolve().parent.parent / "index.html").read_text(encoding="utf-8")
        [self.assertRegex(source, rf"['\"]{token}['\"]") for token in ("unavailable", "out_of_stock", "outofstock", "ended", "removed", "discontinued")]
        self.assertRegex(source, r"safeHttps\s*\(\s*x\.url\s*\)\s*&&\s*\(\s*!x\.image\s*\|\|\s*safeHttps\s*\(\s*x\.image\s*\)\s*\)")
        self.assertIn("currency unverified", source.lower())
        self.assertRegex(source, r"Number\s*\(\s*x\.pinArchetypeVersion\s*\)\s*===\s*Number\s*\(\s*shopAll\.archetype_matching\?\.version\s*\|\|\s*0\s*\)")
        self.assertIn("marketplace expansion is limited until an authorized source is configured", source)

    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(
            ("127.0.0.1", 0),
            functools.partial(QuietHandler, directory=str(ROOT)),
        )
        cls.server_thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.server_thread.start()
        cls.base_url = f"http://127.0.0.1:{cls.server.server_port}"
        cls.playwright = sync_playwright().start()
        cls.browser = cls.playwright.chromium.launch(headless=True)

        cls.payloads = {
            "listings.json": {
                "updated": "2026-12-29T00:00:00Z",
                "listings": [listing(i) for i in range(100)] + [{
                    "id": "excluded-fixture",
                    "title": "Excluded brand test listing",
                    "brand": "Akademiks",
                    "price": "10",
                    "platform": "Depop",
                    "category": "clothing",
                    "active": True,
                    "url": "https://example.com/excluded",
                    "image": "https://example.com/photo.jpg",
                }],
                "sources": [{
                    "name": "Fixture source",
                    "category": "Marketplace",
                    "status": "ok",
                    "count": 100,
                    "message": "Browser test data",
                }],
                "shop_all": {
                    "active_listings": 100,
                    "pinterest_matched_active": 1,
                    "target": 200,
                    "pinterest_matching": {
                        "photo_listings": 100,
                        "processed": 50,
                        "pending": 50,
                        "status": "running",
                        "batch_limit": 240,
                    },
                },
            },
            "favorites.json": {"version": 1, "updated_at": None, "ids": []},
                        "featured.json": {
                "updated": "2026-12-29T00:00:00Z",
                "listings": [],
                "searches": [
                    {"name": "Depop · Coach vintage handbag", "url": "https://example.com/search/coach"},
                    {"name": "Depop · Sean John vintage shirt", "url": "https://example.com/search/excluded-one"},
                    {"name": "Depop · Akademiks vintage jeans", "url": "https://example.com/search/excluded-two"},
                ],
            },
            "research.json": {
                "articles": [{
                    "title": "Vintage bag reference",
                    "source": "Fixture research",
                    "category": "Research",
                    "url": "https://example.com/research",
                    "summary": "A test research entry.",
                }],
                "sources": [],
            },
            "local_sales.json": {
                "events": [{
                    "id": "fixture-sale",
                    "title": "Frederick public estate sale",
                    "start_date": "2099-01-01",
                    "end_date": "2099-01-01",
                    "url": "https://example.com/sale",
                }],
            },
            "local_directory.json": {
                "shops": [{
                    "name": "Fixture Vintage Shop",
                    "category": "Vintage shop",
                    "address": "Frederick, Maryland",
                }],
            },
        }

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.playwright.stop()
        cls.server.shutdown()
        cls.server.server_close()

    def setUp(self):
        # Each browser test gets a clean view of the shared public JSON file.
        self.payloads["favorites.json"] = {"version": 1, "updated_at": None, "ids": []}
        self.worker_state = {"favorites": [], "favorites_updated": False, "read_ids": []}
        self.context = self.browser.new_context(accept_downloads=True)
        self.page = self.context.new_page()
        self._attach_routes(self.page)
        self.page.goto(f"{self.base_url}/index.html", wait_until="domcontentloaded")
        self.page.locator("#statusText").wait_for()
        self.page.wait_for_function(
            "() => document.querySelector('#statusText')?.textContent.includes('Inventory loaded')",
            timeout=15000,
        )
        self.page.wait_for_function(
            "() => { const note = document.querySelector('#favoritesModeNote')?.textContent || ''; return note.includes('Live shared list') || note.includes('Shared saves are not connected'); }",
            timeout=15000,
        )
        note = self.page.locator("#favoritesModeNote").inner_text()
        self.assertIn("Live shared list", note, "Shared favorites failed to initialize: " + note)

    def _attach_routes(self, page):
        def fulfill_data(route):
            filename = route.request.url.split("?", 1)[0].rsplit("/", 1)[-1]
            payload = self.payloads.get(filename)
            if payload is None:
                route.continue_()
                return
            route.fulfill(status=200, content_type="application/json", body=json.dumps(payload))

        page.add_init_script("""window.ATTIC_RADAR_FIREBASE_CONFIG = {
                apiKey: "test-api-key",
                authDomain: "attic-radar-test.firebaseapp.com",
                projectId: "attic-radar-test",
                appId: "test-app-id"
            };""")
        page.route("**/data/*.json*", fulfill_data)
        page.route("https://attic-radar-api.attic-radar-feedback.workers.dev/**", self._mock_cloudflare)
        page.route(
            "https://www.gstatic.com/firebasejs/13.5.1/**",
            self._mock_firebase_sdk,
        )
        page.route("https://fonts.googleapis.com/**", lambda route: route.abort())
        page.route("https://fonts.gstatic.com/**", lambda route: route.abort())
        page.route("https://example.com/**", lambda route: route.abort())

    def _mock_cloudflare(self, route):
        request = route.request
        path = request.url.split("attic-radar-feedback.workers.dev", 1)[-1].split("?", 1)[0]
        headers = {
            "Access-Control-Allow-Origin": "*",
            "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
            "Access-Control-Allow-Headers": "Content-Type",
        }
        if request.method == "OPTIONS":
            route.fulfill(status=204, headers=headers, body="")
            return
        if path == "/api/favorites" and request.method == "GET":
            data = {"ids": self.worker_state["favorites"], "updatedAt": "test" if self.worker_state["favorites_updated"] else None}
        elif path == "/api/favorites/initialize" and request.method == "POST":
            body = request.post_data_json or {}
            self.worker_state["favorites"] = list(dict.fromkeys(body.get("ids", [])))
            self.worker_state["favorites_updated"] = True
            data = {"ids": self.worker_state["favorites"], "updatedAt": "test", "initialized": True}
        elif path == "/api/favorites/toggle" and request.method == "POST":
            item_id = (request.post_data_json or {}).get("id")
            if item_id in self.worker_state["favorites"]:
                self.worker_state["favorites"].remove(item_id)
                saved = False
            else:
                self.worker_state["favorites"].append(item_id)
                saved = True
            self.worker_state["favorites_updated"] = True
            data = {"ids": self.worker_state["favorites"], "saved": saved, "updatedAt": "test"}
        elif path == "/api/notifications/read" and request.method == "GET":
            data = {"readIds": self.worker_state["read_ids"], "updatedAt": "test"}
        elif path == "/api/notifications/read" and request.method == "POST":
            body = request.post_data_json or {}
            self.worker_state["read_ids"] = [] if body.get("clear") is True else list(dict.fromkeys(body.get("ids", [])))
            data = {"readIds": self.worker_state["read_ids"], "updatedAt": "test"}
        elif path == "/api/pinterest-rss/pull" and request.method == "POST":
            data = {"ok": True, "boards": [], "count": 0, "errors": [], "updatedAt": "test"}
        elif path == "/api/pinterest-rss" and request.method == "GET":
            data = {"items": [], "boards": [], "updatedAt": "test"}
        else:
            data = {"ok": False, "error": "Mock route not found"}
            route.fulfill(status=404, content_type="application/json", headers=headers, body=json.dumps(data))
            return
        route.fulfill(status=200, content_type="application/json", headers=headers, body=json.dumps(data))

    def _mock_firebase_sdk(self, route):
        filename = route.request.url.rsplit("/", 1)[-1]
        sources = {
            "firebase-app.js": """const apps = new Map();
export function initializeApp(config, name) {
  const app = { config, name };
  apps.set(name, app);
  return app;
}
export function getApp(name) {
  if (!apps.has(name)) throw new Error("app not initialized");
  return apps.get(name);
}
""",
            "firebase-auth.js": """const auth = { currentUser: null };
export function getAuth() { return auth; }
export async function signInAnonymously(target) {
  target.currentUser = { uid: "anonymous-browser-test" };
  return { user: target.currentUser };
}
""",
            "firebase-firestore.js": """const state = globalThis.__atticRadarMockFirestore || (
  globalThis.__atticRadarMockFirestore = { ids: [], initialized: false, listeners: new Set() }
);
function makeSnapshot() {
  return {
    exists: () => state.initialized,
    data: () => ({ ids: state.ids.slice() }),
    metadata: { fromCache: false }
  };
}
function publish() {
  for (const callback of state.listeners) callback(makeSnapshot());
}
export function getFirestore() { return {}; }
export function doc() { return {}; }
export async function getDoc() { return makeSnapshot(); }
export function serverTimestamp() { return "mock-server-time"; }
export function arrayUnion(id) { return { mockOperation: "union", id }; }
export function arrayRemove(id) { return { mockOperation: "remove", id }; }
export function onSnapshot(_ref, next, error) {
  state.listeners.add(next);
  Promise.resolve().then(() => next(makeSnapshot()));
  return () => state.listeners.delete(next);
}
export async function runTransaction(_db, callback) {
  const transaction = {
    get: async () => makeSnapshot(),
    set: (_ref, value) => {
      state.ids = Array.isArray(value.ids) ? value.ids.slice() : [];
      state.initialized = true;
    },
    update: (_ref, value) => {
      const operation = value.ids;
      if (operation.mockOperation === "union" && !state.ids.includes(operation.id)) {
        state.ids.push(operation.id);
      } else if (operation.mockOperation === "remove") {
        state.ids = state.ids.filter(id => id !== operation.id);
      }
    }
  };
  const result = await callback(transaction);
  publish();
  return result;
}
"""
        }
        body = sources.get(filename)
        if body is None:
            route.abort()
            return
        route.fulfill(
            status=200,
            content_type="application/javascript",
            headers={"Access-Control-Allow-Origin": "*"},
            body=body,
        )

    def tearDown(self):
        self.context.close()

    def click_view(self, name):
        button = self.page.locator(f'button[data-view="{name}"]')
        button.evaluate("(node) => { const group = node.closest('details'); if (group) group.open = true; }")
        button.click()
        self.assertTrue(
            self.page.locator(f"#{name}").evaluate("(node) => node.classList.contains('active')")
        )

    def click_board(self, name):
        button = self.page.locator(f'button[data-board="{name}"]')
        button.evaluate("(node) => { const group = node.closest('details'); if (group) group.open = true; }")
        button.click()

    def test_navigation_groups_keep_all_destinations_and_match_status_together(self):
        self.assertEqual(self.page.locator('button[data-view]').count(), 7)
        self.assertEqual(self.page.locator('button[data-board]').count(), 6)
        for name in self.page.locator("button[data-view]").evaluate_all(
            "(nodes) => nodes.map(node => node.dataset.view)"
        ):
            self.assertEqual(self.page.locator(f"#{name}.view").count(), 1)
        self.assertEqual(self.page.locator("#overview .pinterest-progress-panel").count(), 0)
        self.assertEqual(self.page.locator("#matches .pinterest-progress-panel").count(), 1)

        self.page.locator("details.nav-group summary").filter(has_text="Inspiration & matching").click()
        self.assertTrue(self.page.locator('button[data-view="matches"]').is_visible())
        self.assertTrue(self.page.locator('button[data-view="refs"]').is_visible())
        self.click_view("refs")
        self.assertTrue(self.page.locator("details.nav-group").filter(
            has_text="Inspiration & matching"
        ).evaluate("(node) => node.open"))

        self.page.locator("details.nav-group summary").filter(has_text="Your boards").click()
        self.click_board("bags")
        self.assertTrue(self.page.locator("#matches").evaluate("(node) => node.classList.contains('active')"))
        self.assertTrue(self.page.locator('[data-board-filter="bags"]').evaluate(
            "(node) => node.classList.contains('active')"
        ))
        self.page.set_viewport_size({"width": 900, "height": 520})
        self.page.locator("details.nav-group").filter(has=self.page.locator(".nav-count")).evaluate(
            "(node) => { node.open = true; }"
        )
        sidebar = self.page.locator(".sidebar")
        self.assertEqual(sidebar.evaluate("(node) => getComputedStyle(node).overflowY"), "auto")
        self.assertGreater(
            sidebar.evaluate("(node) => node.scrollHeight"),
            sidebar.evaluate("(node) => node.clientHeight"),
        )
        sidebar.evaluate("(node) => { node.scrollTop = node.scrollHeight; }")
        self.assertTrue(sidebar.evaluate("""node => {
            const footer = node.querySelector('.side-bottom').getBoundingClientRect();
            const bounds = node.getBoundingClientRect();
            return footer.bottom <= bounds.bottom && footer.top >= bounds.top;
        }"""))
        self.page.set_viewport_size({"width": 390, "height": 844})
        boards = self.page.locator("details.nav-group").filter(has=self.page.locator(".nav-count"))
        boards.evaluate("(node) => { node.open = false; }")
        boards.locator("summary").click()
        self.assertTrue(self.page.locator('button[data-board="shoes"]').is_visible())

    def test_primary_navigation_and_dashboard_actions(self):
        for view in ("overview", "finds", "matches", "saved", "sales", "collection"):
            self.click_view(view)

        self.click_view("overview")
        self.page.locator("#refreshBtn").click()
        self.page.wait_for_function(
            "() => document.querySelector('#statusText')?.textContent.includes('Inventory loaded')",
            timeout=15000,
        )
        self.assertEqual(
            self.page.locator("#runPinterestMatching").get_attribute("href"),
            "https://github.com/rightpinkgirl1010/vint-discovery-engine/actions/workflows/match-pinterest.yml",
        )
        self.assertIn("Open matching workflow", self.page.locator("#runPinterestMatching").inner_text())
        self.assertEqual(self.page.locator('a.map-quick-link[href="map.html"]').count(), 1)

    def test_v2_toolbar_controls_drive_main_search_sort_and_threshold(self):
        self.page.locator("#ar-v2-search").wait_for(timeout=5000)
        toolbar_search = self.page.locator("#ar-v2-search")
        toolbar_search.fill("Vintage test handbag 001")
        self.assertEqual(self.page.locator("#searchInput").input_value(), "Vintage test handbag 001")
        self.assertEqual(self.page.locator("#allGrid .card").count(), 1)

        self.page.locator("#ar-v2-sort").select_option("price-asc")
        self.assertEqual(self.page.locator("#sortSelect").input_value(), "price-low")

        card = self.page.locator("#allGrid .card").first
        self.assertEqual(card.get_attribute("data-below-threshold"), "true")
        self.assertEqual(card.evaluate("(node) => getComputedStyle(node).display"), "none")
        self.page.locator("#ar-v2-below-toggle").click()
        self.assertNotEqual(card.evaluate("(node) => getComputedStyle(node).display"), "none")

    def test_search_config_save_filter_export_import_and_persistence(self):
        self.click_view("collection")
        self.assertEqual(self.page.locator("#searchConfigCity").input_value(), "Frederick")
        self.assertEqual(self.page.locator("#searchConfigZips").input_value(), "21701, 21702, 21703, 21704")
        self.assertEqual(self.page.locator("#searchConfigRadius").input_value(), "50")

        self.page.locator("#searchConfigInclude").fill("Coach")
        self.page.locator("#searchConfigCategories").fill("handbag")
        self.page.locator("#searchConfigMinPrice").fill("119")
        self.page.locator("#searchConfigMaxPrice").fill("120")
        self.page.locator("#searchConfigForm button[type='submit']").click()
        saved_config = self.page.evaluate("JSON.parse(localStorage.getItem('attic-radar-search-config'))")
        self.assertEqual(saved_config["location"]["postalCodes"], ["21701", "21702", "21703", "21704"])
        self.assertEqual(saved_config["location"]["radiusMiles"], 50)
        self.assertEqual(saved_config["keywords"]["include"], ["Coach"])

        self.click_view("finds")
        self.assertEqual(self.page.locator("#allGrid .card").count(), 2)

        self.click_view("collection")
        with self.page.expect_download() as download_info:
            self.page.locator("#exportSearchConfig").click()
        self.assertEqual(download_info.value.suggested_filename, "attic-radar-search-config.json")

        imported = {
            "version": 1,
            "location": {
                "city": "Hagerstown",
                "state": "MD",
                "postalCodes": ["21740"],
                "radiusMiles": 18,
            },
            "keywords": {"include": ["vintage"], "exclude": ["Sean", "Akademiks"]},
            "filters": {
                "categories": ["shoe"],
                "minPrice": 5,
                "maxPrice": 90,
                "photoStatus": "all",
            },
        }
        self.click_view("collection")
        self.page.locator("#importSearchConfigFile").set_input_files({
            "name": "search-config.json",
            "mimeType": "application/json",
            "buffer": json.dumps(imported).encode("utf-8"),
        })
        self.page.wait_for_function(
            "() => document.querySelector('#searchConfigStatus')?.textContent.includes('Imported settings')"
        )
        self.assertEqual(self.page.locator("#searchConfigCity").input_value(), "Hagerstown")
        self.assertEqual(self.page.locator("#searchConfigRadius").input_value(), "18")
        self.assertEqual(
            self.page.evaluate("JSON.parse(localStorage.getItem('attic-radar-search-config')).location.city"),
            "Hagerstown",
        )

        self.page.reload(wait_until="domcontentloaded")
        self.click_view("collection")
        self.assertEqual(self.page.locator("#searchConfigCity").input_value(), "Hagerstown")
        self.page.locator("#resetSearchConfig").click()
        self.assertEqual(self.page.locator("#searchConfigCity").input_value(), "Frederick")
        self.assertEqual(self.page.locator("#searchConfigRadius").input_value(), "50")

    def test_search_filters_sort_clear_and_show_more(self):
        self.click_view("finds")
        self.assertEqual(self.page.locator("#allGrid .card").count(), 96)
        self.page.locator("#allGrid [data-more]").click()
        self.assertEqual(self.page.locator("#allGrid .card").count(), 100)

        self.page.locator("#searchInput").fill("Coach")
        self.assertEqual(self.page.locator("#allGrid .card").count(), 100)
        self.page.locator("#findCategory").select_option("handbag")
        self.page.locator("#brandFilter").select_option(label="Coach")
        self.page.locator("#platformFilter").select_option(label="Depop")
        self.page.locator("#conditionFilter").select_option(label="Good")
        self.page.locator("#photoFilter").select_option("yes")
        self.page.locator("#minPrice").fill("119")
        self.page.locator("#maxPrice").fill("120")
        self.page.locator("#sortSelect").select_option("price-low")
        self.assertLessEqual(self.page.locator("#allGrid .card").count(), 2)

        self.page.locator("#clearFilters").click()
        self.assertEqual(self.page.locator("#searchInput").input_value(), "")
        self.assertEqual(self.page.locator("#findCategory").input_value(), "all")
        self.page.wait_for_function("() => document.querySelectorAll('#allGrid .card').length > 0", timeout=5000)
        self.assertEqual(self.page.locator("#findCategory").input_value(), "all")
        self.assertEqual(self.page.locator("#brandFilter").input_value(), "all")
        self.assertEqual(self.page.locator("#platformFilter").input_value(), "all")
        self.assertEqual(self.page.locator("#conditionFilter").input_value(), "all")
        self.assertEqual(self.page.locator("#photoFilter").input_value(), "all")

    def test_favorites_details_and_board_controls(self):
        self.click_view("overview")
        self.assertFalse(self.page.locator("#recentGrid [data-save]").first.is_disabled())
        self.page.locator("#recentGrid [data-details]").first.click()
        self.assertFalse(self.page.locator("#detailModal").evaluate("(node) => node.hidden"))
        self.page.locator("#detailModal [data-close-detail]").click()
        self.assertTrue(self.page.locator("#detailModal").evaluate("(node) => node.hidden"))

        self.click_board("bags")
        self.assertTrue(self.page.locator("#matches").evaluate("(node) => node.classList.contains('active')"))
        self.page.locator('[data-board-filter="shoes"]').click()
        self.assertTrue(self.page.locator('[data-board-filter="shoes"]').evaluate("(node) => node.classList.contains('active')"))
        self.click_board("outfits")
        self.assertTrue(self.page.locator('[data-board-filter="outfits"]').evaluate("(node) => node.classList.contains('active')"))
        self.click_board("wrightcountryque")
        self.assertTrue(self.page.locator('[data-board-filter="wrightcountryque"]').evaluate("(node) => node.classList.contains('active')"))
        page_errors = []
        self.page.on("pageerror", lambda error: page_errors.append(str(error)))
        self.click_view("overview")
        self.page.locator('[data-category="handbag"]').click()
        self.assertEqual(self.page.locator("#findCategory").input_value(), "handbag")
        self.assertEqual(page_errors, [], "Category controls must not throw browser JavaScript errors.")

    def test_marketplace_search_and_exclusions(self):
        self.click_view("collection")
        self.page.locator("#marketSearchFilter").fill("Coach")
        self.page.locator("#marketPlatform").select_option("Depop")
        self.assertEqual(self.page.locator("#marketplaceLinks .market-link").count(), 1)

        self.page.locator("#marketSearchFilter").fill("Akademiks")
        self.assertEqual(self.page.locator("#marketplaceLinks .market-link").count(), 0)
        topic_text = self.page.locator("#marketTopics").inner_text().lower()
        self.assertNotIn("akademiks", topic_text)
        self.assertNotIn("sean john", topic_text)

        self.page.locator('[data-market-topic="FUBU"]').click()
        self.assertEqual(self.page.locator("#marketSearchFilter").input_value(), "FUBU")

        self.page.locator("#marketSearchFilter").fill("")
        self.assertEqual(self.page.locator("#marketplaceLinks .market-link").count(), 1)

        self.page.locator("#marketQuickQuery").fill("vintage Coach bag")
        self.page.locator("#runMarketSearch").click()
        quick_links = self.page.locator("#marketQuickResults .market-link")
        self.assertEqual(quick_links.count(), 12)
        quick_hrefs = [quick_links.nth(i).get_attribute("href") for i in range(12)]
        self.assertTrue(any("ebay.com" in href for href in quick_hrefs))
        self.assertTrue(any("mercari.com" in href for href in quick_hrefs))
        self.assertTrue(any("depop.com" in href for href in quick_hrefs))
        self.assertTrue(all("vintage%20Coach%20bag" in href for href in quick_hrefs))

    def test_marketplace_radar_pagination_filter_and_twelve_site_search(self):
        original = self.payloads["featured.json"]
        platforms = {
            "eBay": "https://www.ebay.com/sch/i.html?_nkw=",
            "Mercari": "https://www.mercari.com/search/?keyword=",
            "Depop": "https://www.depop.com/search/?q=",
        }
        searches = []
        for platform, base in platforms.items():
            for index in range(60):
                query = f"Test query {index:03d}"
                searches.append({
                    "name": f"{platform} · {query}",
                    "query": query,
                    "url": base + query.replace(" ", "%20"),
                })
        self.payloads["featured.json"] = {
            "updated": "2026-12-29T20:00:00Z",
            "listings": [],
            "searches": searches,
            "searches_total": len(searches),
        }
        try:
            self.page.reload(wait_until="domcontentloaded")
            self.page.wait_for_function(
                "() => document.querySelector('#statusText')?.textContent.includes('Inventory loaded')",
                timeout=15000,
            )
            self.click_view("collection")
            self.assertIn(
                "Marketplace radar",
                self.page.locator('button[data-view="collection"]').inner_text(),
            )

            links = self.page.locator("#marketplaceLinks .market-link")
            self.assertEqual(links.count(), 48)
            self.assertIn("Show all 180 searches", self.page.locator("#marketSearchMore").inner_text())

            self.page.locator("#marketSearchMore").click()
            self.assertEqual(links.count(), 180)
            self.assertIn("Show fewer searches", self.page.locator("#marketSearchMore").inner_text())
            self.page.locator("#marketSearchMore").click()
            self.assertEqual(links.count(), 48)

            self.page.locator("#marketSearchFilter").fill("Test query 00")
            self.assertEqual(links.count(), 30)
            self.page.locator("#marketPlatform").select_option("Depop")
            self.assertEqual(links.count(), 10)
            self.assertIn("Depop", self.page.locator("#marketCount").inner_text())

            self.page.locator("#marketSearchFilter").fill("")
            self.page.locator("#marketPlatform").select_option("all")
            self.assertEqual(links.count(), 48)

            query = "Vintage Coach bag & belt"
            self.page.locator("#marketQuickQuery").fill(query)
            self.page.locator("#runMarketSearch").click()
            quick = self.page.locator("#marketQuickResults .market-link")
            self.assertEqual(quick.count(), 12)
            urls = [quick.nth(index).get_attribute("href") for index in range(12)]
            self.assertIn("Vintage%20Coach%20bag%20%26%20belt", urls[0])
            self.assertIn("Vintage%20Coach%20bag%20%26%20belt", urls[1])
            self.assertTrue(all("Vintage%20Coach%20bag%20%26%20belt" in url for url in urls))
            self.assertTrue(any("ebay.com" in url for url in urls))
            self.assertTrue(any("mercari.com" in url for url in urls))
            self.assertTrue(any("depop.com" in url for url in urls))
            self.assertTrue(any("craigslist.org" in url for url in urls))
            self.assertEqual(
                [quick.nth(index).get_attribute("target") for index in range(12)],
                ["_blank"] * 12,
            )
        finally:
            self.payloads["featured.json"] = original


    def test_manual_add_import_export_and_remove(self):
        self.click_view("collection")
        form = self.page.locator("#manualListingForm")
        form.locator('[name="title"]').fill("My manual vintage handbag")
        form.locator('[name="url"]').fill("https://example.com/manual-listing")
        form.locator('[name="brand"]').fill("Coach")
        form.locator('[name="price"]').fill("24.00")
        form.locator('[name="platform"]').fill("Manual")
        form.locator('[name="category"]').select_option("handbag")
        form.locator('[name="description"]').fill("A manually added test listing.")
        form.locator('button[type="submit"]').click()
        self.assertIn("1 manual listing", self.page.locator("#manualImportStatus").inner_text())

        with self.page.expect_download() as download_info:
            self.page.locator("#exportManual").click()
        self.assertTrue(download_info.value.suggested_filename.endswith(".json"))

        backup = [{
            "id": "manual-import-fixture",
            "title": "Imported vintage test purse",
            "brand": "Coach",
            "price": "18.00",
            "platform": "Manual import",
            "category": "handbag",
            "url": "https://example.com/imported",
            "image": "",
        }, {
            "id": "excluded-manual-import",
            "title": "Akademiks imported jeans",
            "brand": "Akademiks",
            "price": "10.00",
            "platform": "Manual import",
            "category": "clothing",
            "url": "https://example.com/excluded-import",
            "image": "",
        }]
        self.page.locator("#importManualFile").set_input_files({
            "name": "attic-radar-backup.json",
            "mimeType": "application/json",
            "buffer": json.dumps(backup).encode("utf-8"),
        })
        self.page.wait_for_function(
            "() => document.querySelector('#manualImportStatus')?.textContent.includes('Imported 1 new listing')"
        )
        self.assertIn("1 excluded listing(s)", self.page.locator("#manualImportStatus").inner_text())

        self.click_view("finds")
        self.page.locator("#searchInput").fill("My manual vintage handbag")
        self.assertGreater(self.page.locator("#allGrid [data-delete-manual]").count(), 0)
        self.assertTrue(
            self.page.locator("#allGrid [data-delete-manual]").first.locator("xpath=ancestor::article[1]").locator("[data-save]").is_disabled(),
            "Browser-only manual entries cannot be saved to the shared repository list.",
        )
        self.assertEqual(
            self.page.locator("#allGrid [data-delete-manual]").first.evaluate("(node) => node.closest('.card').getAttribute('data-below-threshold')"),
            "false",
            "Manual entries without a collector score must not be hidden as verified low-score listings.",
        )
        self.page.locator("#allGrid [data-delete-manual]").first.click()
        self.assertIn("removed", self.page.locator("#manualImportStatus").inner_text().lower())

    def test_one_click_shared_favorites_save_remove_and_live_sync(self):
        button = self.page.locator("#recentGrid [data-save]").first
        button.click()

        self.page.wait_for_function(
            "() => document.querySelector('#statSaved')?.textContent.trim() === '1'"
        )
        self.page.wait_for_function(
            "() => document.querySelector('#statusText')?.textContent.includes('Everyone can now see this find.')"
        )
        self.assertEqual(self.worker_state["favorites"], ["fixture-0"])
        self.assertEqual(button.get_attribute("aria-pressed"), "true")
        self.click_view("saved")
        self.assertEqual(self.page.locator("#savedGrid .card").count(), 1)

        remove = self.page.locator('#savedGrid [data-save="fixture-0"]')
        remove.click()
        self.page.wait_for_function(
            "() => document.querySelector('#statSaved')?.textContent.trim() === '0'"
        )
        self.page.wait_for_function(
            "() => document.querySelector('#statusText')?.textContent.includes('Removed from the shared list for everyone.')"
        )
        self.assertEqual(self.worker_state["favorites"], [])
        self.assertEqual(self.page.locator("#favoritesModeNote").inner_text(), "Live shared list · saves sync through Cloudflare.")

    def test_saved_finds_import_writes_directly_to_shared_list(self):
        self.page.locator("#ar-v2-import-input").set_input_files({
            "name": "saved-finds.json",
            "mimeType": "application/json",
            "buffer": json.dumps(["fixture-0", "fixture-1"]).encode("utf-8"),
        })
        self.page.wait_for_function(
            "() => document.querySelector('#statSaved')?.textContent.trim() === '2'"
        )
        self.assertEqual(
            set(self.worker_state["favorites"]),
            {"fixture-0", "fixture-1"},
        )
        self.assertIn("Added 2 find(s)", self.page.locator("#statusText").inner_text())

    def test_local_sales_event_cards_preserve_date_only_values_and_withheld_addresses(self):
        original = self.payloads["local_sales.json"]
        self.payloads["local_sales.json"] = {
            "events": [{
                "id": "date-only-sale-fixture",
                "title": "Frederick date-only estate sale",
                "description": "The source supplies dates but no start or end time.",
                "sale_type": "Estate sale",
                "start_date": "2099-01-01",
                "end_date": "2099-01-02",
                "city": "Frederick",
                "state": "MD",
                "address": None,
                "address_withheld": True,
                "location_release_at": "2098-12-31",
                "url": "https://example.com/date-only-sale",
            }, {
                "id": "multi-day-times-fixture",
                "title": "Two-day timed estate sale",
                "sale_type": "Estate sale",
                "start_date": "2099-01-04T09:00:00-05:00",
                "end_date": "2099-01-05T14:00:00-05:00",
                "city": "Frederick",
                "state": "MD",
                "url": "https://example.com/multi-day-sale",
            }, {
                "id": "unsafe-url-sale",
                "title": "Unsafe source URL sale",
                "sale_type": "Estate sale",
                "start_date": "2099-01-03",
                "source_url": "javascript:alert(1)",
            }]
        }
        context = self.browser.new_context(
            timezone_id="America/New_York",
            viewport={"width": 390, "height": 844},
        )
        page = context.new_page()
        self._attach_routes(page)
        try:
            page.goto(f"{self.base_url}/index.html", wait_until="domcontentloaded")
            page.wait_for_function(
                "() => document.querySelector('#statusText')?.textContent.includes('Inventory loaded')",
                timeout=15000,
            )
            page.locator('button[data-view="sales"]').click()
            card = page.locator('#salesGrid [data-sale-id="date-only-sale-fixture"]')
            card.wait_for()
            date_text = card.locator(".sale-event-date").inner_text()
            self.assertIn("Thu, Jan 1, 2099", date_text)
            self.assertIn("Jan 2, 2099", date_text)
            self.assertEqual(card.locator(".sale-event-time").inner_text(), "Hours not supplied")
            multi_day_card = page.locator('#salesGrid [data-sale-id="multi-day-times-fixture"]')
            multi_day_card.wait_for()
            self.assertIn("Sun, Jan 4, 2099", multi_day_card.locator(".sale-event-date").inner_text())
            self.assertIn("Mon, Jan 5, 2099", multi_day_card.locator(".sale-event-date").inner_text())
            multi_day_hours = multi_day_card.locator(".sale-event-time").inner_text()
            self.assertIn("Opens 9:00 AM", multi_day_hours)
            self.assertIn("final day ends 2:00 PM", multi_day_hours)
            self.assertNotIn("9:00 AM–2:00 PM", multi_day_hours)
            self.assertIn("Street address not yet released", card.locator(".sale-event-location").inner_text())
            release_text = card.locator(".sale-event-location small").inner_text()
            self.assertIn("Dec 31, 2098", release_text)
            self.assertNotIn("12:00", release_text)
            self.assertEqual(
                card.locator('a[href="https://example.com/date-only-sale"]').count(),
                1,
            )
            unsafe_card = page.locator('#salesGrid [data-sale-id="unsafe-url-sale"]')
            self.assertEqual(unsafe_card.locator(".sale-event-primary").count(), 0)
            self.assertEqual(
                card.evaluate("(node) => getComputedStyle(node).gridTemplateColumns.split(' ').length"),
                1,
                "The event card should stack into one column on a narrow phone viewport.",
            )
        finally:
            context.close()
            self.payloads["local_sales.json"] = original

    def test_sale_map_date_filters_and_map_layer_buttons(self):
        names = (
            "listings.json", "local_sales.json", "historical_sales.json",
            "geocoded_sales.json", "property_context.json", "public_sources.json",
        )
        missing = object()
        original = {name: self.payloads.get(name, missing) for name in names}
        today_sale = {
            "id": "map-control-fixture",
            "title": "Frederick fixture estate sale",
            "description": "A test sale used for map-control interactions.",
            "event_type": "estate",
            "start_date": (date.today() + timedelta(days=5)).isoformat(),
            "end_date": (date.today() + timedelta(days=6)).isoformat(),
            "latitude": 39.4143,
            "longitude": -77.4105,
            "address": "Frederick, Maryland",
            "url": "https://example.com/map-sale",
        }
        self.payloads.update({
            "listings.json": {"listings": [], "sales": []},
            "local_sales.json": {"events": [today_sale]},
            "historical_sales.json": {"events": []},
            "geocoded_sales.json": {"events": []},
            "property_context.json": {"features": []},
            "public_sources.json": {
                "parcel_summaries": [],
                "weather": {"periods": []},
                "newspaper_discoveries": [],
            },
        })
        leaflet_stub = """(() => {
          const layer = () => ({
            addTo() { return this; }, bindPopup() { return this; },
            bindTooltip() { return this; }, on() { return this; },
            setStyle() { return this; }, bringToFront() {},
            openTooltip() {}, closeTooltip() {},
          });
          window.L = {
            map() { return {
              setView() { return this; }, createPane() {},
              getPane() { return { style: {} }; }, removeLayer() {}, hasLayer() { return true; }, fitBounds() { return this; }, panBy() { return this; },
            }; },
            tileLayer() { return layer(); },
            layerGroup() { return {
              addTo() { return this; }, clearLayers() {},
              eachLayer() {},
            }; },
            marker() { return layer(); }, circleMarker() { return layer(); },
            divIcon(value) { return value; },
            geoJSON() { return layer(); },
          };
        })();"""
        try:
            self.page.route(
                "https://unpkg.com/leaflet@1.9.4/dist/leaflet.js",
                lambda route: route.fulfill(
                    status=200, content_type="application/javascript", body=leaflet_stub
                ),
            )
            self.page.route(
                "https://unpkg.com/leaflet.heat@0.2.0/dist/leaflet-heat.js",
                lambda route: route.fulfill(
                    status=200, content_type="application/javascript", body=""
                ),
            )
            parcel_geojson = {
                "type": "FeatureCollection",
                "features": [{
                    "type": "Feature",
                    "geometry": {
                        "type": "Polygon",
                        "coordinates": [[
                            [-77.42, 39.41], [-77.40, 39.41],
                            [-77.40, 39.42], [-77.42, 39.42],
                            [-77.42, 39.41],
                        ]],
                    },
                    "properties": {"OBJECTID": 1},
                }],
            }
            self.page.route(
                "https://fcgis.frederickcountymd.gov/**",
                lambda route: route.fulfill(
                    status=200, content_type="application/json",
                    body=json.dumps(parcel_geojson),
                ),
            )
            self.page.goto(f"{self.base_url}/map.html", wait_until="domcontentloaded")
            self.page.wait_for_function(
                r"() => /\b1\s+mapped\s+events?\b/i.test(document.querySelector('#mapStatus')?.textContent || '')",
                timeout=15000,
            )
            self.assertIn("Frederick fixture estate sale", self.page.locator("#eventList").inner_text())
            self.assertEqual(self.page.locator("#radius").input_value(), "75")

            self.page.locator("#radius").select_option("10")
            self.page.locator("#kind").select_option("estate")
            self.assertRegex(self.page.locator("#mapStatus").inner_text(), r"\b1\s+mapped\s+events?\b")
            self.page.locator("#kind").select_option("yard")
            self.assertRegex(self.page.locator("#mapStatus").inner_text(), r"\b0\s+mapped\s+events?\b")

            self.page.locator("#fiveYearView").click()
            self.assertEqual(self.page.locator("#dateFrom").input_value(), date.today().replace(year=date.today().year - 5).isoformat() if (date.today().month, date.today().day) != (2, 29) else date(date.today().year - 5, 3, 1).isoformat())
            self.page.locator("#todayView").click()
            start = self.page.locator("#dateFrom").input_value()
            through = self.page.locator("#dateTo").input_value()
            self.assertLessEqual(start, through)
            self.assertRegex(self.page.locator("#mapStatus").inner_text(), r"\b1\s+dated\s+events?\b")

            heat = self.page.locator("#heatToggle")
            self.assertEqual(heat.get_attribute("aria-pressed"), "true")
            heat.click()
            self.assertEqual(heat.get_attribute("aria-pressed"), "false")
            self.assertIn("Off", heat.inner_text())
            heat.click()
            self.assertEqual(heat.get_attribute("aria-pressed"), "true")

            parcel = self.page.locator("#parcelToggle")
            parcel.click()
            self.page.wait_for_function(
                r"() => /\b1\s+public\s+parcel\s+outlines?\b/i.test(document.querySelector('#mapStatus')?.textContent || '')"
            )
            self.assertEqual(parcel.get_attribute("aria-pressed"), "true")
            parcel.click()
            self.assertEqual(parcel.get_attribute("aria-pressed"), "false")
            self.assertIn("Off", parcel.inner_text())
            self.assertEqual(self.page.locator("a.back").get_attribute("href"), "index.html")
        finally:
            for name, value in original.items():
                if value is missing:
                    self.payloads.pop(name, None)
                else:
                    self.payloads[name] = value

    def test_excluded_names_are_rejected_from_manual_adds(self):
        self.click_view("collection")
        form = self.page.locator("#manualListingForm")
        form.locator('[name="title"]').fill("Sean John test listing")
        form.locator('[name="url"]').fill("https://example.com/excluded")
        form.locator('button[type="submit"]').click()
        self.assertIn("excluded", self.page.locator("#manualImportStatus").inner_text().lower())
        self.assertEqual(self.page.locator("#statTotal").inner_text(), "100")


if __name__ == "__main__":
    unittest.main()
