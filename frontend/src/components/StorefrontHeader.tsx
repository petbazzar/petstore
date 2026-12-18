"use client";

import React, { useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  MapPin,
  Search,
  ShoppingBag,
  User as UserIcon,
  Menu,
  X,
  Store,
  ShieldCheck,
  Heart,
  Sparkles,
  Package,
  LogOut,
  ChevronDown,
  LocateFixed,
  Loader2,
  PlayCircle,
} from "lucide-react";
import { useApp } from "@/context/AppContext";

export function StorefrontHeader() {
  const {
    user,
    logout,
    locality,
    localities,
    setLocality,
    detectCurrentLocation,
    locatingGps,
    cartCount,
    setAuthModalOpen,
  } = useApp();
  const pathname = usePathname();
  const router = useRouter();
  const [searchText, setSearchText] = useState("");
  const [mobileOpen, setMobileOpen] = useState(false);
  const [locOpen, setLocOpen] = useState(false);

  const handleSearch = (e: React.FormEvent) => {
    e.preventDefault();
    if (searchText.trim()) {
      router.push(`/products?q=${encodeURIComponent(searchText.trim())}`);
      setMobileOpen(false);
    }
  };

  const navItems = [
    { href: "/", label: "Home" },
    { href: "/products", label: "Shop All" },
    { href: "/pets", label: "Pets", icon: PlayCircle },
    { href: "/products?pet=dogs", label: "Dogs" },
    { href: "/products?pet=cats", label: "Cats" },
    { href: "/services", label: "Services", icon: Sparkles },
    { href: "/my-pets", label: "My Pets", icon: Heart },
    { href: "/orders", label: "Orders", icon: Package },
  ];

  return (
    <header className="sticky top-0 z-30 border-b bg-white/95 backdrop-blur-md" style={{ borderColor: "var(--pb-border)" }}>
      {/* Top utility strip */}
      <div
        className="text-xs text-white"
        style={{ backgroundColor: "var(--pb-primary)" }}
      >
        <div className="mx-auto flex max-w-7xl items-center justify-between px-4 py-1.5 sm:px-6">
          <div className="flex items-center gap-3 truncate">
            <span className="font-medium">
              Madurai Multi-Vendor Pet Marketplace &middot; Cash on Delivery Available
            </span>
          </div>
          <div className="hidden items-center gap-4 md:flex">
            <a
              href={process.env.NEXT_PUBLIC_SHOP_PORTAL_URL || "http://localhost:3001"}
              target="_blank"
              rel="noreferrer"
              className="flex items-center gap-1 hover:underline"
            >
              <Store className="h-3.5 w-3.5" /> Sell on PawBazaar
            </a>
          </div>
        </div>
      </div>

      {/* Main header row */}
      <div className="mx-auto flex max-w-7xl items-center justify-between gap-3 px-4 py-3 sm:px-6">
        <div className="flex items-center gap-3">
          <button
            onClick={() => setMobileOpen(!mobileOpen)}
            className="rounded-lg border p-2 lg:hidden"
            style={{ borderColor: "var(--pb-border)" }}
            aria-label="Toggle Menu"
          >
            {mobileOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
          </button>

          <Link href="/" className="flex items-center gap-2.5">
            <div
              className="flex h-10 w-10 items-center justify-center rounded-xl text-base font-extrabold text-white shadow-sm"
              style={{ backgroundColor: "var(--pb-primary)" }}
            >
              PB
            </div>
            <div className="leading-tight">
              <div className="text-lg font-extrabold tracking-tight" style={{ color: "var(--pb-primary)" }}>
                PawBazaar
              </div>
              <div className="hidden text-[11px] font-medium sm:block" style={{ color: "var(--pb-on-surface-muted)" }}>
                Madurai Pet Care
              </div>
            </div>
          </Link>
        </div>

        {/* Location Selector */}
        <div className="relative hidden md:block">
          <button
            onClick={() => setLocOpen(!locOpen)}
            className="flex items-center gap-2 rounded-xl border px-3 py-2 text-left text-xs transition hover:border-[var(--pb-primary)]"
            style={{ borderColor: "var(--pb-border)", backgroundColor: "var(--pb-surface)" }}
          >
            <MapPin className="h-4 w-4 shrink-0" style={{ color: "var(--pb-secondary)" }} />
            <div className="leading-tight">
              <div className="flex items-center gap-1 text-[10px] font-medium" style={{ color: "var(--pb-on-surface-muted)" }}>
                <span>{locality.isGps ? "GPS Location" : "Delivering to"}</span>
                {locality.isGps && (
                  <span className="rounded bg-green-100 px-1 text-[9px] font-bold text-green-800">EXACT KM</span>
                )}
              </div>
              <div className="flex items-center gap-1 font-semibold">
                <span className="max-w-[150px] truncate">{locality.name}</span>
                <ChevronDown className="h-3.5 w-3.5" />
              </div>
            </div>
          </button>

          {locOpen && (
            <div
              className="pb-card absolute left-0 top-13 z-50 w-80 p-2.5 shadow-2xl"
              onMouseLeave={() => setLocOpen(false)}
            >
              <button
                type="button"
                disabled={locatingGps}
                onClick={async () => {
                  const res = await detectCurrentLocation();
                  if (res) setLocOpen(false);
                }}
                className="pb-btn-primary mb-2 flex w-full items-center justify-center gap-2 rounded-xl px-3 py-2.5 text-xs font-bold shadow-sm"
              >
                {locatingGps ? (
                  <>
                    <Loader2 className="h-4 w-4 animate-spin" /> Detecting exact GPS...
                  </>
                ) : (
                  <>
                    <LocateFixed className="h-4 w-4" /> Use My Current Location (GPS)
                  </>
                )}
              </button>
              <div className="px-2 pb-1.5 pt-1 text-[10px] font-bold uppercase tracking-wider" style={{ color: "var(--pb-on-surface-muted)" }}>
                Or Pick a Madurai Area (Exact Distance)
              </div>
              {localities.map((loc) => (
                <button
                  key={loc.name}
                  onClick={() => {
                    setLocality(loc);
                    setLocOpen(false);
                  }}
                  className={`flex w-full items-center justify-between rounded-lg px-3 py-2 text-left text-xs transition ${
                    loc.name === locality.name && !locality.isGps ? "font-bold" : "hover:bg-neutral-50"
                  }`}
                  style={
                    loc.name === locality.name && !locality.isGps
                      ? { backgroundColor: "var(--pb-primary-soft)", color: "var(--pb-primary-soft-text)" }
                      : {}
                  }
                >
                  <span>{loc.name}</span>
                  <MapPin className="h-3 w-3 opacity-40" />
                </button>
              ))}
            </div>
          )}
        </div>

        {/* Search Bar */}
        <form
          onSubmit={handleSearch}
          className="hidden flex-1 max-w-xl items-center overflow-hidden rounded-xl border bg-white lg:flex focus-within:border-[var(--pb-primary)]"
          style={{ borderColor: "var(--pb-border)" }}
        >
          <Search className="ml-3.5 h-4 w-4 shrink-0" style={{ color: "var(--pb-on-surface-muted)" }} />
          <input
            type="text"
            value={searchText}
            onChange={(e) => setSearchText(e.target.value)}
            placeholder="Search Royal Canin, Whiskas, grain-free dog food, litter, harnesses..."
            className="w-full px-3 py-2.5 text-sm outline-none"
          />
          <button
            type="submit"
            className="pb-btn-primary px-5 py-2.5 text-sm font-semibold"
          >
            Search
          </button>
        </form>

        {/* Right Actions */}
        <div className="flex items-center gap-2 sm:gap-3">
          {user ? (
            <div className="flex items-center gap-2">
              <div className="hidden text-right text-xs sm:block">
                <div className="font-semibold">{user.full_name}</div>
                <div className="capitalize" style={{ color: "var(--pb-on-surface-muted)" }}>
                  {user.role.replace("_", " ")}
                </div>
              </div>
              <button
                onClick={logout}
                className="flex items-center gap-1 rounded-xl border px-2.5 py-2 text-xs font-medium hover:bg-neutral-50"
                style={{ borderColor: "var(--pb-border)" }}
                title="Sign Out"
              >
                <LogOut className="h-4 w-4" />
              </button>
            </div>
          ) : (
            <button
              onClick={() => setAuthModalOpen(true)}
              className="flex items-center gap-1.5 rounded-xl border px-3.5 py-2 text-xs font-semibold hover:bg-neutral-50 sm:text-sm"
              style={{ borderColor: "var(--pb-border)" }}
            >
              <UserIcon className="h-4 w-4" style={{ color: "var(--pb-primary)" }} />
              <span>Sign In</span>
            </button>
          )}

          <Link
            href="/cart"
            className="pb-btn-primary relative flex items-center gap-2 rounded-xl px-3.5 py-2 text-xs font-semibold sm:px-4 sm:text-sm"
          >
            <ShoppingBag className="h-4 w-4" />
            <span className="hidden sm:inline">Cart</span>
            <span
              className="flex h-5 min-w-5 items-center justify-center rounded-full px-1.5 text-[11px] font-bold text-white"
              style={{ backgroundColor: "var(--pb-secondary)" }}
            >
              {cartCount}
            </span>
          </Link>
        </div>
      </div>

      {/* Desktop Category Nav */}
      <nav className="hidden border-t lg:block" style={{ borderColor: "var(--pb-border)" }}>
        <div className="mx-auto flex max-w-7xl items-center justify-between px-6 py-2">
          <div className="flex items-center gap-6">
            {navItems.map((item) => {
              const active = pathname === item.href;
              return (
                <Link
                  key={item.href}
                  href={item.href}
                  className={`flex items-center gap-1.5 border-b-2 py-1 text-sm font-semibold transition ${
                    active
                      ? "border-[var(--pb-primary)] text-[var(--pb-primary)]"
                      : "border-transparent text-[var(--pb-on-surface-muted)] hover:text-[var(--pb-primary)]"
                  }`}
                >
                  {item.icon && <item.icon className="h-3.5 w-3.5" />}
                  {item.label}
                </Link>
              );
            })}
          </div>
          <div className="text-xs font-medium" style={{ color: "var(--pb-on-surface-muted)" }}>
            Distance-based delivery by verified local Madurai shops
          </div>
        </div>
      </nav>

      {/* Responsive Mobile Drawer */}
      {mobileOpen && (
        <div className="border-t bg-white px-4 pb-5 pt-3 lg:hidden" style={{ borderColor: "var(--pb-border)" }}>
          <form onSubmit={handleSearch} className="mb-3 flex overflow-hidden rounded-xl border" style={{ borderColor: "var(--pb-border)" }}>
            <input
              type="text"
              value={searchText}
              onChange={(e) => setSearchText(e.target.value)}
              placeholder="Search pet food, treats, toys..."
              className="flex-1 px-3 py-2 text-sm outline-none"
            />
            <button type="submit" className="pb-btn-primary px-4 text-xs font-semibold">
              Go
            </button>
          </form>

          <div className="mb-3 space-y-2">
            <label className="block text-[11px] font-bold uppercase" style={{ color: "var(--pb-on-surface-muted)" }}>
              Delivery Location (Exact Distance)
            </label>
            <button
              type="button"
              disabled={locatingGps}
              onClick={async () => {
                const res = await detectCurrentLocation();
                if (res) setMobileOpen(false);
              }}
              className="pb-btn-primary flex w-full items-center justify-center gap-2 rounded-lg px-3 py-2 text-xs font-bold"
            >
              {locatingGps ? (
                <>
                  <Loader2 className="h-3.5 w-3.5 animate-spin" /> Detecting GPS...
                </>
              ) : (
                <>
                  <LocateFixed className="h-3.5 w-3.5" /> Use My Current Location (GPS)
                </>
              )}
            </button>
            <select
              value={locality.isGps ? "__gps__" : locality.name}
              onChange={(e) => {
                const found = localities.find((l) => l.name === e.target.value);
                if (found) setLocality(found);
              }}
              className="w-full rounded-lg border bg-white px-3 py-2 text-sm"
              style={{ borderColor: "var(--pb-border)" }}
            >
              {locality.isGps && <option value="__gps__">GPS: {locality.name}</option>}
              {localities.map((l) => (
                <option key={l.name} value={l.name}>
                  {l.name}
                </option>
              ))}
            </select>
          </div>

          <div className="grid grid-cols-2 gap-2">
            {navItems.map((item) => (
              <Link
                key={item.href}
                href={item.href}
                onClick={() => setMobileOpen(false)}
                className="rounded-lg border px-3 py-2 text-sm font-semibold"
                style={{ borderColor: "var(--pb-border)", backgroundColor: "var(--pb-surface)" }}
              >
                {item.label}
              </Link>
            ))}
          </div>

          <div className="mt-3 flex gap-2 border-t pt-3" style={{ borderColor: "var(--pb-border)" }}>
            <a
              href={process.env.NEXT_PUBLIC_SHOP_PORTAL_URL || "http://localhost:3001"}
              target="_blank"
              rel="noreferrer"
              onClick={() => setMobileOpen(false)}
              className="flex flex-1 items-center justify-center gap-1.5 rounded-lg border py-2 text-xs font-semibold"
              style={{ borderColor: "var(--pb-border)" }}
            >
              <Store className="h-3.5 w-3.5" /> Sell on PawBazaar
            </a>
          </div>
        </div>
      )}
    </header>
  );
}
