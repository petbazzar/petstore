"use client";

import React, { Suspense, useEffect, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import {
  ArrowLeft,
  BadgeCheck,
  Check,
  HeartHandshake,
  MapPin,
  Minus,
  Package,
  Plus,
  ShoppingBag,
  Store,
  Truck,
  X,
} from "lucide-react";
import { LocationGate } from "@/components/LocationModal";
import { ActionButton } from "@/components/ActionControls";
import { EmptyState, RetryCard, Spinner } from "@/components/mobile/ui";
import { useProductDetail } from "@/features/storefront/hooks";
import type { ProductOffer } from "@/features/storefront/api";
import { formatINR } from "@/lib/api";
import { useApp } from "@/context/AppContext";

function ProductInner() {
  const { locality, cart, addToCart, updateCartQty, shopSite, user, setPreferredShop, setAuthModalOpen } = useApp();
  const params = useSearchParams();
  const router = useRouter();
  const slug = params.get("slug") || "";

  const { data, loading, failed } = useProductDetail(slug, locality);
  // ?v=<variant_id> from a variant-level listing card preselects that variant.
  const [selectedVariantId, setSelectedVariantId] = useState<number | null>(() => Number(params.get("v")) || null);
  const [selectedListingId, setSelectedListingId] = useState<number | null>(null);
  const [switcherOpen, setSwitcherOpen] = useState(false);
  const [pinnedImage, setPinnedImage] = useState<string | null>(null);
  const [zoomed, setZoomed] = useState(false);
  useEffect(() => { setSelectedVariantId(null); setSelectedListingId(null); setSwitcherOpen(false); setPinnedImage(null); }, [data]);

  if (!locality) {
    return (
      <div className="px-4 py-10">
        <LocationGate message="Set your delivery location to compare live prices across nearby shops." />
      </div>
    );
  }

  if (loading) return <Spinner label="Loading product…" />;

  const product = data?.product;
  if (failed || !product) {
    return (
      <EmptyState icon={<Package className="h-7 w-7" />} title="Product not found" body="This product may have been removed.">
        <ActionButton onClick={() => router.back()} className="pb-btn-primary rounded-xl px-6 py-3 text-sm font-bold">Go back</ActionButton>
      </EmptyState>
    );
  }

  const variants: any[] = data?.variants || [];
  const activeVariant = variants.find((v: any) => v.id === selectedVariantId) || variants[0];
  const offers: ProductOffer[] = activeVariant?.offers || [];
  const activeOffer = offers.find((o) => o.listing_id === selectedListingId) || offers[0];
  const inCart = activeOffer ? cart.find((c: any) => c.listing_id === activeOffer.listing_id) : undefined;
  const images = Array.from(new Set(
    [product.image_url, ...(data?.images || []).map((i: any) => i.image_url || i.url),
     ...variants.map((v: any) => v.image_url)].filter(Boolean) as string[]
  ));
  const heroImage = pinnedImage || activeVariant?.image_url || images[0];
  const activeMrp = Number(activeVariant?.mrp_inr || 0);
  const hasDiscount = activeOffer ? activeMrp > Number(activeOffer.price_inr) : false;

  const handleAdd = () => {
    if (!activeOffer || !activeVariant) return;
    addToCart({
      listing_id: activeOffer.listing_id,
      variant_id: activeVariant.id,
      shop_id: activeOffer.shop_id,
      shop_name: activeOffer.shop_name,
      shop_locality: activeOffer.locality,
      product_slug: product.slug,
      product_name: activeVariant?.display_name || product.name,
      variant_label: activeVariant.label || activeVariant.name || "Standard",
      price_inr: Number(activeOffer.price_inr),
      image_url: activeVariant?.image_url || product.image_url || "",
      delivery_charge_inr: Number(activeOffer.delivery?.delivery_charge_inr ?? 0),
      free_delivery_above_inr: Number(activeOffer.free_delivery_above_inr ?? 0),
      distance_km: Number(activeOffer.distance_km ?? 0),
      estimated_time: activeOffer.delivery?.estimated_time || "",
      max_stock: Number(activeOffer.stock_qty),
    });
  };

  return (
    <div className="pb-36">
      <button
        type="button"
        onClick={() => router.back()}
        aria-label="Back"
        className="fixed left-3 top-[calc(env(safe-area-inset-top)+0.75rem)] z-40 flex h-10 w-10 items-center justify-center rounded-full bg-white/90 shadow-md backdrop-blur"
      >
        <ArrowLeft className="h-5 w-5" />
      </button>

      <div className="relative aspect-square w-full overflow-hidden bg-white">
        {heroImage ? (
          <button
            type="button"
            onClick={() => setZoomed(true)}
            aria-label="Zoom product image"
            className="h-full w-full cursor-zoom-in"
          >
            <img src={heroImage} alt={product.name} className="h-full w-full object-contain" />
          </button>
        ) : (
          <div className="flex h-full w-full items-center justify-center text-neutral-300">
            <Package className="h-16 w-16" />
          </div>
        )}
        {hasDiscount && (
          <span className="absolute left-3 top-[calc(env(safe-area-inset-top)+0.75rem)] rounded-full bg-emerald-600 px-2.5 py-1 text-[11px] font-extrabold text-white">
            {Math.round((1 - Number(activeOffer!.price_inr) / activeMrp) * 100)}% OFF
          </span>
        )}
      </div>

      {images.length > 1 && (
        <div className="mt-3 flex gap-2 overflow-x-auto px-4">
          {images.map((url) => (
            <button
              key={url}
              type="button"
              onClick={() => setPinnedImage(url)}
              aria-label="View image"
              className={`h-14 w-14 shrink-0 overflow-hidden rounded-lg border-2 transition ${heroImage === url ? "" : "opacity-60"}`}
              style={{ borderColor: heroImage === url ? "var(--pb-primary)" : "var(--pb-border)" }}
            >
              <img src={url} alt="" className="h-full w-full object-cover" />
            </button>
          ))}
        </div>
      )}

      {zoomed && (
        <div
          className="fixed inset-0 z-[60] flex flex-col bg-black/90 p-4"
          role="dialog"
          aria-modal="true"
          aria-label="Product images"
          onClick={() => setZoomed(false)}
        >
          <button
            type="button"
            aria-label="Close"
            onClick={() => setZoomed(false)}
            className="absolute right-4 top-[calc(env(safe-area-inset-top)+1rem)] z-10 flex h-10 w-10 items-center justify-center rounded-full bg-white/10 text-white"
          >
            <X className="h-5 w-5" />
          </button>
          <div
            className="flex flex-1 items-center justify-center overflow-hidden"
            onClick={(e) => e.stopPropagation()}
          >
            <img src={heroImage} alt={product.name} className="max-h-full max-w-full object-contain" />
          </div>
          {images.length > 1 && (
            <div
              className="mt-3 flex justify-center gap-2 overflow-x-auto pb-2"
              onClick={(e) => e.stopPropagation()}
            >
              {images.map((url) => (
                <button
                  key={url}
                  type="button"
                  onClick={() => setPinnedImage(url)}
                  aria-label="View image"
                  className={`h-16 w-16 shrink-0 overflow-hidden rounded-lg border-2 bg-white transition ${heroImage === url ? "" : "opacity-60"}`}
                  style={{ borderColor: heroImage === url ? "var(--pb-primary)" : "transparent" }}
                >
                  <img src={url} alt="" className="h-full w-full object-cover" />
                </button>
              ))}
            </div>
          )}
        </div>
      )}

      <div className="px-4 pt-4">
        <div className="text-[11px] font-bold uppercase tracking-wide" style={{ color: "var(--pb-on-surface-muted)" }}>
          {product.brand_name || product.category_name || ""}
        </div>
        <h1 className="mt-1 text-lg font-extrabold leading-snug">{activeVariant?.display_name || product.name}</h1>
        {activeVariant && (
          <div className="mt-0.5 text-xs" style={{ color: "var(--pb-on-surface-muted)" }}>
            {activeVariant.label || activeVariant.name}
          </div>
        )}
      </div>

      {variants.length > 1 && (
        <div className="mt-4 px-4">
          <div className="mb-2 text-xs font-bold" style={{ color: "var(--pb-on-surface-muted)" }}>VARIANTS</div>
          <div className="flex flex-wrap gap-2">
            {variants.map((v: any) => {
              const active = (activeVariant?.id ?? variants[0]?.id) === v.id;
              return (
                <button
                  key={v.id}
                  type="button"
                  onClick={() => { setSelectedVariantId(v.id); setSelectedListingId(null); setPinnedImage(null); }}
                  className={`flex items-center gap-2 rounded-xl border px-3.5 py-2 text-xs font-bold transition ${active ? "border-transparent text-white" : ""}`}
                  style={active ? { backgroundColor: "var(--pb-primary)" } : { borderColor: "var(--pb-border)" }}
                >
                  {v.image_url && <img src={v.image_url} alt="" className="h-7 w-7 rounded-md object-cover" />}
                  {v.label || v.name}
                </button>
              );
            })}
          </div>
        </div>
      )}

      {shopSite && offers.length === 0 && (
        <div className="mt-5 px-4">
          <div className="pb-card p-4 text-center">
            <Store className="mx-auto h-6 w-6 opacity-40" />
            <p className="mt-2 text-sm font-bold">{shopSite.name} doesn't stock this product yet.</p>
            <p className="mt-1 text-xs" style={{ color: "var(--pb-on-surface-muted)" }}>Check back soon — the shop adds new items regularly.</p>
          </div>
        </div>
      )}

      {offers.length > 0 && activeOffer && (
        <div className="mt-5 px-4">
          <div className="mb-2 text-xs font-bold" style={{ color: "var(--pb-on-surface-muted)" }}>
            {shopSite ? `SOLD BY ${shopSite.name.toUpperCase()}` : "FULFILLED BY"}
          </div>
          <div className="space-y-2.5">
            <div
              className="flex w-full items-center justify-between gap-3 rounded-2xl border-2 p-3.5 text-left"
              style={{ borderColor: "var(--pb-primary)", backgroundColor: "var(--pb-primary-soft)" }}
            >
              <div className="min-w-0">
                <div className="flex items-center gap-1.5 text-sm font-extrabold">
                  <Store className="h-4 w-4 shrink-0" style={{ color: "var(--pb-primary)" }} />
                  <span className="truncate">{activeOffer.shop_name}</span>
                  {(activeOffer.rating ?? 0) > 4 && <BadgeCheck className="h-3.5 w-3.5 shrink-0 text-emerald-600" />}
                </div>
                <div className="mt-0.5 flex flex-wrap items-center gap-x-2 gap-y-0.5 text-[11px]" style={{ color: "var(--pb-on-surface-muted)" }}>
                  <span className="inline-flex items-center gap-0.5"><MapPin className="h-3 w-3" />{activeOffer.locality} · {activeOffer.distance_km} km</span>
                  {activeOffer.delivery?.estimated_time && <span className="inline-flex items-center gap-0.5"><Truck className="h-3 w-3" />{activeOffer.delivery.estimated_time}</span>}
                  {!shopSite && (
                    <button
                      type="button"
                      onClick={() => {
                        if (!user) { setAuthModalOpen(true); return; }
                        void setPreferredShop(user.preferred_shop_id === activeOffer.shop_id ? null : activeOffer.shop_id);
                      }}
                      className="inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[10px] font-extrabold"
                      style={
                        user?.preferred_shop_id === activeOffer.shop_id
                          ? { backgroundColor: "var(--pb-primary)", color: "#fff" }
                          : { backgroundColor: "var(--pb-primary-soft)", color: "var(--pb-primary-soft-text)" }
                      }
                    >
                      <HeartHandshake className="h-3 w-3" />
                      {user?.preferred_shop_id === activeOffer.shop_id ? "Your shop" : "Set as my shop"}
                    </button>
                  )}
                </div>
                <div className={`mt-1 text-[11px] font-bold ${Number(activeOffer.stock_qty) > 0 ? "text-emerald-700" : "text-red-600"}`}>
                  {Number(activeOffer.stock_qty) > 0 ? `In stock${activeOffer.stock_qty <= 5 ? ` · only ${activeOffer.stock_qty} left` : ""}` : "Out of stock"}
                </div>
              </div>
              <div className="shrink-0 text-right">
                <div className="text-base font-extrabold">{formatINR(activeOffer.price_inr)}</div>
                {activeMrp > Number(activeOffer.price_inr || 0) && (
                  <div className="text-[10px] line-through" style={{ color: "var(--pb-on-surface-muted)" }}>{formatINR(activeMrp)}</div>
                )}
                <Check className="ml-auto mt-1 h-4 w-4" style={{ color: "var(--pb-primary)" }} />
              </div>
            </div>
          </div>

          {/* P1/P2: other shops — landed total shown, no sticker-price race */}
          {!shopSite && offers.length > 1 && (
            <div className="mt-3">
              <button
                type="button"
                onClick={() => setSwitcherOpen((v) => !v)}
                className="flex w-full items-center justify-between rounded-xl px-1 py-2 text-xs font-extrabold"
                style={{ color: "var(--pb-primary)" }}
              >
                <span>Also at {offers.length - 1} other {offers.length - 1 === 1 ? "shop" : "shops"}</span>
                <span className="text-[10px] font-bold" style={{ color: "var(--pb-on-surface-muted)" }}>{switcherOpen ? "Hide" : "Show"}</span>
              </button>
              {switcherOpen && (
                <div className="space-y-2.5">
                  {offers.filter((o) => o.listing_id !== activeOffer.listing_id).map((o) => {
                    const landed = Number(o.price_inr) + Number(o.delivery?.delivery_charge_inr || 0);
                    return (
                      <button
                        key={o.listing_id}
                        type="button"
                        onClick={() => { setSelectedListingId(o.listing_id); setSwitcherOpen(false); }}
                        className="flex w-full items-center justify-between gap-3 rounded-2xl border-2 p-3.5 text-left transition"
                        style={{ borderColor: "var(--pb-border)", backgroundColor: "var(--pb-surface-card)", opacity: o.delivery?.can_deliver && o.stock_qty > 0 ? 1 : 0.6 }}
                      >
                        <div className="min-w-0">
                          <div className="flex items-center gap-1.5 text-sm font-extrabold">
                            <Store className="h-4 w-4 shrink-0" style={{ color: "var(--pb-primary)" }} />
                            <span className="truncate">{o.shop_name}</span>
                          </div>
                          <div className="mt-0.5 flex flex-wrap items-center gap-x-2 gap-y-0.5 text-[11px]" style={{ color: "var(--pb-on-surface-muted)" }}>
                            <span className="inline-flex items-center gap-0.5"><MapPin className="h-3 w-3" />{o.locality} · {o.distance_km} km</span>
                            {o.delivery?.estimated_time && <span className="inline-flex items-center gap-0.5"><Truck className="h-3 w-3" />{o.delivery.estimated_time}</span>}
                            {o.stock_qty <= 0 && <span className="font-bold text-red-600">Out of stock</span>}
                            {o.stock_qty > 0 && !o.delivery?.can_deliver && <span className="font-bold text-red-600">Can't deliver</span>}
                          </div>
                        </div>
                        <div className="shrink-0 text-right">
                          <div className="text-sm font-extrabold">{formatINR(landed)}</div>
                          <div className="text-[10px]" style={{ color: "var(--pb-on-surface-muted)" }}>item + delivery</div>
                        </div>
                      </button>
                    );
                  })}
                </div>
              )}
            </div>
          )}
        </div>
      )}

      {product.description && (
        <div className="mt-5 px-4">
          <div className="pb-card p-4">
            <div className="mb-1.5 text-xs font-bold" style={{ color: "var(--pb-on-surface-muted)" }}>ABOUT</div>
            <p className="whitespace-pre-line text-sm leading-relaxed">{product.description}</p>
          </div>
        </div>
      )}

      <div className="fixed inset-x-0 bottom-[calc(56px+env(safe-area-inset-bottom))] z-30 flex items-center gap-3 border-t px-4 py-3" style={{ borderColor: "var(--pb-border)", backgroundColor: "var(--pb-surface-card)" }}>
        <div className="min-w-0">
          <div className="text-lg font-extrabold">{activeOffer ? formatINR(activeOffer.price_inr) : "—"}</div>
          {hasDiscount && (
            <div className="text-[10px] line-through" style={{ color: "var(--pb-on-surface-muted)" }}>{formatINR(activeMrp)}</div>
          )}
        </div>
        {inCart ? (
          <div className="ml-auto flex items-center gap-2">
            <div className="flex items-center gap-1 rounded-xl border px-1 py-1" style={{ borderColor: "var(--pb-border)" }}>
              <ActionButton aria-label="Decrease" onClick={() => updateCartQty(inCart.listing_id, inCart.quantity - 1)} className="flex h-9 w-9 items-center justify-center rounded-lg"><Minus className="h-4 w-4" /></ActionButton>
              <span className="min-w-7 text-center text-sm font-extrabold">{inCart.quantity}</span>
              <ActionButton aria-label="Increase" disabled={inCart.quantity >= inCart.max_stock} onClick={() => updateCartQty(inCart.listing_id, inCart.quantity + 1)} className="flex h-9 w-9 items-center justify-center rounded-lg disabled:opacity-40"><Plus className="h-4 w-4" /></ActionButton>
            </div>
            <ActionButton onClick={() => router.push("/m/cart")} className="pb-btn-primary rounded-xl px-5 py-3 text-sm font-bold">View cart</ActionButton>
          </div>
        ) : (
          <ActionButton
            onClick={handleAdd}
            disabled={!activeOffer || Number(activeOffer.stock_qty) <= 0}
            className="pb-btn-primary ml-auto inline-flex items-center gap-2 rounded-xl px-6 py-3.5 text-sm font-extrabold shadow-lg disabled:opacity-50"
          >
            <ShoppingBag className="h-4 w-4" /> Add to cart
          </ActionButton>
        )}
      </div>
    </div>
  );
}

export default function MobileProduct() {
  return (
    <Suspense fallback={<Spinner label="Loading product…" />}>
      <ProductInner />
    </Suspense>
  );
}
