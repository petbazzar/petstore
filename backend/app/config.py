import os
from dotenv import load_dotenv

load_dotenv()

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql://uyimo:uyimo_dev_password@localhost:5432/uyimo",
)
JWT_SECRET = os.getenv("JWT_SECRET", "uyimo-dev-super-secret-jwt-key-change-in-prod")
JWT_ALGORITHM = "HS256"
JWT_EXPIRE_HOURS = int(os.getenv("JWT_EXPIRE_HOURS", "72"))
APP_ENV = os.getenv("APP_ENV", "production").lower()
TWO_FACTOR_API_KEY = os.getenv("TWO_FACTOR_API_KEY", "")
TWO_FACTOR_TEMPLATE_NAME = os.getenv("TWO_FACTOR_TEMPLATE_NAME", "")
OTP_TEST_ENABLED = APP_ENV in ("development", "test") and os.getenv("OTP_TEST_ENABLED", "false").lower() == "true"
# POC-only universal OTP: when set, any email/phone can log in (customer or shop
# portal) with this fixed code and nothing is delivered — active in every
# environment, including production. Defaults to 091295 in dev/test when unset;
# set it to a different value or leave APP_ENV non-dev to disable.
OTP_TEST_UNIVERSAL_CODE = os.getenv("OTP_TEST_UNIVERSAL_CODE", "").strip()
if not OTP_TEST_UNIVERSAL_CODE and APP_ENV in ("development", "test"):
    OTP_TEST_UNIVERSAL_CODE = "091295"
# OTP delivery channel for customer/shop login: "email" (default) or "sms".
OTP_CHANNEL = "sms" if os.getenv("OTP_CHANNEL", "email").strip().lower() == "sms" else "email"
RESEND_API_KEY = os.getenv("RESEND_API_KEY", "").strip()
SMTP_HOST = os.getenv("SMTP_HOST", "")
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
SMTP_USERNAME = os.getenv("SMTP_USERNAME", "")
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")
SMTP_FROM = os.getenv("SMTP_FROM", "")
REDIS_URL = os.getenv("REDIS_URL", "")
CACHE_TTL_SECONDS = int(os.getenv("CACHE_TTL_SECONDS", "120"))
SUPABASE_URL = os.getenv("SUPABASE_URL", "")
SUPABASE_PUBLISHABLE_KEY = os.getenv("SUPABASE_PUBLISHABLE_KEY", "")
# Optional admin bootstrap for test/demo deployments: when both are set the
# backend creates (or resets the password of) this platform-admin account on
# startup. Leave unset in production.
ADMIN_BOOTSTRAP_EMAIL = os.getenv("ADMIN_BOOTSTRAP_EMAIL", "")
ADMIN_BOOTSTRAP_PASSWORD = os.getenv("ADMIN_BOOTSTRAP_PASSWORD", "")
ADMIN_BOOTSTRAP_NAME = os.getenv("ADMIN_BOOTSTRAP_NAME", "Platform Admin")
# Firebase Cloud Messaging: path to the service-account key JSON (downloaded
# from the Firebase console) or the JSON content inline. Unset = sends no-op.
FIREBASE_SERVICE_ACCOUNT_JSON = os.getenv("FIREBASE_SERVICE_ACCOUNT_JSON", "").strip()
# Pilot mode: shop "missing product" and "missing breed" requests are approved
# instantly (master product/variant + listing created, breed added) instead of
# queueing for platform-admin review. Set to "false" to restore the admin queue.
AUTO_APPROVE_SHOP_REQUESTS = os.getenv("AUTO_APPROVE_SHOP_REQUESTS", "true").lower() == "true"
# Species focus for the storefront: a pet_types slug scopes every
# customer-facing species dimension to that one species; "" shows all
# species in the catalog (dogs + cats now that both are stocked).
PET_TYPE_FOCUS = os.getenv("PET_TYPE_FOCUS", "dogs,cats")

# Base domain for shop branding storefronts — <subdomain>.<STOREFRONT_BASE_DOMAIN>.
STOREFRONT_BASE_DOMAIN = os.getenv("STOREFRONT_BASE_DOMAIN", "uyimo.in")
# Semantic product search: local ONNX embeddings via fastembed (no API key).
# "false"/"0"/"off" disables; MIN_SIMILARITY is a cosine floor (higher = stricter).
SEMANTIC_SEARCH_ENABLED = os.getenv("SEMANTIC_SEARCH", "true").lower() not in ("0", "false", "off")
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "BAAI/bge-small-en-v1.5")
SEMANTIC_MIN_SIMILARITY = float(os.getenv("SEMANTIC_MIN_SIMILARITY", "0.45"))
# Products embedded per backfill batch — small batches cap the ONNX inference
# memory spike (256-text batches can transiently push a 512MB instance OOM).
EMBEDDING_BATCH_SIZE = int(os.getenv("EMBEDDING_BATCH_SIZE", "32"))
CORS_ORIGINS = [
    o.strip()
    for o in os.getenv(
        "CORS_ORIGINS",
        "http://localhost:3000,http://127.0.0.1:3000,http://localhost:3001,http://127.0.0.1:3001,http://localhost:3002,http://127.0.0.1:3002",
    ).split(",")
    if o.strip()
]

MADURAI_LOCALITIES = [
    {"name": "Anna Nagar, Madurai", "pincode": "625020", "lat": 9.9252, "lng": 78.1490},
    {"name": "KK Nagar, Madurai", "pincode": "625020", "lat": 9.9329, "lng": 78.1430},
    {"name": "Tallakulam, Madurai", "pincode": "625002", "lat": 9.9391, "lng": 78.1332},
    {"name": "Simmakkal / Town Hall, Madurai", "pincode": "625001", "lat": 9.9225, "lng": 78.1193},
    {"name": "Bypass Road / Kalavasal, Madurai", "pincode": "625016", "lat": 9.9188, "lng": 78.0965},
    {"name": "SS Colony, Madurai", "pincode": "625010", "lat": 9.9162, "lng": 78.1045},
    {"name": "Mattuthavani, Madurai", "pincode": "625007", "lat": 9.9462, "lng": 78.1578},
    {"name": "Thirumangalam, Madurai South", "pincode": "625706", "lat": 9.8235, "lng": 77.9868},
]
