import os
import unittest
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock, patch
from urllib.error import URLError

from fastapi import HTTPException
from pydantic import ValidationError
from app import otp
from app.routers import auth, shop


class OtpTests(unittest.TestCase):
    def database(self, fetchone=None, fetchall=None):
        conn = MagicMock()
        cur = conn.cursor.return_value.__enter__.return_value
        cur.fetchone.side_effect = fetchone
        cur.fetchall.return_value = fetchall or []
        context = MagicMock()
        context.return_value.__enter__.return_value = conn
        return context, conn, cur

    def challenge(self, **changes):
        return {
            "id": "challenge-12345678901234567890", "phone": "+919876543210",
            "role": "customer", "code_hash": otp.otp_digest("challenge-12345678901234567890", "123456"),
            "expires_at": datetime.now(timezone.utc) + timedelta(minutes=5),
            "attempts": 0, "consumed": False, **changes,
        }

    def test_indian_number_normalization(self):
        for value in ("9876543210", "+91 98765 43210", "919876543210", "+91 (98765) 43210"):
            self.assertEqual(otp.normalize_phone(value), "+919876543210")

    def test_invalid_and_foreign_numbers_rejected(self):
        with patch.object(otp, "OTP_TEST_ENABLED", False):
            for value in ("1234567890", "+14155552671", "987654321", "+910000000001", "abcdef1234"):
                with self.assertRaises(HTTPException):
                    otp.normalize_phone(value)

    def test_test_numbers_only_in_test_mode(self):
        with patch.object(otp, "OTP_TEST_ENABLED", True):
            self.assertEqual(otp.normalize_phone("0000000001"), "+910000000001")
            with self.assertRaises(HTTPException):
                otp.normalize_phone("0000000004")

    def test_digest_bound_to_challenge(self):
        self.assertNotEqual(otp.otp_digest("one", "123456"), otp.otp_digest("two", "123456"))
        self.assertNotEqual(otp.otp_digest("one", "123456"), otp.otp_digest("one", "123457"))

    def test_request_stores_hash_and_sends_sms(self):
        db, conn, cur = self.database([{"count": 0}])
        with patch.object(otp, "get_db", db), patch.object(otp, "send_sms") as send:
            result = otp.request_otp("9876543210", "customer", "127.0.0.1")
        self.assertEqual(result["expires_in"], 300)
        self.assertEqual(result["resend_after"], 60)
        send.assert_called_once()
        phone, code = send.call_args.args
        self.assertEqual(phone, "+919876543210")
        self.assertRegex(code, r"^[0-9]{6}$")
        insert = next(call.args[1] for call in cur.execute.call_args_list if call.args[0].startswith("INSERT"))
        self.assertEqual(insert[3], otp.otp_digest(result["challenge_id"], code))
        conn.commit.assert_called_once()

    def test_test_request_never_sends_sms(self):
        db, _, _ = self.database([{"count": 0}])
        with patch.object(otp, "get_db", db), patch.object(otp, "OTP_TEST_ENABLED", True), patch.object(otp, "send_sms") as send:
            otp.request_otp("0000000001", "customer", "127.0.0.1")
        send.assert_not_called()

    def test_resend_cooldown(self):
        db, _, _ = self.database([{"count": 0}], [{"created_at": datetime.now(timezone.utc)}])
        with patch.object(otp, "get_db", db), patch.object(otp, "send_sms") as send:
            with self.assertRaises(HTTPException) as error:
                otp.request_otp("9876543210", "customer", "127.0.0.1")
        self.assertEqual(error.exception.status_code, 429)
        send.assert_not_called()

    def test_phone_hourly_limit(self):
        db, _, _ = self.database([{"count": 0}], [{"created_at": datetime.now(timezone.utc) - timedelta(minutes=2)}] * 5)
        with patch.object(otp, "get_db", db), patch.object(otp, "send_sms") as send:
            with self.assertRaises(HTTPException) as error:
                otp.request_otp("9876543210", "shop_owner", "127.0.0.1")
        self.assertEqual(error.exception.status_code, 429)
        send.assert_not_called()

    def test_ip_hourly_limit(self):
        db, _, _ = self.database([{"count": 20}])
        with patch.object(otp, "get_db", db), patch.object(otp, "send_sms") as send:
            with self.assertRaises(HTTPException) as error:
                otp.request_otp("9876543210", "customer", "127.0.0.1")
        self.assertEqual(error.exception.status_code, 429)
        send.assert_not_called()

    def test_valid_otp_consumed(self):
        row = self.challenge()
        db, conn, cur = self.database([row])
        with patch.object(otp, "get_db", db):
            self.assertEqual(otp.consume_otp(row["id"], "123456", "customer"), row["phone"])
        self.assertEqual(cur.execute.call_args.args[1], (True, row["id"]))
        conn.commit.assert_called_once()

    def test_invalid_attempt_committed_before_error(self):
        row = self.challenge()
        db, conn, cur = self.database([row])
        with patch.object(otp, "get_db", db), self.assertRaises(HTTPException):
            otp.consume_otp(row["id"], "000000", "customer")
        conn.commit.assert_called_once()
        self.assertEqual(cur.execute.call_args.args[1], (False, row["id"]))

    def test_fifth_failed_attempt_consumes_challenge(self):
        row = self.challenge(attempts=4)
        db, _, cur = self.database([row])
        with patch.object(otp, "get_db", db), self.assertRaises(HTTPException):
            otp.consume_otp(row["id"], "000000", "customer")
        self.assertEqual(cur.execute.call_args.args[1], (True, row["id"]))

    def test_expired_replayed_locked_and_cross_role_otp_rejected(self):
        for changes in ({"consumed": True}, {"attempts": 5}, {"role": "shop_owner"}, {"expires_at": datetime.now(timezone.utc) - timedelta(seconds=1)}):
            row = self.challenge(**changes)
            db, conn, _ = self.database([row])
            with patch.object(otp, "get_db", db), self.assertRaises(HTTPException):
                otp.consume_otp(row["id"], "123456", "customer")
            conn.commit.assert_not_called()

    def test_development_challenge_rejected_when_bypass_disabled(self):
        row = self.challenge(phone="+910000000001")
        db, _, _ = self.database([row])
        with patch.object(otp, "get_db", db), patch.object(otp, "OTP_TEST_ENABLED", False), self.assertRaises(HTTPException):
            otp.consume_otp(row["id"], "123456", "customer")

    def test_admin_role_not_available_through_otp(self):
        with self.assertRaises(ValidationError):
            auth.OtpRequest(phone="9876543210", role="admin")
        with self.assertRaises(ValidationError):
            auth.OtpVerifyRequest(challenge_id="a" * 30, otp="123456", role="admin")

    def test_legacy_registration_disabled(self):
        with self.assertRaises(HTTPException) as error:
            auth.register(auth.RegisterRequest(email="test@example.com", password="password", full_name="Test"))
        self.assertEqual(error.exception.status_code, 410)

    def test_provider_errors_do_not_expose_secrets(self):
        with patch.object(otp, "TWO_FACTOR_API_KEY", "private-key"), patch.object(otp, "urlopen", side_effect=URLError("private-key")):
            with self.assertRaises(HTTPException) as error:
                otp.send_sms("+919876543210", "123456")
        self.assertNotIn("private-key", str(error.exception.detail))

    def test_provider_template_encoded(self):
        response = MagicMock()
        response.__enter__.return_value.read.return_value = b'{"Status":"Success"}'
        with patch.object(otp, "TWO_FACTOR_API_KEY", "test-key"), patch.object(otp, "TWO_FACTOR_TEMPLATE_NAME", "uyimo pet world"), patch.object(otp, "urlopen", return_value=response) as send:
            otp.send_sms("+919876543210", "123456")
        request = send.call_args.args[0]
        self.assertTrue(request.full_url.endswith("/SMS/919876543210/123456/uyimo%20pet%20world"))
        self.assertEqual(request.method, "POST")

    def test_same_phone_creates_distinct_role_accounts(self):
        for role in ("customer", "shop_owner"):
            row = {"id": 1, "email": "test@mobile.invalid", "phone": "+919876543210", "full_name": "Test", "role": role, "password_hash": "hidden"}
            db, _, cur = self.database([None, row])
            with patch.object(auth, "get_db", db), patch.object(auth, "consume_otp", return_value=row["phone"]), patch.object(auth, "with_shop_status", side_effect=lambda user: user), patch.object(auth, "hash_password", return_value="hash"), patch.object(auth, "create_access_token", return_value="token"):
                result = auth.verify_otp(auth.OtpVerifyRequest(challenge_id="a" * 30, otp="123456", role=role))
            insert = next(call.args[1] for call in cur.execute.call_args_list if call.args[0].startswith("INSERT"))
            self.assertEqual(insert[0], f"919876543210.{role}@mobile.invalid")
            self.assertEqual(result["user"]["role"], role)
            self.assertNotIn("password_hash", result["user"])

    def test_onboarding_requires_shop_owner_session(self):
        dependency = shop.onboard_shop.__defaults__[0].dependency
        with self.assertRaises(HTTPException) as error:
            dependency({"role": "customer"})
        self.assertEqual(error.exception.status_code, 403)

    def test_test_accounts_metadata_only_in_test_mode(self):
        with patch.object(auth, "OTP_TEST_ENABLED", True):
            metadata = auth.otp_test_accounts()
            self.assertTrue(metadata["enabled"])
            self.assertEqual(metadata["otp"], otp.TEST_OTP)
            self.assertEqual(metadata["accounts"], sorted(otp.TEST_NUMBERS))
        with patch.object(auth, "OTP_TEST_ENABLED", False):
            self.assertEqual(auth.otp_test_accounts(), {"enabled": False, "accounts": []})


@unittest.skipUnless(os.getenv("OTP_DB_TESTS") == "1", "Set OTP_DB_TESTS=1 for rollback-only PostgreSQL integration test")
class OtpDatabaseTests(unittest.TestCase):
    def test_full_login_lifecycle_and_role_isolation(self):
        from app.db import get_db
        with get_db() as conn:
            proxy = MagicMock(wraps=conn)
            proxy.commit = MagicMock()

            @contextmanager
            def database():
                yield proxy

            try:
                with patch.object(otp, "get_db", database), patch.object(auth, "get_db", database), patch.object(otp, "OTP_TEST_ENABLED", True), patch.object(auth, "OTP_TEST_ENABLED", True), patch.object(otp, "send_sms") as sms:
                    first = otp.request_otp("0000000003", "customer", "otp-integration-test")
                    with self.assertRaises(HTTPException):
                        otp.consume_otp(first["challenge_id"], otp.TEST_OTP, "shop_owner")
                    with self.assertRaises(HTTPException):
                        otp.consume_otp(first["challenge_id"], "000000", "customer")
                    customer = auth.verify_otp(auth.OtpVerifyRequest(challenge_id=first["challenge_id"], otp=otp.TEST_OTP, role="customer"))
                    self.assertEqual(customer["user"]["role"], "customer")
                    with self.assertRaises(HTTPException):
                        otp.consume_otp(first["challenge_id"], otp.TEST_OTP, "customer")
                    conn.execute("UPDATE auth_otp_challenges SET created_at = created_at - INTERVAL '61 seconds' WHERE id = %s", (first["challenge_id"],))
                    second = otp.request_otp("0000000003", "shop_owner", "otp-integration-test")
                    owner = auth.verify_otp(auth.OtpVerifyRequest(challenge_id=second["challenge_id"], otp=otp.TEST_OTP, role="shop_owner"))
                    self.assertNotEqual(customer["user"]["id"], owner["user"]["id"])
                    self.assertEqual(customer["user"]["phone"], owner["user"]["phone"])
                    self.assertTrue(owner["user"]["needs_shop_onboarding"])
                    sms.assert_not_called()
            finally:
                conn.rollback()


if __name__ == "__main__":
    unittest.main()
