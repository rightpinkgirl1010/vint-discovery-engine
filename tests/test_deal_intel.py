import json
import shutil
import subprocess
import unittest
from pathlib import Path
from urllib.parse import parse_qs, urlparse

REPO_ROOT = Path(__file__).resolve().parents[1]
DEAL_INTEL_JS = REPO_ROOT / "deal_intel.js"
INDEX_HTML = REPO_ROOT / "index.html"


def _run_node(js_body: str) -> dict:
    if not shutil.which("node"):
        raise unittest.SkipTest("node is required to execute deal_intel.js unit tests")
    # Load deal_intel.js via vm.runInThisContext so tests work under both
    # CommonJS and ESM ("type": "module") package.json across Node versions.
    script = (
        'const fs = require("fs");\n'
        'const vm = require("vm");\n'
        f"const code = fs.readFileSync({json.dumps(str(DEAL_INTEL_JS))}, \"utf8\");\n"
        f"vm.runInThisContext(code, {{ filename: {json.dumps(str(DEAL_INTEL_JS))} }});\n"
        "const api = globalThis.AtticRadarDealIntel;\n"
        "const out = (function(){\n"
        f"{js_body}\n"
        "})();\n"
        "console.log(JSON.stringify(out));\n"
    )
    proc = subprocess.run(
        ["node", "-e", script],
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        raise AssertionError(f"node failed ({proc.returncode}):\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}")
    return json.loads(proc.stdout.strip())


class TestDealIntel(unittest.TestCase):
    def test_module_exists_and_parses(self):
        self.assertTrue(DEAL_INTEL_JS.exists(), "deal_intel.js must exist at repo root")
        if shutil.which("node"):
            proc = subprocess.run(
                ["node", "--check", str(DEAL_INTEL_JS)],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, f"node --check failed: {proc.stderr}")

    def test_index_html_loads_deal_intel_script(self):
        if INDEX_HTML.exists():
            html = INDEX_HTML.read_text(encoding="utf-8")
            self.assertIn("deal_intel.js", html)

    def test_normalize_comp_query_strips_noise_and_duplicates(self):
        res = _run_node("""
            return {
                cleaned: api.normalizeCompQuery({
                    brand: "Coach",
                    title: "NWT Coach Vintage Ergo 9025 Hobo Bag!! RARE HTF Size OS Authentic"
                }),
                full: api.buildCompQueryWithNegatives({
                    brand: "Coach",
                    title: "NWT Coach Vintage Ergo 9025 Hobo Bag"
                }),
            };
        """)
        self.assertIn("Coach", res["cleaned"])
        self.assertIn("Ergo", res["cleaned"])
        self.assertIn("9025", res["cleaned"])
        for noise in ("NWT", "RARE", "HTF", "Authentic", "Size"):
            self.assertNotIn(noise.lower(), res["cleaned"].lower())
        for neg in ("-replica", "-inspired", "-dustbag", "-charm", "-box"):
            self.assertIn(neg, res["full"])

    def test_ebay_sold_and_terapeak_urls(self):
        res = _run_node("""
            const item = { brand: "Prada", model: "Nylon Mini", title: "Vintage Prada Nylon Mini Shoulder Bag EUC" };
            return {
                ebay: api.buildEbaySoldUrl(item),
                terapeak: api.buildTerapeakUrl(item),
            };
        """)
        ebay = urlparse(res["ebay"])
        self.assertEqual(ebay.scheme, "https")
        self.assertEqual(ebay.netloc, "www.ebay.com")
        self.assertEqual(ebay.path, "/sch/i.html")
        eqs = parse_qs(ebay.query)
        self.assertEqual(eqs["LH_Sold"], ["1"])
        self.assertEqual(eqs["LH_Complete"], ["1"])
        self.assertIn("-replica", eqs["_nkw"][0])
        self.assertIn("-dustbag", eqs["_nkw"][0])

        tp = urlparse(res["terapeak"])
        self.assertEqual(tp.scheme, "https")
        self.assertEqual(tp.netloc, "www.ebay.com")
        self.assertEqual(tp.path, "/sh/research")
        tqs = parse_qs(tp.query)
        self.assertEqual(tqs["tabName"], ["SOLD"])
        self.assertEqual(tqs["marketplace"], ["EBAY-US"])
        self.assertIn("-inspired", tqs["keywords"][0])

    def test_days_sitting_badges_and_fallbacks(self):
        res = _run_node("""
            const now = Date.parse("2026-12-30T12:00:00Z");
            return {
                offer: api.getSittingBadge({ first_seen: "2026-11-26T12:00:00Z" }, now),
                sitting: api.getSittingBadge({ listed_at: "2026-12-16T12:00:00Z" }, now),
                recent: api.getSittingBadge({ created_at: "2026-12-23T12:00:00Z" }, now),
                fresh: api.getSittingBadge({ date: "2026-12-29T12:00:00Z" }, now),
                listedFallback: api.getSittingBadge({ listed: "2026-11-20T12:00:00Z" }, now),
                missing: api.getSittingBadge({ title: "No date field" }, now),
                invalid: api.getSittingBadge({ listed: "not-a-date" }, now),
            };
        """)
        self.assertEqual(res["offer"]["label"], "Sitting 34d · Offer target")
        self.assertEqual(res["offer"]["level"], "offer-target")
        self.assertEqual(res["sitting"]["label"], "Sitting 14d")
        self.assertEqual(res["sitting"]["level"], "sitting")
        self.assertEqual(res["recent"]["label"], "Listed 7d")
        self.assertEqual(res["fresh"]["label"], "New · <3d")
        self.assertEqual(res["fresh"]["level"], "fresh")
        self.assertEqual(res["listedFallback"]["days"], 40)
        self.assertIsNone(res["missing"])
        self.assertIsNone(res["invalid"])

    def test_shared_status_ar_profile_and_hide_logic(self):
        res = _run_node("""
            const store = {};
            const events = [];
            const prevLS = globalThis.localStorage;
            const prevDispatch = globalThis.dispatchEvent;
            const prevCE = globalThis.CustomEvent;
            globalThis.localStorage = {
                getItem: (k) => (k in store ? store[k] : null),
                setItem: (k, v) => { store[k] = String(v); },
            };
            globalThis.CustomEvent = function(type, init) { this.type = type; this.detail = init && init.detail; };
            globalThis.dispatchEvent = (ev) => { events.push({ type: ev.type, detail: ev.detail }); };
            try {
                store["ar-profile"] = JSON.stringify({ name: "Sister" });
                const person = api.getActivePerson();
                const entry = api.setItemStatus("bag-1", "claimed", { skipRemote: true, updatedAt: "2026-12-30T10:00:00Z" });
                const hideClaimed = api.shouldHideCard(entry, false);
                const watching = api.setItemStatus("bag-2", "watching", { skipRemote: true, by: "Me", updatedAt: "2026-12-30T10:05:00Z" });
                const hideWatching = api.shouldHideCard(watching, false);
                const hideSold = api.shouldHideCard(null, true);
                const merged = api.mergeRemoteStatuses({
                    "bag-1": { status: "pass", by: "Sister", updatedAt: "2026-12-30T11:00:00Z" }
                });
                const updatedEntry = api.getItemStatus("bag-1");
                const cleared = api.setItemStatus("bag-2", "", { skipRemote: true });
                return {
                    person,
                    entry,
                    hideClaimed,
                    hideWatching,
                    hideSold,
                    merged,
                    updatedEntry,
                    cleared,
                    rawStorage: JSON.parse(store[api.STORAGE_KEY]),
                    eventTypes: events.map((e) => e.type),
                };
            } finally {
                globalThis.localStorage = prevLS;
                globalThis.dispatchEvent = prevDispatch;
                globalThis.CustomEvent = prevCE;
            }
        """)
        self.assertEqual(res["person"], "Sister")
        self.assertEqual(res["entry"]["status"], "claimed")
        self.assertEqual(res["entry"]["by"], "Sister")
        self.assertTrue(res["hideClaimed"])
        self.assertFalse(res["hideWatching"])
        self.assertTrue(res["hideSold"])
        self.assertTrue(res["merged"])
        self.assertEqual(res["updatedEntry"]["status"], "pass")
        self.assertIsNone(res["cleared"])
        self.assertNotIn("bag-2", res["rawStorage"])
        self.assertIn("attic-radar:deal-status-updated", res["eventTypes"])


if __name__ == "__main__":
    unittest.main()
