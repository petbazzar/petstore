import type { Metadata } from "next";
import { Suspense } from "react";
import { headers } from "next/headers";
import "./globals.css";
import { AppProvider } from "@/context/AppContext";
import { AuthModal } from "@/components/AuthModal";
import { LocationModal } from "@/components/LocationModal";
import { AnalyticsTracker } from "@/components/AnalyticsTracker";

export const metadata: Metadata = {
  icons: { icon: "/images/uyimo-logo.webp", apple: "/images/uyimo-logo.webp" },
  title: "Uyimo — Madurai Multi-Vendor Pet Care Marketplace",
  description:
    "Compare genuine pet food, treats, grooming & local vet services across verified Madurai pet shops with distance-based COD delivery.",
};

interface ShopSite {
  shop_id: number;
  name: string;
  slug?: string;
  subdomain: string;
  brand_logo_url: string | null;
  brand_color: string | null;
  brand_primary: string | null;
  brand_secondary?: string | null;
  brand_accent: string | null;
  brand_tagline: string | null;
  brand_hero_headline?: string | null;
  brand_hero_text?: string | null;
  brand_hero_cta?: string | null;
  brand_hero_image_url?: string | null;
  image_url?: string | null;
  description?: string | null;
  locality?: string | null;
  phone?: string | null;
  offers?: {
    products: boolean;
    grooming: boolean;
    hostel: boolean;
    vet: boolean;
    training: boolean;
    mating: boolean;
  } | null;
}

// Shop branding storefronts: middleware tags <sub>.<base-domain> hosts with
// x-shop-subdomain; here we resolve it to the approved shop and emit
// uyimo-shop* meta tags — the seam the shop-mode rendering will consume.
async function resolveShopSite(sub: string): Promise<ShopSite | null> {
  const backend = process.env.BACKEND_INTERNAL_URL || "http://127.0.0.1:8000";
  const base = (process.env.STOREFRONT_BASE_DOMAIN || "uyimo.in").toLowerCase();
  try {
    const res = await fetch(
      `${backend}/api/storefront/resolve-site?host=${encodeURIComponent(`${sub}.${base}`)}`,
      { next: { revalidate: 60 } },
    );
    if (!res.ok) return null;
    return (await res.json()) as ShopSite;
  } catch {
    return null;
  }
}

export default async function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  // headers() doesn't exist in the Capacitor static-export build — skip the
  // whole shop-site resolution there (the app has no shop subdomains anyway).
  const sub =
    process.env.CAPACITOR_BUILD === "1"
      ? null
      : (await headers()).get("x-shop-subdomain");
  const shopSite = sub ? await resolveShopSite(sub) : null;
  return (
    <html lang="en">
      <head>
        {shopSite && (
          <>
            <meta name="uyimo-shop" content={shopSite.subdomain} />
            <meta name="uyimo-shop-id" content={String(shopSite.shop_id)} />
            <meta name="uyimo-shop-name" content={shopSite.name} />
            {shopSite.brand_color && <meta name="uyimo-shop-color" content={shopSite.brand_color} />}
          </>
        )}
        {/* shop-site theming: repaint the whole portal in the shop's brand colors */}
        {shopSite?.brand_primary && (
          <style
            dangerouslySetInnerHTML={{
              __html: `:root{--pb-primary:${shopSite.brand_primary};--pb-primary-hover:${shopSite.brand_primary};--pb-primary-soft:${shopSite.brand_primary}1a;--pb-primary-soft-text:${shopSite.brand_primary};${shopSite.brand_secondary ? `--pb-secondary:${shopSite.brand_secondary};--pb-secondary-hover:${shopSite.brand_secondary};--pb-secondary-soft:${shopSite.brand_secondary}1a;--pb-secondary-soft-text:${shopSite.brand_secondary};` : ""}}`,
            }}
          />
        )}
        <link rel="preconnect" href="https://fonts.googleapis.com" />
        <link rel="preconnect" href="https://fonts.gstatic.com" crossOrigin="anonymous" />
        <link
          href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap"
          rel="stylesheet"
        />
      </head>
      <body style={{ fontFamily: '"Plus Jakarta Sans", system-ui, sans-serif' }}>
        <AppProvider shopSite={shopSite}>
          {children}
          <AuthModal />
          <LocationModal />
          <Suspense fallback={null}>
            <AnalyticsTracker />
          </Suspense>
        </AppProvider>
      </body>
    </html>
  );
}
