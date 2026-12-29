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

    def test_keyword_filter(self):
        self.assertEqual(connectors.parse(ATOM, "B", ["purse"]), [])

    def test_blocked_names_and_brands_are_removed(self):
        allowed = {"id": "ok", "title": "Vintage Coogi sweater", "url": "https://example.test/ok"}
        blocked = [
            {"id": "s", "title": "Sean John logo tee", "url": "https://example.test/s"},
            {"id": "a", "title": "Akademiks baggy jeans", "url": "https://example.test/a"},
            {"id": "b", "title": "Akademics vintage shirt", "url": "https://example.test/b"},
            {"id": "c", "title": "Vintage tee", "brand": "Sean John", "url": "https://example.test/c"},
        ]
        self.assertEqual(connectors.dedupe([allowed] + blocked), [allowed])
        self.assertTrue(connectors.contains_blocked_terms("Sean"))
        self.assertTrue(connectors.contains_blocked_terms("Akademiks"))
        self.assertFalse(connectors.contains_blocked_terms("Wu Wear"))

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


if __name__ == "__main__":
    unittest.main()
