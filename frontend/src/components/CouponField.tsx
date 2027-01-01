"use client";

import React, { useState } from "react";
import { BadgePercent, Loader2, X } from "lucide-react";
import { formatINR } from "@/lib/api";

interface CouponFieldProps {
  shopId: number;
  applied?: { code: string; discount_inr: number } | null;
  applyCoupon: (shopId: number, code: string) => Promise<string | null>;
  removeCoupon: (shopId: number) => void;
}

// P5: per-shop promo code row shown inside a cart's shop group. Codes are
// validated against the group's live subtotal via /coupons/validate.
export function CouponField({ shopId, applied, applyCoupon, removeCoupon }: CouponFieldProps) {
  const [code, setCode] = useState("");
  const [checking, setChecking] = useState(false);
  const [error, setError] = useState("");

  const submit = async () => {
    if (!code.trim() || checking) return;
    setChecking(true);
    setError("");
    const err = await applyCoupon(shopId, code);
    setChecking(false);
    if (err) setError(err);
    else setCode("");
  };

  if (applied) {
    return (
      <div
        className="mx-4 mb-3 flex items-center justify-between rounded-xl border px-3 py-2 text-xs"
        style={{ borderColor: "var(--pb-success)", backgroundColor: "var(--pb-success-soft)", color: "var(--pb-success)" }}
      >
        <span className="inline-flex items-center gap-1.5 font-extrabold">
          <BadgePercent className="h-3.5 w-3.5" />
          {applied.code} applied — you save {formatINR(applied.discount_inr)}
        </span>
        <button
          type="button"
          onClick={() => removeCoupon(shopId)}
          aria-label="Remove coupon"
          className="rounded-full p-1 hover:opacity-70"
        >
          <X className="h-3.5 w-3.5" />
        </button>
      </div>
    );
  }

  return (
    <div className="mx-4 mb-3">
      <div className="flex items-center gap-2">
        <input
          value={code}
          onChange={(e) => { setCode(e.target.value.toUpperCase()); setError(""); }}
          onKeyDown={(e) => { if (e.key === "Enter") { e.preventDefault(); void submit(); } }}
          placeholder="Shop coupon code"
          maxLength={40}
          className="min-w-0 flex-1 rounded-xl border px-3 py-2 text-xs font-semibold uppercase outline-none focus:border-[var(--pb-primary)]"
          style={{ borderColor: error ? "var(--pb-error)" : "var(--pb-border)" }}
        />
        <button
          type="button"
          onClick={() => void submit()}
          disabled={!code.trim() || checking}
          className="inline-flex shrink-0 items-center gap-1 rounded-xl px-3 py-2 text-xs font-bold text-white disabled:opacity-50"
          style={{ backgroundColor: "var(--pb-primary)" }}
        >
          {checking ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <BadgePercent className="h-3.5 w-3.5" />}
          Apply
        </button>
      </div>
      {error && (
        <div className="mt-1.5 text-[11px] font-semibold" style={{ color: "var(--pb-error)" }} role="alert">
          {error}
        </div>
      )}
    </div>
  );
}
