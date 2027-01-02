"use client";

import React, { useEffect, useState } from "react";
import {
  CalendarDays,
  CheckCircle2,
  MapPin,
  Phone,
  Sparkles,
  Star,
  Truck,
} from "lucide-react";
import { LocationGate } from "@/components/LocationModal";
import { ActionButton, ActionForm } from "@/components/ActionControls";
import { Chip, EmptyState, RetryCard, RowSkeleton, Sheet } from "@/components/mobile/ui";
import { ShopComingSoon } from "@/components/ShopComingSoon";
import { useServices } from "@/features/storefront/hooks";
import { bookService, getMyBookings, packagePriceLabel, resolvePriceBand, type ServicePackage, type ServiceShop } from "@/features/services/api";
import { formatINR } from "@/lib/api";
import { useApp } from "@/context/AppContext";

const TIME_SLOTS = ["10:00 AM", "12:00 PM", "03:00 PM", "05:00 PM"];
const SERVICE_TYPES = [
  { key: "", label: "All" },
  { key: "grooming", label: "Grooming" },
  { key: "vet", label: "Vet" },
  { key: "hostel", label: "Hostel" },
  { key: "training", label: "Training" },
];

export default function MobileServices() {
  const { locality, user, setAuthModalOpen, showToast, shopSite } = useApp();
  const [serviceType, setServiceType] = useState("");
  const [bookingShop, setBookingShop] = useState<ServiceShop | null>(null);
  const [bookingPkg, setBookingPkg] = useState<ServicePackage | null>(null);
  const [wantPickup, setWantPickup] = useState(false);
  const [petName, setPetName] = useState("");
  const [petType, setPetType] = useState("");
  const [petWeight, setPetWeight] = useState("");
  const [selectedAddons, setSelectedAddons] = useState<number[]>([]);
  const [bookingDate, setBookingDate] = useState("");
  const [timeSlot, setTimeSlot] = useState(TIME_SLOTS[0]);
  const [customerPhone, setCustomerPhone] = useState("");
  const [customerAddress, setCustomerAddress] = useState("");
  const [bookingNotes, setBookingNotes] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [confirmedBooking, setConfirmedBooking] = useState<any | null>(null);
  const [myBookings, setMyBookings] = useState<any[]>([]);

  const { data, loading, failed, retry } = useServices(serviceType, locality);

  // In shop mode, only offer the service types the shop actually runs.
  const serviceTypes = shopSite?.offers
    ? SERVICE_TYPES.filter((t) => !t.key || shopSite.offers![t.key as keyof typeof shopSite.offers])
    : SERVICE_TYPES;
  useEffect(() => {
    if (!serviceTypes.some((t) => t.key === serviceType)) setServiceType("");
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [shopSite]);

  useEffect(() => {
    if (user?.phone && !customerPhone) setCustomerPhone(user.phone);
  }, [user, customerPhone]);

  useEffect(() => {
    if (!user) return;
    getMyBookings()
      .then((r) => setMyBookings(r.bookings || []))
      .catch(() => {});
  }, [user, confirmedBooking]);

  if (!locality) {
    return (
      <div className="px-4 py-10">
        <LocationGate message="Set your location to see groomers, vets and hostels near you." />
      </div>
    );
  }

  const services: ServiceShop[] = data?.services || [];
  const pickupFee = bookingShop && wantPickup
    ? Math.round(Number(bookingShop.distance_km || 0) * 2 * Number(bookingShop.pickup_drop_per_km_inr || 0))
    : 0;
  const pkgAllowsPickup = Boolean(
    bookingPkg &&
      ((bookingPkg.service_type === "grooming" && bookingShop?.grooming_pickup_drop) ||
        (bookingPkg.service_type === "hostel" && bookingShop?.hostel_pickup_drop))
  );

  const openBooking = (s: ServiceShop, pkg: ServicePackage) => {
    if (!user) {
      setAuthModalOpen(true);
      return;
    }
    setBookingShop(s);
    setBookingPkg(pkg);
    setWantPickup(false);
    setPetWeight("");
    setSelectedAddons([]);
    setConfirmedBooking(null);
  };

  const addonPkgs = (bookingShop?.packages || []).filter((p) => selectedAddons.includes(p.id));
  const isBanded = bookingPkg?.pricing_mode === "weight_band";
  const needsWeight = Boolean(isBanded || addonPkgs.some((p) => p.pricing_mode === "weight_band"));
  const weightNum = Number(petWeight);
  const resolvedBand = isBanded && weightNum > 0 ? resolvePriceBand(bookingPkg?.price_bands, weightNum) : null;

  const submitBooking = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!bookingShop || !bookingPkg || !locality) return;
    if (needsWeight && (!petWeight || weightNum <= 0)) {
      showToast("Please enter your pet's weight — a selected service is priced by weight");
      return;
    }
    setSubmitting(true);
    try {
      const res = await bookService({
        shop_id: bookingShop.shop_id,
        package_id: bookingPkg.id,
        addon_package_ids: selectedAddons,
        pet_type: petType || undefined,
        pet_name: petName,
        pet_weight_kg: needsWeight && weightNum > 0 ? weightNum : undefined,
        booking_date: bookingDate,
        time_slot: timeSlot,
        include_pickup_drop: wantPickup && pkgAllowsPickup,
        customer_phone: customerPhone,
        customer_address: customerAddress,
        lat: locality.lat,
        lng: locality.lng,
        notes: bookingNotes,
      });
      setConfirmedBooking(res.booking);
      showToast("Booking request sent!");
    } catch (err: any) {
      showToast(err?.message || "Could not complete booking");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="pb-6">
      <h1 className="px-4 pt-4 text-xl font-extrabold tracking-tight">{shopSite ? `Services by ${shopSite.name}` : "Grooming, Vets & More"}</h1>
      <p className="mt-0.5 px-4 text-xs" style={{ color: "var(--pb-on-surface-muted)" }}>
        {shopSite ? `Book pet care directly from ${shopSite.name} near ${locality.name}` : `Book verified pet services near ${locality.name}`}
      </p>

      <div className="no-scrollbar mt-3 flex gap-2 overflow-x-auto px-4 pb-1">
        {serviceTypes.map((t) => (
          <Chip key={t.key} active={serviceType === t.key} onClick={() => setServiceType(t.key)}>
            {t.label}
          </Chip>
        ))}
      </div>

      {loading && (
        <div className="mt-3 space-y-3.5 px-4">
          {Array.from({ length: 3 }).map((_, i) => <RowSkeleton key={i} lines={3} />)}
        </div>
      )}
      {failed && <RetryCard onRetry={retry} />}
      {!loading && !failed && services.length === 0 && shopSite && !serviceType && (
        <div className="px-4 pt-3"><ShopComingSoon what="services" /></div>
      )}
      {!loading && !failed && services.length === 0 && !(shopSite && !serviceType) && (
        <EmptyState icon={<Sparkles className="h-7 w-7" />} title="No services found" body="Try a different service type or location." />
      )}

      <div className="mt-3 space-y-3.5 px-4">
        {services.map((s) => (
          <div key={s.shop_id} className="pb-card overflow-hidden">
            <div className="p-4">
              <div className="flex items-start justify-between gap-3">
                <div className="min-w-0">
                  <div className="text-sm font-extrabold">{s.name}</div>
                  <div className="mt-0.5 flex flex-wrap items-center gap-x-2.5 gap-y-0.5 text-[11px]" style={{ color: "var(--pb-on-surface-muted)" }}>
                    <span className="inline-flex items-center gap-0.5"><MapPin className="h-3 w-3" />{s.locality} · {s.distance_km} km</span>
                    {(s.rating ?? 0) > 0 && <span className="inline-flex items-center gap-0.5"><Star className="h-3 w-3 fill-amber-400 text-amber-400" />{Number(s.rating).toFixed(1)}</span>}
                  </div>
                  {s.offers_vet && s.vet_specialization && (
                    <div className="mt-1 text-[11px] font-semibold" style={{ color: "var(--pb-on-surface-muted)" }}>{s.vet_specialization}</div>
                  )}
                </div>
                <div className="shrink-0 text-right">
                  <div className="text-[10px] font-bold" style={{ color: "var(--pb-on-surface-muted)" }}>{s.starting_price_inr != null ? "From" : "Pricing"}</div>
                  <div className="text-base font-extrabold">{s.starting_price_inr != null ? formatINR(s.starting_price_inr) : "On request"}</div>
                </div>
              </div>

              <div className="mt-3 flex flex-wrap gap-2">
                {(s.packages || []).map((pkg) => (
                  <button
                    key={pkg.id}
                    type="button"
                    onClick={() => openBooking(s, pkg)}
                    className="max-w-full rounded-xl border px-3 py-2 text-left text-xs font-bold transition"
                    style={{ borderColor: "var(--pb-border)" }}
                  >
                    <div className="line-clamp-2">{pkg.variant_name || pkg.name || pkg.label || pkg.service_type}</div>
                    <div className="mt-0.5 flex items-center gap-1.5">
                      {pkg.price_on_request || pkg.price_inr == null ? (
                        <span className="text-[10px] font-extrabold uppercase tracking-wide" style={{ color: "var(--pb-on-surface-muted)" }}>{packagePriceLabel(pkg)}</span>
                      ) : (
                        <span className="font-extrabold" style={{ color: "var(--pb-primary)" }}>{packagePriceLabel(pkg)}</span>
                      )}
                      {pkg.duration_label && (
                        <span className="text-[10px] font-semibold" style={{ color: "var(--pb-on-surface-muted)" }}>· {pkg.duration_label}</span>
                      )}
                    </div>
                  </button>
                ))}
              </div>
            </div>
            {s.phone && (
              <a href={`tel:${s.phone}`} className="flex items-center justify-center gap-1.5 border-t py-2.5 text-xs font-bold" style={{ borderColor: "var(--pb-border)", color: "var(--pb-primary)" }}>
                <Phone className="h-3.5 w-3.5" /> Call {s.name}
              </a>
            )}
          </div>
        ))}
      </div>

      {user && myBookings.length > 0 && (
        <div className="mt-6 px-4">
          <div className="mb-2 text-xs font-bold" style={{ color: "var(--pb-on-surface-muted)" }}>MY BOOKINGS</div>
          <div className="space-y-2.5">
            {myBookings.slice(0, 5).map((b: any) => (
              <div key={b.id} className="pb-card flex items-center justify-between p-3.5">
                <div className="min-w-0">
                  <div className="truncate text-xs font-extrabold">{b.shop_name || b.package_name || `Booking #${b.id}`}</div>
                  <div className="mt-0.5 flex items-center gap-1 text-[11px]" style={{ color: "var(--pb-on-surface-muted)" }}>
                    <CalendarDays className="h-3 w-3" /> {b.booking_date} · {b.time_slot}
                  </div>
                </div>
                <span className="shrink-0 rounded-full px-2.5 py-1 text-[10px] font-extrabold uppercase" style={{ backgroundColor: "var(--pb-primary-soft)", color: "var(--pb-primary)" }}>
                  {b.status}
                </span>
              </div>
            ))}
          </div>
        </div>
      )}

      <Sheet open={!!bookingShop} onClose={() => { setBookingShop(null); setBookingPkg(null); setConfirmedBooking(null); }} title={bookingShop ? `Book — ${bookingShop.name}` : ""}>
        {confirmedBooking ? (
          <div className="py-4 text-center">
            <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-full" style={{ backgroundColor: "var(--pb-success-soft)", color: "var(--pb-success)" }}>
              <CheckCircle2 className="h-8 w-8" />
            </div>
            <h3 className="mt-3 text-lg font-extrabold">Booking requested!</h3>
            <p className="mt-1 text-sm" style={{ color: "var(--pb-on-surface-muted)" }}>
              {confirmedBooking.booking_date} · {confirmedBooking.time_slot} — the shop will confirm shortly.
            </p>
            <ActionButton onClick={() => { setBookingShop(null); setBookingPkg(null); setConfirmedBooking(null); }} className="pb-btn-primary mt-5 w-full rounded-xl py-3 text-sm font-bold">
              Done
            </ActionButton>
          </div>
        ) : (
          <ActionForm onSubmit={submitBooking} className="space-y-3.5">
            <div className="rounded-xl border px-3.5 py-2.5 text-xs font-bold" style={{ borderColor: "var(--pb-border)", backgroundColor: "var(--pb-surface)" }}>
              {bookingPkg?.variant_name || bookingPkg?.name || bookingPkg?.label || bookingPkg?.service_type}
              <span className="ml-1" style={{ color: "var(--pb-primary)" }}>
                {bookingPkg ? `· ${packagePriceLabel(bookingPkg)}` : ""}
              </span>
              {bookingPkg?.duration_label && (
                <span className="ml-1 font-semibold" style={{ color: "var(--pb-on-surface-muted)" }}>· {bookingPkg.duration_label}</span>
              )}
            </div>
            <div className="grid grid-cols-2 gap-2.5">
              <label className="block text-xs font-bold">
                Date *
                <input required type="date" value={bookingDate} min={new Date().toISOString().slice(0, 10)} onChange={(e) => setBookingDate(e.target.value)} className="mt-1 w-full rounded-xl border px-3 py-2.5 text-sm font-normal" style={{ borderColor: "var(--pb-border)" }} />
              </label>
              <label className="block text-xs font-bold">
                Time slot
                <select value={timeSlot} onChange={(e) => setTimeSlot(e.target.value)} className="mt-1 w-full rounded-xl border px-3 py-2.5 text-sm font-normal" style={{ borderColor: "var(--pb-border)" }}>
                  {TIME_SLOTS.map((t) => <option key={t} value={t}>{t}</option>)}
                </select>
              </label>
            </div>
            <div className="grid grid-cols-2 gap-2.5">
              <label className="block text-xs font-bold">
                Pet name
                <input value={petName} onChange={(e) => setPetName(e.target.value)} className="mt-1 w-full rounded-xl border px-3 py-2.5 text-sm font-normal" style={{ borderColor: "var(--pb-border)" }} placeholder="e.g. Bruno" />
              </label>
              <label className="block text-xs font-bold">
                Pet type
                <input value={petType} onChange={(e) => setPetType(e.target.value)} className="mt-1 w-full rounded-xl border px-3 py-2.5 text-sm font-normal" style={{ borderColor: "var(--pb-border)" }} placeholder="e.g. Dog" />
              </label>
            </div>
            <label className="block text-xs font-bold">
              Contact phone *
              <input required type="tel" inputMode="tel" value={customerPhone} onChange={(e) => setCustomerPhone(e.target.value)} className="mt-1 w-full rounded-xl border px-3 py-2.5 text-sm font-normal" style={{ borderColor: "var(--pb-border)" }} placeholder="10-digit mobile number" />
            </label>
            {needsWeight && (
              <label className="block text-xs font-bold">
                Pet weight (kg) *
                <input required type="number" inputMode="decimal" min="0.5" step="0.1" value={petWeight} onChange={(e) => setPetWeight(e.target.value)} className="mt-1 w-full rounded-xl border px-3 py-2.5 text-sm font-normal" style={{ borderColor: "var(--pb-border)" }} placeholder="e.g. 12" />
                <span className="mt-1 block text-[11px] font-semibold" style={{ color: resolvedBand ? "var(--pb-primary)" : "var(--pb-on-surface-muted)" }}>
                  {resolvedBand ? `${resolvedBand.label} — ${formatINR(resolvedBand.price_inr)}` : "This service is priced by your pet's weight category"}
                </span>
              </label>
            )}
            {pkgAllowsPickup && (
              <label className="flex items-center justify-between rounded-xl border px-3.5 py-3" style={{ borderColor: "var(--pb-border)" }}>
                <span className="flex items-center gap-2 text-xs font-bold">
                  <Truck className="h-4 w-4" style={{ color: "var(--pb-primary)" }} />
                  Pickup & drop (+{formatINR(pickupFee)})
                </span>
                <input type="checkbox" checked={wantPickup} onChange={(e) => setWantPickup(e.target.checked)} className="h-5 w-5" />
              </label>
            )}
            {wantPickup && pkgAllowsPickup && (
              <label className="block text-xs font-bold">
                Pickup address *
                <textarea required value={customerAddress} onChange={(e) => setCustomerAddress(e.target.value)} rows={2} className="mt-1 w-full rounded-xl border px-3 py-2.5 text-sm font-normal" style={{ borderColor: "var(--pb-border)" }} placeholder="Where should we pick up your pet?" />
              </label>
            )}
            {(bookingShop?.packages || []).filter((p) => p.id !== bookingPkg?.id).length > 0 && (
              <div>
                <div className="mb-1.5 text-xs font-bold">Add extras to this visit (optional)</div>
                <div className="flex flex-wrap gap-2">
                  {(bookingShop?.packages || [])
                    .filter((p) => p.id !== bookingPkg?.id)
                    .map((p) => {
                      const checked = selectedAddons.includes(p.id);
                      const ab = checked && p.pricing_mode === "weight_band" && weightNum > 0
                        ? resolvePriceBand(p.price_bands, weightNum)
                        : null;
                      return (
                        <button
                          key={p.id}
                          type="button"
                          onClick={() => setSelectedAddons((prev) => (checked ? prev.filter((id) => id !== p.id) : [...prev, p.id]))}
                          className="rounded-xl border px-3 py-2 text-left text-xs font-bold transition"
                          style={{ borderColor: checked ? "var(--pb-primary)" : "var(--pb-border)", backgroundColor: checked ? "var(--pb-primary-soft)" : "white" }}
                        >
                          <div className="line-clamp-1">{p.variant_name || p.name || p.service_type}</div>
                          <div className="mt-0.5 text-[10px] font-extrabold" style={{ color: "var(--pb-primary)" }}>
                            {ab ? formatINR(ab.price_inr) : packagePriceLabel(p)}
                          </div>
                        </button>
                      );
                    })}
                </div>
              </div>
            )}
            <label className="block text-xs font-bold">
              Notes (optional)
              <textarea value={bookingNotes} onChange={(e) => setBookingNotes(e.target.value)} rows={2} className="mt-1 w-full rounded-xl border px-3 py-2.5 text-sm font-normal" style={{ borderColor: "var(--pb-border)" }} placeholder="Breed, allergies, vaccination notes…" />
            </label>
            <ActionButton type="submit" disabled={submitting} className="pb-btn-primary w-full rounded-xl py-3.5 text-sm font-extrabold">
              {submitting ? "Booking…" : `Request booking${pickupFee ? ` · +${formatINR(pickupFee)} pickup` : ""}`}
            </ActionButton>
          </ActionForm>
        )}
      </Sheet>
    </div>
  );
}
