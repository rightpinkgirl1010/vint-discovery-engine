import pathlib
import sys
import unittest
from unittest import mock

import requests
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from pinterest import api


def pin(pin_id, title=None):
    return {
        "id": pin_id,
        "title": title or pin_id,
        "link": f"https://www.pinterest.com/pin/{pin_id}/",
        "media": {"images": {"originals": {"url": f"https://img.example/{pin_id}.jpg"}}},
    }


class PinterestAPITests(unittest.TestCase):
    def test_no_token_is_disabled(self):
        with mock.patch.dict("os.environ", {}, clear=True), mock.patch.object(api, "_request") as request:
            self.assertEqual(api.load_board_pins(), [])
            request.assert_not_called()

    def test_supported_secret_names_resolve_to_the_api_access_token(self):
        for name in api.TOKEN_ENV_VARS:
            with self.subTest(name=name), mock.patch.dict("os.environ", {name: "test-token"}, clear=True):
                self.assertEqual(api.access_token(), "test-token")

    def test_retries_rate_limit_and_transient_server_errors(self):
        responses = [
            mock.Mock(status_code=503, headers={}, json=mock.Mock(return_value={})),
            mock.Mock(status_code=200, headers={}, json=mock.Mock(return_value={"items": []})),
        ]
        with mock.patch.object(api.requests, "get", side_effect=responses) as get, \
                mock.patch.object(api.time, "sleep") as sleep:
            self.assertEqual(api._request("/boards", "test-token"), {"items": []})
        self.assertEqual(get.call_count, 2)
        sleep.assert_called_once()

    def test_does_not_retry_invalid_credentials(self):
        response = mock.Mock(status_code=401, headers={})
        response.raise_for_status.side_effect = requests.HTTPError(response=response)
        with mock.patch.object(api.requests, "get", return_value=response) as get, \
                mock.patch.object(api.time, "sleep") as sleep:
            with self.assertRaises(requests.HTTPError):
                api._request("/boards", "test-token")
        get.assert_called_once()
        sleep.assert_not_called()

    def test_extracts_original_image_url(self):
        media = {"images": {
            "150x150": {"url": "https://img.example/small.jpg"},
            "originals": {"url": "https://img.example/original.jpg"},
        }}
        self.assertEqual(api._image_url(media), "https://img.example/original.jpg")

    @mock.patch.object(api, "_request")
    def test_lists_boards_and_pins_with_board_name(self, request):
        request.side_effect = [
            {"items": [{"id": "recipes", "name": "Recipes"}, {"id": "123", "name": "Outfits"}]},  # boards
            {"items": []},  # Recipes sections
            {"items": [pin("recipe-pin")]},  # Recipes board pins
            {"items": [{"id": "sec1", "name": "Coats"}]},  # Outfits sections
            {"items": [pin("p1")]},  # section pins
            {"items": [pin("p1"), pin("p2")]},  # board pins; p1 deduped
        ]
        pins = api.load_board_pins(token="secret")
        self.assertEqual([p["pin_id"] for p in pins], ["recipe-pin", "p1", "p2"])
        self.assertEqual(pins[1]["board"], "Outfits")
        self.assertEqual(pins[1]["src"], "https://img.example/p1.jpg")
        self.assertEqual(request.call_count, 6)

    @mock.patch.object(api, "_request")
    def test_imports_five_requested_boards_and_all_boards_from_wright_account(self, request):
        request.side_effect = [
            {"items": [
                {"id": "outfits", "name": "Outfits"},
                {"id": "toes", "name": "Twinkle Toes"},
                {"id": "bags", "name": "Bags Baby"},
                {"id": "tops", "name": "On Top"},
                {"id": "bottoms", "name": "Bottom Bitches"},
                {"id": "recipes", "name": "Recipes"},
            ]},
            {"items": []}, {"items": [pin("outfits")]},
            {"items": []}, {"items": [pin("toes")]},
            {"items": []}, {"items": [pin("bags")]},
            {"items": []}, {"items": [pin("tops")]},
            {"items": []}, {"items": [pin("bottoms")]},
            {"items": []}, {"items": [pin("recipes")]},
        ]
        pins = api.load_board_pins(token="secret", max_total_pins=100)
        self.assertEqual({p["board"] for p in pins}, {
            "Outfits", "Twinkle Toes", "Bags Baby", "On Top", "Bottom Bitches", "Recipes"
        })
        self.assertEqual(len(pins), 6)

    @mock.patch.object(api, "_request")
    def test_excludes_baby_me_section_but_keeps_other_sections(self, request):
        request.side_effect = [
            {"items": [{"id": "outfits", "name": "Outfits"}]},
            {"items": [
                {"id": "coats", "name": "Outerwear"},
                {"id": "baby", "name": "Baby Me"},
            ]},
            {"items": [pin("coat-1")]},  # Outerwear pins
            {"items": [pin("baby-1")]},  # Baby Me pins
            {"items": [pin("coat-1"), pin("baby-1"), pin("unsectioned")]},
        ]
        pins = api.load_board_pins(token="secret", max_total_pins=3000)
        self.assertEqual({p["pin_id"] for p in pins}, {"coat-1", "unsectioned"})
        self.assertEqual(len(pins), 2)

    @mock.patch.object(api, "_request")
    def test_global_limit_is_three_thousand(self, request):
        request.side_effect = [
            {"items": [{"id": "123", "name": "Outfits"}]},
            {"items": []},  # sections
            {"items": [pin(str(i)) for i in range(100)], "bookmark": "next"},
            {"items": [pin(str(i)) for i in range(100, 200)], "bookmark": "next2"},
            {"items": [pin(str(i)) for i in range(200, 300)]},
        ]
        pins = api.load_board_pins(token="secret", max_total_pins=250)
        self.assertEqual(len(pins), 250)


    @mock.patch.object(api, "_request")
    def test_falls_back_to_next_configured_secret_after_401(self, request):
        unauthorized = requests.HTTPError(
            response=mock.Mock(status_code=401)
        )
        request.side_effect = [
            unauthorized,
            {"items": [{"id": "123", "name": "Outfits"}]},
            {"items": []},
            {"items": [pin("fallback-pin")]},
        ]
        env = {
            "PINTEREST_ACCESS_TOKEN": "expired-token",
            "PINTEREST_API_KEY_TOKEN": "valid-token",
        }
        with mock.patch.dict("os.environ", env, clear=True):
            pins = api.load_board_pins()
        self.assertEqual([item["pin_id"] for item in pins], ["fallback-pin"])
        self.assertEqual(request.call_count, 4)
        self.assertEqual(request.call_args_list[1].args[1], "valid-token")

    @mock.patch.object(api, "_request")
    def test_missing_or_non_http_link_and_none_metadata_normalize_to_empty_strings(self, request):
        p_missing = {"id": "p-missing", "title": None, "description": None, "media": {"images": {"originals": {"url": "http" + "s://testsite/m.jpg"}}}}
        p_bad = {"id": "p-bad", "link": "javascript:alert(1)", "title": None, "description": None, "media": {"images": {"originals": {"url": "http" + "s://testsite/b.jpg"}}}}
        request.side_effect = [
            {"items": [{"id": "123", "name": "Outfits"}]},
            {"items": []},
            {"items": [p_missing, p_bad]},
        ]
        pins = api.load_board_pins(token="secret")
        self.assertEqual(len(pins), 2)
        for item in pins:
            self.assertEqual(item["url"], "")
            self.assertEqual(item["title"], "")
            self.assertEqual(item["description"], "")

    @mock.patch.object(api, "_request")
    def test_excludes_normalized_baby_me_section_variants(self, request):
        request.side_effect = [
            {"items": [{"id": "outfits", "name": "Outfits"}]},
            {"items": [
                {"id": "s1", "name": "Outerwear"},
                {"id": "s2", "name": "Baby  Me"},
                {"id": "s3", "name": "baby-me"},
            ]},
            {"items": [pin("keep-1")]},
            {"items": [pin("drop-1")]},
            {"items": [pin("drop-2")]},
            {"items": [pin("keep-1"), pin("drop-1"), pin("drop-2"), pin("keep-2")]},
        ]
        pins = api.load_board_pins(token="secret", max_total_pins=3000)
        self.assertEqual({p["pin_id"] for p in pins}, {"keep-1", "keep-2"})

    def test_load_board_pins_default_caps_are_three_thousand(self):
        import inspect
        sig = inspect.signature(api.load_board_pins)
        self.assertEqual(sig.parameters["max_pins_per_board"].default, 3000)
        self.assertEqual(sig.parameters["max_total_pins"].default, 3000)


if __name__ == "__main__":
    unittest.main()
