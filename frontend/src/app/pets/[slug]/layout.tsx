// Static-export shim — see products/[slug]/layout.tsx. Generates a single
// placeholder so `output: "export"` succeeds; the mobile app uses /m/pets.
export const dynamicParams = false;

export function generateStaticParams() {
  return [{ slug: "_" }];
}

export default function PetSlugLayout({ children }: { children: React.ReactNode }) {
  return children;
}
