-- 003_email_otp_login.sql
-- Email OTP login (OTP_CHANNEL=email). Mirrors ensure_otp_schema() in
-- backend/app/otp.py, which applies the same changes lazily on the first OTP
-- request; restricted deployments can run this ahead of time instead.
-- Idempotent; safe to run on existing databases.

CREATE TABLE IF NOT EXISTS auth_otp_challenges (
    id TEXT PRIMARY KEY, phone TEXT NOT NULL, role TEXT NOT NULL,
    code_hash TEXT NOT NULL, expires_at TIMESTAMPTZ NOT NULL,
    attempts INT NOT NULL DEFAULT 0, consumed BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(), source_ip TEXT NOT NULL,
    channel TEXT NOT NULL DEFAULT 'sms', destination TEXT
);
ALTER TABLE auth_otp_challenges ADD COLUMN IF NOT EXISTS channel TEXT NOT NULL DEFAULT 'sms';
ALTER TABLE auth_otp_challenges ADD COLUMN IF NOT EXISTS destination TEXT;
CREATE INDEX IF NOT EXISTS auth_otp_phone_created ON auth_otp_challenges (phone, created_at);
CREATE INDEX IF NOT EXISTS auth_otp_ip_created ON auth_otp_challenges (source_ip, created_at);
CREATE INDEX IF NOT EXISTS auth_otp_destination_created ON auth_otp_challenges (destination, created_at);

-- Email verified by OTP; one customer and one shop-owner account per email.
ALTER TABLE users ADD COLUMN IF NOT EXISTS verified_email VARCHAR(255);
CREATE UNIQUE INDEX IF NOT EXISTS users_verified_email_role
    ON users (lower(verified_email), role) WHERE verified_email IS NOT NULL;

-- Phones collected during email login are unverified and must never be used
-- for SMS OTP account lookup. Existing phones were verified via SMS OTP.
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema = current_schema() AND table_name = 'users' AND column_name = 'phone_verified'
    ) THEN
        ALTER TABLE users ADD COLUMN phone_verified BOOLEAN NOT NULL DEFAULT FALSE;
        UPDATE users SET phone_verified = TRUE WHERE COALESCE(phone, '') <> '';
    END IF;
END $$;
