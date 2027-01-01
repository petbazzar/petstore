"use client";

import React from "react";
import Link from "next/link";
import {
  ArrowRight,
  MapPin,
  Star,
  Store,
  Truck,
  Sparkles,
  Stethoscope,
  Home,
  Award,
  Heart,
  PawPrint,
  ExternalLink,
  HeartHandshake,
} from "lucide-react";
import { StorefrontHeader } from "@/components/StorefrontHeader";
import { StorefrontFooter } from "@/components/StorefrontFooter";
import { LocationGate } from "@/components/LocationModal";
import { StorefrontLoadError } from "@/components/StorefrontLoadError";
import { formatINR } from "@/lib/api";
import { useStorefrontRequest } from "@/lib/useStorefrontRequest";
import { useApp } from "@/context/AppContext";

const OFFER_LABELS: [string, string, any][] = [
  ["products", "Products", Store],
  ["grooming", "Grooming", Sparkles],
  ["hostel", "Hostel", Home],
  ["vet", "Vet", Stethoscope],
  ["training", "Training", Award],
  ["mating", "Mating", Heart],
];

// P3: shops as first-class browse targets on the marketplace domain.
export default function ShopsPage() {
  const { locality, user, setPreferredShop, setAuthModalOpen } = useApp();
  const { data, loading, failed, retry } = useStorefrontRequest(locality
    ? `/api/storefront/shops?lat=${locality.lat}&lng=${locality.lng}&pincode=${encodeURIComponent(locality.pincode || "")}`
    : null);

  const shops: any[] = data?.shops || [];

  if (!locality) {
    return (
      <div className="min-h-screen flex flex-col">
        <StorefrontHeader />
        <main className="flex-1 px-4 py-12">
          <LocationGate message="Set your delivery location to see pet shops near you with live delivery times." />
        </main>
        <StorefrontFooter />
      </div>
    );
  }

  return (
    <div className="min-h-screen flex flex-col">
      <StorefrontHeader />
      <main className="mx-auto w-full max-w-7xl flex-1 px-4 py-8 sm:px-6">
        <div className="mb-8">
          <span className="text-xs font-bold uppercase tracking-wider" style={{ color: "var(--pb-secondary)" }}>
            Verified local pet shops
          </span>
          <h1 className="mt-1 text-3xl font-extrabold tracking-tight sm:text-4xl">
            Pet shops near {locality.name}
          </h1>
          <p className="mt-2 max-w-xl text-sm" style={{ color: "var(--pb-on-surface-muted)" }}>
            Every shop delivers on its own terms — distance, fees and delivery time are calculated live for your location.
          </p>
        </div>

        {loading ? (
          <div role="status" className="grid grid-cols-1 gap-5 md:grid-cols-2 lg:grid-cols-3">
            <span className="sr-only">Loading shops</span>
            {[1, 2, 3, 4, 5, 6].map((n) => (
              <div key={n} className="h-72 animate-pulse rounded-2xl bg-neutral-200/70" />
            ))}
          </div>
        ) : failed ? (
          <StorefrontLoadError title="Couldn't load shops" onRetry={retry} />
        ) : shops.length === 0 ? (
          <div className="pb-card p-12 text-center">
            <Store className="mx-auto h-10 w-10 opacity-40" />
            <p className="mt-3 font-bold">No shops onboarded yet</p>
            <p className="mt-1 text-sm" style={{ color: "var(--pb-on-surface-muted)" }}>Check back soon — local pet shops are joining.</p>
          </div>
        ) : (
          <div className="grid grid-cols-1 gap-5 md:grid-cols-2 lg:grid-cols-3">
            {shops.map((shop: any) => (
              <div key={shop.id} className="pb-card flex flex-col overflow-hidden">
                <div className="relative h-36 overflow-hidden">
                  <img src={shop.image_url || "/images/shop-interior.jpg"} alt={shop.name} className="h-full w-full object-cover" />
                  {(shop.rating ?? 0) > 0 && (
                    <span className="absolute right-3 top-3 inline-flex items-center gap-1 rounded-full bg-white/95 px-2.5 py-1 text-xs font-bold shadow">
                      <Star className="h-3.5 w-3.5 fill-amber-400 text-amber-400" />{shop.rating}
                    </span>
                  )}
                  <span
                    className="absolute bottom-3 left-3 rounded-full px-2.5 py-1 text-[11px] font-bold text-white"
                    style={{ backgroundColor: shop.delivery?.can_deliver ? "var(--pb-primary)" : "#6B7280" }}
                  >
                    {shop.distance_km} km away
                  </span>
                </div>

                <div className="flex flex-1 flex-col p-4">
                  <div className="flex items-center gap-1.5 text-base font-bold">
                    <Store className="h-4 w-4 shrink-0" style={{ color: "var(--pb-primary)" }} />
                    <span className="truncate">{shop.name}</span>
                  </div>
                  <p className="mt-0.5 text-xs" style={{ color: "var(--pb-on-surface-muted)" }}>
                    {shop.locality}{shop.city ? `, ${shop.city}` : ""}{shop.pincode ? ` · ${shop.pincode}` : ""}
                  </p>

                  <div className="mt-2.5 flex flex-wrap gap-1.5">
                    {OFFER_LABELS.filter(([k]) => shop.offers?.[k]).map(([k, label, Icon]) => (
                      <span
                        key={k}
                        className="inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[10px] font-bold"
                        style={{ backgroundColor: "var(--pb-secondary-soft)", color: "var(--pb-secondary-soft-text)" }}
                      >
                        <Icon className="h-3 w-3" />{label}
                      </span>
                    ))}
                  </div>

                  <div
                    className="mt-3 rounded-xl p-2.5 text-xs"
                    style={{
                      backgroundColor: shop.delivery?.can_deliver ? "var(--pb-primary-soft)" : "var(--pb-error-soft)",
                      color: shop.delivery?.can_deliver ? "var(--pb-primary-soft-text)" : "var(--pb-error)",
                    }}
                  >
                    {shop.delivery?.can_deliver ? (
                      <div className="space-y-0.5">
                        <div className="font-bold">
                          Delivery: {shop.delivery.delivery_charge_inr === 0 ? "FREE" : formatINR(shop.delivery.delivery_charge_inr)} · {shop.delivery.estimated_time}
                        </div>
                        <div className="opacity-80">Free above {formatINR(shop.delivery?.free_delivery_above_inr || 0)}</div>
                      </div>
                    ) : (
                      <div className="font-bold"><Truck className="mr-1 inline h-3.5 w-3.5" />{shop.delivery?.reason || "Doesn't deliver to your location"}</div>
                    )}
                  </div>

                  <div className="mt-2 flex items-center gap-3 text-[11px] font-semibold" style={{ color: "var(--pb-on-surface-muted)" }}>
                    {shop.product_count > 0 && <span>{shop.product_count} products</span>}
                    {shop.pet_count > 0 && <span className="inline-flex items-center gap-0.5"><PawPrint className="h-3 w-3" />{shop.pet_count} pets</span>}
                  </div>

                  <button
                    type="button"
                    onClick={() => {
                      if (!user) { setAuthModalOpen(true); return; }
                      void setPreferredShop(user.preferred_shop_id === shop.id ? null : shop.id);
                    }}
                    className={`mt-3 inline-flex items-center justify-center gap-1.5 rounded-xl border px-3 py-2 text-xs font-bold transition ${
                      user?.preferred_shop_id === shop.id ? "text-white" : ""
                    }`}
                    style={
                      user?.preferred_shop_id === shop.id
                        ? { backgroundColor: "var(--pb-primary)", borderColor: "var(--pb-primary)" }
                        : { borderColor: "var(--pb-border)", color: "var(--pb-primary)" }
                    }
                  >
                    <HeartHandshake className="h-3.5 w-3.5" />
                    {user?.preferred_shop_id === shop.id ? "Your shop" : "Set as my shop"}
                  </button>

                  <div className="mt-auto flex gap-2 pt-4">
                    <Link
                      href={`/products?shop_id=${shop.id}&shop=${encodeURIComponent(shop.name)}`}
                      className="pb-btn-primary flex-1 rounded-xl px-3 py-2.5 text-center text-xs font-bold"
                    >
                      Browse products
                    </Link>
                    {shop.subdomain && shop.subdomain_status === "approved" && (
                      <a
                        href={`https://${shop.subdomain}.uyimo.in`}
                        target="_blank"
                        rel="noreferrer"
                        className="inline-flex items-center gap-1 rounded-xl border px-3 py-2.5 text-xs font-bold"
                        style={{ borderColor: "var(--pb-border)", color: "var(--pb-primary)" }}
                      >
                        <ExternalLink className="h-3.5 w-3.5" /> Store site
                      </a>
                    )}
                  </div>
                </div>
              </div>
            ))}
          </div>
        )}
      </main>
      <StorefrontFooter />
    </div>
  );
}
