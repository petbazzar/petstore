BEGIN;

-- FCM device tokens for push notifications (customer Android app). One row per
-- registered device; user_id is bound when the token is (re)registered while
-- signed in and cleared/deleted on logout. The backend applies this lazily via
-- ensure_device_token_schema() in app/services/fcm.py; restricted DB roles
-- should run this file ahead of deployment.

CREATE TABLE IF NOT EXISTS device_tokens (
    token TEXT PRIMARY KEY,
    user_id INT REFERENCES users(id) ON DELETE CASCADE,
    platform VARCHAR(12) NOT NULL DEFAULT 'android'
      CHECK (platform IN ('android', 'ios', 'web')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_device_tokens_user ON device_tokens(user_id);

COMMIT;
