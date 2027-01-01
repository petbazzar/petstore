"use client";

import Link from "next/link";
import { UyimoMark } from "@/components/Logo";
import { useApp } from "@/context/AppContext";

export function StorefrontFooter() {
  const { shopSite } = useApp();
  return (
    <footer className="mt-16 border-t bg-white" style={{ borderColor: "var(--pb-border)" }}>
      <div className="mx-auto grid max-w-7xl grid-cols-1 gap-8 px-4 py-12 sm:grid-cols-2 sm:px-6 lg:grid-cols-3">
        <div>
          <div className="flex items-center gap-2.5">
            {shopSite?.brand_logo_url ? (
              // eslint-disable-next-line @next/next/no-img-element
              <img src={shopSite.brand_logo_url} alt={shopSite.name} className="h-9 w-9 rounded-full object-cover" />
            ) : (
              <UyimoMark size={36} />
            )}
            <span className="text-lg font-extrabold" style={{ color: "var(--pb-primary)" }}>
              {shopSite ? shopSite.name : "Uyimo"}
            </span>
          </div>
          <p className="mt-3 text-sm leading-relaxed" style={{ color: "var(--pb-on-surface-muted)" }}>
            {shopSite
              ? `${shopSite.brand_tagline || shopSite.description || "Your neighborhood pet shop"}. Powered by UYIMO — Madurai's multi-vendor pet care marketplace.`
              : "Madurai's trusted multi-vendor pet care marketplace. Compare genuine sealed pet food, accessories, and doorstep COD delivery from verified neighborhood shops."}
          </p>
        </div>

        <div>
          <h3 className="text-sm font-bold">Pet Care Platform</h3>
          <ul className="mt-3 space-y-2 text-sm" style={{ color: "var(--pb-on-surface-muted)" }}>
            <li><Link href="/services" className="hover:underline">Grooming &amp; Vet Services</Link></li>
            <li><Link href="/my-pets" className="hover:underline">My Pets &amp; Reminders</Link></li>
            <li><Link href="/orders" className="hover:underline">Track COD Orders</Link></li>
          </ul>
        </div>

      </div>
      <div
        className="border-t py-4 text-center text-xs"
        style={{ borderColor: "var(--pb-border)", color: "var(--pb-on-surface-muted)" }}
      >
        &copy; {new Date().getFullYear()} {shopSite ? `${shopSite.name} · Powered by` : ""} Uyimo Pet Care Marketplace. Built for Madurai pet families.
      </div>
    </footer>
  );
}
