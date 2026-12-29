"use client";

import React from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  Home,
  MapPin,
  PawPrint,
  ShoppingBag,
  ShoppingCart,
  User,
} from "lucide-react";
import { useApp } from "@/context/AppContext";

const TABS = [
  { href: "/m", label: "Home", icon: Home },
  { href: "/m/products", label: "Shop", icon: ShoppingBag },
  { href: "/m/pets", label: "Pets", icon: PawPrint },
  { href: "/m/cart", label: "Cart", icon: ShoppingCart },
  { href: "/m/account", label: "Me", icon: User },
];

export function MobileShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const {
    cartCount,
    locality,
    openLocationModal,
    locatingGps,
    user,
    setAuthModalOpen,
  } = useApp();

  // The Shorts-style pets feed runs full-bleed without the top bar.
  const isFeed = pathname === "/m/pets";

  return (
    <div className="flex h-dvh flex-col overflow-hidden" style={{ backgroundColor: "var(--pb-surface)" }}>
      {!isFeed && (
        <header
          className="z-40 flex shrink-0 items-center gap-2 border-b px-3 pb-2.5 pt-[calc(env(safe-area-inset-top)+0.625rem)]"
          style={{ borderColor: "var(--pb-border)", backgroundColor: "var(--pb-surface-card)" }}
        >
          <button
            type="button"
            onClick={() => openLocationModal("search")}
            disabled={locatingGps}
            className="flex min-w-0 flex-1 items-center gap-1.5 rounded-full border px-3 py-2 text-left text-xs font-bold"
            style={{ borderColor: "var(--pb-border)" }}
          >
            <MapPin className="h-3.5 w-3.5 shrink-0" style={{ color: "var(--pb-primary)" }} />
            <span className="truncate">
              {locatingGps ? "Detecting location…" : locality ? locality.name : "Set delivery location"}
            </span>
          </button>
          <button
            type="button"
            onClick={() => (user ? undefined : setAuthModalOpen(true))}
            aria-label={user ? user.full_name : "Sign in"}
            className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full text-sm font-extrabold text-white shadow-sm"
            style={{ backgroundColor: "var(--pb-primary)" }}
          >
            {user ? (user.full_name || "U").slice(0, 1).toUpperCase() : <User className="h-5 w-5" />}
          </button>
        </header>
      )}

      <main className="min-h-0 flex-1 overflow-x-hidden overflow-y-auto overscroll-contain">{children}</main>

      <nav
        className="z-40 grid shrink-0 grid-cols-5 border-t border-white/10 pb-[env(safe-area-inset-bottom)]"
        style={{ backgroundColor: "var(--pb-primary)", backdropFilter: "blur(12px)" }}
        aria-label="Main"
      >
        {TABS.map(({ href, label, icon: Icon }) => {
          const active = pathname === href;
          const badge = href === "/m/cart" && cartCount > 0 && (
            <span
              className="absolute -right-1.5 -top-1 flex h-4 min-w-4 items-center justify-center rounded-full px-1 text-[9px] font-extrabold text-white"
              style={{ backgroundColor: "var(--pb-secondary)" }}
            >
              {cartCount > 99 ? "99+" : cartCount}
            </span>
          );
          return (
            <Link
              key={href}
              href={href}
              className="relative flex min-h-[54px] flex-col items-center justify-center gap-1 py-1.5"
              aria-current={active ? "page" : undefined}
            >
              {active ? (
                <span className="flex items-center gap-1.5 rounded-full bg-white/15 px-3.5 py-1.5">
                  <span className="relative">
                    <Icon className="h-[18px] w-[18px] text-white" strokeWidth={2.4} />
                    {badge}
                  </span>
                  <span className="text-[11px] font-extrabold text-white">{label}</span>
                </span>
              ) : (
                <>
                  <span className="relative">
                    <Icon className="h-5 w-5 text-white/55" strokeWidth={2} />
                    {badge}
                  </span>
                  <span className="text-[10px] font-bold text-white/55">{label}</span>
                </>
              )}
            </Link>
          );
        })}
      </nav>
    </div>
  );
}
