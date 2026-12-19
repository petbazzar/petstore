"use client";

import React from "react";
import { LocateFixed, Loader2, MapPin, X } from "lucide-react";
import { useApp } from "@/context/AppContext";

export function LocationModal() {
  const {
    locationModalOpen,
    setLocationModalOpen,
    locality,
    localities,
    setLocality,
    detectCurrentLocation,
    locatingGps,
  } = useApp();

  if (!locationModalOpen) return null;
  const canClose = Boolean(locality);

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4 backdrop-blur-sm">
      <div className="pb-card relative w-full max-w-md p-6 shadow-2xl">
        {canClose && (
          <button
            onClick={() => setLocationModalOpen(false)}
            className="absolute right-4 top-4 rounded-lg p-1.5 hover:bg-neutral-100"
            aria-label="Close"
          >
            <X className="h-4 w-4" />
          </button>
        )}

        <div
          className="mx-auto flex h-12 w-12 items-center justify-center rounded-full"
          style={{ backgroundColor: "var(--pb-primary-soft)", color: "var(--pb-primary)" }}
        >
          <MapPin className="h-6 w-6" />
        </div>
        <h2 className="mt-3 text-center text-lg font-extrabold">Set your delivery location</h2>
        <p className="mt-1 text-center text-xs" style={{ color: "var(--pb-on-surface-muted)" }}>
          Location is required to show nearby Madurai shops and exact distance-based delivery.
        </p>

        <button
          type="button"
          disabled={locatingGps}
          onClick={() => void detectCurrentLocation()}
          className="pb-btn-primary mt-5 flex w-full items-center justify-center gap-2 rounded-xl px-4 py-3 text-sm font-bold shadow-sm"
        >
          {locatingGps ? (
            <>
              <Loader2 className="h-4 w-4 animate-spin" /> Detecting your location...
            </>
          ) : (
            <>
              <LocateFixed className="h-4 w-4" /> Use My Current Location (GPS)
            </>
          )}
        </button>

        <div
          className="mt-4 px-1 text-[10px] font-bold uppercase tracking-wider"
          style={{ color: "var(--pb-on-surface-muted)" }}
        >
          Or pick a Madurai area
        </div>
        <div className="mt-1 max-h-56 overflow-y-auto">
          {localities.map((loc) => (
            <button
              key={loc.name}
              onClick={() => setLocality(loc)}
              className={`flex w-full items-center justify-between rounded-lg px-3 py-2.5 text-left text-sm transition ${
                loc.name === locality?.name && !locality?.isGps ? "font-bold" : "hover:bg-neutral-50"
              }`}
              style={
                loc.name === locality?.name && !locality?.isGps
                  ? { backgroundColor: "var(--pb-primary-soft)", color: "var(--pb-primary-soft-text)" }
                  : {}
              }
            >
              <span>{loc.name}</span>
              <MapPin className="h-3.5 w-3.5 opacity-40" />
            </button>
          ))}
          {localities.length === 0 && (
            <div className="px-3 py-4 text-center text-xs" style={{ color: "var(--pb-on-surface-muted)" }}>
              Loading delivery areas...
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

export function LocationGate({ message }: { message?: string }) {
  const { setLocationModalOpen, detectCurrentLocation, locatingGps } = useApp();

  return (
    <div className="pb-card mx-auto max-w-lg p-10 text-center">
      <MapPin className="mx-auto h-12 w-12 opacity-30" />
      <h1 className="mt-4 text-xl font-extrabold">Location needed</h1>
      <p className="mt-2 text-sm" style={{ color: "var(--pb-on-surface-muted)" }}>
        {message || "Set your delivery location to see nearby shops and exact delivery distance."}
      </p>
      <div className="mt-6 flex flex-col justify-center gap-2 sm:flex-row">
        <button
          type="button"
          disabled={locatingGps}
          onClick={() => void detectCurrentLocation()}
          className="pb-btn-primary inline-flex items-center justify-center gap-2 rounded-xl px-6 py-3 text-sm font-bold"
        >
          {locatingGps ? (
            <>
              <Loader2 className="h-4 w-4 animate-spin" /> Detecting...
            </>
          ) : (
            <>
              <LocateFixed className="h-4 w-4" /> Use Current Location
            </>
          )}
        </button>
        <button
          type="button"
          onClick={() => setLocationModalOpen(true)}
          className="rounded-xl border bg-white px-6 py-3 text-sm font-bold"
          style={{ borderColor: "var(--pb-border)" }}
        >
          Choose Area
        </button>
      </div>
    </div>
  );
}
