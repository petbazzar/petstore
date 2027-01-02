"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  ArrowRight,
  MapPin,
  ShieldCheck,
  Truck,
  Banknote,
  Star,
  Store,
  Sparkles,
  Heart,
  Clock,
  Package,
  Search,
  Loader2,
} from "lucide-react";
import { StorefrontHeader } from "@/components/StorefrontHeader";
import { StorefrontFooter } from "@/components/StorefrontFooter";
import { LocationGate } from "@/components/LocationModal";
import { StorefrontLoadError } from "@/components/StorefrontLoadError";
import { formatINR } from "@/lib/api";
import { useStorefrontRequest } from "@/lib/useStorefrontRequest";
import { useApp, type Locality } from "@/context/AppContext";
import { useProducts } from "@/features/storefront/useProducts";
import { ShopComingSoon } from "@/components/ShopComingSoon";

// Shop-subdomain landing: the subdomain IS the store, so "/" shows the shop's
// own catalog with a store-scoped search — no detour through /products.
function ShopStoreSection({ locality, name }: { locality: Locality; name: string }) {
  const [q, setQ] = useState("");
  const { items, loading, loadingMore, failed, hasMore, loadMore, retry } =
    useProducts({ q }, locality);

  return (
    <section className="mx-auto max-w-7xl px-4 pt-10 sm:px-6">
      <div className="mb-6 flex flex-wrap items-center justify-between gap-4">
        <div>
          <span className="text-xs font-bold uppercase tracking-wider" style={{ color: "var(--pb-secondary)" }}>
            {name}'s store
          </span>
          <h2 className="mt-1 text-2xl font-extrabold tracking-tight sm:text-3xl">Shop the catalog</h2>
        </div>
        <form
          onSubmit={(e) => e.preventDefault()}
          className="flex w-full max-w-md items-center gap-2 rounded-2xl border bg-white px-4 py-3 shadow-sm"
          style={{ borderColor: "var(--pb-border)" }}
        >
          <Search className="h-5 w-5 shrink-0" style={{ color: "var(--pb-on-surface-muted)" }} />
          <input
            value={q}
            onChange={(e) => setQ(e.target.value)}
            placeholder={`Search ${name}'s store…`}
            className="w-full bg-transparent text-sm outline-none"
          />
        </form>
      </div>

      {loading ? (
        <div role="status" className="grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-4">
          <span className="sr-only">Loading products</span>
          {[1, 2, 3, 4].map((n) => (
            <div key={n} className="h-80 animate-pulse rounded-2xl bg-neutral-200/70" />
          ))}
        </div>
      ) : failed ? (
        <StorefrontLoadError title="Couldn't load the catalog" onRetry={retry} />
      ) : items.length === 0 ? (
        q ? (
          <p className="pb-card p-10 text-center text-sm" style={{ color: "var(--pb-on-surface-muted)" }}>
            Nothing in {name}'s store matches “{q}”.
          </p>
        ) : (
          <ShopComingSoon what="products" />
        )
      ) : (
        <>
          <div className="grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-4">
            {items.map((prod: any) => (
              <Link
                key={prod.slug || prod.id}
                href={`/products/${prod.slug}`}
                className="pb-card group flex flex-col overflow-hidden transition-all duration-200 hover:-translate-y-1 hover:border-[var(--pb-primary)]"
              >
                <div className="relative aspect-square overflow-hidden bg-[var(--pb-surface-low)]">
                  {prod.image_url ? (
                    <img
                      src={prod.image_url}
                      alt={prod.name}
                      className="h-full w-full object-cover transition-transform duration-300 group-hover:scale-105"
                    />
                  ) : (
                    <span className="flex h-full w-full items-center justify-center text-neutral-300">
                      <Package className="h-12 w-12" />
                    </span>
                  )}
                  {prod.tags?.[0] && (
                    <span
                      className="absolute left-3 top-3 rounded-full px-3 py-1 text-[11px] font-bold shadow-sm"
                      style={{ backgroundColor: "var(--pb-primary)", color: "#FFFFFF" }}
                    >
                      {prod.tags[0]}
                    </span>
                  )}
                </div>
                <div className="flex flex-1 flex-col p-4">
                  <div className="text-[11px] font-bold uppercase tracking-wider" style={{ color: "var(--pb-primary)" }}>
                    {prod.brand_name} {prod.pet_type_name ? `· ${prod.pet_type_name}` : ""}
                  </div>
                  <h3 className="mt-1 line-clamp-2 text-sm font-bold leading-snug group-hover:text-[var(--pb-primary)]">
                    {prod.name}
                  </h3>
                  <div className="mt-auto flex items-baseline justify-between pt-4">
                    <div>
                      <span className="text-lg font-extrabold">{formatINR(prod.min_price_inr)}</span>
                      {Number(prod.min_mrp_inr) > Number(prod.min_price_inr) && (
                        <span className="ml-1.5 text-xs line-through opacity-50">{formatINR(prod.min_mrp_inr)}</span>
                      )}
                    </div>
                    <span
                      className="rounded-lg px-2.5 py-1 text-xs font-bold"
                      style={{ backgroundColor: "var(--pb-primary-soft)", color: "var(--pb-primary-soft-text)" }}
                    >
                      View
                    </span>
                  </div>
                </div>
              </Link>
            ))}
          </div>
          {hasMore && (
            <div className="mt-8 flex justify-center">
              <button
                type="button"
                onClick={() => void loadMore()}
                disabled={loadingMore}
                className="pb-btn-primary inline-flex items-center gap-2 rounded-xl px-6 py-3 text-sm font-bold disabled:opacity-60"
              >
                {loadingMore ? <Loader2 className="h-4 w-4 animate-spin" /> : null}
                {loadingMore ? "Loading…" : "Load more products"}
              </button>
            </div>
          )}
        </>
      )}
    </section>
  );
}

export default function HomePage() {
  const { locality, shopSite } = useApp();
  const router = useRouter();

  // Inside the Capacitor app shell, land on the mobile-native UI instead.
  useEffect(() => {
    import("@capacitor/core")
      .then(({ Capacitor }) => {
        if (Capacitor.isNativePlatform()) router.replace("/m");
      })
      .catch(() => {});
  }, [router]);
  const { data, loading, failed, retry } = useStorefrontRequest(locality
    ? `/api/storefront/home?lat=${locality.lat}&lng=${locality.lng}&pincode=${encodeURIComponent(locality.pincode || "")}${shopSite ? `&shop_id=${shopSite.shop_id}` : ""}`
    : null);
  const petTypes = data?.pet_types || [];
  const categories = data?.categories || [];
  const products = data?.featured_products || [];
  const shops = data?.shops || [];

  if (!locality) {
    return (
      <div className="min-h-screen flex flex-col">
        <StorefrontHeader />
        <main className="flex-1 px-4 py-12">
          <LocationGate message="Set your delivery location to see nearby Madurai pet shops, live prices, and exact delivery distance." />
        </main>
        <StorefrontFooter />
      </div>
    );
  }

  return (
    <div className="min-h-screen flex flex-col">
      <StorefrontHeader />

      <main className="flex-1">
        {/* HERO SECTION — Rich Photography Banner */}
        <section className="mx-auto max-w-7xl px-4 pt-6 sm:px-6 lg:pt-8">
          <div
            className="relative overflow-hidden rounded-3xl border shadow-xl"
            style={{
              borderColor: "var(--pb-border)",
              ...(shopSite
                ? { background: "linear-gradient(120deg, var(--pb-primary), var(--pb-secondary))" }
                : { backgroundColor: "#142921" }),
            }}
          >
            <div className="grid grid-cols-1 lg:grid-cols-12">
              <div className="relative z-10 flex flex-col justify-center p-7 sm:p-10 lg:col-span-6 lg:p-12 text-white">
                <div className="inline-flex w-fit items-center gap-2 rounded-full bg-white/15 px-3.5 py-1.5 text-xs font-semibold backdrop-blur-sm">
                  <MapPin className="h-3.5 w-3.5" style={{ color: shopSite ? "rgba(255,255,255,0.85)" : "#FE9571" }} />
                  <span>Delivering across {locality.name}</span>
                </div>

                <h1 className="mt-4 text-3xl font-extrabold leading-tight tracking-tight sm:text-4xl lg:text-5xl">
                  {shopSite ? shopSite.brand_hero_headline || `Welcome to ${shopSite.name}` : "Everything your pet loves, from trusted Madurai shops."}
                </h1>

                <p className="mt-4 max-w-xl text-sm leading-relaxed text-white/85 sm:text-base">
                  {shopSite
                    ? shopSite.brand_hero_text || shopSite.brand_tagline || shopSite.description || "Your neighborhood pet shop — now online. Easy Cash on Delivery, powered by UYIMO."
                    : "Compare live prices, stock, and distance-based delivery across verified local pet stores—with easy Cash on Delivery, pet-first grooming & vet care."}
                </p>

                <div className="mt-7 flex flex-wrap gap-3">
                  <Link
                    href="/products"
                    className="pb-btn-secondary inline-flex items-center gap-2 rounded-xl px-6 py-3 text-sm font-bold shadow-lg"
                  >
                    {shopSite ? shopSite.brand_hero_cta || `Shop ${shopSite.name}` : "Shop Marketplace"} <ArrowRight className="h-4 w-4" />
                  </Link>
                  {(!shopSite || (shopSite.offers && (shopSite.offers.grooming || shopSite.offers.hostel || shopSite.offers.vet || shopSite.offers.training || shopSite.offers.mating))) && (
                    <Link
                      href="/services"
                      className="inline-flex items-center gap-2 rounded-xl border border-white/30 bg-white/10 px-6 py-3 text-sm font-bold text-white backdrop-blur-sm transition hover:bg-white/20"
                    >
                      <Sparkles className="h-4 w-4" /> Book Grooming &amp; Vets
                    </Link>
                  )}
                </div>

                <div className="mt-8 grid grid-cols-3 gap-3 border-t border-white/15 pt-6 text-xs">
                  <div className="flex items-center gap-2">
                    <ShieldCheck className="h-4 w-4 shrink-0" style={{ color: shopSite ? "rgba(255,255,255,0.8)" : "#9ED1BD" }} />
                    <span>100% Genuine Sealed</span>
                  </div>
                  <div className="flex items-center gap-2">
                    <Truck className="h-4 w-4 shrink-0" style={{ color: shopSite ? "rgba(255,255,255,0.8)" : "#9ED1BD" }} />
                    <span>2–4 hr Madurai Delivery</span>
                  </div>
                  <div className="flex items-center gap-2">
                    <Banknote className="h-4 w-4 shrink-0" style={{ color: shopSite ? "rgba(255,255,255,0.8)" : "#9ED1BD" }} />
                    <span>Cash on Delivery</span>
                  </div>
                </div>
              </div>

              <div className="relative min-h-[280px] sm:min-h-[360px] lg:col-span-6">
                <img
                  src={shopSite?.brand_hero_image_url || shopSite?.image_url || "/images/hero-pets.jpg"}
                  alt={shopSite ? shopSite.name : "Happy golden retriever and ginger cat at home"}
                  className="h-full w-full object-cover"
                />
                {shopSite ? (
                  <>
                    <div
                      className="absolute inset-0 lg:hidden"
                      style={{ background: "linear-gradient(to top, color-mix(in srgb, var(--pb-primary) 70%, transparent), transparent)" }}
                    />
                    <div
                      className="absolute inset-0 hidden lg:block"
                      style={{ background: "linear-gradient(to right, var(--pb-primary), color-mix(in srgb, var(--pb-primary) 20%, transparent), transparent)" }}
                    />
                  </>
                ) : (
                  <div className="absolute inset-0 bg-gradient-to-t from-[#142921]/70 via-transparent to-transparent lg:bg-gradient-to-r lg:from-[#142921] lg:via-[#142921]/20 lg:to-transparent" />
                )}
              </div>
            </div>
          </div>
        </section>

        {failed ? (
          <div className="mx-auto max-w-7xl px-4 pt-12 sm:px-6">
            <StorefrontLoadError title="We couldn't load the storefront" onRetry={retry} />
          </div>
        ) : !loading && !products.length && !shops.length && !shopSite ? (
          <p role="status" className="mx-auto max-w-7xl px-4 pt-12 text-center text-sm text-[var(--pb-on-surface-muted)] sm:px-6">
            There are no products or shops to browse yet. Please check back later.
          </p>
        ) : null}

        {/* SHOP BY PET — Visual Pet Portrait Cards */}
        {petTypes.length > 1 && <section className="mx-auto max-w-7xl px-4 pt-12 sm:px-6">
          <div className="mb-6 flex items-end justify-between">
            <div>
              <span
                className="text-xs font-bold uppercase tracking-wider"
                style={{ color: "var(--pb-secondary)" }}
              >
                Tailored Nutrition &amp; Care
              </span>
              <h2 className="mt-1 text-2xl font-extrabold tracking-tight sm:text-3xl">
                Shop by Pet
              </h2>
            </div>
            <Link
              href="/products"
              className="text-sm font-semibold hover:underline"
              style={{ color: "var(--pb-primary)" }}
            >
              View full catalog &rarr;
            </Link>
          </div>

          <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-5">
            {petTypes.map((pt: any) => (
              <Link
                key={pt.id}
                href={`/products?pet=${pt.slug}`}
                className="pb-card group overflow-hidden transition-all duration-200 hover:-translate-y-1 hover:border-[var(--pb-primary)]"
              >
                <div className="aspect-square overflow-hidden bg-[var(--pb-surface-low)]">
                  <img
                    src={pt.image_url}
                    alt={pt.name}
                    className="h-full w-full object-cover transition-transform duration-300 group-hover:scale-105"
                  />
                </div>
                <div className="p-4 text-center">
                  <h3 className="text-base font-bold group-hover:text-[var(--pb-primary)]">
                    {pt.name}
                  </h3>
                  <p
                    className="mt-1 line-clamp-2 text-xs"
                    style={{ color: "var(--pb-on-surface-muted)" }}
                  >
                    {pt.tagline}
                  </p>
                </div>
              </Link>
            ))}
          </div>
        </section>}

        {/* POPULAR CATEGORIES */}
        {categories.length > 0 && <section className="mx-auto max-w-7xl px-4 pt-12 sm:px-6">
          <div className="mb-6">
            <h2 className="text-2xl font-extrabold tracking-tight">Popular Categories</h2>
          </div>
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-5">
            {categories.slice(0, 10).map((cat: any) => (
              <Link
                key={cat.id}
                href={`/products?category=${cat.slug}`}
                className="group flex items-center gap-3 rounded-2xl border bg-white p-3 transition hover:border-[var(--pb-primary)] hover:shadow-md"
                style={{ borderColor: "var(--pb-border)" }}
              >
                <img
                  src={cat.image_url}
                  alt={cat.name}
                  className="h-14 w-14 shrink-0 rounded-xl object-cover"
                />
                <div className="min-w-0">
                  <div className="truncate text-sm font-bold group-hover:text-[var(--pb-primary)]">
                    {cat.name}
                  </div>
                  <div className="text-xs" style={{ color: "var(--pb-on-surface-muted)" }}>
                    {cat.pet_name}
                  </div>
                </div>
              </Link>
            ))}
          </div>
        </section>}

        {/* SHOP MODE — the subdomain is the store: catalog + store search first */}
        {shopSite && <ShopStoreSection locality={locality} name={shopSite.name} />}

        {/* FEATURED PRODUCTS — marketplace mode only (shop mode shows the full store above) */}
        {!shopSite && (loading || products.length > 0) && <section className="mx-auto max-w-7xl px-4 pt-14 sm:px-6">
          <div className="mb-6 flex flex-wrap items-end justify-between gap-4">
            <div>
              <span
                className="text-xs font-bold uppercase tracking-wider"
                style={{ color: "var(--pb-secondary)" }}
              >
                Best Multi-Shop Deals in Madurai
              </span>
              <h2 className="mt-1 text-2xl font-extrabold tracking-tight sm:text-3xl">
                Featured Pet Essentials
              </h2>
            </div>
            <Link
              href="/products"
              className="pb-btn-primary inline-flex items-center gap-1.5 rounded-xl px-4 py-2 text-xs font-bold sm:text-sm"
            >
              Browse All Products <ArrowRight className="h-4 w-4" />
            </Link>
          </div>

          {loading ? (
            <div role="status" className="grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-4">
              <span className="sr-only">Loading storefront</span>
              {[1, 2, 3, 4].map((n) => (
                <div key={n} className="h-80 animate-pulse rounded-2xl bg-neutral-200/70" />
              ))}
            </div>
          ) : (
            <div className="grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-4">
              {products.map((prod: any) => (
                <Link
                  key={prod.id}
                  href={`/products/${prod.slug}`}
                  className="pb-card group flex flex-col overflow-hidden transition-all duration-200 hover:-translate-y-1 hover:border-[var(--pb-primary)]"
                >
                  <div className="relative aspect-square overflow-hidden bg-[var(--pb-surface-low)]">
                    {prod.image_url ? (
                      <img
                        src={prod.image_url}
                        alt={prod.name}
                        className="h-full w-full object-cover transition-transform duration-300 group-hover:scale-105"
                      />
                    ) : (
                      <span className="flex h-full w-full items-center justify-center text-neutral-300">
                        <Package className="h-12 w-12" />
                      </span>
                    )}
                    {prod.tags?.[0] && (
                      <span
                        className="absolute left-3 top-3 rounded-full px-3 py-1 text-[11px] font-bold shadow-sm"
                        style={{
                          backgroundColor: "var(--pb-primary)",
                          color: "#FFFFFF",
                        }}
                      >
                        {prod.tags[0]}
                      </span>
                    )}
                    {!shopSite && (
                      <span className="absolute bottom-3 right-3 rounded-full bg-white/95 px-2.5 py-1 text-[11px] font-bold shadow-sm" style={{ color: "var(--pb-secondary-hover)" }}>
                        {prod.shop_count} Madurai {prod.shop_count === 1 ? "shop" : "shops"}
                      </span>
                    )}
                  </div>

                  <div className="flex flex-1 flex-col p-4">
                    <div
                      className="text-[11px] font-bold uppercase tracking-wider"
                      style={{ color: "var(--pb-primary)" }}
                    >
                      {prod.brand_name} &middot; {prod.pet_type_name}
                    </div>
                    <h3 className="mt-1 line-clamp-2 text-sm font-bold leading-snug group-hover:text-[var(--pb-primary)]">
                      {prod.name}
                    </h3>
                    <div className="mt-1 text-xs" style={{ color: "var(--pb-on-surface-muted)" }}>
                      {prod.variant_count} pack {prod.variant_count === 1 ? "size" : "sizes"} available
                    </div>

                    <div className="mt-auto flex items-baseline justify-between pt-4">
                      <div>
                        <span className="text-lg font-extrabold">
                          {formatINR(prod.min_price_inr)}
                        </span>
                        {Number(prod.min_mrp_inr) > Number(prod.min_price_inr) && (
                          <span className="ml-1.5 text-xs line-through opacity-50">
                            {formatINR(prod.min_mrp_inr)}
                          </span>
                        )}
                      </div>
                      <span
                        className="rounded-lg px-2.5 py-1 text-xs font-bold"
                        style={{
                          backgroundColor: "var(--pb-primary-soft)",
                          color: "var(--pb-primary-soft-text)",
                        }}
                      >
                        {shopSite ? "View" : "Compare"}
                      </span>
                    </div>
                  </div>
                </Link>
              ))}
            </div>
          )}
        </section>}

        {/* POPULAR LOCAL MADURAI SHOPS — marketplace only; a shop subdomain shows no other sellers */}
        {!shopSite && shops.length > 0 && <section className="mx-auto max-w-7xl px-4 pt-14 sm:px-6">
          <div className="mb-6 flex flex-wrap items-end justify-between gap-4">
            <div>
              <span
                className="text-xs font-bold uppercase tracking-wider"
                style={{ color: "var(--pb-secondary)" }}
              >
                Verified Local Retailers &middot; Distance From {locality.name}
              </span>
              <h2 className="mt-1 text-2xl font-extrabold tracking-tight sm:text-3xl">
                Popular Madurai Pet Shops
              </h2>
            </div>
            <Link href="/shops" className="text-sm font-semibold hover:underline" style={{ color: "var(--pb-primary)" }}>
              View all shops &rarr;
            </Link>
          </div>

          <div className="grid grid-cols-1 gap-5 md:grid-cols-2 lg:grid-cols-4">
            {shops.map((shop: any) => (
              <div key={shop.id} className="pb-card overflow-hidden flex flex-col">
                <div className="relative h-36 overflow-hidden">
                  <img
                    src={shop.image_url || "/images/shop-interior.jpg"}
                    alt={shop.name}
                    className="h-full w-full object-cover"
                  />
                  <span className="absolute right-3 top-3 inline-flex items-center gap-1 rounded-full bg-white/95 px-2.5 py-1 text-xs font-bold shadow">
                    <Star className="h-3.5 w-3.5 fill-amber-400 text-amber-400" />
                    {shop.rating}
                  </span>
                  <span
                    className="absolute bottom-3 left-3 rounded-full px-2.5 py-1 text-[11px] font-bold text-white"
                    style={{
                      backgroundColor: shop.delivery.can_deliver
                        ? "var(--pb-primary)"
                        : "#6B7280",
                    }}
                  >
                    {shop.distance_km} km away
                  </span>
                </div>

                <div className="flex flex-1 flex-col p-4">
                  <div className="flex items-center gap-1.5 text-base font-bold">
                    <Store className="h-4 w-4 shrink-0" style={{ color: "var(--pb-primary)" }} />
                    <span className="truncate">{shop.name}</span>
                  </div>
                  <p className="mt-1 text-xs" style={{ color: "var(--pb-on-surface-muted)" }}>
                    {shop.locality}, Madurai &middot; {shop.pincode}
                  </p>

                  <div
                    className="mt-3 rounded-xl p-2.5 text-xs"
                    style={{
                      backgroundColor: shop.delivery.can_deliver
                        ? "var(--pb-primary-soft)"
                        : "var(--pb-error-soft)",
                      color: shop.delivery.can_deliver
                        ? "var(--pb-primary-soft-text)"
                        : "var(--pb-error)",
                    }}
                  >
                    {shop.delivery.can_deliver ? (
                      <div className="space-y-0.5">
                        <div className="font-bold">
                          Delivery:{" "}
                          {shop.delivery.delivery_charge_inr === 0
                            ? "FREE"
                            : formatINR(shop.delivery.delivery_charge_inr)}{" "}
                          &middot; {shop.delivery.estimated_time}
                        </div>
                        <div className="opacity-80">
                          Free above {formatINR(shop.free_delivery_above_inr)}
                        </div>
                      </div>
                    ) : (
                      <div className="font-bold">
                        Outside {shop.max_delivery_km} km delivery range (Store pickup only)
                      </div>
                    )}
                  </div>
                </div>
              </div>
            ))}
          </div>
        </section>}

        {/* SERVICES & MY PETS FEATURED MODULES */}
        <section className="mx-auto max-w-7xl px-4 pt-14 sm:px-6">
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            {/* Grooming & Vet Services Highlight */}
            <div className="pb-card overflow-hidden grid grid-cols-1 sm:grid-cols-12">
              <div className="sm:col-span-5">
                <img
                  src="/images/services-grooming-banner.jpg"
                  alt="Pet grooming spa in Madurai"
                  className="h-56 w-full object-cover sm:h-full"
                />
              </div>
              <div className="flex flex-col justify-center p-6 sm:col-span-7">
                <span
                  className="w-fit rounded-full px-3 py-1 text-xs font-bold"
                  style={{
                    backgroundColor: "var(--pb-secondary-soft)",
                    color: "var(--pb-secondary-soft-text)",
                  }}
                >
                  Pet-First Services Directory
                </span>
                <h3 className="mt-3 text-xl font-extrabold">
                  Grooming, Vets &amp; Boarding tailored to your pet
                </h3>
                <p className="mt-2 text-sm" style={{ color: "var(--pb-on-surface-muted)" }}>
                  Select your pet first (Dog or Cat) to immediately see verified Madurai groomers, 24/7 vet hospitals, and boarding hostels.
                </p>
                <div className="mt-5">
                  <Link
                    href="/services"
                    className="pb-btn-primary inline-flex items-center gap-2 rounded-xl px-5 py-2.5 text-sm font-bold"
                  >
                    Explore Pet Services <ArrowRight className="h-4 w-4" />
                  </Link>
                </div>
              </div>
            </div>

            {/* My Pets Reminders Highlight */}
            <div className="pb-card overflow-hidden grid grid-cols-1 sm:grid-cols-12">
              <div className="sm:col-span-5">
                <img
                  src="/images/pet-vet.jpg"
                  alt="Veterinarian checking golden retriever puppy"
                  className="h-56 w-full object-cover sm:h-full"
                />
              </div>
              <div className="flex flex-col justify-center p-6 sm:col-span-7">
                <span
                  className="w-fit rounded-full px-3 py-1 text-xs font-bold"
                  style={{
                    backgroundColor: "var(--pb-primary-soft)",
                    color: "var(--pb-primary-soft-text)",
                  }}
                >
                  My Pets Health Hub
                </span>
                <h3 className="mt-3 text-xl font-extrabold">
                  Never miss a vaccination or tick-care reminder
                </h3>
                <p className="mt-2 text-sm" style={{ color: "var(--pb-on-surface-muted)" }}>
                  Keep dedicated profiles for each pet with vaccination due dates, medication schedules, weight logs, and vet appointments.
                </p>
                <div className="mt-5 flex items-center gap-3">
                  <Link
                    href="/my-pets"
                    className="pb-btn-secondary inline-flex items-center gap-2 rounded-xl px-5 py-2.5 text-sm font-bold"
                  >
                    <Heart className="h-4 w-4" /> Open My Pets
                  </Link>
                  <span className="flex items-center gap-1 text-xs font-medium" style={{ color: "var(--pb-on-surface-muted)" }}>
                    <Clock className="h-3.5 w-3.5" /> Live reminders
                  </span>
                </div>
              </div>
            </div>
          </div>
        </section>
      </main>

      <StorefrontFooter />
    </div>
  );
}
