"use client";

import React from "react";
import Link from "next/link";
import {
  ChevronRight,
  Heart,
  LogOut,
  MapPin,
  Package,
  PawPrint,
  Sparkles,
  User,
} from "lucide-react";
import { ActionButton } from "@/components/ActionControls";
import { useApp } from "@/context/AppContext";

const LINKS = [
  { href: "/m/orders", icon: Package, label: "My Orders", desc: "Track COD orders & item updates" },
  { href: "/m/my-pets", icon: PawPrint, label: "My Pets", desc: "Profiles & care reminders" },
  { href: "/m/pets?saved=1", icon: Heart, label: "Pet Shortlist", desc: "Pets you hearted in the feed" },
  { href: "/m/services", icon: Sparkles, label: "Service Bookings", desc: "Grooming, vet & hostel bookings" },
];

export default function MobileAccount() {
  const { user, authLoading, setAuthModalOpen, logout, locality, openLocationModal } = useApp();

  if (authLoading) return null;

  if (!user) {
    return (
      <div className="px-4 py-12">
        <div className="pb-card p-8 text-center">
          <div className="mx-auto flex h-16 w-16 items-center justify-center rounded-2xl" style={{ backgroundColor: "var(--pb-primary-soft)", color: "var(--pb-primary)" }}>
            <User className="h-8 w-8" />
          </div>
          <h1 className="mt-4 text-xl font-extrabold">Sign in to Uyimo</h1>
          <p className="mt-2 text-sm" style={{ color: "var(--pb-on-surface-muted)" }}>
            OTP login — no password needed. Track orders, shortlist pets, and check out faster.
          </p>
          <ActionButton onClick={() => setAuthModalOpen(true)} className="pb-btn-primary mt-6 w-full rounded-xl py-3.5 text-sm font-extrabold">
            Sign in with OTP
          </ActionButton>
        </div>
      </div>
    );
  }

  return (
    <div className="px-4 py-5 pb-8">
      {/* Profile card */}
      <div className="pb-card flex items-center gap-3.5 p-4">
        <div className="flex h-14 w-14 shrink-0 items-center justify-center rounded-2xl text-lg font-extrabold text-white" style={{ backgroundColor: "var(--pb-primary)" }}>
          {(user.full_name || "U").slice(0, 1).toUpperCase()}
        </div>
        <div className="min-w-0">
          <div className="truncate text-base font-extrabold">{user.full_name || "Uyimo Customer"}</div>
          <div className="truncate text-xs" style={{ color: "var(--pb-on-surface-muted)" }}>
            {user.verified_email || user.email}
            {user.phone ? ` · ${user.phone}` : ""}
          </div>
        </div>
      </div>

      {/* Location row */}
      <button
        type="button"
        onClick={() => openLocationModal("search")}
        className="pb-card mt-3 flex w-full items-center gap-3 p-4 text-left"
      >
        <MapPin className="h-5 w-5 shrink-0" style={{ color: "var(--pb-primary)" }} />
        <div className="min-w-0 flex-1">
          <div className="text-sm font-bold">Delivery location</div>
          <div className="truncate text-xs" style={{ color: "var(--pb-on-surface-muted)" }}>{locality?.name || "Not set"}</div>
        </div>
        <ChevronRight className="h-4 w-4 shrink-0 opacity-40" />
      </button>

      {/* Links */}
      <div className="mt-4 overflow-hidden rounded-2xl border" style={{ borderColor: "var(--pb-border)", backgroundColor: "var(--pb-surface-card)" }}>
        {LINKS.map(({ href, icon: Icon, label, desc }, i) => (
          <Link
            key={href}
            href={href}
            className={`flex items-center gap-3.5 p-4 ${i > 0 ? "border-t" : ""}`}
            style={{ borderColor: "var(--pb-border)" }}
          >
            <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl" style={{ backgroundColor: "var(--pb-primary-soft)", color: "var(--pb-primary)" }}>
              <Icon className="h-5 w-5" />
            </span>
            <div className="min-w-0 flex-1">
              <div className="text-sm font-bold">{label}</div>
              <div className="text-[11px]" style={{ color: "var(--pb-on-surface-muted)" }}>{desc}</div>
            </div>
            <ChevronRight className="h-4 w-4 shrink-0 opacity-40" />
          </Link>
        ))}
      </div>

      <ActionButton
        onClick={logout}
        className="mt-4 flex w-full items-center justify-center gap-2 rounded-2xl border py-3.5 text-sm font-bold text-red-600"
        style={{ borderColor: "var(--pb-border)" }}
      >
        <LogOut className="h-4 w-4" /> Sign out
      </ActionButton>

      <p className="mt-6 text-center text-[10px]" style={{ color: "var(--pb-on-surface-muted)" }}>
        Uyimo · Madurai multi-vendor pet care marketplace
      </p>
    </div>
  );
}
