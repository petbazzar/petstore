import json
import threading
import time
from typing import Any, Optional
from decimal import Decimal
from datetime import date, datetime
from app.config import REDIS_URL, CACHE_TTL_SECONDS

try:
    import redis as redis_lib
except ImportError:
    redis_lib = None


def _json_default(obj: Any) -> Any:
    if isinstance(obj, Decimal):
        return float(obj)
    if isinstance(obj, (datetime, date)):
        return obj.isoformat()
    return str(obj)


class HybridCache:
    """Uses Redis when REDIS_URL is configured and reachable; otherwise falls back to an in-memory TTL cache."""

    MEM_MAX_BYTES = 64 * 1024 * 1024  # 64MB cap for the in-process cache

    def __init__(self):
        self._lock = threading.Lock()
        self._mem: dict[str, tuple[float, str]] = {}
        self._mem_bytes = 0
        self._redis = None
        self.backend = "memory"

        if REDIS_URL and redis_lib is not None:
            try:
                client = redis_lib.from_url(
                    REDIS_URL,
                    decode_responses=True,
                    socket_connect_timeout=2,
                    socket_timeout=2,
                )
                client.ping()
                self._redis = client
                self.backend = "redis"
            except Exception:
                self._redis = None
                self.backend = "memory"

    def get(self, key: str) -> Optional[Any]:
        if self._redis is not None:
            try:
                raw = self._redis.get(key)
                if raw is not None:
                    return json.loads(raw)
                return None
            except Exception:
                pass
        with self._lock:
            entry = self._mem.get(key)
            if not entry:
                return None
            expires_at, raw = entry
            if time.monotonic() > expires_at:
                self._mem_bytes -= len(raw)
                del self._mem[key]
                return None
            return json.loads(raw)

    def set(self, key: str, value: Any, ttl: int = CACHE_TTL_SECONDS) -> None:
        raw = json.dumps(value, default=_json_default)
        if self._redis is not None:
            try:
                self._redis.setex(key, ttl, raw)
                return
            except Exception:
                pass
        with self._lock:
            # Cap in-memory cache by count AND bytes — large cached payloads
            # (e.g. storefront responses) can OOM a small instance.
            if len(self._mem) > 500 or self._mem_bytes + len(raw) > self.MEM_MAX_BYTES:
                now = time.monotonic()
                expired = [k for k, (exp, _) in self._mem.items() if exp <= now]
                for k in expired:
                    self._mem_bytes -= len(self._mem[k][1])
                    del self._mem[k]
                if len(self._mem) > 500 or self._mem_bytes + len(raw) > self.MEM_MAX_BYTES:
                    self._mem.clear()
                    self._mem_bytes = 0
            if len(raw) <= self.MEM_MAX_BYTES:
                old = self._mem.get(key)
                if old:
                    self._mem_bytes -= len(old[1])
                self._mem[key] = (time.monotonic() + ttl, raw)
                self._mem_bytes += len(raw)

    def invalidate_prefix(self, prefix: str) -> None:
        if self._redis is not None:
            try:
                keys = list(self._redis.scan_iter(match=f"{prefix}*", count=200))
                if keys:
                    self._redis.delete(*keys)
            except Exception:
                pass
        with self._lock:
            to_delete = [k for k in self._mem if k.startswith(prefix)]
            for k in to_delete:
                self._mem_bytes -= len(self._mem[k][1])
                del self._mem[k]


cache = HybridCache()
