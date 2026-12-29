"""Offline checks. The feeds below are test fixtures; nothing here reaches the website."""
import pathlib, sys, unittest
from unittest import mock
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import connectors

RSS = b"""<rss version="2.0"><channel><item><title>Test leather bag</title><link>https://example.test/a?utm_source=x</link>
<pubDate>Sun, 27 Dec 2026 10:00:00 GMT</pubDate><description>&lt;img src="https://example.test/a.jpg"&gt; soft</description></item>
<item><title>Test lamp</title><link>javascript:alert(1)</link></item></channel></rss>"""
ATOM = b"""<feed xmlns="http://www.w3.org/2005/Atom" xmlns:s="http://jadedpixel.com/-/spec/shopify"><entry><title>Test boots</title>
<link rel="alternate" href="https://example.test/b"/><published>2026-12-26T09:00:00Z</published>
<s:variant><s:price currency="USD">1,045.00</s:price></s:variant></entry></feed>"""


class Feeds(unittest.TestCase):

    def test_empty_checkpoint_preserves_last_good_listings_matches_and_sales(self):
        previous = {
            "updated": "2026-12-28T12:00:00Z",
            "listings": [{"id": "old", "url": "https://shop.test/item", "title": "Old listing"}],
            "shop_all": {"active_listings": 17, "pinterest_matched_active": 9},
            "sales": [{"id": "sale-1", "title": "Historical sale"}],
        }
        rows, updated, shop_all, sales = connectors.preserve_snapshot_state(
            [], "2026-12-29T12:00:00Z", previous,
            shop_all={"active_listings": 0}, sales=[],
        )
        self.assertEqual([row["id"] for row in rows], ["old"])
        self.assertEqual(updated, previous["updated"])
        self.assertEqual(shop_all, previous["shop_all"])
        self.assertEqual(sales, previous["sales"])

    def test_nonempty_checkpoint_uses_new_progress_and_sales(self):
        previous = {"listings": [{"id": "old"}], "sales": [{"id": "old-sale"}]}
        rows, updated, shop_all, sales = connectors.preserve_snapshot_state(
            [{"id": "new"}], "new-time", previous,
            shop_all={"active_listings": 1}, sales=[{"id": "new-sale"}],
        )
        self.assertEqual(rows, [{"id": "new"}])
        self.assertEqual(updated, "new-time")
        self.assertEqual(shop_all, {"active_listings": 1})
        self.assertEqual(sales, [{"id": "new-sale"}])

    def test_source_counts_show_eligible_rows_separately_from_discovered_rows(self):
        before = [
            {"source": "Shop A", "platform": "Shop A", "id": "1"},
            {"source": "Shop A", "platform": "Shop A", "id": "2"},
            {"source": "Shop A", "platform": "Shop A", "id": "3"},
        ]
        after = [before[0], before[2]]
        reports = [{"name": "Shop A", "status": "ok", "count": 3}]
        connectors.reconcile_source_counts(reports, before, after)
        self.assertEqual(reports[0]["discovered_count"], 3)
        self.assertEqual(reports[0]["count"], 2)
        self.assertEqual(reports[0]["active_count"], 2)
        self.assertEqual(reports[0]["excluded_count"], 1)


    def test_rss(self):
        [x] = connectors.parse(RSS, "A")  # the javascript: link is rejected
        self.assertEqual((x["image"], x["price"], x["listed"][:10]), ("https://example.test/a.jpg", None, "2026-12-27"))

    def test_atom_price(self):
        self.assertEqual(connectors.parse(ATOM, "B")[0]["price"], "1045.00")

    def test_sale_feed_preserves_explicit_event_fields(self):
        feed = b"""<rss version="2.0"><channel><item><title>Estate Sale</title>
        <link>https://example.test/sale</link><address>123 Main Street</address>
        <city>Frederick</city><state>MD</state><zip>21701</zip>
        <event_date>2027-01-03</event_date><address_release_at>2027-01-02T09:00:00-05:00</address_release_at></item></channel></rss>"""
        [sale] = connectors.parse(feed, "Local calendar", kind="sale")
        self.assertEqual(sale["event_type"], "public_sale")
        self.assertEqual(sale["address"], "123 Main Street")
        self.assertEqual(sale["event_date"], "2027-01-03")
        self.assertEqual(sale["location_release_at"], "2027-01-02T09:00:00-05:00")


    def test_thrifted_feed_rejects_homepage_and_keeps_product_page(self):
        feed = b"""<rss version="2.0"><channel>
        <item><title>Carhartt Jacket</title><link>https://www.thrifted.com/</link></item>
        <item><title>Carhartt Jacket</title><link>https://www.thrifted.com/products/carhartt-jacket-large</link></item>
        </channel></rss>"""
        [row] = connectors.parse(feed, "Thrifted")
        self.assertEqual(row["url"], "https://www.thrifted.com/products/carhartt-jacket-large")
        self.assertIsNone(row["price"])

    def test_feed_preserves_non_usd_currency(self):
        feed = b"""<feed xmlns="http://www.w3.org/2005/Atom" xmlns:s="http://jadedpixel.com/-/spec/shopify"><entry>
        <title>Carhartt Jacket</title><link rel="alternate" href="https://www.thrifted.com/products/carhartt-jacket-large"/>
        <s:variant><s:price currency="GBP">224.99</s:price></s:variant>
        </entry></feed>"""
        [row] = connectors.parse(feed, "Thrifted")
        self.assertEqual(row["price"], "224.99")
        self.assertEqual(row["price_currency"], "GBP")

    def test_product_page_price_reads_explicit_meta_price(self):
        response = mock.Mock(status_code=200, text='<meta property="product:price:amount" content="224.99"><meta property="product:price:currency" content="GBP">')
        with mock.patch.object(connectors, "allowed", return_value=True), mock.patch.object(connectors.requests, "get", return_value=response):
            self.assertEqual(connectors.product_page_price("https://www.thrifted.com/products/carhartt-jacket-large"), ("224.99", "GBP"))

    def test_product_page_price_refuses_non_product_urls(self):
        self.assertEqual(connectors.product_page_price("https://www.thrifted.com/"), (None, None))

    def test_keyword_filter(self):
        self.assertEqual(connectors.parse(ATOM, "B", ["purse"]), [])

    def test_opaque_mystery_bundle_is_filtered_from_feed(self):
        feed = b"""<rss version="2.0"><channel><item><title>Vintage graphic tee mystery bundle</title>
        <link>https://example.test/mystery</link><description>Random shirts selected by seller.</description></item></channel></rss>"""
        self.assertEqual(connectors.parse(feed, "A"), [])

    def test_documented_bulk_lot_is_kept_in_feed(self):
        feed = b"""<rss version="2.0"><channel><item><title>Vintage 10-Piece Mystery Clothing Bundle</title>
        <link>https://example.test/documented</link><description>Mixed shirts, pants, and jackets; all pieces shown.</description></item></channel></rss>"""
        [row] = connectors.parse(feed, "A")
        self.assertEqual(row["title"], "Vintage 10-Piece Mystery Clothing Bundle")

    def test_duplicates(self):
        [a] = connectors.parse(RSS, "A")
        b = dict(a, id="other", url="https://EXAMPLE.test/a/", image="")
        self.assertEqual(connectors.dedupe([a, b]), [a])

    def test_failure_keeps_earlier_listings(self):
        old = connectors.parse(RSS, "A")
        with mock.patch.object(connectors.requests, "get", side_effect=OSError("down")):
            kept, status = connectors.collect_feeds([{"name": "A", "url": "https://example.test/f"}], old, "now")
        self.assertEqual([x["id"] for x in kept], [x["id"] for x in old])
        self.assertFalse(kept[0]["active"])
        self.assertEqual(kept[0]["availability_status"], "unverified")
        self.assertEqual(status[0]["status"], "error")

    def test_robots_refusal(self):
        reply = mock.Mock(status_code=200, text="User-agent: *\nDisallow: /")
        with mock.patch.object(connectors.requests, "get", return_value=reply):
            _, status = connectors.collect_feeds([{"name": "A", "url": "https://example.test/f"}], [], "now")
        self.assertIn("robots.txt", status[0]["message"])
        self.assertEqual(status[0]["status"], "blocked")

    def test_locked_robots_file_is_classified_as_blocked(self):
        reply = mock.Mock(status_code=423, text="Locked")
        with mock.patch.object(connectors.requests, "get", return_value=reply):
            kept, status = connectors.collect_feeds(
                [{"name": "Locked shop", "url": "https://example.test/f"}], [], "now"
            )
        self.assertEqual(status[0]["status"], "blocked")
        self.assertEqual(status[0]["count"], 0)
    def test_empty_result_preserves_last_good_listings(self):
        previous = [{"id": "saved", "title": "Saved listing", "url": "https://example.test/saved"}]
        self.assertEqual(connectors.preserve_last_good_listings([], previous), previous)
        self.assertEqual(connectors.preserve_last_good_listings([{"id": "new"}], previous), [{"id": "new"}])

    def test_source_history_keeps_last_success_and_separates_errors(self):
        previous = [{"name": "A", "status": "ok", "checked": "2026-12-27T00:00:00Z", "count": 2}]
        current = [
            {"name": "A", "status": "blocked", "count": 2, "message": "HTTP 423", "checked": "now"},
            {"name": "B", "status": "ok", "count": 3, "message": "3 new", "checked": "now"},
        ]
        result = connectors.add_source_history(current, previous, "now")
        self.assertEqual(result[0]["last_success"], "2026-12-27T00:00:00Z")
        self.assertEqual(result[0]["error"], "HTTP 423")
        self.assertEqual(result[1]["last_success"], "now")
        self.assertIsNone(result[1]["error"])

    def test_forbidden_robots_file_fails_closed(self):
        reply = mock.Mock(status_code=403, text="Forbidden")
        with mock.patch.object(connectors.requests, "get", return_value=reply):
            _, status = connectors.collect_feeds([{"name": "A", "url": "https://example.test/f"}], [], "now")
        self.assertEqual(status[0]["status"], "blocked")

    def test_locked_robots_file_is_blocked_not_a_collection_error(self):
        reply = mock.Mock(status_code=423, text="Locked")
        with mock.patch.object(connectors.requests, "get", return_value=reply):
            kept, status = connectors.collect_feeds([{"name": "A", "url": "https://example.test/f"}], [], "now")
        self.assertEqual(status[0]["status"], "blocked")
        self.assertIn("HTTP 423", status[0]["message"])
        self.assertEqual(kept, [])


    def test_listing_availability_classifier_only_marks_explicit_status(self):
        self.assertEqual(connectors.listing_availability_from_page('<p>Sold out</p>'), "unknown")
        self.assertEqual(connectors.listing_availability_from_page('<p>Out of stock</p>'), "unknown")
        self.assertEqual(connectors.listing_availability_from_page('<p>Beautiful vintage jacket</p>'), "unknown")
        self.assertEqual(connectors.listing_availability_from_page(
            '<script type="application/ld+json">{"@type":"Product","offers":{"availability":"https://schema.org/InStock"}}</script>'
        ), "active")

    def test_availability_uses_only_the_primary_product_not_related_products(self):
        page = '''<script type="application/ld+json">{"@graph":[
          {"@type":"Product","url":"https://shop.test/products/main","offers":{"availability":"https://schema.org/InStock"}},
          {"@type":"Product","url":"https://shop.test/products/related","offers":{"availability":"https://schema.org/SoldOut"}}
        ]}</script>'''
        self.assertEqual(connectors.listing_availability_from_page(page, "https://shop.test/products/main"), "active")
        self.assertEqual(connectors.listing_availability_from_page(page, "https://shop.test/products/related"), "sold")

    def test_ambiguous_multiple_products_without_matching_url_remain_unknown(self):
        page = '''<script type="application/ld+json">{"@graph":[
          {"@type":"Product","offers":{"availability":"https://schema.org/InStock"}},
          {"@type":"Product","offers":{"availability":"https://schema.org/SoldOut"}}
        ]}</script>'''
        self.assertEqual(connectors.listing_availability_from_page(page), "unknown")

    def test_shipping_classifier_requires_explicit_us_evidence(self):
        self.assertEqual(
            connectors.us_shipping_status_from_page("<p>We ship to the United States.</p>"),
            "ships_to_us",
        )
        self.assertEqual(
            connectors.us_shipping_status_from_page("<p>We do not ship to the US.</p>"),
            "does_not_ship_to_us",
        )
        self.assertEqual(
            connectors.us_shipping_status_from_page("<p>Shipping information coming soon.</p>"),
            "unknown",
        )

    def test_shipping_classifier_reads_jsonld_destination(self):
        page = '''<script type="application/ld+json">{"@type":"OfferShippingDetails","shippingDestination":{"@type":"DefinedRegion","addressCountry":"US"}}</script>'''
        self.assertEqual(connectors.us_shipping_status_from_page(page), "ships_to_us")

    def test_availability_verifier_marks_only_explicit_sold_and_keeps_unknown(self):
        rows = [
            {"id": "sold", "url": "https://shop.test/sold", "active": True, "availability_status": "active"},
            {"id": "unknown", "url": "https://shop.test/unknown", "active": True, "availability_status": "active"},
        ]
        with mock.patch.object(connectors, "check_listing_availability", side_effect=[
            ("sold", "product_page"), ("unknown", "no_explicit_status")
        ]):
            counts = connectors.verify_listing_availability(rows, limit=2, checked_at="now")
        self.assertEqual(rows[0]["availability_status"], "sold")
        self.assertFalse(rows[0]["active"])
        self.assertEqual(rows[1]["availability_status"], "active")
        self.assertTrue(rows[1]["active"])
        self.assertEqual(counts["sold_confirmed"], 1)

    def test_inventory_policy_excludes_foreign_currency_and_unverified_shipping(self):
        rows = [
            {"id": "gbp", "price": "224.99", "price_currency": "GBP", "active": True},
            {"id": "unknown", "price": "20", "price_currency": "USD", "active": True, "url": "https://shop.test/item"},
            {"id": "us", "price": "30", "price_currency": "USD", "active": True, "us_shipping_status": "ships_to_us"},
        ]
        with mock.patch.object(connectors, "check_us_shipping", return_value="unknown"), \
             mock.patch.object(connectors, "verify_listing_availability", return_value={
                 "availability_checked": 0, "sold_confirmed": 0,
                 "unavailable_confirmed": 0, "availability_not_checked": 0,
             }):
            kept, counts = connectors.apply_listing_policy(rows, {
                "allowed_currencies": ["USD"], "require_us_shipping": True,
                "exclude_unverified_shipping": True, "shipping_check_limit": 10,
            })
        self.assertEqual([row["id"] for row in kept], ["us"])
        self.assertEqual(counts["excluded_non_us_currency"], 1)
        self.assertEqual(counts["excluded_non_us_shipping"], 1)

    def test_inventory_policy_can_retain_unknown_shipping_when_configured(self):
        rows = [{"id": "unknown", "price": "20", "price_currency": "USD", "active": True}]
        with mock.patch.object(connectors, "verify_listing_availability", return_value={
            "availability_checked": 0, "sold_confirmed": 0,
            "unavailable_confirmed": 0, "availability_not_checked": 0,
        }):
            kept, counts = connectors.apply_listing_policy(rows, {
                "allowed_currencies": ["USD"], "require_us_shipping": True,
                "exclude_unverified_shipping": False, "shipping_check_limit": 0,
            })
        self.assertEqual(len(kept), 1)
        self.assertEqual(counts["shipping_unknown"], 1)


    def test_inventory_policy_detects_foreign_currency_symbols_without_metadata(self):
        rows = [
            {"id": "pound", "price": "£224.99", "active": False},
            {"id": "euro", "price": "€80.00", "active": False},
            {"id": "usd", "price": "$45.00", "active": False},
        ]
        kept, counts = connectors.apply_listing_policy(rows, {
            "allowed_currencies": ["USD"], "require_us_shipping": False,
        })
        self.assertEqual([row["id"] for row in kept], [])
        self.assertEqual(counts["excluded_non_us_currency"], 2)
        self.assertEqual(counts["excluded_unknown_currency"], 1)

    def test_inventory_policy_excludes_unknown_currency_instead_of_assuming_usd(self):
        rows = [
            {"id": "unknown", "price": "24.00", "active": False},
            {"id": "usd", "price": "25.00", "price_currency": "USD", "active": False},
        ]
        kept, counts = connectors.apply_listing_policy(rows, {
            "allowed_currencies": ["USD"], "require_us_shipping": False,
        })
        self.assertEqual([row["id"] for row in kept], ["usd"])
        self.assertEqual(counts["excluded_unknown_currency"], 1)


if __name__ == "__main__":
    unittest.main()
