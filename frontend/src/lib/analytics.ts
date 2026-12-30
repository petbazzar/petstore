import { apiFetch } from "./api";

// First-party analytics (spec docs/specs/site-analytics.md). Fire-and-forget:
// failures are swallowed so tracking never blocks or breaks the storefront.
// Anonymous visitors reuse the pb_client_key id shared with guest location
// recents (AppContext.getClientKey) — one stable anonymous identity per browser.

export type AnalyticsEventType = "page_view" | "add_to_cart" | "checkout_started" | "contact_click";

function visitorKey(): string | undefined {
  try {
    let key = localStorage.getItem("pb_client_key");
    if (!key) {
      key = `g_${Math.random().toString(36).slice(2)}${Date.now().toString(36)}`;
      localStorage.setItem("pb_client_key", key);
    }
    return key;
  } catch {
    return undefined;
  }
}

export function trackEvent(
  eventType: AnalyticsEventType,
  path: string,
  meta: Record<string, unknown> = {}
) {
  if (typeof window === "undefined") return;
  apiFetch("/api/analytics/event", {
    method: "POST",
    body: JSON.stringify({
      event_type: eventType,
      path,
      // Logged-in users are identified server-side via the Bearer token.
      visitor_key: localStorage.getItem("pb_token") ? undefined : visitorKey(),
      meta,
    }),
  }).catch(() => {});
}
