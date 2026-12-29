// Static-export shim: the mobile (Capacitor) build uses `output: "export"`,
// which needs params enumerated at build time. A single placeholder page keeps
// the export valid — the app navigates to /m/product?slug= instead. The web
// deployment builds without CAPACITOR_BUILD and is unaffected.
export const dynamicParams = false;

export function generateStaticParams() {
  return [{ slug: "_" }];
}

export default function SlugLayout({ children }: { children: React.ReactNode }) {
  return children;
}
