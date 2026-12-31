// In-memory response cache shared across route navigations.
// Every page remounts on navigation, so hook state alone cannot survive
// going back — this module-level map does (for the lifetime of the JS session).

type Entry = { data: unknown; ts: number };

const entries = new Map<string, Entry>();
const MAX_ENTRIES = 150;

export const DEFAULT_MAX_AGE_MS = 60_000;

/** Returns the cached value regardless of age — use for instant render. */
export function peekCache<T>(key: string): T | undefined {
  return entries.get(key)?.data as T | undefined;
}

/** Returns the cached value only when it is younger than maxAgeMs. */
export function readCache<T>(key: string, maxAgeMs: number = DEFAULT_MAX_AGE_MS): T | undefined {
  const e = entries.get(key);
  return e && Date.now() - e.ts <= maxAgeMs ? (e.data as T) : undefined;
}

export function writeCache(key: string, data: unknown): void {
  entries.delete(key);
  entries.set(key, { data, ts: Date.now() });
  while (entries.size > MAX_ENTRIES) {
    const oldest = entries.keys().next().value;
    if (oldest === undefined) break;
    entries.delete(oldest);
  }
}

/**
 * Keeps matching entries for instant render but marks them stale so the next
 * mount silently revalidates. Use after mutations that change server data.
 */
export function markCacheStale(prefix: string): void {
  for (const [key, e] of entries) {
    if (key.startsWith(prefix)) e.ts = 0;
  }
}

export function invalidateCache(prefix: string): void {
  for (const key of [...entries.keys()]) {
    if (key.startsWith(prefix)) entries.delete(key);
  }
}
