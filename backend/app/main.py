import os
import threading
import time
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


class BurstLimitMiddleware:
    """Per-client-IP GET burst limiter + global in-flight work bound.

    A misbehaving client (e.g. a frontend refetch loop) can fire dozens of
    identical requests/sec; rejecting the excess with a cheap 429 keeps
    handler slots and memory available for real traffic. MAX_INFLIGHT caps
    concurrent handler executions — the real memory driver — while
    uvicorn's socket-level --limit-concurrency stays a high flood guardrail.
    SSE streams and mutating methods are exempt from both."""

    LIMIT = int(os.getenv("BURST_LIMIT", "40"))
    WINDOW = 5.0
    MAX_INFLIGHT = int(os.getenv("MAX_INFLIGHT", "40"))

    def __init__(self, app) -> None:
        self.app = app
        self._hits: dict[str, list[float]] = {}
        self._lock = threading.Lock()
        self._inflight = 0

    def _client_ip(self, scope) -> str:
        headers = dict(scope.get("headers") or [])
        cf = headers.get(b"cf-connecting-ip")
        if cf:
            return cf.decode().strip()
        xff = headers.get(b"x-forwarded-for")
        if xff:
            for part in reversed(xff.decode().split(",")):
                if part.strip():
                    return part.strip()
        client = scope.get("client")
        return client[0] if client else "unknown"

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope.get("method") not in ("GET", "HEAD") or scope.get("path", "").endswith("/events"):
            await self.app(scope, receive, send)
            return
        ip = self._client_ip(scope)
        now = time.monotonic()
        with self._lock:
            stamps = [t for t in self._hits.get(ip, ()) if now - t < self.WINDOW]
            over = len(stamps) >= self.LIMIT
            if not over:
                stamps.append(now)
            self._hits[ip] = stamps
            if len(self._hits) > 1000:
                self._hits = {k: v for k, v in self._hits.items() if v}
        if over:
            await self._reject(send, 429, {"detail": "Too many requests — slow down and retry"}, retry_after=True)
            return
        with self._lock:
            if self._inflight >= self.MAX_INFLIGHT:
                saturated = True
            else:
                self._inflight += 1
                saturated = False
        if saturated:
            await self._reject(send, 503, {"detail": "Server busy — retry shortly"})
            return
        try:
            await self.app(scope, receive, send)
        finally:
            with self._lock:
                self._inflight -= 1

    @staticmethod
    async def _reject(send, status: int, payload: dict, retry_after: bool = False) -> None:
        import json as _json

        body = _json.dumps(payload).encode()
        headers = [(b"content-type", b"application/json"), (b"connection", b"close")]
        if retry_after:
            headers.append((b"retry-after", b"5"))
        await send({"type": "http.response.start", "status": status, "headers": headers})
        await send({"type": "http.response.body", "body": body})


app = FastAPI(
    title="Uyimo Pet Care Marketplace API",
    version="1.0.0",
    description="Multi-vendor pet care marketplace API with distance-based delivery, COD checkout, Shop Portal, and Platform Admin.",
    lifespan=lifespan,
)

app.add_middleware(BurstLimitMiddleware)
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
