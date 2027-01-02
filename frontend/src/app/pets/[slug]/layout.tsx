// Static-export shim — see products/[slug]/layout.tsx. Generates a single
// placeholder so `output: "export"` succeeds; the mobile app uses /m/pets.
// Returning it for the web build too lets the headers() call in
// pets/[slug]/[id]/layout.tsx mark the route dynamic at build time —
// without it, on-demand renders stay in the static path and 500 on
// DYNAMIC_SERVER_USAGE (the root layout reads headers() for shop branding).
export function generateStaticParams() {
  return [{ slug: "_" }];
}

export default function PetSlugLayout({ children }: { children: React.ReactNode }) {
  return children;
}
