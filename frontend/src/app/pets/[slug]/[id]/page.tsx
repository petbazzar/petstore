"use client";

import { ActionButton, ActionForm } from "@/components/ActionControls";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import {
  ArrowLeft,
  ShieldCheck,
  Store,
  MapPin,
  Phone,
  MessageCircle,
  Send,
  Play,
  Heart,
  Syringe,
  Stethoscope,
  CheckCircle2,
  AlertCircle,
  Users,
  Copy,
} from "lucide-react";
import { StorefrontHeader } from "@/components/StorefrontHeader";
import { StorefrontFooter } from "@/components/StorefrontFooter";
import { StorefrontLoadError } from "@/components/StorefrontLoadError";
import { LocationGate } from "@/components/LocationModal";
import { useApp } from "@/context/AppContext";
import { apiFetch, ApiError } from "@/lib/api";
import { trackEvent } from "@/lib/analytics";
import { petPriceLabel } from "@/features/pets/api";
import { useStorefrontRequest } from "@/lib/useStorefrontRequest";

export default function PetDetailPage() {
  const params = useParams();
  const slug = String(params?.slug || "");
  const id = String(params?.id || "");
  const { user, showToast, locality, shopSite } = useApp();

  const [viewerId] = useState(() => {
    if (typeof window === "undefined") return "";
    let v = localStorage.getItem("pb_pet_viewer");
    if (!v) {
      v = crypto.randomUUID?.() || `v-${Math.random().toString(36).slice(2)}-${Date.now()}`;
      localStorage.setItem("pb_pet_viewer", v);
    }
    return v;
  });
  const { data, loading, failed, error, retry } = useStorefrontRequest(id && locality ? `/api/pets/${slug}/${id}?viewer=${encodeURIComponent(viewerId)}${shopSite ? `&shop_id=${shopSite.shop_id}` : ""}` : null);
  const [activeMediaIdx, setActiveMediaIdx] = useState(0);

  const [enqName, setEnqName] = useState("");
  const [enqPhone, setEnqPhone] = useState("");
  const [enqMsg, setEnqMsg] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [enqSent, setEnqSent] = useState(false);

  useEffect(() => setActiveMediaIdx(0), [data]);

  useEffect(() => {
    if (user) {
      setEnqName(user.full_name || "");
      setEnqPhone(user.phone || "");
    }
  }, [user]);

  const handleEnquiry = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!data?.pet) return;
    setSubmitting(true);
    try {
      await apiFetch(`/api/pets/${data.pet.id}/enquiries`, {
        method: "POST",
        body: JSON.stringify({
          customer_name: enqName,
          customer_phone: enqPhone,
          customer_email: user?.verified_email || "",
          message: enqMsg || `Interested in ${data.pet.pet_name || data.pet.breed_name}.`,
        }),
      });
      setEnqSent(true);
      showToast(`Enquiry submitted to ${data.pet.shop_name}!`);
      setEnqMsg("");
    } catch (err: any) {
      showToast(err?.message || "Could not submit enquiry");
    } finally {
      setSubmitting(false);
    }
  };

  if (!locality) {
    return (
      <div className="min-h-screen flex flex-col">
        <StorefrontHeader />
        <main className="flex-1 px-4 py-12">
          <LocationGate message="Set your delivery location to view this pet listing and enquire with the shop." />
        </main>
        <StorefrontFooter />
      </div>
    );
  }

  if (id && loading) {
    return (
      <div className="min-h-screen flex flex-col">
        <StorefrontHeader />
        <main className="mx-auto w-full max-w-6xl flex-1 px-4 py-10">
          <div role="status" className="h-96 animate-pulse rounded-3xl bg-neutral-200/70">
            <span className="sr-only">Loading pet listing</span>
          </div>
        </main>
        <StorefrontFooter />
      </div>
    );
  }

  if (!data?.pet) {
    return (
      <div className="min-h-screen flex flex-col">
        <StorefrontHeader />
        <main className="mx-auto w-full max-w-4xl flex-1 px-4 py-16 text-center">
          {failed && !(error instanceof ApiError && error.status === 404) ? (
            <StorefrontLoadError title="We couldn't load this pet listing" onRetry={retry} />
          ) : (
            <h1 className="text-2xl font-extrabold">Pet listing not found</h1>
          )}
          <Link href="/pets" className="pb-btn-primary mt-4 inline-block rounded-xl px-5 py-2.5 text-sm font-bold">
            Back to Pet Discovery
          </Link>
        </main>
        <StorefrontFooter />
      </div>
    );
  }

  const pet = data.pet;
  const allMedia: any[] = pet.media || [];
  const primaryMedia = allMedia.filter((m) =>
    ["MAIN_VIDEO", "PET_PHOTO", "PLAYING_VIDEO", "OTHER"].includes(m.media_category)
  );
  const motherMedia = allMedia.filter((m) => ["MOTHER_PHOTO", "MOTHER_VIDEO"].includes(m.media_category));
  const fatherMedia = allMedia.filter((m) => ["FATHER_PHOTO", "FATHER_VIDEO"].includes(m.media_category));
  const activeItem = primaryMedia[activeMediaIdx] || primaryMedia[0];
  const isSold = pet.availability_status === "sold";

  const priceDisplay = petPriceLabel(pet);

  return (
    <div className="min-h-screen flex flex-col">
      <StorefrontHeader />

      <main className="mx-auto w-full max-w-6xl flex-1 px-4 py-6 sm:px-6">
        <Link href="/pets" className="mb-5 inline-flex items-center gap-1.5 text-xs font-bold hover:underline" style={{ color: "var(--pb-primary)" }}>
          <ArrowLeft className="h-4 w-4" /> Back to Pet Discovery
        </Link>

        {/* Top 2-Column Layout: Section 1 (Primary Media) + Section 2 (Pet Info) */}
        <div className="grid grid-cols-1 gap-8 lg:grid-cols-12">
          {/* Section 1: Primary Media */}
          <div className="lg:col-span-6">
            <div className="overflow-hidden rounded-3xl bg-black shadow-xl">
              <div className="aspect-[4/5] max-h-[560px] w-full">
                {activeItem?.media_type === "video" ? (
                  <video
                    key={activeItem.url}
                    src={activeItem.url}
                    poster={activeItem.thumbnail_url || (activeItem.media_category === "MAIN_VIDEO" ? pet.thumbnail_url : undefined)}
                    controls
                    playsInline
                    className="h-full w-full object-contain bg-black"
                  />
                ) : (
                  <img
                    src={activeItem?.url || pet.thumbnail_url}
                    alt={pet.breed_name}
                    className="h-full w-full object-cover"
                  />
                )}
              </div>
            </div>

            {primaryMedia.length > 1 && (
              <div className="mt-3 flex gap-2.5 overflow-x-auto pb-1">
                {primaryMedia.map((m, idx) => (
                  <ActionButton
                    key={m.id}
                    onClick={() => setActiveMediaIdx(idx)}
                    className={`relative h-20 w-20 shrink-0 overflow-hidden rounded-xl border-2 transition ${
                      idx === activeMediaIdx ? "border-[var(--pb-primary)]" : "border-transparent opacity-75 hover:opacity-100"
                    }`}
                  >
                    {m.media_type === "video" && !m.thumbnail_url ? (
                      <video src={m.url} preload="metadata" playsInline muted className="h-full w-full object-cover" />
                    ) : (
                      <img
                        src={m.thumbnail_url || m.url}
                        alt={m.media_category}
                        className="h-full w-full object-cover"
                      />
                    )}
                    {m.media_type === "video" && (
                      <div className="absolute inset-0 flex items-center justify-center bg-black/35 text-white">
                        <Play className="h-5 w-5 fill-white" />
                      </div>
                    )}
                  </ActionButton>
                ))}
              </div>
            )}
          </div>

          {/* Section 2: Pet Information + Quick Actions */}
          <div className="space-y-5 lg:col-span-6">
            <div className="pb-card p-6">
              <div className="flex flex-wrap items-center gap-2">
                <span
                  className="rounded-full px-3 py-1 text-xs font-bold"
                  style={{ backgroundColor: "var(--pb-primary-soft)", color: "var(--pb-primary-soft-text)" }}
                >
                  {pet.species_name} · {pet.breed_name}
                </span>
                <span
                  className={`rounded-full px-3 py-1 text-xs font-extrabold ${
                    isSold
                      ? "bg-red-100 text-red-700"
                      : pet.availability_status === "reserved"
                      ? "bg-amber-100 text-amber-800"
                      : "bg-emerald-100 text-emerald-800"
                  }`}
                >
                  {pet.availability_status.toUpperCase()}
                </span>
              </div>

              <h1 className="mt-3 text-2xl font-extrabold sm:text-3xl">
                {pet.pet_name ? `${pet.pet_name} (${pet.breed_name})` : pet.breed_name}
              </h1>

              <div className="mt-3 text-2xl font-extrabold" style={{ color: "var(--pb-primary)" }}>
                {priceDisplay}
              </div>

              <div className="mt-4 grid grid-cols-2 gap-3 rounded-2xl border p-4 text-xs sm:grid-cols-3" style={{ borderColor: "var(--pb-border)", backgroundColor: "var(--pb-surface)" }}>
                <div>
                  <span className="block opacity-60">Age</span>
                  <strong className="text-sm">{pet.age_label}</strong>
                </div>
                <div>
                  <span className="block opacity-60">Gender</span>
                  <strong className="text-sm">{pet.gender}</strong>
                </div>
                <div>
                  <span className="block opacity-60">Colour</span>
                  <strong className="text-sm">{pet.color || "Standard"}</strong>
                </div>
                {pet.date_of_birth && (
                  <div>
                    <span className="block opacity-60">Date of Birth</span>
                    <strong className="text-sm">{pet.date_of_birth}</strong>
                  </div>
                )}
                {pet.breed_origin && (
                  <div>
                    <span className="block opacity-60">Breed Origin</span>
                    <strong className="text-sm">{pet.breed_origin}</strong>
                  </div>
                )}
                {pet.breed_size && (
                  <div>
                    <span className="block opacity-60">Size Category</span>
                    <strong className="text-sm">{pet.breed_size}</strong>
                  </div>
                )}
              </div>

              {pet.description && (
                <p className="mt-4 text-sm leading-relaxed" style={{ color: "var(--pb-on-surface-muted)" }}>
                  {pet.description}
                </p>
              )}

              <div className="mt-5 flex flex-wrap gap-2 border-t pt-4" style={{ borderColor: "var(--pb-border)" }}>
                <ActionButton
                  onClick={async () => {
                    trackEvent("contact_click", window.location.pathname, { listing_id: pet.id, channel: "share_copy" });
                    try {
                      await navigator.clipboard.writeText(window.location.href);
                      showToast("Link copied — share it with friends");
                    } catch {
                      showToast("Could not copy link");
                    }
                  }}
                  className="inline-flex items-center gap-1.5 rounded-xl border bg-white px-3.5 py-2 text-xs font-bold hover:border-[var(--pb-primary)]"
                  style={{ borderColor: "var(--pb-border)" }}
                >
                  <Copy className="h-3.5 w-3.5" /> Copy Link
                </ActionButton>
                <a
                  href={`https://wa.me/?text=${encodeURIComponent(
                    `Check out ${pet.pet_name ? `${pet.pet_name} — ` : ""}${pet.breed_name} (${pet.species_name}) on Uyimo: ${
                      typeof window !== "undefined" ? window.location.href : ""
                    }`
                  )}`}
                  onClick={() => trackEvent("contact_click", window.location.pathname, { listing_id: pet.id, channel: "share_whatsapp" })}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex items-center gap-1.5 rounded-xl bg-emerald-600 px-3.5 py-2 text-xs font-bold text-white hover:bg-emerald-700"
                >
                  <MessageCircle className="h-3.5 w-3.5" /> Share on WhatsApp
                </a>
              </div>
            </div>

            {/* Section 3: Health Information */}
            <div className="pb-card p-6">
              <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
                <h2 className="flex items-center gap-2 text-base font-extrabold">
                  <Stethoscope className="h-4 w-4" style={{ color: "var(--pb-primary)" }} /> Health &amp; Vaccination Information
                </h2>
                {pet.health_verified_by_platform ? (
                  <span className="inline-flex items-center gap-1 rounded-full bg-emerald-100 px-3 py-1 text-[11px] font-extrabold text-emerald-800">
                    <ShieldCheck className="h-3.5 w-3.5" /> Independently Verified by Uyimo
                  </span>
                ) : (
                  <span className="inline-flex items-center gap-1 rounded-full bg-amber-50 px-3 py-1 text-[11px] font-bold text-amber-800">
                    <AlertCircle className="h-3.5 w-3.5" /> Shop-Provided Information
                  </span>
                )}
              </div>

              <div className="space-y-2.5 text-xs">
                <div className="rounded-xl border p-3" style={{ borderColor: "var(--pb-border)" }}>
                  <div className="font-bold flex items-center gap-1.5">
                    <Syringe className="h-3.5 w-3.5" style={{ color: "var(--pb-primary)" }} /> Vaccination
                  </div>
                  <p className="mt-1 opacity-80">{pet.vaccination_details || "Ask shop for latest vaccination card."}</p>
                </div>
                <div className="rounded-xl border p-3" style={{ borderColor: "var(--pb-border)" }}>
                  <div className="font-bold">Deworming</div>
                  <p className="mt-1 opacity-80">{pet.deworming_details || "Ask shop for deworming schedule."}</p>
                </div>
                <div className="rounded-xl border p-3" style={{ borderColor: "var(--pb-border)" }}>
                  <div className="font-bold">Veterinary Examination</div>
                  <p className="mt-1 opacity-80">{pet.vet_exam_details || "We recommend inspecting the pet & vet booklet in person at the shop."}</p>
                </div>
              </div>
            </div>
          </div>
        </div>

        {/* Section 4: Optional Parent Information */}
        {(pet.mother_name || pet.mother_description || pet.father_name || pet.father_description || motherMedia.length > 0 || fatherMedia.length > 0) && (
          <section className="pb-card mt-8 p-6">
            <h2 className="mb-4 flex items-center gap-2 text-lg font-extrabold">
              <Users className="h-5 w-5" style={{ color: "var(--pb-primary)" }} /> Parent Lineage (Optional Shop Info)
            </h2>
            <div className="grid grid-cols-1 gap-5 md:grid-cols-2">
              {(pet.mother_name || pet.mother_description || motherMedia.length > 0) && (
                <div className="rounded-2xl border p-4" style={{ borderColor: "var(--pb-border)" }}>
                  <div className="text-xs font-extrabold uppercase tracking-wide" style={{ color: "var(--pb-primary)" }}>Mother (Dam)</div>
                  {pet.mother_name && <div className="mt-1 text-base font-bold">{pet.mother_name}</div>}
                  {pet.mother_description && <p className="mt-1 text-xs opacity-80">{pet.mother_description}</p>}
                  {motherMedia.length > 0 && (
                    <div className="mt-3 flex gap-2 overflow-x-auto">
                      {motherMedia.map((m) =>
                        m.media_type === "video" ? (
                          <video key={m.id} src={m.url} controls className="h-28 rounded-xl" />
                        ) : (
                          <img key={m.id} src={m.url} alt="Mother" className="h-28 w-28 rounded-xl object-cover" />
                        )
                      )}
                    </div>
                  )}
                </div>
              )}

              {(pet.father_name || pet.father_description || fatherMedia.length > 0) && (
                <div className="rounded-2xl border p-4" style={{ borderColor: "var(--pb-border)" }}>
                  <div className="text-xs font-extrabold uppercase tracking-wide" style={{ color: "var(--pb-primary)" }}>Father (Sire)</div>
                  {pet.father_name && <div className="mt-1 text-base font-bold">{pet.father_name}</div>}
                  {pet.father_description && <p className="mt-1 text-xs opacity-80">{pet.father_description}</p>}
                  {fatherMedia.length > 0 && (
                    <div className="mt-3 flex gap-2 overflow-x-auto">
                      {fatherMedia.map((m) =>
                        m.media_type === "video" ? (
                          <video key={m.id} src={m.url} controls className="h-28 rounded-xl" />
                        ) : (
                          <img key={m.id} src={m.url} alt="Father" className="h-28 w-28 rounded-xl object-cover" />
                        )
                      )}
                    </div>
                  )}
                </div>
              )}
            </div>
          </section>
        )}

        {/* Section 5: Shop Information & Direct Enquiry */}
        <section className="mt-8 grid grid-cols-1 gap-6 lg:grid-cols-12">
          <div className="pb-card p-6 lg:col-span-6">
            <div className="flex items-start justify-between gap-3">
              <div>
                <div className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2.5 py-0.5 text-[11px] font-bold text-emerald-700">
                  <ShieldCheck className="h-3.5 w-3.5" /> Approved Madurai Pet Shop
                </div>
                <h2 className="mt-2 text-xl font-extrabold">{pet.shop_name}</h2>
                <p className="mt-1 flex items-center gap-1 text-xs" style={{ color: "var(--pb-on-surface-muted)" }}>
                  <MapPin className="h-3.5 w-3.5" /> {pet.shop_address || `${pet.shop_locality}, ${pet.shop_city || "Madurai"}`}
                </p>
              </div>
              <Store className="h-8 w-8 opacity-25" />
            </div>

            <div className="mt-5 flex flex-wrap gap-2.5">
              {pet.shop_phone && (
                <a
                  href={`tel:${pet.shop_phone}`}
                  onClick={() => trackEvent("contact_click", window.location.pathname, { listing_id: pet.id, channel: "call" })}
                  className="inline-flex items-center gap-1.5 rounded-xl border px-4 py-2.5 text-xs font-extrabold hover:bg-neutral-50"
                  style={{ borderColor: "var(--pb-border)" }}
                >
                  <Phone className="h-4 w-4" style={{ color: "var(--pb-primary)" }} /> Call {pet.shop_phone}
                </a>
              )}
              {pet.whatsapp_number && !isSold && (
                <a
                  href={`https://wa.me/${pet.whatsapp_number.replace(/[^0-9]/g, "")}?text=${encodeURIComponent(`Hi ${pet.shop_name}, I am enquiring about ${pet.pet_name || pet.breed_name} (${pet.breed_name}) on Uyimo.`)}`}
                  onClick={() => trackEvent("contact_click", window.location.pathname, { listing_id: pet.id, channel: "whatsapp" })}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center gap-1.5 rounded-xl bg-emerald-600 px-4 py-2.5 text-xs font-extrabold text-white hover:bg-emerald-700"
                >
                  <MessageCircle className="h-4 w-4" /> WhatsApp Shop
                </a>
              )}
              <Link
                href={`/products?shop_id=${pet.shop_id}&shop=${encodeURIComponent(pet.shop_name)}`}
                className="inline-flex items-center gap-1.5 rounded-xl border px-4 py-2.5 text-xs font-bold hover:bg-neutral-50"
                style={{ borderColor: "var(--pb-border)" }}
              >
                Visit Shop Products
              </Link>
            </div>

            {(data.shop_other_pets || []).length > 0 && (
              <div className="mt-6">
                <h3 className="mb-2.5 text-xs font-extrabold uppercase tracking-wide opacity-70">
                  Other Available Pets from {pet.shop_name}
                </h3>
                <div className="grid grid-cols-2 gap-3">
                  {data.shop_other_pets.map((op: any) => (
                    <Link
                      key={op.id}
                      href={`/pets/${op.slug}/${op.id}`}
                      className="flex items-center gap-2.5 rounded-xl border p-2 hover:border-[var(--pb-primary)]"
                      style={{ borderColor: "var(--pb-border)" }}
                    >
                      <img src={op.thumbnail_url} alt={op.breed_name} className="h-12 w-12 rounded-lg object-cover" />
                      <div className="min-w-0">
                        <div className="truncate text-xs font-bold">{op.pet_name || op.breed_name}</div>
                        <div className="truncate text-[11px] opacity-65">{op.breed_name} · {op.age_label}</div>
                      </div>
                    </Link>
                  ))}
                </div>
              </div>
            )}
          </div>

          <div className="pb-card p-6 lg:col-span-6">
            <h2 className="text-lg font-extrabold">Submit Enquiry to {pet.shop_name}</h2>
            {isSold ? (
              <div className="mt-4 rounded-2xl bg-red-50 p-4 text-xs font-bold text-red-700">
                This pet has been marked as SOLD and is no longer accepting new enquiries.
              </div>
            ) : enqSent ? (
              <div className="mt-4 rounded-2xl bg-emerald-50 p-5 text-center">
                <CheckCircle2 className="mx-auto h-8 w-8 text-emerald-600" />
                <div className="mt-2 text-sm font-extrabold text-emerald-900">Enquiry Sent!</div>
                <p className="mt-1 text-xs text-emerald-800">
                  {pet.shop_name} received your details and will contact you shortly.
                </p>
              </div>
            ) : (
              <ActionForm onSubmit={handleEnquiry} className="mt-4 space-y-3 text-xs">
                <input
                  required
                  placeholder="Your Name *"
                  value={enqName}
                  onChange={(e) => setEnqName(e.target.value)}
                  className="w-full rounded-xl border px-3.5 py-2.5"
                  style={{ borderColor: "var(--pb-border)" }}
                />
                <input
                  required
                  placeholder="Your Phone / WhatsApp *"
                  value={enqPhone}
                  onChange={(e) => setEnqPhone(e.target.value)}
                  className="w-full rounded-xl border px-3.5 py-2.5"
                  style={{ borderColor: "var(--pb-border)" }}
                />
                <textarea
                  rows={3}
                  placeholder={`Ask ${pet.shop_name} about visiting, health documents, or pricing...`}
                  value={enqMsg}
                  onChange={(e) => setEnqMsg(e.target.value)}
                  className="w-full rounded-xl border px-3.5 py-2.5"
                  style={{ borderColor: "var(--pb-border)" }}
                />
                <ActionButton
                  type="submit"
                  disabled={submitting}
                  className="pb-btn-primary inline-flex w-full items-center justify-center gap-1.5 rounded-xl py-2.5 text-xs font-extrabold disabled:opacity-60"
                >
                  <Send className="h-3.5 w-3.5" /> {submitting ? "Sending..." : "Send Enquiry"}
                </ActionButton>
              </ActionForm>
            )}
          </div>
        </section>

        {/* Section 6: Related Pets */}
        {(data.related_pets || []).length > 0 && (
          <section className="mt-10">
            <h2 className="mb-4 flex items-center gap-2 text-xl font-extrabold">
              <Heart className="h-5 w-5" style={{ color: "var(--pb-primary)" }} /> Related Available Pets
            </h2>
            <div className="grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-4">
              {data.related_pets.map((rp: any) => (
                <Link key={rp.id} href={`/pets/${rp.slug}/${rp.id}`} className="pb-card overflow-hidden hover:shadow-md transition">
                  <div className="aspect-square overflow-hidden bg-neutral-100">
                    <img src={rp.thumbnail_url} alt={rp.breed_name} className="h-full w-full object-cover" />
                  </div>
                  <div className="p-3.5">
                    <div className="text-[11px] font-bold" style={{ color: "var(--pb-primary)" }}>{rp.breed_name}</div>
                    <div className="font-extrabold text-sm">{rp.pet_name || rp.breed_name}</div>
                    <div className="mt-0.5 text-xs opacity-70">{rp.age_label} · {rp.gender} · {rp.shop_locality}</div>
                  </div>
                </Link>
              ))}
            </div>
          </section>
        )}
      </main>

      <StorefrontFooter />
    </div>
  );
}
