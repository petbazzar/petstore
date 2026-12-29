// Static-export shim — pairs with pets/[slug]/layout.tsx (slug = "_").
export const dynamicParams = false;

export function generateStaticParams() {
  return [{ id: "_" }];
}

export default function PetIdLayout({ children }: { children: React.ReactNode }) {
  return children;
}
