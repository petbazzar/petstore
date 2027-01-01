import { NextResponse } from "next/server";
import type { NextRequest } from "next/server";

// Shop branding storefronts: hosts shaped like <sub>.<STOREFRONT_BASE_DOMAIN>
// (e.g. happypaws.uyimo.in) get an x-shop-subdomain request header. The root
// layout resolves it via GET /api/storefront/resolve-site and emits
// uyimo-shop* meta tags — the seam for the shop-mode scoped rendering.
const BASE = (process.env.STOREFRONT_BASE_DOMAIN || "uyimo.in").toLowerCase();
const RESERVED = new Set([
  "www", "api", "admin", "shop", "app", "m", "mail", "support",
  "assets", "cdn", "status", "docs", "noreply", "smtp", "static",
]);

export function middleware(req: NextRequest) {
  const host = (req.headers.get("host") || "").toLowerCase().split(":")[0].replace(/\.$/, "");
  const suffix = `.${BASE}`;
  if (!host.endsWith(suffix)) return NextResponse.next();
  const sub = host.slice(0, -suffix.length);
  if (!sub || sub.includes(".") || RESERVED.has(sub)) return NextResponse.next();
  const headers = new Headers(req.headers);
  headers.set("x-shop-subdomain", sub);
  return NextResponse.next({ request: { headers } });
}

export const config = {
  matcher: "/((?!_next/static|_next/image|favicon.ico|images|api/).*)",
};
