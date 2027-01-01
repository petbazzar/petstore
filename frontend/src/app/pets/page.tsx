"use client";

import { ActionButton, ActionForm } from "@/components/ActionControls";

import React, { useEffect, useRef, useState } from "react";
import Link from "next/link";
import {
  Play,
  Pause,
  Volume2,
  VolumeX,
  MapPin,
  Store,
  ShieldCheck,
  Filter,
  LayoutGrid,
  PlayCircle,
  Phone,
  MessageCircle,
  Eye,
  X,
  SlidersHorizontal,
  Send,
  Sparkles,
  Heart,
} from "lucide-react";
import { StorefrontHeader } from "@/components/StorefrontHeader";
import { StorefrontFooter } from "@/components/StorefrontFooter";
import { StorefrontLoadError } from "@/components/StorefrontLoadError";
import { LocationGate } from "@/components/LocationModal";
import { useApp } from "@/context/AppContext";
import { apiFetch } from "@/lib/api";
import { trackEvent } from "@/lib/analytics";
import { petPriceLabel } from "@/features/pets/api";
import { ShopComingSoon } from "@/components/ShopComingSoon";

function VideoFeedCard({
  pet,
  muted,
  onToggleMute,
  onEnquire,
  favorited,
  onToggleFavorite,
}: {
  pet: any;
  muted: boolean;
  onToggleMute: () => void;
  onEnquire: (pet: any) => void;
  favorited: boolean;
  onToggleFavorite: (pet: any) => void;
}) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const [playing, setPlaying] = useState(false);
  const [progress, setProgress] = useState(0);
  const [nearby, setNearby] = useState(false);

  // Mount the <video> element only when the card is near the viewport, so
  // off-screen pets don't hold media decoders/buffers in memory.
  useEffect(() => {
    const el = containerRef.current;
    if (!el) return;
    const obs = new IntersectionObserver(
      (entries) => setNearby(entries[0].isIntersecting),
      { rootMargin: "120% 0px" }
    );
    obs.observe(el);
    return () => obs.disconnect();
  }, []);

  useEffect(() => {
    const el = containerRef.current;
    const vid = videoRef.current;
    if (!el || !vid) return;

    const obs = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting && entry.intersectionRatio >= 0.65) {
            vid.play().then(() => setPlaying(true)).catch(() => setPlaying(false));
          } else {
            vid.pause();
            setPlaying(false);
          }
        });
      },
      { threshold: [0.3, 0.65] }
    );
    obs.observe(el);
    return () => obs.disconnect();
  }, [pet.id]);

  useEffect(() => {
    if (videoRef.current) videoRef.current.muted = muted;
  }, [muted]);

  const togglePlay = () => {
    const vid = videoRef.current;
    if (!vid) return;
    if (vid.paused) {
      vid.play().then(() => setPlaying(true)).catch(() => {});
    } else {
      vid.pause();
      setPlaying(false);
    }
  };

  const priceDisplay = petPriceLabel(pet);

  return (
    <div
      ref={containerRef}
      className="relative mx-auto flex h-[78vh] max-h-[760px] w-full max-w-[420px] snap-start flex-col overflow-hidden rounded-3xl bg-black shadow-2xl"
    >
      {pet.main_video?.url && nearby ? (
        <video
          ref={videoRef}
          src={pet.main_video.url}
          poster={pet.thumbnail_url}
          loop
          playsInline
          muted={muted}
          preload="auto"
          onClick={togglePlay}
          onTimeUpdate={(e) => {
            const v = e.currentTarget;
            if (v.duration) setProgress((v.currentTime / v.duration) * 100);
          }}
          className="h-full w-full cursor-pointer object-cover"
        />
      ) : (
        <img
          src={pet.thumbnail_url}
          alt={pet.breed_name}
          className="h-full w-full object-cover"
        />
      )}

      {/* Top gradient & controls */}
      <div className="pointer-events-none absolute inset-x-0 top-0 h-24 bg-gradient-to-b from-black/65 to-transparent" />
      <div className="absolute left-3.5 right-3.5 top-3.5 flex items-center justify-between">
        <div className="flex items-center gap-1.5">
          <span className="rounded-full bg-black/55 px-2.5 py-1 text-[11px] font-bold text-white backdrop-blur-md">
            {pet.species_name}
          </span>
          <span
            className={`rounded-full px-2.5 py-1 text-[11px] font-extrabold ${
              pet.availability_status === "reserved"
                ? "bg-amber-400 text-amber-950"
                : "bg-emerald-500 text-white"
            }`}
          >
            {pet.availability_status === "reserved" ? "Reserved" : "Available"}
          </span>
        </div>
        <div className="flex items-center gap-1.5">
          <ActionButton
            onClick={() => onToggleFavorite(pet)}
            className={`flex h-9 w-9 items-center justify-center rounded-full backdrop-blur-md transition ${
              favorited ? "bg-rose-500 text-white" : "bg-black/55 text-white hover:bg-black/75"
            }`}
            aria-label={favorited ? "Remove from shortlist" : "Shortlist this pet"}
          >
            <Heart className={`h-4 w-4 ${favorited ? "fill-white" : ""}`} />
          </ActionButton>
          <ActionButton
            onClick={togglePlay}
            className="flex h-9 w-9 items-center justify-center rounded-full bg-black/55 text-white backdrop-blur-md hover:bg-black/75"
            aria-label={playing ? "Pause video" : "Play video"}
          >
            {playing ? <Pause className="h-4 w-4" /> : <Play className="h-4 w-4" />}
          </ActionButton>
          <ActionButton
            onClick={onToggleMute}
            className="flex h-9 w-9 items-center justify-center rounded-full bg-black/55 text-white backdrop-blur-md hover:bg-black/75"
            aria-label={muted ? "Unmute" : "Mute"}
          >
            {muted ? <VolumeX className="h-4 w-4" /> : <Volume2 className="h-4 w-4" />}
          </ActionButton>
        </div>
      </div>

      {/* Bottom info overlay */}
      <div className="pointer-events-none absolute inset-x-0 bottom-0 h-64 bg-gradient-to-t from-black/90 via-black/55 to-transparent" />
      <div className="absolute inset-x-0 bottom-0 p-4 text-white">
        <div className="flex items-start justify-between gap-2">
          <div>
            <h3 className="text-lg font-extrabold leading-tight">
              {pet.pet_name ? `${pet.pet_name} · ` : ""}{pet.breed_name}
            </h3>
            <p className="mt-0.5 text-xs text-white/85">
              {pet.age_label} · {pet.gender} {pet.color ? `· ${pet.color}` : ""}
            </p>
          </div>
          <div className="rounded-xl bg-white/15 px-2.5 py-1 text-right text-xs font-extrabold backdrop-blur-md">
            {priceDisplay}
          </div>
        </div>

        <div className="mt-2.5 flex flex-wrap items-center gap-x-3 gap-y-1 text-[11px] text-white/90">
          <span className="inline-flex items-center gap-1 font-bold">
            <Store className="h-3.5 w-3.5 text-emerald-400" /> {pet.shop_name}
          </span>
          <span className="inline-flex items-center gap-1">
            <MapPin className="h-3.5 w-3.5 text-amber-300" /> {pet.shop_locality}, {pet.shop_city || "Madurai"}
          </span>
          {pet.health_verified_by_platform && (
            <span className="inline-flex items-center gap-1 font-bold text-emerald-300">
              <ShieldCheck className="h-3.5 w-3.5" /> Health Verified
            </span>
          )}
        </div>

        <div className="mt-3.5 flex items-center gap-2">
          <Link
            href={`/pets/${pet.slug}/${pet.id}`}
            className="flex-1 rounded-xl bg-white px-3.5 py-2.5 text-center text-xs font-extrabold text-neutral-900 hover:bg-neutral-100"
          >
            View Full Profile
          </Link>
          <ActionButton
            onClick={() => onEnquire(pet)}
            className="flex-1 rounded-xl px-3.5 py-2.5 text-xs font-extrabold text-white"
            style={{ backgroundColor: "var(--pb-primary)" }}
          >
            Contact Shop
          </ActionButton>
        </div>

        {/* Video Progress Bar */}
        <div className="mt-3 h-1 w-full overflow-hidden rounded-full bg-white/25">
          <div
            className="h-full rounded-full bg-white transition-all duration-150"
            style={{ width: `${Math.min(100, progress)}%` }}
          />
        </div>
      </div>
    </div>
  );
}

export default function PetsDiscoveryPage() {
  const { user, showToast, locality, shopSite } = useApp();
  const [mode, setMode] = useState<"feed" | "browse" | "favorites">("feed");
  const [favIds, setFavIds] = useState<Set<number>>(new Set());
  const [muted, setMuted] = useState(true);
  const [pets, setPets] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [loadFailed, setLoadFailed] = useState(false);
  const [attempt, setAttempt] = useState(0);
  const [filtersMeta, setFiltersMeta] = useState<any>({ species: [], breeds: [], shops: [], locations: [] });
  const [showMobileFilters, setShowMobileFilters] = useState(false);

  // Filter state
  const [species, setSpecies] = useState("");
  const [breedId, setBreedId] = useState("");
  const [gender, setGender] = useState("");
  const [minAge, setMinAge] = useState("");
  const [maxAge, setMaxAge] = useState("");
  const [location, setLocation] = useState("");
  const [minPrice, setMinPrice] = useState("");
  const [maxPrice, setMaxPrice] = useState("");
  const [shopId, setShopId] = useState("");
  const [availability, setAvailability] = useState("");
  const [sort, setSort] = useState("newest");

  // Quick Enquiry modal
  const [enquiryPet, setEnquiryPet] = useState<any | null>(null);
  const [enqName, setEnqName] = useState("");
  const [enqPhone, setEnqPhone] = useState("");
  const [enqMsg, setEnqMsg] = useState("");
  const [submittingEnq, setSubmittingEnq] = useState(false);

  // Pagination + state-persistence internals
  const [hydrated, setHydrated] = useState(false);
  const [hasMore, setHasMore] = useState(false);
  const [loadingMore, setLoadingMore] = useState(false);
  const [loadMoreFailed, setLoadMoreFailed] = useState(false);
  const petsRef = useRef<any[]>([]);
  const fetchSeq = useRef(0);
  const restoredCount = useRef(0);
  const restoredScroll = useRef(0);
  const scrollY = useRef(0);
  const sentinelRef = useRef<HTMLDivElement | null>(null);

  const PAGE_SIZE = mode === "feed" ? 5 : 24;
  petsRef.current = pets;

  // Restore filters/mode/scroll once on mount (survives navigating back
  // from a pet detail page since sessionStorage lives for the tab session)
  useEffect(() => {
    try {
      const raw = sessionStorage.getItem("pet_discovery_state_v1");
      if (raw) {
        const s = JSON.parse(raw);
        setMode(s.mode === "browse" ? "browse" : "feed");
        setSort(s.sort || "newest");
        setSpecies(s.species || "");
        setBreedId(s.breedId || "");
        setGender(s.gender || "");
        setMinAge(s.minAge || "");
        setMaxAge(s.maxAge || "");
        setLocation(s.location || "");
        setMinPrice(s.minPrice || "");
        setMaxPrice(s.maxPrice || "");
        setShopId(s.shopId || "");
        setAvailability(s.availability || "");
        restoredCount.current = Number(s.loaded) || 0;
        restoredScroll.current = Number(s.scrollY) || 0;
      }
    } catch {}
    setHydrated(true);
  }, []);

  // Track scroll position cheaply so we can restore it later
  useEffect(() => {
    const onScroll = () => { scrollY.current = window.scrollY; };
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  // Persist state whenever it changes
  useEffect(() => {
    if (!hydrated) return;
    try {
      sessionStorage.setItem("pet_discovery_state_v1", JSON.stringify({
        mode, sort, species, breedId, gender, minAge, maxAge, location,
        minPrice, maxPrice, shopId, availability,
        loaded: pets.length, scrollY: scrollY.current,
      }));
    } catch {}
  }, [hydrated, mode, sort, species, breedId, gender, minAge, maxAge, location, minPrice, maxPrice, shopId, availability, pets.length]);

  useEffect(() => {
    apiFetch(`/api/pets/filters${shopSite ? `?shop_id=${shopSite.shop_id}` : ""}`).then(setFiltersMeta).catch(console.error);
  }, [shopSite]);

  useEffect(() => {
    if (user) {
      setEnqName(user.full_name || "");
      setEnqPhone(user.phone || "");
      apiFetch("/api/pets/favorites")
        .then((res) => setFavIds(new Set(res.favorite_ids || [])))
        .catch(() => {});
    } else {
      setFavIds(new Set());
      if (mode === "favorites") setMode("feed");
    }
  }, [user]);

  const [favPending, setFavPending] = useState<Set<number>>(new Set());

  const toggleFavorite = async (pet: any) => {
    if (!user) {
      showToast("Sign in to shortlist pets you like");
      return;
    }
    if (favPending.has(pet.id)) return;
    const wasFav = favIds.has(pet.id);
    const prevCount = pet.favorites_count || 0;

    // Optimistic update: flip the icon and count before the API call so the
    // feed feels instant; revert on failure.
    setFavPending((prev) => new Set(prev).add(pet.id));
    setFavIds((prev) => {
      const next = new Set(prev);
      if (wasFav) next.delete(pet.id); else next.add(pet.id);
      return next;
    });
    setPets((prev) => prev.map((p) => (p.id === pet.id ? { ...p, favorites_count: Math.max(0, prevCount + (wasFav ? -1 : 1)) } : p)));
    if (mode === "favorites" && wasFav) {
      setPets((prev) => prev.filter((p) => p.id !== pet.id));
    }
    showToast(wasFav ? "Removed from shortlist" : `${pet.pet_name || pet.breed_name} added to your shortlist`);
    try {
      const res = await apiFetch(`/api/pets/${pet.id}/favorite`, { method: "POST" });
      setFavIds((prev) => {
        const next = new Set(prev);
        if (res.favorited) next.add(pet.id); else next.delete(pet.id);
        return next;
      });
      setPets((prev) => prev.map((p) => (p.id === pet.id ? { ...p, favorites_count: res.favorites_count } : p)));
      if (mode === "favorites" && !res.favorited) {
        setPets((prev) => prev.filter((p) => p.id !== pet.id));
      }
    } catch (err: any) {
      setFavIds((prev) => {
        const next = new Set(prev);
        if (wasFav) next.add(pet.id); else next.delete(pet.id);
        return next;
      });
      setPets((prev) => prev.map((p) => (p.id === pet.id ? { ...p, favorites_count: prevCount } : p)));
      if (mode === "favorites" && wasFav) {
        apiFetch("/api/pets/favorites")
          .then((res) => setPets(res.pets || []))
          .catch(() => {});
      }
      showToast(err?.message || "Could not update shortlist");
    } finally {
      setFavPending((prev) => {
        const next = new Set(prev);
        next.delete(pet.id);
        return next;
      });
    }
  };

  const buildParams = (limit: number, offset: number) => {
    const params = new URLSearchParams();
    params.set("mode", mode);
    params.set("sort", sort);
    params.set("limit", String(limit));
    params.set("offset", String(offset));
    if (species) params.set("species", species);
    if (breedId) params.set("breed_id", breedId);
    if (gender) params.set("gender", gender);
    if (minAge) params.set("min_age", minAge);
    if (maxAge) params.set("max_age", maxAge);
    if (location) params.set("location", location);
    if (minPrice) params.set("min_price", minPrice);
    if (maxPrice) params.set("max_price", maxPrice);
    // Shop-mode subdomain: the feed is always pinned to that shop's listings.
    if (shopSite) params.set("shop_id", String(shopSite.shop_id));
    else if (shopId) params.set("shop_id", shopId);
    if (availability) params.set("availability", availability);
    return params.toString();
  };

  // Initial (or filter-changed) load. On restore, fetch as many items as were
  // already loaded so the user lands back where they were.
  useEffect(() => {
    if (!hydrated) return;
    if (mode === "favorites" && !user) {
      setMode("feed");
      return;
    }
    const seq = ++fetchSeq.current;
    const controller = new AbortController();
    const isShortlist = mode === "favorites";
    const firstLimit = Math.max(PAGE_SIZE, restoredCount.current);
    setLoading(true);
    setLoadFailed(false);
    setLoadingMore(false);
    setLoadMoreFailed(false);
    apiFetch(isShortlist ? "/api/pets/favorites" : `/api/pets?${buildParams(firstLimit, 0)}`, { signal: controller.signal })
      .then((res) => {
        if (seq !== fetchSeq.current) return;
        setPets(res.pets || []);
        setHasMore(!isShortlist && Boolean(res.has_more));
        if (!isShortlist) restoredCount.current = 0;
        if (!isShortlist && restoredScroll.current) {
          const y = restoredScroll.current;
          restoredScroll.current = 0;
          requestAnimationFrame(() => requestAnimationFrame(() => window.scrollTo(0, y)));
        }
      })
      .catch(() => { if (seq === fetchSeq.current) setLoadFailed(true); })
      .finally(() => { if (seq === fetchSeq.current) setLoading(false); });
    return () => {
      fetchSeq.current++;
      controller.abort();
    };
  }, [hydrated, mode, sort, species, breedId, gender, minAge, maxAge, location, minPrice, maxPrice, shopId, availability, user, attempt]);

  const loadMore = async () => {
    if (!hasMore || loadingMore || loading) return;
    const seq = fetchSeq.current;
    setLoadingMore(true);
    setLoadMoreFailed(false);
    try {
      const res = await apiFetch(`/api/pets?${buildParams(PAGE_SIZE, petsRef.current.length)}`);
      if (seq !== fetchSeq.current) return;
      setPets((prev) => [...prev, ...(res.pets || [])]);
      setHasMore(Boolean(res.has_more));
    } catch {
      if (seq === fetchSeq.current) setLoadMoreFailed(true);
    } finally {
      if (seq === fetchSeq.current) setLoadingMore(false);
    }
  };

  // Keep the page behind the mobile filter drawer from scrolling.
  useEffect(() => {
    if (!showMobileFilters) return;
    const previous = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    return () => {
      document.body.style.overflow = previous;
    };
  }, [showMobileFilters]);

  // Infinite scroll: fetch the next page when the sentinel nears the viewport
  useEffect(() => {
    const el = sentinelRef.current;
    if (!el || loadMoreFailed || loadingMore || !hasMore) return;
    const obs = new IntersectionObserver(
      (entries) => { if (entries[0].isIntersecting) loadMore(); },
      { rootMargin: "800px 0px" }
    );
    obs.observe(el);
    return () => obs.disconnect();
  }, [hasMore, loadingMore, loadMoreFailed, loading, loadFailed, mode, sort, species, breedId, gender, minAge, maxAge, location, minPrice, maxPrice, shopId, availability]);

  const filteredBreeds = (filtersMeta.breeds || []).filter(
    (b: any) => !species || b.species_slug === species
  );

  const hasActiveFilters = Boolean(
    species || breedId || gender || minAge || maxAge || location || minPrice || maxPrice || shopId || availability
  );

  const clearFilters = () => {
    setSpecies("");
    setBreedId("");
    setGender("");
    setMinAge("");
    setMaxAge("");
    setLocation("");
    setMinPrice("");
    setMaxPrice("");
    setShopId("");
    setAvailability("");
  };

  const handleSubmitEnquiry = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!enquiryPet) return;
    setSubmittingEnq(true);
    try {
      await apiFetch(`/api/pets/${enquiryPet.id}/enquiries`, {
        method: "POST",
        body: JSON.stringify({
          customer_name: enqName,
          customer_phone: enqPhone,
          customer_email: user?.verified_email || "",
          message: enqMsg || `Hi, I am interested in ${enquiryPet.pet_name || enquiryPet.breed_name}. Is it still available?`,
        }),
      });
      showToast(`Enquiry sent to ${enquiryPet.shop_name}!`);
      setEnquiryPet(null);
      setEnqMsg("");
    } catch (err: any) {
      showToast(err?.message || "Could not send enquiry");
    } finally {
      setSubmittingEnq(false);
    }
  };

  const FilterPanel = (
    <div className="space-y-3.5 text-xs">
      <div className="flex items-center justify-between">
        <span className="flex items-center gap-1.5 text-sm font-extrabold">
          <SlidersHorizontal className="h-4 w-4" /> Filter Pets
        </span>
        {hasActiveFilters && (
          <ActionButton onClick={clearFilters} className="font-bold text-red-600 hover:underline">
            Clear All
          </ActionButton>
        )}
      </div>

      {(filtersMeta.species || []).length > 1 && (
        <div>
          <label className="mb-1 block font-bold opacity-75">Species</label>
          <select
            value={species}
            onChange={(e) => {
              setSpecies(e.target.value);
              setBreedId("");
            }}
            className="w-full rounded-xl border bg-white px-3 py-2"
            style={{ borderColor: "var(--pb-border)" }}
          >
            <option value="">All Species</option>
            {(filtersMeta.species || []).map((s: any) => (
              <option key={s.id} value={s.slug}>{s.name}</option>
            ))}
          </select>
        </div>
      )}

      <div>
        <label className="mb-1 block font-bold opacity-75">Breed (Master List)</label>
        <select
          value={breedId}
          onChange={(e) => setBreedId(e.target.value)}
          className="w-full rounded-xl border bg-white px-3 py-2"
          style={{ borderColor: "var(--pb-border)" }}
        >
          <option value="">All Breeds</option>
          {filteredBreeds.map((b: any) => (
            <option key={b.id} value={b.id}>{b.name} ({b.species_name})</option>
          ))}
        </select>
      </div>

      <div className="grid grid-cols-2 gap-2">
        <div>
          <label className="mb-1 block font-bold opacity-75">Gender</label>
          <select
            value={gender}
            onChange={(e) => setGender(e.target.value)}
            className="w-full rounded-xl border bg-white px-2.5 py-2"
            style={{ borderColor: "var(--pb-border)" }}
          >
            <option value="">Any</option>
            <option value="Male">Male</option>
            <option value="Female">Female</option>
            <option value="Pair">Pair</option>
          </select>
        </div>
        <div>
          <label className="mb-1 block font-bold opacity-75">Availability</label>
          <select
            value={availability}
            onChange={(e) => setAvailability(e.target.value)}
            className="w-full rounded-xl border bg-white px-2.5 py-2"
            style={{ borderColor: "var(--pb-border)" }}
          >
            <option value="">Available &amp; Reserved</option>
            <option value="available">Available Only</option>
            <option value="reserved">Reserved</option>
          </select>
        </div>
      </div>

      <div className="grid grid-cols-2 gap-2">
        <div>
          <label className="mb-1 block font-bold opacity-75">Min Age (mos)</label>
          <input
            type="number"
            min="0"
            placeholder="0"
            value={minAge}
            onChange={(e) => setMinAge(e.target.value)}
            className="w-full rounded-xl border bg-white px-2.5 py-2 text-base lg:text-xs"
            style={{ borderColor: "var(--pb-border)" }}
          />
        </div>
        <div>
          <label className="mb-1 block font-bold opacity-75">Max Age (mos)</label>
          <input
            type="number"
            min="0"
            placeholder="24"
            value={maxAge}
            onChange={(e) => setMaxAge(e.target.value)}
            className="w-full rounded-xl border bg-white px-2.5 py-2 text-base lg:text-xs"
            style={{ borderColor: "var(--pb-border)" }}
          />
        </div>
      </div>

      <div>
        <label className="mb-1 block font-bold opacity-75">Location (Madurai Area)</label>
        <select
          value={location}
          onChange={(e) => setLocation(e.target.value)}
          className="w-full rounded-xl border bg-white px-3 py-2"
          style={{ borderColor: "var(--pb-border)" }}
        >
          <option value="">All Locations</option>
          {(filtersMeta.locations || []).map((loc: string) => (
            <option key={loc} value={loc}>{loc}</option>
          ))}
        </select>
      </div>

      <div className="grid grid-cols-2 gap-2">
        <div>
          <label className="mb-1 block font-bold opacity-75">Min ₹</label>
          <input
            type="number"
            min="0"
            placeholder="0"
            value={minPrice}
            onChange={(e) => setMinPrice(e.target.value)}
            className="w-full rounded-xl border bg-white px-2.5 py-2 text-base lg:text-xs"
            style={{ borderColor: "var(--pb-border)" }}
          />
        </div>
        <div>
          <label className="mb-1 block font-bold opacity-75">Max ₹</label>
          <input
            type="number"
            min="0"
            placeholder="50000"
            value={maxPrice}
            onChange={(e) => setMaxPrice(e.target.value)}
            className="w-full rounded-xl border bg-white px-2.5 py-2 text-base lg:text-xs"
            style={{ borderColor: "var(--pb-border)" }}
          />
        </div>
      </div>

      {!shopSite && (
        <div>
          <label className="mb-1 block font-bold opacity-75">Verified Pet Shop</label>
          <select
            value={shopId}
            onChange={(e) => setShopId(e.target.value)}
            className="w-full rounded-xl border bg-white px-3 py-2"
            style={{ borderColor: "var(--pb-border)" }}
          >
            <option value="">All Shops</option>
            {(filtersMeta.shops || []).map((sh: any) => (
              <option key={sh.id} value={sh.id}>{sh.name} ({sh.locality})</option>
            ))}
          </select>
        </div>
      )}
    </div>
  );

  if (!locality) {
    return (
      <div className="min-h-screen flex flex-col">
        <StorefrontHeader />
        <main className="flex-1 px-4 py-12">
          <LocationGate message="Set your delivery location to discover pets from shops that serve your area." />
        </main>
        <StorefrontFooter />
      </div>
    );
  }

  return (
    <div className="min-h-screen flex flex-col">
      <StorefrontHeader />

      <main className="mx-auto w-full max-w-7xl flex-1 px-4 py-6 sm:px-6">
        {/* Hero & Mode Switcher */}
        <div className="mb-6 flex flex-wrap items-center justify-between gap-4">
          <div>
            <div className="inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-[11px] font-bold" style={{ backgroundColor: "var(--pb-primary-soft)", color: "var(--pb-primary-soft-text)" }}>
              <Sparkles className="h-3.5 w-3.5" /> Verified Madurai Pet Shops · Real Videos
            </div>
            <h1 className="mt-1.5 text-2xl font-extrabold tracking-tight sm:text-3xl">
              Pet Discovery &amp; Video Feed
            </h1>
            <p className="mt-0.5 text-sm" style={{ color: "var(--pb-on-surface-muted)" }}>
              Watch real videos of available pets from approved shops, inspect health &amp; parent details, and enquire directly.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <div className="inline-flex rounded-2xl border bg-white p-1 shadow-xs" style={{ borderColor: "var(--pb-border)" }}>
              <ActionButton
                onClick={() => setMode("feed")}
                className={`inline-flex items-center gap-1.5 rounded-xl px-4 py-2 text-xs font-extrabold transition ${
                  mode === "feed" ? "text-white shadow-xs" : "hover:bg-neutral-50"
                }`}
                style={mode === "feed" ? { backgroundColor: "var(--pb-primary)" } : {}}
              >
                <PlayCircle className="h-4 w-4" /> Video Feed
              </ActionButton>
              <ActionButton
                onClick={() => setMode("browse")}
                className={`inline-flex items-center gap-1.5 rounded-xl px-4 py-2 text-xs font-extrabold transition ${
                  mode === "browse" ? "text-white shadow-xs" : "hover:bg-neutral-50"
                }`}
                style={mode === "browse" ? { backgroundColor: "var(--pb-primary)" } : {}}
              >
                <LayoutGrid className="h-4 w-4" /> Browse Grid{!loading && !loadFailed && mode !== "favorites" && pets.length > 0 ? ` (${pets.length})` : ""}
              </ActionButton>
              {user && (
                <ActionButton
                  onClick={() => setMode("favorites")}
                  className={`inline-flex items-center gap-1.5 rounded-xl px-4 py-2 text-xs font-extrabold transition ${
                    mode === "favorites" ? "text-white shadow-xs" : "hover:bg-neutral-50"
                  }`}
                  style={mode === "favorites" ? { backgroundColor: "var(--pb-primary)" } : {}}
                >
                  <Heart className={`h-4 w-4 ${mode === "favorites" ? "fill-white" : ""}`} /> Shortlist ({favIds.size})
                </ActionButton>
              )}
            </div>

            <ActionButton
              onClick={() => setShowMobileFilters(true)}
              className="inline-flex items-center gap-1.5 rounded-xl border bg-white px-3.5 py-2.5 text-xs font-bold lg:hidden"
              style={{ borderColor: "var(--pb-border)" }}
            >
              <Filter className="h-4 w-4" /> Filters {hasActiveFilters ? "•" : ""}
            </ActionButton>
          </div>
        </div>

        {/* Quick Species Pills */}
        {(filtersMeta.species || []).length > 1 && <div className="mb-5 flex flex-wrap items-center gap-2">
          <ActionButton
            onClick={() => {
              setSpecies("");
              setBreedId("");
            }}
            className={`rounded-full border px-3.5 py-1.5 text-xs font-bold transition ${
              !species ? "text-white" : "bg-white hover:border-[var(--pb-primary)]"
            }`}
            style={!species ? { backgroundColor: "var(--pb-primary)", borderColor: "var(--pb-primary)" } : { borderColor: "var(--pb-border)" }}
          >
            All Pets
          </ActionButton>
          {(filtersMeta.species || []).map((s: any) => (
            <ActionButton
              key={s.id}
              onClick={() => {
                setSpecies(s.slug);
                setBreedId("");
              }}
              className={`rounded-full border px-3.5 py-1.5 text-xs font-bold transition ${
                species === s.slug ? "text-white" : "bg-white hover:border-[var(--pb-primary)]"
              }`}
              style={species === s.slug ? { backgroundColor: "var(--pb-primary)", borderColor: "var(--pb-primary)" } : { borderColor: "var(--pb-border)" }}
            >
              {s.name}
            </ActionButton>
          ))}
        </div>}

        <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
          {/* Desktop Filter Sidebar */}
          <aside className="hidden lg:col-span-3 lg:block">
            <div className="pb-card sticky top-28 p-5">{FilterPanel}</div>
          </aside>

          {/* Main Content Area */}
          <div className="lg:col-span-9">
            {loading ? (
              <div role="status" className="h-[65vh] animate-pulse rounded-3xl bg-neutral-200/70">
                <span className="sr-only">{mode === "favorites" ? "Loading your shortlist" : "Loading pets"}</span>
              </div>
            ) : loadFailed ? (
              <StorefrontLoadError title={mode === "favorites" ? "We couldn't load your shortlist" : "We couldn't load pet listings"} onRetry={() => setAttempt((value) => value + 1)} />
            ) : pets.length === 0 && shopSite && !hasActiveFilters && mode !== "favorites" ? (
              <ShopComingSoon what="pets" />
            ) : pets.length === 0 ? (
              <div className="pb-card p-12 text-center">
                <div role="status">
                  {mode === "favorites" ? (
                    <Heart className="mx-auto h-10 w-10 opacity-30" />
                  ) : (
                    <PlayCircle className="mx-auto h-10 w-10 opacity-30" />
                  )}
                  <h2 className="mt-3 text-lg font-bold">
                    {mode === "favorites" ? "Your shortlist is empty" : hasActiveFilters ? "No available pets match your filters" : "No pets to browse yet"}
                  </h2>
                  <p className="mt-1 text-sm" style={{ color: "var(--pb-on-surface-muted)" }}>
                    {mode === "favorites"
                      ? "Tap the heart on any pet in the feed or grid to save it here for comparison."
                      : hasActiveFilters
                        ? (filtersMeta.species || []).length > 1
                          ? "Try clearing some filters or exploring another species."
                          : "Try clearing some filters."
                        : "Please check back later for new pet listings."}
                  </p>
                </div>
                {hasActiveFilters && mode !== "favorites" && (
                  <ActionButton onClick={clearFilters} className="pb-btn-primary mt-4 rounded-xl px-5 py-2 text-xs font-bold">
                    Clear All Filters
                  </ActionButton>
                )}
              </div>
            ) : mode === "feed" ? (
              <div className="space-y-6">
                <div className="text-center text-xs font-medium" style={{ color: "var(--pb-on-surface-muted)" }}>
                  Scroll down to watch the next pet · Only the pet in view plays automatically
                </div>
                <div className="flex flex-col items-center gap-8 snap-y snap-mandatory">
                  {pets.map((pet) => (
                    <VideoFeedCard
                      key={pet.id}
                      pet={pet}
                      muted={muted}
                      onToggleMute={() => setMuted((m) => !m)}
                      onEnquire={(p) => setEnquiryPet(p)}
                      favorited={favIds.has(pet.id)}
                      onToggleFavorite={toggleFavorite}
                    />
                  ))}
                </div>
              </div>
            ) : (
              <div>
                <div className="mb-4 flex items-center justify-between text-xs">
                  <span className="font-bold opacity-75">Showing {pets.length} approved pets</span>
                  <select
                    value={sort}
                    onChange={(e) => setSort(e.target.value)}
                    className="rounded-xl border bg-white px-3 py-1.5 font-bold"
                    style={{ borderColor: "var(--pb-border)" }}
                  >
                    <option value="newest">Sort: Newest</option>
                    <option value="price_asc">Price: Low to High</option>
                    <option value="price_desc">Price: High to Low</option>
                    <option value="youngest">Age: Youngest First</option>
                    <option value="popular">Most Viewed</option>
                  </select>
                </div>

                <div className="grid grid-cols-1 gap-5 sm:grid-cols-2 xl:grid-cols-3">
                  {pets.map((pet) => (
                    <div key={pet.id} className="pb-card group flex flex-col overflow-hidden">
                      <Link href={`/pets/${pet.slug}/${pet.id}`} className="relative block aspect-[4/5] overflow-hidden bg-neutral-900">
                        <img
                          src={pet.thumbnail_url}
                          alt={pet.breed_name}
                          loading="lazy"
                          className="h-full w-full object-cover transition duration-300 group-hover:scale-105"
                        />
                        <div className="absolute right-3 top-3 flex items-center gap-1.5">
                          {pet.main_video && (
                            <div className="flex h-8 w-8 items-center justify-center rounded-full bg-black/60 text-white backdrop-blur-md">
                              <Play className="h-4 w-4 fill-white" />
                            </div>
                          )}
                          <ActionButton
                            onClick={(e) => { e.preventDefault(); e.stopPropagation(); return toggleFavorite(pet); }}
                            className={`flex h-8 w-8 items-center justify-center rounded-full backdrop-blur-md transition ${
                              favIds.has(pet.id) ? "bg-rose-500 text-white" : "bg-black/60 text-white hover:bg-black/80"
                            }`}
                            aria-label={favIds.has(pet.id) ? "Remove from shortlist" : "Shortlist this pet"}
                          >
                            <Heart className={`h-4 w-4 ${favIds.has(pet.id) ? "fill-white" : ""}`} />
                          </ActionButton>
                        </div>
                        <div className="absolute left-3 top-3 flex items-center gap-1.5">
                          <span
                            className={`rounded-full px-2.5 py-0.5 text-[10px] font-extrabold ${
                              pet.availability_status === "reserved"
                                ? "bg-amber-400 text-amber-950"
                                : "bg-emerald-600 text-white"
                            }`}
                          >
                            {pet.availability_status === "reserved" ? "Reserved" : "Available"}
                          </span>
                          {pet.health_verified_by_platform && (
                            <span className="inline-flex items-center gap-0.5 rounded-full bg-white/95 px-2 py-0.5 text-[10px] font-bold text-emerald-700">
                              <ShieldCheck className="h-3 w-3" /> Verified
                            </span>
                          )}
                        </div>
                      </Link>

                      <div className="flex flex-1 flex-col p-4">
                        <div className="text-[11px] font-bold uppercase tracking-wide" style={{ color: "var(--pb-primary)" }}>
                          {pet.species_name} · {pet.breed_name}
                        </div>
                        <Link href={`/pets/${pet.slug}/${pet.id}`} className="mt-0.5 text-base font-extrabold hover:underline">
                          {pet.pet_name || pet.breed_name}
                        </Link>
                        <div className="mt-1 text-xs" style={{ color: "var(--pb-on-surface-muted)" }}>
                          {pet.age_label} · {pet.gender} {pet.color ? `· ${pet.color}` : ""}
                        </div>

                        <div className="mt-2.5 text-sm font-extrabold" style={{ color: "var(--pb-primary)" }}>
                          {petPriceLabel(pet, { negotiableSuffix: "" })}
                        </div>

                        <div className="mt-2 flex items-center justify-between text-[11px]" style={{ color: "var(--pb-on-surface-muted)" }}>
                          <span className="inline-flex items-center gap-1 truncate font-semibold">
                            <Store className="h-3 w-3 shrink-0" /> {pet.shop_name}
                          </span>
                          <span className="inline-flex items-center gap-0.5 shrink-0">
                            <MapPin className="h-3 w-3" /> {pet.shop_locality}
                          </span>
                        </div>

                        <div className="mt-4 flex gap-2 pt-2">
                          <Link
                            href={`/pets/${pet.slug}/${pet.id}`}
                            className="flex-1 rounded-xl border py-2 text-center text-xs font-bold hover:bg-neutral-50"
                            style={{ borderColor: "var(--pb-border)" }}
                          >
                            <Eye className="mr-1 inline h-3.5 w-3.5" /> Details
                          </Link>
                          <ActionButton
                            onClick={() => setEnquiryPet(pet)}
                            className="pb-btn-primary flex-1 rounded-xl py-2 text-xs font-bold"
                          >
                            Enquire
                          </ActionButton>
                        </div>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* Infinite scroll sentinel */}
            {!loading && !loadFailed && pets.length > 0 && mode !== "favorites" && (
              <div ref={sentinelRef} className="mt-6 flex justify-center py-4 text-xs font-semibold" style={{ color: "var(--pb-on-surface-muted)" }}>
                {loadingMore ? (
                  <span className="h-6 w-6 animate-spin rounded-full border-2 border-neutral-300 border-t-neutral-700" />
                ) : loadMoreFailed ? (
                  <StorefrontLoadError title="We couldn't load more pets" onRetry={loadMore} />
                ) : hasMore ? (
                  "Scroll for more pets"
                ) : (
                  "You have seen all matching pets"
                )}
              </div>
            )}
          </div>
        </div>
      </main>

      {/* Mobile Filters Drawer */}
      {showMobileFilters && (
        <div className="fixed inset-0 z-50 flex justify-end lg:hidden">
          <div className="fixed inset-0 bg-black/50 backdrop-blur-xs" onClick={() => setShowMobileFilters(false)} />
          <div className="relative z-10 h-full w-full max-w-xs overflow-y-auto overscroll-contain bg-white p-5 shadow-2xl">
            <div className="mb-4 flex items-center justify-between">
              <span className="text-base font-extrabold">Filters</span>
              <ActionButton onClick={() => setShowMobileFilters(false)} className="rounded-lg p-1.5 hover:bg-neutral-100">
                <X className="h-5 w-5" />
              </ActionButton>
            </div>
            {FilterPanel}
            <ActionButton
              onClick={() => setShowMobileFilters(false)}
              className="pb-btn-primary mt-5 w-full rounded-xl py-2.5 text-xs font-bold"
            >
              {!loading && !loadFailed && pets.length > 0 ? `Show ${pets.length} Pets` : "View Pets"}
            </ActionButton>
          </div>
        </div>
      )}

      {/* Quick Contact / Enquiry Modal */}
      {enquiryPet && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/55 p-4 backdrop-blur-xs">
          <div className="pb-card relative max-h-[calc(100dvh-2rem)] w-full max-w-md overflow-y-auto p-6 shadow-2xl">
            <ActionButton
              onClick={() => setEnquiryPet(null)}
              className="absolute right-4 top-4 rounded-lg p-1.5 hover:bg-neutral-100"
            >
              <X className="h-4 w-4" />
            </ActionButton>
            <h2 className="text-lg font-extrabold">Contact {enquiryPet.shop_name}</h2>
            <p className="mt-0.5 text-xs" style={{ color: "var(--pb-on-surface-muted)" }}>
              Enquiring about <strong>{enquiryPet.pet_name || enquiryPet.breed_name}</strong> ({enquiryPet.breed_name}, {enquiryPet.age_label})
            </p>

            {/* Quick Call / WhatsApp buttons */}
            <div className="mt-3 flex gap-2">
              {enquiryPet.shop_phone && (
                <a
                  href={`tel:${enquiryPet.shop_phone}`}
                  onClick={() => trackEvent("contact_click", window.location.pathname, { listing_id: enquiryPet.id, channel: "call" })}
                  className="inline-flex flex-1 items-center justify-center gap-1.5 rounded-xl border py-2 text-xs font-bold hover:bg-neutral-50"
                  style={{ borderColor: "var(--pb-border)" }}
                >
                  <Phone className="h-3.5 w-3.5" style={{ color: "var(--pb-primary)" }} /> Call Shop
                </a>
              )}
              {enquiryPet.whatsapp_number && (
                <a
                  href={`https://wa.me/${enquiryPet.whatsapp_number.replace(/[^0-9]/g, "")}?text=${encodeURIComponent(`Hi ${enquiryPet.shop_name}, I saw ${enquiryPet.pet_name || enquiryPet.breed_name} (${enquiryPet.breed_name}) on Uyimo Pet Discovery. Is it available?`)}`}
                  onClick={() => trackEvent("contact_click", window.location.pathname, { listing_id: enquiryPet.id, channel: "whatsapp" })}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex flex-1 items-center justify-center gap-1.5 rounded-xl bg-emerald-600 py-2 text-xs font-bold text-white hover:bg-emerald-700"
                >
                  <MessageCircle className="h-3.5 w-3.5" /> WhatsApp
                </a>
              )}
            </div>

            <ActionForm onSubmit={handleSubmitEnquiry} className="mt-4 space-y-3 text-xs">
              <input
                required
                placeholder="Your Full Name *"
                value={enqName}
                onChange={(e) => setEnqName(e.target.value)}
                className="w-full rounded-xl border px-3 py-2.5"
                style={{ borderColor: "var(--pb-border)" }}
              />
              <input
                required
                placeholder="Your Phone Number *"
                value={enqPhone}
                onChange={(e) => setEnqPhone(e.target.value)}
                className="w-full rounded-xl border px-3 py-2.5"
                style={{ borderColor: "var(--pb-border)" }}
              />
              <textarea
                rows={3}
                placeholder="Ask about visiting the shop, vaccination card, or price..."
                value={enqMsg}
                onChange={(e) => setEnqMsg(e.target.value)}
                className="w-full rounded-xl border px-3 py-2.5"
                style={{ borderColor: "var(--pb-border)" }}
              />
              <ActionButton
                type="submit"
                disabled={submittingEnq}
                className="pb-btn-primary inline-flex w-full items-center justify-center gap-1.5 rounded-xl py-2.5 text-xs font-extrabold disabled:opacity-60"
              >
                <Send className="h-3.5 w-3.5" /> {submittingEnq ? "Sending..." : "Submit Enquiry to Shop"}
              </ActionButton>
            </ActionForm>
          </div>
        </div>
      )}

      <StorefrontFooter />
    </div>
  );
}
