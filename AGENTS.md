# Project verification

- Backend: run from `backend`: `.venv312/Scripts/python.exe -m unittest test_otp -v` on Windows. On other platforms use the configured Python environment with `requirements.txt` installed.
- PostgreSQL integration test: set `OTP_DB_TESTS=1` and run the same command. It uses `DATABASE_URL`, makes no SMS calls, and rolls back its database changes.
- Customer and shop portals: run `npx tsc --noEmit --incremental false` in `frontend` and `shop-portal`. Production build command in each portal is `npm run build`.
- OTP configuration is backend-only: `TWO_FACTOR_API_KEY` and optional approved `TWO_FACTOR_TEMPLATE_NAME`. The 2Factor SMS OTP API selects its sender through the approved template, not a separate sender-ID parameter.
- Fixed OTP `482619` works only for `+910000000001`, `+910000000002`, and `+910000000003` (defined in `app/otp.py` as `TEST_NUMBERS`/`TEST_OTP`). Development access requires both `APP_ENV=development` (or `test`) and `OTP_TEST_ENABLED=true`. These numbers create normal user accounts with full read/write access; the only special behavior is the hardcoded OTP and skipped SMS. In production (`OTP_TEST_ENABLED` false) these numbers are rejected and cannot log in. Do not expose API keys in logs, conversation, or frontend environment variables.
- OTP challenge tables and indexes are created idempotently on first OTP request. The backend database role currently needs permission to create these tables/indexes. For restricted deployments, provision them ahead of time from `app/otp.py`.
- Platform-admin email/password login is separate from customer/shop OTP login. A verified number gets separate customer and shop-owner user records; OTP never grants the platform-admin role.
