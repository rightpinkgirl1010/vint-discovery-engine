import json
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

import historical_sales
from location.sales import enrich_sale_events, load_local_sales_seeds


class LocalSalesSeedsTests(unittest.TestCase):
    def test_local_sales_seeds_cover_verified_regional_sources(self):
        seeds = load_local_sales_seeds("data/local_sales_seeds.json")
        urls = {row["url"] for row in seeds}
        required_substrings = (
            "carrollcountyagcenter.com/event-calendar/",
            "chartreuseandco.com/tag-sales/",
            "visitdelray.com/latest-events/",
            "dtcexpocenter.com/event/dc-big-flea-january-2027/",
            "washingtonwintershow.org/2027-show",
            "gatewayauction.com/auctions/january-2-2027-estate-auction-home-and-garden/",
            "atticoverflow.com/estate-sales",
            "eventeny.com/events/december-baltimore-bound-market-36065/",
            "events.humanitix.com/totally-rad-vintage-fest-baltimore",
            "fleamarkethours.com/maryland/",
            "thestrasburgemporium.com/",
            "i81fleamarket.nova-antiques.com/",
            "estatesales.net/MD/Frederick",
            "estatesales.net/MD/Hagerstown",
            "estatesales.net/MD/Westminster",
            "estatesales.net/MD/Rockville",
            "estatesales.net/MD/Gaithersburg",
            "estatesales.net/MD/Bethesda/20814",
            "estatesales.net/MD/Bethesda/20817",
            "estatesales.net/MD/Baltimore",
            "estatesales.net/VA/Leesburg",
            "estatesales.net/VA/Alexandria",
            "estatesales.net/PA/Gettysburg",
            "estatesales.net/PA/Chambersburg",
            "estatesales.org/estate-sales/MD/Frederick",
            "estatesales.org/estate-sales/pa/gettysburg",
            "auctionzip.com/MD-Auctioneers/",
            "fredericknewspost.com/",
            "classifieds.gannettclassifieds.com/marketplace/hag",
            "carrollcountytimes.com", 
            "hocomo.com/classifieds-hocomo",
            "thecatoctinbanner.com/classifieds/",
        )
        for token in required_substrings:
            self.assertTrue(any(token in url for url in urls), f"Missing seed for {token}")

        raw = json.loads(pathlib.Path("data/local_sales_seeds.json").read_text(encoding="utf-8"))
        policy = raw["policy"]
        self.assertTrue(policy["respect_robots_txt"])
        self.assertTrue(policy["preserve_withheld_address_events"])
        self.assertEqual(policy["stop_on_http_status"], [401, 403, 423])

    def test_historical_sales_parses_pa_and_wv_locations(self):
        self.assertEqual(
            historical_sales._location_from_url("https://www.estatesales.net/PA/Gettysburg/17325"),
            ("Gettysburg", "PA", "17325"),
        )
        self.assertEqual(
            historical_sales._location_from_url("https://www.estatesales.net/PA/Chambersburg"),
            ("Chambersburg", "PA", ""),
        )
        self.assertIn("https://www.estatesales.net/PA/Gettysburg", historical_sales.SEEDS)
        self.assertIn("https://www.estatesales.net/PA/Chambersburg", historical_sales.SEEDS)
        self.assertIn("https://www.estatesales.net/MD/Bethesda/20817", historical_sales.SEEDS)
        self.assertIn("https://carrollcountyagcenter.com/event-calendar/", historical_sales._all_seeds())

    def test_withheld_address_sale_preserved_with_city_zip_context(self):
        sale = {
            "id": "esnet-test-withheld",
            "title": "Sample Estate Sale",
            "event_type": "public_sale",
            "start_date": "2027-01-02",
            "end_date": "2027-01-03",
            "hours": "Sat–Sun 9:00 AM–2:00 PM",
            "city": "Lutherville Timonium",
            "state": "MD",
            "zip": "21093",
            "address": None,
            "address_withheld": True,
            "location_release_at": "2027-01-01T09:00:00-05:00",
            "organizer": "Example Estate Co",
            "source_url": "https://www.estatesales.net/MD/Lutherville-Timonium/21093/5198307",
        }
        enriched = enrich_sale_events([sale], cache_path="/tmp/nonexistent_test_geocode_cache.json")
        self.assertEqual(len(enriched), 1)
        row = enriched[0]
        self.assertIsNone(row["address"])
        self.assertEqual(row["geocode_status"], "location_not_specific")
        self.assertEqual(row["location_scope"], "city_zip")
        self.assertEqual(row["start_date"], "2027-01-02")
        self.assertEqual(row["hours"], "Sat–Sun 9:00 AM–2:00 PM")
        self.assertEqual(row["city"], "Lutherville Timonium")
        self.assertEqual(row["state"], "MD")
        self.assertEqual(row["zip"], "21093")
        self.assertEqual(row["location_release_at"], "2027-01-01T09:00:00-05:00")
        self.assertEqual(row["address_release_at"], "2027-01-01T09:00:00-05:00")
        self.assertIsNone(row["latitude"])
        self.assertIsNone(row["longitude"])
        self.assertEqual(row["organizer"], "Example Estate Co")
        self.assertEqual(row["source_url"], sale["source_url"])


if __name__ == "__main__":
    unittest.main()
