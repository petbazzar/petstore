"use client";

import { ActionButton } from "@/components/ActionControls";

import React, { Suspense, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useSearchParams, useRouter } from "next/navigation";
import {
  Search,
  SlidersHorizontal,
  Store,
  X,
  Check,
  Sparkles,
  Tag,
  IndianRupee,
  PawPrint,
  Package,
  Percent,
  Truck,
} from "lucide-react";
import { StorefrontHeader } from "@/components/StorefrontHeader";
import { StorefrontFooter } from "@/components/StorefrontFooter";
import { StorefrontLoadError } from "@/components/StorefrontLoadError";
import { LocationGate } from "@/components/LocationModal";
import { Pager } from "@/components/Pager";
import { formatINR, variantDisplayLabel } from "@/lib/api";
import { useStorefrontRequest } from "@/lib/useStorefrontRequest";
import { useApp } from "@/context/AppContext";
import { ShopComingSoon } from "@/components/ShopComingSoon";
import { ShopQuickAdd } from "@/components/ShopQuickAdd";

const PAGE_SIZE = 24;

const PRICE_PRESETS = [
  { label: "Any Price", min: "", max: "" },
  { label: "Under ₹500", min: "", max: "500" },
  { label: "₹500 – ₹1,500", min: "500", max: "1500" },
  { label: "₹1,500 – ₹3,000", min: "1500", max: "3000" },
  { label: "₹3,000 & Above", min: "3000", max: "" },
];

const DISCOUNT_PRESETS = [
  { label: "Any Discount", value: "" },
  { label: "10% & above", value: "10" },
  { label: "25% & above", value: "25" },
  { label: "50% & above", value: "50" },
];

const CONCERN_LABELS: Record<string, string> = {
  "tick-flea": "Tick & Flea",
  deworming: "Deworming",
  "skin-coat": "Skin & Coat",
  digestion: "Digestion",
  hairball: "Hairball Control",
  dental: "Dental Care",
  joint: "Joint & Bones",
  immunity: "Immunity & Vitamins",
  urinary: "Urinary & Kidney",
  "ear-eye": "Ear & Eye",
  wound: "Wound & First Aid",
  liver: "Liver Care",
  training: "Training",
};

// `onlyForPets` restricts a group to species where it's meaningful — breed
// size is a dog food concept; cats, birds and small pets never facet on it.
const FACET_GROUPS: { key: string; label: string; onlyForPets?: string[] }[] = [
  { key: "life_stage", label: "Life Stage" },
  { key: "breed_size", label: "Breed Size", onlyForPets: ["dogs"] },
  { key: "special_diet", label: "Special Diet" },
  { key: "concern", label: "Health Concern" },
];

const FACET_VALUE_LABELS: Record<string, Record<string, string>> = {
  life_stage: { puppy: "Puppy", kitten: "Kitten", adult: "Adult", senior: "Senior", "all-stages": "All Stages" },
  breed_size: { small: "Small / Mini", medium: "Medium", large: "Large / Maxi", giant: "Giant" },
  special_diet: {
    "grain-free": "Grain-Free",
    "gluten-free": "Gluten-Free",
    vegetarian: "Vegetarian",
    hypoallergenic: "Hypoallergenic",
    "weight-management": "Weight Management",
    "vet-diet": "Vet / Prescription Diet",
    "high-protein": "High Protein",
    "low-glycemic": "Low Glycemic",
    sterilised: "Sterilised / Neutered",
    indoor: "Indoor / Less Active",
  },
  concern: CONCERN_LABELS,
};

const facetLabel = (group: string, value: string) =>
  FACET_VALUE_LABELS[group]?.[value] || value.replace(/-/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());

// Filters whose options only make sense inside one species — cleared whenever
// the pet context changes.
const PET_SCOPED_RESET: Record<string, string> = {
  category: "", subcategory: "", for_pet: "",
  brand: "", tags: "", tag: "", pack_size: "",
  life_stage: "", breed_size: "", diet: "", concern: "",
};

// Life stage derived from a saved pet profile (Shop-for-my-pet).
function lifeStageFor(petSlug: string, ageMonths: number): string {
  if (petSlug === "cats") return ageMonths <= 12 ? "kitten" : ageMonths >= 84 ? "senior" : "adult";
  return ageMonths <= 15 ? "puppy" : ageMonths >= 84 ? "senior" : "adult";
}

// Rough weight-band mapping; only applied when the breed-size facet exists.
function breedSizeFor(weightKg: number): string {
  if (weightKg < 10) return "small";
  if (weightKg < 25) return "medium";
  if (weightKg <= 45) return "large";
  return "giant";
}

function ProductsContent() {
  const searchParams = useSearchParams();
  const router = useRouter();
  const { user, locality, shopSite } = useApp();

  // ---- URL is the single source of truth for every filter ----
  // `router.replace` resolves asynchronously, so committed `searchParams` lag
  // behind the user's taps — most visible on mobile, where successive taps would
  // build on a stale URL and silently drop each other's changes. Keep the latest
  // intended query string optimistically so taps compose and checkboxes don't
  // flicker back to their old value while the router catches up.
  const committedQs = searchParams.toString();
  const pendingQs = useRef<string | null>(null);
  const inflight = useRef<Set<string>>(new Set());
  const reconciled = useRef(committedQs);
  // Bumping this re-renders immediately so optimistic filter state is painted
  // before the router commits the new URL.
  const [, bumpRevision] = useState(0);
  if (reconciled.current !== committedQs) {
    reconciled.current = committedQs;
    if (committedQs === pendingQs.current) {
      // The router caught up with our newest write.
      pendingQs.current = null;
      inflight.current.clear();
    } else if (inflight.current.has(committedQs)) {
      // An earlier write landed while a newer one is still navigating — keep it.
      inflight.current.delete(committedQs);
    } else {
      // External navigation (header links, back/forward) supersedes our writes.
      pendingQs.current = null;
      inflight.current.clear();
    }
  }
  const liveParams = new URLSearchParams(pendingQs.current ?? committedQs);

  const get = (k: string) => liveParams.get(k) || "";
  const getCsv = (k: string) => get(k).split(",").filter(Boolean);

  const pet = get("pet");
  const category = get("category");
  const subcategory = get("subcategory");
  const selectedBrands = getCsv("brand");
  const selectedTags = [...new Set([...getCsv("tags"), ...(get("tag") ? [get("tag")] : [])])];
  const selectedFacets: Record<string, string[]> = {
    life_stage: getCsv("life_stage"),
    breed_size: getCsv("breed_size"),
    special_diet: getCsv("diet"),
    concern: getCsv("concern"),
  };
  const selectedPackSizes = getCsv("pack_size");
  const minPrice = get("min_price");
  const maxPrice = get("max_price");
  const minDiscount = get("min_discount");
  const inStockOnly = get("in_stock") === "true";
  const deliverableOnly = get("deliverable_only") === "true";
  const shopId = get("shop_id");
  const shopName = get("shop");
  const forPet = get("for_pet");
  const sort = get("sort") || "featured";
  const page = Math.max(1, parseInt(get("page") || "1", 10) || 1);

  // Free-text inputs: local state debounced into the URL.
  const [q, setQ] = useState(get("q"));
  const [minPriceInput, setMinPriceInput] = useState(minPrice);
  const [maxPriceInput, setMaxPriceInput] = useState(maxPrice);
  const [brandSearch, setBrandSearch] = useState("");
  const [mobileFilterOpen, setMobileFilterOpen] = useState(false);
  const debounceTimers = useRef<Record<string, ReturnType<typeof setTimeout>>>({});

  // Keep the page behind the mobile filter drawer from scrolling.
  useEffect(() => {
    if (!mobileFilterOpen) return;
    const previous = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    return () => {
      document.body.style.overflow = previous;
    };
  }, [mobileFilterOpen]);

  // External navigation (header links) refreshes text inputs.
  useEffect(() => {
    setQ(get("q"));
    setMinPriceInput(get("min_price"));
    setMaxPriceInput(get("max_price"));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [searchParams]);

  const updateParams = (changes: Record<string, string>, resetPage = true) => {
    const base = pendingQs.current ?? searchParams.toString();
    const p = new URLSearchParams(base);
    Object.entries(changes).forEach(([k, v]) => (v ? p.set(k, v) : p.delete(k)));
    if (resetPage) p.delete("page");
    const next = p.toString();
    if (next === base) return;
    pendingQs.current = next;
    inflight.current.add(next);
    bumpRevision((v) => v + 1);
    router.replace(next ? `/products?${next}` : "/products", { scroll: false });
  };

  const toggleCsv = (key: string, value: string) => {
    const current = new Set(getCsv(key));
    current.has(value) ? current.delete(value) : current.add(value);
    updateParams({ [key]: [...current].join(",") });
  };

  // Tags also honor the legacy single `tag` param — clearing it when writing `tags`.
  const toggleTag = (value: string) => {
    const current = new Set(selectedTags);
    current.has(value) ? current.delete(value) : current.add(value);
    updateParams({ tags: [...current].join(","), tag: "" });
  };

  const debouncedParam = (key: string, value: string) => {
    clearTimeout(debounceTimers.current[key]);
    debounceTimers.current[key] = setTimeout(() => updateParams({ [key]: value }), 350);
  };

  // Switching species resets every pet-scoped filter — leftover picks like
  // life_stage=puppy or breed_size=large make the new species' facet counts
  // collapse to zero and the sidebar looks empty.
  const selectPet = (newPet: string) => {
    updateParams({ ...PET_SCOPED_RESET, pet: newPet });
  };

  const applyMyPet = (p: any) => {
    const slug = p.pet_type_slug || "";
    const changes: Record<string, string> = { ...PET_SCOPED_RESET, pet: slug, for_pet: p.name };
    if (slug === "dogs" || slug === "cats") {
      const stage = lifeStageFor(slug, Number(p.age_months ?? 12));
      changes.life_stage = stage === "adult" ? "" : stage;
    } else {
      changes.life_stage = "";
    }
    const w = Number(p.weight_kg || 0);
    changes.breed_size = slug === "dogs" && w > 0 ? breedSizeFor(w) : "";
    updateParams(changes);
  };

  const clearAllFilters = () => {
    pendingQs.current = "";
    inflight.current.add("");
    bumpRevision((v) => v + 1);
    router.replace("/products", { scroll: false });
    setQ("");
    setMinPriceInput("");
    setMaxPriceInput("");
  };

  // ---- fetch ----
  const qs = new URLSearchParams();
  if (pet) qs.set("pet", pet);
  if (category) qs.set("category", category);
  if (subcategory) qs.set("subcategory", subcategory);
  if (selectedBrands.length) qs.set("brand", selectedBrands.join(","));
  if (selectedTags.length) qs.set("tags", selectedTags.join(","));
  if (selectedFacets.life_stage.length) qs.set("life_stage", selectedFacets.life_stage.join(","));
  if (selectedFacets.breed_size.length) qs.set("breed_size", selectedFacets.breed_size.join(","));
  if (selectedFacets.special_diet.length) qs.set("diet", selectedFacets.special_diet.join(","));
  if (selectedFacets.concern.length) qs.set("concern", selectedFacets.concern.join(","));
  if (selectedPackSizes.length) qs.set("pack_size", selectedPackSizes.join(","));
  if (minPrice) qs.set("min_price", minPrice);
  if (maxPrice) qs.set("max_price", maxPrice);
  if (minDiscount) qs.set("min_discount", minDiscount);
  if (inStockOnly) qs.set("in_stock", "true");
  if (deliverableOnly && locality) {
    qs.set("deliverable_only", "true");
    qs.set("lat", String(locality.lat));
    qs.set("lng", String(locality.lng));
    qs.set("pincode", locality.pincode || "");
  }
  const qParam = get("q");
  if (qParam) qs.set("q", qParam);
  // Shop-mode subdomain always pins to that shop, regardless of URL params.
  const effShopId = shopSite ? String(shopSite.shop_id) : shopId;
  if (effShopId) qs.set("shop_id", effShopId);
  qs.set("sort", sort);
  qs.set("page", String(page));
  qs.set("page_size", String(PAGE_SIZE));
  qs.set("variant_view", "1");

  const { data, latestData, loading, failed, retry } = useStorefrontRequest(`/api/storefront/products?${qs}`);
  const myPetsReq = useStorefrontRequest(user ? "/api/my-pets" : null);
  const myPets: any[] = myPetsReq.data?.pets || [];

  const filters = latestData?.filters;
  const facetGroups = filters?.facet_groups || {};
  const visibleFacetGroups = FACET_GROUPS.filter((g) => !g.onlyForPets || !pet || g.onlyForPets.includes(pet));
  const products = data?.products || [];
  const total = data?.total ?? products.length;
  const semanticCount = data?.semantic_count ?? 0;

  // If user navigated straight to a category (e.g. ?category=dog-food), sync effective pet
  useEffect(() => {
    if (!pet && data?.effective_pet) updateParams({ pet: data.effective_pet });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [pet, data]);

  const activeFilterCount =
    (pet ? 1 : 0) +
    (category ? 1 : 0) +
    (subcategory ? 1 : 0) +
    selectedBrands.length +
    selectedTags.length +
    Object.values(selectedFacets).reduce((n, v) => n + v.length, 0) +
    selectedPackSizes.length +
    (minPrice || maxPrice ? 1 : 0) +
    (minDiscount ? 1 : 0) +
    (inStockOnly ? 1 : 0) +
    (deliverableOnly ? 1 : 0) +
    (qParam ? 1 : 0) +
    (shopSite ? 0 : shopId ? 1 : 0);

  const brands = filters?.brands || [];
  const visibleBrands = brands.filter((b: any) =>
    b.name.toLowerCase().includes(brandSearch.toLowerCase())
  );

  const sectionTitle = (text: string, icon?: React.ReactNode) => (
    <h3 className="mb-2.5 flex items-center gap-1.5 text-xs font-extrabold uppercase tracking-wider" style={{ color: "var(--pb-on-surface-muted)" }}>
      {icon} {text}
    </h3>
  );

  const checkRow = (checked: boolean, onToggle: () => void, label: string, count?: number) => (
    <label key={label} className="flex cursor-pointer items-center justify-between rounded-lg px-2 py-2.5 text-xs hover:bg-neutral-100">
      <span className="flex items-center gap-2 font-medium">
        <input type="checkbox" checked={checked} onChange={onToggle} className="h-4 w-4 rounded accent-[var(--pb-primary)]" />
        {label}
      </span>
      {count !== undefined && <span className="text-[11px] opacity-60">({count})</span>}
    </label>
  );

  const FilterPanel = (
    <div className="space-y-6">
      {/* Categories — strictly scoped to selected pet */}
      <div>
        <div className="mb-2.5 flex items-center justify-between">
          <h3 className="text-xs font-extrabold uppercase tracking-wider" style={{ color: "var(--pb-on-surface-muted)" }}>
            {pet ? `${(filters?.pet_types || []).find((p: any) => p.slug === pet)?.name || ""} Categories` : "Categories"}
          </h3>
          {category && (
            <ActionButton onClick={() => updateParams({ category: "", subcategory: "" })} className="text-[11px] font-bold hover:underline" style={{ color: "var(--pb-secondary)" }}>
              Reset
            </ActionButton>
          )}
        </div>
        <div className="space-y-1">
          <ActionButton
            onClick={() => updateParams({ category: "", subcategory: "" })}
            className={`flex w-full items-center justify-between rounded-xl px-3 py-2 text-xs font-semibold transition ${!category ? "" : "hover:bg-neutral-100"}`}
            style={!category ? { backgroundColor: "var(--pb-primary-soft)", color: "var(--pb-primary-soft-text)" } : { color: "var(--pb-on-surface)" }}
          >
            <span>All Categories</span>
          </ActionButton>
          {(filters?.categories || []).map((c: any) => {
            const active = category === c.slug;
            return (
              <ActionButton
                key={c.id}
                onClick={() => updateParams(active ? { category: "", subcategory: "" } : { category: c.slug, subcategory: "" })}
                className={`flex w-full items-center justify-between rounded-xl px-3 py-2 text-left text-xs font-semibold transition ${active ? "" : "hover:bg-neutral-100"}`}
                style={active ? { backgroundColor: "var(--pb-primary-soft)", color: "var(--pb-primary-soft-text)" } : { color: "var(--pb-on-surface)" }}
              >
                <span className="truncate">{c.name}</span>
                <span className="ml-2 rounded-full bg-white/80 px-2 py-0.5 text-[10px] font-bold opacity-75">{c.product_count}</span>
              </ActionButton>
            );
          })}
        </div>
      </div>

      {/* Subcategories (when a category is chosen) */}
      {(filters?.subcategories || []).length > 0 && (
        <div className="border-t pt-5" style={{ borderColor: "var(--pb-border)" }}>
          {sectionTitle("Subcategory")}
          <div className="space-y-1">
            {(filters.subcategories || []).map((s: any) => {
              const active = subcategory === s.slug;
              return (
                <ActionButton
                  key={s.id}
                  onClick={() => updateParams({ subcategory: active ? "" : s.slug })}
                  className={`flex w-full items-center justify-between rounded-xl px-3 py-2 text-left text-xs font-semibold transition ${active ? "" : "hover:bg-neutral-100"}`}
                  style={active ? { backgroundColor: "var(--pb-primary-soft)", color: "var(--pb-primary-soft-text)" } : { color: "var(--pb-on-surface)" }}
                >
                  <span className="truncate">{s.name}</span>
                  <span className="ml-2 rounded-full bg-white/80 px-2 py-0.5 text-[10px] font-bold opacity-75">{s.product_count}</span>
                </ActionButton>
              );
            })}
          </div>
        </div>
      )}

      {/* Typed facet groups: life stage, breed size, special diet, concern */}
      {visibleFacetGroups.map(({ key, label }) => {
        const options = facetGroups[key] || [];
        if (!options.length) return null;
        return (
          <div key={key} className="border-t pt-5" style={{ borderColor: "var(--pb-border)" }}>
            {sectionTitle(label, <PawPrint className="h-3.5 w-3.5" />)}
            <div className="space-y-1">
              {options.map((o: any) =>
                checkRow(
                  selectedFacets[key].includes(o.value),
                  () => toggleCsv(key === "special_diet" ? "diet" : key, o.value),
                  facetLabel(key, o.value),
                  o.product_count
                )
              )}
            </div>
          </div>
        );
      })}

      {/* Price Range */}
      <div className="border-t pt-5" style={{ borderColor: "var(--pb-border)" }}>
        {sectionTitle("Shop Price Range", <IndianRupee className="h-3.5 w-3.5" />)}
        <div className="space-y-1.5">
          {PRICE_PRESETS.map((pr) => {
            const active = minPrice === pr.min && maxPrice === pr.max;
            return (
              <ActionButton
                key={pr.label}
                onClick={() => { setMinPriceInput(pr.min); setMaxPriceInput(pr.max); updateParams({ min_price: pr.min, max_price: pr.max }); }}
                className={`flex w-full items-center justify-between rounded-xl px-3 py-2 text-xs font-semibold transition ${active ? "" : "hover:bg-neutral-100"}`}
                style={active ? { backgroundColor: "var(--pb-primary-soft)", color: "var(--pb-primary-soft-text)" } : { color: "var(--pb-on-surface)" }}
              >
                <span>{pr.label}</span>
                {active && <Check className="h-3.5 w-3.5" />}
              </ActionButton>
            );
          })}
        </div>
        <div className="mt-3 grid grid-cols-2 gap-2">
          <input
            type="number"
            placeholder="Min ₹"
            value={minPriceInput}
            onChange={(e) => { setMinPriceInput(e.target.value); debouncedParam("min_price", e.target.value); }}
            className="w-full rounded-xl border bg-white px-2.5 py-2 text-base outline-none lg:py-1.5 lg:text-xs"
            style={{ borderColor: "var(--pb-border)" }}
          />
          <input
            type="number"
            placeholder="Max ₹"
            value={maxPriceInput}
            onChange={(e) => { setMaxPriceInput(e.target.value); debouncedParam("max_price", e.target.value); }}
            className="w-full rounded-xl border bg-white px-2.5 py-2 text-base outline-none lg:py-1.5 lg:text-xs"
            style={{ borderColor: "var(--pb-border)" }}
          />
        </div>
      </div>

      {/* Discount */}
      <div className="border-t pt-5" style={{ borderColor: "var(--pb-border)" }}>
        {sectionTitle("Discount", <Percent className="h-3.5 w-3.5" />)}
        <div className="space-y-1.5">
          {DISCOUNT_PRESETS.map((d) => {
            const active = minDiscount === d.value;
            return (
              <ActionButton
                key={d.label}
                onClick={() => updateParams({ min_discount: d.value })}
                className={`flex w-full items-center justify-between rounded-xl px-3 py-2 text-xs font-semibold transition ${active ? "" : "hover:bg-neutral-100"}`}
                style={active ? { backgroundColor: "var(--pb-primary-soft)", color: "var(--pb-primary-soft-text)" } : { color: "var(--pb-on-surface)" }}
              >
                <span>{d.label}</span>
                {active && <Check className="h-3.5 w-3.5" />}
              </ActionButton>
            );
          })}
        </div>
      </div>

      {/* Pack size */}
      {(filters?.pack_sizes || []).some((b: any) => b.product_count > 0) && (
        <div className="border-t pt-5" style={{ borderColor: "var(--pb-border)" }}>
          {sectionTitle("Pack Size", <Package className="h-3.5 w-3.5" />)}
          <div className="space-y-1">
            {(filters.pack_sizes || []).map((b: any) =>
              checkRow(
                selectedPackSizes.includes(b.band),
                () => toggleCsv("pack_size", b.band),
                b.label,
                b.product_count
              )
            )}
          </div>
        </div>
      )}

      {/* Remaining free-form tags */}
      {(filters?.tags || []).length > 0 && (
        <div className="border-t pt-5" style={{ borderColor: "var(--pb-border)" }}>
          {sectionTitle("More Filters", <Sparkles className="h-3.5 w-3.5" />)}
          <div className="flex flex-wrap gap-1.5">
            {(filters?.tags || []).map((t: any) => {
              const active = selectedTags.includes(t.tag_name);
              return (
                <ActionButton
                  key={t.tag_name}
                  onClick={() => toggleTag(t.tag_name)}
                  className="rounded-full border px-2.5 py-1 text-[11px] font-bold transition"
                  style={
                    active
                      ? { backgroundColor: "var(--pb-primary)", color: "#fff", borderColor: "var(--pb-primary)" }
                      : { backgroundColor: "#fff", borderColor: "var(--pb-border)", color: "var(--pb-on-surface)" }
                  }
                >
                  {t.tag_name} ({t.product_count})
                </ActionButton>
              );
            })}
          </div>
        </div>
      )}

      {/* Multi-select brands */}
      {(brands.length > 0 || selectedBrands.length > 0) && (
        <div className="border-t pt-5" style={{ borderColor: "var(--pb-border)" }}>
          <div className="mb-2 flex items-center justify-between">
            <h3 className="flex items-center gap-1.5 text-xs font-extrabold uppercase tracking-wider" style={{ color: "var(--pb-on-surface-muted)" }}>
              <Tag className="h-3.5 w-3.5" /> Brands{brands.length > 0 && ` (${brands.length})`}
            </h3>
            {selectedBrands.length > 0 && (
              <ActionButton onClick={() => updateParams({ brand: "" })} className="text-[11px] font-bold hover:underline" style={{ color: "var(--pb-secondary)" }}>
                Clear
              </ActionButton>
            )}
          </div>
          <input
            value={brandSearch}
            onChange={(e) => setBrandSearch(e.target.value)}
            placeholder="Search brands..."
            className="mb-2.5 w-full rounded-xl border bg-white px-2.5 py-2 text-base outline-none lg:py-1.5 lg:text-xs"
            style={{ borderColor: "var(--pb-border)" }}
          />
          <div className="max-h-52 space-y-1 overflow-y-auto pr-1">
            {visibleBrands.map((b: any) =>
              checkRow(selectedBrands.includes(b.slug), () => toggleCsv("brand", b.slug), b.name, b.product_count)
            )}
          </div>
        </div>
      )}

      {/* Availability */}
      <div className="border-t pt-5" style={{ borderColor: "var(--pb-border)" }}>
        {sectionTitle("Availability")}
        <div className="space-y-2">
          <label className="flex cursor-pointer items-center justify-between rounded-xl border bg-white p-3 text-xs font-bold" style={{ borderColor: "var(--pb-border)" }}>
            <span>In stock at Madurai shops</span>
            <input
              type="checkbox"
              checked={inStockOnly}
              onChange={(e) => updateParams({ in_stock: e.target.checked ? "true" : "" })}
              className="h-4 w-4 accent-[var(--pb-primary)]"
            />
          </label>
          <label
            className={`flex items-center justify-between rounded-xl border bg-white p-3 text-xs font-bold ${locality ? "cursor-pointer" : "cursor-not-allowed opacity-50"}`}
            style={{ borderColor: "var(--pb-border)" }}
            title={locality ? `Shows only products stocked by shops that deliver to ${locality.name}` : "Set your location to use this filter"}
          >
            <span className="flex items-center gap-1.5">
              <Truck className="h-3.5 w-3.5" /> Delivers to {locality ? locality.name.split(",")[0] : "you"}
            </span>
            <input
              type="checkbox"
              checked={deliverableOnly}
              disabled={!locality}
              onChange={(e) => updateParams({ deliverable_only: e.target.checked ? "true" : "" })}
              className="h-4 w-4 accent-[var(--pb-primary)]"
            />
          </label>
        </div>
      </div>
    </div>
  );

  const chip = (label: string, onClear: () => void, key: string) => (
    <ActionButton key={key} onClick={onClear} className="inline-flex items-center gap-1 rounded-full px-3 py-1 text-xs font-bold" style={{ backgroundColor: "var(--pb-primary-soft)", color: "var(--pb-primary-soft-text)" }}>
      {label} <X className="h-3 w-3" />
    </ActionButton>
  );

  if (!locality) {
    return (
      <div className="min-h-screen flex flex-col">
        <StorefrontHeader />
        <main className="flex-1 px-4 py-12">
          <LocationGate message="Set your delivery location to browse products with exact delivery distance and shop availability." />
        </main>
        <StorefrontFooter />
      </div>
    );
  }

  return (
    <div className="min-h-screen flex flex-col">
      <StorefrontHeader />

      <main className="mx-auto w-full max-w-7xl flex-1 px-4 py-6 sm:px-6 sm:py-8">
        {/* Title + search + sort */}
        <div className="mb-6 flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-extrabold tracking-tight sm:text-3xl">
              {pet
                ? `${(filters?.pet_types || []).find((p: any) => p.slug === pet)?.name || "Pet"} Supplies`
                : "Shop All Pet Supplies"}
            </h1>
            {(loading || total > 0) && (
              <p role="status" className="mt-1 text-sm" style={{ color: "var(--pb-on-surface-muted)" }}>
                {loading ? "Loading catalog..." : shopSite
                  ? `${total} ${total === 1 ? "product" : "products"}`
                  : `${total} ${total === 1 ? "product" : "products"}${semanticCount > 0 ? " · includes closest matches" : ""} · Prices set independently by verified Madurai shops`}
              </p>
            )}
            <div className="mt-2 flex flex-wrap items-center gap-2">
              {shopSite ? (
                <span
                  className="inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-bold"
                  style={{ borderColor: "var(--pb-primary)", color: "var(--pb-primary)" }}
                >
                  <Store className="h-3 w-3" />
                  Sold by {shopSite.name}
                </span>
              ) : shopId && (
                <ActionButton
                  onClick={() => updateParams({ shop_id: "", shop: "" })}
                  className="inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-bold hover:bg-neutral-50"
                  style={{ borderColor: "var(--pb-border)", color: "var(--pb-primary)" }}
                  title="Clear shop filter"
                >
                  <Store className="h-3 w-3" />
                  Sold by {shopName || `shop #${shopId}`}
                  <X className="h-3 w-3" />
                </ActionButton>
              )}
              {forPet && (
                <span className="inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-bold" style={{ backgroundColor: "var(--pb-primary-soft)", color: "var(--pb-primary-soft-text)" }}>
                  <PawPrint className="h-3 w-3" /> Shopping for {forPet}
                </span>
              )}
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <div className="flex items-center rounded-xl border bg-white px-3 py-2" style={{ borderColor: "var(--pb-border)" }}>
              <Search className="mr-2 h-4 w-4 opacity-50" />
              <input
                value={q}
                onChange={(e) => { setQ(e.target.value); debouncedParam("q", e.target.value); }}
                placeholder="Search products, brands..."
                className="w-40 text-base outline-none sm:w-52 lg:text-sm"
              />
              {q && (
                <ActionButton onClick={() => { setQ(""); updateParams({ q: "" }); }} className="ml-1 opacity-50 hover:opacity-100">
                  <X className="h-3.5 w-3.5" />
                </ActionButton>
              )}
            </div>

            <select
              value={sort}
              onChange={(e) => updateParams({ sort: e.target.value === "featured" ? "" : e.target.value })}
              className="rounded-xl border bg-white px-3 py-2 text-xs font-bold outline-none sm:text-sm"
              style={{ borderColor: "var(--pb-border)" }}
            >
              <option value="featured">Sort: Featured</option>
              <option value="popular">Most Popular</option>
              <option value="discount">Biggest Discount</option>
              <option value="price_asc">Price: Low to High</option>
              <option value="price_desc">Price: High to Low</option>
              <option value="newest">Newest Added</option>
            </select>

            <ActionButton
              onClick={() => setMobileFilterOpen(true)}
              className="inline-flex items-center gap-1.5 rounded-xl border bg-white px-3.5 py-2 text-xs font-bold lg:hidden"
              style={{ borderColor: "var(--pb-primary)", color: "var(--pb-primary)" }}
            >
              <SlidersHorizontal className="h-4 w-4" />
              Filters {activeFilterCount > 0 && `(${activeFilterCount})`}
            </ActionButton>
          </div>
        </div>

        {/* Pet switcher + saved pets */}
        <div className="mb-4 flex gap-2 overflow-x-auto pb-1">
          {(filters?.pet_types || []).length > 1 && (
            <>
              <ActionButton
                onClick={() => selectPet("")}
                className="shrink-0 rounded-full border px-4 py-2 text-xs font-bold transition"
                style={!pet ? { backgroundColor: "var(--pb-primary)", color: "#fff", borderColor: "var(--pb-primary)" } : { backgroundColor: "#fff", borderColor: "var(--pb-border)", color: "var(--pb-on-surface)" }}
              >
                All Pets
              </ActionButton>
              {(filters?.pet_types || []).map((pt: any) => {
                const active = pet === pt.slug;
                return (
                  <ActionButton
                    key={pt.id}
                    onClick={() => selectPet(pt.slug)}
                    className="flex shrink-0 items-center gap-2 rounded-full border py-1.5 pl-1.5 pr-4 text-xs font-bold transition"
                    style={active ? { backgroundColor: "var(--pb-primary)", color: "#fff", borderColor: "var(--pb-primary)" } : { backgroundColor: "#fff", borderColor: "var(--pb-border)", color: "var(--pb-on-surface)" }}
                  >
                    <img src={pt.image_url} alt={pt.name} className="h-6 w-6 rounded-full object-cover" />
                    <span>{pt.name}</span>
                    <span className="opacity-70">({pt.product_count})</span>
                  </ActionButton>
                );
              })}
            </>
          )}
          {myPets.length > 0 && (
            <>
              <span className="mx-1 w-px shrink-0 self-stretch" style={{ backgroundColor: "var(--pb-border)" }} />
              {myPets.map((p: any) => {
                const active = forPet === p.name;
                return (
                  <ActionButton
                    key={`mine-${p.id}`}
                    onClick={() => (active ? updateParams({ for_pet: "", life_stage: "", breed_size: "" }) : applyMyPet(p))}
                    className="flex shrink-0 items-center gap-2 rounded-full border py-1.5 pl-1.5 pr-4 text-xs font-bold transition"
                    style={active ? { backgroundColor: "var(--pb-secondary)", color: "#fff", borderColor: "var(--pb-secondary)" } : { backgroundColor: "#fff", borderColor: "var(--pb-secondary)", color: "var(--pb-secondary)" }}
                    title={active ? `Stop shopping for ${p.name}` : `Filter for ${p.name} (${p.pet_type_name || "pet"}${p.breed ? ` · ${p.breed}` : ""})`}
                  >
                    <PawPrint className="h-4 w-4" />
                    <span>For {p.name}</span>
                  </ActionButton>
                );
              })}
            </>
          )}
        </div>

        {/* Shop by concern — thematic quick filters scoped to the current pet */}
        {(facetGroups.concern || []).length > 0 && (
          <div className="mb-4 flex items-center gap-2 overflow-x-auto pb-1">
            <span className="shrink-0 text-[11px] font-extrabold uppercase tracking-wider" style={{ color: "var(--pb-on-surface-muted)" }}>
              Shop by concern
            </span>
            {facetGroups.concern.map((o: any) => {
              const active = selectedFacets.concern.includes(o.value);
              return (
                <ActionButton
                  key={o.value}
                  onClick={() => toggleCsv("concern", o.value)}
                  className="shrink-0 rounded-full border px-3.5 py-1.5 text-xs font-bold transition"
                  style={active ? { backgroundColor: "var(--pb-primary)", color: "#fff", borderColor: "var(--pb-primary)" } : { backgroundColor: "#fff", borderColor: "var(--pb-border)", color: "var(--pb-on-surface)" }}
                >
                  {facetLabel("concern", o.value)}
                  <span className="opacity-60"> ({o.product_count})</span>
                </ActionButton>
              );
            })}
          </div>
        )}

        {/* Active filter chips */}
        {activeFilterCount > 0 && (
          <div className="mb-5 flex flex-wrap items-center gap-2">
            <span className="text-xs font-bold" style={{ color: "var(--pb-on-surface-muted)" }}>Active Filters:</span>
            {category && chip(`Category: ${(filters?.categories || []).find((c: any) => c.slug === category)?.name || category}`, () => updateParams({ category: "", subcategory: "" }), "cat")}
            {subcategory && chip(`Subcategory: ${(filters?.subcategories || []).find((s: any) => s.slug === subcategory)?.name || subcategory}`, () => updateParams({ subcategory: "" }), "subcat")}
            {selectedBrands.map((bSlug) =>
              chip(`Brand: ${brands.find((b: any) => b.slug === bSlug)?.name || bSlug}`, () => toggleCsv("brand", bSlug), `b-${bSlug}`)
            )}
            {selectedTags.map((t) => chip(t, () => toggleTag(t), `t-${t}`))}
            {FACET_GROUPS.map(({ key }) =>
              selectedFacets[key].map((v) => chip(facetLabel(key, v), () => toggleCsv(key === "special_diet" ? "diet" : key, v), `${key}-${v}`))
            )}
            {selectedPackSizes.map((b) => chip(`Pack: ${(filters?.pack_sizes || []).find((x: any) => x.band === b)?.label || b}`, () => toggleCsv("pack_size", b), `p-${b}`))}
            {(minPrice || maxPrice) && chip(`Price: ${minPrice ? `₹${minPrice}` : "₹0"} – ${maxPrice ? `₹${maxPrice}` : "Any"}`, () => { setMinPriceInput(""); setMaxPriceInput(""); updateParams({ min_price: "", max_price: "" }); }, "price")}
            {minDiscount && chip(`Discount ≥ ${minDiscount}%`, () => updateParams({ min_discount: "" }), "disc")}
            {inStockOnly && chip("In stock", () => updateParams({ in_stock: "" }), "stock")}
            {deliverableOnly && chip("Delivers to me", () => updateParams({ deliverable_only: "" }), "deliv")}
            {qParam && chip(`Search: ${qParam}`, () => { setQ(""); updateParams({ q: "" }); }, "q")}
            <ActionButton onClick={clearAllFilters} className="ml-1 text-xs font-bold underline" style={{ color: "var(--pb-secondary)" }}>
              Clear All
            </ActionButton>
          </div>
        )}

        {/* Main 2-column layout */}
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
          <aside className="hidden lg:col-span-3 lg:block">
            <div className="pb-card sticky top-24 max-h-[calc(100vh-8rem)] overflow-y-auto p-5">
              <div className="mb-4 flex items-center justify-between border-b pb-3" style={{ borderColor: "var(--pb-border)" }}>
                <h2 className="flex items-center gap-1.5 text-sm font-extrabold">
                  <SlidersHorizontal className="h-4 w-4" /> Filters
                  {pet && (
                    <span className="font-bold" style={{ color: "var(--pb-on-surface-muted)" }}>
                      · {(filters?.pet_types || []).find((p: any) => p.slug === pet)?.name || pet}
                    </span>
                  )}
                </h2>
                {activeFilterCount > 0 && (
                  <ActionButton onClick={clearAllFilters} className="text-[11px] font-bold hover:underline" style={{ color: "var(--pb-secondary)" }}>
                    Clear all
                  </ActionButton>
                )}
              </div>
              {FilterPanel}
            </div>
          </aside>

          <div className="lg:col-span-9">
            {loading ? (
              <div className="grid grid-cols-2 gap-4 sm:grid-cols-3">
                {[...Array(9)].map((_, i) => (
                  <div key={i} className="h-72 animate-pulse rounded-2xl bg-neutral-200/70" />
                ))}
              </div>
            ) : failed ? (
              <StorefrontLoadError title="We couldn't load products" onRetry={retry} />
            ) : products.length === 0 && shopSite && !activeFilterCount ? (
              <ShopComingSoon what="products" />
            ) : products.length === 0 ? (
              <div className="pb-card p-12 text-center">
                <div role="status">
                  <p className="text-lg font-bold">{activeFilterCount ? "No products match your search or filters" : "No products to browse yet"}</p>
                  <p className="mt-1 text-sm" style={{ color: "var(--pb-on-surface-muted)" }}>
                    {activeFilterCount ? "Try a different search or clear your filters." : "Please check back later for products from local shops."}
                  </p>
                </div>
                {activeFilterCount > 0 && (
                  <ActionButton type="button" onClick={clearAllFilters} className="pb-btn-primary mt-5 rounded-xl px-6 py-2.5 text-sm font-bold">
                    Reset All Filters
                  </ActionButton>
                )}
              </div>
            ) : (
              <div className="grid grid-cols-2 gap-4 sm:grid-cols-3">
                {products.map((p: any) => (
                  <div
                    key={p.id}
                    className="pb-card group flex flex-col overflow-hidden transition hover:-translate-y-0.5 hover:shadow-md"
                  >
                    <Link href={`/products/${p.slug}${p.variant_id ? `?v=${p.variant_id}` : ""}`} className="flex flex-1 flex-col">
                    <div className="relative aspect-[4/3] overflow-hidden bg-neutral-100">
                      {p.image_url ? (
                        <img
                          src={p.image_url}
                          alt={p.name}
                          className="h-full w-full object-cover transition duration-500 group-hover:scale-105"
                        />
                      ) : (
                        <span className="flex h-full w-full items-center justify-center text-neutral-300">
                          <Package className="h-10 w-10" />
                        </span>
                      )}
                      {p.tags?.[0] && (
                        <span className="absolute left-2.5 top-2.5 rounded-full bg-white/95 px-2.5 py-0.5 text-[10px] font-bold shadow-sm" style={{ color: "var(--pb-primary)" }}>
                          {p.tags[0]}
                        </span>
                      )}
                      {p.semantic && (
                        <span className={`absolute left-2.5 ${p.tags?.[0] ? "top-9" : "top-2.5"} rounded-full bg-neutral-800/90 px-2.5 py-0.5 text-[10px] font-bold text-white shadow-sm`}>
                          Close match
                        </span>
                      )}
                      {p.discount_pct > 0 && (
                        <span className="absolute right-2.5 top-2.5 rounded-full bg-red-500 px-2 py-0.5 text-[10px] font-extrabold text-white shadow-sm">
                          {p.discount_pct}% OFF
                        </span>
                      )}
                    </div>
                    <div className="flex flex-1 flex-col p-3.5 sm:p-4">
                      <div className="flex items-center justify-between text-[11px] font-semibold" style={{ color: "var(--pb-on-surface-muted)" }}>
                        <span className="truncate">{p.brand_name}</span>
                        <span className="shrink-0">{p.subcategory_name || p.category_name}</span>
                      </div>
                      <h2 className="mt-1 line-clamp-2 text-sm font-bold leading-snug group-hover:underline">
                        {p.name}
                      </h2>
                      {p.variant_label && (
                        <div className="mt-0.5 truncate text-[11px] font-semibold" style={{ color: "var(--pb-on-surface-muted)" }}>
                          {variantDisplayLabel(p.variant_label, p.weight_grams)}
                        </div>
                      )}
                      <div className="mt-auto pt-3">
                        <div className="flex items-baseline justify-between">
                          {p.min_price_inr ? (
                            <div>
                              <span className="text-[10px] font-semibold uppercase tracking-wide opacity-65">Shop price from </span>
                              <div className="flex items-baseline gap-1.5">
                                <div className="text-base font-extrabold" style={{ color: "var(--pb-primary)" }}>
                                  {formatINR(p.min_price_inr)}
                                </div>
                                {p.min_mrp_inr > p.min_price_inr && (
                                  <div className="text-[11px] font-semibold line-through opacity-50">
                                    {formatINR(p.min_mrp_inr)}
                                  </div>
                                )}
                              </div>
                            </div>
                          ) : (
                            <span className="text-xs font-semibold text-amber-700">Awaiting local shop stock</span>
                          )}
                        </div>
                      </div>
                    </div>
                    </Link>
                    <ShopQuickAdd product={p} />
                  </div>
                ))}
              </div>
            )}
            {total > 0 && (
              <Pager page={page} pageSize={PAGE_SIZE} total={total} onPage={(n) => updateParams({ page: String(n) }, false)} />
            )}
          </div>
        </div>
      </main>

      {/* Mobile Slide-Over Filter Drawer */}
      {mobileFilterOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div className="fixed inset-0 bg-black/40" onClick={() => setMobileFilterOpen(false)} />
          <div className="relative z-10 flex h-full w-80 max-w-[85vw] flex-col bg-white shadow-2xl">
            <div className="flex items-center justify-between border-b px-5 py-4" style={{ borderColor: "var(--pb-border)" }}>
              <span className="font-extrabold">Filters</span>
              <ActionButton onClick={() => setMobileFilterOpen(false)} className="rounded-lg p-1 hover:bg-neutral-100">
                <X className="h-5 w-5" />
              </ActionButton>
            </div>
            <div className="flex-1 overflow-y-auto overscroll-contain p-5">{FilterPanel}</div>
            <div className="flex gap-2 border-t p-4" style={{ borderColor: "var(--pb-border)" }}>
              <ActionButton onClick={clearAllFilters} className="flex-1 rounded-xl border py-2.5 text-xs font-bold" style={{ borderColor: "var(--pb-border)" }}>
                Clear All
              </ActionButton>
              <ActionButton onClick={() => setMobileFilterOpen(false)} className="pb-btn-primary flex-1 rounded-xl py-2.5 text-xs font-bold">
                {total > 0 ? `Show ${total} ${total === 1 ? "Result" : "Results"}` : "View Results"}
              </ActionButton>
            </div>
          </div>
        </div>
      )}

      <StorefrontFooter />
    </div>
  );
}

export default function ProductsPage() {
  return (
    <Suspense fallback={<div className="min-h-screen p-12 text-center">Loading products...</div>}>
      <ProductsContent />
    </Suspense>
  );
}
