"""Dev-only e2e seed for shop storefronts: creates a shop_owner + shop and an
admin in the dev DB, then prints JWTs. Run: python seed_storefront_e2e.py"""
from app.db import get_db
from app.auth import create_access_token, hash_password
from app.services.shop_storefront import ensure_shop_storefront_schema

ensure_shop_storefront_schema()

with get_db() as conn:
    with conn.cursor() as cur:
        def upsert_user(email, role, name):
            cur.execute(
                "SELECT * FROM users WHERE lower(email) = lower(%s) AND role = %s", (email, role)
            )
            u = cur.fetchone()
            if u:
                return u
            cur.execute(
                """INSERT INTO users (email, password_hash, full_name, role, verified_email)
                   VALUES (%s, %s, %s, %s, %s) RETURNING *""",
                (email, hash_password("devpass123"), name, role, email),
            )
            return cur.fetchone()

        owner = upsert_user("e2e-owner@uyimo.test", "shop_owner", "E2E Shop Owner")
        adm = upsert_user("e2e-admin@uyimo.test", "admin", "E2E Admin")

        cur.execute("SELECT * FROM shops WHERE owner_user_id = %s", (owner["id"],))
        shop = cur.fetchone()
        if not shop:
            cur.execute(
                """INSERT INTO shops (owner_user_id, name, slug, address, locality, pincode, latitude, longitude, status)
                   VALUES (%s, %s, %s, %s, %s, %s, %s, %s, 'approved') RETURNING *""",
                (owner["id"], "E2E Pets", "e2e-pets", "1 Test St", "Anna Nagar", "625020", 9.9252, 78.1490),
            )
            shop = cur.fetchone()
        conn.commit()

print(f"SHOP_ID={shop['id']}")
print(f"OWNER_TOKEN={create_access_token(owner)}")
print(f"ADMIN_TOKEN={create_access_token(adm)}")
