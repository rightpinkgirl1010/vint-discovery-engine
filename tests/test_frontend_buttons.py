import functools
import json
import pathlib
from datetime import date, timedelta
import threading
import unittest
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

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
            "() => { const button = document.querySelector('#recentGrid [data-save]'); return button && !button.disabled; }",
            timeout=15000,
        )
        self.page.wait_for_function(
            "() => document.querySelector('#favoritesModeNote')?.textContent.includes('Shared list stored in Git')",
            timeout=15000,
        )

    def _attach_routes(self, page):
        def fulfill_data(route):
            filename = route.request.url.split("?", 1)[0].rsplit("/", 1)[-1]
            payload = self.payloads.get(filename)
            if payload is None:
                route.continue_()
                return
            route.fulfill(status=200, content_type="application/json", body=json.dumps(payload))

        page.route("**/data/*.json*", fulfill_data)
        page.route("https://fonts.googleapis.com/**", lambda route: route.abort())
        page.route("https://fonts.gstatic.com/**", lambda route: route.abort())
        page.route("https://example.com/**", lambda route: route.abort())

    def tearDown(self):
        self.context.close()

    def click_view(self, name):
        self.page.locator(f'button[data-view="{name}"]').click()
        self.assertTrue(
            self.page.locator(f"#{name}").evaluate("(node) => node.classList.contains('active')")
        )

    def capture_github_issue_requests(self):
        self.page.evaluate("""() => {
            window.__favoriteIssueUrls = [];
            window.open = (url) => {
                window.__favoriteIssueUrls.push(String(url));
                return { opener: null };
            };
        }""")

    def last_github_issue_request(self):
        url = self.page.evaluate("() => window.__favoriteIssueUrls.at(-1)")
        self.assertTrue(url, "The heart button must open a GitHub confirmation.")
        query = parse_qs(urlparse(url).query)
        self.assertIn("title", query)
        self.assertIn("body", query)
        body = query["body"][0]
        marker = "<!-- attic-radar-favorite-request:v1 -->"
        self.assertIn(marker, body)
        request_json = body.split(marker, 1)[1].strip().splitlines()[0]
        return json.loads(request_json)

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
        asc_prices = self.page.locator("#recentGrid .card .price").evaluate_all("(nodes) => nodes.map((n) => parseFloat((n.textContent || '').replace(/[^0-9.-]+/g, '')))")
        self.assertEqual(asc_prices, sorted(asc_prices))
        self.page.locator("#ar-v2-sort").select_option("price-desc")
        self.assertEqual(self.page.locator("#sortSelect").input_value(), "price-high")
        desc_prices = self.page.locator("#recentGrid .card .price").evaluate_all("(nodes) => nodes.map((n) => parseFloat((n.textContent || '').replace(/[^0-9.-]+/g, '')))")
        self.assertEqual(desc_prices, sorted(desc_prices, reverse=True))
        
        card = self.page.locator("#allGrid .card").first
        self.assertEqual(card.get_attribute("data-below-threshold"), "true")
        self.assertEqual(card.evaluate("(node) => getComputedStyle(node).display"), "none")
        self.page.locator("#ar-v2-below-toggle").click()
        self.assertNotEqual(card.evaluate("(node) => getComputedStyle(node).display"), "none")

    def test_search_config_save_filter_export_import_and_persistence(self):
        self.click_view("collection")
        self.assertEqual(self.page.locator("#searchConfigCity").input_value(), "Frederick")
        self.assertEqual(self.page.locator("#searchConfigZips").input_value(), "21701, 21702, 21703, 21704")
        self.assertEqual(self.page.locator("#searchConfigRadius").input_value(), "25")

        self.page.locator("#searchConfigInclude").fill("Coach")
        self.page.locator("#searchConfigCategories").fill("handbag")
        self.page.locator("#searchConfigMinPrice").fill("119")
        self.page.locator("#searchConfigMaxPrice").fill("120")
        self.page.locator("#searchConfigForm button[type='submit']").click()
        saved_config = self.page.evaluate("JSON.parse(localStorage.getItem('attic-radar-search-config'))")
        self.assertEqual(saved_config["location"]["postalCodes"], ["21701", "21702", "21703", "21704"])
        self.assertEqual(saved_config["location"]["radiusMiles"], 25)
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
        self.assertEqual(self.page.locator("#searchConfigRadius").input_value(), "25")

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
        self.capture_github_issue_requests()
        self.click_view("overview")
        self.page.locator("#recentGrid [data-save]").first.click()
        self.assertEqual(
            self.last_github_issue_request(),
            {"version": 1, "action": "save", "ids": ["fixture-0"]},
        )
        self.payloads["favorites.json"] = {
            "version": 1, "updated_at": "2026-12-29T12:00:00Z", "ids": ["fixture-0"]
        }
        self.page.evaluate("() => window.dispatchEvent(new Event('focus'))")
        self.page.wait_for_function("() => document.querySelector('#statSaved')?.textContent.trim() === '1'")
        self.click_view("saved")
        self.assertGreater(self.page.locator("#savedGrid .card").count(), 0)

        self.click_view("overview")
        self.page.locator("#recentGrid [data-details]").first.click()
        self.assertFalse(self.page.locator("#detailModal").evaluate("(node) => node.hidden"))
        self.page.locator("#detailModal [data-close-detail]").click()
        self.assertTrue(self.page.locator("#detailModal").evaluate("(node) => node.hidden"))

        self.page.locator('button[data-board="bags"]').click()
        self.assertTrue(self.page.locator("#matches").evaluate("(node) => node.classList.contains('active')"))
        self.page.locator('[data-board-filter="shoes"]').click()
        self.assertTrue(self.page.locator('[data-board-filter="shoes"]').evaluate("(node) => node.classList.contains('active')"))
        self.page.locator('button[data-board="outfits"]').click()
        self.assertTrue(self.page.locator('[data-board-filter="outfits"]').evaluate("(node) => node.classList.contains('active')"))
        self.page.locator('button[data-board="wrightcountryque"]').click()
        self.assertTrue(self.page.locator('[data-board-filter="wrightcountryque"]').evaluate("(node) => node.classList.contains('active')"))
        page_errors = []
        self.page.on("pageerror", lambda error: page_errors.append(str(error)))
        self.click_view("overview")
        self.page.locator('[data-category="handbag"]').click()
        self.assertEqual(self.page.locator("#findCategory").input_value(), "handbag")
        self.assertEqual(page_errors, [], "Category controls must not throw browser JavaScript errors.")

    def test_marketplace_search_and_exclusions(self):
        self.click_view("collection")
        self.page.locator("#arHuntStudio .ar-hunt-library summary").click()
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

    def test_listing_card_can_start_a_prefilled_marketplace_hunt(self):
        button = self.page.locator("#recentGrid [data-marketplace-hunt]").first
        title = button.get_attribute("data-marketplace-hunt")
        brand = button.get_attribute("data-hunt-brand") or ""
        size = button.get_attribute("data-hunt-size") or ""
        button.click()
        self.assertTrue(self.page.locator("#collection").evaluate("(node) => node.classList.contains('active')"))
        self.assertEqual(self.page.locator("#arHuntBrand").input_value(), brand)
        self.assertEqual(self.page.locator("#arHuntSize").input_value(), size)
        self.assertTrue(self.page.locator("#arHuntResults").is_visible())
        self.assertEqual(self.page.locator("#arHuntPlatforms .ar-hunt-platform").count(), 12)
        query = self.page.locator("#arHuntResultsTitle").inner_text()
        for token in title.split():
            self.assertIn(token.lower(), query.lower())
        if brand:
            self.assertEqual(query.lower().count(brand.lower()), 1)

    def test_saved_hunts_can_be_removed(self):
        self.click_view("collection")
        self.page.locator('[data-ar-kit="bags"]').click()
        self.page.locator("#arHuntSave").click()
        self.assertEqual(self.page.locator("#arHuntSaved [data-ar-saved]").count(), 1)
        self.page.locator("#arHuntSaved [data-ar-remove='0']").click()
        self.assertEqual(self.page.locator("#arHuntSaved [data-ar-saved]").count(), 0)
        self.assertIn("Removed saved hunt", self.page.locator("#arHuntStatus").inner_text())

    def test_failed_saved_hunt_write_is_not_shown_as_saved(self):
        self.click_view("collection")
        self.page.locator('[data-ar-kit="bags"]').click()
        self.page.evaluate("() => { const original = Storage.prototype.setItem; Storage.prototype.setItem = function (key, value) { if (key === 'attic-radar-saved-hunts-v1') throw new Error('quota'); return original.call(this, key, value); }; return true; }")
        self.page.locator("#arHuntSave").click()
        self.assertEqual(self.page.locator("#arHuntSaved [data-ar-saved]").count(), 0)
        self.assertIn("Browser storage is unavailable", self.page.locator("#arHuntStatus").inner_text())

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
            self.page.locator("#arHuntStudio .ar-hunt-library summary").click()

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
            self.assertIn("Vintage%20Coach%20bag%20%26%20belt", urls[2])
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

    def test_git_backed_favorites_request_save_remove_and_sync(self):
        self.capture_github_issue_requests()
        self.page.locator("#recentGrid [data-save]").first.click()
        request = self.last_github_issue_request()
        self.assertEqual(request, {"version": 1, "action": "save", "ids": ["fixture-0"]})
        self.assertEqual(self.page.locator("#statSaved").inner_text().strip(), "0")

        # The shared file changes only after the GitHub issue is processed and committed.
        self.payloads["favorites.json"] = {
            "version": 1, "updated_at": "2026-12-29T12:00:00Z", "ids": ["fixture-0"]
        }
        self.page.evaluate("() => window.dispatchEvent(new Event('focus'))")
        self.page.wait_for_function(
            "() => document.querySelector('#statSaved')?.textContent.trim() === '1'"
        )
        self.click_view("saved")
        self.assertEqual(self.page.locator("#savedGrid .card").count(), 1)

        self.page.evaluate("() => { window.__favoriteIssueUrls = []; }")
        self.page.locator('#savedGrid [data-save="fixture-0"]').click()
        request = self.last_github_issue_request()
        self.assertEqual(request, {"version": 1, "action": "remove", "ids": ["fixture-0"]})

        self.payloads["favorites.json"] = {
            "version": 1, "updated_at": "2026-12-29T12:01:00Z", "ids": []
        }
        self.page.evaluate("() => window.dispatchEvent(new Event('focus'))")
        self.page.wait_for_function(
            "() => document.querySelector('#statSaved')?.textContent.trim() === '0'"
        )

    def test_git_favorites_import_opens_one_bulk_request(self):
        self.capture_github_issue_requests()
        self.page.locator("#ar-v2-import-input").set_input_files({
            "name": "saved-finds.json",
            "mimeType": "application/json",
            "buffer": json.dumps(["fixture-0", "fixture-1"]).encode("utf-8"),
        })
        self.page.wait_for_function("() => window.__favoriteIssueUrls?.length === 1")
        request = self.last_github_issue_request()
        self.assertEqual(request, {
            "version": 1, "action": "save", "ids": ["fixture-0", "fixture-1"]
        })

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
