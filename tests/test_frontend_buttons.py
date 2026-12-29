import functools
import json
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
        cls.payloads["favorites_config.json"] = {"api_url": "https://favorites.test"}

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.playwright.stop()
        cls.server.shutdown()
        cls.server.server_close()

    def setUp(self):
        self.shared_favorites = set()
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

    def _attach_routes(self, page):
        def fulfill_data(route):
            filename = route.request.url.split("?", 1)[0].rsplit("/", 1)[-1]
            payload = self.payloads.get(filename)
            if payload is None:
                route.continue_()
                return
            route.fulfill(status=200, content_type="application/json", body=json.dumps(payload))

        def fulfill_favorites(route):
            request = route.request
            headers = {
                "Access-Control-Allow-Origin": "*",
                "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
                "Access-Control-Allow-Headers": "Content-Type, Accept",
                "Content-Type": "application/json",
            }
            if request.method == "OPTIONS":
                route.fulfill(status=204, headers=headers, body="")
                return
            if request.method == "GET":
                payload = {"ok": True, "favorites": sorted(self.shared_favorites), "count": len(self.shared_favorites)}
            elif request.method == "POST":
                body = json.loads(request.post_data or "{}")
                item_id = str(body.get("id", ""))
                is_saved = body.get("saved") is True
                if is_saved:
                    self.shared_favorites.add(item_id)
                else:
                    self.shared_favorites.discard(item_id)
                payload = {"ok": True, "id": item_id, "saved": is_saved}
            else:
                route.fulfill(status=405, headers=headers, body=json.dumps({"ok": False}))
                return
            route.fulfill(status=200, headers=headers, body=json.dumps(payload))

        page.route("**/data/*.json*", fulfill_data)
        page.route("https://favorites.test/api/favorites**", fulfill_favorites)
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
        self.assertEqual(self.page.locator('a[href="map.html"]').count(), 1)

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
        self.page.locator("#recentGrid [data-save]").first.click()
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
        self.click_view("overview")
        self.page.locator('[data-category="handbag"]').click()
        self.assertEqual(self.page.locator("#findCategory").input_value(), "handbag")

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

    def test_manual_add_import_export_and_remove(self):
        self.click_view("collection")
        form = self.page.locator("#manualListingForm")
        form.locator('[name="title"]').fill("My manual vintage handbag")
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
        self.page.locator("#allGrid [data-delete-manual]").first.click()
        self.assertIn("removed", self.page.locator("#manualImportStatus").inner_text().lower())

    def test_local_save_still_works_when_shared_favorites_is_not_configured(self):
        original = self.payloads["favorites_config.json"]
        self.payloads["favorites_config.json"] = {"api_url": ""}
        context = self.browser.new_context()
        try:
            page = context.new_page()
            self._attach_routes(page)
            page.goto(f"{self.base_url}/index.html", wait_until="domcontentloaded")
            page.wait_for_function(
                "() => document.querySelector('#statusText')?.textContent.includes('Inventory loaded')"
            )
            save = page.locator("#recentGrid [data-save]").first
            self.assertFalse(save.is_disabled(), "A missing shared API must not disable local saving.")
            save.click()
            page.wait_for_function(
                "() => document.querySelector('#statSaved')?.textContent.trim() === '1'"
            )
            self.assertEqual(page.evaluate("localStorage.getItem('attic-radar-favorites')"), '["fixture-000"]')

            page.reload(wait_until="domcontentloaded")
            page.wait_for_function(
                "() => document.querySelector('#statusText')?.textContent.includes('Inventory loaded')"
            )
            page.locator('button[data-view="saved"]').click()
            self.assertEqual(page.locator("#savedGrid .card").count(), 1)
            page.locator("#savedGrid [data-save]").first.click()
            page.wait_for_function(
                "() => document.querySelector('#statSaved')?.textContent.trim() === '0'"
            )
            self.assertEqual(page.evaluate("localStorage.getItem('attic-radar-favorites')"), "[]")
        finally:
            context.close()
            self.payloads["favorites_config.json"] = original

    def test_shared_favorites_sync_between_separate_visitors(self):
        self.click_view("overview")
        self.page.locator("#recentGrid [data-save]").first.click()
        self.page.wait_for_function("() => document.querySelector('#statSaved')?.textContent.trim() === '1'")
        self.assertEqual(len(self.shared_favorites), 1)

        second_context = self.browser.new_context()
        try:
            second_page = second_context.new_page()
            self._attach_routes(second_page)
            second_page.goto(f"{self.base_url}/index.html", wait_until="domcontentloaded")
            second_page.wait_for_function(
                "() => document.querySelector('#statusText')?.textContent.includes('Inventory loaded')"
            )
            second_page.wait_for_function(
                "() => { const button = document.querySelector('#recentGrid [data-save]'); return button && !button.disabled; }"
            )
            second_page.locator('button[data-view="saved"]').click()
            self.assertEqual(second_page.locator("#savedGrid .card").count(), 1)
            second_page.locator("#savedGrid [data-save]").first.click()
            second_page.wait_for_function("() => document.querySelector('#statSaved')?.textContent.trim() === '0'")
            self.assertEqual(len(self.shared_favorites), 0)

            self.page.evaluate("window.dispatchEvent(new Event('focus'))")
            self.page.wait_for_function("() => document.querySelector('#statSaved')?.textContent.trim() === '0'")
            self.assertEqual(self.page.locator("#savedGrid .card").count(), 0)
        finally:
            second_context.close()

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
              getPane() { return { style: {} }; }, removeLayer() {},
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
                "() => document.querySelector('#mapStatus')?.textContent.includes('1 mapped event')",
                timeout=15000,
            )
            self.assertIn("Frederick fixture estate sale", self.page.locator("#eventList").inner_text())
            self.assertEqual(self.page.locator("#radius").input_value(), "75")

            self.page.locator("#radius").select_option("10")
            self.page.locator("#kind").select_option("estate")
            self.assertIn("1 mapped event", self.page.locator("#mapStatus").inner_text())
            self.page.locator("#kind").select_option("yard")
            self.assertIn("0 mapped event", self.page.locator("#mapStatus").inner_text())

            self.page.locator("#fiveYearView").click()
            self.assertEqual(self.page.locator("#dateFrom").input_value(), "1900-01-01")
            self.page.locator("#todayView").click()
            start = self.page.locator("#dateFrom").input_value()
            through = self.page.locator("#dateTo").input_value()
            self.assertLessEqual(start, through)
            self.assertIn("1 dated event", self.page.locator("#mapStatus").inner_text())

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
                "() => document.querySelector('#mapStatus')?.textContent.includes('1 public parcel outlines')"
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
        form.locator('button[type="submit"]').click()
        self.assertIn("excluded", self.page.locator("#manualImportStatus").inner_text().lower())
        self.assertEqual(self.page.locator("#statTotal").inner_text(), "100")


if __name__ == "__main__":
    unittest.main()
