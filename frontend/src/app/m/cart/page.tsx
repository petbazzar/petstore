"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  ArrowRight,
  Banknote,
  CheckCircle2,
  MapPin,
  Minus,
  Pencil,
  Plus,
  Store,
  Trash2,
  Truck,
} from "lucide-react";
import { ActionButton, ActionForm } from "@/components/ActionControls";
import { EmptyState } from "@/components/mobile/ui";
import { HungryDog, DogDeliverOverlay } from "@/components/mobile/DogLoader";
import { useCheckout } from "@/features/cart/useCheckout";
import { CouponField } from "@/components/CouponField";
import { formatINR } from "@/lib/api";
import { useApp } from "@/context/AppContext";

export default function MobileCart() {
  const {
    user, cart, updateCartQty, removeFromCart, clearCart,
    locality, openLocationModal, setAuthModalOpen, showToast,
  } = useApp();
  const router = useRouter();

  const [address, setAddress] = useState("");
  const [phone, setPhone] = useState("");
  const [notes, setNotes] = useState("");

  const {
    groupedByShop, serviceability, svcChecking, blockedShop, unverifiedShop,
    groupDeliveryFee, groupEta, groupDiscount, grandSubtotal, grandDelivery, grandDiscount, grandTotal,
    coupons, applyCoupon, removeCoupon,
    submitting, error, confirmedOrders, submit,
  } = useCheckout(cart, locality);

  useEffect(() => {
    if (user?.phone && !phone) setPhone(user.phone);
  }, [user, phone]);

  const handleCheckout = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!user) {
      setAuthModalOpen(true);
      return;
    }
    if (!locality) {
      openLocationModal("search");
      return;
    }
    const ok = await submit({ address, phone, notes });
    if (ok) {
      clearCart();
      showToast("COD Order placed successfully!");
    }
  };

  if (confirmedOrders) {
    return (
      <div className="px-4 py-10">
        <div className="pb-card p-7 text-center">
          <div className="mx-auto flex h-16 w-16 items-center justify-center rounded-full" style={{ backgroundColor: "var(--pb-success-soft)", color: "var(--pb-success)" }}>
            <CheckCircle2 className="h-9 w-9" />
          </div>
          <h1 className="mt-4 text-xl font-extrabold">Order Placed!</h1>
          <p className="mt-2 text-sm" style={{ color: "var(--pb-on-surface-muted)" }}>
            The shop will confirm availability. Keep cash ready — pay on delivery.
          </p>
          <div className="mt-5 space-y-2.5 text-left">
            {confirmedOrders.map((o) => (
              <div key={o.id} className="rounded-xl border p-3.5 text-sm" style={{ borderColor: "var(--pb-border)", backgroundColor: "var(--pb-surface)" }}>
                <div className="flex justify-between font-bold">
                  <span>#{o.order_number}</span>
                  <span>{formatINR(o.total_inr)}</span>
                </div>
                <div className="mt-0.5 text-xs" style={{ color: "var(--pb-on-surface-muted)" }}>{o.shop_name} · COD</div>
              </div>
            ))}
          </div>
          <ActionButton onClick={() => router.push("/m/orders")} className="pb-btn-primary mt-6 inline-flex w-full items-center justify-center gap-2 rounded-xl py-3 text-sm font-bold">
            Track My Orders <ArrowRight className="h-4 w-4" />
          </ActionButton>
          <Link href="/m/products" className="mt-2.5 inline-block text-sm font-bold" style={{ color: "var(--pb-primary)" }}>
            Continue shopping
          </Link>
        </div>
      </div>
    );
  }

  if (cart.length === 0) {
    return (
      <EmptyState
        icon={<HungryDog size={140} />}
        iconClassName=""
        title="Your cart is empty"
        body="Explore genuine pet food, treats, litter, and gear from verified Madurai shops."
      >
        <Link href="/m/products" className="pb-btn-primary inline-flex items-center gap-2 rounded-xl px-6 py-3 text-sm font-bold">
          Browse Products <ArrowRight className="h-4 w-4" />
        </Link>
      </EmptyState>
    );
  }

  return (
    <div className="pb-40">
      <h1 className="px-4 pt-4 text-xl font-extrabold tracking-tight">Cart & Checkout</h1>
      <div className="mt-1 flex items-center gap-1.5 px-4 text-xs font-semibold" style={{ color: "var(--pb-on-surface-muted)" }}>
        <Banknote className="h-3.5 w-3.5 text-emerald-600" /> Cash on Delivery only
      </div>

      <div className="mt-4 space-y-4 px-4">
        {groupedByShop.map((group) => {
          const svc = serviceability[group.shop_id];
          const blocked = svc && (!svc.deliverable || svc.below_min_order);
          return (
            <div key={group.shop_id} className="pb-card overflow-hidden">
              <div className="flex items-center justify-between gap-2 border-b px-4 py-3" style={{ borderColor: "var(--pb-border)", backgroundColor: "var(--pb-surface)" }}>
                <div className="flex min-w-0 items-center gap-1.5 text-sm font-extrabold">
                  <Store className="h-4 w-4 shrink-0" style={{ color: "var(--pb-primary)" }} />
                  <span className="truncate">{group.shop_name}</span>
                </div>
                <span className="shrink-0 text-[11px] font-semibold" style={{ color: "var(--pb-on-surface-muted)" }}>
                  {group.shop_locality}
                </span>
              </div>

              {blocked && (
                <div className="border-b border-red-200 bg-red-50 px-4 py-2 text-xs font-semibold text-red-700">
                  {!svc.deliverable ? "This shop doesn't deliver to your location." : `Minimum order ${formatINR(svc.min_order_inr || 0)} not met.`}
                </div>
              )}

              <div className="divide-y" style={{ borderColor: "var(--pb-border)" }}>
                {group.items.map((item) => (
                  <div key={item.listing_id} className="flex gap-3 px-4 py-3">
                    <div className="h-16 w-16 shrink-0 overflow-hidden rounded-xl bg-neutral-100">
                      {item.image_url && <img src={item.image_url} alt={item.product_name} className="h-full w-full object-cover" />}
                    </div>
                    <div className="min-w-0 flex-1">
                      <div className="line-clamp-2 text-xs font-bold leading-snug">{item.product_name}</div>
                      <div className="mt-0.5 text-[11px]" style={{ color: "var(--pb-on-surface-muted)" }}>{item.variant_label}</div>
                      <div className="mt-1.5 flex items-center justify-between">
                        <span className="text-sm font-extrabold">{formatINR(item.price_inr * item.quantity)}</span>
                        <div className="flex items-center gap-1.5">
                          <div className="flex items-center gap-1 rounded-lg border px-1 py-0.5" style={{ borderColor: "var(--pb-border)" }}>
                            <ActionButton aria-label="Decrease" onClick={() => updateCartQty(item.listing_id, item.quantity - 1)} className="flex h-7 w-7 items-center justify-center rounded-md">
                              <Minus className="h-3.5 w-3.5" />
                            </ActionButton>
                            <span className="min-w-6 text-center text-xs font-extrabold">{item.quantity}</span>
                            <ActionButton aria-label="Increase" disabled={item.quantity >= item.max_stock} onClick={() => updateCartQty(item.listing_id, item.quantity + 1)} className="flex h-7 w-7 items-center justify-center rounded-md disabled:opacity-40">
                              <Plus className="h-3.5 w-3.5" />
                            </ActionButton>
                          </div>
                          <ActionButton aria-label="Remove" onClick={() => removeFromCart(item.listing_id)} className="flex h-8 w-8 items-center justify-center rounded-lg text-red-500">
                            <Trash2 className="h-4 w-4" />
                          </ActionButton>
                        </div>
                      </div>
                    </div>
                  </div>
                ))}
              </div>

              <CouponField
                shopId={group.shop_id}
                applied={coupons[group.shop_id]}
                applyCoupon={applyCoupon}
                removeCoupon={removeCoupon}
              />

              <div className="flex items-center justify-between border-t px-4 py-2.5 text-xs" style={{ borderColor: "var(--pb-border)" }}>
                <span className="inline-flex items-center gap-1" style={{ color: "var(--pb-on-surface-muted)" }}>
                  <Truck className="h-3.5 w-3.5" /> {groupEta(group)}
                </span>
                <span className="font-bold">
                  {groupDiscount(group) > 0 && (
                    <span className="mr-2 text-emerald-700">−{formatINR(groupDiscount(group))} off</span>
                  )}
                  Delivery: {groupDeliveryFee(group) === 0 ? <span className="text-emerald-700">FREE</span> : formatINR(groupDeliveryFee(group))}
                </span>
              </div>
            </div>
          );
        })}
      </div>

      <ActionForm onSubmit={handleCheckout} className="mt-5 space-y-3 px-4">
        <div className="pb-card space-y-3 p-4">
          <div className="flex items-center justify-between">
            <div className="text-xs font-bold" style={{ color: "var(--pb-on-surface-muted)" }}>DELIVER TO</div>
            <button type="button" onClick={() => openLocationModal("search")} className="inline-flex items-center gap-1 text-xs font-bold" style={{ color: "var(--pb-primary)" }}>
              <Pencil className="h-3 w-3" /> Change
            </button>
          </div>
          <div className="flex items-start gap-2 text-sm font-semibold">
            <MapPin className="mt-0.5 h-4 w-4 shrink-0" style={{ color: "var(--pb-primary)" }} />
            {locality ? locality.name : "Set location"}
          </div>
          <label className="block text-xs font-bold">
            Full address *
            <textarea required value={address} onChange={(e) => setAddress(e.target.value)} rows={2} className="mt-1 w-full rounded-xl border px-3 py-2.5 text-sm font-normal" style={{ borderColor: "var(--pb-border)" }} placeholder="Flat / house no, street, landmark…" />
          </label>
          <label className="block text-xs font-bold">
            Contact phone *
            <input required type="tel" inputMode="tel" value={phone} onChange={(e) => setPhone(e.target.value)} className="mt-1 w-full rounded-xl border px-3 py-2.5 text-sm font-normal" style={{ borderColor: "var(--pb-border)" }} placeholder="10-digit mobile number" />
          </label>
          <label className="block text-xs font-bold">
            Notes for shop (optional)
            <input value={notes} onChange={(e) => setNotes(e.target.value)} className="mt-1 w-full rounded-xl border px-3 py-2.5 text-sm font-normal" style={{ borderColor: "var(--pb-border)" }} placeholder="e.g. call before arriving" />
          </label>
        </div>

        {error && <div role="alert" className="rounded-xl bg-red-50 px-4 py-2.5 text-sm font-semibold text-red-700">{error}</div>}
        {unverifiedShop && !blockedShop && (
          <div className="rounded-xl bg-amber-50 px-4 py-2.5 text-xs font-semibold text-amber-800">
            Couldn't verify delivery for {unverifiedShop.shop_name} — order may still be placed; the shop will confirm.
          </div>
        )}

        <div className="fixed inset-x-0 bottom-[calc(56px+env(safe-area-inset-bottom))] z-30 border-t px-4 py-3" style={{ borderColor: "var(--pb-border)", backgroundColor: "var(--pb-surface-card)" }}>
          <div className="mb-2 flex items-center justify-between text-sm">
            <span style={{ color: "var(--pb-on-surface-muted)" }}>
              {cart.reduce((s, c) => s + c.quantity, 0)} items · {formatINR(grandSubtotal)}
              {grandDiscount > 0 && <span className="text-emerald-700"> − {formatINR(grandDiscount)}</span>}
              {" "}+ {grandDelivery === 0 ? "free delivery" : `${formatINR(grandDelivery)} delivery`}
            </span>
            <span className="text-lg font-extrabold">{formatINR(grandTotal)}</span>
          </div>
          <ActionButton type="submit" disabled={submitting || !!blockedShop || svcChecking} className="pb-btn-primary w-full rounded-xl py-3.5 text-sm font-extrabold shadow-lg disabled:opacity-60">
            {submitting ? "Placing order…" : svcChecking ? "Checking delivery…" : `Place COD Order · ${formatINR(grandTotal)}`}
          </ActionButton>
        </div>
      </ActionForm>
      {submitting && <DogDeliverOverlay />}
    </div>
  );
}
