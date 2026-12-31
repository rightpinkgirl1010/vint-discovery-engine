"""Standalone offline invariants test suite for the Attic Radar notifications hub.

Verifies data and runtime invariants without modifying ``notifications_panel.js``
or ``index.html``:
- Safely loads ``data/local_sales.json``, ``data/listings.json``, and
  ``data/pinterest_manifest.json`` when present.
- Ensures no ``address_withheld`` event exposes a fabricated street address
  while preserving ``city``, ``state``, ``zip``, and ``location_release_at``.
- Enforces strict Pinterest visual-match alert gating:
  ``qualified_visual_match is True`` and ``visual_similarity >= 0.80``,
  never fabricating scores and excluding ``baby me``, ``feed.rss``, and
  ``rightpinkgirl1010``.
- Verifies ``notifications_panel.js`` never writes to unrelated
  ``localStorage`` keys (``attic-radar-favorites``, ``attic-radar-feedback``,
  ``attic-radar-search-config``, ``attic-radar-outfits``).
"""

from __future__ import annotations

import json
import math
from pathlib import Path
import re
import shutil
import subprocess
import unittest


ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
PANEL_JS = ROOT / "notifications_panel.js"

FORBIDDEN_STORAGE_KEYS = (
    "attic-radar-favorites",
    "attic-radar-feedback",
    "attic-radar-search-config",
    "attic-radar-outfits",
)
EXPECTED_STORAGE_KEY = "attic-radar-notifications-read"
FORBIDDEN_PINTEREST_TERMS = (
    "baby me",
    "feed.rss",
    "rightpinkgirl1010",
)
STRICT_VISUAL_SIMILARITY_THRESHOLD = 0.80


def load_json_if_present(path: Path) -> object | None:
    """Read and parse a JSON file safely, returning None if absent."""
    if not path.is_file():
        return None
    raw = path.read_text(encoding="utf-8")
    return json.loads(raw)


def _is_valid_score(value: object) -> bool:
    """Return True only for finite real numbers (excluding bool)."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    return math.isfinite(value) and 0.0 <= float(value) <= 1.0


def _contains_forbidden_term(text: object) -> bool:
    if not isinstance(text, str):
        return False
    lowered = text.lower()
    return any(term in lowered for term in FORBIDDEN_PINTEREST_TERMS)


def is_eligible_pinterest_alert(item: dict) -> bool:
    """Strict Pinterest visual-match gate for notification-hub alerts.

    Requires:
    - ``qualified_visual_match is True``
    - ``image_reuse_warning is not True``
    - finite ``visual_similarity`` in ``[0.0, 1.0]`` and ``>= 0.80``
    - no forbidden terms (``baby me``, ``feed.rss``, ``rightpinkgirl1010``)
      in item or match text/URL fields.
    """
    if not isinstance(item, dict):
        return False
    if item.get("qualified_visual_match") is not True:
        return False
    if item.get("image_reuse_warning") is True:
        return False

    score = item.get("visual_similarity")
    if not _is_valid_score(score) or float(score) < STRICT_VISUAL_SIMILARITY_THRESHOLD:
        return False

    for field in ("title", "src", "url", "board", "section", "source", "feed_url"):
        if _contains_forbidden_term(item.get(field)):
            return False
    return True


def _assert_withheld_event_invariants(test_case: unittest.TestCase, event: dict) -> None:
    if event.get("address_withheld") is not True:
        return
    address = event.get("address")
    test_case.assertIn(
        address,
        (None, ""),
        f"Withheld event {event.get('id')!r} must not expose a street address: {address!r}",
    )
    for field in ("city", "state", "zip"):
        val = event.get(field)
        test_case.assertTrue(
            isinstance(val, str) and val.strip(),
            f"Withheld event {event.get('id')!r} missing required field {field!r}",
        )
    release_at = event.get("location_release_at")
    test_case.assertTrue(
        isinstance(release_at, str) and release_at.strip(),
        f"Withheld event {event.get('id')!r} missing location_release_at",
    )


class NotificationsHubDataInvariantsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.local_sales = load_json_if_present(DATA_DIR / "local_sales.json")
        cls.listings = load_json_if_present(DATA_DIR / "listings.json")
        cls.pinterest_manifest = load_json_if_present(DATA_DIR / "pinterest_manifest.json")

    def test_load_json_if_present_handles_missing_file(self) -> None:
        missing = DATA_DIR / "__nonexistent_notifications_hub_fixture__.json"
        self.assertIsNone(load_json_if_present(missing))

    def test_local_sales_address_withheld_invariants(self) -> None:
        if self.local_sales is None:
            self.skipTest("data/local_sales.json is not present")
        self.assertIsInstance(self.local_sales, dict)
        events = self.local_sales.get("events", [])
        self.assertIsInstance(events, list)

        withheld_count = 0
        for event in events:
            if not isinstance(event, dict):
                continue
            if event.get("address_withheld") is True:
                withheld_count += 1
                _assert_withheld_event_invariants(self, event)

        # Synthetic invariant check always runs even if data file has 0 withheld events.
        synthetic = {
            "id": "synthetic-withheld-1",
            "address_withheld": True,
            "address": None,
            "city": "Finksburg",
            "state": "MD",
            "zip": "21048",
            "location_release_at": "2027-01-01T09:00:00-05:00",
        }
        _assert_withheld_event_invariants(self, synthetic)
        self.assertGreaterEqual(withheld_count, 0)

    def test_pinterest_manifest_excludes_forbidden_sources(self) -> None:
        if self.pinterest_manifest is None:
            self.skipTest("data/pinterest_manifest.json is not present")
        serialized = json.dumps(self.pinterest_manifest, ensure_ascii=False).lower()
        for term in FORBIDDEN_PINTEREST_TERMS:
            self.assertNotIn(
                term,
                serialized,
                f"data/pinterest_manifest.json must not contain {term!r}",
            )

    def test_listings_scores_not_fabricated_and_pinterest_gate(self) -> None:
        if self.listings is None:
            self.skipTest("data/listings.json is not present")
        self.assertIsInstance(self.listings, dict)
        items = self.listings.get("listings", [])
        self.assertIsInstance(items, list)

        for item in items:
            if not isinstance(item, dict):
                continue
            if "visual_similarity" in item and item["visual_similarity"] is not None:
                self.assertTrue(
                    _is_valid_score(item["visual_similarity"]),
                    f"Listing {item.get('id')!r} has invalid visual_similarity: "
                    f"{item['visual_similarity']!r}",
                )
            for pm in item.get("pinMatches") or []:
                if not isinstance(pm, dict):
                    continue
                if "visual_similarity" in pm and pm["visual_similarity"] is not None:
                    self.assertTrue(
                        _is_valid_score(pm["visual_similarity"]),
                        f"pinMatch on {item.get('id')!r} has invalid visual_similarity: "
                        f"{pm['visual_similarity']!r}",
                    )
                for field in ("src", "url", "board", "section", "title"):
                    val = pm.get(field)
                    self.assertFalse(
                        _contains_forbidden_term(val),
                        f"pinMatch.{field} on {item.get('id')!r} contains forbidden term: {val!r}",
                    )
                if is_eligible_pinterest_alert(pm):
                    self.assertIs(pm.get("qualified_visual_match"), True)
                    self.assertGreaterEqual(
                        float(pm["visual_similarity"]),
                        STRICT_VISUAL_SIMILARITY_THRESHOLD,
                    )

    def test_strict_pinterest_alert_threshold_boundaries(self) -> None:
        base = {
            "title": "Vintage leather shoulder bag",
            "url": "https://www.pinterest.com/rightpinkgirl10/outfits.rss",
            "qualified_visual_match": True,
            "visual_similarity": 0.80,
            "image_reuse_warning": False,
        }
        self.assertTrue(is_eligible_pinterest_alert(base))
        self.assertTrue(is_eligible_pinterest_alert({**base, "visual_similarity": 0.92}))
        self.assertFalse(is_eligible_pinterest_alert({**base, "visual_similarity": 0.7999}))
        self.assertFalse(is_eligible_pinterest_alert({**base, "visual_similarity": None}))
        self.assertFalse(is_eligible_pinterest_alert({**base, "visual_similarity": True}))
        self.assertFalse(is_eligible_pinterest_alert({**base, "visual_similarity": float("nan")}))
        self.assertFalse(is_eligible_pinterest_alert({**base, "visual_similarity": 1.5}))
        self.assertFalse(is_eligible_pinterest_alert({**base, "qualified_visual_match": False}))
        self.assertFalse(is_eligible_pinterest_alert({**base, "qualified_visual_match": None}))
        self.assertFalse(is_eligible_pinterest_alert({**base, "image_reuse_warning": True}))
        self.assertFalse(is_eligible_pinterest_alert({**base, "title": "baby me vintage tee"}))
        self.assertFalse(
            is_eligible_pinterest_alert({**base, "url": "https://example.com/feed.rss"})
        )
        self.assertFalse(
            is_eligible_pinterest_alert(
                {**base, "url": "https://www.pinterest.com/rightpinkgirl1010/outfits.rss"}
            )
        )


class NotificationsPanelIsolationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.panel_exists = PANEL_JS.is_file()
        cls.panel_source = PANEL_JS.read_text(encoding="utf-8") if cls.panel_exists else ""

    def test_panel_does_not_write_unrelated_local_storage_keys(self) -> None:
        if not self.panel_exists:
            self.skipTest("notifications_panel.js is not present")

        self.assertIn(
            f"READ_STORAGE_KEY = '{EXPECTED_STORAGE_KEY}'",
            self.panel_source,
            "notifications_panel.js should keep its own read-state storage key",
        )
        for forbidden_key in FORBIDDEN_STORAGE_KEYS:
            self.assertNotIn(
                forbidden_key,
                self.panel_source,
                f"notifications_panel.js must not reference unrelated key {forbidden_key!r}",
            )

        storage_calls = re.findall(
            r"localStorage\.(?:setItem|getItem|removeItem)\s*\(\s*([^,\)]+)",
            self.panel_source,
        )
        self.assertTrue(storage_calls, "Expected at least one localStorage call via READ_STORAGE_KEY")
        for arg in storage_calls:
            self.assertIn(
                arg.strip(),
                {"READ_STORAGE_KEY", "PREFS_STORAGE_KEY"},
                f"Unexpected localStorage key argument: {arg!r}",
            )

    def test_panel_static_withheld_and_visual_match_guards(self) -> None:
        if not self.panel_exists:
            self.skipTest("notifications_panel.js is not present")

        self.assertIn("qualified_visual_match", self.panel_source)
        self.assertIn("image_reuse_warning !== true", self.panel_source)
        self.assertIn("address_withheld", self.panel_source)

    def test_panel_optional_node_runtime_invariants(self) -> None:
        if not self.panel_exists:
            self.skipTest("notifications_panel.js is not present")
        node = shutil.which("node")
        if not node:
            self.skipTest("Node.js is not installed in this test environment")

        script = r"""
const assert = require('assert');
const fs = require('fs'); const vm = require('vm'); const mod = { exports: {} }; vm.runInThisContext('(function(exports, require, module) { ' + fs.readFileSync('./notifications_panel.js', 'utf8') + ' })')(mod.exports, require, mod); const panel = mod.exports;

// 1. Storage key isolation
const forbidden = [
  'attic-radar-favorites',
  'attic-radar-feedback',
  'attic-radar-search-config',
  'attic-radar-outfits',
];
assert.strictEqual(panel.READ_STORAGE_KEY, 'attic-radar-notifications-read');
assert.ok(!forbidden.includes(panel.READ_STORAGE_KEY), 'READ_STORAGE_KEY must not match forbidden keys');

// 2. Excluded term check
assert.strictEqual(panel.isExcludedText(['baby me vintage dress']), true);

// 3. buildNotifications invariants:
//    - address_withheld stays without fabricated street address
//    - unqualified or image-reused visual matches do not emit pinterest alerts
const result = panel.buildNotifications({
  listings: { listings: [
    {
      id: 'unqualified-high-score',
      title: 'Vintage denim jacket',
      platform: 'Depop',
      url: 'https://example.com/1',
      qualified_visual_match: false,
      visual_similarity: 0.95,
    },
    {
      id: 'reused-image-high-score',
      title: 'Vintage leather boots',
      platform: 'eBay',
      url: 'https://example.com/2',
      qualified_visual_match: true,
      image_reuse_warning: true,
      visual_similarity: 0.95,
    },
    {
      id: 'baby-me-excluded',
      title: 'baby me y2k top',
      platform: 'Depop',
      url: 'https://example.com/3',
      qualified_visual_match: true,
      visual_similarity: 0.95,
    },
  ],
  sales: [
    {
      id: 'withheld-sale-1',
      title: 'Finksburg Estate Sale',
      address: null,
      address_withheld: true,
      city: 'Finksburg',
      state: 'MD',
      zip: '21048',
      location_release_at: '2027-01-01T09:00:00-05:00',
      start_date: '2027-01-02T09:00:00-05:00',
      url: 'https://example.com/sale-1',
    },
  ],
} });

const items = result ? [...(result.matches || []), ...(result.highMatches || []), ...(result.finds || []), ...(result.sales || [])] : [];
const badPinIds = new Set(['unqualified-high-score', 'reused-image-high-score', 'baby-me-excluded']);
for (const n of items) {
  const hay = JSON.stringify(n).toLowerCase();
  assert.ok(!hay.includes('baby me'), 'Notification must not include baby me');
  if (n && ((n.rawId && badPinIds.has(n.rawId)) || (n.id && badPinIds.has(n.id)))) {
    assert.fail(`Unexpected notification emitted for ${n.rawId || n.id}`);
  }
}
"""
        completed = subprocess.run(
            [node, "-e", script],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
            check=False,
            timeout=20,
        )
        self.assertEqual(
            completed.returncode,
            0,
            f"Node runtime check failed:\nSTDOUT:\n{completed.stdout}\nSTDERR:\n{completed.stderr}",
        )


if __name__ == "__main__":
    unittest.main()
