from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from app import config
from app.config import CORS_ORIGINS
from app.cache import cache
from app.routers import auth, storefront, shop, admin, pet_discovery, locations


@asynccontextmanager
async def lifespan(_app: FastAPI):
    if config.ADMIN_BOOTSTRAP_EMAIL and config.ADMIN_BOOTSTRAP_PASSWORD:
        from app.auth import hash_password
        from app.db import get_db

        email = config.ADMIN_BOOTSTRAP_EMAIL.lower()
        with get_db() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT id FROM users WHERE email = %s", (email,))
                row = cur.fetchone()
                if row:
                    cur.execute(
                        "UPDATE users SET password_hash = %s, role = 'admin' WHERE id = %s",
                        (hash_password(config.ADMIN_BOOTSTRAP_PASSWORD), row["id"]),
                    )
                else:
                    cur.execute(
                        "INSERT INTO users (email, password_hash, full_name, role) VALUES (%s, %s, %s, 'admin')",
                        (email, hash_password(config.ADMIN_BOOTSTRAP_PASSWORD), config.ADMIN_BOOTSTRAP_NAME),
                    )
            conn.commit()
    yield


app = FastAPI(
    title="Uyimo Pet Care Marketplace API",
    version="1.0.0",
    description="Multi-vendor pet care marketplace API with distance-based delivery, COD checkout, Shop Portal, and Platform Admin.",
    lifespan=lifespan,
)

app.add_middleware(GZipMiddleware, minimum_size=1000)
app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS + ["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(storefront.router)
app.include_router(shop.router)
app.include_router(admin.router)
app.include_router(pet_discovery.router)
app.include_router(locations.router)


@app.get("/api/health")
def health():
    return {"status": "ok", "service": "uyimo-api", "cache": cache.backend}
