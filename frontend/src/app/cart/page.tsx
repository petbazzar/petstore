"use client";

import React, { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  Trash2,
  Plus,
  Minus,
  Store,
  Banknote,
  Truck,
  ShoppingBag,
  CheckCircle2,
  ArrowRight,
  LocateFixed,
  Loader2,
} from "lucide-react";
import { StorefrontHeader } from "@/components/StorefrontHeader";
import { StorefrontFooter } from "@/components/StorefrontFooter";
import { useApp } from "@/context/AppContext";
import { apiFetch, formatINR } from "@/lib/api";

export default function CartPage() {
  const {
    user,
    cart,
    updateCartQty,
    removeFromCart,
    clearCart,
    locality,
    detectCurrentLocation,
    locatingGps,
    setLocationModalOpen,
    setAuthModalOpen,
    showToast,
  } = useApp();
  const router = useRouter();

  const [address, setAddress] = useState("No. 14, 2nd Cross Street, Anna Nagar");
  const [phone, setPhone] = useState(user?.phone || "+91 98421 55100");
  const [notes, setNotes] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");
  const [confirmedOrders, setConfirmedOrders] = useState<any[] | null>(null);

  const groupedByShop = useMemo(() => {
    const map = new Map<
      number,
      {
        shop_id: number;
        shop_name: string;
        shop_locality: string;
        distance_km: number;
        estimated_time: string;
        free_delivery_above_inr: number;
        base_delivery_charge: number;
        items: typeof cart;
        subtotal: number;
        delivery_charge: number;
      }
    >();

    for (const item of cart) {
      if (!map.has(item.shop_id)) {
        map.set(item.shop_id, {
          shop_id: item.shop_id,
          shop_name: item.shop_name,
          shop_locality: item.shop_locality,
          distance_km: item.distance_km,
          estimated_time: item.estimated_time,
          free_delivery_above_inr: item.free_delivery_above_inr,
          base_delivery_charge: item.delivery_charge_inr,
          items: [],
          subtotal: 0,
          delivery_charge: item.delivery_charge_inr,
        });
      }
      const g = map.get(item.shop_id)!;
      g.items.push(item);
      g.subtotal += item.price_inr * item.quantity;
    }

    for (const g of map.values()) {
      g.delivery_charge =
        g.free_delivery_above_inr > 0 && g.subtotal >= g.free_delivery_above_inr
          ? 0
          : g.base_delivery_charge;
    }

    return Array.from(map.values());
  }, [cart]);

  const [serviceability, setServiceability] = useState<Record<number, any>>({});

  // Re-check each shop's deliverability against the selected location — the
  // backend revalidates again at order creation; this is display-only.
  useEffect(() => {
    if (!locality || groupedByShop.length === 0) {
      setServiceability({});
      return;
    }
    let cancelled = false;
    Promise.all(
      groupedByShop.map((g) =>
        apiFetch(
          `/api/storefront/serviceability?shop_id=${g.shop_id}&lat=${locality.lat}&lng=${locality.lng}&pincode=${encodeURIComponent(
            locality.pincode || ""
          )}&subtotal=${g.subtotal}`
        ).then((res) => [g.shop_id, res] as const).catch(() => null)
      )
    ).then((entries) => {
      if (cancelled) return;
      const map: Record<number, any> = {};
      for (const e of entries) if (e) map[e[0]] = e[1];
      setServiceability(map);
    });
    return () => {
      cancelled = true;
    };
  }, [locality, groupedByShop]);

  const blockedShop = groupedByShop.find(
    (g) => serviceability[g.shop_id] && (!serviceability[g.shop_id].deliverable || serviceability[g.shop_id].below_min_order)
  );

  const grandSubtotal = groupedByShop.reduce((s, g) => s + g.subtotal, 0);
  const grandDelivery = groupedByShop.reduce((s, g) => s + g.delivery_charge, 0);
  const grandTotal = grandSubtotal + grandDelivery;

  const handleCheckout = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!user) {
      setAuthModalOpen(true);
      return;
    }
    if (!locality) {
      setLocationModalOpen(true);
      return;
    }
    setError("");
    setSubmitting(true);
    try {
      const res = await apiFetch("/api/orders", {
        method: "POST",
        body: JSON.stringify({
          items: cart.map((c) => ({ listing_id: c.listing_id, quantity: c.quantity })),
          delivery_address: address,
          delivery_locality: locality.name,
          delivery_pincode: locality.pincode,
          customer_phone: phone,
          lat: locality.lat,
          lng: locality.lng,
          notes,
        }),
      });
      clearCart();
      setConfirmedOrders(res.orders);
      showToast("COD Order placed successfully!");
    } catch (err: any) {
      setError(err.message || "Could not place order");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen flex flex-col">
      <StorefrontHeader />

      <main className="mx-auto w-full max-w-7xl flex-1 px-4 py-8 sm:px-6">
        {confirmedOrders ? (
          <div className="pb-card mx-auto max-w-2xl p-8 text-center">
            <div
              className="mx-auto flex h-16 w-16 items-center justify-center rounded-full"
              style={{ backgroundColor: "var(--pb-success-soft)", color: "var(--pb-success)" }}
            >
              <CheckCircle2 className="h-9 w-9" />
            </div>
            <h1 className="mt-4 text-2xl font-extrabold">Order Placed — Awaiting Shop Confirmation</h1>
            <p className="mt-2 text-sm" style={{ color: "var(--pb-on-surface-muted)" }}>
              Your Cash on Delivery order has been sent to your Madurai local shop(s). Track live status updates once the shop accepts and packs your order.
            </p>

            <div className="mt-6 space-y-3 text-left">
              {confirmedOrders.map((o) => (
                <div key={o.id} className="rounded-xl border p-4" style={{ borderColor: "var(--pb-border)", backgroundColor: "var(--pb-surface)" }}>
                  <div className="flex items-center justify-between">
                    <span className="font-bold">{o.order_number}</span>
                    <span className="rounded-full px-2.5 py-0.5 text-xs font-bold" style={{ backgroundColor: "var(--pb-primary-soft)", color: "var(--pb-primary-soft-text)" }}>
                      COD &middot; {formatINR(o.total_inr)}
                    </span>
                  </div>
                  <div className="mt-1 text-xs" style={{ color: "var(--pb-on-surface-muted)" }}>
                    Shop: {o.shop_name} &middot; Distance: {o.distance_km} km &middot; Delivery Charge:{" "}
                    {Number(o.delivery_charge_inr) === 0 ? "FREE" : formatINR(o.delivery_charge_inr)}
                  </div>
                </div>
              ))}
            </div>

            <div className="mt-6 flex flex-wrap justify-center gap-3">
              <button
                onClick={() => router.push("/orders")}
                className="pb-btn-primary inline-flex items-center gap-2 rounded-xl px-6 py-3 text-sm font-bold"
              >
                Track My Orders <ArrowRight className="h-4 w-4" />
              </button>
              <Link href="/products" className="rounded-xl border bg-white px-6 py-3 text-sm font-bold" style={{ borderColor: "var(--pb-border)" }}>
                Continue Shopping
              </Link>
            </div>
          </div>
        ) : cart.length === 0 ? (
          <div className="pb-card mx-auto max-w-lg p-12 text-center">
            <ShoppingBag className="mx-auto h-12 w-12 opacity-30" />
            <h1 className="mt-4 text-xl font-extrabold">Your cart is empty</h1>
            <p className="mt-2 text-sm" style={{ color: "var(--pb-on-surface-muted)" }}>
              Explore genuine pet food, treats, litter, and gear from verified Madurai shops.
            </p>
            <Link href="/products" className="pb-btn-primary mt-6 inline-flex items-center gap-2 rounded-xl px-6 py-3 text-sm font-bold">
              Browse Products <ArrowRight className="h-4 w-4" />
            </Link>
          </div>
        ) : (
          <>
            <h1 className="mb-6 text-2xl font-extrabold tracking-tight sm:text-3xl">
              Shopping Cart &amp; COD Checkout
            </h1>

            <div className="grid grid-cols-1 gap-8 lg:grid-cols-12">
              {/* Cart Items Grouped by Shop */}
              <div className="lg:col-span-7 space-y-5">
                {groupedByShop.map((group) => (
                  <div key={group.shop_id} className="pb-card overflow-hidden">
                    <div
                      className="flex flex-wrap items-center justify-between gap-2 border-b px-5 py-3.5"
                      style={{ borderColor: "var(--pb-border)", backgroundColor: "var(--pb-surface)" }}
                    >
                      <div className="flex items-center gap-2 font-bold">
                        <Store className="h-4 w-4" style={{ color: "var(--pb-primary)" }} />
                        {group.shop_name}
                        <span className="text-xs font-normal" style={{ color: "var(--pb-on-surface-muted)" }}>
                          ({group.shop_locality} &middot; {group.distance_km} km)
                        </span>
                      </div>
                      <span className="inline-flex items-center gap-1 text-xs font-semibold" style={{ color: "var(--pb-primary)" }}>
                        <Truck className="h-3.5 w-3.5" />
                        {group.delivery_charge === 0
                          ? "FREE Delivery"
                          : `${formatINR(group.delivery_charge)} Delivery`}{" "}
                        &middot; {group.estimated_time}
                      </span>
                      {serviceability[group.shop_id] && !serviceability[group.shop_id].deliverable && (
                        <div
                          className="mt-2 w-full rounded-lg px-3 py-1.5 text-xs font-semibold"
                          style={{ backgroundColor: "var(--pb-error-soft)", color: "var(--pb-error)" }}
                        >
                          Cannot deliver to this location: {serviceability[group.shop_id].reason}
                        </div>
                      )}
                      {serviceability[group.shop_id]?.below_min_order && (
                        <div
                          className="mt-2 w-full rounded-lg px-3 py-1.5 text-xs font-semibold"
                          style={{ backgroundColor: "var(--pb-error-soft)", color: "var(--pb-error)" }}
                        >
                          {serviceability[group.shop_id].reason}
                        </div>
                      )}
                    </div>

                    <div className="divide-y" style={{ borderColor: "var(--pb-border)" }}>
                      {group.items.map((item) => (
                        <div key={item.listing_id} className="flex items-center gap-4 p-5">
                          <img
                            src={item.image_url}
                            alt={item.product_name}
                            className="h-20 w-20 shrink-0 rounded-xl object-cover border"
                            style={{ borderColor: "var(--pb-border)" }}
                          />
                          <div className="min-w-0 flex-1">
                            <Link href={`/products/${item.product_slug}`} className="text-sm font-bold hover:underline">
                              {item.product_name}
                            </Link>
                            <div className="mt-0.5 text-xs" style={{ color: "var(--pb-on-surface-muted)" }}>
                              Variant: {item.variant_label}
                            </div>
                            <div className="mt-2 flex items-center gap-3">
                              <div className="inline-flex items-center rounded-lg border" style={{ borderColor: "var(--pb-border)" }}>
                                <button
                                  onClick={() => updateCartQty(item.listing_id, item.quantity - 1)}
                                  className="px-2.5 py-1 hover:bg-neutral-50"
                                >
                                  <Minus className="h-3.5 w-3.5" />
                                </button>
                                <span className="px-3 text-xs font-bold">{item.quantity}</span>
                                <button
                                  onClick={() => updateCartQty(item.listing_id, item.quantity + 1)}
                                  className="px-2.5 py-1 hover:bg-neutral-50"
                                >
                                  <Plus className="h-3.5 w-3.5" />
                                </button>
                              </div>
                              <button
                                onClick={() => removeFromCart(item.listing_id)}
                                className="inline-flex items-center gap-1 text-xs font-medium text-red-600 hover:underline"
                              >
                                <Trash2 className="h-3.5 w-3.5" /> Remove
                              </button>
                            </div>
                          </div>
                          <div className="text-right">
                            <div className="text-base font-extrabold">
                              {formatINR(item.price_inr * item.quantity)}
                            </div>
                            <div className="text-[11px]" style={{ color: "var(--pb-on-surface-muted)" }}>
                              {formatINR(item.price_inr)} each
                            </div>
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>
                ))}
              </div>

              {/* COD Checkout Summary */}
              <div className="lg:col-span-5">
                <form onSubmit={handleCheckout} className="pb-card sticky top-28 space-y-5 p-6">
                  <h2 className="text-lg font-extrabold">Delivery &amp; Payment</h2>

                  <div className="space-y-3">
                    <div>
                      <div className="mb-1 flex items-center justify-between">
                        <label className="text-xs font-bold">Delivery Location (Exact Distance)</label>
                        <button
                          type="button"
                          disabled={locatingGps}
                          onClick={detectCurrentLocation}
                          className="inline-flex items-center gap-1 text-xs font-bold hover:underline"
                          style={{ color: "var(--pb-primary)" }}
                        >
                          {locatingGps ? (
                            <>
                              <Loader2 className="h-3.5 w-3.5 animate-spin" /> Locating...
                            </>
                          ) : (
                            <>
                              <LocateFixed className="h-3.5 w-3.5" /> Use Current GPS
                            </>
                          )}
                        </button>
                      </div>
                      <div
                        className="rounded-xl border px-3.5 py-2.5 text-sm font-semibold"
                        style={{ borderColor: "var(--pb-border)", backgroundColor: "var(--pb-surface)" }}
                      >
                        {locality ? (
                          <>
                            <div>{locality.name}</div>
                            <div className="mt-0.5 text-[11px] font-medium opacity-70">
                              {locality.isGps ? "Exact GPS coordinates: " : "Coordinates: "}
                              {locality.lat.toFixed(4)}, {locality.lng.toFixed(4)}
                            </div>
                          </>
                        ) : (
                          <button
                            type="button"
                            onClick={() => setLocationModalOpen(true)}
                            className="w-full text-left font-bold hover:underline"
                            style={{ color: "var(--pb-primary)" }}
                          >
                            Set your delivery location to continue
                          </button>
                        )}
                      </div>
                    </div>

                    <div>
                      <label className="mb-1 block text-xs font-bold">Full Delivery Address</label>
                      <textarea
                        required
                        rows={2}
                        value={address}
                        onChange={(e) => setAddress(e.target.value)}
                        className="w-full rounded-xl border bg-white px-3.5 py-2 text-sm outline-none focus:border-[var(--pb-primary)]"
                        style={{ borderColor: "var(--pb-border)" }}
                      />
                    </div>

                    <div>
                      <label className="mb-1 block text-xs font-bold">Contact Phone</label>
                      <input
                        type="text"
                        required
                        value={phone}
                        onChange={(e) => setPhone(e.target.value)}
                        className="w-full rounded-xl border bg-white px-3.5 py-2 text-sm outline-none focus:border-[var(--pb-primary)]"
                        style={{ borderColor: "var(--pb-border)" }}
                      />
                    </div>

                    <div>
                      <label className="mb-1 block text-xs font-bold">Delivery Note (optional)</label>
                      <input
                        type="text"
                        value={notes}
                        onChange={(e) => setNotes(e.target.value)}
                        placeholder="Landmark or gate instructions..."
                        className="w-full rounded-xl border bg-white px-3.5 py-2 text-sm outline-none focus:border-[var(--pb-primary)]"
                        style={{ borderColor: "var(--pb-border)" }}
                      />
                    </div>
                  </div>

                  {/* COD Payment Badge */}
                  <div
                    className="flex items-center gap-3 rounded-xl border p-3.5"
                    style={{ borderColor: "var(--pb-primary)", backgroundColor: "var(--pb-primary-soft)" }}
                  >
                    <Banknote className="h-5 w-5 shrink-0" style={{ color: "var(--pb-primary)" }} />
                    <div className="text-xs">
                      <div className="font-bold" style={{ color: "var(--pb-primary-soft-text)" }}>
                        Payment Method: Cash on Delivery (COD)
                      </div>
                      <div style={{ color: "var(--pb-primary-soft-text)" }}>
                        Pay cash directly to the delivery partner when your sealed order arrives.
                      </div>
                    </div>
                  </div>

                  {/* Totals */}
                  <div className="space-y-2 border-t pt-4 text-sm" style={{ borderColor: "var(--pb-border)" }}>
                    <div className="flex justify-between">
                      <span style={{ color: "var(--pb-on-surface-muted)" }}>Items Subtotal</span>
                      <span className="font-semibold">{formatINR(grandSubtotal)}</span>
                    </div>
                    <div className="flex justify-between">
                      <span style={{ color: "var(--pb-on-surface-muted)" }}>
                        Distance-Based Delivery ({groupedByShop.length} {groupedByShop.length === 1 ? "shop" : "shops"})
                      </span>
                      <span className="font-semibold">
                        {grandDelivery === 0 ? "FREE" : formatINR(grandDelivery)}
                      </span>
                    </div>
                    <div className="flex justify-between border-t pt-2.5 text-lg font-extrabold" style={{ borderColor: "var(--pb-border)" }}>
                      <span>Total Payable (COD)</span>
                      <span>{formatINR(grandTotal)}</span>
                    </div>
                  </div>

                  {error && (
                    <div className="rounded-xl p-3 text-xs font-semibold" style={{ backgroundColor: "var(--pb-error-soft)", color: "var(--pb-error)" }}>
                      {error}
                    </div>
                  )}

                  {blockedShop && (
                    <div
                      className="rounded-xl p-3 text-xs font-semibold"
                      style={{ backgroundColor: "var(--pb-error-soft)", color: "var(--pb-error)" }}
                    >
                      {blockedShop.shop_name}: {serviceability[blockedShop.shop_id].reason}
                      {!serviceability[blockedShop.shop_id].deliverable &&
                        " — change your delivery location or remove these items."}
                    </div>
                  )}

                  <button
                    type="submit"
                    disabled={submitting || Boolean(blockedShop)}
                    className="pb-btn-primary w-full rounded-xl py-3.5 text-sm font-bold shadow-md disabled:opacity-60"
                  >
                    {!user
                      ? "Sign In to Place COD Order"
                      : submitting
                      ? "Placing COD Order..."
                      : `Place COD Order (${formatINR(grandTotal)})`}
                  </button>
                </form>
              </div>
            </div>
          </>
        )}
      </main>

      <StorefrontFooter />
    </div>
  );
}
