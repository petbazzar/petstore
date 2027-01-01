"use client";

import { useCallback, useEffect, useState } from "react";
import { apiFetch } from "@/lib/api";
import { ActionButton, ActionForm } from "@/components/ActionControls";
import { useApp } from "@/context/AppContext";
import {
  BadgePercent,
  CheckCircle2,
  Pencil,
  Plus,
  Trash2,
  X,
} from "lucide-react";

interface Coupon {
  id: number;
  code: string;
  kind: "percent" | "flat";
  percent: number | null;
  value_inr: number | null;
  max_discount_inr: number | null;
  min_order_inr: number;
  valid_from: string | null;
  valid_until: string | null;
  active: boolean;
  created_at: string;
}

const EMPTY = {
  code: "",
  kind: "percent" as "percent" | "flat",
  percent: "",
  value_inr: "",
  max_discount_inr: "",
  min_order_inr: "",
  valid_until: "",
};

function toLocalInput(iso: string | null): string {
  if (!iso) return "";
  const d = new Date(iso);
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

// P5: shops run their own promo codes instead of undercutting list prices —
// Swiggy-style offers that don't trigger a sticker-price race.
export function CouponsTab() {
  const { showToast } = useApp();
  const [loading, setLoading] = useState(true);
  const [coupons, setCoupons] = useState<Coupon[]>([]);
  const [formOpen, setFormOpen] = useState(false);
  const [editing, setEditing] = useState<Coupon | null>(null);
  const [f, setF] = useState(EMPTY);
  const [saving, setSaving] = useState(false);

  const load = useCallback(async () => {
    try {
      const res = await apiFetch<{ coupons: Coupon[] }>("/api/shop/coupons");
      setCoupons(res.coupons || []);
    } catch (e: any) {
      showToast(e?.message || "Could not load coupons");
    } finally {
      setLoading(false);
    }
  }, [showToast]);

  useEffect(() => {
    void load();
  }, [load]);

  const openCreate = () => {
    setEditing(null);
    setF(EMPTY);
    setFormOpen(true);
  };

  const openEdit = (c: Coupon) => {
    setEditing(c);
    setF({
      code: c.code,
      kind: c.kind,
      percent: c.percent != null ? String(c.percent) : "",
      value_inr: c.value_inr != null ? String(c.value_inr) : "",
      max_discount_inr: c.max_discount_inr != null ? String(c.max_discount_inr) : "",
      min_order_inr: c.min_order_inr ? String(c.min_order_inr) : "",
      valid_until: toLocalInput(c.valid_until),
    });
    setFormOpen(true);
  };

  const save = async () => {
    setSaving(true);
    try {
      const body = {
        code: f.code.trim(),
        kind: f.kind,
        percent: f.kind === "percent" ? Number(f.percent) : null,
        value_inr: f.kind === "flat" ? Number(f.value_inr) : null,
        max_discount_inr: f.max_discount_inr ? Number(f.max_discount_inr) : null,
        min_order_inr: f.min_order_inr ? Number(f.min_order_inr) : 0,
        valid_until: f.valid_until ? new Date(f.valid_until).toISOString() : null,
        active: editing ? editing.active : true,
      };
      const res = await apiFetch<{ message: string }>(
        editing ? `/api/shop/coupons/${editing.id}` : "/api/shop/coupons",
        { method: editing ? "PATCH" : "POST", body: JSON.stringify(body) }
      );
      showToast(res.message || "Coupon saved");
      setFormOpen(false);
      await load();
    } catch (e: any) {
      showToast(e?.message || "Could not save coupon");
    } finally {
      setSaving(false);
    }
  };

  const toggle = async (c: Coupon) => {
    try {
      await apiFetch(`/api/shop/coupons/${c.id}`, {
        method: "PATCH",
        body: JSON.stringify({
          code: c.code,
          kind: c.kind,
          percent: c.percent,
          value_inr: c.value_inr,
          max_discount_inr: c.max_discount_inr,
          min_order_inr: c.min_order_inr,
          valid_until: c.valid_until,
          active: !c.active,
        }),
      });
      showToast(c.active ? `Coupon ${c.code} paused` : `Coupon ${c.code} is live`);
      await load();
    } catch (e: any) {
      showToast(e?.message || "Could not update coupon");
    }
  };

  const remove = async (c: Coupon) => {
    try {
      await apiFetch(`/api/shop/coupons/${c.id}`, { method: "DELETE" });
      showToast(`Coupon ${c.code} deleted`);
      await load();
    } catch (e: any) {
      showToast(e?.message || "Could not delete coupon");
    }
  };

  const describe = (c: Coupon) =>
    c.kind === "percent"
      ? `${c.percent}% off${c.max_discount_inr ? ` (up to ₹${c.max_discount_inr})` : ""}`
      : `₹${c.value_inr} off`;

  if (loading) {
    return (
      <div className="pb-card p-10 text-center text-sm font-semibold" style={{ color: "var(--pb-on-surface-muted)" }}>
        Loading your offers…
      </div>
    );
  }

  return (
    <div className="space-y-5 lg:max-w-4xl">
      <div className="pb-card flex flex-wrap items-center justify-between gap-3 p-5">
        <div>
          <h2 className="text-lg font-extrabold">Offers &amp; Coupon Codes</h2>
          <p className="mt-0.5 max-w-lg text-xs" style={{ color: "var(--pb-on-surface-muted)" }}>
            Run your own promotions — customers apply these codes at checkout on orders from your shop, on the marketplace and your own site.
          </p>
        </div>
        <ActionButton onClick={openCreate} className="pb-btn-primary inline-flex items-center gap-1.5 rounded-xl px-4 py-2.5 text-xs font-bold">
          <Plus className="h-4 w-4" /> New coupon
        </ActionButton>
      </div>

      {formOpen && (
        <ActionForm
          onSubmit={(e) => { e.preventDefault(); void save(); }}
          className="pb-card space-y-4 p-5"
        >
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-extrabold">{editing ? `Edit ${editing.code}` : "New coupon"}</h3>
            <button type="button" onClick={() => setFormOpen(false)} className="rounded-lg p-1 hover:bg-neutral-100" aria-label="Close">
              <X className="h-4 w-4" />
            </button>
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <label className="text-xs font-bold">
              Code *
              <input
                required
                minLength={3}
                maxLength={40}
                value={f.code}
                onChange={(e) => setF({ ...f, code: e.target.value.toUpperCase() })}
                placeholder="e.g. FESTIVE10"
                className="mt-1 w-full rounded-xl border px-3 py-2 font-normal uppercase"
                style={{ borderColor: "var(--pb-border)" }}
              />
            </label>
            <label className="text-xs font-bold">
              Discount type
              <select
                value={f.kind}
                onChange={(e) => setF({ ...f, kind: e.target.value as "percent" | "flat" })}
                className="mt-1 w-full rounded-xl border bg-white px-3 py-2 font-normal"
                style={{ borderColor: "var(--pb-border)" }}
              >
                <option value="percent">Percent off</option>
                <option value="flat">Flat amount off</option>
              </select>
            </label>
            {f.kind === "percent" ? (
              <>
                <label className="text-xs font-bold">
                  Percent *
                  <input
                    required
                    type="number"
                    min={1}
                    max={100}
                    step="0.5"
                    value={f.percent}
                    onChange={(e) => setF({ ...f, percent: e.target.value })}
                    placeholder="10"
                    className="mt-1 w-full rounded-xl border px-3 py-2 font-normal"
                    style={{ borderColor: "var(--pb-border)" }}
                  />
                </label>
                <label className="text-xs font-bold">
                  Max discount ₹ (optional)
                  <input
                    type="number"
                    min={0}
                    value={f.max_discount_inr}
                    onChange={(e) => setF({ ...f, max_discount_inr: e.target.value })}
                    placeholder="e.g. 100"
                    className="mt-1 w-full rounded-xl border px-3 py-2 font-normal"
                    style={{ borderColor: "var(--pb-border)" }}
                  />
                </label>
              </>
            ) : (
              <label className="text-xs font-bold">
                Amount off ₹ *
                <input
                  required
                  type="number"
                  min={1}
                  value={f.value_inr}
                  onChange={(e) => setF({ ...f, value_inr: e.target.value })}
                  placeholder="50"
                  className="mt-1 w-full rounded-xl border px-3 py-2 font-normal"
                  style={{ borderColor: "var(--pb-border)" }}
                />
              </label>
            )}
            <label className="text-xs font-bold">
              Min order ₹ (optional)
              <input
                type="number"
                min={0}
                value={f.min_order_inr}
                onChange={(e) => setF({ ...f, min_order_inr: e.target.value })}
                placeholder="0"
                className="mt-1 w-full rounded-xl border px-3 py-2 font-normal"
                style={{ borderColor: "var(--pb-border)" }}
              />
            </label>
            <label className="text-xs font-bold">
              Valid until (optional)
              <input
                type="datetime-local"
                value={f.valid_until}
                onChange={(e) => setF({ ...f, valid_until: e.target.value })}
                className="mt-1 w-full rounded-xl border px-3 py-2 font-normal"
                style={{ borderColor: "var(--pb-border)" }}
              />
            </label>
          </div>

          <div className="flex gap-2.5">
            <ActionButton type="submit" disabled={saving} className="pb-btn-primary rounded-xl px-5 py-2.5 text-xs font-bold disabled:opacity-60">
              {saving ? "Saving…" : editing ? "Save changes" : "Create coupon"}
            </ActionButton>
            <ActionButton type="button" onClick={() => setFormOpen(false)} className="rounded-xl border px-5 py-2.5 text-xs font-bold" style={{ borderColor: "var(--pb-border)" }}>
              Cancel
            </ActionButton>
          </div>
        </ActionForm>
      )}

      {coupons.length === 0 && !formOpen ? (
        <div className="pb-card p-10 text-center">
          <BadgePercent className="mx-auto h-9 w-9 opacity-40" />
          <p className="mt-3 text-sm font-extrabold">No coupons yet</p>
          <p className="mt-1 text-xs" style={{ color: "var(--pb-on-surface-muted)" }}>
            Create a code like FESTIVE10 and share it — customers get the discount, you keep the margin.
          </p>
        </div>
      ) : (
        <div className="space-y-3">
          {coupons.map((c) => (
            <div key={c.id} className="pb-card flex flex-wrap items-center gap-3 p-4">
              <span
                className="inline-flex items-center gap-1.5 rounded-xl px-3 py-1.5 text-sm font-extrabold tracking-wide"
                style={{ backgroundColor: c.active ? "var(--pb-primary-soft)" : "#f3f4f6", color: c.active ? "var(--pb-primary-soft-text)" : "#6b7280" }}
              >
                <BadgePercent className="h-4 w-4" />
                {c.code}
              </span>
              <div className="min-w-0 flex-1 text-xs" style={{ color: "var(--pb-on-surface-muted)" }}>
                <span className="font-bold text-neutral-800">{describe(c)}</span>
                {c.min_order_inr > 0 && <span> · min order ₹{c.min_order_inr}</span>}
                {c.valid_until && <span> · till {new Date(c.valid_until).toLocaleDateString()}</span>}
                {!c.active && <span className="font-bold text-neutral-500"> · paused</span>}
              </div>
              <div className="flex items-center gap-1.5">
                <ActionButton
                  onClick={() => void toggle(c)}
                  className={`inline-flex items-center gap-1 rounded-lg px-3 py-1.5 text-[11px] font-bold ${
                    c.active ? "border text-neutral-600" : "pb-btn-primary"
                  }`}
                  style={c.active ? { borderColor: "var(--pb-border)" } : {}}
                >
                  {c.active ? "Pause" : "Activate"}
                </ActionButton>
                <ActionButton onClick={() => openEdit(c)} className="rounded-lg border p-1.5" style={{ borderColor: "var(--pb-border)" }} aria-label="Edit">
                  <Pencil className="h-3.5 w-3.5" />
                </ActionButton>
                <ActionButton onClick={() => void remove(c)} className="rounded-lg border p-1.5 text-red-600" style={{ borderColor: "var(--pb-border)" }} aria-label="Delete">
                  <Trash2 className="h-3.5 w-3.5" />
                </ActionButton>
              </div>
            </div>
          ))}
        </div>
      )}

      <div className="pb-card flex items-start gap-2 p-4 text-[11px] font-semibold" style={{ color: "var(--pb-on-surface-muted)" }}>
        <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" style={{ color: "var(--pb-success)" }} />
        The discount comes off the items total before delivery — your delivery fee and COD flow stay unchanged.
      </div>
    </div>
  );
}
