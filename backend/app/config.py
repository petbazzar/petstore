import os
from dotenv import load_dotenv

load_dotenv()

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql://pawbazaar:pawbazaar_dev_password@localhost:5432/pawbazaar",
)
JWT_SECRET = os.getenv("JWT_SECRET", "pawbazaar-dev-super-secret-jwt-key-change-in-prod")
JWT_ALGORITHM = "HS256"
JWT_EXPIRE_HOURS = int(os.getenv("JWT_EXPIRE_HOURS", "72"))
APP_ENV = os.getenv("APP_ENV", "production").lower()
TWO_FACTOR_API_KEY = os.getenv("TWO_FACTOR_API_KEY", "")
TWO_FACTOR_TEMPLATE_NAME = os.getenv("TWO_FACTOR_TEMPLATE_NAME", "")
OTP_TEST_ENABLED = APP_ENV in ("development", "test") and os.getenv("OTP_TEST_ENABLED", "false").lower() == "true"
PRODUCTION_DEMO_TEAM_CODE = os.getenv("PRODUCTION_DEMO_TEAM_CODE", "")
PRODUCTION_DEMO_ENABLED = os.getenv("PRODUCTION_DEMO_ENABLED", "false").lower() == "true" and len(PRODUCTION_DEMO_TEAM_CODE) >= 32
REDIS_URL = os.getenv("REDIS_URL", "")
CACHE_TTL_SECONDS = int(os.getenv("CACHE_TTL_SECONDS", "120"))
SUPABASE_URL = os.getenv("SUPABASE_URL", "")
SUPABASE_PUBLISHABLE_KEY = os.getenv("SUPABASE_PUBLISHABLE_KEY", "")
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
