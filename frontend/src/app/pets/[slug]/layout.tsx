// Static-export shim — see products/[slug]/layout.tsx. Generates a single
// placeholder so `output: "export"` succeeds; the mobile app uses /m/pets.
// Empty for the web build so slugs render on demand.
export function generateStaticParams() {
  return process.env.CAPACITOR_BUILD === "1" ? [{ slug: "_" }] : [];
}

export default function PetSlugLayout({ children }: { children: React.ReactNode }) {
  return children;
}
