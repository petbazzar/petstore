"use client";

import { Phone, PawPrint, Sparkles, Store } from "lucide-react";
import { useApp } from "@/context/AppContext";

// Shown on shop-branded subdomains when the shop hasn't listed anything in a
// section yet — "Furtails is coming soon, stay tuned!" instead of a generic
// empty state.
export function ShopComingSoon({ what = "products" }: { what?: "products" | "pets" | "services" | "store" }) {
  const { shopSite } = useApp();
  const name = shopSite?.name || "This shop";
  const line =
    what === "store"
      ? "We're getting everything ready for you"
      : `We're stocking our ${what === "services" ? "service catalog" : what === "pets" ? "pet family" : "shelves"}`;
  return (
    <div className="pb-card relative overflow-hidden p-8 text-center sm:p-12">
      {/* Decorative wash + paw prints */}
      <div
        className="pointer-events-none absolute inset-0 opacity-70"
        style={{
          background:
            "radial-gradient(600px 200px at 20% -10%, var(--pb-primary-soft) 0%, transparent 60%), radial-gradient(500px 220px at 90% 110%, var(--pb-secondary-soft) 0%, transparent 60%)",
        }}
      />
      <PawPrint className="pointer-events-none absolute -left-4 top-6 h-20 w-20 rotate-[-20deg] opacity-[0.07]" />
      <PawPrint className="pointer-events-none absolute -right-3 bottom-8 h-24 w-24 rotate-[18deg] opacity-[0.07]" />
      <PawPrint className="pointer-events-none absolute right-1/4 top-2 h-10 w-10 rotate-[35deg] opacity-[0.05]" />

      <div className="relative">
        {shopSite?.brand_logo_url ? (
          // eslint-disable-next-line @next/next/no-img-element
          <img
            src={shopSite.brand_logo_url}
            alt={name}
            className="mx-auto h-20 w-20 rounded-full border-4 object-cover shadow-lg"
            style={{ borderColor: "var(--pb-primary)" }}
          />
        ) : (
          <span
            className="mx-auto flex h-20 w-20 items-center justify-center rounded-full border-4 text-3xl font-extrabold text-white shadow-lg"
            style={{ backgroundColor: "var(--pb-primary)", borderColor: "var(--pb-primary)" }}
          >
            {name.charAt(0).toUpperCase()}
          </span>
        )}

        <span
          className="mt-5 inline-flex items-center gap-1.5 rounded-full px-3.5 py-1.5 text-[11px] font-extrabold uppercase tracking-widest"
          style={{ backgroundColor: "var(--pb-secondary-soft)", color: "var(--pb-secondary-soft-text)" }}
        >
          <Sparkles className="h-3.5 w-3.5" /> Launching soon
        </span>

        <h2 className="mt-3 text-2xl font-extrabold tracking-tight sm:text-3xl">
          {name} is coming soon — stay tuned!
        </h2>
        <p className="mx-auto mt-2 max-w-md text-sm leading-relaxed" style={{ color: "var(--pb-on-surface-muted)" }}>
          {line}. Check back in a little while, or reach out to us directly — we&apos;d love to hear what you need.
        </p>

        <div className="mt-6 flex flex-wrap items-center justify-center gap-3">
          {shopSite?.phone && (
            <a
              href={`tel:${shopSite.phone}`}
              className="pb-btn-primary inline-flex items-center gap-2 rounded-xl px-5 py-2.5 text-sm font-bold shadow-md"
            >
              <Phone className="h-4 w-4" /> Call {name}
            </a>
          )}
          <span
            className="inline-flex items-center gap-1.5 rounded-full border px-3 py-1.5 text-[11px] font-semibold"
            style={{ borderColor: "var(--pb-border)", color: "var(--pb-on-surface-muted)" }}
          >
            <Store className="h-3.5 w-3.5" style={{ color: "var(--pb-primary)" }} /> Powered by UYIMO
          </span>
        </div>
      </div>
    </div>
  );
}
