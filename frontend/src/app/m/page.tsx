"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  ArrowRight,
  BadgeCheck,
  Banknote,
  Cat,
  Clock,
  Dog,
  Fish,
  MapPin,
  Package,
  PawPrint,
  Rabbit,
  Search,
  Sparkles,
  Store,
  Truck,
  Twitter,
} from "lucide-react";
import { LocationGate } from "@/components/LocationModal";
import { RetryCard, Skeleton } from "@/components/mobile/ui";
import { ShopComingSoon } from "@/components/ShopComingSoon";
import { useHome } from "@/features/storefront/hooks";
import { useProducts } from "@/features/storefront/useProducts";
import { formatINR } from "@/lib/api";
import { useApp, type Locality } from "@/context/AppContext";

const PET_ICONS: Record<string, any> = { dog: Dog, cat: Cat, bird: Twitter, fish: Fish, rabbit: Rabbit };

export default function MobileHome() {
  const { locality, openLocationModal, user, setAuthModalOpen, shopSite } = useApp();
  const router = useRouter();
  const [q, setQ] = useState("");
  const { data, loading, failed, retry } = useHome(locality);

  const submitSearch = (e: React.FormEvent) => {
    e.preventDefault();
    const query = q.trim();
    if (query) router.push(`/m/products?q=${encodeURIComponent(query)}`);
  };

  if (!locality) {
    return (
      <div className="px-4 py-6">
        <div className="pb-hero overflow-hidden rounded-3xl p-6 text-white shadow-xl">
          <div className="text-[11px] font-bold uppercase tracking-widest opacity-80">Uyimo</div>
          <h1 className="mt-1 text-2xl font-extrabold leading-tight">Pet essentials, delivered fast</h1>
          <p className="mt-2 text-sm opacity-90">Food, treats, pets, grooming & vets — from verified shops near you.</p>
        </div>
        <div className="mt-6">
          <LocationGate message="Set your delivery location once — we'll show prices, distances and pets near you." />
        </div>
      </div>
    );
  }

  if (loading) {
    return (
      <div className="space-y-5 px-4 pt-3">
        <Skeleton className="h-36 w-full rounded-3xl" />
        <div className="flex gap-3">
          {Array.from({ length: 5 }).map((_, i) => (
            <Skeleton key={i} className="h-14 w-14 shrink-0 rounded-full" />
          ))}
        </div>
        <div className="grid grid-cols-2 gap-2.5">
          {Array.from({ length: 4 }).map((_, i) => <Skeleton key={i} className="h-14" />)}
        </div>
        <Skeleton className="h-32 w-full" />
      </div>
    );
  }
  if (failed || !data) return <RetryCard onRetry={retry} />;

  const petTypes = data.pet_types || [];
  const categories = data.categories || [];
  const featured = data.featured_products || [];
  const shops = data.shops || [];

  return (
    <div className="pb-6">
      <div className="mx-4 mt-3 overflow-hidden rounded-3xl text-white shadow-lg" style={{ backgroundColor: "var(--pb-primary)" }}>
        <div className="relative p-5">
          <div className="text-[11px] font-bold uppercase tracking-widest opacity-80">
            {shopSite ? shopSite.name : `Hi ${user?.full_name?.split(" ")[0] || "there"} 👋`}
          </div>
          <h1 className="mt-1 text-2xl font-extrabold leading-tight">
            {shopSite ? (shopSite.brand_tagline || "Everything for your pet, delivered in hours") : <>Everything for your pet,<br />delivered in hours</>}
          </h1>
          <div className="mt-3 flex flex-wrap gap-2 text-[11px] font-bold">
            <span className="inline-flex items-center gap-1 rounded-full bg-white/15 px-2.5 py-1"><Banknote className="h-3 w-3" /> Cash on Delivery</span>
            <span className="inline-flex items-center gap-1 rounded-full bg-white/15 px-2.5 py-1"><Truck className="h-3 w-3" /> Local shops</span>
            <span className="inline-flex items-center gap-1 rounded-full bg-white/15 px-2.5 py-1"><BadgeCheck className="h-3 w-3" /> Verified pets</span>
          </div>
          <PawPrint className="pointer-events-none absolute -bottom-6 -right-4 h-28 w-28 opacity-10" />
        </div>
      </div>

      <form onSubmit={submitSearch} className="mx-4 mt-3 flex items-center gap-2 rounded-2xl border px-4 py-3.5 shadow-sm" style={{ borderColor: "var(--pb-border)", backgroundColor: "var(--pb-surface-card)" }}>
        <Search className="h-5 w-5 shrink-0" style={{ color: "var(--pb-on-surface-muted)" }} />
        <input
          value={q}
          onChange={(e) => setQ(e.target.value)}
          placeholder={shopSite ? `Search ${shopSite.name}'s store…` : "Search food, treats, toys…"}
          className="w-full bg-transparent text-sm outline-none"
        />
      </form>

      {petTypes.length > 1 && (
        <section className="mt-6">
          <div className="mb-3 flex items-center justify-between px-4">
            <h2 className="text-sm font-extrabold uppercase tracking-wide" style={{ color: "var(--pb-on-surface-muted)" }}>Shop by Pet</h2>
            <Link href="/m/products" className="inline-flex items-center gap-0.5 text-xs font-bold" style={{ color: "var(--pb-primary)" }}>
              All <ArrowRight className="h-3 w-3" />
            </Link>
          </div>
          <div className="no-scrollbar flex snap-x snap-mandatory gap-3 overflow-x-auto px-4 pb-1">
            {petTypes.map((pt: any) => {
              const Icon = PET_ICONS[(pt.slug || "").toLowerCase()] || PawPrint;
              return (
                <Link key={pt.slug || pt.name} href={`/m/products?pet=${encodeURIComponent(pt.slug || pt.name)}`} className="flex w-16 shrink-0 snap-start flex-col items-center gap-1.5">
                  <span className="flex h-14 w-14 items-center justify-center rounded-full border-2 shadow-sm" style={{ borderColor: "var(--pb-primary-soft)", backgroundColor: "var(--pb-primary-soft)", color: "var(--pb-primary)" }}>
                    {pt.image_url ? <img src={pt.image_url} alt={pt.name} className="h-7 w-7 rounded-full object-cover" /> : <Icon className="h-6 w-6" />}
                  </span>
                  <span className="text-[11px] font-bold">{pt.name}</span>
                </Link>
              );
            })}
          </div>
        </section>
      )}

      {categories.length > 0 && (
        <section className="mt-5 px-4">
          <h2 className="mb-3 text-sm font-extrabold uppercase tracking-wide" style={{ color: "var(--pb-on-surface-muted)" }}>Categories</h2>
          <div className="grid grid-cols-2 gap-2.5">
            {categories.slice(0, 6).map((c: any) => (
              <Link key={c.slug || c.name} href={`/m/products?category=${encodeURIComponent(c.slug || c.name)}`} className="pb-card flex items-center gap-2.5 p-3">
                <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl" style={{ backgroundColor: "var(--pb-primary-soft)", color: "var(--pb-primary)" }}>
                  {c.image_url ? <img src={c.image_url} alt="" className="h-5 w-5 rounded object-cover" /> : <PawPrint className="h-4 w-4" />}
                </span>
                <span className="truncate text-xs font-bold">{c.name}</span>
              </Link>
            ))}
          </div>
        </section>
      )}

      {/* Shop mode: the subdomain IS the store — show the shop's catalog grid directly */}
      {shopSite && <ShopStoreGrid locality={locality} />}
      {!shopSite && featured.length > 0 && (
        <section className="mt-6">
          <div className="mb-3 flex items-center justify-between px-4">
            <h2 className="text-sm font-extrabold uppercase tracking-wide" style={{ color: "var(--pb-on-surface-muted)" }}>Featured Products</h2>
            <Link href="/m/products" className="inline-flex items-center gap-0.5 text-xs font-bold" style={{ color: "var(--pb-primary)" }}>
              View all <ArrowRight className="h-3 w-3" />
            </Link>
          </div>
          <div className="no-scrollbar flex snap-x snap-mandatory gap-3 overflow-x-auto px-4 pb-1">
            {featured.map((p: any) => (
              <Link key={p.slug || p.id} href={`/m/product?slug=${encodeURIComponent(p.slug)}`} className="pb-card w-36 shrink-0 snap-start overflow-hidden">
                <div className="relative h-32 w-full overflow-hidden bg-neutral-100">
                  {p.image_url ? (
                    <img src={p.image_url} alt={p.name} loading="lazy" className="h-full w-full object-cover" />
                  ) : (
                    <span className="flex h-full w-full items-center justify-center text-neutral-300">
                      <Package className="h-8 w-8" />
                    </span>
                  )}
                </div>
                <div className="p-2.5">
                  <div className="line-clamp-2 min-h-8 text-xs font-bold leading-snug">{p.name}</div>
                  <div className="mt-1 text-sm font-extrabold">{formatINR(p.min_price_inr)}</div>
                </div>
              </Link>
            ))}
          </div>
        </section>
      )}

      <section className={`mt-6 grid gap-3 px-4 ${shopSite?.offers && !(shopSite.offers.grooming || shopSite.offers.hostel || shopSite.offers.vet || shopSite.offers.training || shopSite.offers.mating) ? "grid-cols-1" : "grid-cols-2"}`}>
        <Link href="/m/pets" className="relative overflow-hidden rounded-2xl p-4 text-white shadow-md" style={{ backgroundColor: "var(--pb-primary)" }}>
          <PawPrint className="h-7 w-7" />
          <div className="mt-2 text-sm font-extrabold">Adopt a Pet</div>
          <div className="text-[11px] opacity-85">Verified breeders near you</div>
          <Sparkles className="pointer-events-none absolute -bottom-3 -right-3 h-16 w-16 opacity-15" />
        </Link>
        {(!shopSite?.offers || shopSite.offers.grooming || shopSite.offers.hostel || shopSite.offers.vet || shopSite.offers.training || shopSite.offers.mating) && (
          <Link href="/m/services" className="relative overflow-hidden rounded-2xl border p-4 shadow-sm" style={{ borderColor: "var(--pb-border)", backgroundColor: "var(--pb-surface-card)" }}>
            <Sparkles className="h-7 w-7" style={{ color: "var(--pb-primary)" }} />
            <div className="mt-2 text-sm font-extrabold">Services</div>
            <div className="text-[11px]" style={{ color: "var(--pb-on-surface-muted)" }}>Grooming, vets & hostels</div>
          </Link>
        )}
      </section>

      {!shopSite && shops.length > 0 && (
        <section className="mt-6 px-4">
          <div className="mb-3 flex items-center justify-between">
            <h2 className="text-sm font-extrabold uppercase tracking-wide" style={{ color: "var(--pb-on-surface-muted)" }}>Shops Near You</h2>
            <Link href="/m/shops" className="inline-flex items-center gap-0.5 text-xs font-bold" style={{ color: "var(--pb-primary)" }}>
              See all <ArrowRight className="h-3 w-3" />
            </Link>
          </div>
          <div className="space-y-2.5">
            {shops.slice(0, 5).map((s: any) => (
              <Link key={s.id} href={`/m/products?shop_id=${s.id}&shop=${encodeURIComponent(s.name)}`} className="pb-card flex items-center gap-3 p-3.5">
                <span className="flex h-11 w-11 shrink-0 items-center justify-center overflow-hidden rounded-2xl" style={{ backgroundColor: "var(--pb-primary-soft)", color: "var(--pb-primary)" }}>
                  {s.image_url ? <img src={s.image_url} alt="" className="h-full w-full object-cover" /> : <Store className="h-5 w-5" />}
                </span>
                <div className="min-w-0 flex-1">
                  <div className="truncate text-sm font-extrabold">{s.name}</div>
                  <div className="mt-0.5 flex items-center gap-2 text-[11px]" style={{ color: "var(--pb-on-surface-muted)" }}>
                    <span className="inline-flex items-center gap-0.5"><MapPin className="h-3 w-3" /> {s.locality}</span>
                    {s.distance_km != null && <span>{s.distance_km} km</span>}
                    {s.delivery?.estimated_time && <span className="inline-flex items-center gap-0.5"><Clock className="h-3 w-3" /> {s.delivery.estimated_time}</span>}
                  </div>
                </div>
                <ArrowRight className="h-4 w-4 shrink-0 opacity-40" />
              </Link>
            ))}
          </div>
        </section>
      )}

      {!user && (
        <button
          type="button"
          onClick={() => setAuthModalOpen(true)}
          className="mx-4 mt-6 w-[calc(100%-2rem)] rounded-2xl border-2 border-dashed p-4 text-center text-sm font-bold"
          style={{ borderColor: "var(--pb-primary)", color: "var(--pb-primary)" }}
        >
          Sign in to order & track deliveries
        </button>
      )}
    </div>
  );
}

// Shop-subdomain landing: "/" IS the store — the shop's catalog grid upfront,
// scoped automatically by useProducts via AppContext.shopSite.
function ShopStoreGrid({ locality }: { locality: Locality }) {
  const { items, loading, failed, retry } = useProducts({}, locality);
  const { shopSite } = useApp();
  return (
    <section className="mt-6 px-4">
      <div className="mb-3 flex items-center justify-between">
        <h2 className="text-sm font-extrabold uppercase tracking-wide" style={{ color: "var(--pb-on-surface-muted)" }}>
          {shopSite?.name}'s Store
        </h2>
        <Link href="/m/products" className="inline-flex items-center gap-0.5 text-xs font-bold" style={{ color: "var(--pb-primary)" }}>
          View all <ArrowRight className="h-3 w-3" />
        </Link>
      </div>
      {loading ? (
        <div className="grid grid-cols-2 gap-3">
          {Array.from({ length: 4 }).map((_, i) => <Skeleton key={i} className="h-44 rounded-2xl" />)}
        </div>
      ) : failed ? (
        <RetryCard onRetry={retry} />
      ) : items.length === 0 ? (
        <ShopComingSoon what="products" />
      ) : (
        <div className="grid grid-cols-2 gap-3">
          {items.map((p: any) => (
            <Link key={p.slug || p.id} href={`/m/product?slug=${encodeURIComponent(p.slug)}`} className="pb-card overflow-hidden">
              <div className="relative aspect-square w-full overflow-hidden bg-neutral-100">
                {p.image_url ? (
                  <img src={p.image_url} alt={p.name} loading="lazy" className="h-full w-full object-cover" />
                ) : (
                  <span className="flex h-full w-full items-center justify-center text-neutral-300">
                    <Package className="h-8 w-8" />
                  </span>
                )}
              </div>
              <div className="p-3">
                <div className="line-clamp-2 min-h-9 text-xs font-bold leading-snug">{p.name}</div>
                <div className="mt-1.5 flex items-baseline gap-1.5">
                  <span className="text-sm font-extrabold">{formatINR(p.min_price_inr)}</span>
                  {(p.min_mrp_inr ?? 0) > p.min_price_inr && (
                    <span className="text-[10px] line-through" style={{ color: "var(--pb-on-surface-muted)" }}>{formatINR(p.min_mrp_inr)}</span>
                  )}
                </div>
              </div>
            </Link>
          ))}
        </div>
      )}
    </section>
  );
}
