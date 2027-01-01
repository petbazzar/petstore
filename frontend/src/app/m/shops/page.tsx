"use client";

import React from "react";
import Link from "next/link";
import { ArrowRight, Clock, HeartHandshake, MapPin, Star, Store, Truck } from "lucide-react";
import { LocationGate } from "@/components/LocationModal";
import { RetryCard, RowSkeleton } from "@/components/mobile/ui";
import { useStorefrontRequest } from "@/lib/useStorefrontRequest";
import { formatINR } from "@/lib/api";
import { useApp } from "@/context/AppContext";

// P3: shops browse for the mobile shell.
export default function MobileShops() {
  const { locality, user, setPreferredShop, setAuthModalOpen } = useApp();
  const { data, loading, failed, retry } = useStorefrontRequest(locality
    ? `/api/storefront/shops?lat=${locality.lat}&lng=${locality.lng}&pincode=${encodeURIComponent(locality.pincode || "")}`
    : null);

  if (!locality) {
    return (
      <div className="px-4 py-10">
        <LocationGate message="Set your location to see pet shops near you." />
      </div>
    );
  }

  const shops: any[] = data?.shops || [];

  return (
    <div className="pb-6">
      <h1 className="px-4 pt-4 text-xl font-extrabold tracking-tight">Pet shops near you</h1>
      <p className="mt-0.5 px-4 text-xs" style={{ color: "var(--pb-on-surface-muted)" }}>
        Live delivery terms for {locality.name}
      </p>

      {loading && (
        <div className="mt-3 space-y-3.5 px-4">
          {Array.from({ length: 3 }).map((_, i) => <RowSkeleton key={i} lines={3} />)}
        </div>
      )}
      {failed && <RetryCard onRetry={retry} />}
      {!loading && !failed && shops.length === 0 && (
        <div className="pb-card mx-4 mt-4 p-8 text-center">
          <Store className="mx-auto h-8 w-8 opacity-40" />
          <p className="mt-2 text-sm font-bold">No shops onboarded yet</p>
        </div>
      )}

      <div className="mt-3 space-y-3.5 px-4">
        {shops.map((s: any) => (
          <div key={s.id} className="pb-card relative overflow-hidden">
            <button
              type="button"
              onClick={() => {
                if (!user) { setAuthModalOpen(true); return; }
                void setPreferredShop(user.preferred_shop_id === s.id ? null : s.id);
              }}
              className="absolute right-3 top-3 z-10 inline-flex items-center gap-1 rounded-full px-2.5 py-1 text-[10px] font-bold shadow"
              style={
                user?.preferred_shop_id === s.id
                  ? { backgroundColor: "var(--pb-primary)", color: "#fff" }
                  : { backgroundColor: "rgba(255,255,255,0.95)", color: "var(--pb-primary)" }
              }
            >
              <HeartHandshake className="h-3 w-3" />
              {user?.preferred_shop_id === s.id ? "Your shop" : "Set as my shop"}
            </button>
          <Link href={`/m/products?shop_id=${s.id}&shop=${encodeURIComponent(s.name)}`} className="block">
            <div className="relative h-28 w-full overflow-hidden">
              <img src={s.image_url || "/images/shop-interior.jpg"} alt={s.name} loading="lazy" className="h-full w-full object-cover" />
              {(s.rating ?? 0) > 0 && (
                <span className="absolute right-2.5 top-2.5 inline-flex items-center gap-1 rounded-full bg-white/95 px-2 py-0.5 text-[11px] font-bold shadow">
                  <Star className="h-3 w-3 fill-amber-400 text-amber-400" />{s.rating}
                </span>
              )}
            </div>
            <div className="p-3.5">
              <div className="flex items-center justify-between gap-2">
                <div className="min-w-0">
                  <div className="truncate text-sm font-extrabold">{s.name}</div>
                  <div className="mt-0.5 flex flex-wrap items-center gap-x-2.5 gap-y-0.5 text-[11px]" style={{ color: "var(--pb-on-surface-muted)" }}>
                    <span className="inline-flex items-center gap-0.5"><MapPin className="h-3 w-3" />{s.locality} · {s.distance_km} km</span>
                    {s.delivery?.estimated_time && <span className="inline-flex items-center gap-0.5"><Clock className="h-3 w-3" />{s.delivery.estimated_time}</span>}
                  </div>
                </div>
                <ArrowRight className="h-4 w-4 shrink-0 opacity-40" />
              </div>
              <div className="mt-2 flex flex-wrap items-center gap-2 text-[11px] font-bold">
                {s.delivery?.can_deliver ? (
                  <span className="inline-flex items-center gap-1 rounded-full px-2 py-0.5" style={{ backgroundColor: "var(--pb-primary-soft)", color: "var(--pb-primary-soft-text)" }}>
                    <Truck className="h-3 w-3" />
                    {s.delivery.delivery_charge_inr === 0 ? "Free delivery" : `${formatINR(s.delivery.delivery_charge_inr)} delivery`}
                  </span>
                ) : (
                  <span className="rounded-full bg-neutral-100 px-2 py-0.5 text-neutral-500">Doesn't deliver to you</span>
                )}
                {s.product_count > 0 && <span style={{ color: "var(--pb-on-surface-muted)" }}>{s.product_count} products</span>}
                {s.pet_count > 0 && <span style={{ color: "var(--pb-on-surface-muted)" }}>{s.pet_count} pets</span>}
              </div>
            </div>
          </Link>
          </div>
        ))}
      </div>
    </div>
  );
}
