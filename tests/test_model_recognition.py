import unittest
from model_recognition import build_snapshot, recognize_listing


MODELS = [
    {"id":"coach-soho","category":"bag","brand":"Coach","model":"Soho","era":"2000s","aliases":["Coach Soho","Soho flap bag"],"features":["shoulder bag"]},
    {"id":"dior-saddle","category":"bag","brand":"Dior","model":"Saddle","era":"1999 onward","aliases":["Dior Saddle"],"features":["curved silhouette"]},
    {"id":"drmartens-1460","category":"shoe","brand":"Dr. Martens","model":"1460","era":"1960 onward","aliases":["Dr Martens 1460"],"features":["eight eye boot"]}
]


class ModelRecognitionTests(unittest.TestCase):
    def test_explicit_title_alias_is_highest_evidence(self):
        matches = recognize_listing({"title":"Vintage Coach Soho shoulder bag"}, MODELS)
        self.assertEqual(matches[0]["model_id"], "coach-soho")
        self.assertEqual(matches[0]["evidence_field"], "title")
        self.assertEqual(matches[0]["confidence"], 0.98)

    def test_description_alias_is_lower_evidence(self):
        matches = recognize_listing({"title":"Vintage leather shoulder bag","description":"Authentic listing says Dior Saddle style"}, MODELS)
        self.assertEqual(matches[0]["model_id"], "dior-saddle")
        self.assertEqual(matches[0]["evidence_field"], "description")
        self.assertEqual(matches[0]["confidence"], 0.88)

    def test_generic_words_do_not_create_false_model_hits(self):
        self.assertEqual(recognize_listing({"title":"Vintage saddle bag and coach leather purse"}, MODELS), [])

    def test_alias_matching_is_case_insensitive_and_boundary_safe(self):
        matches = recognize_listing({"title":"DR MARTENS 1460 boots"}, MODELS)
        self.assertEqual(matches[0]["model_id"], "drmartens-1460")
        self.assertEqual(recognize_listing({"title":"Coach Sohoish bag"}, MODELS), [])

    def test_snapshot_keeps_matches_separate_from_pinterest_scores(self):
        snapshot = build_snapshot([{"id":"1","title":"Coach Soho bag","pinMatches":[]},{"id":"2","title":"Black leather purse"}], {"version":1,"models":MODELS})
        self.assertEqual(snapshot["listing_count"], 2)
        self.assertEqual(snapshot["recognized_listing_count"], 1)
        self.assertEqual(snapshot["matches"][0]["matches"][0]["model_id"], "coach-soho")
        self.assertIn("explicit title/description alias matching only", snapshot["recognition_method"])


if __name__ == "__main__":
    unittest.main()
