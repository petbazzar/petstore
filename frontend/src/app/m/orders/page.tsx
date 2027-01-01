"use client";

import React, { useState } from "react";
import Link from "next/link";
import {
  Banknote,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  MapPin,
  Package,
  Pencil,
  RotateCcw,
  Store,
  User,
} from "lucide-react";
import { ActionButton } from "@/components/ActionControls";
import { OrderDeliveryEditor } from "@/components/OrderDeliveryEditor";
import { EmptyState, Spinner } from "@/components/mobile/ui";
import { TrackerDog } from "@/components/mobile/DogLoader";
import { useOrders } from "@/features/orders/useOrders";
import { formatINR } from "@/lib/api";
import { useApp } from "@/context/AppContext";

const STEPS = [
  { key: "placed", label: "Placed" },
  { key: "confirmed", label: "Confirmed" },
  { key: "packed", label: "Packed" },
  { key: "out_for_delivery", label: "On the way" },
  { key: "delivered", label: "Delivered" },
];

function stepIndex(status: string) {
  if (status === "cancelled") return -1;
  const i = STEPS.findIndex((s) => s.key === status);
  return i < 0 ? 0 : i;
}

export default function MobileOrders() {
  const { user, authLoading, setAuthModalOpen, showToast, addToCart } = useApp();

  // P4 "Buy again" — re-add the order's fulfilled items to the cart.
  const reorder = (order: any) => {
    let added = 0;
    for (const it of order.items || []) {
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
  const {
    orders, setOrders, page, setPage, totalPages,
    loading, setLoading, loadFailed, refresh,
  } = useOrders(!!user);
  const [editingOrder, setEditingOrder] = useState<any | null>(null);

  if (authLoading) return <Spinner />;

  if (!user) {
    return (
      <EmptyState
        icon={<User className="h-7 w-7" />}
        title="Sign in to see your orders"
        body="Track COD orders, item updates, and delivery status here."
      >
        <ActionButton onClick={() => setAuthModalOpen(true)} className="pb-btn-primary rounded-xl px-6 py-3 text-sm font-bold">
          Sign in
        </ActionButton>
      </EmptyState>
    );
  }

  if (loading) return <Spinner label="Loading your orders…" />;
  if (loadFailed) {
    return (
      <EmptyState icon={<Package className="h-7 w-7" />} title="Couldn't load orders" body="Check your connection and try again.">
        <ActionButton onClick={() => { setLoading(true); void refresh(); }} className="pb-btn-primary rounded-xl px-6 py-3 text-sm font-bold">Retry</ActionButton>
      </EmptyState>
    );
  }

  if (orders.length === 0) {
    return (
      <EmptyState icon={<Package className="h-7 w-7" />} title="No orders yet" body="Your COD orders will appear here once you place one.">
        <Link href="/m/products" className="pb-btn-primary inline-flex items-center gap-2 rounded-xl px-6 py-3 text-sm font-bold">Start shopping</Link>
      </EmptyState>
    );
  }

  return (
    <div className="space-y-4 px-4 py-4 pb-8">
      {orders.map((order) => {
        const idx = stepIndex(order.status);
        const cancelled = order.status === "cancelled";
        const editable = order.status === "placed" || order.status === "confirmed";
        const hasCancels = (order.items || []).some((i: any) => i.cancelled_quantity > 0);
        return (
          <div key={order.id} className="pb-card overflow-hidden">
            <div className="flex items-center justify-between border-b px-4 py-3" style={{ borderColor: "var(--pb-border)", backgroundColor: "var(--pb-surface)" }}>
              <div className="min-w-0">
                <div className="text-sm font-extrabold">#{order.order_number}</div>
                <div className="flex items-center gap-1 text-[11px]" style={{ color: "var(--pb-on-surface-muted)" }}>
                  <Store className="h-3 w-3" /> {order.shop_name}
                </div>
              </div>
              <div className="text-right">
                <div className="text-sm font-extrabold">{formatINR(order.total_inr)}</div>
                <div className="text-[10px] font-bold uppercase" style={{ color: cancelled ? "#dc2626" : "var(--pb-primary)" }}>
                  {cancelled ? "Cancelled" : STEPS[Math.max(0, idx)]?.label}
                </div>
              </div>
            </div>

            {!cancelled && (
              <div className="px-4 pt-3">
                <TrackerDog index={idx} total={STEPS.length} />
              </div>
            )}
            {!cancelled && (
              <div className="flex items-center px-4 pt-1">
                {STEPS.map((s, i) => (
                  <React.Fragment key={s.key}>
                    <div className="flex flex-col items-center gap-1">
                      <div
                        className="flex h-6 w-6 items-center justify-center rounded-full text-[9px] font-extrabold"
                        style={{
                          backgroundColor: i <= idx ? "var(--pb-primary)" : "var(--pb-surface)",
                          color: i <= idx ? "#fff" : "var(--pb-on-surface-muted)",
                          border: i <= idx ? undefined : "1px solid var(--pb-border)",
                        }}
                      >
                        {i < idx ? <CheckCircle2 className="h-3.5 w-3.5" /> : i + 1}
                      </div>
                    </div>
                    {i < STEPS.length - 1 && (
                      <div className="mx-1 h-0.5 flex-1 rounded" style={{ backgroundColor: i < idx ? "var(--pb-primary)" : "var(--pb-border)" }} />
                    )}
                  </React.Fragment>
                ))}
              </div>
            )}
            {!cancelled && (
              <div className="mt-1 flex justify-between px-4 text-[9px] font-bold" style={{ color: "var(--pb-on-surface-muted)" }}>
                {STEPS.map((s) => <span key={s.key} className="w-12 text-center first:text-left last:text-right">{s.label}</span>)}
              </div>
            )}

            <div className="space-y-2 px-4 py-3">
              {(order.items || []).map((item: any) => (
                <div key={item.id} className="flex items-center gap-3">
                  <div className="h-11 w-11 shrink-0 overflow-hidden rounded-lg bg-neutral-100">
                    {item.image_url && <img src={item.image_url} alt={item.product_name} className="h-full w-full object-cover" />}
                  </div>
                  <div className="min-w-0 flex-1">
                    <div className="truncate text-xs font-bold">{item.product_name}</div>
                    <div className="text-[10px]" style={{ color: "var(--pb-on-surface-muted)" }}>
                      {item.variant_label} · Qty {item.quantity}
                      {item.cancelled_quantity > 0 && (
                        <span className="ml-1 font-bold text-red-600">· {item.cancelled_quantity} cancelled (unavailable)</span>
                      )}
                    </div>
                  </div>
                  <div className="shrink-0 text-xs font-bold">{formatINR(item.remaining_line_total_inr ?? 0)}</div>
                </div>
              ))}
              {hasCancels && (
                <div className="rounded-lg bg-amber-50 px-3 py-2 text-[11px] font-semibold text-amber-800">
                  Some items were unavailable and cancelled by the shop — your COD total was reduced.
                </div>
              )}
            </div>

            <div className="flex items-center justify-between border-t px-4 py-3" style={{ borderColor: "var(--pb-border)" }}>
              <div className="flex min-w-0 items-center gap-1.5 text-[11px]" style={{ color: "var(--pb-on-surface-muted)" }}>
                <MapPin className="h-3 w-3 shrink-0" />
                <span className="truncate">{order.delivery_locality || order.delivery_address}</span>
                {(order.delivery_change_count ?? 0) > 0 && (
                  <span className="shrink-0 rounded-full bg-blue-50 px-1.5 py-0.5 text-[9px] font-bold text-blue-700">updated</span>
                )}
              </div>
              <div className="flex items-center gap-2">
                <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2.5 py-1 text-[10px] font-bold text-emerald-700">
                  <Banknote className="h-3 w-3" /> COD
                </span>
                {order.status === "delivered" && (
                  <ActionButton
                    onClick={() => reorder(order)}
                    className="inline-flex items-center gap-1 rounded-full border px-2.5 py-1 text-[10px] font-bold"
                    style={{ borderColor: "var(--pb-border)", color: "var(--pb-primary)" }}
                  >
                    <RotateCcw className="h-3 w-3" /> Buy again
                  </ActionButton>
                )}
                {editable && (
                  <ActionButton
                    onClick={() => setEditingOrder(order)}
                    className="inline-flex items-center gap-1 rounded-full border px-2.5 py-1 text-[10px] font-bold"
                    style={{ borderColor: "var(--pb-border)" }}
                  >
                    <Pencil className="h-3 w-3" /> Change address
                  </ActionButton>
                )}
              </div>
            </div>
          </div>
        );
      })}

      {totalPages > 1 && (
        <div className="flex items-center justify-center gap-3 pt-2">
          <ActionButton disabled={page <= 1} onClick={() => setPage((p: number) => p - 1)} className="flex h-9 w-9 items-center justify-center rounded-full border disabled:opacity-40" style={{ borderColor: "var(--pb-border)" }} aria-label="Previous page">
            <ChevronLeft className="h-4 w-4" />
          </ActionButton>
          <span className="text-xs font-bold" style={{ color: "var(--pb-on-surface-muted)" }}>{page} / {totalPages}</span>
          <ActionButton disabled={page >= totalPages} onClick={() => setPage((p: number) => p + 1)} className="flex h-9 w-9 items-center justify-center rounded-full border disabled:opacity-40" style={{ borderColor: "var(--pb-border)" }} aria-label="Next page">
            <ChevronRight className="h-4 w-4" />
          </ActionButton>
        </div>
      )}

      {editingOrder && (
        <OrderDeliveryEditor
          order={editingOrder}
          onClose={() => setEditingOrder(null)}
          onSaved={({ order: updated }) => {
            setOrders((prev: any[]) => prev.map((o) => (o.id === updated.id ? { ...o, ...updated } : o)));
            setEditingOrder(null);
            showToast("Delivery details updated");
          }}
        />
      )}
    </div>
  );
}
