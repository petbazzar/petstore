"""Pet view dedupe: one view per unique viewer per UTC day per listing.

Pure-derivation tests for _viewer_key — no database or network required.
"""
import unittest
from datetime import date, datetime, timezone
from unittest.mock import patch

from app.routers.pet_discovery import _viewer_key


class ViewerKeyTests(unittest.TestCase):
    def test_logged_in_user_key(self):
        key = _viewer_key({"id": 7}, None)
        today = datetime.now(timezone.utc).date().isoformat()
        self.assertEqual(key, f"user:7:{today}")

    def test_anonymous_viewer_key(self):
        key = _viewer_key(None, "abc-uuid-123")
        today = datetime.now(timezone.utc).date().isoformat()
        self.assertEqual(key, f"anon:abc-uuid-123:{today}")

    def test_user_takes_priority_over_viewer_param(self):
        key = _viewer_key({"id": 7}, "abc")
        self.assertTrue(key.startswith("user:7:"))

    def test_no_identity_returns_none(self):
        self.assertIsNone(_viewer_key(None, None))
        self.assertIsNone(_viewer_key(None, ""))

    def test_key_rolls_over_each_day(self):
        user = {"id": 7}
        day1 = _viewer_key(user, None)
        tomorrow = date.fromordinal(date.today().toordinal() + 1)
        with patch("app.routers.pet_discovery.datetime") as mock_dt:
            mock_dt.now.return_value = datetime(
                tomorrow.year, tomorrow.month, tomorrow.day, tzinfo=timezone.utc
            )
            day2 = _viewer_key(user, None)
        self.assertNotEqual(day1, day2)
        self.assertEqual(day2, f"user:7:{tomorrow.isoformat()}")

    def test_long_viewer_id_truncated(self):
        key = _viewer_key(None, "x" * 200)
        # anon: + 48 chars + : + YYYY-MM-DD
        self.assertEqual(len(key), 5 + 48 + 1 + 10)


if __name__ == "__main__":
    unittest.main()
