import json
import pathlib
import re
import shutil
import subprocess
import tempfile
import unittest


class FrontendSyntaxTests(unittest.TestCase):
    def test_optional_visual_snapshot_and_favicon_are_present(self):
        root = pathlib.Path(__file__).resolve().parent.parent
        visual_path = root / "data" / "visual_similar.json"
        favicon_path = root / "favicon.svg"
        self.assertTrue(visual_path.is_file())
        self.assertEqual(json.loads(visual_path.read_text(encoding="utf-8")), {})
        self.assertTrue(favicon_path.is_file())
        favicon = favicon_path.read_text(encoding="utf-8")
        self.assertIn("<svg", favicon)
        for html_name in ("index.html", "map.html", "privacy.html"):
            html = (root / html_name).read_text(encoding="utf-8")
            self.assertIn('href="favicon.svg"', html)

    def test_discovery_categories_and_newest_sort_work(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("Node.js is not installed in this test environment")
        html_path = pathlib.Path(__file__).resolve().parent.parent / "index.html"
        document = html_path.read_text(encoding="utf-8")
        script = re.findall(r"<script(?:\s[^>]*)?>([\s\S]*?)</script>", document, re.IGNORECASE)[0]
        category_start = script.index("cat=x=>")
        category_end = script.index(",score=x=>", category_start)
        category = script[category_start + len("cat="):category_end]
        newest_start = script.index("if(sort==='newest'){")
        newest_end = script.index("}if(sort==='price-low')", newest_start) + 1
        newest_sort = script[newest_start:newest_end]
        harness = f"""
const txt=(v,d='')=>v==null||v===''?d:String(v);
const first=(o,ks,d='')=>{{for(const k of ks){{const v=o?.[k];if(v!=null&&v!=='')return v}}return d}};
const title=x=>txt(first(x,['title','name','item_title','product_title']),'Untitled listing');
const desc=x=>txt(first(x,['description','summary','subtitle']));
const cat={category};
const actual=[
  cat({{title:'Vintage Coach shoulder bags'}}),
  cat({{title:'O-ring shoulder strap bag'}}),
  cat({{title:'Low rise boot cut jeans'}}),
  cat({{category:'shoes'}}),
  cat({{title:'Vintage Edwardian cotton petticoat'}}),
  cat({{title:'Vintage short-sleeve sweatshirt'}}),
  cat({{title:'Rugby stripe button-down'}}),
  cat({{title:'Free People Royale Flat - Taupe Grey Size 36'}}),
  cat({{title:'Vintage 1970s Mexican suede poncho'}}),
  cat({{title:'Stir of Echos VHS Tape'}})
];
let sort='newest',all=[{{id:'old',listed:'2026-01-01'}},{{id:'new',listed:'2026-02-01'}}];
{newest_sort}
console.log(JSON.stringify({{actual,order:all.map(x=>x.id)}}));
"""
        result = subprocess.run([node, "-e", harness], capture_output=True, text=True, check=False, timeout=20)
        self.assertEqual(result.returncode, 0, result.stderr or result.stdout)
        self.assertEqual(
            json.loads(result.stdout),
            {"actual": ["handbag", "handbag", "clothing", "shoe", "clothing", "clothing", "clothing", "shoe", "clothing", "other"], "order": ["new", "old"]},
        )

    def test_sold_listings_are_hidden_unless_saved(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("Node.js is not installed in this test environment")
        html_path = pathlib.Path(__file__).resolve().parent.parent / "index.html"
        document = html_path.read_text(encoding="utf-8")
        script = re.findall(r"<script(?:\s[^>]*)?>([\s\S]*?)</script>", document, re.IGNORECASE)[0]
        sold_start = script.index("isSold=x=>")
        visible_start = script.index(",listingVisible=", sold_start)
        sold = script[sold_start + len("isSold="):visible_start]
        visible_end = script.index(";", visible_start)
        visible = script[visible_start + len(",listingVisible="):visible_end]
        harness = f"""
const first=(o,ks,d='')=>{{for(const k of ks){{const v=o?.[k];if(v!=null&&v!=='')return v}}return d}};
const id=x=>String(x.id);
const saved=new Set(['saved-sold']);
const isSold={sold};
const listingVisible={visible};
const rows=[
  {{id:'available',availability_status:'active'}},
  {{id:'unsaved-sold',availability_status:'sold'}},
  {{id:'saved-sold',status:'SOLD OUT'}},
  {{id:'unverified',availability_status:'unverified'}}
];
console.log(JSON.stringify(rows.filter(listingVisible).map(x=>x.id)));
"""
        result = subprocess.run([node, "-e", harness], capture_output=True, text=True, check=False, timeout=20)
        self.assertEqual(result.returncode, 0, result.stderr or result.stdout)
        self.assertEqual(
            json.loads(result.stdout),
            ["available", "saved-sold", "unverified"],
        )

    def test_inline_site_scripts_parse(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("Node.js is not installed in this test environment")
        html_path = pathlib.Path(__file__).resolve().parent.parent / "index.html"
        document = html_path.read_text(encoding="utf-8")
        scripts = re.findall(r"<script(?:\s[^>]*)?>([\s\S]*?)</script>", document, re.IGNORECASE)
        self.assertTrue(scripts, "index.html should contain its application script")
        for index, script in enumerate(scripts):
            with self.subTest(script=index):
                with tempfile.NamedTemporaryFile("w", suffix=".js", encoding="utf-8", delete=False) as tmp:
                    tmp.write(script)
                    script_path = tmp.name
                try:
                    result = subprocess.run(
                        [node, "--check", script_path],
                        capture_output=True, text=True, check=False, timeout=20,
                    )
                    self.assertEqual(result.returncode, 0, result.stderr or result.stdout)
                finally:
                    pathlib.Path(script_path).unlink(missing_ok=True)
    def test_route_planner_uses_event_location_not_date_or_source(self):
        root = pathlib.Path(__file__).resolve().parent.parent
        source = (root / "map_ui_v2.js").read_text(encoding="utf-8")
        self.assertIn("const paragraphs = Array.from(c.querySelectorAll('p'));", source)
        self.assertIn("paragraphs[1]?.textContent", source)
        self.assertIn("c.dataset.routeAddress", source)
        self.assertNotIn("c.querySelector('p')?.textContent", source)
        self.assertIn("filter(Boolean)", source)

    def test_opportunity_score_compare_modal_and_embed_mode(self):
        html_path = pathlib.Path(__file__).resolve().parent.parent / "index.html"
        document = html_path.read_text(encoding="utf-8")
        for token in ("opportunityInfo", "Not scored", "'attic-radar-feedback'", "Exact match", "Original identified", "Strong match", "Not interested", "exportFeedbackJson", "compareModal", "URLSearchParams(location.search).get('embed')==='1'", "'attic-radar-favorites'"):
            self.assertIn(token, document)

    def test_global_search_and_filter_chip_controls_are_present(self):
        html_path = pathlib.Path(__file__).resolve().parent.parent / "index.html"
        document = html_path.read_text(encoding="utf-8")
        for token in ("id=\"clearSearch\"", "active-filter-chips", "data-clear-filter", "e.key==='/'", "e.key==='Enter'", "updateActiveFilterChips"):
            self.assertIn(token, document)
            

if __name__ == "__main__":
    unittest.main()
