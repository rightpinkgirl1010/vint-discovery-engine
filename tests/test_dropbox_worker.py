import pathlib
import re
import unittest


class DropboxWorkerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = pathlib.Path(__file__).resolve().parent.parent
        cls.worker = (cls.root / "worker.js").read_text(encoding="utf-8")

    def test_all_six_boards_are_enabled_in_feed_and_photo_library(self):
        feed = re.search(r"const BOARDS=(\[[^;]+\]);", self.worker)
        library = re.search(r"const DBX_BOARDS=(\[[^;]+\]);", self.worker)
        self.assertIsNotNone(feed)
        self.assertIsNotNone(library)
        for board in ("Outfits", "Twinkle Toes", "Bags Baby", "On Top", "Bottom Bitches", "WrightCountryQue"):
            self.assertIn(board, feed.group(1))
            self.assertIn(board, library.group(1))

    def test_upload_checks_real_body_size_and_image_signature(self):
        self.assertIn("Invalid Content-Length header.", self.worker)
        self.assertIn("dbxCheckedBody(q.body,name,size)", self.worker)
        self.assertIn("File contents do not match the image file extension.", self.worker)
        self.assertIn("size>25000000", self.worker)

    def test_upload_verifies_dropbox_content_hash_and_removes_mismatch(self):
        self.assertIn("content hash verification failed", self.worker)
        self.assertIn('files/delete_v2', self.worker)


    def test_gallery_api_exposes_cursor_pagination(self):
        self.assertIn("async function dbxListBoardPage", self.worker)
        self.assertIn("has_more:page.has_more", self.worker)
        self.assertIn("cursor:page.cursor", self.worker)
        self.assertIn('u.searchParams.get("board")', self.worker)

    def test_gallery_frontend_fetches_all_pages_for_all_six_boards(self):
        html = (self.root / "index.html").read_text(encoding="utf-8")
        self.assertIn('u.searchParams.set("limit","500")', html)
        self.assertIn("while(hasMore&&pages<1000)", html)
        self.assertIn('u.searchParams.set("cursor",cursor)', html)
        self.assertIn('"WrightCountryQue"', html)


if __name__ == "__main__":
    unittest.main()
