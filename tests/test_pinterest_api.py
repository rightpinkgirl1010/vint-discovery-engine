import unittest
from unittest import mock

from pinterest import api


class PinterestAPITests(unittest.TestCase):
    def test_no_token_is_disabled(self):
        with mock.patch.dict("os.environ", {}, clear=True), mock.patch.object(api, "_request") as request:
            self.assertEqual(api.load_board_pins(), [])
            request.assert_not_called()

    def test_extracts_original_image_url(self):
        media = {"images": {
            "150x150": {"url": "https://img.example/small.jpg"},
            "originals": {"url": "https://img.example/original.jpg"},
        }}
        self.assertEqual(api._image_url(media), "https://img.example/original.jpg")

    @mock.patch.object(api, "_request")
    def test_lists_boards_and_pins_with_board_name(self, request):
        request.side_effect = [
            {"items": [{"id": "123", "name": "bags-baby"}]},
            {"items": [{"id": "p1", "link": "https://www.pinterest.com/pin/1/",
                        "media": {"images": {"originals": {"url": "https://img.example/p.jpg"}}}}]},
        ]
        pins = api.load_board_pins(token="secret")
        self.assertEqual(len(pins), 1)
        self.assertEqual(pins[0]["board"], "bags-baby")
        self.assertEqual(pins[0]["src"], "https://img.example/p.jpg")
        self.assertEqual(request.call_count, 2)


if __name__ == "__main__":
    unittest.main()
