// Static-export shim: the mobile (Capacitor) build uses `output: "export"`,
// which needs params enumerated at build time. A single placeholder page keeps
// the export valid — the app navigates to /m/product?slug= instead.
// The web build returns an empty list so every slug renders on demand, and
// `dynamicParams` stays unset (default true) — setting it to `false` would
// make the production server 404 every real slug.
export function generateStaticParams() {
  return process.env.CAPACITOR_BUILD === "1" ? [{ slug: "_" }] : [];
}

export default function SlugLayout({ children }: { children: React.ReactNode }) {
  return children;
}
