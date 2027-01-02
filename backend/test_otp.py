import http.client
import json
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
    def setUp(self):
        for patcher in (
            patch.object(otp, "ensure_otp_schema"),
            patch.object(otp, "OTP_CHANNEL", "sms"),
            patch.object(otp, "OTP_TEST_UNIVERSAL_CODE", ""),
            patch.object(otp, "RESEND_API_KEY", ""),
        ):
            patcher.start()
            self.addCleanup(patcher.stop)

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
            "channel": "sms", "destination": "+919876543210", "role": "customer", "code_hash": otp.otp_digest("challenge-12345678901234567890", "123456"),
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
            self.assertEqual(otp.consume_otp(row["id"], "123456", "customer"), {"channel": "sms", "destination": row["phone"], "phone": row["phone"]})
        self.assertEqual(cur.execute.call_args.args[1], (True, row["id"]))
        conn.commit.assert_called_once()

    def test_universal_code_verifies_test_destination_challenge(self):
        row = self.challenge(phone="+910000000001", destination="test1@uyimo.test",
                             code_hash=otp.otp_digest("challenge-12345678901234567890", otp.TEST_OTP))
        db, _, _ = self.database([row])
        with patch.object(otp, "get_db", db), patch.object(otp, "OTP_TEST_ENABLED", True), \
             patch.object(otp, "OTP_TEST_UNIVERSAL_CODE", "091295"):
            self.assertEqual(otp.consume_otp(row["id"], "091295", "customer")["destination"], "test1@uyimo.test")

    def test_universal_code_not_accepted_when_unset(self):
        row = self.challenge(code_hash=otp.otp_digest("challenge-12345678901234567890", "654321"))
        db, _, _ = self.database([row])
        with patch.object(otp, "get_db", db), patch.object(otp, "OTP_TEST_UNIVERSAL_CODE", ""):
            with self.assertRaises(HTTPException):
                otp.consume_otp(row["id"], "091295", "customer")

    def test_legacy_challenge_without_destination_uses_phone(self):
        row = self.challenge(destination=None)
        db, _, _ = self.database([row])
        with patch.object(otp, "get_db", db):
            self.assertEqual(otp.consume_otp(row["id"], "123456", "customer")["destination"], row["phone"])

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
        for changes in ({"phone": "+910000000001", "destination": "+910000000001"}, {"channel": "email", "destination": "test1@uyimo.test"}):
            row = self.challenge(**changes)
            db, _, _ = self.database([row])
            with patch.object(otp, "get_db", db), patch.object(otp, "OTP_TEST_ENABLED", False), self.assertRaises(HTTPException):
                otp.consume_otp(row["id"], "123456", "customer")

    def test_email_normalization(self):
        self.assertEqual(otp.normalize_email("  Owner.Name+pets@Example.CO.in "), "owner.name+pets@example.co.in")
        with patch.object(otp, "OTP_TEST_ENABLED", False):
            for value in ("plainaddress", "a@b", "a@@example.com", "a b@example.com", "x@example.com\nBcc: y@example.com", "test1@uyimo.test", "a" * 250 + "@example.com"):
                with self.assertRaises(HTTPException):
                    otp.normalize_email(value)
        with patch.object(otp, "OTP_TEST_ENABLED", True):
            self.assertEqual(otp.normalize_email("TEST1@uyimo.test"), "test1@uyimo.test")

    def test_email_request_sends_email_and_stores_phone(self):
        db, _, cur = self.database([{"count": 0}])
        with patch.object(otp, "OTP_CHANNEL", "email"), patch.object(otp, "get_db", db), patch.object(otp, "send_email") as send, patch.object(otp, "send_sms") as sms:
            result = otp.request_otp("9876543210", "customer", "127.0.0.1", "Owner@Example.com")
        sms.assert_not_called()
        email, code = send.call_args.args
        self.assertEqual(email, "owner@example.com")
        self.assertEqual((result["channel"], result["destination"]), ("email", "owner@example.com"))
        insert = next(call.args[1] for call in cur.execute.call_args_list if call.args[0].startswith("INSERT"))
        self.assertEqual(insert[1], "+919876543210")
        self.assertEqual(insert[3], otp.otp_digest(result["challenge_id"], code))
        self.assertEqual(insert[6:], ("email", "owner@example.com"))
        limit = next(call.args[1] for call in cur.execute.call_args_list if "destination = %s AND created_at" in call.args[0])
        self.assertEqual(limit[0], "owner@example.com")

    def test_email_request_requires_email_and_valid_phone(self):
        with patch.object(otp, "OTP_CHANNEL", "email"), patch.object(otp, "send_email") as send:
            for phone, email in (("9876543210", None), ("9876543210", ""), ("12345", "owner@example.com")):
                with self.assertRaises(HTTPException) as error:
                    otp.request_otp(phone, "customer", "127.0.0.1", email)
                self.assertEqual(error.exception.status_code, 422)
        send.assert_not_called()

    def test_sms_request_requires_phone(self):
        with patch.object(otp, "send_sms") as send:
            for phone in (None, ""):
                with self.assertRaises(HTTPException) as error:
                    otp.request_otp(phone, "customer", "127.0.0.1")
                self.assertEqual(error.exception.status_code, 422)
        send.assert_not_called()

    def test_email_request_without_phone_returns_mobile_required_for_new_account(self):
        db, _, cur = self.database([None])
        with patch.object(otp, "OTP_CHANNEL", "email"), patch.object(otp, "get_db", db), patch.object(otp, "send_email") as send:
            with self.assertRaises(HTTPException) as error:
                otp.request_otp(None, "customer", "127.0.0.1", "new@example.com")
        self.assertEqual(error.exception.status_code, 422)
        self.assertEqual(error.exception.detail["code"], "mobile_required")
        lookup = next(call for call in cur.execute.call_args_list if call.args[0].startswith("SELECT phone FROM users"))
        self.assertEqual(lookup.args[1], ("new@example.com", "customer"))
        send.assert_not_called()

    def test_email_request_without_phone_reuses_stored_phone_for_existing_account(self):
        db, _, cur = self.database([{"phone": "+919876543210"}, {"count": 0}])
        with patch.object(otp, "OTP_CHANNEL", "email"), patch.object(otp, "get_db", db), patch.object(otp, "send_email") as send:
            result = otp.request_otp(None, "customer", "127.0.0.1", "owner@example.com")
        self.assertEqual(result["destination"], "owner@example.com")
        send.assert_called_once()
        insert = next(call.args[1] for call in cur.execute.call_args_list if call.args[0].startswith("INSERT"))
        self.assertEqual(insert[1], "+919876543210")

    def test_email_request_with_phone_skips_account_lookup(self):
        db, _, cur = self.database([{"count": 0}])
        with patch.object(otp, "OTP_CHANNEL", "email"), patch.object(otp, "get_db", db), patch.object(otp, "send_email"):
            otp.request_otp("9876543210", "customer", "127.0.0.1", "owner@example.com")
        self.assertFalse(any(call.args[0].startswith("SELECT phone FROM users") for call in cur.execute.call_args_list))

    def test_test_email_never_sends(self):
        db, _, _ = self.database([{"count": 0}])
        with patch.object(otp, "OTP_CHANNEL", "email"), patch.object(otp, "get_db", db), patch.object(otp, "OTP_TEST_ENABLED", True), patch.object(otp, "send_email") as send:
            otp.request_otp("0000000001", "customer", "127.0.0.1", "test1@uyimo.test")
        send.assert_not_called()

    def test_universal_code_logs_in_any_shop_email_without_sending(self):
        db, _, cur = self.database([{"count": 0}])
        with patch.object(otp, "OTP_CHANNEL", "email"), patch.object(otp, "get_db", db), \
             patch.object(otp, "OTP_TEST_ENABLED", True), patch.object(otp, "OTP_TEST_UNIVERSAL_CODE", "091295"), \
             patch.object(otp, "send_email") as send:
            result = otp.request_otp("9876543210", "shop_owner", "127.0.0.1", "anyone@example.com")
        send.assert_not_called()
        insert = next(call.args[1] for call in cur.execute.call_args_list if call.args[0].startswith("INSERT"))
        self.assertEqual(insert[3], otp.otp_digest(result["challenge_id"], "091295"))

    def test_universal_code_also_covers_customer_role(self):
        db, _, cur = self.database([{"count": 0}])
        with patch.object(otp, "OTP_CHANNEL", "email"), patch.object(otp, "get_db", db), \
             patch.object(otp, "OTP_TEST_UNIVERSAL_CODE", "091295"), patch.object(otp, "send_email") as send:
            result = otp.request_otp("9876543210", "customer", "127.0.0.1", "anyone@example.com")
        send.assert_not_called()
        insert = next(call.args[1] for call in cur.execute.call_args_list if call.args[0].startswith("INSERT"))
        self.assertEqual(insert[3], otp.otp_digest(result["challenge_id"], "091295"))

    def test_universal_code_ignored_when_test_mode_disabled(self):
        db, _, _ = self.database([{"count": 0}])
        with patch.object(otp, "OTP_CHANNEL", "email"), patch.object(otp, "get_db", db), \
             patch.object(otp, "OTP_TEST_UNIVERSAL_CODE", ""), patch.object(otp, "send_email") as send:
            otp.request_otp("9876543210", "shop_owner", "127.0.0.1", "anyone@example.com")
        send.assert_called_once()

    def test_email_provider_not_configured(self):
        with patch.object(otp, "SMTP_HOST", ""), self.assertRaises(HTTPException) as error:
            otp.send_email("owner@example.com", "123456")
        self.assertEqual(error.exception.status_code, 503)

    def test_email_provider_errors_do_not_expose_secrets(self):
        with patch.object(otp, "SMTP_HOST", "smtp.example.com"), patch.object(otp, "SMTP_PORT", 587), patch.object(otp, "SMTP_FROM", "Uyimo <no-reply@example.com>"), patch.object(otp, "SMTP_PASSWORD", "private-password"), patch.object(otp.smtplib, "SMTP", side_effect=OSError("private-password")):
            with self.assertRaises(HTTPException) as error:
                otp.send_email("owner@example.com", "123456")
        self.assertEqual(error.exception.status_code, 502)
        self.assertNotIn("private-password", str(error.exception.detail))

    def test_email_sent_over_starttls_with_code(self):
        with patch.object(otp, "SMTP_HOST", "smtp.example.com"), patch.object(otp, "SMTP_PORT", 587), patch.object(otp, "SMTP_FROM", "no-reply@example.com"), patch.object(otp, "SMTP_USERNAME", "user"), patch.object(otp, "SMTP_PASSWORD", "pass"), patch.object(otp.smtplib, "SMTP") as smtp, patch.object(otp.http.client, "HTTPSConnection") as https:
            otp.send_email("owner@example.com", "123456")
        https.assert_not_called()
        server = smtp.return_value
        server.starttls.assert_called_once()
        server.login.assert_called_once_with("user", "pass")
        message = server.send_message.call_args.args[0]
        self.assertEqual(message["To"], "owner@example.com")
        self.assertIn("123456", message.get_body(("plain",)).get_content())

    def test_email_sent_over_implicit_tls_for_non_resend_host(self):
        with patch.multiple(otp, SMTP_HOST="smtp.example.com", SMTP_PORT=465, SMTP_FROM="no-reply@example.com", SMTP_USERNAME=""), \
             patch.object(otp.smtplib, "SMTP_SSL") as smtp, patch.object(otp.http.client, "HTTPSConnection") as https:
            otp.send_email("owner@example.com", "123456")
        https.assert_not_called()
        self.assertEqual(smtp.call_args.args, ("smtp.example.com", 465))
        server = smtp.return_value
        server.starttls.assert_not_called()
        server.login.assert_not_called()
        server.send_message.assert_called_once()

    def test_resend_https_uses_explicit_key_or_legacy_smtp_settings(self):
        sender = "Uyimo <no-reply@example.com>"
        for host, key, password, expected_key in (
            ("", "re_dedicated", "", "re_dedicated"),
            ("smtp.resend.com", "re_dedicated", "re_legacy", "re_dedicated"),
            ("SMTP.RESEND.COM", "", "re_legacy", "re_legacy"),
        ):
            with self.subTest(host=host, has_dedicated_key=bool(key)), \
                 patch.multiple(otp, SMTP_HOST=host, SMTP_PORT=465, SMTP_FROM=sender, SMTP_USERNAME="resend",
                                RESEND_API_KEY=key, SMTP_PASSWORD=password), \
                 patch.object(otp.http.client, "HTTPSConnection") as https, \
                 patch.object(otp.smtplib, "SMTP") as smtp, patch.object(otp.smtplib, "SMTP_SSL") as smtp_ssl:
                connection = https.return_value
                connection.getresponse.return_value.__enter__.return_value.status = 200
                otp.send_email("owner@example.com", "123456")
                https.assert_called_once_with("api.resend.com", timeout=15)
                connection.request.assert_called_once()
                self.assertEqual(connection.request.call_args.args, ("POST", "/emails"))
                request = connection.request.call_args.kwargs
                self.assertEqual(request["headers"]["Authorization"], f"Bearer {expected_key}")
                self.assertEqual(request["headers"]["Content-Type"], "application/json")
                payload = json.loads(request["body"])
                self.assertEqual(payload["from"], sender)
                self.assertEqual(payload["to"], ["owner@example.com"])
                self.assertEqual(payload["subject"], "123456 is your Uyimo login code")
                for content in (payload["text"], payload["html"]):
                    self.assertIn("123456", content)
                    self.assertIn("valid for 5 minutes", content)
                connection.close.assert_called_once()
                smtp.assert_not_called()
                smtp_ssl.assert_not_called()

    def test_resend_requires_key_and_sender(self):
        for key, sender in (("", "no-reply@example.com"), ("re_test", "")):
            with self.subTest(has_key=bool(key)), \
                 patch.multiple(otp, RESEND_API_KEY=key, SMTP_HOST="smtp.resend.com", SMTP_PASSWORD="", SMTP_FROM=sender), \
                 patch.object(otp.http.client, "HTTPSConnection") as https, \
                 patch.object(otp.smtplib, "SMTP") as smtp, patch.object(otp.smtplib, "SMTP_SSL") as smtp_ssl:
                with self.assertRaises(HTTPException) as error:
                    otp.send_email("owner@example.com", "123456")
                self.assertEqual(error.exception.status_code, 503)
                https.assert_not_called()
                smtp.assert_not_called()
                smtp_ssl.assert_not_called()

    def test_resend_non_success_responses_return_generic_error_without_reading_body(self):
        for status in (302, 401, 429, 500):
            with self.subTest(status=status), \
                 patch.multiple(otp, RESEND_API_KEY="re_test", SMTP_FROM="no-reply@example.com"), \
                 patch.object(otp.http.client, "HTTPSConnection") as https:
                connection = https.return_value
                response = connection.getresponse.return_value.__enter__.return_value
                response.status = status
                with self.assertRaises(HTTPException) as error:
                    otp.send_email("owner@example.com", "123456")
                self.assertEqual(error.exception.status_code, 502)
                self.assertEqual(error.exception.detail, "Unable to send OTP email. Please try again later")
                response.read.assert_not_called()
                connection.request.assert_called_once()
                connection.close.assert_called_once()

    def test_resend_transport_errors_do_not_expose_secrets(self):
        for failure in (TimeoutError("re_private"), http.client.BadStatusLine("re_private"), ValueError("re_private")):
            with self.subTest(error_type=type(failure)), \
                 patch.multiple(otp, RESEND_API_KEY="re_private", SMTP_FROM="no-reply@example.com"), \
                 patch.object(otp.http.client, "HTTPSConnection") as https:
                connection = https.return_value
                connection.request.side_effect = failure
                with self.assertRaises(HTTPException) as error:
                    otp.send_email("owner@example.com", "123456")
                self.assertEqual(error.exception.status_code, 502)
                self.assertEqual(error.exception.detail, "Unable to send OTP email. Please try again later")
                self.assertIsNone(error.exception.__context__)
                connection.close.assert_called_once()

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
            challenge = {"channel": "sms", "destination": row["phone"], "phone": row["phone"]}
            with patch.object(auth, "get_db", db), patch.object(auth, "consume_otp", return_value=challenge), patch.object(auth, "with_shop_status", side_effect=lambda user: user), patch.object(auth, "hash_password", return_value="hash"), patch.object(auth, "create_access_token", return_value="token"):
                result = auth.verify_otp(auth.OtpVerifyRequest(challenge_id="a" * 30, otp="123456", role=role))
            lookup = next(call.args[0] for call in cur.execute.call_args_list if call.args[0].startswith("SELECT * FROM users"))
            self.assertIn("phone_verified", lookup)
            insert = next(call.args for call in cur.execute.call_args_list if call.args[0].startswith("INSERT"))
            self.assertEqual(insert[1][0], f"919876543210.{role}@mobile.invalid")
            self.assertIn("TRUE", insert[0])
            self.assertEqual(result["user"]["role"], role)
            self.assertNotIn("password_hash", result["user"])

    def email_verify(self, role, fetchone):
        db, _, cur = self.database(fetchone)
        challenge = {"channel": "email", "destination": "owner@example.com", "phone": "+919876543210"}
        with patch.object(auth, "get_db", db), patch.object(auth, "consume_otp", return_value=challenge), patch.object(auth, "with_shop_status", side_effect=lambda user: user), patch.object(auth, "hash_password", return_value="hash"), patch.object(auth, "create_access_token", return_value="token"):
            result = auth.verify_otp(auth.OtpVerifyRequest(challenge_id="a" * 30, otp="123456", role=role, full_name="Owner"))
        return result, cur

    def test_email_creates_distinct_role_accounts_with_unverified_phone(self):
        identities = set()
        for role in ("customer", "shop_owner"):
            row = {"id": 1, "email": "x", "verified_email": "owner@example.com", "phone": "+919876543210", "phone_verified": False, "full_name": "Owner", "role": role, "password_hash": "hidden"}
            result, cur = self.email_verify(role, [None, row])
            lookup = next(call.args for call in cur.execute.call_args_list if call.args[0].startswith("SELECT * FROM users"))
            self.assertIn("verified_email", lookup[0])
            self.assertEqual(lookup[1], ("owner@example.com", role))
            insert = next(call.args[1] for call in cur.execute.call_args_list if call.args[0].startswith("INSERT"))
            self.assertRegex(insert[0], rf"^[0-9a-f]{{32}}\.{role}@email\.invalid$")
            self.assertEqual(insert[1:], ("hash", "Owner", "+919876543210", role, "owner@example.com"))
            identities.add(insert[0])
            self.assertNotIn("password_hash", result["user"])
        self.assertEqual(len(identities), 2)

    def test_email_login_updates_unverified_phone_only(self):
        existing = {"id": 7, "phone": "+919999999999", "phone_verified": False, "role": "customer", "password_hash": "hidden"}
        _, cur = self.email_verify("customer", [existing, {**existing, "phone": "+919876543210"}])
        self.assertTrue(any(call.args[0].startswith("UPDATE users SET phone") and call.args[1] == ("+919876543210", 7) for call in cur.execute.call_args_list))
        _, cur = self.email_verify("customer", [{**existing, "phone_verified": True}])
        self.assertFalse(any(call.args[0].startswith(("UPDATE users", "INSERT")) for call in cur.execute.call_args_list))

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
            self.assertEqual([account["phone"] for account in metadata["accounts"]], sorted(otp.TEST_NUMBERS))
            self.assertEqual([account["email"] for account in metadata["accounts"]], sorted(otp.TEST_EMAILS))
        with patch.object(auth, "OTP_TEST_ENABLED", False):
            self.assertEqual(auth.otp_test_accounts(), {"enabled": False, "accounts": []})

    def test_test_email_sessions_rejected_when_bypass_disabled(self):
        from app import auth as session_auth, config
        user = {"id": 1, "phone": "+919876543210", "verified_email": "test1@uyimo.test"}
        with patch.object(config, "OTP_TEST_ENABLED", False), self.assertRaises(HTTPException):
            session_auth.validate_session(user, {})
        with patch.object(config, "OTP_TEST_ENABLED", True):
            self.assertEqual(session_auth.validate_session(user, {}), user)
        with patch.object(config, "OTP_TEST_ENABLED", False):
            self.assertEqual(session_auth.validate_session({**user, "verified_email": "owner@example.com"}, {})["id"], 1)

    def test_config_reports_channel(self):
        with patch.object(auth, "OTP_CHANNEL", "email"):
            self.assertEqual(auth.otp_config(), {"channel": "email"})


class ClientIpTests(unittest.TestCase):
    def request(self, xff=None, cf=None, client=("203.0.113.7", 443)):
        from starlette.requests import Request
        headers = []
        if xff:
            headers.append((b"x-forwarded-for", xff.encode()))
        if cf:
            headers.append((b"cf-connecting-ip", cf.encode()))
        return Request({"type": "http", "method": "POST", "headers": headers, "client": client})

    def test_forwarded_client_ip(self):
        self.assertEqual(auth._client_ip(self.request("203.0.113.9")), "203.0.113.9")

    def test_spoofed_leftmost_entry_ignored(self):
        # Render's edge appends the observed client IP last — a caller can
        # inject fake entries but they land to the left.
        self.assertEqual(auth._client_ip(self.request("6.6.6.6, 203.0.113.9")), "203.0.113.9")

    def test_cf_connecting_ip_wins_over_xff(self):
        # Cloudflare fronts Render — its header holds the real client IP; the
        # rightmost XFF entry is the shared CF edge IP Render's proxy saw.
        self.assertEqual(auth._client_ip(self.request("203.0.113.9, 172.68.1.1", cf="203.0.113.9")), "203.0.113.9")

    def test_no_header_falls_back_to_peer(self):
        self.assertEqual(auth._client_ip(self.request()), "203.0.113.7")


@unittest.skipUnless(os.getenv("OTP_DB_TESTS") == "1", "Set OTP_DB_TESTS=1 for rollback-only PostgreSQL integration test")
class OtpDatabaseTests(unittest.TestCase):
    def setUp(self):
        otp._schema_ready = False

    def test_full_login_lifecycle_and_role_isolation(self):
        from app.db import get_db
        with get_db() as conn:
            proxy = MagicMock(wraps=conn)
            proxy.commit = MagicMock()

            @contextmanager
            def database():
                yield proxy

            try:
                with patch.object(otp, "get_db", database), patch.object(auth, "get_db", database), patch.object(otp, "OTP_TEST_ENABLED", True), patch.object(auth, "OTP_TEST_ENABLED", True), patch.object(otp, "OTP_CHANNEL", "sms"), patch.object(otp, "send_sms") as sms:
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

    def test_email_login_lifecycle_and_role_isolation(self):
        from app.db import get_db
        with get_db() as conn:
            proxy = MagicMock(wraps=conn)
            proxy.commit = MagicMock()

            @contextmanager
            def database():
                yield proxy

            try:
                with patch.object(otp, "get_db", database), patch.object(auth, "get_db", database), patch.object(otp, "OTP_TEST_ENABLED", True), patch.object(otp, "OTP_CHANNEL", "email"), patch.object(otp, "send_email") as send, patch.object(otp, "send_sms") as sms:
                    first = otp.request_otp("0000000002", "customer", "otp-email-integration-test", "TEST2@uyimo.test")
                    customer = auth.verify_otp(auth.OtpVerifyRequest(challenge_id=first["challenge_id"], otp=otp.TEST_OTP, role="customer"))
                    self.assertEqual(customer["user"]["verified_email"], "test2@uyimo.test")
                    self.assertEqual(customer["user"]["phone"], "+910000000002")
                    self.assertFalse(customer["user"]["phone_verified"])
                    conn.execute("UPDATE auth_otp_challenges SET created_at = created_at - INTERVAL '61 seconds' WHERE id = %s", (first["challenge_id"],))
                    again = otp.request_otp("0000000003", "customer", "otp-email-integration-test", "test2@uyimo.test")
                    returning = auth.verify_otp(auth.OtpVerifyRequest(challenge_id=again["challenge_id"], otp=otp.TEST_OTP, role="customer"))
                    self.assertEqual(returning["user"]["id"], customer["user"]["id"])
                    self.assertEqual(returning["user"]["phone"], "+910000000003")
                    conn.execute("UPDATE auth_otp_challenges SET created_at = created_at - INTERVAL '61 seconds' WHERE destination = %s", ("test2@uyimo.test",))
                    second = otp.request_otp("0000000002", "shop_owner", "otp-email-integration-test", "test2@uyimo.test")
                    owner = auth.verify_otp(auth.OtpVerifyRequest(challenge_id=second["challenge_id"], otp=otp.TEST_OTP, role="shop_owner"))
                    self.assertNotEqual(customer["user"]["id"], owner["user"]["id"])
                    self.assertEqual(owner["user"]["verified_email"], "test2@uyimo.test")
                    send.assert_not_called()
                    sms.assert_not_called()
            finally:
                conn.rollback()


if __name__ == "__main__":
    unittest.main()
