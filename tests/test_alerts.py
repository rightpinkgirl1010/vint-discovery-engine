import json
import pathlib
import tempfile
import unittest
from unittest import mock

import alerts


class AlertTests(unittest.TestCase):
    def test_drop_is_fed_once_and_discord_waits_for_second_run(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(alerts, "DATA", pathlib.Path(folder)), \
                mock.patch.dict("os.environ", {"DISCORD_WEBHOOK_URL": "https://example.invalid/hook"}):
            def save(cost):
                pathlib.Path(folder, "listings.json").write_text(json.dumps(
                    {"listings": [{"id": "a", "title": "Bag & strap", "url": "https://x.example/a", "price": cost}]}))
            pathlib.Path(folder, "bag_price_history.json").write_text(json.dumps({"items": {"a": [{"price": 50}]}}))
            post = mock.Mock()
            save(40)
            self.assertTrue(alerts.main(post))
            post.assert_not_called()
            self.assertFalse(alerts.main(post))
            save(30)
            self.assertTrue(alerts.main(post))
            post.assert_called_once()
            self.assertIn("Bag &amp; strap", pathlib.Path(folder, "alerts.xml").read_text())
