import { API_BASE } from "./api";

// Subscribe to a Server-Sent Events endpoint via fetch + ReadableStream so the
// Bearer token can be sent (native EventSource cannot set headers). Calls
// onEvent(eventName) for each `event:` line; reconnects with backoff until the
// returned cleanup function runs.
export function subscribeEvents(path: string, onEvent: (event: string) => void): () => void {
  const controller = new AbortController();
  let closed = false;
  let retryMs = 2000;
  let timer: number | undefined;

  const connect = async () => {
    try {
      const token = localStorage.getItem("pb_token");
      const res = await fetch(`${API_BASE}${path}`, {
        headers: {
          Accept: "text/event-stream",
          ...(token ? { Authorization: `Bearer ${token}` } : {}),
        },
        cache: "no-store",
        signal: controller.signal,
      });
      if (!res.ok || !res.body) throw new Error(`events ${res.status}`);
      retryMs = 2000;
      const reader = res.body.getReader();
      const decoder = new TextDecoder();
      let buf = "";
      for (;;) {
        const { done, value } = await reader.read();
        if (done) break;
        buf += decoder.decode(value, { stream: true });
        let idx: number;
        while ((idx = buf.indexOf("\n\n")) >= 0) {
          const frame = buf.slice(0, idx);
          buf = buf.slice(idx + 2);
          for (const line of frame.split("\n")) {
            if (line.startsWith("event:")) onEvent(line.slice(6).trim());
          }
        }
      }
    } catch {
      // aborted or network failure -> reconnect below
    }
    if (!closed) {
      timer = window.setTimeout(connect, retryMs);
      retryMs = Math.min(retryMs * 2, 30000);
    }
  };

  void connect();
  return () => {
    closed = true;
    window.clearTimeout(timer);
    controller.abort();
  };
}
