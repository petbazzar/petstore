"use client";

import { ActionButton, ActionForm } from "@/components/ActionControls";

import React, { useState } from "react";
import { MapPin, Truck, X } from "lucide-react";
import { MapPicker } from "@/components/LocationModal";
import { Locality } from "@/context/AppContext";
import { apiFetch, formatINR } from "@/lib/api";

export interface EditableOrder {
  id: number;
  order_number: string;
  shop_id: number;
  shop_name: string;
  subtotal_inr: number;
  delivery_charge_inr: number;
  total_inr: number;
  delivery_address: string;
  delivery_locality: string;
  delivery_pincode?: string;
  delivery_lat?: number | null;
  delivery_lng?: number | null;
  customer_phone?: string;
  item_cancellation_version: number;
}

export function OrderDeliveryEditor({
  order,
  onClose,
  onSaved,
}: {
  order: EditableOrder;
  onClose: () => void;
  onSaved: (res: { order: any; fee_change_inr: number }) => void;
}) {
  const initialPin =
    order.delivery_lat != null && order.delivery_lng != null
      ? { lat: Number(order.delivery_lat), lng: Number(order.delivery_lng) }
      : undefined;
  const [picked, setPicked] = useState<Locality | null>(
    initialPin
      ? {
          name: order.delivery_locality,
          pincode: order.delivery_pincode || "",
          lat: initialPin.lat,
          lng: initialPin.lng,
        }
      : null
  );
  const [address, setAddress] = useState(order.delivery_address || "");
  const [phone, setPhone] = useState(order.customer_phone || "");
  const [preview, setPreview] = useState<any | null>(null);
  const [previewing, setPreviewing] = useState(false);
  const [error, setError] = useState("");

  const handlePicked = async (loc: Locality) => {
    setPicked(loc);
    setPreview(null);
    setPreviewing(true);
    setError("");
    try {
      const res = await apiFetch(
        `/api/storefront/serviceability?shop_id=${order.shop_id}&lat=${loc.lat}&lng=${loc.lng}&pincode=${encodeURIComponent(
          loc.pincode || ""
        )}&subtotal=${order.subtotal_inr}`
      );
      setPreview(res);
    } catch {
      setPreview({ deliverable: null });
    } finally {
      setPreviewing(false);
    }
  };

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!picked) {
      setError("Drop a pin on the map for your new delivery point.");
      return;
    }
    if (preview && preview.deliverable === false) {
      setError(preview.reason || "The shop cannot deliver to this location.");
      return;
    }
    setError("");
    try {
      const res = await apiFetch(`/api/orders/${order.id}/delivery`, {
        method: "PATCH",
        body: JSON.stringify({
          delivery_address: address,
          delivery_locality: picked.name,
          delivery_pincode: picked.pincode || "",
          customer_phone: phone || undefined,
          lat: picked.lat,
          lng: picked.lng,
          expected_item_cancellation_version: order.item_cancellation_version,
        }),
      });
      onSaved(res);
    } catch (err: any) {
      setError(err.message || "Could not update delivery details");
    }
  };

  const newTotal = preview?.deliverable
    ? Number(order.subtotal_inr) + Number(preview.delivery_fee_inr || 0)
    : null;

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4 backdrop-blur-sm"
      onClick={onClose}
    >
      <div
        className="pb-card relative max-h-[calc(100dvh-2rem)] w-full max-w-md overflow-y-auto p-6 shadow-2xl"
        onClick={(e) => e.stopPropagation()}
      >
        <ActionButton
          onClick={onClose}
          className="absolute right-4 top-4 rounded-lg p-1.5 hover:bg-neutral-100"
          aria-label="Close"
        >
          <X className="h-4 w-4" />
        </ActionButton>

        <h2 className="text-lg font-extrabold">Change delivery details</h2>
        <p className="mt-1 text-xs" style={{ color: "var(--pb-on-surface-muted)" }}>
          Order {order.order_number} · {order.shop_name}. Move the pin to update
          the delivery point — the delivery fee is recalculated by exact distance.
        </p>

        <ActionForm onSubmit={submit} className="mt-4 space-y-3">
          <div>
            <label className="mb-1 block text-xs font-bold">Delivery pin</label>
            <MapPicker onSelect={handlePicked} initial={initialPin} />
            {picked && (
              <div className="mt-1.5 flex items-center gap-1.5 text-xs font-semibold" style={{ color: "var(--pb-on-surface-muted)" }}>
                <MapPin className="h-3.5 w-3.5" />
                {picked.name} · {picked.lat.toFixed(4)}, {picked.lng.toFixed(4)}
              </div>
            )}
          </div>

          {previewing && (
            <div className="rounded-xl px-3.5 py-2.5 text-xs font-semibold" style={{ backgroundColor: "var(--pb-surface)", color: "var(--pb-on-surface-muted)" }}>
              Checking delivery fee for the new pin…
            </div>
          )}
          {preview && preview.deliverable === true && newTotal !== null && (
            <div
              className="flex items-center gap-2.5 rounded-xl border px-3.5 py-2.5 text-xs font-semibold"
              style={{ borderColor: "var(--pb-primary)", backgroundColor: "var(--pb-primary-soft)", color: "var(--pb-primary-soft-text)" }}
            >
              <Truck className="h-4 w-4 shrink-0" />
              <span>
                New delivery fee: {Number(preview.delivery_fee_inr) === 0 ? "FREE" : formatINR(preview.delivery_fee_inr, 2)}
                {" "}(was {formatINR(order.delivery_charge_inr, 2)}) · New COD total:{" "}
                <strong>{formatINR(newTotal, 2)}</strong>
              </span>
            </div>
          )}
          {preview && preview.deliverable === false && (
            <div className="rounded-xl px-3.5 py-2.5 text-xs font-semibold" style={{ backgroundColor: "var(--pb-error-soft)", color: "var(--pb-error)" }}>
              {preview.reason || "The shop cannot deliver to this pin."}
            </div>
          )}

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
              value={phone}
              onChange={(e) => setPhone(e.target.value)}
              className="w-full rounded-xl border bg-white px-3.5 py-2 text-sm outline-none focus:border-[var(--pb-primary)]"
              style={{ borderColor: "var(--pb-border)" }}
            />
          </div>

          {error && (
            <div className="rounded-xl p-3 text-xs font-semibold" style={{ backgroundColor: "var(--pb-error-soft)", color: "var(--pb-error)" }}>
              {error}
            </div>
          )}

          <ActionButton
            type="submit"
            disabled={!picked || preview?.deliverable === false}
            className="pb-btn-primary w-full rounded-xl py-3 text-sm font-bold shadow-md disabled:opacity-60"
          >
            Save delivery details
          </ActionButton>
        </ActionForm>
      </div>
    </div>
  );
}
