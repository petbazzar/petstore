"use client";

import React from "react";
import { X } from "lucide-react";
import { RunningDog } from "./DogLoader";

// Bottom sheet — the mobile-native replacement for web modals.
export function Sheet({
  open,
  onClose,
  title,
  children,
}: {
  open: boolean;
  onClose: () => void;
  title?: string;
  children: React.ReactNode;
}) {
  if (!open) return null;
  return (
    <div className="fixed inset-0 z-50 flex flex-col justify-end" role="dialog" aria-modal="true">
      <button
        type="button"
        aria-label="Close"
        className="animate-fade-in absolute inset-0 bg-black/55"
        onClick={onClose}
      />
      <div
        className="animate-sheet-up relative max-h-[86dvh] overflow-y-auto rounded-t-3xl pb-[env(safe-area-inset-bottom)] shadow-2xl"
        style={{ backgroundColor: "var(--pb-surface-card)" }}
      >
        <div
          className="sticky top-0 z-10 flex items-center justify-between px-5 pb-2 pt-5"
          style={{ backgroundColor: "var(--pb-surface-card)" }}
        >
          <div className="absolute left-1/2 top-2 h-1 w-10 -translate-x-1/2 rounded-full bg-neutral-300/80" />
          <h3 className="text-base font-extrabold">{title}</h3>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close"
            className="rounded-full p-1.5 hover:bg-black/5"
          >
            <X className="h-5 w-5" />
          </button>
        </div>
        <div className="px-5 pb-8 pt-1">{children}</div>
      </div>
    </div>
  );
}

export function Chip({
  active,
  onClick,
  children,
}: {
  active?: boolean;
  onClick?: () => void;
  children: React.ReactNode;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      className={`shrink-0 whitespace-nowrap rounded-full border px-3.5 py-1.5 text-xs font-bold transition ${
        active ? "pb-btn-primary border-transparent" : "bg-transparent"
      }`}
      style={active ? undefined : { borderColor: "var(--pb-border)" }}
    >
      {children}
    </button>
  );
}

export function Skeleton({ className = "", style }: { className?: string; style?: React.CSSProperties }) {
  return (
    <div
      className={`animate-skeleton rounded-xl ${className}`}
      style={{ backgroundColor: "var(--pb-border)", ...style }}
    />
  );
}

export function ProductCardSkeleton() {
  return (
    <div className="pb-card overflow-hidden">
      <Skeleton className="aspect-square w-full rounded-none" />
      <div className="space-y-2 p-3">
        <Skeleton className="h-3.5 w-11/12" />
        <Skeleton className="h-3.5 w-2/3" />
        <Skeleton className="h-4 w-1/3" />
      </div>
    </div>
  );
}

export function RowSkeleton({ lines = 2 }: { lines?: number }) {
  return (
    <div className="pb-card flex gap-3 p-4">
      <Skeleton className="h-14 w-14 shrink-0 rounded-2xl" />
      <div className="flex-1 space-y-2 py-1">
        <Skeleton className="h-3.5 w-3/4" />
        {lines > 1 && <Skeleton className="h-3 w-1/2" />}
        {lines > 2 && <Skeleton className="h-3 w-1/3" />}
      </div>
    </div>
  );
}

export function Spinner({ label }: { label?: string }) {
  return (
    <div role="status" className="flex flex-col items-center justify-center gap-2 py-12 text-sm" style={{ color: "var(--pb-on-surface-muted)" }}>
      <RunningDog size={110} />
      <div>{label || "Fetching…"}</div>
    </div>
  );
}

export function EmptyState({
  icon,
  iconClassName = "h-14 w-14 rounded-2xl opacity-40",
  title,
  body,
  children,
}: {
  icon: React.ReactNode;
  iconClassName?: string;
  title: string;
  body?: string;
  children?: React.ReactNode;
}) {
  return (
    <div className="pb-card mx-4 my-8 p-8 text-center">
      <div className={`mx-auto flex items-center justify-center ${iconClassName}`}>{icon}</div>
      <h2 className="mt-3 text-lg font-extrabold">{title}</h2>
      {body && (
        <p className="mt-1.5 text-sm" style={{ color: "var(--pb-on-surface-muted)" }}>
          {body}
        </p>
      )}
      {children && <div className="mt-5 flex flex-col items-center gap-2">{children}</div>}
    </div>
  );
}

export function SectionHeader({ title, action }: { title: string; action?: React.ReactNode }) {
  return (
    <div className="mb-3 mt-6 flex items-center justify-between px-4">
      <h2 className="text-base font-extrabold tracking-tight">{title}</h2>
      {action}
    </div>
  );
}

export function RetryCard({ onRetry, message }: { onRetry: () => void; message?: string }) {
  return (
    <div className="pb-card mx-4 my-6 p-6 text-center">
      <p className="text-sm" style={{ color: "var(--pb-on-surface-muted)" }}>
        {message || "Couldn't load. Check your connection and retry."}
      </p>
      <button
        type="button"
        onClick={onRetry}
        className="pb-btn-primary mt-4 rounded-xl px-5 py-2.5 text-sm font-bold"
      >
        Retry
      </button>
    </div>
  );
}
