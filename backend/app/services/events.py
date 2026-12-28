"""Real-time portal updates via Postgres LISTEN/NOTIFY + local SSE fan-out.

Topics:
    shop:{shop_id}  — shop portal badge/list changes
    user:{user_id}  — customer order/booking changes
    admin           — platform-wide admin metrics changes

Mutation sites call notify(cur, topic) INSIDE their transaction — pg_notify
is transactional, so the event is delivered if and only if the surrounding
commit succeeds (no publish-after-commit bookkeeping). Each API worker runs
one dedicated LISTEN thread (started in the FastAPI lifespan) that fans
notifications out to this worker's in-process SSE subscribers, so delivery
works identically with any number of uvicorn workers.

The listener uses a synchronous psycopg connection on its own thread — this
avoids psycopg's async-event-loop requirements (incompatible with uvicorn's
ProactorEventLoop on Windows dev machines) and needs no loop policy changes.

Requires Postgres LISTEN/NOTIFY on a session-mode connection (the default
5432 Supabase pooler port is session mode and works; a transaction-mode
pooler would not).
"""

import asyncio
import logging
import threading
from typing import Dict, Optional, Set

import psycopg

from app.config import DATABASE_URL

log = logging.getLogger("uyimo.events")

CHANNEL = "uyimo_events"
_POLL_SECONDS = 5

_loop: Optional[asyncio.AbstractEventLoop] = None
_subscribers: Dict[str, Set["asyncio.Queue[str]"]] = {}
_stop = threading.Event()


def subscribe(topic: str) -> "asyncio.Queue[str]":
    """Register a local subscriber; call from the loop serving the SSE stream."""
    global _loop
    _loop = asyncio.get_running_loop()
    q: "asyncio.Queue[str]" = asyncio.Queue(maxsize=16)
    _subscribers.setdefault(topic, set()).add(q)
    return q


def unsubscribe(topic: str, q: "asyncio.Queue[str]") -> None:
    subs = _subscribers.get(topic)
    if not subs:
        return
    subs.discard(q)
    if not subs:
        _subscribers.pop(topic, None)


def publish(topic: str, event: str = "metrics") -> None:
    """Fan an event out to this worker's subscribers. Called from the LISTEN
    thread — hands the put off to the subscriber's event loop."""
    loop = _loop
    subs = _subscribers.get(topic)
    if loop is None or loop.is_closed() or not subs:
        return
    for q in list(subs):
        try:
            loop.call_soon_threadsafe(_offer, q, event)
        except RuntimeError:
            # Loop closed between the check and the call (e.g. shutdown/tests).
            pass


def _offer(q: "asyncio.Queue[str]", event: str) -> None:
    try:
        q.put_nowait(event)
    except asyncio.QueueFull:
        # Coalesce: one queued refresh is enough.
        pass


def notify(cur, topic: str, event: str = "metrics") -> None:
    """Enqueue a transactional notification inside the caller's transaction.
    Delivered to all workers' LISTEN connections iff the transaction commits."""
    cur.execute("SELECT pg_notify(%s, %s)", (CHANNEL, f"{topic}|{event}"))


def dispatch(payload: str) -> None:
    """Route a NOTIFY payload (`topic|event`) to local subscribers."""
    topic, _, event = payload.partition("|")
    publish(topic, event or "metrics")


def listen_forever() -> None:
    """LISTEN on a dedicated sync connection and fan NOTIFYs out to local
    subscribers. Reconnects with backoff; returns when stop_listener() runs
    or the process exits (daemon thread)."""
    _stop.clear()
    backoff = 1.0
    while not _stop.is_set():
        try:
            with psycopg.connect(DATABASE_URL, autocommit=True) as conn:
                conn.execute(f'LISTEN "{CHANNEL}"')
                log.info("events listener connected (%s)", CHANNEL)
                backoff = 1.0
                # notifies() yields None on timeout — lets us re-check _stop.
                for note in conn.notifies(timeout=_POLL_SECONDS):
                    if _stop.is_set():
                        return
                    if note is None:
                        continue
                    dispatch(note.payload)
        except Exception as e:
            if _stop.is_set():
                return
            log.warning("events listener disconnected (%r); retrying in %.0fs", e, backoff)
            _stop.wait(backoff)
            backoff = min(backoff * 2, 30.0)


def start_listener() -> threading.Thread:
    t = threading.Thread(target=listen_forever, name="uyimo-events-listener", daemon=True)
    t.start()
    return t


def stop_listener() -> None:
    _stop.set()


def shop_topic(shop_id: int) -> str:
    return f"shop:{shop_id}"


def user_topic(user_id: int) -> str:
    return f"user:{user_id}"


ADMIN_TOPIC = "admin"
