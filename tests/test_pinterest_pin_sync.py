import hashlib, json, sys, tempfile, unittest, urllib.error
from contextlib import redirect_stdout, redirect_stderr
from io import StringIO
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import pinterest_pin_sync as sync

class PinterestPinSyncTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.root=Path(self.tmp.name)/"Pins"; self.root.mkdir()
    def tearDown(self): self.tmp.cleanup()
    def write(self, rel, content=b"same image bytes"):
        path=self.root/Path(rel.replace("\\","/")); path.parent.mkdir(parents=True,exist_ok=True); path.write_bytes(content); return path
    def test_nested_gallery_dl_paths_both_accounts_and_sections(self):
        self.write(r"Outfits\pinterest\rightpinkgirl10\Outfits__pinterest_e1_123456789.jpg",b"a")
        self.write(r"On Top\pinterest\rightpinkgirl10\On_Top__pinterest_e1_223456789.jpg",b"b")
        self.write(r"Bottom Bitches\pinterest\rightpinkgirl10\Bottom_Bitches__pinterest_e1_323456789.jpeg",b"c")
        self.write(r"Bags Baby\pinterest\rightpinkgirl10\Bags_Baby__pinterest_e1_423456789.png",b"d")
        self.write(r"Twinkle Toes\pinterest\rightpinkgirl10\Twinkle_Toes__pinterest_e1_523456789.webp",b"e")
        self.write(r"WrightCountryQue\pinterest\wrightcountryque\Closet__pinterest_623456789.jpg",b"f")
        self.write(r"Other Board\pinterest\rightpinkgirl10\NotAllowed__pinterest_e1_723456789.jpg",b"g")
        rows=sync.scan_local_images(self.root); self.assertEqual({x["category"] for x in rows},set(sync.CATEGORIES)); self.assertEqual(len(rows),6)
    def test_direct_approved_board_folders_are_indexed(self):
        boards = (
            (r"Outfits\outfit-one.jpg", b"outfit"),
            (r"On-Top\top-one.png", b"top"),
            (r"Bottom Bitches\bottom-one.jpeg", b"bottom"),
            (r"bags-baby\bag-one.jpg", b"bag"),
            (r"Twinkle Toes\shoe-one.webp", b"shoes"),
            (r"WrightCountryQue\closet-one.jpg", b"wright"),
        )
        for path, content in boards:
            self.write(path, content)
        self.write(r"Unapproved Board\not-allowed.jpg", b"exclude")
        rows = sync.scan_local_images(self.root)
        self.assertEqual(len(rows), 6)
        self.assertEqual(
            {row["category"] for row in rows},
            {"Outfits", "On Top", "Bottom Bitches", "Bags Baby", "Twinkle Toes", "WrightCountryQue"},
        )

    def test_approved_folders_reject_nested_wrong_accounts(self):
        self.write(r"Outfits\pinterest\somebody_else\outfit.jpg", b"wrong-account-1")
        self.write(r"On-Top\pinterest\wrightcountryque\top.jpg", b"wrong-account-2")
        self.write(r"WrightCountryQue\pinterest\rightpinkgirl10\closet.jpg", b"wrong-account-3")
        self.write(r"Outfits\plain-local-image.jpg", b"approved-direct")
        rows = sync.scan_local_images(self.root)
        self.assertEqual([row["filename"] for row in rows], ["plain-local-image.jpg"])

    def test_gallery_dl_account_path_with_board_after_username(self):
        self.write(r"pinterest\rightpinkgirl10\On_Top\top-one.jpg", b"top")
        self.write(r"pinterest\wrightcountryque\closet\closet-one.jpg", b"closet")
        rows = sync.scan_local_images(self.root)
        self.assertEqual({row["category"] for row in rows}, {"On Top", "WrightCountryQue"})

    def test_board_and_section_mapping_preserves_the_six_approved_groups(self):
        self.assertEqual(sync.board_section("Outfits"), ("Outfits", ""))
        self.assertEqual(sync.board_section("On Top"), ("Outfits", "On Top"))
        self.assertEqual(sync.board_section("Bottom Bitches"), ("Outfits", "Bottom Bitches"))
        self.assertEqual(sync.board_section("Bags Baby"), ("Outfits", "Bags Baby"))
        self.assertEqual(sync.board_section("Twinkle Toes"), ("Outfits", "Twinkle Toes"))
        self.assertEqual(sync.board_section("WrightCountryQue"), ("WrightCountryQue", ""))
        self.assertIsNone(sync.board_section("Unapproved Board"))

    def test_committed_pins_folders_are_discovered_by_the_same_scanner(self):
        repository_pins = Path(__file__).resolve().parents[1] / "Pins"
        rows = sync.scan_local_images(repository_pins)
        self.assertGreater(len(rows), 0)
        expected = {"Bottom Bitches", "On Top", "Bags Baby", "Twinkle Toes"}
        if (repository_pins / "Outfits_web").is_dir():
            expected.add("Outfits")
        self.assertEqual({row["category"] for row in rows}, expected)

    def test_skips_mp4_and_non_images(self):
        self.write(r"Outfits\pinterest\rightpinkgirl10\clip_pinterest_e1_123456789.mp4")
        self.write(r"Outfits\pinterest\rightpinkgirl10\notes.txt")
        self.assertEqual(sync.scan_local_images(self.root),[])
    def test_baby_me_exclusion_encoded_and_path_metadata(self):
        self.write(r"Outfits\pinterest\rightpinkgirl10\Baby_Me_pinterest_e1_123456789.jpg")
        self.write(r"Baby%20Me\pinterest\rightpinkgirl10\Outfits__pinterest_e1_223456789.jpg")
        self.assertTrue(sync.excluded("BABY-ME")); self.assertTrue(sync.excluded("baby%20me"))
        self.assertEqual(sync.scan_local_images(self.root),[])
    def test_feed_rss_rejected_but_exact_scoped_feed_allowed(self):
        self.assertEqual(sync.validate_rss_url(sync.ALLOWED_RSS_URL),sync.ALLOWED_RSS_URL)
        for url in ("https://www.pinterest.com/feed.rss","https://www.pinterest.com/rightpinkgirl10/feed.rss","http://www.pinterest.com/rightpinkgirl10/outfits.rss"):
            with self.assertRaises(ValueError): sync.validate_rss_url(url)
    def test_sha256_and_pin_id_dedup(self):
        self.write(r"Outfits\pinterest\rightpinkgirl10\first_pinterest_e1_123456789.jpg",b"identical")
        self.write(r"Outfits\pinterest\rightpinkgirl10\second_pinterest_e1_223456789.jpg",b"identical")
        rows=sync.scan_local_images(self.root); self.assertEqual(len(rows),1)
        self.assertEqual(rows[0]["sha256"],hashlib.sha256(b"identical").hexdigest())
        other=self.root/"other"/"Outfits"/"pinterest"/"rightpinkgirl10"; other.mkdir(parents=True)
        (other/"a_pinterest_e1_323456789.jpg").write_bytes(b"one"); (other/"b_pinterest_e1_323456789.jpg").write_bytes(b"two")
        rows=sync.scan_local_images(self.root/"other"); self.assertEqual(len(rows),1)
    def test_outfits_web_folder_is_indexed_as_outfits(self):
        self.write(r"Outfits_web\\pinterest_526287906454688433.jpg", b"outfit-web")
        rows = sync.scan_local_images(self.root)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["category"], "Outfits")

    def test_opaque_pinterest_pin_ids_are_supported(self):
        value = "https://www.pinterest.com/pin/e1_AfqPShzl-trWXRAMhQcDz50clKwSaYPjbkEEgXRpRtZSFdHIOFrd/"
        self.assertEqual(sync.pin_id(value), "e1_AfqPShzl-trWXRAMhQcDz50clKwSaYPjbkEEgXRpRtZSFdHIOFrd")

    def test_legacy_rss_cache_items_are_normalized(self):
        pin = "e1_AfqPShzl-trWXRAMhQcDz50clKwSaYPjbkEEgXRpRtZSFdHIOFrd"
        cache = {"updated": "2026-12-29T07:44:58Z", "feeds": [], "items": [{
            "src": "https://i.pinimg.com/236x/test.jpg",
            "pinUrl": "https://www.pinterest.com/pin/" + pin + "/",
            "title": "Chocolate brown vintage outfit",
            "pubDate": "Sun, 20 Dec 2026 00:16:29 GMT",
            "feedUrl": "https://www.pinterest.com/rightpinkgirl10/outfits.rss",
        }]}
        rows = sync.merge_rss_cache(cache, [])
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["pin_id"], pin)
        self.assertEqual(rows[0]["image_url"], "https://i.pinimg.com/236x/test.jpg")
        self.assertEqual(rows[0]["url"], "https://www.pinterest.com/pin/" + pin + "/")
        self.assertEqual(rows[0]["published"], "Sun, 20 Dec 2026 00:16:29 GMT")

    def test_manifest_merges_rss_metadata_into_matching_local_pin(self):
        pin = "e1_AfqPShzl-trWXRAMhQcDz50clKwSaYPjbkEEgXRpRtZSFdHIOFrd"
        local = [{"id": pin, "pin_id": pin, "category": "Bags Baby",
                  "source": "pinterest-local", "file": "Bags Baby/bag.jpg"}]
        rss = [{"id": pin, "pin_id": pin, "category": "Outfits",
                "source": "pinterest-rss", "title": "Chocolate brown vintage outfit",
                "image_url": "https://i.pinimg.com/236x/test.jpg",
                "url": "https://www.pinterest.com/pin/" + pin + "/"}]
        manifest = sync.build_manifest(local, rss)
        self.assertEqual(len(manifest["items"]), 1)
        self.assertEqual(manifest["items"][0]["category"], "Bags Baby")
        self.assertEqual(set(manifest["items"][0]["categories"]), {"Bags Baby", "Outfits"})
        self.assertEqual(manifest["items"][0]["title"], "Chocolate brown vintage outfit")
        self.assertEqual(manifest["local_reference_photos"][0]["image_url"], "https://i.pinimg.com/236x/test.jpg")

    def test_cumulative_rss_merge_preserves_old_and_dedupes(self):
        old=[{"id":"111111111","title":"Old pin","url":"https://www.pinterest.com/pin/111111111/"}]
        new=[{"id":"111111111","title":"Updated old"},{"id":"222222222","title":"New pin"}]
        rows=sync.merge_rss_cache(old,new); self.assertEqual([x["pin_id"] for x in rows],["111111111","222222222"]); self.assertEqual(rows[0]["title"],"Old pin")
    def test_malformed_xml_returns_empty_and_empty_pins_ok(self):
        self.assertEqual(sync.parse_rss(b"<rss><broken>"),[]); self.assertEqual(sync.scan_local_images(self.root/"missing"),[])
    def test_rss_metadata_exclusion(self):
        xml=b'<rss><channel><item><title>Nice coat</title><link>https://www.pinterest.com/pin/123456789/</link><description><![CDATA[<img src="https://i.pinimg.com/originals/test.jpg">]]></description></item><item><title>Baby%20Me outfit</title><link>https://www.pinterest.com/pin/987654321/</link></item></channel></rss>'
        rows=sync.parse_rss(xml)
        self.assertEqual([x["pin_id"] for x in rows],["123456789"])
        self.assertEqual(rows[0]["image_url"],"https://i.pinimg.com/originals/test.jpg")
    def test_http_421_is_misdirected_not_locked_423(self):
        class Fake:
            def __init__(self,code): self.code=code
            def open(self,request,timeout=20): raise urllib.error.HTTPError(request.full_url,self.code,"test",{},None)
        with patch.object(sync.urllib.request,"build_opener",return_value=Fake(421)):
            with self.assertRaises(urllib.error.HTTPError) as e: sync.fetch_allowed_rss()
            self.assertEqual(e.exception.code,421)
        with patch.object(sync.urllib.request,"build_opener",return_value=Fake(423)):
            with self.assertRaises(PermissionError) as e: sync.fetch_allowed_rss()
            self.assertIn("423",str(e.exception))
    def test_blocked_rss_uses_archive_and_exits_zero_without_replacing_cache(self):
        cache=self.root.parent/"cache.json"; output=self.root.parent/"manifest.json"
        old=[{"id":"123456789","pin_id":"123456789","title":"Archived","url":"https://www.pinterest.com/pin/123456789/"}]
        cache.write_text(json.dumps(old),encoding="utf-8"); out=StringIO(); err=StringIO()
        with patch.object(sync,"fetch_allowed_rss",side_effect=PermissionError("HTTP 403")):
            with redirect_stdout(out),redirect_stderr(err):
                code=sync.main(["--pins",str(self.root),"--cache",str(cache),"--output",str(output)])
        self.assertEqual(code,0); self.assertEqual(json.loads(cache.read_text(encoding="utf-8")),old)
        self.assertEqual(json.loads(output.read_text(encoding="utf-8"))["summary"]["rss_pins"],1)
        self.assertIn("existing archive",err.getvalue())
    def test_empty_cache_is_created_when_rss_fetch_is_skipped(self):
        cache=self.root.parent/"cache.json"; output=self.root.parent/"manifest.json"
        self.assertEqual(sync.main(["--pins",str(self.root),"--cache",str(cache),"--output",str(output),"--skip-rss-fetch"]),0)
        self.assertEqual(json.loads(cache.read_text(encoding="utf-8")),[]); self.assertTrue(output.exists())

if __name__=="__main__": unittest.main()
