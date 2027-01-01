"use client";

import { ActionButton, ActionForm } from "@/components/ActionControls";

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
  ShieldCheck,
  Heart,
  Sparkles,
  Package,
  LogOut,
  ChevronDown,
  LocateFixed,
  Loader2,
  PlayCircle,
  Map,
  Store,
} from "lucide-react";
import { useApp } from "@/context/AppContext";
import { UyimoLogo } from "@/components/Logo";

export function StorefrontHeader() {
  const {
    user,
    logout,
    locality,
    detectCurrentLocation,
    locatingGps,
    openLocationModal,
    cartCount,
    setAuthModalOpen,
    shopSite,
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

  // On a shop subdomain, hide catalog sections the shop doesn't offer —
  // their site shows only their own world.
  const offers = shopSite?.offers;
  const servicesOffered = !shopSite || Boolean(offers && (offers.grooming || offers.hostel || offers.vet || offers.training || offers.mating));
  const productsOffered = !shopSite || (offers?.products ?? true);
  const navItems = [
    { href: "/", label: "Home" },
    { href: "/products", label: "Shop All" },
    { href: "/shops", label: "Shops", icon: Store },
    { href: "/pets", label: "Pet World", icon: PlayCircle },
    { href: "/services", label: "Services", icon: Sparkles },
    { href: "/my-pets", label: "My Pets", icon: Heart },
    { href: "/orders", label: "Orders", icon: Package },
  ].filter((item) => {
    if (item.href === "/shops") return !shopSite; // marketplace-only browse target
    if (item.href === "/products") return productsOffered;
    if (item.href === "/services") return servicesOffered;
    return true;
  });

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
              {shopSite
                ? `Welcome to ${shopSite.name}${shopSite.brand_tagline ? ` · ${shopSite.brand_tagline}` : ""}`
                : "Madurai Multi-Vendor Pet Marketplace · Cash on Delivery Available"}
            </span>
          </div>
        </div>
      </div>

      {/* Main header row */}
      <div className="mx-auto flex max-w-7xl items-center justify-between gap-3 px-4 py-3 sm:px-6">
        <div className="flex items-center gap-3">
          <ActionButton
            onClick={() => setMobileOpen(!mobileOpen)}
            className="rounded-lg border p-2 lg:hidden"
            style={{ borderColor: "var(--pb-border)" }}
            aria-label="Toggle Menu"
          >
            {mobileOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
          </ActionButton>

          <Link href="/" className="flex items-center gap-2.5">
            {shopSite ? (
              <>
                {shopSite.brand_logo_url ? (
                  // eslint-disable-next-line @next/next/no-img-element
                  <img
                    src={shopSite.brand_logo_url}
                    alt={shopSite.name}
                    className="h-12 w-12 rounded-full border-2 object-cover"
                    style={{ borderColor: "var(--pb-primary)" }}
                  />
                ) : (
                  <span
                    className="flex h-12 w-12 items-center justify-center rounded-full text-lg font-extrabold text-white"
                    style={{ backgroundColor: "var(--pb-primary)" }}
                  >
                    {shopSite.name.charAt(0).toUpperCase()}
                  </span>
                )}
                <span className="flex flex-col leading-tight">
                  <span className="max-w-[180px] truncate text-sm font-extrabold sm:text-base" style={{ color: "var(--pb-primary)" }}>
                    {shopSite.name}
                  </span>
                  <span className="hidden text-[10px] font-medium sm:block" style={{ color: "var(--pb-on-surface-muted)" }}>
                    Powered by UYIMO
                  </span>
                </span>
              </>
            ) : (
              <UyimoLogo />
            )}
          </Link>
        </div>

        {/* Location Selector */}
        <div className="relative hidden md:block">
          <ActionButton
            onClick={() => (locality ? setLocOpen(!locOpen) : openLocationModal("search"))}
            className="flex items-center gap-2 rounded-xl border px-3 py-2 text-left text-xs transition hover:border-[var(--pb-primary)]"
            style={{ borderColor: "var(--pb-border)", backgroundColor: "var(--pb-surface)" }}
          >
            <MapPin className="h-4 w-4 shrink-0" style={{ color: "var(--pb-secondary)" }} />
            <div className="leading-tight">
              <div className="flex items-center gap-1 text-[10px] font-medium" style={{ color: "var(--pb-on-surface-muted)" }}>
                <span>{locality ? (locality.isGps ? "GPS Location" : "Delivering to") : "Location needed"}</span>
                {locality?.isGps && (
                  <span className="rounded bg-green-100 px-1 text-[9px] font-bold text-green-800">EXACT KM</span>
                )}
              </div>
              <div className="flex items-center gap-1 font-semibold">
                <span className="max-w-[150px] truncate">{locality ? locality.name : "Set Location"}</span>
                <ChevronDown className="h-3.5 w-3.5" />
              </div>
            </div>
          </ActionButton>

          {locOpen && (
            <div
              className="pb-card absolute left-0 top-13 z-50 w-80 p-2.5 shadow-2xl"
              onMouseLeave={() => setLocOpen(false)}
            >
              <ActionButton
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
              </ActionButton>
              <div className="px-2 pb-1.5 pt-1 text-[10px] font-bold uppercase tracking-wider" style={{ color: "var(--pb-on-surface-muted)" }}>
                Or set an exact delivery point
              </div>
              <ActionButton
                onClick={() => {
                  setLocOpen(false);
                  openLocationModal("map");
                }}
                className="flex w-full items-center gap-2 rounded-lg px-3 py-2.5 text-left text-xs font-bold hover:bg-neutral-50"
              >
                <Map className="h-4 w-4 shrink-0" style={{ color: "var(--pb-primary)" }} />
                Pin exact point on map
              </ActionButton>
              <ActionButton
                onClick={() => {
                  setLocOpen(false);
                  openLocationModal("search");
                }}
                className="flex w-full items-center gap-2 rounded-lg px-3 py-2.5 text-left text-xs font-bold hover:bg-neutral-50"
              >
                <Search className="h-4 w-4 shrink-0" style={{ color: "var(--pb-primary)" }} />
                Search address or area
              </ActionButton>
            </div>
          )}
        </div>

        {/* Search Bar */}
        <ActionForm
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
          <ActionButton
            type="submit"
            className="pb-btn-primary px-5 py-2.5 text-sm font-semibold"
          >
            Search
          </ActionButton>
        </ActionForm>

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
              <ActionButton
                onClick={logout}
                className="flex items-center gap-1 rounded-xl border px-2.5 py-2 text-xs font-medium hover:bg-neutral-50"
                style={{ borderColor: "var(--pb-border)" }}
                title="Sign Out"
              >
                <LogOut className="h-4 w-4" />
              </ActionButton>
            </div>
          ) : (
            <ActionButton
              onClick={() => setAuthModalOpen(true)}
              className="flex items-center gap-1.5 rounded-xl border px-3.5 py-2 text-xs font-semibold hover:bg-neutral-50 sm:text-sm"
              style={{ borderColor: "var(--pb-border)" }}
            >
              <UserIcon className="h-4 w-4" style={{ color: "var(--pb-primary)" }} />
              <span>Sign In</span>
            </ActionButton>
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
          <ActionForm onSubmit={handleSearch} className="mb-3 flex overflow-hidden rounded-xl border" style={{ borderColor: "var(--pb-border)" }}>
            <input
              type="text"
              value={searchText}
              onChange={(e) => setSearchText(e.target.value)}
              placeholder="Search pet food, treats, toys..."
              className="flex-1 px-3 py-2 text-base outline-none"
            />
            <ActionButton type="submit" className="pb-btn-primary px-4 text-xs font-semibold">
              Go
            </ActionButton>
          </ActionForm>

          <div className="mb-3 space-y-2">
            <label className="block text-[11px] font-bold uppercase" style={{ color: "var(--pb-on-surface-muted)" }}>
              Delivery Location (Exact Distance)
            </label>
            {locality && (
              <div className="flex items-center gap-1.5 rounded-lg border px-3 py-2 text-xs font-semibold" style={{ borderColor: "var(--pb-border)", backgroundColor: "var(--pb-surface)" }}>
                <MapPin className="h-3.5 w-3.5 shrink-0" style={{ color: "var(--pb-secondary)" }} />
                <span className="truncate">{locality.name}</span>
              </div>
            )}
            <ActionButton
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
            </ActionButton>
            <div className="grid grid-cols-2 gap-2">
              <ActionButton
                type="button"
                onClick={() => {
                  setMobileOpen(false);
                  openLocationModal("map");
                }}
                className="inline-flex items-center justify-center gap-1.5 rounded-lg border bg-white px-3 py-2 text-xs font-bold"
                style={{ borderColor: "var(--pb-border)" }}
              >
                <Map className="h-3.5 w-3.5" style={{ color: "var(--pb-primary)" }} /> Pin on map
              </ActionButton>
              <ActionButton
                type="button"
                onClick={() => {
                  setMobileOpen(false);
                  openLocationModal("search");
                }}
                className="inline-flex items-center justify-center gap-1.5 rounded-lg border bg-white px-3 py-2 text-xs font-bold"
                style={{ borderColor: "var(--pb-border)" }}
              >
                <Search className="h-3.5 w-3.5" style={{ color: "var(--pb-primary)" }} /> Search address
              </ActionButton>
            </div>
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

        </div>
      )}
    </header>
  );
}
