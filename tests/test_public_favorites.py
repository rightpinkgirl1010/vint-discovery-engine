import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from process_favorite_requests import (  # noqa: E402
    MARKER,
    apply_request,
    parse_request,
    public_listing_ids,
    request_result_note,
)


class PublicFavoritesTests(unittest.TestCase):
    def test_frontend_uses_git_file_and_issue_confirmation(self):
        html = (ROOT / "index.html").read_text(encoding="utf-8")
        self.assertIn("./data/favorites.json", html)
        self.assertIn("attic-radar-favorite-request:v1", html)
        self.assertIn("issues/new", html)
        self.assertIn("async function refreshGitFavorites()", html)
        self.assertIn("async function initializeFavorites()", html)
        self.assertIn("function toggleFavorite(key)", html)
        self.assertNotIn("/api/favorites", html)
        self.assertNotIn("favorites_config.json", html)

    def test_workflow_has_issue_and_git_permissions_without_cloudflare(self):
        workflow = (ROOT / ".github" / "workflows" / "update-favorites.yml").read_text(encoding="utf-8")
        self.assertIn("issues:", workflow)
        self.assertIn("opened, reopened, edited", workflow)
        self.assertIn("contents: write", workflow)
        self.assertIn("issues: write", workflow)
        self.assertIn("actions: write", workflow)
        self.assertIn("scripts/process_favorite_requests.py", workflow)
        processor = (ROOT / "scripts" / "process_favorite_requests.py").read_text(encoding="utf-8")
        self.assertIn("git", processor.lower())
        self.assertIn('"git", "push", "origin", "HEAD:main"', processor)
        self.assertIn("deploy-pages.yml/dispatches", processor)
        self.assertNotIn("cloudflare", workflow.lower())

    def test_request_parser_and_known_listing_validation(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "data").mkdir()
            (root / "data" / "listings.json").write_text(json.dumps({
                "listings": [
                    {"id": "listing-1", "title": "Vintage Coach bag"},
                    {"id": "blocked-1", "title": "Sean John vintage shirt"},
                    {"id": "listing-2", "title": "Vintage platform shoes"},
                ]
            }), encoding="utf-8")
            allowed = public_listing_ids(root)
        self.assertEqual(allowed, {"listing-1", "listing-2"})
        body = MARKER + '\n{"version":1,"action":"save","ids":["listing-1","listing-2"]}'
        action, ids = parse_request(body)
        self.assertEqual(action, "save")
        self.assertEqual(ids, ["listing-1", "listing-2"])

        current = set()
        updated, accepted, rejected, changed = apply_request(current, action, ids, allowed)
        self.assertEqual(updated, {"listing-1", "listing-2"})
        self.assertEqual(accepted, ["listing-1", "listing-2"])
        self.assertEqual(rejected, [])
        self.assertTrue(changed)

        updated, accepted, rejected, changed = apply_request(
            updated, "remove", ["listing-1", "unknown"], allowed
        )
        self.assertEqual(updated, {"listing-2"})
        self.assertEqual(accepted, ["listing-1"])
        self.assertEqual(rejected, ["unknown"])
        self.assertTrue(changed)

    def test_duplicate_save_is_reported_as_already_saved(self):
        note = request_result_note("save", ["listing-1"], [], {"listing-1"})
        self.assertEqual(
            note,
            "No change was needed; all requested items are already in the public saved-finds list.",
        )

    def test_remove_of_unsaved_item_is_reported_as_noop(self):
        note = request_result_note("remove", ["listing-1"], [], set())
        self.assertEqual(
            note,
            "No change was needed; none of the requested items were in the public saved-finds list.",
        )

    def test_mixed_request_reports_only_actual_changes(self):
        note = request_result_note(
            "save", ["listing-1", "listing-2"], ["unknown"], {"listing-1"}
        )
        self.assertEqual(
            note,
            "Added to the public saved-finds list: 1 item(s). Rejected 1 unknown or unavailable item ID(s).",
        )

    def test_request_rejects_bad_action_and_oversized_batch(self):
        with self.assertRaises(ValueError):
            parse_request(MARKER + '\n{"version":1,"action":"wipe","ids":["listing-1"]}')
        many = ["item-" + str(index) for index in range(101)]
        with self.assertRaises(ValueError):
            parse_request(MARKER + "\n" + json.dumps({"version":1,"action":"save","ids":many}))


if __name__ == "__main__":
    unittest.main()
