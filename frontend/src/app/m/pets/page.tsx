"use client";

import React, { Suspense, useCallback, useEffect, useRef, useState } from "react";
import { useSearchParams } from "next/navigation";
import {
  BadgeCheck,
  ChevronUp,
  Heart,
  Loader2,
  MapPin,
  MessageCircle,
  PawPrint,
  Play,
  Share2,
  Store,
  Volume2,
  VolumeX,
} from "lucide-react";
import { Capacitor } from "@capacitor/core";
import { Share } from "@capacitor/share";
import { ActionButton, ActionForm } from "@/components/ActionControls";
import { LocationGate } from "@/components/LocationModal";
import { Sheet } from "@/components/mobile/ui";
import { ShopComingSoon } from "@/components/ShopComingSoon";
import { sendPetEnquiry, petPriceLabel, type PetListing } from "@/features/pets/api";
import { usePetFeed } from "@/features/pets/usePetFeed";
import { useApp } from "@/context/AppContext";

const SHARE_BASE = "https://uyimo.in";

const priceLabel = (pet: PetListing) =>
  petPriceLabel(pet, { contactLabel: "Price on request", negotiableSuffix: " · Negotiable" });

const PetSlide = React.memo(function PetSlide({
  pet,
  index,
  active,
  near,
  muted,
  showHint,
  onVisible,
  onToggleMute,
  onEnquire,
  favorited,
  onToggleFavorite,
}: {
  pet: PetListing;
  index: number;
  active: boolean;
  near: boolean;
  muted: boolean;
  showHint: boolean;
  onVisible: (index: number) => void;
  onToggleMute: () => void;
  onEnquire: (p: PetListing) => void;
  favorited: boolean;
  onToggleFavorite: (p: PetListing) => void;
}) {
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const rootRef = useRef<HTMLDivElement | null>(null);
  const [paused, setPaused] = useState(false);
  const { showToast } = useApp();

  // Report visibility → parent tracks the active index (Shorts behaviour).
  useEffect(() => {
    const root = rootRef.current;
    if (!root) return;
    const io = new IntersectionObserver(
      (entries) => {
        const e = entries[0];
        if (e.isIntersecting && e.intersectionRatio >= 0.6) onVisible(index);
      },
      { threshold: [0, 0.6, 1] }
    );
    io.observe(root);
    return () => io.disconnect();
  }, [index, onVisible]);

  // Play only the active slide's video; everything else stays paused/unmounted.
  useEffect(() => {
    const vid = videoRef.current;
    if (!vid) return;
    if (active && !paused) vid.play().catch(() => {});
    else vid.pause();
    if (!active) setPaused(false);
  }, [active, near, paused]);

  // Fully release decoder/network buffers when the player unmounts (slide
  // leaves the keep-alive window or the feed unmounts). Detached <video>
  // nodes can keep media resources alive in the WebView otherwise.
  useEffect(() => {
    const vid = videoRef.current;
    if (!vid) return;
    return () => {
      vid.pause();
      vid.removeAttribute("src");
      vid.load();
    };
  }, [near, pet.main_video?.url]);

  useEffect(() => {
    if (videoRef.current) videoRef.current.muted = muted;
  }, [muted]);

  const share = async () => {
    const url = `${SHARE_BASE}/pets/${pet.slug}/${pet.id}`;
    const text = `${pet.pet_name ? `${pet.pet_name} · ` : ""}${pet.breed_name} — ${priceLabel(pet)} on Uyimo`;
    try {
      if (Capacitor.isNativePlatform()) {
        // Web Share API isn't available inside the Android WebView — the
        // plugin opens the native share sheet (bottom sheet) instead.
        await Share.share({ title: "Uyimo Pet", text, url, dialogTitle: "Share this pet" });
      } else if (navigator.share) {
        await navigator.share({ title: "Uyimo Pet", text, url });
      } else {
        await navigator.clipboard.writeText(`${text}\n${url}`);
        showToast("Link copied — share it anywhere");
      }
    } catch {
      // user dismissed share sheet
    }
  };

  const hasVideo = Boolean(pet.main_video?.url);

  return (
    <div ref={rootRef} className="relative h-full w-full shrink-0 snap-start snap-always overflow-hidden bg-black">
      {near && hasVideo ? (
        <video
          ref={videoRef}
          src={pet.main_video!.url}
          poster={pet.thumbnail_url}
          className="h-full w-full object-cover"
          playsInline
          muted={muted}
          loop
          preload={active ? "auto" : "metadata"}
          disablePictureInPicture
          disableRemotePlayback
          onClick={() => setPaused((p) => !p)}
        />
      ) : pet.thumbnail_url ? (
        <img src={pet.thumbnail_url} alt={pet.breed_name} loading="lazy" decoding="async" className="h-full w-full object-cover" />
      ) : (
        <div className="flex h-full w-full items-center justify-center bg-neutral-900">
          <PawPrint className="h-16 w-16 text-white/20" />
        </div>
      )}

      {/* Paused state — center play indicator like Shorts */}
      {hasVideo && paused && (
        <button
          type="button"
          onClick={() => setPaused(false)}
          aria-label="Play"
          className="animate-fade-in absolute inset-0 flex items-center justify-center"
        >
          <span className="flex h-16 w-16 items-center justify-center rounded-full bg-black/55 text-white backdrop-blur-sm">
            <Play className="ml-1 h-7 w-7 fill-white" />
          </span>
        </button>
      )}

      <div className="pointer-events-none absolute inset-x-0 top-0 h-20 bg-gradient-to-b from-black/60 to-transparent" />
      <div className="absolute left-3 top-3 flex gap-1.5">
        <span
          className={`rounded-full px-2.5 py-1 text-[10px] font-extrabold ${
            pet.availability_status === "reserved" ? "bg-amber-400 text-amber-950" : "bg-emerald-600 text-white"
          }`}
        >
          {pet.availability_status === "reserved" ? "Reserved" : "Available"}
        </span>
        {pet.health_verified_by_platform && (
          <span className="inline-flex items-center gap-0.5 rounded-full bg-white/95 px-2 py-1 text-[10px] font-bold text-emerald-700">
            <BadgeCheck className="h-3 w-3" /> Verified
          </span>
        )}
      </div>
      {hasVideo && (
        <button
          type="button"
          onClick={onToggleMute}
          aria-label={muted ? "Unmute" : "Mute"}
          className="absolute right-3 top-3 flex h-9 w-9 items-center justify-center rounded-full bg-black/55 text-white backdrop-blur-sm"
        >
          {muted ? <VolumeX className="h-4 w-4" /> : <Volume2 className="h-4 w-4" />}
        </button>
      )}

      {/* One-time swipe hint on the first slide */}
      {showHint && (
        <div className="pointer-events-none absolute inset-x-0 bottom-40 flex flex-col items-center gap-0.5 text-white/80">
          <ChevronUp className="h-6 w-6 animate-bounce" />
          <span className="text-[11px] font-bold">Swipe up for more pets</span>
        </div>
      )}

      {/* Right action rail */}
      <div className="absolute bottom-28 right-2.5 flex flex-col items-center gap-4">
        <button type="button" onClick={() => onToggleFavorite(pet)} className="flex flex-col items-center gap-1" aria-label={favorited ? "Remove from shortlist" : "Shortlist"}>
          <span className={`flex h-11 w-11 items-center justify-center rounded-full backdrop-blur-md transition ${favorited ? "bg-rose-500" : "bg-black/55"}`}>
            <Heart className={`h-5 w-5 text-white ${favorited ? "fill-white" : ""}`} />
          </span>
          <span className="text-[10px] font-bold text-white/90">{pet.favorites_count || 0}</span>
        </button>
        <button type="button" onClick={() => onEnquire(pet)} className="flex flex-col items-center gap-1" aria-label="Enquire">
          <span className="flex h-11 w-11 items-center justify-center rounded-full bg-black/55 backdrop-blur-md">
            <MessageCircle className="h-5 w-5 text-white" />
          </span>
          <span className="text-[10px] font-bold text-white/90">Enquire</span>
        </button>
        <button type="button" onClick={share} className="flex flex-col items-center gap-1" aria-label="Share">
          <span className="flex h-11 w-11 items-center justify-center rounded-full bg-black/55 backdrop-blur-md">
            <Share2 className="h-5 w-5 text-white" />
          </span>
          <span className="text-[10px] font-bold text-white/90">Share</span>
        </button>
      </div>

      {/* Bottom info overlay */}
      <div className="pointer-events-none absolute inset-x-0 bottom-0 bg-gradient-to-t from-black/85 via-black/40 to-transparent px-4 pb-6 pt-16">
        <div className="text-lg font-extrabold leading-tight text-white">
          {pet.pet_name ? `${pet.pet_name} · ` : ""}{pet.breed_name}
        </div>
        <div className="mt-0.5 text-xs font-semibold text-white/85">
          {[pet.age_label, pet.gender, pet.color].filter(Boolean).join(" · ")}
        </div>
        <div className="mt-1.5 flex flex-wrap items-center gap-x-3 gap-y-1 text-[11px] font-semibold text-white/80">
          <span className="inline-flex items-center gap-1"><Store className="h-3 w-3" />{pet.shop_name}</span>
          <span className="inline-flex items-center gap-1"><MapPin className="h-3 w-3" />{pet.shop_locality}{pet.shop_city ? `, ${pet.shop_city}` : ""}</span>
        </div>
        <div className="pointer-events-auto mt-3 flex items-center gap-2">
          <span className="rounded-full bg-white/95 px-3 py-1.5 text-xs font-extrabold text-neutral-900">{priceLabel(pet)}</span>
          <button
            type="button"
            onClick={() => onEnquire(pet)}
            className="rounded-full px-4 py-1.5 text-xs font-extrabold text-white shadow-lg"
            style={{ backgroundColor: "var(--pb-primary)" }}
          >
            Enquire Now
          </button>
        </div>
      </div>
    </div>
  );
});

function PetsFeedInner() {
  const { locality, user, setAuthModalOpen, showToast, shopSite } = useApp();
  const params = useSearchParams();
  const savedOnly = params.get("saved") === "1";
  const deepLink = params.get("pet") ? { petId: params.get("pet")!, slug: params.get("slug") || "-" } : null;

  const {
    pets, loading, failed, loadingMore, species, speciesList, setSpecies,
    favIds, toggleFavorite, loadMore, retry,
  } = usePetFeed({ locality, savedOnly, deepLink });

  const [muted, setMuted] = useState(true);
  const [activeIndex, setActiveIndex] = useState(0);
  const [enquiryPet, setEnquiryPet] = useState<PetListing | null>(null);
  const [enqName, setEnqName] = useState("");
  const [enqPhone, setEnqPhone] = useState("");
  const [enqMsg, setEnqMsg] = useState("");
  const [enqSending, setEnqSending] = useState(false);
  const feedRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    if (user) {
      setEnqName(user.full_name || "");
      setEnqPhone(user.phone || "");
    }
  }, [user]);

  // Reset to the top whenever the feed identity changes (species / saved / retry).
  useEffect(() => {
    setActiveIndex(0);
    feedRef.current?.scrollTo({ top: 0 });
  }, [species, savedOnly]);

  const petsRefLength = useRef(0);
  petsRefLength.current = pets.length;

  // Index-driven prefetch — approaching the end loads the next page, no sentinel.
  const onVisible = useCallback(
    (index: number) => {
      setActiveIndex(index);
      if (index >= petsRefLength.current - 2) void loadMore();
    },
    [loadMore]
  );

  const onToggleFavorite = useCallback(
    async (pet: PetListing) => {
      const res = await toggleFavorite(pet, !!user);
      if (res === "auth") setAuthModalOpen(true);
      else showToast(favIds.has(pet.id) ? "Added to your shortlist" : "Removed from shortlist");
    },
    [toggleFavorite, user, setAuthModalOpen, showToast, favIds]
  );

  const onToggleMute = useCallback(() => setMuted((m) => !m), []);

  const submitEnquiry = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!enquiryPet) return;
    setEnqSending(true);
    try {
      await sendPetEnquiry(enquiryPet.id, {
        customer_name: enqName,
        customer_phone: enqPhone,
        customer_email: user?.verified_email || "",
        message: enqMsg || `Interested in ${enquiryPet.pet_name || enquiryPet.breed_name}.`,
      });
      showToast(`Enquiry sent to ${enquiryPet.shop_name}!`);
      setEnquiryPet(null);
      setEnqMsg("");
    } catch (err: any) {
      showToast(err?.message || "Could not submit enquiry");
    } finally {
      setEnqSending(false);
    }
  };

  if (!locality) {
    return (
      <div className="px-4 py-10">
        <LocationGate message="Set your delivery location to see pets available near you." />
      </div>
    );
  }

  if (loading && pets.length === 0) {
    return (
      <div className="flex h-full items-center justify-center bg-black text-white/70">
        <Loader2 className="h-6 w-6 animate-spin" />
      </div>
    );
  }

  if (failed && pets.length === 0) {
    return (
      <div className="flex h-full flex-col items-center justify-center gap-3 bg-black px-6 text-center text-white">
        <p className="text-sm text-white/70">Couldn't load pets near you.</p>
        <button type="button" onClick={retry} className="rounded-xl bg-white px-5 py-2.5 text-sm font-bold text-neutral-900">
          Retry
        </button>
      </div>
    );
  }

  return (
    <div className="flex h-full flex-col bg-black">
      {/* Static top bar — text tabs (Shorts/FOX style) */}
      <div
        className="z-20 flex shrink-0 items-end gap-1 border-b border-white/10 px-3 pt-[calc(env(safe-area-inset-top)+0.5rem)]"
        style={{ backgroundColor: "rgba(0,0,0,0.85)", backdropFilter: "blur(8px)" }}
      >
        {!savedOnly && speciesList.length > 1 ? (
          <div className="no-scrollbar flex min-w-0 flex-1 gap-5 overflow-x-auto">
            {[
              { key: "", label: "All" },
              ...speciesList.map((s) => ({ key: s.slug || s.name, label: s.name })),
            ].map((t) => {
              const active = species === t.key;
              return (
                <button
                  key={t.key || "all"}
                  type="button"
                  onClick={() => setSpecies(active && t.key ? "" : t.key)}
                  className={`relative shrink-0 pb-2 pt-1 text-[13px] font-bold transition-colors ${active ? "text-white" : "text-white/55"}`}
                >
                  {t.label}
                  {active && <span className="absolute inset-x-0 bottom-0 h-[2.5px] rounded-full" style={{ backgroundColor: "var(--pb-secondary)" }} />}
                </button>
              );
            })}
          </div>
        ) : (
          <div className="flex-1 pb-2 text-sm font-extrabold text-white">{savedOnly ? "Saved pets" : speciesList[0]?.name || "Pets"}</div>
        )}
      </div>

      <div className="relative min-h-0 flex-1">
      <div
        ref={feedRef}
        className="no-scrollbar h-full snap-y snap-mandatory touch-pan-y overflow-y-auto overscroll-none"
      >
        {pets.length === 0 ? (
          shopSite && !savedOnly ? (
            <div className="flex h-full items-center px-6"><ShopComingSoon what="pets" /></div>
          ) : (
          <div className="flex h-full flex-col items-center justify-center gap-3 px-8 text-center text-white">
            <PawPrint className="h-10 w-10 text-white/30" />
            <p className="text-sm text-white/70">{savedOnly ? "No pets in your shortlist yet." : speciesList.length > 1 ? "No pets available right now — try another species or check back soon." : "No pets available right now — check back soon."}</p>
          </div>
          )
        ) : (
          pets.map((pet, i) => (
            <PetSlide
              key={pet.id}
              pet={pet}
              index={i}
              active={i === activeIndex}
              near={Math.abs(i - activeIndex) <= 1}
              muted={muted}
              showHint={i === 0 && pets.length > 1 && !savedOnly}
              onVisible={onVisible}
              onToggleMute={onToggleMute}
              onEnquire={setEnquiryPet}
              favorited={favIds.has(pet.id)}
              onToggleFavorite={onToggleFavorite}
            />
          ))
        )}
        {loadingMore && pets.length > 0 && (
          <div className="absolute inset-x-0 bottom-20 z-10 flex justify-center">
            <Loader2 className="h-5 w-5 animate-spin text-white/70" />
          </div>
        )}
      </div>
      </div>

      <Sheet open={!!enquiryPet} onClose={() => setEnquiryPet(null)} title={`Enquire — ${enquiryPet?.pet_name || enquiryPet?.breed_name || "Pet"}`}>
        <ActionForm onSubmit={submitEnquiry} className="space-y-3.5">
          <label className="block text-xs font-bold">
            Your name
            <input required value={enqName} onChange={(e) => setEnqName(e.target.value)} className="mt-1 w-full rounded-xl border px-3 py-3 text-sm" style={{ borderColor: "var(--pb-border)" }} placeholder="Full name" />
          </label>
          <label className="block text-xs font-bold">
            Contact phone
            <input required type="tel" inputMode="tel" value={enqPhone} onChange={(e) => setEnqPhone(e.target.value)} className="mt-1 w-full rounded-xl border px-3 py-3 text-sm" style={{ borderColor: "var(--pb-border)" }} placeholder="10-digit mobile number" />
          </label>
          <label className="block text-xs font-bold">
            Message (optional)
            <textarea value={enqMsg} onChange={(e) => setEnqMsg(e.target.value)} rows={3} className="mt-1 w-full rounded-xl border px-3 py-3 text-sm" style={{ borderColor: "var(--pb-border)" }} placeholder={`Hi! I'm interested in ${enquiryPet?.breed_name || "this pet"}…`} />
          </label>
          <ActionButton type="submit" disabled={enqSending} className="pb-btn-primary w-full rounded-xl py-3 text-sm font-bold">
            {enqSending ? "Sending…" : "Send enquiry to shop"}
          </ActionButton>
          <p className="text-center text-[11px]" style={{ color: "var(--pb-on-surface-muted)" }}>
            The shop will contact you on this number.
          </p>
        </ActionForm>
      </Sheet>
    </div>
  );
}

export default function MobilePetsFeed() {
  return (
    <Suspense fallback={<div className="flex h-full items-center justify-center bg-black"><Loader2 className="h-6 w-6 animate-spin text-white/70" /></div>}>
      <PetsFeedInner />
    </Suspense>
  );
}
