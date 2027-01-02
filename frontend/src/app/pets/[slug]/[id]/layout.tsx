// Static-export shim — pairs with pets/[slug]/layout.tsx (slug = "_").
// headers() marks the route dynamic in the web build: the root layout reads
// headers() for shop-subdomain branding, and a static-marked route hitting a
// dynamic API at request time 500s with DYNAMIC_SERVER_USAGE.
import { headers } from "next/headers";

export function generateStaticParams() {
  return [{ id: "_" }];
}

export default async function PetIdLayout({ children }: { children: React.ReactNode }) {
  if (process.env.CAPACITOR_BUILD !== "1") await headers();
  return children;
}
