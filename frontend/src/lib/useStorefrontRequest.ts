import { useEffect, useState } from "react";
import { apiFetch } from "@/lib/api";
import { DEFAULT_MAX_AGE_MS, peekCache, readCache, writeCache } from "@/lib/requestCache";

interface Completed<T> {
  path: string;
  attempt: number;
  data?: T;
  error?: unknown;
  failed: boolean;
}

export function useStorefrontRequest<T = any>(path: string | null, maxAgeMs: number = DEFAULT_MAX_AGE_MS) {
  const [attempt, setAttempt] = useState(0);
  const [completed, setCompleted] = useState<Completed<T> | undefined>(() => {
    if (!path) return undefined;
    const hit = peekCache<T>(path);
    return hit === undefined ? undefined : { path, attempt: 0, data: hit, failed: false };
  });

  useEffect(() => {
    if (!path) return;
    // Fresh cache → render instantly with no network round-trip.
    if (attempt === 0 && readCache(path, maxAgeMs) !== undefined) return;
    const controller = new AbortController();
    apiFetch<T>(path, { signal: controller.signal }).then(
      (data) => {
        if (controller.signal.aborted) return;
        writeCache(path, data);
        setCompleted({ path, attempt, data, failed: false });
      },
      (error) => {
        if (!controller.signal.aborted) {
          setCompleted((previous) => ({ path, attempt, data: previous?.data, error, failed: true }));
        }
      }
    );
    return () => controller.abort();
  }, [path, attempt, maxAgeMs]);

  const cached = path ? peekCache<T>(path) : undefined;
  const current = completed?.path === path && completed.attempt === attempt ? completed : undefined;
  const data = current ? (current.data ?? cached) : cached;
  const failed = (current?.failed ?? false) && data === undefined;
  return {
    data: failed ? undefined : data,
    latestData: current?.data ?? cached ?? completed?.data,
    error: current?.error,
    failed,
    loading: data === undefined && !failed,
    retry: () => setAttempt((value) => value + 1),
  };
}
