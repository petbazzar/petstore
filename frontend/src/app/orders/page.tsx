"use client";

import { ActionButton } from "@/components/ActionControls";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { Package, Store, MapPin, Banknote, CheckCircle2, Clock, Pencil, RotateCcw } from "lucide-react";
import { StorefrontHeader } from "@/components/StorefrontHeader";
import { StorefrontFooter } from "@/components/StorefrontFooter";
import { OrderDeliveryEditor } from "@/components/OrderDeliveryEditor";
import { TrackerDog } from "@/components/mobile/DogLoader";
import { Pager } from "@/components/Pager";
import { useApp } from "@/context/AppContext";
import { apiFetch, formatINR } from "@/lib/api";
import { subscribeEvents } from "@/lib/events";

const PAGE_SIZE = 8;
const ORDER_REFRESH_MS = 30_000;

interface OrderItem {
  id: number;
  image_url: string;
  product_name: string;
  product_slug?: string;
  shop_listing_id: number;
  variant_id: number;
  unit_price_inr: number;
  variant_label: string;
  quantity: number;
  cancelled_quantity: number;
  remaining_quantity: number;
  remaining_line_total_inr: number;
  cancellations: { id: number; quantity: number; reason: string; item_deduction_inr: number; delivery_charge_waived_inr: number }[];
}

interface Order {
  id: number;
  order_number: string;
  shop_id: number;
  payment_method: string;
  status: string;
  subtotal_inr: number;
  total_inr: number;
  discount_inr?: number;
  coupon_code?: string | null;
  delivery_charge_inr: number;
  distance_km: number;
  shop_name: string;
  delivery_address: string;
  delivery_locality: string;
  delivery_pincode?: string;
  delivery_lat?: number | null;
  delivery_lng?: number | null;
  customer_phone?: string;
  item_cancellation_version: number;
  delivery_change_count?: number;
  created_at: string;
  items: OrderItem[];
}

const STEPS = [
  { key: "placed", label: "Order Placed" },
  { key: "confirmed", label: "Confirmed" },
  { key: "packed", label: "Packed" },
  { key: "out_for_delivery", label: "Out for Delivery" },
  { key: "delivered", label: "Delivered" },
];

export default function OrdersPage() {
  const { user, setAuthModalOpen, showToast, addToCart } = useApp();

  // P4 "Buy again" — re-add the order's fulfilled items to the cart in one tap.
  const reorder = (order: Order) => {
    let added = 0;
    for (const it of order.items) {
      const qty = it.remaining_quantity > 0 ? it.remaining_quantity : 0;
      if (qty <= 0) continue;
      addToCart(
        {
          listing_id: it.shop_listing_id,
          variant_id: it.variant_id,
          product_name: it.product_name,
          product_slug: it.product_slug || "",
          variant_label: it.variant_label,
          image_url: it.image_url,
          shop_id: order.shop_id,
          shop_name: order.shop_name,
          shop_locality: order.delivery_locality || "",
          price_inr: Number(it.unit_price_inr),
          delivery_charge_inr: Number(order.delivery_charge_inr || 0),
          free_delivery_above_inr: 0,
          distance_km: order.distance_km,
          estimated_time: "",
          max_stock: qty,
        },
        qty
      );
      added += 1;
    }
    if (added === 0) showToast("Nothing orderable from this order");
  };
  const [orders, setOrders] = useState<Order[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);
  const [loadFailed, setLoadFailed] = useState(false);
  const [editingOrder, setEditingOrder] = useState<Order | null>(null);
  const [refreshTick, setRefreshTick] = useState(0);

  useEffect(() => {
    if (!user) {
      setOrders([]);
      setLoading(false);
      return;
    }
    const controller = new AbortController();
    let inFlight = false;
    let loaded = false;
    const refresh = async () => {
      if (inFlight || document.visibilityState === "hidden") return;
      inFlight = true;
      try {
        const res = await apiFetch<{ orders: Order[]; total: number }>(
          `/api/orders/my?page=${page}&page_size=${PAGE_SIZE}`,
          { signal: controller.signal }
        );
        if (controller.signal.aborted) return;
        setOrders(res.orders);
        setTotal(res.total);
        setLoadFailed(false);
        loaded = true;
      } catch {
        if (!controller.signal.aborted && !loaded) setLoadFailed(true);
      } finally {
        inFlight = false;
        if (!controller.signal.aborted) setLoading(false);
      }
    };
    setLoading(true);
    setLoadFailed(false);
    void refresh();
    const interval = window.setInterval(refresh, ORDER_REFRESH_MS);
    // Live updates: the backend SSE stream emits `orders` whenever this
    // customer's orders change (status, item cancellations, delivery edits).
    const unsubscribe = subscribeEvents("/api/events", () => void refresh());
    window.addEventListener("focus", refresh);
    window.addEventListener("pageshow", refresh);
    document.addEventListener("visibilitychange", refresh);
    return () => {
      controller.abort();
      unsubscribe();
      window.clearInterval(interval);
      window.removeEventListener("focus", refresh);
      window.removeEventListener("pageshow", refresh);
      document.removeEventListener("visibilitychange", refresh);
    };
  }, [user, page, refreshTick]);

  return (
    <div className="min-h-screen flex flex-col">
      <StorefrontHeader />

      <main className="mx-auto w-full max-w-5xl flex-1 px-4 py-8 sm:px-6">
        <div className="mb-6 flex items-center justify-between">
          <div>
            <h1 className="text-2xl font-extrabold tracking-tight sm:text-3xl">
              My Orders &amp; Tracking
            </h1>
            <p className="mt-1 text-sm" style={{ color: "var(--pb-on-surface-muted)" }}>
              Live status updates from Madurai local pet shops.
            </p>
          </div>
          <Link href="/products" className="pb-btn-primary rounded-xl px-4 py-2 text-xs font-bold sm:text-sm">
            Shop More
          </Link>
        </div>

        {!user ? (
          <div className="pb-card p-10 text-center">
            <Package className="mx-auto h-10 w-10 opacity-35" />
            <h2 className="mt-3 text-lg font-bold">Sign in to view your orders</h2>
            <p className="mt-1 text-sm" style={{ color: "var(--pb-on-surface-muted)" }}>
              Sign in to track your COD orders and delivery status.
            </p>
            <ActionButton onClick={() => setAuthModalOpen(true)} className="pb-btn-primary mt-5 rounded-xl px-6 py-2.5 text-sm font-bold">
              Sign In
            </ActionButton>
          </div>
        ) : loading ? (
          <div className="space-y-4">
            {[1, 2].map((n) => (
              <div key={n} className="h-44 animate-pulse rounded-2xl bg-neutral-200/70" />
            ))}
          </div>
        ) : loadFailed ? (
          <div className="pb-card p-10 text-center" role="status">
            Could not load your orders. This page will try again automatically.
          </div>
        ) : orders.length === 0 ? (
          <div className="pb-card p-10 text-center">
            <h2 className="text-lg font-bold">No orders yet</h2>
            <Link href="/products" className="pb-btn-primary mt-4 inline-block rounded-xl px-5 py-2.5 text-sm font-bold">
              Explore Products
            </Link>
          </div>
        ) : (
          <div className="space-y-6">
            {orders.map((order) => {
              const stepIdx = STEPS.findIndex((s) => s.key === order.status);
              const cancellations = order.items.flatMap((item) => item.cancellations);
              const allUnavailable = order.items.every((item) => item.remaining_quantity === 0);
              const amountDeducted = cancellations.reduce(
                (sum, cancellation) => sum + Number(cancellation.item_deduction_inr) + Number(cancellation.delivery_charge_waived_inr),
                0
              );
              return (
                <div key={order.id} className="pb-card overflow-hidden">
                  <div
                    className="flex flex-wrap items-center justify-between gap-3 border-b px-6 py-4"
                    style={{ borderColor: "var(--pb-border)", backgroundColor: "var(--pb-surface)" }}
                  >
                    <div className="flex flex-wrap items-center gap-3">
                      <span className="text-base font-extrabold">{order.order_number}</span>
                      <span className="inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-bold" style={{ backgroundColor: "var(--pb-primary-soft)", color: "var(--pb-primary-soft-text)" }}>
                        <Banknote className="h-3.5 w-3.5" /> {order.payment_method}
                      </span>
                      <span className="inline-flex items-center gap-1 text-xs" style={{ color: "var(--pb-on-surface-muted)" }}>
                        <Store className="h-3.5 w-3.5" /> {order.shop_name} ({order.distance_km} km)
                      </span>
                      {order.coupon_code && Number(order.discount_inr || 0) > 0 && (
                        <span className="inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-bold" style={{ backgroundColor: "var(--pb-success-soft)", color: "var(--pb-success)" }}>
                          {order.coupon_code} · −{formatINR(order.discount_inr || 0)}
                        </span>
                      )}
                    </div>
                    <div className="flex items-center gap-3">
                      <div className="text-right">
                        <div className="text-lg font-extrabold">{formatINR(order.status === "cancelled" ? 0 : order.total_inr, 2)}</div>
                        <div className="text-[11px]" style={{ color: "var(--pb-on-surface-muted)" }}>
                          {order.status === "cancelled"
                            ? "Nothing to pay"
                            : `Delivery: ${Number(order.delivery_charge_inr) === 0 ? "FREE" : formatINR(order.delivery_charge_inr, 2)}`}
                        </div>
                      </div>
                      {order.status === "delivered" && (
                        <ActionButton
                          type="button"
                          onClick={() => reorder(order)}
                          className="inline-flex items-center gap-1.5 rounded-xl border px-3 py-2 text-xs font-bold transition hover:border-[var(--pb-primary)]"
                          style={{ borderColor: "var(--pb-border)", color: "var(--pb-primary)" }}
                          title="Add the same items to your cart"
                        >
                          <RotateCcw className="h-3.5 w-3.5" /> Buy again
                        </ActionButton>
                      )}
                    </div>
                  </div>

                  {cancellations.length > 0 && (
                    <div className="space-y-1 border-b border-amber-200 bg-amber-50 px-6 py-4 text-sm text-amber-950" role="status">
                      <h2 className="font-extrabold">Order updated by shop</h2>
                      <p>
                        {allUnavailable
                          ? "All items were unavailable. The order was cancelled and there is no delivery charge."
                          : order.status === "cancelled"
                          ? "The shop removed unavailable items before cancelling this order."
                          : "The shop cancelled unavailable quantities. The remaining items are still part of this order."}
                      </p>
                      <p>Amount deducted for unavailable items{allUnavailable ? " and delivery" : ""}: {formatINR(amountDeducted, 2)}</p>
                      {order.status !== "delivered" && (
                        <p className="font-extrabold">Amount payable on delivery: {formatINR(order.status === "cancelled" ? 0 : order.total_inr, 2)}</p>
                      )}
                    </div>
                  )}

                  {/* Visual Progress Stepper */}
                  {order.status !== "cancelled" ? (
                    <div className="border-b px-6 py-5" style={{ borderColor: "var(--pb-border)" }}>
                      <TrackerDog index={stepIdx} total={STEPS.length} />
                      <div className="grid grid-cols-5 gap-2">
                        {STEPS.map((st, i) => {
                          const done = i <= stepIdx;
                          return (
                            <div key={st.key} className="flex flex-col items-center text-center">
                              <div
                                className={`flex h-8 w-8 items-center justify-center rounded-full text-xs font-bold ${
                                  done ? "text-white" : "border bg-white text-neutral-400"
                                }`}
                                style={done ? { backgroundColor: "var(--pb-primary)" } : { borderColor: "var(--pb-border)" }}
                              >
                                {done ? <CheckCircle2 className="h-4 w-4" /> : i + 1}
                              </div>
                              <span className={`mt-1.5 text-[11px] font-semibold ${done ? "" : "opacity-50"}`}>
                                {st.label}
                              </span>
                            </div>
                          );
                        })}
                      </div>
                    </div>
                  ) : (
                    <div className="border-b bg-red-50 px-6 py-3 text-xs font-bold text-red-700">
                      Order Cancelled
                    </div>
                  )}

                  {/* Items */}
                  <div className="divide-y px-6" style={{ borderColor: "var(--pb-border)" }}>
                    {order.items.map((it) => (
                      <div key={it.id} className="flex items-center justify-between gap-4 py-3.5">
                        <div className="flex items-center gap-3">
                          {it.image_url ? (
                            <img src={it.image_url} alt={it.product_name} className="h-14 w-14 rounded-xl object-cover" />
                          ) : (
                            <span className="flex h-14 w-14 items-center justify-center rounded-xl bg-neutral-100 text-neutral-300">
                              <Package className="h-6 w-6" />
                            </span>
                          )}
                          <div>
                            <div className="text-sm font-bold">{it.product_name}</div>
                            <div className="text-xs" style={{ color: "var(--pb-on-surface-muted)" }}>
                              {it.variant_label} &middot; {it.quantity} ordered
                            </div>
                            {it.cancelled_quantity > 0 && (
                              <div className="mt-1 text-xs font-semibold text-amber-800">
                                {it.cancelled_quantity} cancelled — unavailable at the shop
                                {order.status !== "cancelled" && it.remaining_quantity > 0
                                  ? ` · ${it.remaining_quantity} remaining`
                                  : ""}
                              </div>
                            )}
                          </div>
                        </div>
                        <div className="text-sm font-bold">{formatINR(it.remaining_line_total_inr, 2)}</div>
                      </div>
                    ))}
                  </div>

                  <div className="flex flex-wrap items-center justify-between gap-2 bg-neutral-50 px-6 py-3 text-xs" style={{ color: "var(--pb-on-surface-muted)" }}>
                    <span className="flex items-center gap-1">
                      <MapPin className="h-3.5 w-3.5" /> {order.delivery_address}, {order.delivery_locality}
                      {Number(order.delivery_change_count || 0) > 0 && (
                        <span className="ml-1 rounded-full px-2 py-0.5 text-[10px] font-bold" style={{ backgroundColor: "var(--pb-warning-soft)", color: "var(--pb-warning)" }}>
                          Address updated
                        </span>
                      )}
                    </span>
                    <span className="flex items-center gap-3">
                      {["placed", "confirmed"].includes(order.status) && (
                        <ActionButton
                          onClick={() => setEditingOrder(order)}
                          className="inline-flex items-center gap-1 font-bold hover:underline"
                          style={{ color: "var(--pb-primary)" }}
                        >
                          <Pencil className="h-3 w-3" /> Change delivery details
                        </ActionButton>
                      )}
                      <span className="flex items-center gap-1">
                        <Clock className="h-3.5 w-3.5" /> Placed {new Date(order.created_at).toLocaleString()}
                      </span>
                    </span>
                  </div>
                </div>
              );
            })}
            <Pager page={page} pageSize={PAGE_SIZE} total={total} onPage={setPage} />
          </div>
        )}
      </main>

      {editingOrder && (
        <OrderDeliveryEditor
          order={editingOrder}
          onClose={() => setEditingOrder(null)}
          onSaved={(res) => {
            setEditingOrder(null);
            const feeChange = Number(res.fee_change_inr || 0);
            showToast(
              feeChange !== 0
                ? `Delivery details updated — new COD total ${formatINR(res.order?.total_inr ?? 0, 2)}`
                : "Delivery details updated"
            );
            setRefreshTick((t) => t + 1);
          }}
        />
      )}

      <StorefrontFooter />
    </div>
  );
}
