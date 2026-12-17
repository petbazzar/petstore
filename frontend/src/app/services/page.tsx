"use client";

import React, { useEffect, useState } from "react";
import {
  MapPin,
  Phone,
  Clock,
  Star,
  CheckCircle2,
  Sparkles,
  Stethoscope,
  Home,
  Award,
  Map,
  List,
} from "lucide-react";
import { StorefrontHeader } from "@/components/StorefrontHeader";
import { StorefrontFooter } from "@/components/StorefrontFooter";
import { apiFetch, formatINR } from "@/lib/api";
import { useApp } from "@/context/AppContext";

const SERVICE_TABS = [
  { key: "grooming", label: "Grooming", icon: Sparkles },
  { key: "veterinary", label: "Vet Clinics", icon: Stethoscope },
  { key: "boarding", label: "Boarding", icon: Home },
  { key: "training", label: "Training", icon: Award },
  { key: "all", label: "All Services", icon: CheckCircle2 },
];

export default function ServicesPage() {
  const { locality, showToast } = useApp();
  const [petTypes, setPetTypes] = useState<any[]>([]);
  const [selectedPet, setSelectedPet] = useState<string>("dogs");
  const [serviceType, setServiceType] = useState<string>("grooming");
  const [viewMode, setViewMode] = useState<"list" | "map">("list");
  const [services, setServices] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setLoading(true);
    const params = new URLSearchParams({
      pet: selectedPet,
      service_type: serviceType,
      lat: String(locality.lat),
      lng: String(locality.lng),
    });
    apiFetch(`/api/storefront/services?${params.toString()}`)
      .then((res) => {
        setServices(res.services || []);
        if (res.pet_types?.length) setPetTypes(res.pet_types);
      })
      .catch(console.error)
      .finally(() => setLoading(false));
  }, [selectedPet, serviceType, locality]);

  const activePetObj = petTypes.find((p) => p.slug === selectedPet);

  return (
    <div className="min-h-screen flex flex-col">
      <StorefrontHeader />

      <main className="mx-auto w-full max-w-7xl flex-1 px-4 py-8 sm:px-6">
        {/* Clean Editorial Banner */}
        <div className="pb-card mb-8 overflow-hidden grid grid-cols-1 lg:grid-cols-12">
          <div className="flex flex-col justify-center p-7 sm:p-9 lg:col-span-7">
            <span
              className="w-fit rounded-full px-3 py-1 text-xs font-bold"
              style={{ backgroundColor: "var(--pb-primary-soft)", color: "var(--pb-primary-soft-text)" }}
            >
              Pet-First Services Directory &middot; Madurai
            </span>
            <h1 className="mt-3 text-3xl font-extrabold tracking-tight sm:text-4xl">
              Choose your pet, discover trusted care nearby.
            </h1>
            <p className="mt-2 max-w-xl text-sm leading-relaxed" style={{ color: "var(--pb-on-surface-muted)" }}>
              Select your pet below to immediately view verified Madurai grooming studios, 24/7 veterinary hospitals, boarding hostels, and trainers tailored to them.
            </p>
          </div>
          <div className="h-56 lg:col-span-5 lg:h-auto">
            <img
              src="/images/services-grooming-banner.jpg"
              alt="Modern pet grooming salon"
              className="h-full w-full object-cover"
            />
          </div>
        </div>

        {/* STEP 1: SELECT YOUR PET FIRST */}
        <section className="mb-8">
          <div className="mb-3 flex items-center gap-2">
            <span
              className="flex h-6 w-6 items-center justify-center rounded-full text-xs font-bold text-white"
              style={{ backgroundColor: "var(--pb-primary)" }}
            >
              1
            </span>
            <h2 className="text-base font-extrabold">Select Your Pet</h2>
          </div>

          <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-5">
            {petTypes.map((pt) => {
              const active = selectedPet === pt.slug;
              return (
                <button
                  key={pt.id}
                  onClick={() => {
                    setSelectedPet(pt.slug);
                    setServiceType("grooming");
                  }}
                  className={`flex items-center gap-3 rounded-2xl border p-3 text-left transition ${
                    active ? "border-2 shadow-md" : "bg-white hover:border-[var(--pb-primary)]"
                  }`}
                  style={
                    active
                      ? {
                          borderColor: "var(--pb-primary)",
                          backgroundColor: "var(--pb-primary-soft)",
                        }
                      : { borderColor: "var(--pb-border)" }
                  }
                >
                  <img
                    src={pt.image_url}
                    alt={pt.name}
                    className="h-12 w-12 shrink-0 rounded-xl object-cover"
                  />
                  <div>
                    <div className="text-sm font-bold">{pt.name}</div>
                    <div className="text-[11px]" style={{ color: "var(--pb-on-surface-muted)" }}>
                      {active ? "Selected" : "Tap to filter"}
                    </div>
                  </div>
                </button>
              );
            })}
          </div>
        </section>

        {/* STEP 2: GROOMING & CARE CATEGORY FILTER + MAP/LIST TOGGLE */}
        <section className="mb-6 flex flex-wrap items-center justify-between gap-4">
          <div className="flex flex-wrap items-center gap-2">
            <span
              className="mr-1 flex h-6 w-6 items-center justify-center rounded-full text-xs font-bold text-white"
              style={{ backgroundColor: "var(--pb-secondary)" }}
            >
              2
            </span>
            {SERVICE_TABS.map((tab) => {
              const active = serviceType === tab.key;
              return (
                <button
                  key={tab.key}
                  onClick={() => setServiceType(tab.key)}
                  className={`inline-flex items-center gap-1.5 rounded-xl border px-4 py-2 text-xs font-bold transition sm:text-sm ${
                    active ? "text-white shadow-sm" : "bg-white hover:border-[var(--pb-primary)]"
                  }`}
                  style={
                    active
                      ? { backgroundColor: "var(--pb-primary)", borderColor: "var(--pb-primary)" }
                      : { borderColor: "var(--pb-border)" }
                  }
                >
                  <tab.icon className="h-4 w-4" />
                  {tab.label}
                </button>
              );
            })}
          </div>

          <div className="inline-flex rounded-xl border bg-white p-1" style={{ borderColor: "var(--pb-border)" }}>
            <button
              onClick={() => setViewMode("list")}
              className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-bold ${
                viewMode === "list" ? "text-white" : ""
              }`}
              style={viewMode === "list" ? { backgroundColor: "var(--pb-primary)" } : {}}
            >
              <List className="h-3.5 w-3.5" /> List
            </button>
            <button
              onClick={() => setViewMode("map")}
              className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-bold ${
                viewMode === "map" ? "text-white" : ""
              }`}
              style={viewMode === "map" ? { backgroundColor: "var(--pb-primary)" } : {}}
            >
              <Map className="h-3.5 w-3.5" /> Map
            </button>
          </div>
        </section>

        {/* RESULTS */}
        {loading ? (
          <div className="grid grid-cols-1 gap-5 md:grid-cols-2">
            {[1, 2].map((n) => (
              <div key={n} className="h-56 animate-pulse rounded-2xl bg-neutral-200/70" />
            ))}
          </div>
        ) : services.length === 0 ? (
          <div className="pb-card p-10 text-center">
            <h3 className="text-lg font-bold">
              No {serviceType} providers listed yet for {activePetObj?.name || selectedPet}
            </h3>
            <p className="mt-1 text-sm" style={{ color: "var(--pb-on-surface-muted)" }}>
              Try switching to Veterinary Clinics or All Services for {activePetObj?.name || selectedPet}.
            </p>
            <button
              onClick={() => setServiceType("all")}
              className="pb-btn-primary mt-4 rounded-xl px-5 py-2 text-sm font-bold"
            >
              Show All Services for {activePetObj?.name || selectedPet}
            </button>
          </div>
        ) : viewMode === "map" ? (
          <div className="pb-card p-6">
            <div className="mb-4 flex items-center justify-between">
              <div className="text-sm font-bold">
                Madurai Service Pins near {locality.name} ({services.length} providers)
              </div>
              <span className="text-xs" style={{ color: "var(--pb-on-surface-muted)" }}>
                Sorted by shortest road distance
              </span>
            </div>
            <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
              {services.map((sv) => (
                <div key={sv.id} className="flex items-start gap-4 rounded-2xl border p-4" style={{ borderColor: "var(--pb-border)", backgroundColor: "var(--pb-surface)" }}>
                  <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl text-white font-bold" style={{ backgroundColor: "var(--pb-primary)" }}>
                    <MapPin className="h-5 w-5" />
                  </div>
                  <div className="flex-1">
                    <div className="flex items-center justify-between">
                      <h3 className="text-sm font-bold">{sv.name}</h3>
                      <span className="text-xs font-bold" style={{ color: "var(--pb-secondary)" }}>
                        {sv.distance_km} km
                      </span>
                    </div>
                    <p className="mt-0.5 text-xs" style={{ color: "var(--pb-on-surface-muted)" }}>
                      {sv.address}, {sv.locality} ({sv.pincode})
                    </p>
                    <p className="mt-1 text-xs font-semibold">
                      Coords: {sv.latitude.toFixed(4)}, {sv.longitude.toFixed(4)} &middot; {sv.phone}
                    </p>
                  </div>
                </div>
              ))}
            </div>
          </div>
        ) : (
          <div className="grid grid-cols-1 gap-6 md:grid-cols-2">
            {services.map((sv) => (
              <div key={sv.id} className="pb-card overflow-hidden flex flex-col">
                <div className="relative h-48 overflow-hidden">
                  <img src={sv.image_url} alt={sv.name} className="h-full w-full object-cover" />
                  <span
                    className="absolute left-3 top-3 rounded-full px-3 py-1 text-xs font-bold capitalize text-white shadow"
                    style={{ backgroundColor: "var(--pb-primary)" }}
                  >
                    {sv.service_type}
                  </span>
                  <span className="absolute right-3 top-3 inline-flex items-center gap-1 rounded-full bg-white/95 px-2.5 py-1 text-xs font-bold shadow">
                    <Star className="h-3.5 w-3.5 fill-amber-400 text-amber-400" />
                    {sv.rating} ({sv.review_count})
                  </span>
                </div>

                <div className="flex flex-1 flex-col p-5">
                  <div className="flex items-start justify-between gap-2">
                    <h3 className="text-lg font-extrabold">{sv.name}</h3>
                    <span className="shrink-0 rounded-lg px-2.5 py-1 text-xs font-bold" style={{ backgroundColor: "var(--pb-secondary-soft)", color: "var(--pb-secondary-soft-text)" }}>
                      {sv.distance_km} km
                    </span>
                  </div>

                  <p className="mt-1.5 text-sm leading-relaxed" style={{ color: "var(--pb-on-surface-muted)" }}>
                    {sv.description}
                  </p>

                  {/* Packages */}
                  {(sv.packages_json || []).length > 0 && (
                    <div className="mt-4 flex flex-wrap gap-2">
                      {sv.packages_json.map((pkg: any) => (
                        <span
                          key={pkg.name}
                          className="rounded-lg border px-2.5 py-1 text-xs font-semibold"
                          style={{ borderColor: "var(--pb-border)", backgroundColor: "var(--pb-surface)" }}
                        >
                          {pkg.name}: <strong>{formatINR(pkg.price)}</strong>
                        </span>
                      ))}
                    </div>
                  )}

                  <div className="mt-4 space-y-1.5 border-t pt-4 text-xs" style={{ borderColor: "var(--pb-border)", color: "var(--pb-on-surface-muted)" }}>
                    <div className="flex items-center gap-1.5">
                      <MapPin className="h-3.5 w-3.5 shrink-0" /> {sv.address}, {sv.locality}, Madurai
                    </div>
                    <div className="flex items-center gap-1.5">
                      <Clock className="h-3.5 w-3.5 shrink-0" /> {sv.open_hours}
                    </div>
                  </div>

                  <div className="mt-5 flex items-center justify-between gap-3">
                    <div>
                      <div className="text-[11px]" style={{ color: "var(--pb-on-surface-muted)" }}>Starting from</div>
                      <div className="text-lg font-extrabold">{formatINR(sv.starting_price_inr)}</div>
                    </div>
                    <button
                      onClick={() => showToast(`Callback requested with ${sv.name} (${sv.phone})`)}
                      className="pb-btn-primary inline-flex items-center gap-1.5 rounded-xl px-4 py-2.5 text-xs font-bold"
                    >
                      <Phone className="h-3.5 w-3.5" /> Call / Request Slot
                    </button>
                  </div>
                </div>
              </div>
            ))}
          </div>
        )}
      </main>

      <StorefrontFooter />
    </div>
  );
}
