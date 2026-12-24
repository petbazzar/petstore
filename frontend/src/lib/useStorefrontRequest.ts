import { useEffect, useState } from "react";
import { apiFetch } from "@/lib/api";

export function useStorefrontRequest<T = any>(path: string | null) {
  const [attempt, setAttempt] = useState(0);
  const [completed, setCompleted] = useState<{
    path: string;
    attempt: number;
    data?: T;
    error?: unknown;
    failed: boolean;
  }>();

  useEffect(() => {
    if (!path) return;
    const controller = new AbortController();
    apiFetch<T>(path, { signal: controller.signal }).then(
      (data) => {
        if (!controller.signal.aborted) setCompleted({ path, attempt, data, failed: false });
      },
      (error) => {
        if (!controller.signal.aborted) {
          setCompleted((previous) => ({ path, attempt, data: previous?.data, error, failed: true }));
        }
      }
    );
    return () => controller.abort();
  }, [path, attempt]);

  const current = completed?.path === path && completed.attempt === attempt ? completed : undefined;
  return {
    data: current?.failed ? undefined : current?.data,
    latestData: completed?.data,
    error: current?.error,
    failed: current?.failed ?? false,
    loading: !current,
    retry: () => setAttempt((value) => value + 1),
  };
}
