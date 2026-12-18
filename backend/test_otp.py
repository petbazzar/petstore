import asyncio
import os
import unittest
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock, patch
from urllib.error import URLError

import jwt
from fastapi import HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials
from pydantic import ValidationError
from app import otp, demo, auth as sessions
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


class ProductionDemoTests(unittest.TestCase):
    database = OtpTests.database
    challenge = OtpTests.challenge
    team_code = "unit-test-team-code-not-a-real-secret-12345"

    def setUp(self):
        for name, value in (("PRODUCTION_DEMO_ENABLED", True), ("PRODUCTION_DEMO_TEAM_CODE", self.team_code)):
            setting = patch.object(demo.config, name, value)
            setting.start()
            self.addCleanup(setting.stop)
        for module in (otp, auth):
            setting = patch.object(module, "OTP_TEST_ENABLED", False)
            setting.start()
            self.addCleanup(setting.stop)

    def test_missing_or_short_team_code_disables_access(self):
        for secret in ("", "short"):
            with patch.object(demo.config, "PRODUCTION_DEMO_TEAM_CODE", secret):
                self.assertFalse(demo.enabled())
                with self.assertRaises(HTTPException):
                    otp.normalize_phone("0000000001")

    def test_wrong_team_code_is_rate_limited_and_committed(self):
        db, conn, cur = self.database([{"attempts": 1}])
        with patch.object(otp, "get_db", db), patch.object(otp, "send_sms") as sms, self.assertRaises(HTTPException) as error:
            otp.request_otp("0000000001", "customer", "team-test", "wrong")
        self.assertEqual(error.exception.status_code, 403)
        conn.commit.assert_called_once()
        sms.assert_not_called()
        self.assertTrue(any("auth_demo_attempts" in call.args[0] for call in cur.execute.call_args_list))

    def test_team_code_attempt_limit(self):
        db, conn, _ = self.database([{"attempts": 11}])
        with patch.object(otp, "get_db", db), self.assertRaises(HTTPException) as error:
            otp.request_otp("0000000001", "customer", "team-test", self.team_code)
        self.assertEqual(error.exception.status_code, 429)
        conn.commit.assert_called_once()

    def test_production_request_never_sends_sms(self):
        db, _, cur = self.database([{"attempts": 1}, {"count": 0}])
        with patch.object(otp, "get_db", db), patch.object(otp, "send_sms") as sms:
            result = otp.request_otp("0000000001", "customer", "team-test", self.team_code)
        sms.assert_not_called()
        insert = next(call.args[1] for call in cur.execute.call_args_list if call.args[0].startswith("INSERT INTO auth_otp_challenges"))
        self.assertEqual(insert[3], otp.otp_digest(result["challenge_id"], f"{otp.TEST_OTP}:{demo.session_version()}"))
        self.assertNotIn(self.team_code, repr(insert))

    def test_verification_requires_team_code_and_otp(self):
        for code, team, accepted in ((otp.TEST_OTP, "", False), ("000000", self.team_code, False), (otp.TEST_OTP, self.team_code, True)):
            row = self.challenge(phone="+910000000001")
            row["code_hash"] = otp.otp_digest(row["id"], f"{otp.TEST_OTP}:{demo.session_version()}")
            db, conn, _ = self.database([row])
            with patch.object(otp, "get_db", db):
                if accepted:
                    self.assertEqual(otp.consume_otp(row["id"], code, "customer", team), row["phone"])
                else:
                    with self.assertRaises(HTTPException):
                        otp.consume_otp(row["id"], code, "customer", team)
            conn.commit.assert_called_once()

    def test_rotation_invalidates_pending_challenge(self):
        row = self.challenge(phone="+910000000001")
        row["code_hash"] = otp.otp_digest(row["id"], f"{otp.TEST_OTP}:{demo.session_version()}")
        db, _, _ = self.database([row])
        with patch.object(otp, "get_db", db), patch.object(demo.config, "PRODUCTION_DEMO_TEAM_CODE", self.team_code + "rotated"), self.assertRaises(HTTPException):
            otp.consume_otp(row["id"], otp.TEST_OTP, "customer", self.team_code + "rotated")

    def test_account_isolation_and_session_revocation(self):
        user = {"id": 123, "phone": "+910000000001", "role": "customer", "email": demo.account_email("+910000000001", "customer"), "full_name": "Team Demo"}
        token = sessions.create_access_token(user)
        payload = jwt.decode(token, sessions.JWT_SECRET, algorithms=[sessions.JWT_ALGORITHM])
        self.assertTrue(sessions.validate_session(user, payload)["is_demo"])
        self.assertLessEqual(payload["exp"], datetime.now(timezone.utc).timestamp() + 3600)
        with patch.object(demo.config, "PRODUCTION_DEMO_TEAM_CODE", self.team_code + "rotated"), self.assertRaises(HTTPException):
            sessions.validate_session(user, payload)
        with patch.object(demo.config, "PRODUCTION_DEMO_ENABLED", False), self.assertRaises(HTTPException):
            sessions.validate_session(user, payload)
        legacy_user = {**user, "email": "910000000001.customer@mobile.invalid"}
        with patch.object(demo.config, "OTP_TEST_ENABLED", False), self.assertRaises(HTTPException):
            sessions.validate_session(legacy_user, payload)

    def test_production_account_lookup_never_reuses_normal_user(self):
        phone = "+910000000001"
        row = {"id": 123, "phone": phone, "role": "customer", "email": demo.account_email(phone, "customer"), "full_name": "Demo", "password_hash": "hidden"}
        db, _, cur = self.database([None, row])
        with patch.object(auth, "get_db", db), patch.object(auth, "consume_otp", return_value=phone), patch.object(auth, "hash_password", return_value="hash"):
            result = auth.verify_otp(auth.OtpVerifyRequest(challenge_id="a" * 30, otp=otp.TEST_OTP, role="customer", team_access_code=self.team_code))
        lookup = next(call.args for call in cur.execute.call_args_list if call.args[0].startswith("SELECT * FROM users"))
        self.assertIn("email = %s AND phone = %s AND role = %s", lookup[0])
        self.assertEqual(lookup[1][0], row["email"])
        self.assertTrue(result["user"]["is_demo"])

    def test_team_secret_not_exposed_in_metadata_or_model_repr(self):
        metadata = auth.otp_test_accounts()
        self.assertTrue(metadata["requires_team_code"])
        self.assertNotIn("otp", metadata)
        self.assertNotIn(self.team_code, repr(metadata))
        body = auth.OtpRequest(phone="0000000001", role="customer", team_access_code=self.team_code)
        self.assertNotIn(self.team_code, repr(body))
        self.assertNotIn("team_access_code", body.model_dump())

    def test_all_demo_mutations_blocked_including_public_enquiries(self):
        token = jwt.encode({"email": demo.account_email("+910000000001", "customer"), "demo_version": demo.session_version()}, sessions.JWT_SECRET, algorithm=sessions.JWT_ALGORITHM)
        credentials = HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)
        for method, path in (("POST", "/api/orders"), ("POST", "/api/services/bookings"), ("POST", "/api/pets/1/enquiries"), ("POST", "/api/shop/onboard"), ("PATCH", "/api/shop/listings/1"), ("DELETE", "/api/my-pets/1")):
            request = Request({"type": "http", "method": method, "path": path, "headers": []})
            with self.assertRaises(HTTPException) as error:
                sessions.enforce_demo_read_only(request, credentials)
            self.assertEqual(error.exception.status_code, 403)
        for method, path in (("GET", "/api/orders/my"), ("POST", "/api/auth/otp/request"), ("POST", "/api/auth/otp/verify")):
            sessions.enforce_demo_read_only(Request({"type": "http", "method": method, "path": path, "headers": []}), credentials)

    def test_http_routes_enforce_demo_read_only(self):
        from app.main import app
        user = {"id": 123, "phone": "+910000000001", "role": "customer", "email": demo.account_email("+910000000001", "customer"), "full_name": "Team Demo"}
        token = sessions.create_access_token(user)

        async def call(method, path):
            messages = []
            scope = {"type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1", "method": method, "scheme": "https", "path": path, "raw_path": path.encode(), "query_string": b"", "headers": [(b"authorization", f"Bearer {token}".encode()), (b"content-type", b"application/json")], "server": ("test", 443), "client": ("127.0.0.1", 12345), "root_path": ""}

            async def receive():
                return {"type": "http.request", "body": b"{}", "more_body": False}

            async def send(message):
                messages.append(message)

            await app(scope, receive, send)
            return next(message["status"] for message in messages if message["type"] == "http.response.start")

        with patch.object(sessions, "_fetch_user", return_value=user):
            self.assertEqual(asyncio.run(call("GET", "/api/auth/me")), 200)
            for path in ("/api/orders", "/api/shop/onboard", "/api/pets/1/enquiries"):
                self.assertEqual(asyncio.run(call("POST", path)), 403)

    def test_regular_users_unaffected(self):
        user = {"id": 1, "phone": "+919876543210", "role": "customer", "email": "test@mobile.invalid", "full_name": "Test"}
        token = sessions.create_access_token(user)
        payload = jwt.decode(token, sessions.JWT_SECRET, algorithms=[sessions.JWT_ALGORITHM])
        self.assertNotIn("demo_version", payload)
        self.assertEqual(sessions.validate_session(user, payload), user)
        sessions.enforce_demo_read_only(Request({"type": "http", "method": "POST", "path": "/api/orders", "headers": []}), HTTPAuthorizationCredentials(scheme="Bearer", credentials=token))


@unittest.skipUnless(os.getenv("OTP_DB_TESTS") == "1", "Set OTP_DB_TESTS=1 for rollback-only PostgreSQL integration test")
class OtpDatabaseTests(unittest.TestCase):
    def test_production_demo_lifecycle_isolated_and_hidden(self):
        from app.db import get_db
        team_code = "integration-test-code-not-a-live-secret-12345"
        with get_db() as conn:
            proxy = MagicMock(wraps=conn)
            proxy.commit = MagicMock()

            @contextmanager
            def database():
                yield proxy

            try:
                with patch.object(otp, "get_db", database), patch.object(auth, "get_db", database), patch.object(otp, "OTP_TEST_ENABLED", False), patch.object(auth, "OTP_TEST_ENABLED", False), patch.object(demo.config, "PRODUCTION_DEMO_ENABLED", True), patch.object(demo.config, "PRODUCTION_DEMO_TEAM_CODE", team_code), patch.object(otp, "send_sms") as sms:
                    with self.assertRaises(HTTPException):
                        otp.request_otp("0000000002", "shop_owner", "production-demo-integration", "wrong")
                    attempt = conn.execute("SELECT attempts FROM auth_demo_attempts WHERE source_ip = %s", ("production-demo-integration",)).fetchone()
                    self.assertEqual(attempt["attempts"], 1)
                    challenge = otp.request_otp("0000000002", "shop_owner", "production-demo-integration", team_code)
                    with self.assertRaises(HTTPException):
                        otp.consume_otp(challenge["challenge_id"], otp.TEST_OTP, "shop_owner")
                    response = auth.verify_otp(auth.OtpVerifyRequest(challenge_id=challenge["challenge_id"], otp=otp.TEST_OTP, role="shop_owner", team_access_code=team_code))
                    user = response["user"]
                    self.assertTrue(user["is_demo"])
                    self.assertFalse(user["needs_shop_onboarding"])
                    self.assertEqual(user["email"], demo.account_email("+910000000002", "shop_owner"))
                    demo_shop = conn.execute("SELECT * FROM shops WHERE owner_user_id = %s", (user["id"],)).fetchone()
                    self.assertEqual(demo_shop["status"], "suspended")
                    self.assertEqual(conn.execute("SELECT COUNT(*) AS count FROM orders WHERE shop_id = %s", (demo_shop["id"],)).fetchone()["count"], 0)
                    payload = jwt.decode(response["access_token"], sessions.JWT_SECRET, algorithms=[sessions.JWT_ALGORITHM])
                    self.assertTrue(sessions.validate_session(user, payload)["is_demo"])
                    with patch.object(demo.config, "PRODUCTION_DEMO_ENABLED", False), self.assertRaises(HTTPException):
                        sessions.validate_session(user, payload)
                    sms.assert_not_called()
            finally:
                conn.rollback()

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
