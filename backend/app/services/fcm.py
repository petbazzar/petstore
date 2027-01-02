"""Firebase Cloud Messaging — push notifications for the customer app.

Configured via FIREBASE_SERVICE_ACCOUNT_JSON: either a filesystem path to the
service-account key JSON downloaded from the Firebase console, or the JSON
content inline. When unset (or firebase-admin is not installed) every send is a
no-op so the rest of the API keeps working.

Sends run on a daemon thread AFTER the caller's DB commit — FCM is an external
HTTP call and must not sit inside the mutation transaction (unlike
events.notify, which is delivered iff commit succeeds). Callers collect the
notification payload during the transaction and fire notify_user() afterwards.

Stale tokens (app uninstalled / token rotated) are pruned on send so dead rows
don't accumulate.
"""

import json
import threading
from typing import Optional

from app import config
from app.db import get_db

_app = None
_init_done = False
_schema_done = False


def _firebase_app():
    """Lazily initialise firebase-admin from the configured credentials."""
    global _app, _init_done
    if _init_done:
        return _app
    _init_done = True
    raw = config.FIREBASE_SERVICE_ACCOUNT_JSON
    if not raw:
        return None
    try:
        import firebase_admin
        from firebase_admin import credentials

        cred = credentials.Certificate(json.loads(raw) if raw.lstrip().startswith("{") else raw)
        _app = firebase_admin.initialize_app(cred)
    except Exception:
        _app = None
    return _app


def _messaging():
    if _firebase_app() is None:
        return None
    try:
        from firebase_admin import messaging

        return messaging
    except Exception:
        return None


def ensure_device_token_schema(cur) -> None:
    global _schema_done
    if _schema_done:
        return
    cur.execute("SET LOCAL lock_timeout = '2500'")
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS device_tokens (
            token TEXT PRIMARY KEY,
            user_id INT REFERENCES users(id) ON DELETE CASCADE,
            platform VARCHAR(12) NOT NULL DEFAULT 'android'
              CHECK (platform IN ('android', 'ios', 'web')),
            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
        )
        """
    )
    cur.execute("CREATE INDEX IF NOT EXISTS idx_device_tokens_user ON device_tokens(user_id)")
    _schema_done = True


def register_token(cur, token: str, platform: str, user_id: Optional[int]) -> None:
    ensure_device_token_schema(cur)
    cur.execute(
        """
        INSERT INTO device_tokens (token, user_id, platform)
        VALUES (%s, %s, %s)
        ON CONFLICT (token) DO UPDATE
          SET user_id = EXCLUDED.user_id,
              platform = EXCLUDED.platform,
              updated_at = NOW()
        """,
        (token, user_id, platform),
    )


def remove_token(cur, token: str) -> None:
    ensure_device_token_schema(cur)
    cur.execute("DELETE FROM device_tokens WHERE token = %s", (token,))


def tokens_for_user(cur, user_id: int) -> list[str]:
    ensure_device_token_schema(cur)
    cur.execute("SELECT token FROM device_tokens WHERE user_id = %s", (user_id,))
    return [r["token"] for r in cur.fetchall()]


def send_to_tokens(tokens: list[str], title: str, body: str, data: Optional[dict] = None, messaging=None) -> int:
    """Send one notification to a token list; prune unregistered tokens.

    Returns the number of successful deliveries. No-ops when FCM is not
    configured or firebase-admin is missing.
    """
    messaging = messaging or _messaging()
    if messaging is None or not tokens:
        return 0
    message = messaging.MulticastMessage(
        tokens=tokens,
        notification=messaging.Notification(title=title, body=body),
        data={k: str(v) for k, v in (data or {}).items()},
    )
    batch = messaging.send_each_for_multicast(message)
    stale = [
        tokens[i]
        for i, r in enumerate(batch.responses)
        if r.exception is not None and isinstance(r.exception, messaging.UnregisteredError)
    ]
    if stale:
        with get_db() as conn:
            with conn.cursor() as cur:
                ensure_device_token_schema(cur)
                for t in stale:
                    cur.execute("DELETE FROM device_tokens WHERE token = %s", (t,))
            conn.commit()
    return batch.success_count


def _deliver_to_user(user_id: int, title: str, body: str, data: dict) -> None:
    try:
        with get_db() as conn:
            with conn.cursor() as cur:
                tokens = tokens_for_user(cur, user_id)
            conn.commit()
        if tokens:
            send_to_tokens(tokens, title, body, data)
    except Exception:
        # Push must never break the caller's request flow.
        pass


def notify_user(user_id: int, title: str, body: str, data: Optional[dict] = None) -> None:
    """Fire-and-forget: call AFTER the caller's transaction commits."""
    if not user_id or _firebase_app() is None:
        return
    threading.Thread(target=_deliver_to_user, args=(user_id, title, body, data or {}), daemon=True).start()
