"""Push notifications (FCM) — device tokens + send plumbing.

Pure/mocked tests — no database, no Firebase credentials, no network. The
`messaging` module is replaced with a stub, so firebase-admin is not required
to run this file.
"""
import unittest
from unittest.mock import MagicMock, patch

from app.services import fcm


class FakeCursor:
    def __init__(self, rows_by_marker=None):
        self.queries = []
        self.rows_by_marker = rows_by_marker or []
        self._last = []

    def execute(self, sql, params=None):
        self.queries.append((sql, params))
        self._last = []
        for marker, rows in self.rows_by_marker:
            if marker in sql:
                self._last = rows

    def fetchall(self):
        return self._last

    def fetchone(self):
        return self._last[0] if self._last else None


def fresh_schema():
    fcm._schema_done = False


class TokenRegistryTests(unittest.TestCase):
    def setUp(self):
        fresh_schema()

    def test_ensures_schema_once(self):
        cur = FakeCursor()
        fcm.register_token(cur, "tok-aaa", "android", 7)
        fcm.register_token(cur, "tok-bbb", "android", 8)
        ddl = [q for q, _ in cur.queries if "CREATE TABLE IF NOT EXISTS device_tokens" in q]
        self.assertEqual(len(ddl), 1)

    def test_register_upserts_and_binds_user(self):
        cur = FakeCursor()
        fcm.register_token(cur, "tok-aaa", "android", 7)
        upserts = [q for q, p in cur.queries if "ON CONFLICT (token) DO UPDATE" in q]
        self.assertEqual(len(upserts), 1)
        self.assertEqual(cur.queries[-1][1], ("tok-aaa", 7, "android"))

    def test_anonymous_registration_keeps_user_null(self):
        cur = FakeCursor()
        fcm.register_token(cur, "tok-anon", "android", None)
        self.assertEqual(cur.queries[-1][1], ("tok-anon", None, "android"))

    def test_remove_token(self):
        cur = FakeCursor()
        fcm.remove_token(cur, "tok-aaa")
        self.assertIn("DELETE FROM device_tokens", cur.queries[-1][0])

    def test_tokens_for_user(self):
        cur = FakeCursor(rows_by_marker=[("SELECT token FROM device_tokens", [{"token": "t1"}, {"token": "t2"}])])
        self.assertEqual(fcm.tokens_for_user(cur, 7), ["t1", "t2"])


class FakeUnregistered(Exception):
    pass


class FakeSendResponse:
    def __init__(self, exception=None):
        self.exception = exception


class FakeBatch:
    def __init__(self, responses):
        self.responses = responses
        self.success_count = sum(1 for r in responses if r.exception is None)


class FakeMessaging:
    """Stub for firebase_admin.messaging — records sent messages."""

    UnregisteredError = FakeUnregistered

    def __init__(self, exceptions=None):
        self.sent = []
        self._exceptions = exceptions or []
        self.Notification = lambda **kw: kw
        self.MulticastMessage = lambda **kw: kw

    def send_each_for_multicast(self, message):
        self.sent.append(message)
        return FakeBatch([FakeSendResponse(e) for e in self._exceptions])


class SendTests(unittest.TestCase):
    def setUp(self):
        fresh_schema()

    def test_noop_without_messaging(self):
        self.assertEqual(fcm.send_to_tokens(["t1"], "hi", "body", messaging=None), 0)

    def test_send_success(self):
        m = FakeMessaging([None, None])
        sent = fcm.send_to_tokens(["t1", "t2"], "Title", "Body", {"deep_link": "/m/orders"}, messaging=m)
        self.assertEqual(sent, 2)
        self.assertEqual(m.sent[0]["notification"]["title"], "Title")
        self.assertEqual(m.sent[0]["data"], {"deep_link": "/m/orders"})

    def test_stale_tokens_pruned(self):
        m = FakeMessaging([FakeUnregistered("gone"), None])
        cur = FakeCursor()
        with patch("app.services.fcm.get_db") as get_db:
            conn = MagicMock()
            conn.cursor.return_value.__enter__.return_value = cur
            get_db.return_value.__enter__.return_value = conn
            sent = fcm.send_to_tokens(["dead", "live"], "t", "b", messaging=m)
        self.assertEqual(sent, 1)
        deletes = [p for q, p in cur.queries if "DELETE FROM device_tokens" in q]
        self.assertEqual(deletes, [("dead",)])

    def test_notify_user_noop_when_unconfigured(self):
        # FIREBASE_SERVICE_ACCOUNT_JSON unset → _firebase_app() None → no thread.
        fcm._init_done = False
        fcm._app = None
        with patch("app.services.fcm.threading.Thread") as thread:
            fcm.notify_user(7, "t", "b")
        thread.assert_not_called()


if __name__ == "__main__":
    unittest.main()
