import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

from research import parse_articles


class ResearchFeedTests(unittest.TestCase):
    def test_rss_articles_are_research_records(self):
        xml = b'<rss version="2.0"><channel><item><title>Auction report</title><link>https://example.org/story/1?utm_source=rss</link><description>Market update</description><pubDate>Mon, 01 Dec 2025 10:00:00 GMT</pubDate></item></channel></rss>'
        rows = parse_articles(xml, "AuctionDaily", "Auction news")
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["title"], "Auction report")
        self.assertEqual(rows[0]["url"], "https://example.org/story/1")
        self.assertEqual(rows[0]["category"], "Auction news")
        self.assertNotIn("price", rows[0])

    def test_atom_articles(self):
        xml = b'<feed xmlns="http://www.w3.org/2005/Atom"><entry><title>Vintage feature</title><link href="https://example.org/feature"/></entry></feed>'
        self.assertEqual(parse_articles(xml, "Crazy4Me", "Vintage inspiration")[0]["title"], "Vintage feature")

    def test_non_feed_rejected(self):
        with self.assertRaises(ValueError):
            parse_articles(b"<html/>", "Example", "Research")


if __name__ == "__main__":
    unittest.main()
