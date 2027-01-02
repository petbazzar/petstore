"use client";

import { ActionButton } from "@/components/ActionControls";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import {
  MapPin,
  Store,
  Truck,
  CheckCircle2,
  XCircle,
  ShoppingBag,
  Star,
  ChevronRight,
  Banknote,
  Check,
  Plus,
  Minus,
  X,
  Package,
  HeartHandshake,
} from "lucide-react";
import { StorefrontHeader } from "@/components/StorefrontHeader";
import { StorefrontFooter } from "@/components/StorefrontFooter";
import { LocationGate } from "@/components/LocationModal";
import { StorefrontLoadError } from "@/components/StorefrontLoadError";
import { ApiError, formatINR } from "@/lib/api";
import { useStorefrontRequest } from "@/lib/useStorefrontRequest";
import { useApp } from "@/context/AppContext";

export default function ProductDetailPage() {
  const params = useParams();
  const slug = params.slug as string;
  const { locality, cart, addToCart, updateCartQty, shopSite, user, setPreferredShop, setAuthModalOpen } = useApp();

  const [selectedVariantIdx, setSelectedVariantIdx] = useState(0);
  const [selectedListingId, setSelectedListingId] = useState<number | null>(null);
  const [switcherOpen, setSwitcherOpen] = useState(false);
  const [pinnedImage, setPinnedImage] = useState<string | null>(null);
  const [zoomed, setZoomed] = useState(false);
  const { data, loading, failed, error, retry } = useStorefrontRequest(locality
    ? `/api/storefront/products/${slug}?lat=${locality.lat}&lng=${locality.lng}&pincode=${encodeURIComponent(locality.pincode || "")}${shopSite ? `&shop_id=${shopSite.shop_id}` : ""}`
    : null);
  // ?v=<variant_id> from a variant-level listing card preselects that variant.
  useEffect(() => {
    const v = Number(new URLSearchParams(window.location.search).get("v"));
    const idx = (data?.variants || []).findIndex((x: any) => x.id === v);
    setSelectedVariantIdx(idx >= 0 ? idx : 0);
    setSelectedListingId(null);
    setSwitcherOpen(false);
    setPinnedImage(null);
  }, [data]);
  useEffect(() => {
    if (!zoomed) return;
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") setZoomed(false); };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [zoomed]);

  const product = data?.product;
  const variants = data?.variants || [];
  const activeVariant = variants[selectedVariantIdx];
  const offers = activeVariant?.offers || [];
  const activeOffer = offers.find((o: any) => o.listing_id === selectedListingId) || offers[0];
  const heroImage = pinnedImage || activeVariant?.image_url || product?.image_url;
  const gallery: string[] = product
    ? Array.from(new Set(
        [product.image_url, ...(data?.images || []).map((i: any) => i.image_url || i.url),
         ...variants.map((v: any) => v.image_url)].filter(Boolean) as string[]
      ))
    : [];

  if (!locality) {
    return (
      <div className="min-h-screen flex flex-col">
        <StorefrontHeader />
        <main className="flex-1 px-4 py-12">
          <LocationGate message="Set your delivery location to see distance-based delivery options for this product." />
        </main>
        <StorefrontFooter />
      </div>
    );
  }

  return (
    <div className="min-h-screen flex flex-col">
      <StorefrontHeader />

      <main className="mx-auto w-full max-w-7xl flex-1 px-4 py-8 sm:px-6">
        {loading ? (
          <div role="status" className="h-96 animate-pulse rounded-3xl bg-neutral-200/70">
            <span className="sr-only">Loading product</span>
          </div>
        ) : failed && !(error instanceof ApiError && error.status === 404) ? (
          <StorefrontLoadError title="We couldn't load this product" onRetry={retry} />
        ) : !product ? (
          <div className="pb-card p-12 text-center">
            <h1 className="text-xl font-bold">Product not found</h1>
            <Link href="/products" className="pb-btn-primary mt-4 inline-block rounded-xl px-5 py-2 text-sm font-bold">
              Back to Catalog
            </Link>
          </div>
        ) : (
          <>
            {/* Breadcrumb */}
            <nav className="mb-6 flex flex-wrap items-center gap-1.5 text-xs font-medium" style={{ color: "var(--pb-on-surface-muted)" }}>
              <Link href="/" className="hover:underline">Home</Link>
              <ChevronRight className="h-3.5 w-3.5" />
              <Link href={`/products?pet=${product.pet_type_slug}`} className="hover:underline">{product.pet_type_name}</Link>
              <ChevronRight className="h-3.5 w-3.5" />
              <Link href={`/products?category=${product.category_slug}`} className="hover:underline">{product.category_name}</Link>
              <ChevronRight className="h-3.5 w-3.5" />
              <span className="font-semibold text-[var(--pb-on-surface)]">{product.name}</span>
            </nav>

            <div className="grid grid-cols-1 gap-8 lg:grid-cols-12">
              {/* Left: Product Visual & Specs */}
              <div className="lg:col-span-5 space-y-6">
                <div className="pb-card overflow-hidden p-4">
                  <button
                    type="button"
                    onClick={() => heroImage && setZoomed(true)}
                    aria-label="Zoom product image"
                    className="aspect-square w-full cursor-zoom-in overflow-hidden rounded-2xl bg-white"
                  >
                    {heroImage ? (
                      <img
                        src={heroImage}
                        alt={product.name}
                        className="h-full w-full object-contain"
                      />
                    ) : (
                      <span className="flex h-full w-full items-center justify-center text-neutral-300">
                        <Package className="h-16 w-16" />
                      </span>
                    )}
                  </button>
                  {gallery.length > 1 && (
                    <div className="mt-3 flex gap-2 overflow-x-auto">
                      {gallery.map((url) => (
                        <button
                          key={url}
                          type="button"
                          onClick={() => setPinnedImage(url)}
                          aria-label="View image"
                          className={`h-14 w-14 shrink-0 overflow-hidden rounded-lg border-2 transition ${heroImage === url ? "" : "opacity-60 hover:opacity-100"}`}
                          style={{ borderColor: heroImage === url ? "var(--pb-primary)" : "var(--pb-border)" }}
                        >
                          <img src={url} alt="" className="h-full w-full object-cover" />
                        </button>
                      ))}
                    </div>
                  )}
                </div>

                {zoomed && (
                  <div
                    className="fixed inset-0 z-50 flex flex-col bg-black/85 p-4 sm:p-8"
                    role="dialog"
                    aria-modal="true"
                    aria-label="Product images"
                    onClick={() => setZoomed(false)}
                  >
                    <button
                      type="button"
                      aria-label="Close"
                      onClick={() => setZoomed(false)}
                      className="absolute right-4 top-4 z-10 flex h-10 w-10 items-center justify-center rounded-full bg-white/10 text-white hover:bg-white/25"
                    >
                      <X className="h-5 w-5" />
                    </button>
                    <div
                      className="flex flex-1 items-center justify-center overflow-hidden"
                      onClick={(e) => e.stopPropagation()}
                    >
                      <img src={heroImage} alt={product.name} className="max-h-full max-w-full object-contain" />
                    </div>
                    {gallery.length > 1 && (
                      <div
                        className="mt-4 flex justify-center gap-2 overflow-x-auto"
                        onClick={(e) => e.stopPropagation()}
                      >
                        {gallery.map((url) => (
                          <button
                            key={url}
                            type="button"
                            onClick={() => setPinnedImage(url)}
                            aria-label="View image"
                            className={`h-16 w-16 shrink-0 overflow-hidden rounded-lg border-2 bg-white transition ${heroImage === url ? "" : "opacity-60 hover:opacity-100"}`}
                            style={{ borderColor: heroImage === url ? "var(--pb-primary)" : "transparent" }}
                          >
                            <img src={url} alt="" className="h-full w-full object-cover" />
                          </button>
                        ))}
                      </div>
                    )}
                  </div>
                )}

              </div>

              {/* Right: Variant Switcher & Multi-Shop Offers */}
              <div className="lg:col-span-7 space-y-6">
                <div className="pb-card p-6">
                  <div className="flex flex-wrap items-center gap-2">
                    <span
                      className="rounded-full px-3 py-1 text-xs font-bold"
                      style={{ backgroundColor: "var(--pb-primary-soft)", color: "var(--pb-primary-soft-text)" }}
                    >
                      {product.brand_name}
                    </span>
                    {(product.tags || []).map((t: string) => (
                      <span
                        key={t}
                        className="rounded-full px-3 py-1 text-xs font-semibold"
                        style={{ backgroundColor: "var(--pb-secondary-soft)", color: "var(--pb-secondary-soft-text)" }}
                      >
                        {t}
                      </span>
                    ))}
                  </div>

                  <h1 className="mt-3 text-2xl font-extrabold tracking-tight sm:text-3xl">
                    {activeVariant?.display_name || product.name}
                  </h1>

                  {/* Variant Selector */}
                  {variants.length > 0 && <div className="mt-5">
                    <div className="mb-2 text-xs font-bold uppercase tracking-wider" style={{ color: "var(--pb-on-surface-muted)" }}>
                      Select Pack Size / Variant
                    </div>
                    <div className="flex flex-wrap gap-2.5">
                      {variants.map((v: any, idx: number) => (
                        <ActionButton
                          key={v.id}
                          onClick={() => { setSelectedVariantIdx(idx); setSelectedListingId(null); setSwitcherOpen(false); setPinnedImage(null); }}
                          className={`rounded-xl border px-4 py-2.5 text-left transition ${
                            idx === selectedVariantIdx
                              ? "border-2 font-bold shadow-sm"
                              : "bg-white hover:border-[var(--pb-primary)]"
                          }`}
                          style={
                            idx === selectedVariantIdx
                              ? {
                                  borderColor: "var(--pb-primary)",
                                  backgroundColor: "var(--pb-primary-soft)",
                                  color: "var(--pb-primary-soft-text)",
                                }
                              : { borderColor: "var(--pb-border)" }
                          }
                        >
                          <div className="flex items-center gap-2.5">
                            {v.image_url && (
                              <img src={v.image_url} alt={v.label} className="h-9 w-9 rounded-lg object-cover" />
                            )}
                            <div>
                              <div className="text-sm font-bold">{v.label}</div>
                              <div className="text-[11px] opacity-80">SKU {v.sku}</div>
                            </div>
                          </div>
                        </ActionButton>
                      ))}
                    </div>
                  </div>}
                </div>

                {/* Fulfillment — one shop at a time, never a price leaderboard */}
                {offers.length === 0 ? (
                  <div role="status" className="pb-card p-6">
                    {shopSite ? (
                      <>
                        <p className="font-extrabold">Not stocked by {shopSite.name} yet</p>
                        <p className="mt-1 text-sm" style={{ color: "var(--pb-on-surface-muted)" }}>
                          {shopSite.phone ? (
                            <>Call <a href={`tel:${shopSite.phone}`} className="font-bold underline">{shopSite.phone}</a> to ask them to add it, or check back soon.</>
                          ) : (
                            "Check back soon — this shop is still stocking its shelves."
                          )}
                        </p>
                      </>
                    ) : (
                      <>
                        <p className="font-extrabold">No shop offers available</p>
                        <p className="mt-1 text-sm" style={{ color: "var(--pb-on-surface-muted)" }}>
                          {variants.length > 1 ? "Try another pack size or check back later." : "Check back later or browse the catalog for other products."}
                        </p>
                      </>
                    )}
                  </div>
                ) : <div className="pb-card p-6">
                  <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
                    <div>
                      <h2 className="text-lg font-extrabold">
                        {shopSite ? `Sold by ${shopSite.name}` : "Fulfilled by a local shop"}
                      </h2>
                      <p className="mt-0.5 flex items-center gap-1.5 text-xs" style={{ color: "var(--pb-on-surface-muted)" }}>
                        <MapPin className="h-3.5 w-3.5" style={{ color: "var(--pb-secondary)" }} />
                        Distance &amp; delivery charges calculated for <strong>{locality.name}</strong> &middot; Cash on Delivery
                      </p>
                    </div>
                    <span className="inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-semibold" style={{ borderColor: "var(--pb-border)" }}>
                      <Banknote className="h-3.5 w-3.5" style={{ color: "var(--pb-primary)" }} />
                      COD Only
                    </span>
                  </div>

                  <div className="space-y-3.5">
                    {[activeOffer].map((offer: any) => {
                      const canDeliver = offer.delivery.can_deliver;
                      const inStock = offer.stock_qty > 0;

                      return (
                        <div
                          key={offer.listing_id}
                          className={`rounded-2xl border-2 p-4 transition ${
                            !canDeliver ? "bg-neutral-50 opacity-80" : "bg-white"
                          }`}
                          style={{ borderColor: "var(--pb-primary)" }}
                        >
                          <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
                            <div className="space-y-1.5">
                              <div className="flex flex-wrap items-center gap-2">
                                <span className="flex items-center gap-1.5 text-base font-bold">
                                  <Store className="h-4 w-4" style={{ color: "var(--pb-primary)" }} />
                                  {offer.shop_name}
                                </span>
                                <span className="inline-flex items-center gap-0.5 text-xs font-semibold text-amber-600">
                                  <Star className="h-3.5 w-3.5 fill-amber-400 text-amber-400" />
                                  {offer.rating}
                                </span>
                              </div>

                              <div className="flex flex-wrap items-center gap-2 text-xs" style={{ color: "var(--pb-on-surface-muted)" }}>
                                <span>{offer.locality}, Madurai &middot; <strong>{offer.distance_km} km</strong> from your location</span>
                                {!shopSite && (
                                  <button
                                    type="button"
                                    onClick={() => {
                                      if (!user) { setAuthModalOpen(true); return; }
                                      void setPreferredShop(user.preferred_shop_id === offer.shop_id ? null : offer.shop_id);
                                    }}
                                    className="inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[11px] font-bold transition"
                                    style={
                                      user?.preferred_shop_id === offer.shop_id
                                        ? { backgroundColor: "var(--pb-primary)", color: "#fff" }
                                        : { backgroundColor: "var(--pb-primary-soft)", color: "var(--pb-primary-soft-text)" }
                                    }
                                  >
                                    <HeartHandshake className="h-3 w-3" />
                                    {user?.preferred_shop_id === offer.shop_id ? "Your shop" : "Set as my shop"}
                                  </button>
                                )}
                              </div>

                              {/* Stock & Delivery Status Pills */}
                              <div className="flex flex-wrap items-center gap-2 pt-1">
                                {inStock ? (
                                  <span className="inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-semibold" style={{ backgroundColor: "var(--pb-success-soft)", color: "var(--pb-success)" }}>
                                    <CheckCircle2 className="h-3.5 w-3.5" /> Available to order — subject to shop confirmation
                                  </span>
                                ) : (
                                  <span className="inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-semibold" style={{ backgroundColor: "var(--pb-error-soft)", color: "var(--pb-error)" }}>
                                    <XCircle className="h-3.5 w-3.5" /> Unavailable to order
                                  </span>
                                )}

                                {canDeliver ? (
                                  <span className="inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-semibold" style={{ backgroundColor: "var(--pb-primary-soft)", color: "var(--pb-primary-soft-text)" }}>
                                    <Truck className="h-3.5 w-3.5" />
                                    {offer.delivery.delivery_charge_inr === 0
                                      ? "FREE Delivery"
                                      : `+ ${formatINR(offer.delivery.delivery_charge_inr)} delivery`}{" "}
                                    &middot; {offer.delivery.estimated_time}
                                  </span>
                                ) : (
                                  <span className="inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-semibold" style={{ backgroundColor: "var(--pb-error-soft)", color: "var(--pb-error)" }}>
                                    <XCircle className="h-3.5 w-3.5" /> Cannot deliver to {locality.name} (Max {offer.max_delivery_km} km)
                                  </span>
                                )}
                              </div>
                            </div>

                            <div className="flex items-center justify-between gap-4 sm:flex-col sm:items-end">
                              <div className="text-right">
                                <div className="text-2xl font-extrabold">{formatINR(offer.price_inr)}</div>
                                {Number(activeVariant.mrp_inr) > Number(offer.price_inr) && (
                                  <div className="text-xs line-through opacity-50">
                                    MRP {formatINR(activeVariant.mrp_inr)}
                                  </div>
                                )}
                              </div>

                              {(() => {
                                const cartItem = cart.find((c) => c.listing_id === offer.listing_id);
                                if (!canDeliver || !inStock) {
                                  return (
                                    <ActionButton
                                      disabled
                                      className="inline-flex cursor-not-allowed items-center gap-1.5 rounded-xl bg-neutral-200 px-4 py-2.5 text-xs font-bold text-neutral-500"
                                    >
                                      <ShoppingBag className="h-4 w-4" />
                                      {!canDeliver ? "Not Deliverable" : "Sold Out"}
                                    </ActionButton>
                                  );
                                }
                                if (cartItem) {
                                  return (
                                    <div className="flex flex-wrap items-center gap-2">
                                      <div
                                        className="inline-flex items-center gap-1 rounded-xl border-2 px-1.5 py-1"
                                        style={{
                                          borderColor: "var(--pb-primary)",
                                          backgroundColor: "var(--pb-primary-soft)",
                                        }}
                                      >
                                        <ActionButton
                                          type="button"
                                          aria-label="Decrease quantity"
                                          onClick={() => updateCartQty(offer.listing_id, cartItem.quantity - 1)}
                                          className="flex h-7 w-7 items-center justify-center rounded-lg bg-white text-xs font-bold shadow-xs hover:bg-neutral-50"
                                          style={{ color: "var(--pb-primary)" }}
                                        >
                                          <Minus className="h-3.5 w-3.5" />
                                        </ActionButton>
                                        <span
                                          className="min-w-[2.25rem] text-center text-xs font-extrabold"
                                          style={{ color: "var(--pb-primary)" }}
                                        >
                                          {cartItem.quantity}
                                        </span>
                                        <ActionButton
                                          type="button"
                                          aria-label="Increase quantity"
                                          disabled={cartItem.quantity >= offer.stock_qty}
                                          onClick={() => updateCartQty(offer.listing_id, cartItem.quantity + 1)}
                                          className="flex h-7 w-7 items-center justify-center rounded-lg bg-white text-xs font-bold shadow-xs hover:bg-neutral-50 disabled:opacity-40"
                                          style={{ color: "var(--pb-primary)" }}
                                        >
                                          <Plus className="h-3.5 w-3.5" />
                                        </ActionButton>
                                      </div>
                                      <Link
                                        href="/cart"
                                        className="inline-flex items-center gap-1 rounded-xl px-3 py-2 text-xs font-bold text-white shadow-sm"
                                        style={{ backgroundColor: "var(--pb-success)" }}
                                      >
                                        <Check className="h-3.5 w-3.5" /> In Cart · View
                                      </Link>
                                    </div>
                                  );
                                }
                                return (
                                  <ActionButton
                                    type="button"
                                    onClick={() =>
                                      addToCart({
                                        listing_id: offer.listing_id,
                                        variant_id: activeVariant.id,
                                        product_name: activeVariant?.display_name || product.name,
                                        product_slug: product.slug,
                                        variant_label: activeVariant.label,
                                        image_url: activeVariant.image_url || product.image_url,
                                        shop_id: offer.shop_id,
                                        shop_name: offer.shop_name,
                                        shop_locality: offer.locality,
                                        price_inr: Number(offer.price_inr),
                                        delivery_charge_inr: Number(offer.delivery.delivery_charge_inr || 0),
                                        free_delivery_above_inr: Number(offer.free_delivery_above_inr || 0),
                                        distance_km: offer.distance_km,
                                        estimated_time: offer.delivery.estimated_time,
                                        max_stock: offer.stock_qty,
                                      })
                                    }
                                    className="pb-btn-primary inline-flex items-center gap-1.5 rounded-xl px-4 py-2.5 text-xs font-bold shadow-sm transition"
                                  >
                                    <ShoppingBag className="h-4 w-4" />
                                    Add to Cart
                                  </ActionButton>
                                );
                              })()}
                            </div>
                          </div>
                        </div>
                      );
                    })}
                  </div>

                  {/* P1/P2: other shops exist but aren't price-ranked — the
                      switcher shows distance, ETA, stock and the landed total
                      (item + delivery), never a "best offer" race. */}
                  {!shopSite && offers.length > 1 && (
                    <div className="mt-4 border-t pt-4" style={{ borderColor: "var(--pb-border)" }}>
                      <button
                        type="button"
                        onClick={() => setSwitcherOpen((v) => !v)}
                        className="flex w-full items-center justify-between text-sm font-bold"
                        style={{ color: "var(--pb-primary)" }}
                      >
                        <span>Also sold by {offers.length - 1} other {offers.length - 1 === 1 ? "shop" : "shops"}</span>
                        <ChevronRight className={`h-4 w-4 transition-transform ${switcherOpen ? "rotate-90" : ""}`} />
                      </button>
                      {switcherOpen && (
                        <div className="mt-3 space-y-2.5">
                          {offers.filter((o: any) => o.listing_id !== activeOffer?.listing_id).map((o: any) => {
                            const canDeliver = o.delivery?.can_deliver;
                            const inStock = o.stock_qty > 0;
                            const landed = Number(o.price_inr) + Number(o.delivery?.delivery_charge_inr || 0);
                            return (
                              <button
                                key={o.listing_id}
                                type="button"
                                onClick={() => { setSelectedListingId(o.listing_id); setSwitcherOpen(false); }}
                                className="flex w-full items-center justify-between gap-3 rounded-2xl border p-3.5 text-left transition hover:border-[var(--pb-primary)]"
                                style={{ borderColor: "var(--pb-border)", opacity: canDeliver && inStock ? 1 : 0.6 }}
                              >
                                <div className="min-w-0">
                                  <div className="flex items-center gap-1.5 text-sm font-extrabold">
                                    <Store className="h-4 w-4 shrink-0" style={{ color: "var(--pb-primary)" }} />
                                    <span className="truncate">{o.shop_name}</span>
                                    {(o.rating ?? 0) > 0 && (
                                      <span className="inline-flex items-center gap-0.5 text-xs font-semibold text-amber-600">
                                        <Star className="h-3 w-3 fill-amber-400 text-amber-400" />{o.rating}
                                      </span>
                                    )}
                                  </div>
                                  <div className="mt-0.5 flex flex-wrap items-center gap-x-2.5 gap-y-0.5 text-[11px]" style={{ color: "var(--pb-on-surface-muted)" }}>
                                    <span className="inline-flex items-center gap-0.5"><MapPin className="h-3 w-3" />{o.locality} · {o.distance_km} km</span>
                                    {o.delivery?.estimated_time && <span className="inline-flex items-center gap-0.5"><Truck className="h-3 w-3" />{o.delivery.estimated_time}</span>}
                                    {!inStock && <span className="font-bold text-red-600">Out of stock</span>}
                                    {inStock && !canDeliver && <span className="font-bold text-red-600">Can't deliver to you</span>}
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
                </div>}
              </div>

              {/* Specs last: on mobile the buy box (above) must come before a
                  long spec table; on desktop this lands under the image. */}
              <div className="pb-card p-5 lg:col-span-5">
                <h2 className="text-base font-bold">Product Specifications</h2>
                <p className="mt-2 text-sm leading-relaxed" style={{ color: "var(--pb-on-surface-muted)" }}>
                  {product.description}
                </p>
                <div className="mt-4 grid grid-cols-2 gap-3 border-t pt-4 text-xs" style={{ borderColor: "var(--pb-border)" }}>
                  {Object.entries(product.specifications_json || {})
                    .filter(([k, v]: any) => !k.startsWith("_") && !/(P\.when\(|function\s*\(|var\s+\w+\s*=|<script)/.test(String(v)))
                    .map(([k, v]: any) => (
                      <div key={k} className="rounded-xl p-2.5" style={{ backgroundColor: "var(--pb-surface)" }}>
                        <div className="font-medium" style={{ color: "var(--pb-on-surface-muted)" }}>{k}</div>
                        <div className="mt-0.5 font-bold">{String(v)}</div>
                      </div>
                    ))}
                </div>
              </div>
            </div>
          </>
        )}
      </main>

      <StorefrontFooter />
    </div>
  );
}
