import pathlib
import shutil
import subprocess
import unittest


ROOT = pathlib.Path(__file__).resolve().parent.parent


class PublicFavoritesTests(unittest.TestCase):
    def test_saved_finds_use_shared_worker_when_configured_and_label_local_fallback(self):
        html = (ROOT / "index.html").read_text(encoding="utf-8")
        self.assertIn("./data/favorites_config.json", html)
        self.assertIn("/api/favorites", html)
        self.assertIn("async function refreshSharedFavorites()", html)
        self.assertIn("async function initializeFavorites()", html)
        self.assertIn("async function toggleFavorite(key)", html)
        self.assertIn("Device-only fallback: these saves stay in this browser", html)
        self.assertIn("Shared list connected. Everyone visiting the public site sees the same saved finds.", html)
        self.assertIn("localStorage.getItem('attic-radar-favorites'", html)
        self.assertIn("localStorage.setItem('attic-radar-favorites'", html)
        self.assertIn("attic-radar:import-favorites", html)

    def test_public_shared_worker_config_is_explicitly_blank_until_deployed(self):
        import json
        config = json.loads((ROOT / "data" / "favorites_config.json").read_text(encoding="utf-8"))
        self.assertIn("api_url", config)
        # An empty URL is a deliberate device-only fallback, not a fake shared backend.
        if not config["api_url"]:
            html = (ROOT / "index.html").read_text(encoding="utf-8")
            self.assertIn("Device-only fallback", html)

    def test_database_schema_has_unique_shared_item_ids(self):
        schema = (ROOT / "worker" / "migrations" / "0001_create_favorites.sql").read_text(encoding="utf-8")
        self.assertIn("CREATE TABLE IF NOT EXISTS favorites", schema)
        self.assertIn("item_id TEXT PRIMARY KEY", schema)

    def test_worker_syntax_and_public_read_write_behavior(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("Node.js is not installed in this test environment")

        worker = ROOT / "worker" / "favorites.mjs"
        syntax = subprocess.run(
            [node, "--check", str(worker)],
            capture_output=True, text=True, check=False, timeout=20,
        )
        self.assertEqual(syntax.returncode, 0, syntax.stderr or syntax.stdout)

        harness = r"""
const assert = await import('node:assert/strict');
const { pathToFileURL } = await import('node:url');
const moduleUrl = pathToFileURL(process.argv[1]).href;
const worker = (await import(moduleUrl)).default;
const rows = new Map();
const env = {
  ALLOWED_ORIGINS: 'https://rightpinkgirl1010.github.io',
  DB: {
    prepare(sql) {
      return {
        values: [],
        bind(...values) { this.values = values; return this; },
        async all() {
          return { results: [...rows.keys()].map(item_id => ({ item_id })) };
        },
        async first() {
          return { count: rows.size };
        },
        async run() {
          const id = this.values[0];
          if (sql.includes('INSERT OR IGNORE')) rows.set(id, true);
          if (sql.includes('DELETE FROM favorites')) rows.delete(id);
          return { success: true };
        },
      };
    },
  },
};
const origin = 'https://rightpinkgirl1010.github.io';
const get = () => worker.fetch(new Request('https://api.example/api/favorites', {
  method: 'GET', headers: { Origin: origin },
}), env);
let response = await get();
assert.equal(response.status, 200);
assert.deepEqual((await response.json()).favorites, []);
response = await worker.fetch(new Request('https://api.example/api/favorites', {
  method: 'POST',
  headers: { Origin: origin, 'Content-Type': 'application/json' },
  body: JSON.stringify({ id: 'listing-123', saved: true }),
}), env);
assert.equal(response.status, 200);
assert.equal((await response.json()).saved, true);
response = await get();
assert.deepEqual((await response.json()).favorites, ['listing-123']);
await worker.fetch(new Request('https://api.example/api/favorites', {
  method: 'POST',
  headers: { Origin: origin, 'Content-Type': 'application/json' },
  body: JSON.stringify({ id: 'listing-123', saved: false }),
}), env);
response = await get();
assert.deepEqual((await response.json()).favorites, []);
response = await worker.fetch(new Request('https://api.example/api/favorites', {
  method: 'POST',
  headers: { Origin: origin, 'Content-Type': 'application/json' },
  body: JSON.stringify({ id: '', saved: true }),
}), env);
assert.equal(response.status, 400);
response = await worker.fetch(new Request('https://api.example/api/favorites', {
  method: 'GET', headers: { Origin: 'https://not-attic-radar.example' },
}), env);
assert.equal(response.status, 403);
console.log('shared favorites Worker checks passed');
"""
        result = subprocess.run(
            [node, "--input-type=module", "-e", harness, str(worker)],
            capture_output=True, text=True, check=False, timeout=20,
        )
        self.assertEqual(result.returncode, 0, result.stderr or result.stdout)


if __name__ == "__main__":
    unittest.main()
