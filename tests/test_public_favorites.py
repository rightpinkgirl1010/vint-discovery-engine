import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class PublicFavoritesTests(unittest.TestCase):
    def test_frontend_uses_one_click_firebase_and_no_github_issue_flow(self):
        html = (ROOT / "index.html").read_text(encoding="utf-8")
        self.assertIn('src="firebase-config.js"', html)
        self.assertIn('src="attic_radar_shared_favorites.js"', html)
        self.assertIn("AtticRadarSharedFavorites.connect", html)
        self.assertIn("favoriteBackend.setSaved", html)
        self.assertIn("async function toggleFavorite(key)", html)
        self.assertNotIn("issues/new", html)
        self.assertNotIn("FAVORITES_REQUEST_MARKER", html)
        self.assertNotIn("openGitFavoriteRequest", html)
        self.assertNotIn("favoritesSyncTimer", html)

    def test_client_silently_authenticates_and_subscribes_to_live_changes(self):
        client = (ROOT / "attic_radar_shared_favorites.js").read_text(encoding="utf-8")
        self.assertIn("signInAnonymously", client)
        self.assertIn("onSnapshot", client)
        self.assertIn("runTransaction", client)
        self.assertIn("arrayUnion", client)
        self.assertIn("arrayRemove", client)
        self.assertIn("getIds()", client)
        self.assertIn("13.5.1", client)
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
        has_placeholder = "|| null" in config
        has_public_keys = all(k in config for k in ("apiKey", "authDomain", "projectId", "appId"))
        self.assertTrue(has_placeholder or has_public_keys)
        self.assertNotIn("private_key", config.lower())
        self.assertNotIn("service_account", config.lower())

    def test_pages_workflows_publish_client_config_and_security_rules_stay_out_of_site(self):
        collect = (ROOT / ".github/workflows/collect.yml").read_text(encoding="utf-8")
        deploy = (ROOT / ".github/workflows/deploy-pages.yml").read_text(encoding="utf-8")
        self.assertIn("firebase-config.js", collect)
        self.assertIn("attic_radar_shared_favorites.js", collect)
        self.assertIn("firebase-config.js", deploy)
        self.assertIn("attic_radar_shared_favorites.js", deploy)
        self.assertNotIn("cp firestore.rules", collect)
        self.assertNotIn("cp firestore.rules", deploy)

    def test_public_docs_no_longer_require_visitor_github_login(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        setup = (ROOT / "docs/shared-favorites-setup.md").read_text(encoding="utf-8")
        features = (ROOT / "docs/FEATURES.md").read_text(encoding="utf-8")
        self.assertIn("Firebase Anonymous Authentication", readme)
        self.assertIn("Visitors do **not** need a GitHub account", setup)
        self.assertIn("real-time updates", setup)
        self.assertIn("Firestore", features)
        self.assertNotIn("visitor must confirm **Create issue**", features)


if __name__ == "__main__":
    unittest.main()
