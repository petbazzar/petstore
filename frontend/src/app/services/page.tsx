"use client";

import { ActionButton, ActionForm } from "@/components/ActionControls";

import React, { useEffect, useState } from "react";
import {
  MapPin,
  Phone,
  Star,
  CheckCircle2,
  Sparkles,
  Stethoscope,
  Home,
  Award,
  Map,
  List,
  Truck,
  Clock,
  ShieldCheck,
  Store,
  Calendar,
  X,
  LogIn,
  Heart,
} from "lucide-react";
import { StorefrontHeader } from "@/components/StorefrontHeader";
import { StorefrontFooter } from "@/components/StorefrontFooter";
import { LocationGate } from "@/components/LocationModal";
import { StorefrontLoadError } from "@/components/StorefrontLoadError";
import { apiFetch, formatINR } from "@/lib/api";
import { packagePriceLabel, resolvePriceBand } from "@/features/services/api";
import { useStorefrontRequest } from "@/lib/useStorefrontRequest";
import { useApp } from "@/context/AppContext";
import { ShopComingSoon } from "@/components/ShopComingSoon";

const SERVICE_TABS = [
  { key: "grooming", label: "Grooming", icon: Sparkles },
  { key: "hostel", label: "Pet Hostel", icon: Home },
  { key: "vet", label: "Vet Specialist", icon: Stethoscope },
  { key: "training", label: "Training", icon: Award },
  { key: "mating", label: "Mating", icon: Heart },
  { key: "all", label: "All Services", icon: CheckCircle2 },
];

export default function ServicesPage() {
  const { user, setAuthModalOpen, locality, showToast, shopSite } = useApp();
  const [selectedPet, setSelectedPet] = useState<string>("dogs");
  const [serviceType, setServiceType] = useState<string>("grooming");
  const [viewMode, setViewMode] = useState<"list" | "map">("list");
  const [selectedPkgByShop, setSelectedPkgByShop] = useState<Record<number, number>>({});
  const [pickupByShop, setPickupByShop] = useState<Record<number, boolean>>({});
  const [myBookings, setMyBookings] = useState<any[]>([]);
  const [bookingDraft, setBookingDraft] = useState<{
    shop: any;
    pkg: any;
    wantPickup: boolean;
    pickupFee: number;
    estimatedTotal: number;
  } | null>(null);
  const [confirmedBooking, setConfirmedBooking] = useState<any | null>(null);
  const [petName, setPetName] = useState("");
  const [petWeight, setPetWeight] = useState("");
  const [selectedAddons, setSelectedAddons] = useState<number[]>([]);
  const [bookingDate, setBookingDate] = useState(() => {
    const d = new Date();
    d.setDate(d.getDate() + 1);
    return d.toISOString().split("T")[0];
  });
  const [timeSlot, setTimeSlot] = useState("10:00 AM");
  const [customerPhone, setCustomerPhone] = useState("");
  const [customerAddress, setCustomerAddress] = useState("");
  const [bookingNotes, setBookingNotes] = useState("");
  const [submittingBooking, setSubmittingBooking] = useState(false);

  useEffect(() => {
    if (user) {
      setCustomerPhone(user.phone || "");
      apiFetch("/api/services/bookings/my")
        .then((res) => setMyBookings(res.bookings || []))
        .catch(() => {});
    } else {
      setMyBookings([]);
    }
  }, [user]);

  const handleStartBooking = (s: any, activePkg: any, wantPickup: boolean, pickupFee: number, estimatedTotal: number) => {
    if (!user) {
      showToast("Please sign in to book a service package");
      setAuthModalOpen(true);
      return;
    }
    if (!locality) return;
    setConfirmedBooking(null);
    setCustomerPhone(user.phone || "");
    setCustomerAddress(locality.name);
    setPetWeight("");
    setSelectedAddons([]);
    setBookingDraft({ shop: s, pkg: activePkg, wantPickup, pickupFee, estimatedTotal });
  };

  const handleConfirmBooking = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!bookingDraft || !locality) return;
    if (!customerPhone.trim()) {
      showToast("Please enter your contact phone number");
      return;
    }
    if (bookingDraft.wantPickup && !customerAddress.trim()) {
      showToast("Please enter your pickup address");
      return;
    }
    const addonPkgs = (bookingDraft.shop.packages || []).filter((p: any) => selectedAddons.includes(p.id));
    const needsWeight = bookingDraft.pkg.pricing_mode === "weight_band" || addonPkgs.some((p: any) => p.pricing_mode === "weight_band");
    const weightNum = Number(petWeight);
    if (needsWeight && (!petWeight || weightNum <= 0)) {
      showToast("Please enter your pet's weight — a selected service is priced by weight");
      return;
    }
    setSubmittingBooking(true);
    try {
      const res = await apiFetch("/api/services/bookings", {
        method: "POST",
        body: JSON.stringify({
          shop_id: bookingDraft.shop.shop_id,
          package_id: bookingDraft.pkg.id,
          addon_package_ids: selectedAddons,
          pet_type: activePetObj?.name || selectedPet,
          pet_name: petName,
          pet_weight_kg: needsWeight && weightNum > 0 ? weightNum : undefined,
          booking_date: bookingDate,
          time_slot: timeSlot,
          include_pickup_drop: bookingDraft.wantPickup,
          customer_phone: customerPhone,
          customer_address: customerAddress,
          lat: locality.lat,
          lng: locality.lng,
          notes: bookingNotes,
        }),
      });
      const created = res.booking;
      setConfirmedBooking(created);
      setMyBookings((prev) => [created, ...prev]);
      setPetName("");
      setBookingNotes("");
    } catch (err: any) {
      showToast(err?.message || "Could not complete booking");
    } finally {
      setSubmittingBooking(false);
    }
  };

  const { data, latestData, loading, failed, retry } = useStorefrontRequest(locality
    ? `/api/storefront/services?${new URLSearchParams({
      pet: selectedPet,
      service_type: serviceType,
      lat: String(locality.lat),
      lng: String(locality.lng),
    })}${shopSite ? `&shop_id=${shopSite.shop_id}` : ""}`
    : null);

  // Shop-mode: only the service types this shop actually offers are shown.
  const serviceTabs = shopSite?.offers
    ? SERVICE_TABS.filter((t) => t.key === "all" || shopSite.offers?.[t.key as keyof typeof shopSite.offers])
    : SERVICE_TABS;
  useEffect(() => {
    if (!serviceTabs.some((t) => t.key === serviceType)) setServiceType("all");
  }, [serviceTabs, serviceType]);

  useEffect(() => setSelectedPkgByShop({}), [data]);

  const petTypes: any[] = latestData?.pet_types || [];
  const services: any[] = data?.services || [];
  const activePetObj = petTypes.find((p) => p.slug === selectedPet);
  const petNameLabel = activePetObj?.name || selectedPet.replaceAll("-", " ");
  const serviceLabel = SERVICE_TABS.find((tab) => tab.key === serviceType)?.label;

  if (!locality) {
    return (
      <div className="min-h-screen flex flex-col">
        <StorefrontHeader />
        <main className="flex-1 px-4 py-12">
          <LocationGate message="Set your location to see nearby grooming, hostel, and vet services with exact pickup distance." />
        </main>
        <StorefrontFooter />
      </div>
    );
  }

  return (
    <div className="min-h-screen flex flex-col">
      <StorefrontHeader />

      <main className="mx-auto w-full max-w-7xl flex-1 px-4 py-8 sm:px-6">
        {/* Editorial Banner */}
        <div className="pb-card mb-8 overflow-hidden grid grid-cols-1 lg:grid-cols-12">
          <div className="flex flex-col justify-center p-7 sm:p-9 lg:col-span-7">
            <span
              className="inline-flex w-fit items-center gap-1.5 rounded-full px-3 py-1 text-xs font-bold"
              style={{ backgroundColor: "var(--pb-primary-soft)", color: "var(--pb-primary-soft-text)" }}
            >
              <ShieldCheck className="h-3.5 w-3.5" /> 100% Registered Uyimo Madurai Shops
            </span>
            <h1 className="mt-3 text-3xl font-extrabold tracking-tight sm:text-4xl">
              {shopSite ? `Pet care services by ${shopSite.name}` : "Choose your pet, compare verified care & exact prices."}
            </h1>
            <p className="mt-2 max-w-xl text-sm leading-relaxed" style={{ color: "var(--pb-on-surface-muted)" }}>
              {shopSite
                ? <>Book grooming, boarding &amp; vet care directly from your neighborhood shop — with exact per-km Pickup &amp; Drop pricing from <strong>{locality.name}</strong>.</>
                : <>Every Grooming studio, Pet Hostel, and Vet Specialist listed here is an onboarded Uyimo shop with live shop-set variants (Normal, Premium, AC Hostel) and exact per-km Pickup &amp; Drop pricing from <strong>{locality.name}</strong>.</>}
            </p>
          </div>
          <div className="h-56 lg:col-span-5 lg:h-auto">
            <img
              src="/images/services-grooming-banner.jpg"
              alt="Registered Madurai pet grooming and care studio"
              className="h-full w-full object-cover"
            />
          </div>
        </div>

        {/* STEP 1: SELECT YOUR PET FIRST */}
        {petTypes.length > 1 && <section className="mb-8">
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
                <ActionButton
                  key={pt.id}
                  onClick={() => setSelectedPet(pt.slug)}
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
                </ActionButton>
              );
            })}
          </div>
        </section>}

        {/* STEP 2: SERVICE CATEGORY + VIEW MODE */}
        <section className="mb-6 flex flex-wrap items-center justify-between gap-4">
          <div className="flex flex-wrap items-center gap-2">
            <span
              className="mr-1 flex h-6 w-6 items-center justify-center rounded-full text-xs font-bold text-white"
              style={{ backgroundColor: "var(--pb-secondary)" }}
            >
              {petTypes.length > 1 ? 2 : 1}
            </span>
            {serviceTabs.map((tab) => {
              const active = serviceType === tab.key;
              return (
                <ActionButton
                  key={tab.key}
                  onClick={() => setServiceType(tab.key)}
                  className={`inline-flex items-center gap-1.5 rounded-full border px-4 py-2 text-xs font-bold transition ${
                    active ? "text-white shadow-sm" : "bg-white hover:border-[var(--pb-primary)]"
                  }`}
                  style={
                    active
                      ? { backgroundColor: "var(--pb-primary)", borderColor: "var(--pb-primary)" }
                      : { borderColor: "var(--pb-border)" }
                  }
                >
                  <tab.icon className="h-3.5 w-3.5" />
                  {tab.label}
                </ActionButton>
              );
            })}
          </div>

          {services.length > 0 && <div className="inline-flex rounded-xl border bg-white p-1" style={{ borderColor: "var(--pb-border)" }}>
            <ActionButton
              onClick={() => setViewMode("list")}
              className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-bold ${
                viewMode === "list" ? "text-white" : ""
              }`}
              style={viewMode === "list" ? { backgroundColor: "var(--pb-primary)" } : {}}
            >
              <List className="h-3.5 w-3.5" /> List
            </ActionButton>
            <ActionButton
              onClick={() => setViewMode("map")}
              className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-bold ${
                viewMode === "map" ? "text-white" : ""
              }`}
              style={viewMode === "map" ? { backgroundColor: "var(--pb-primary)" } : {}}
            >
              <Map className="h-3.5 w-3.5" /> Map
            </ActionButton>
          </div>}
        </section>

        {/* Results summary */}
        {services.length > 0 && <div className="mb-5 flex flex-wrap items-center justify-between gap-2 text-sm">
          <div style={{ color: "var(--pb-on-surface-muted)" }}>
            Showing <strong className="text-[var(--pb-on-surface)]">{services.length}</strong>{" "}
            {services.length === 1 ? "shop" : "shops"} offering {serviceType === "all" ? "pet care" : serviceLabel} for{" "}
            <strong className="text-[var(--pb-on-surface)]">{petNameLabel}</strong> sorted by distance from{" "}
            <strong className="text-[var(--pb-on-surface)]">{locality.name}</strong>
          </div>
        </div>}

        {/* Registered Shop Service Cards */}
        {loading ? (
          <div role="status" className="grid grid-cols-1 gap-5 md:grid-cols-2">
            <span className="sr-only">Loading nearby services</span>
            {Array.from({ length: 4 }).map((_, i) => (
              <div key={i} className="pb-card h-80 animate-pulse bg-neutral-100" />
            ))}
          </div>
        ) : failed ? (
          <StorefrontLoadError title="We couldn't load nearby services" onRetry={retry} />
        ) : services.length === 0 && shopSite && serviceType === "all" ? (
          <ShopComingSoon what="services" />
        ) : services.length === 0 ? (
          <div className="pb-card p-12 text-center">
            <div role="status">
              <Store className="mx-auto h-10 w-10 opacity-40" />
              <h2 className="mt-3 text-lg font-extrabold">
                {serviceType === "all" ? `No pet care services found for ${petNameLabel}` : `No ${serviceLabel} services found for ${petNameLabel}`}
              </h2>
              <p className="mt-1 text-sm" style={{ color: "var(--pb-on-surface-muted)" }}>
                {serviceType !== "all"
                  ? "Try viewing all services to see other care options for your pet."
                  : petTypes.length > 1
                    ? "Choose a different pet type above, or check back later."
                    : "Please check back later as more services become available."}
              </p>
            </div>
            {serviceType !== "all" && <ActionButton
              type="button"
              onClick={() => setServiceType("all")}
              className="pb-btn-primary mt-5 rounded-xl px-5 py-2.5 text-sm font-bold"
            >
              Show All Services
            </ActionButton>}
          </div>
        ) : viewMode === "map" ? (
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
            <div className="pb-card overflow-hidden p-5 lg:col-span-7">
              <div className="mb-3 flex items-center justify-between">
                <h3 className="text-sm font-extrabold">Madurai Registered Service Map</h3>
                <span className="text-xs font-medium" style={{ color: "var(--pb-on-surface-muted)" }}>
                  Your point: {locality.name} ({locality.lat.toFixed(3)}, {locality.lng.toFixed(3)})
                </span>
              </div>
              <div
                className="relative h-96 w-full overflow-hidden rounded-2xl border p-4"
                style={{
                  borderColor: "var(--pb-border)",
                  background: "radial-gradient(circle at 45% 45%, #e8f3ee 0%, #f7f4ee 65%, #efeae0 100%)",
                }}
              >
                <div className="absolute left-1/2 top-1/2 -translate-x-1/2 -translate-y-1/2 rounded-full bg-blue-600 px-3 py-1 text-[11px] font-bold text-white shadow-lg">
                  You · {locality.name.split(",")[0]}
                </div>
                {services.map((s, idx) => {
                  const angle = (idx / Math.max(services.length, 1)) * Math.PI * 2;
                  const radius = 26 + Math.min(s.distance_km * 3, 18);
                  const top = 50 + Math.sin(angle) * radius;
                  const left = 50 + Math.cos(angle) * radius;
                  return (
                    <div
                      key={s.shop_id}
                      style={{ top: `${top}%`, left: `${left}%`, backgroundColor: "var(--pb-primary)" }}
                      className="absolute -translate-x-1/2 -translate-y-1/2 rounded-xl px-3 py-1.5 text-[11px] font-bold text-white shadow-lg"
                    >
                      {s.name} · {s.distance_km} km
                    </div>
                  );
                })}
              </div>
            </div>
            <div className="space-y-3 lg:col-span-5">
              {services.map((s) => (
                <div key={s.shop_id} className="pb-card p-4">
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <div className="text-sm font-extrabold">{s.name}</div>
                      <div className="text-xs" style={{ color: "var(--pb-on-surface-muted)" }}>
                        {s.locality} · <strong>{s.distance_km} km</strong>
                      </div>
                    </div>
                    <span className="text-xs font-extrabold" style={{ color: "var(--pb-primary)" }}>
                      {s.starting_price_inr != null ? `From ${formatINR(s.starting_price_inr)}` : "Price on request"}
                    </span>
                  </div>
                  <div className="mt-2 flex flex-wrap gap-1.5">
                    {s.packages.map((p: any) => (
                      <span key={p.id} className="rounded-lg bg-neutral-100 px-2 py-0.5 text-[11px] font-semibold">
                        {p.variant_name} · {packagePriceLabel(p)}
                      </span>
                    ))}
                  </div>
                </div>
              ))}
            </div>
          </div>
        ) : (
          <div className="grid grid-cols-1 gap-6 md:grid-cols-2">
            {services.map((s) => {
              const selectedPkgId = selectedPkgByShop[s.shop_id] || s.packages[0]?.id;
              const activePkg = s.packages.find((p: any) => p.id === selectedPkgId) || s.packages[0];
              const pkgAllowsPickup =
                activePkg &&
                ((activePkg.service_type === "grooming" && s.grooming_pickup_drop) ||
                  (activePkg.service_type === "hostel" && s.hostel_pickup_drop));
              const wantPickup = Boolean(pickupByShop[s.shop_id]) && pkgAllowsPickup;
              const pickupFee = wantPickup ? Math.round(s.distance_km * 2 * s.pickup_drop_per_km_inr) : 0;
              const estimatedTotal = Number(activePkg?.price_inr || 0) + pickupFee;

              return (
                <div key={s.shop_id} className="pb-card flex flex-col justify-between overflow-hidden p-5 sm:p-6">
                  <div>
                    {/* Shop Header */}
                    <div className="flex flex-wrap items-start justify-between gap-3">
                      <div>
                        <div className="flex flex-wrap items-center gap-2">
                          <span
                            className="inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-[11px] font-bold"
                            style={{ backgroundColor: "var(--pb-success-soft)", color: "var(--pb-success)" }}
                          >
                            <CheckCircle2 className="h-3 w-3" /> Registered Shop
                          </span>
                          <span className="inline-flex items-center gap-1 rounded-full bg-amber-50 px-2 py-0.5 text-[11px] font-bold text-amber-800">
                            <Star className="h-3 w-3 fill-amber-500 text-amber-500" /> {s.rating.toFixed(1)}
                          </span>
                        </div>
                        <h3 className="mt-2 text-lg font-extrabold">{s.name}</h3>
                        <div className="mt-0.5 flex flex-wrap items-center gap-2 text-xs" style={{ color: "var(--pb-on-surface-muted)" }}>
                          <span className="inline-flex items-center gap-1">
                            <MapPin className="h-3.5 w-3.5" style={{ color: "var(--pb-secondary)" }} />
                            {s.locality} · <strong className="text-[var(--pb-on-surface)]">{s.distance_km} km away</strong>
                          </span>
                        </div>
                      </div>
                      <div className="text-right">
                        <div className="text-[11px] font-semibold" style={{ color: "var(--pb-on-surface-muted)" }}>
                          {s.starting_price_inr != null ? "Starting from" : "Pricing"}
                        </div>
                        <div className="text-xl font-extrabold" style={{ color: "var(--pb-primary)" }}>
                          {s.starting_price_inr != null ? formatINR(s.starting_price_inr) : "On Request"}
                        </div>
                      </div>
                    </div>

                    {/* Vet Specialist Info if applicable */}
                    {s.offers_vet && s.vet_specialization && (
                      <div
                        className="mt-3 flex items-start gap-2 rounded-xl border px-3 py-2 text-xs"
                        style={{ borderColor: "var(--pb-border)", backgroundColor: "var(--pb-surface)" }}
                      >
                        <Stethoscope className="mt-0.5 h-4 w-4 shrink-0" style={{ color: "var(--pb-primary)" }} />
                        <div>
                          <div className="font-bold">In-House Vet Specialist</div>
                          <div style={{ color: "var(--pb-on-surface-muted)" }}>{s.vet_specialization}</div>
                        </div>
                      </div>
                    )}

                    {/* Shop-Owned Variants Selector (e.g. Normal vs Premium Grooming / Non-AC vs AC Hostel) */}
                    <div className="mt-4">
                      <div className="mb-2 text-[11px] font-bold uppercase tracking-wider" style={{ color: "var(--pb-on-surface-muted)" }}>
                        Select Package / Variant ({s.packages.length})
                      </div>
                      <div className="space-y-2">
                        {s.packages.map((pkg: any) => {
                          const isSelected = activePkg?.id === pkg.id;
                          return (
                            <ActionButton
                              key={pkg.id}
                              type="button"
                              onClick={() => setSelectedPkgByShop((prev) => ({ ...prev, [s.shop_id]: pkg.id }))}
                              className={`flex w-full items-start justify-between gap-3 rounded-xl border p-3 text-left transition ${
                                isSelected ? "border-2 shadow-sm" : "bg-white hover:border-[var(--pb-primary)]"
                              }`}
                              style={
                                isSelected
                                  ? { borderColor: "var(--pb-primary)", backgroundColor: "var(--pb-primary-soft)" }
                                  : { borderColor: "var(--pb-border)" }
                              }
                            >
                              <div>
                                <div className="flex flex-wrap items-center gap-1.5">
                                  <span className="text-sm font-extrabold">{pkg.variant_name}</span>
                                  <span className="rounded bg-white/80 px-1.5 py-0.5 text-[10px] font-bold uppercase text-neutral-600">
                                    {pkg.service_type}
                                  </span>
                                </div>
                                {pkg.description && (
                                  <p className="mt-0.5 text-xs" style={{ color: "var(--pb-on-surface-muted)" }}>
                                    {pkg.description}
                                  </p>
                                )}
                                {pkg.duration_label && (
                                  <div className="mt-1 inline-flex items-center gap-1 text-[11px] font-semibold opacity-75">
                                    <Clock className="h-3 w-3" /> {pkg.duration_label}
                                  </div>
                                )}
                              </div>
                              <div className="shrink-0 text-right">
                                <div className="text-base font-extrabold" style={{ color: "var(--pb-primary)" }}>
                                  {packagePriceLabel(pkg)}
                                </div>
                                {pkg.price_on_request && (
                                  <div className="mt-0.5 inline-flex items-center gap-1 rounded-full bg-amber-50 px-2 py-0.5 text-[10px] font-bold text-amber-800">
                                    <Phone className="h-2.5 w-2.5" /> Call shop or book to get price
                                  </div>
                                )}
                              </div>
                            </ActionButton>
                          );
                        })}
                      </div>
                    </div>

                    {/* Grooming & Hostel Pickup / Drop Per-Km Calculator */}
                    {pkgAllowsPickup && (
                      <div
                        className="mt-4 rounded-xl border p-3"
                        style={{ borderColor: "var(--pb-border)", backgroundColor: "var(--pb-surface)" }}
                      >
                        <label className="flex cursor-pointer items-center justify-between gap-3">
                          <div className="flex items-center gap-2">
                            <input
                              type="checkbox"
                              checked={wantPickup}
                              onChange={(e) =>
                                setPickupByShop((prev) => ({ ...prev, [s.shop_id]: e.target.checked }))
                              }
                              className="h-4 w-4 accent-[var(--pb-primary)]"
                            />
                            <div>
                              <div className="flex items-center gap-1.5 text-xs font-extrabold">
                                <Truck className="h-3.5 w-3.5" style={{ color: "var(--pb-secondary)" }} />
                                Add Doorstep Pickup &amp; Drop
                              </div>
                              <div className="text-[11px]" style={{ color: "var(--pb-on-surface-muted)" }}>
                                {formatINR(s.pickup_drop_per_km_inr)}/km × {s.distance_km} km × 2 (pickup + drop)
                              </div>
                            </div>
                          </div>
                          <span className="text-xs font-extrabold" style={{ color: "var(--pb-secondary)" }}>
                            +{formatINR(Math.round(s.distance_km * 2 * s.pickup_drop_per_km_inr))}
                          </span>
                        </label>
                      </div>
                    )}
                  </div>

                  {/* Action Footer */}
                  <div className="mt-5 flex flex-wrap items-center justify-between gap-3 border-t pt-4" style={{ borderColor: "var(--pb-border)" }}>
                    <div>
                      <div className="text-[11px] font-semibold" style={{ color: "var(--pb-on-surface-muted)" }}>
                        Estimated Total {wantPickup ? "(incl. Pickup & Drop)" : "(Walk-In)"}
                      </div>
                      <div className="text-lg font-extrabold" style={{ color: "var(--pb-primary)" }}>
                        {activePkg?.price_on_request
                          ? "On Request"
                          : activePkg?.pricing_mode === "weight_band"
                            ? `From ${formatINR(estimatedTotal)}`
                            : activePkg?.pricing_mode === "hourly"
                              ? `${formatINR(estimatedTotal)} / hr`
                              : formatINR(estimatedTotal)}
                      </div>
                    </div>
                    <div className="flex items-center gap-2">
                      {activePkg?.price_on_request ? (
                        user ? (
                          <span
                            className="inline-flex items-center gap-1.5 rounded-xl border bg-white px-3.5 py-2 text-xs font-extrabold"
                            style={{ borderColor: "var(--pb-border)", color: "var(--pb-primary)" }}
                          >
                            <Phone className="h-3.5 w-3.5" /> {s.phone}
                          </span>
                        ) : (
                          <button
                            type="button"
                            onClick={() => setAuthModalOpen(true)}
                            className="inline-flex items-center gap-1.5 rounded-xl border px-3.5 py-2 text-xs font-bold hover:bg-neutral-50"
                            style={{ borderColor: "var(--pb-border)" }}
                          >
                            <LogIn className="h-3.5 w-3.5" /> Sign in to view number
                          </button>
                        )
                      ) : (
                        <a
                          href={`tel:${s.phone}`}
                          className="inline-flex items-center gap-1.5 rounded-xl border px-3.5 py-2 text-xs font-bold hover:bg-neutral-50"
                          style={{ borderColor: "var(--pb-border)" }}
                        >
                          <Phone className="h-3.5 w-3.5" /> Call
                        </a>
                      )}
                      {(() => {
                        const existingBooking = myBookings.find(
                          (b) => b.shop_id === s.shop_id && b.package_id === activePkg?.id && b.status !== "cancelled"
                        );
                        if (existingBooking) {
                          return (
                            <ActionButton
                              type="button"
                              onClick={() => {
                                setBookingDraft({
                                  shop: s,
                                  pkg: activePkg,
                                  wantPickup: existingBooking.include_pickup_drop,
                                  pickupFee: Number(existingBooking.pickup_drop_fee_inr || 0),
                                  estimatedTotal: Number(existingBooking.total_inr || 0),
                                });
                                setConfirmedBooking(existingBooking);
                              }}
                              className="inline-flex items-center gap-1.5 rounded-xl px-4 py-2 text-xs font-bold text-white shadow-sm"
                              style={{ backgroundColor: "var(--pb-success)" }}
                            >
                              <CheckCircle2 className="h-3.5 w-3.5" /> Booked · {existingBooking.booking_number}
                            </ActionButton>
                          );
                        }
                        return (
                          <ActionButton
                            type="button"
                            onClick={() => handleStartBooking(s, activePkg, wantPickup, pickupFee, estimatedTotal)}
                            className="pb-btn-primary inline-flex items-center gap-1.5 rounded-xl px-4 py-2 text-xs font-bold"
                          >
                            {!user && <LogIn className="h-3.5 w-3.5" />}
                            {user
                              ? activePkg?.price_on_request
                                ? "Request Price / Book"
                                : "Book Selected Package"
                              : "Sign In to Book"}
                          </ActionButton>
                        );
                      })()}
                    </div>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </main>

      {/* Booking Confirmation Modal */}
      {bookingDraft && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4 backdrop-blur-xs">
          <div className="pb-card relative max-h-[calc(100dvh-2rem)] w-full max-w-lg overflow-y-auto p-6 shadow-2xl">
            <ActionButton
              type="button"
              onClick={() => {
                setBookingDraft(null);
                setConfirmedBooking(null);
              }}
              className="absolute right-4 top-4 rounded-lg p-1.5 hover:bg-neutral-100"
              aria-label="Close"
            >
              <X className="h-4 w-4" />
            </ActionButton>

            {confirmedBooking ? (
              <div className="text-center py-2">
                <div
                  className="mx-auto flex h-14 w-14 items-center justify-center rounded-full"
                  style={{ backgroundColor: "var(--pb-success-soft)", color: "var(--pb-success)" }}
                >
                  <CheckCircle2 className="h-8 w-8" />
                </div>
                <h2 className="mt-3 text-xl font-extrabold">Service Booking Requested</h2>
                <p className="mt-1 text-xs" style={{ color: "var(--pb-on-surface-muted)" }}>
                  Booking Reference: <strong className="text-[var(--pb-on-surface)]">{confirmedBooking.booking_number}</strong>
                </p>

                <div
                  className="mt-5 space-y-2 rounded-2xl border p-4 text-left text-xs"
                  style={{ borderColor: "var(--pb-border)", backgroundColor: "var(--pb-surface)" }}
                >
                  <div className="flex justify-between">
                    <span style={{ color: "var(--pb-on-surface-muted)" }}>Registered Shop</span>
                    <strong>{confirmedBooking.shop_name}</strong>
                  </div>
                  <div className="flex justify-between">
                    <span style={{ color: "var(--pb-on-surface-muted)" }}>Package</span>
                    <strong>{confirmedBooking.variant_name} ({confirmedBooking.pet_type})</strong>
                  </div>
                  <div className="flex justify-between">
                    <span style={{ color: "var(--pb-on-surface-muted)" }}>Schedule</span>
                    <strong>{confirmedBooking.booking_date} · {confirmedBooking.time_slot}</strong>
                  </div>
                  <div className="flex justify-between">
                    <span style={{ color: "var(--pb-on-surface-muted)" }}>Pickup &amp; Drop</span>
                    <strong>
                      {confirmedBooking.include_pickup_drop
                        ? `Included (${formatINR(confirmedBooking.pickup_drop_fee_inr)})`
                        : "Walk-In at Shop"}
                    </strong>
                  </div>
                  <div className="flex justify-between border-t pt-2 text-sm" style={{ borderColor: "var(--pb-border)" }}>
                    <span className="font-bold">Total (Pay at Shop / COD)</span>
                    <strong style={{ color: "var(--pb-primary)" }}>
                      {Number(confirmedBooking.total_inr) > 0 ? formatINR(confirmedBooking.total_inr) : "On Request — Pay at Shop"}
                    </strong>
                  </div>
                </div>

                <div className="mt-5 flex justify-end gap-2">
                  <ActionButton
                    type="button"
                    onClick={() => setConfirmedBooking(null)}
                    className="rounded-xl border px-4 py-2 text-xs font-bold hover:bg-neutral-50"
                    style={{ borderColor: "var(--pb-border)" }}
                  >
                    Book Another Slot
                  </ActionButton>
                  <ActionButton
                    type="button"
                    onClick={() => {
                      setBookingDraft(null);
                      setConfirmedBooking(null);
                    }}
                    className="pb-btn-primary rounded-xl px-5 py-2 text-xs font-bold"
                  >
                    Done
                  </ActionButton>
                </div>
              </div>
            ) : (
              <ActionForm onSubmit={handleConfirmBooking} className="space-y-4">
                <div>
                  <span
                    className="inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-[11px] font-bold"
                    style={{ backgroundColor: "var(--pb-primary-soft)", color: "var(--pb-primary)" }}
                  >
                    <Calendar className="h-3 w-3" /> Confirm Service Booking
                  </span>
                  <h2 className="mt-2 text-lg font-extrabold">{bookingDraft.shop.name}</h2>
                  <p className="text-xs" style={{ color: "var(--pb-on-surface-muted)" }}>
                    {bookingDraft.pkg.variant_name} · {activePetObj?.name || selectedPet} ·{" "}
                    {bookingDraft.wantPickup ? "Doorstep Pickup & Drop" : "Walk-In"}
                  </p>
                </div>

                <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                  <div>
                    <label className="mb-1 block text-xs font-bold">Pet Name (optional)</label>
                    <input
                      value={petName}
                      onChange={(e) => setPetName(e.target.value)}
                      placeholder="e.g. Bruno"
                      className="w-full rounded-xl border px-3 py-2 text-xs outline-none focus:border-[var(--pb-primary)]"
                      style={{ borderColor: "var(--pb-border)" }}
                    />
                  </div>
                  {(bookingDraft.pkg.pricing_mode === "weight_band" ||
                    (bookingDraft.shop.packages || []).some((p: any) => selectedAddons.includes(p.id) && p.pricing_mode === "weight_band")) && (
                    <div>
                      <label className="mb-1 block text-xs font-bold">Pet Weight (kg) *</label>
                      <input
                        required
                        type="number"
                        min="0.5"
                        step="0.1"
                        value={petWeight}
                        onChange={(e) => setPetWeight(e.target.value)}
                        placeholder="e.g. 12"
                        className="w-full rounded-xl border px-3 py-2 text-xs outline-none focus:border-[var(--pb-primary)]"
                        style={{ borderColor: "var(--pb-border)" }}
                      />
                      <div className="mt-1 text-[11px] font-semibold" style={{ color: "var(--pb-on-surface-muted)" }}>
                        {Number(petWeight) > 0 && resolvePriceBand(bookingDraft.pkg.price_bands, Number(petWeight))
                          ? `${resolvePriceBand(bookingDraft.pkg.price_bands, Number(petWeight))!.label} — ${formatINR(resolvePriceBand(bookingDraft.pkg.price_bands, Number(petWeight))!.price_inr)}`
                          : "Priced by your pet's weight category"}
                      </div>
                    </div>
                  )}
                  <div>
                    <label className="mb-1 block text-xs font-bold">Contact Phone *</label>
                    <input
                      required
                      value={customerPhone}
                      onChange={(e) => setCustomerPhone(e.target.value)}
                      placeholder="+91 98421 00000"
                      className="w-full rounded-xl border px-3 py-2 text-xs outline-none focus:border-[var(--pb-primary)]"
                      style={{ borderColor: "var(--pb-border)" }}
                    />
                  </div>
                  <div>
                    <label className="mb-1 block text-xs font-bold">Preferred Date *</label>
                    <input
                      required
                      type="date"
                      value={bookingDate}
                      onChange={(e) => setBookingDate(e.target.value)}
                      className="w-full rounded-xl border px-3 py-2 text-xs outline-none focus:border-[var(--pb-primary)]"
                      style={{ borderColor: "var(--pb-border)" }}
                    />
                  </div>
                  <div>
                    <label className="mb-1 block text-xs font-bold">Time Slot *</label>
                    <select
                      value={timeSlot}
                      onChange={(e) => setTimeSlot(e.target.value)}
                      className="w-full rounded-xl border px-3 py-2 text-xs outline-none focus:border-[var(--pb-primary)]"
                      style={{ borderColor: "var(--pb-border)" }}
                    >
                      <option value="10:00 AM">10:00 AM</option>
                      <option value="12:00 PM">12:00 PM</option>
                      <option value="03:00 PM">03:00 PM</option>
                      <option value="05:00 PM">05:00 PM</option>
                    </select>
                  </div>
                </div>

                {bookingDraft.wantPickup && (
                  <div>
                    <label className="mb-1 block text-xs font-bold">Pickup &amp; Drop Address *</label>
                    <input
                      required
                      value={customerAddress}
                      onChange={(e) => setCustomerAddress(e.target.value)}
                      placeholder="Full address for pet pickup"
                      className="w-full rounded-xl border px-3 py-2 text-xs outline-none focus:border-[var(--pb-primary)]"
                      style={{ borderColor: "var(--pb-border)" }}
                    />
                  </div>
                )}

                {(bookingDraft.shop.packages || []).filter((p: any) => p.id !== bookingDraft.pkg.id).length > 0 && (
                  <div>
                    <label className="mb-1.5 block text-xs font-bold">Add extra services to this visit (optional)</label>
                    <div className="grid grid-cols-1 gap-1.5 sm:grid-cols-2">
                      {(bookingDraft.shop.packages || [])
                        .filter((p: any) => p.id !== bookingDraft.pkg.id)
                        .map((p: any) => {
                          const checked = selectedAddons.includes(p.id);
                          const band = checked && p.pricing_mode === "weight_band" && Number(petWeight) > 0
                            ? resolvePriceBand(p.price_bands, Number(petWeight))
                            : null;
                          return (
                            <label
                              key={p.id}
                              className={`flex cursor-pointer items-center justify-between gap-2 rounded-xl border px-3 py-2 text-xs font-semibold transition ${checked ? "border-2" : ""}`}
                              style={{ borderColor: checked ? "var(--pb-primary)" : "var(--pb-border)", backgroundColor: checked ? "var(--pb-primary-soft)" : "white" }}
                            >
                              <span className="flex items-center gap-2">
                                <input
                                  type="checkbox"
                                  checked={checked}
                                  onChange={(e) =>
                                    setSelectedAddons((prev) =>
                                      e.target.checked ? [...prev, p.id] : prev.filter((id) => id !== p.id)
                                    )
                                  }
                                />
                                {p.variant_name}
                              </span>
                              <span className="shrink-0 font-extrabold" style={{ color: "var(--pb-primary)" }}>
                                {band ? formatINR(band.price_inr) : packagePriceLabel(p)}
                              </span>
                            </label>
                          );
                        })}
                    </div>
                  </div>
                )}

                <div>
                  <label className="mb-1 block text-xs font-bold">Special Instructions (optional)</label>
                  <input
                    value={bookingNotes}
                    onChange={(e) => setBookingNotes(e.target.value)}
                    placeholder="Breed, allergies, vaccination notes..."
                    className="w-full rounded-xl border px-3 py-2 text-xs outline-none focus:border-[var(--pb-primary)]"
                    style={{ borderColor: "var(--pb-border)" }}
                  />
                </div>

                <div
                  className="rounded-xl border p-3 text-xs space-y-1"
                  style={{ borderColor: "var(--pb-border)", backgroundColor: "var(--pb-surface)" }}
                >
                  {(() => {
                    const band =
                      bookingDraft.pkg.pricing_mode === "weight_band" && Number(petWeight) > 0
                        ? resolvePriceBand(bookingDraft.pkg.price_bands, Number(petWeight))
                        : null;
                    const pkgPrice = band ? band.price_inr : Number(bookingDraft.pkg.price_inr || 0);
                    const addonRows = (bookingDraft.shop.packages || [])
                      .filter((p: any) => selectedAddons.includes(p.id))
                      .map((p: any) => {
                        const ab = p.pricing_mode === "weight_band" && Number(petWeight) > 0
                          ? resolvePriceBand(p.price_bands, Number(petWeight))
                          : null;
                        return { pkg: p, band: ab, price: ab ? ab.price_inr : Number(p.price_inr || 0) };
                      });
                    const addonsTotal = addonRows.reduce((s: number, r: any) => s + r.price, 0);
                    const displayTotal = pkgPrice + addonsTotal + (bookingDraft.wantPickup ? bookingDraft.pickupFee : 0);
                    return (
                      <>
                        <div className="flex justify-between">
                          <span>Package ({bookingDraft.pkg.variant_name})</span>
                          <strong>
                            {bookingDraft.pkg.price_on_request
                              ? "On Request"
                              : band
                                ? `${formatINR(band.price_inr)} · ${band.label}`
                                : bookingDraft.pkg.pricing_mode === "weight_band"
                                  ? `From ${formatINR(pkgPrice)}`
                                  : bookingDraft.pkg.pricing_mode === "hourly"
                                    ? `${formatINR(pkgPrice)} / hr`
                                    : formatINR(pkgPrice)}
                          </strong>
                        </div>
                        {addonRows.map((r: any) => (
                          <div key={r.pkg.id} className="flex justify-between">
                            <span>+ {r.pkg.variant_name}</span>
                            <strong>{r.band ? `${formatINR(r.band.price_inr)} · ${r.band.label}` : packagePriceLabel(r.pkg)}</strong>
                          </div>
                        ))}
                        {bookingDraft.wantPickup && (
                          <div className="flex justify-between">
                            <span>Round-Trip Pickup &amp; Drop ({bookingDraft.shop.distance_km} km × 2)</span>
                            <strong>{formatINR(bookingDraft.pickupFee)}</strong>
                          </div>
                        )}
                        <div className="flex justify-between border-t pt-1.5 text-sm font-extrabold" style={{ borderColor: "var(--pb-border)" }}>
                          <span>Estimated Total (Pay at Shop / COD)</span>
                          <span style={{ color: "var(--pb-primary)" }}>
                            {bookingDraft.pkg.price_on_request && !bookingDraft.wantPickup
                              ? "On Request — shop will confirm price"
                              : bookingDraft.pkg.pricing_mode === "weight_band" && !band
                                ? `From ${formatINR(displayTotal)} — enter pet weight`
                                : bookingDraft.pkg.pricing_mode === "hourly"
                                  ? `${formatINR(displayTotal)} / hr`
                                  : formatINR(displayTotal)}
                          </span>
                        </div>
                      </>
                    );
                  })()}
                </div>

                <div className="flex justify-end gap-2 pt-1">
                  <ActionButton
                    type="button"
                    onClick={() => setBookingDraft(null)}
                    className="rounded-xl border px-4 py-2 text-xs font-bold hover:bg-neutral-50"
                    style={{ borderColor: "var(--pb-border)" }}
                  >
                    Cancel
                  </ActionButton>
                  <ActionButton
                    type="submit"
                    disabled={submittingBooking}
                    className="pb-btn-primary rounded-xl px-5 py-2 text-xs font-bold disabled:opacity-60"
                  >
                    {submittingBooking ? "Confirming..." : "Confirm Booking"}
                  </ActionButton>
                </div>
              </ActionForm>
            )}
          </div>
        </div>
      )}

      <StorefrontFooter />
    </div>
  );
}
