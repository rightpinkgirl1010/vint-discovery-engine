import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class PublicFavoritesTests(unittest.TestCase):
    def test_frontend_uses_one_click_cloudflare_and_no_github_issue_flow(self):
        html = (ROOT / "index.html").read_text(encoding="utf-8")
        self.assertIn('src="firebase-config.js"', html)
        self.assertIn('src="attic_radar_shared_favorites.js"', html)
        self.assertIn('src="attic_radar_cloudflare_client.js"', html)
        self.assertIn("ATTIC_RADAR_API_URL", html)
        self.assertIn("AtticRadarSharedFavorites.connect", html)
        self.assertIn("favoriteBackend.setSaved", html)
        self.assertIn("async function toggleFavorite(key)", html)
        self.assertNotIn("issues/new", html)
        self.assertNotIn("FAVORITES_REQUEST_MARKER", html)
        self.assertNotIn("openGitFavoriteRequest", html)
        self.assertNotIn("favoritesSyncTimer", html)

    def test_client_uses_cloudflare_kv_and_migrates_legacy_firebase_once(self):
        client = (ROOT / "attic_radar_shared_favorites.js").read_text(encoding="utf-8")
        self.assertIn("/api/favorites", client)
        self.assertIn("/api/favorites/initialize", client)
        self.assertIn("/api/favorites/toggle", client)
        self.assertIn("setInterval", client)
        self.assertIn("getIds()", client)
        self.assertIn("signInAnonymously", client)
        self.assertIn("getDoc", client)
        self.assertIn("13.5.1", client)
        self.assertNotIn("onSnapshot", client)
        self.assertNotIn("runTransaction", client)
        self.assertNotIn("arrayUnion", client)
        self.assertNotIn("arrayRemove", client)
        self.assertNotIn("window.open", client)
        self.assertNotIn("github.com", client.lower())

    def test_firestore_rules_limit_access_to_one_shared_document(self):
        rules = (ROOT / "firestore.rules").read_text(encoding="utf-8")
        self.assertIn("request.auth.token.firebase.sign_in_provider == 'anonymous'", rules)
        self.assertIn("match /publicData/sharedFavorites", rules)
        self.assertIn("allow get: if isAnonymousVisitor()", rules)
        self.assertIn("allow list: if false", rules)
        self.assertIn("request.resource.data.ids.size() <= 1000", rules)
        self.assertIn("request.resource.data.ids.hasAll(resource.data.ids)", rules)
        self.assertIn("resource.data.ids.hasAll(request.resource.data.ids)", rules)
        self.assertIn("allow delete: if false", rules)
        self.assertNotIn("allow read, write: if true", rules)

    def test_firebase_public_config_has_no_admin_credentials(self):
        config = (ROOT / "firebase-config.js").read_text(encoding="utf-8")
        self.assertIn("ATTIC_RADAR_FIREBASE_CONFIG", config)
        self.assertIn('projectId: "a1233333"', config)
        self.assertNotIn("private_key", config.lower())
        self.assertNotIn("service_account", config.lower())

    def test_pages_workflows_publish_client_config_and_security_rules_stay_out_of_site(self):
        collect = (ROOT / ".github/workflows/collect.yml").read_text(encoding="utf-8")
        self.assertIn("firebase-config.js", collect)
        self.assertIn("attic_radar_shared_favorites.js", collect)
        self.assertNotIn("cp firestore.rules", collect)
        self.assertFalse((ROOT / ".github/workflows/deploy-pages.yml").exists())

    def test_public_docs_no_longer_require_visitor_github_login(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        setup = (ROOT / "docs/shared-favorites-setup.md").read_text(encoding="utf-8")
        features = (ROOT / "docs/FEATURES.md").read_text(encoding="utf-8")
        self.assertIn("Cloudflare Worker", readme)
        self.assertIn("Visitors do not need GitHub accounts", readme)
        self.assertIn("Cloudflare Worker", setup)
        self.assertIn("eventually consistent", setup)
        self.assertIn("Cloudflare KV", features)
        self.assertNotIn("visitor must confirm **Create issue**", features)


if __name__ == "__main__":
    unittest.main()
