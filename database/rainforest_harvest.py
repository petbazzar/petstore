#!/usr/bin/env python3
"""Harvest raw Amazon.in product data via Rainforest API into data/rainforest_*.jsonl.

This is the ONLY phase that spends credits. Afterwards catalog_bot replays the
dump offline (RAINFOREST_DUMP_ONLY=1) — classify/merge/insert cost nothing.

Resumable: ASINs already present in any data/rainforest_*.jsonl are skipped,
so re-runs only fetch what's new.

Usage:
    python rainforest_harvest.py            # harvest default dog keywords
    HARVEST_KEYWORDS="dog food,dog treats" python rainforest_harvest.py
Env knobs (os env or backend/.env):
    RAINFOREST_API_KEY / RAINFOREST_POSTCODE / RAINFOREST_DOMAIN
    HARVEST_KEYWORDS  CSV override
    HARVEST_PAGES     search pages per keyword (default 5)
    HARVEST_MAX       max product-detail credits this run (default 9000)
"""
import glob
import json
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)
import marketplace_sources as mkt  # noqa: E402

env = {}
for line in open(os.path.join(BASE, "..", "backend", ".env"), encoding="utf-8"):
    if "=" in line and not line.startswith("#"):
        k, v = line.split("=", 1)
        env[k.strip()] = v.strip().strip('"').strip("'")


def say(s):
    print(s, flush=True)


if not mkt.rainforest_enabled(env):
    sys.exit("Set RAINFOREST_API_KEY in backend/.env")
key = mkt._env(env, "RAINFOREST_API_KEY")

DEFAULT_KWS = [
    "dog food", "dry dog food", "wet dog food",
    "puppy food", "puppy dry food", "puppy wet food",
    "grain free dog food", "vet diet dog food",
    "dog treats", "dog biscuits", "dog training treats", "puppy treats",
    "dental chews for dogs", "dog dental sticks", "dog jerky",
    "dog chew bones", "dog gravy food", "dog food topper",
]
kws = [k.strip() for k in (os.getenv("HARVEST_KEYWORDS")
                           or env.get("HARVEST_KEYWORDS") or "").split(",") if k.strip()] \
      or DEFAULT_KWS
pages = int(os.getenv("HARVEST_PAGES") or env.get("HARVEST_PAGES", "5") or 5)
max_fetch = int(os.getenv("HARVEST_MAX") or env.get("HARVEST_MAX", "9000") or 9000)

os.makedirs(mkt.DATA_DIR, exist_ok=True)
QUEUE = os.path.join(mkt.DATA_DIR, "harvest_queue.json")
seen = set()
for fp in sorted(glob.glob(os.path.join(mkt.DATA_DIR, "rainforest_*.jsonl"))):
    for line in open(fp, encoding="utf-8"):
        try:
            a = json.loads(line)["product"].get("asin")
            if a:
                seen.add(a)
        except Exception:
            pass
say(f"=== rainforest harvest — {len(seen)} asins already in dump ===")

# Reuse a persisted ASIN queue when it was built for the same keywords —
# saves re-paying search credits after a failed/aborted run.
asins = []
try:
    q = json.load(open(QUEUE, encoding="utf-8"))
    if q.get("keywords") == kws:
        asins = [a for a in q.get("asins", []) if a not in seen]
        say(f"  reusing queue file: {len(asins)} unfetched asins")
except Exception:
    pass
if not asins:
    for kw in kws:
        got = mkt.rainforest_search_asins(kw, key, env, max_pages=pages, say=say)
        new = [a for a in got if a not in seen and a not in asins]
        say(f"  search '{kw}': {len(got)} asins ({len(new)} new)")
        asins += new
    try:
        json.dump({"keywords": kws, "asins": asins}, open(QUEUE, "w", encoding="utf-8"))
    except Exception:
        pass

say(f"{len(asins)} new asins to fetch (cap {max_fetch})")
stamp = time.strftime("%Y%m%d")
out = os.path.join(mkt.DATA_DIR, f"rainforest_{stamp}.jsonl")
n = skipped = streak = 0
todo = asins[:max_fetch]
workers = int(os.getenv("HARVEST_WORKERS") or env.get("HARVEST_WORKERS", "5") or 5)
say(f"fetching {len(todo)} products with {workers} workers ...")
with ThreadPoolExecutor(max_workers=workers) as ex:
    futs = {ex.submit(mkt.rainforest_product, a, key, env, say): a for a in todo}
    total = len(futs)
    for fut in as_completed(futs):
        p = fut.result()
        if p:
            with open(out, "a", encoding="utf-8") as f:
                f.write(json.dumps({"fetched": stamp, "product": p},
                                   ensure_ascii=False) + "\n")
            n += 1
            streak = 0
        else:
            skipped += 1
            streak += 1
            if streak >= 30:
                say("ABORT: 30 consecutive fetch failures (check Rainforest credits/plan)")
                for f2 in futs:
                    f2.cancel()
                break
        if (n + skipped) % 50 == 0:
            say(f"  progress {n + skipped}/{total} fetched={n} failed={skipped}")
say(f"done: {n} products -> {out} ({skipped} failed)")
