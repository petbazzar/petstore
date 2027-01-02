// Static-export shim: the mobile (Capacitor) build uses `output: "export"`,
// which needs params enumerated at build time. A single placeholder page keeps
// the export valid — the app navigates to /m/product?slug= instead.
// The web build returns the same placeholder: attempting to prerender it hits
// headers() below → the route is classified dynamic (ƒ) and every real slug
// renders on demand. `dynamicParams` stays unset (default true) — setting it
// to `false` would make the production server 404 every real slug.
import { headers } from "next/headers";

export function generateStaticParams() {
  return [{ slug: "_" }];
}

export default async function SlugLayout({ children }: { children: React.ReactNode }) {
  // The root layout reads headers() for shop-subdomain branding, so this
  // route must render dynamically — a static-marked route hitting a dynamic
  // API at request time 500s with DYNAMIC_SERVER_USAGE. Skipped in the
  // Capacitor build, where export is fully static by definition.
  if (process.env.CAPACITOR_BUILD !== "1") await headers();
  return children;
}
