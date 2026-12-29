import json
import pathlib
import re
import unittest


ROOT = pathlib.Path(__file__).resolve().parent.parent
EXCLUDED = re.compile(r"\b(?:sean(?:\s+john)?|akademiks)\b", re.I)


def normalized(value):
    return str(value or "").replace("+", " ").replace("%20", " ").replace("%2F", "/")


class PublicFeaturedSnapshotExclusionTests(unittest.TestCase):
    def test_published_featured_listings_and_searches_contain_no_excluded_names(self):
        snapshot = json.loads((ROOT / "data" / "featured.json").read_text(encoding="utf-8"))
        for row in snapshot.get("listings", []):
            text = " ".join(normalized(row.get(field)) for field in (
                "title", "description", "brand", "brand_name", "maker",
                "manufacturer", "model", "model_name",
            ))
            self.assertIsNone(EXCLUDED.search(text), msg=f"Excluded public listing: {row.get('id')}")

        for row in snapshot.get("searches", []):
            text = " ".join(normalized(row.get(field)) for field in ("name", "url", "query", "brand"))
            self.assertIsNone(EXCLUDED.search(text), msg=f"Excluded public search: {row.get('name')}")

        self.assertEqual(snapshot.get("searches_total"), len(snapshot.get("searches", [])))


if __name__ == "__main__":
    unittest.main()
