from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from app import config
from app.config import CORS_ORIGINS
from app.cache import cache
from app.routers import auth, storefront, shop, admin, pet_discovery, locations, analytics, devices
from app.services import events


@asynccontextmanager
async def lifespan(_app: FastAPI):
    # Postgres LISTEN thread: fans NOTIFYs out to this worker's SSE subscribers.
    events.start_listener()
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
    events.stop_listener()


class GZipExceptEvents:
    """GZipMiddleware that skips */events paths. GZipResponder buffers small
    streaming writes inside the compressor (no per-chunk flush), which would
    delay SSE events; /events endpoints are served uncompressed instead."""

    def __init__(self, app, minimum_size: int = 1000) -> None:
        self.app = app
        self.gzip = GZipMiddleware(app, minimum_size=minimum_size)

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http" and scope.get("path", "").endswith("/events"):
            await self.app(scope, receive, send)
        else:
            await self.gzip(scope, receive, send)


app = FastAPI(
    title="Uyimo Pet Care Marketplace API",
    version="1.0.0",
    description="Multi-vendor pet care marketplace API with distance-based delivery, COD checkout, Shop Portal, and Platform Admin.",
    lifespan=lifespan,
)

app.add_middleware(GZipExceptEvents, minimum_size=1000)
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
app.include_router(analytics.router)
app.include_router(devices.router)


@app.get("/api/health")
def health():
    return {"status": "ok", "service": "uyimo-api", "cache": cache.backend}
