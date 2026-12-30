// Static-export shim — pairs with pets/[slug]/layout.tsx (slug = "_").
export function generateStaticParams() {
  return process.env.CAPACITOR_BUILD === "1" ? [{ id: "_" }] : [];
}

export default function PetIdLayout({ children }: { children: React.ReactNode }) {
  return children;
}
