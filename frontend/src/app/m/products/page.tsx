"use client";

import React, { Suspense, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Check, Loader2, Package, PawPrint, Search, SlidersHorizontal, X } from "lucide-react";
import { LocationGate } from "@/components/LocationModal";
import { ActionButton } from "@/components/ActionControls";
import { Chip, EmptyState, ProductCardSkeleton, RetryCard, Sheet } from "@/components/mobile/ui";
import { ShopComingSoon } from "@/components/ShopComingSoon";
import { ShopQuickAdd } from "@/components/ShopQuickAdd";
import { useProducts } from "@/features/storefront/useProducts";
import type { FacetOption } from "@/features/storefront/api";
import { formatINR, variantDisplayLabel } from "@/lib/api";
import { useApp } from "@/context/AppContext";

const SORTS = [
  { key: "featured", label: "Featured" },
  { key: "popular", label: "Popular" },
  { key: "discount", label: "Best Discount" },
  { key: "price_asc", label: "Price: Low → High" },
  { key: "price_desc", label: "Price: High → Low" },
  { key: "newest", label: "Newest" },
];

const FACET_SECTIONS: { key: string; stateKey: string; label: string }[] = [
  { key: "life_stage", stateKey: "lifeStage", label: "Life Stage" },
  { key: "breed_size", stateKey: "breedSize", label: "Breed Size" },
  { key: "special_diet", stateKey: "diet", label: "Special Diet" },
  { key: "concern", stateKey: "concern", label: "Health Concern" },
];

const FACET_LABELS: Record<string, string> = {
  puppy: "Puppy",
  kitten: "Kitten",
  adult: "Adult",
  senior: "Senior",
  "all-stages": "All Stages",
  small: "Small",
  medium: "Medium",
  large: "Large",
  giant: "Giant",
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

function facetLabel(v: string) {
  return FACET_LABELS[v] || v.replace(/[-_]/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
}

function toggleIn(arr: string[], v: string) {
  return arr.includes(v) ? arr.filter((x) => x !== v) : [...arr, v];
}

function ProductsInner() {
  const { locality, shopSite } = useApp();
  const params = useSearchParams();
  const router = useRouter();

  const [q, setQ] = useState(params.get("q") || "");
  const [pet, setPet] = useState(params.get("pet") || "");
  const [category, setCategory] = useState(params.get("category") || "");
  const [subcategory, setSubcategory] = useState("");
  const [sort, setSort] = useState("featured");
  const [minPrice, setMinPrice] = useState("");
  const [maxPrice, setMaxPrice] = useState("");
  const [minDiscount, setMinDiscount] = useState("");
  const [brands, setBrands] = useState<string[]>([]);
  const [tags, setTags] = useState<string[]>([]);
  const [packSizes, setPackSizes] = useState<string[]>([]);
  const [lifeStage, setLifeStage] = useState<string[]>([]);
  const [breedSize, setBreedSize] = useState<string[]>([]);
  const [diet, setDiet] = useState<string[]>([]);
  const [concern, setConcern] = useState<string[]>([]);
  const [inStock, setInStock] = useState(false);
  const [deliverableOnly, setDeliverableOnly] = useState(false);
  const shopId = params.get("shop_id") || "";
  const shopName = params.get("shop") || "";

  const { items, filters, loading, loadingMore, failed, hasMore, loadMore, retry } = useProducts(
    {
      q: params.get("q") || "", pet, category, subcategory, sort,
      minPrice, maxPrice, minDiscount, shopId,
      brands, tags, packSizes, lifeStage, breedSize, diet, concern,
      inStock, deliverableOnly,
    },
    locality
  );

  const [filterOpen, setFilterOpen] = useState(false);
  const sentinelRef = useRef<HTMLDivElement | null>(null);

  // Auto-load the next page as the sentinel approaches the viewport.
  useEffect(() => {
    const el = sentinelRef.current;
    if (!el) return;
    const io = new IntersectionObserver(
      (entries) => {
        if (entries[0].isIntersecting && hasMore) void loadMore();
      },
      { rootMargin: "400px 0px" }
    );
    io.observe(el);
    return () => io.disconnect();
  }, [hasMore, loadMore]);

  const submitSearch = (e: React.FormEvent) => {
    e.preventDefault();
    const query = q.trim();
    router.replace(
      `/m/products?${new URLSearchParams({
        ...(query ? { q: query } : {}),
        ...(pet ? { pet } : {}),
        ...(category ? { category } : {}),
        ...(shopId ? { shop_id: shopId, shop: shopName } : {}),
      })}`
    );
  };

  if (!locality) {
    return (
      <div className="px-4 py-10">
        <LocationGate message="Set your delivery location to compare live prices and delivery distance across nearby shops." />
      </div>
    );
  }

  const petTypes: any[] = filters?.pet_types || [];
  const categories: any[] = filters?.categories || [];
  const subcategories: any[] = (filters?.subcategories || []).filter(
    (s: any) => !category || s.category_slug === category || s.parent_slug === category
  );
  const filterBrands = filters?.brands || [];
  const filterTags = filters?.tags || [];
  const filterPacks = filters?.pack_sizes || [];
  const facetGroups = filters?.facet_groups || {};
  const priceRange = filters?.price_range;
  // Breed size is a dog food concept — hide it for cats and other species.
  const facetSections = FACET_SECTIONS.filter((s) => s.key !== "breed_size" || !pet || pet === "dogs");
  const concernOptions: FacetOption[] = facetGroups.concern || [];

  const activeFilterCount =
    [subcategory, minPrice, maxPrice, minDiscount].filter(Boolean).length +
    brands.length + tags.length + packSizes.length +
    lifeStage.length + breedSize.length + diet.length + concern.length +
    (inStock ? 1 : 0) + (deliverableOnly ? 1 : 0) +
    (sort !== "featured" ? 1 : 0);

  const clearAll = () => {
    setSubcategory(""); setMinPrice(""); setMaxPrice(""); setMinDiscount("");
    setBrands([]); setTags([]); setPackSizes([]);
    setLifeStage([]); setBreedSize([]); setDiet([]); setConcern([]);
    setInStock(false); setDeliverableOnly(false); setSort("featured");
  };

  // Switching species resets every pet-scoped filter — leftover picks like
  // life_stage=puppy or breed_size=large would collapse the new species'
  // facet counts to zero and make the sheet look empty.
  const selectPet = (slug: string) => {
    setPet(slug === pet ? "" : slug);
    setCategory(""); setSubcategory("");
    setBrands([]); setTags([]); setPackSizes([]);
    setLifeStage([]); setBreedSize([]); setDiet([]); setConcern([]);
  };

  const facetState: Record<string, [string[], React.Dispatch<React.SetStateAction<string[]>>]> = {
    lifeStage: [lifeStage, setLifeStage],
    breedSize: [breedSize, setBreedSize],
    diet: [diet, setDiet],
    concern: [concern, setConcern],
  };

  const multiChips = (
    selected: string[],
    setter: React.Dispatch<React.SetStateAction<string[]>>,
    options: { value: string; label: string; count?: number }[]
  ) => (
    <div className="flex flex-wrap gap-2">
      {options.map((o) => (
        <Chip key={o.value} active={selected.includes(o.value)} onClick={() => setter((prev) => toggleIn(prev, o.value))}>
          {o.label}{o.count != null ? ` (${o.count})` : ""}
        </Chip>
      ))}
    </div>
  );

  const sectionTitle = (t: string) => (
    <div className="mb-2.5 text-xs font-extrabold uppercase tracking-wide" style={{ color: "var(--pb-on-surface-muted)" }}>{t}</div>
  );

  const toggleRow = (label: string, desc: string, value: boolean, onChange: (v: boolean) => void) => (
    <button
      type="button"
      onClick={() => onChange(!value)}
      className="flex w-full items-center justify-between rounded-xl px-3 py-3 text-left"
      style={value ? { backgroundColor: "var(--pb-primary-soft)" } : undefined}
    >
      <span>
        <span className="block text-sm font-bold">{label}</span>
        <span className="block text-[11px]" style={{ color: "var(--pb-on-surface-muted)" }}>{desc}</span>
      </span>
      <span
        className={`flex h-6 w-11 shrink-0 items-center rounded-full p-0.5 transition ${value ? "justify-end" : "justify-start"}`}
        style={{ backgroundColor: value ? "var(--pb-primary)" : "var(--pb-border)" }}
      >
        <span className="h-5 w-5 rounded-full bg-white shadow" />
      </span>
    </button>
  );

  return (
    <div className="pb-6">
      {/* Sticky search + chips — stays pinned while the grid scrolls */}
      <div className="sticky top-0 z-30 pb-1" style={{ backgroundColor: "var(--pb-surface)" }}>
        <form onSubmit={submitSearch} className="mx-4 mt-2 flex items-center gap-2 rounded-2xl border px-4 py-3 shadow-sm" style={{ borderColor: "var(--pb-border)", backgroundColor: "var(--pb-surface-card)" }}>
          <Search className="h-5 w-5 shrink-0" style={{ color: "var(--pb-on-surface-muted)" }} />
          <input
            value={q}
            onChange={(e) => setQ(e.target.value)}
            placeholder="Search food, treats, toys…"
            className="w-full bg-transparent text-sm outline-none"
          />
          {q && (
            <button type="button" aria-label="Clear" onClick={() => { setQ(""); router.replace("/m/products"); }}>
              <X className="h-4 w-4 opacity-50" />
            </button>
          )}
        </form>

        {shopSite ? (
          <div className="mx-4 mt-2 flex items-center rounded-xl border px-3.5 py-2 text-xs font-bold" style={{ borderColor: "var(--pb-border)", backgroundColor: "var(--pb-primary-soft)" }}>
            <span className="truncate">Shop: {shopSite.name}</span>
          </div>
        ) : shopId && (
          <div className="mx-4 mt-2 flex items-center justify-between rounded-xl border px-3.5 py-2 text-xs font-bold" style={{ borderColor: "var(--pb-border)", backgroundColor: "var(--pb-primary-soft)" }}>
            <span className="truncate">Shop: {shopName || `#${shopId}`}</span>
            <button type="button" onClick={() => router.replace("/m/products")} aria-label="Clear shop filter"><X className="h-4 w-4" /></button>
          </div>
        )}

        <div className="no-scrollbar mt-2.5 flex gap-2 overflow-x-auto px-4">
          <Chip onClick={() => setFilterOpen(true)}>
            <span className="inline-flex items-center gap-1">
              <SlidersHorizontal className="h-3.5 w-3.5" /> Filters{activeFilterCount > 0 ? ` (${activeFilterCount})` : ""}
            </span>
          </Chip>
          {petTypes.length > 1 && (
            <>
              <Chip active={!pet} onClick={() => selectPet("")}>All pets</Chip>
              {petTypes.map((pt: any) => {
                const slug = pt.slug || pt.name;
                return (
                  <Chip key={slug} active={pet === slug} onClick={() => selectPet(slug)}>
                    {pt.name}
                  </Chip>
                );
              })}
            </>
          )}
        </div>
        {categories.length > 0 && (
          <div className="no-scrollbar mt-2 flex gap-2 overflow-x-auto px-4">
            {categories.map((c: any) => (
              <Chip key={c.slug || c.name} active={category === (c.slug || c.name)} onClick={() => { const v = c.slug || c.name; setCategory(category === v ? "" : v); setSubcategory(""); }}>
                {c.name}
              </Chip>
            ))}
          </div>
        )}
        {concernOptions.length > 0 && (
          <div className="no-scrollbar mt-2 flex gap-2 overflow-x-auto px-4">
            {concernOptions.map((o) => (
              <Chip key={o.value} active={concern.includes(o.value)} onClick={() => setConcern((prev) => toggleIn(prev, o.value))}>
                {facetLabel(o.value)}
              </Chip>
            ))}
          </div>
        )}
      </div>

      {loading ? (
        <div className="mt-3 grid grid-cols-2 gap-3 px-4">
          {Array.from({ length: 6 }).map((_, i) => <ProductCardSkeleton key={i} />)}
        </div>
      ) : failed ? (
        <RetryCard onRetry={retry} />
      ) : items.length === 0 && shopSite && !activeFilterCount && !q ? (
        <div className="px-4 pt-3"><ShopComingSoon what="products" /></div>
      ) : items.length === 0 ? (
        <EmptyState icon={<PawPrint className="h-7 w-7" />} title="No products found" body="Try a different search or clear your filters." />
      ) : (
        <>
          <div className="mt-3 grid grid-cols-2 gap-3 px-4">
            {items.map((p: any) => (
              <div key={p.slug || p.id} className="pb-card flex flex-col overflow-hidden">
              <Link href={`/m/product?slug=${encodeURIComponent(p.slug)}${p.variant_id ? `&v=${p.variant_id}` : ""}`} className="flex flex-1 flex-col">
                <div className="relative aspect-square w-full overflow-hidden bg-neutral-100">
                  {p.image_url ? (
                    <img src={p.image_url} alt={p.name} loading="lazy" className="h-full w-full object-cover" />
                  ) : (
                    <span className="flex h-full w-full items-center justify-center text-neutral-300">
                      <Package className="h-8 w-8" />
                    </span>
                  )}
                  {(p.min_mrp_inr ?? 0) > p.min_price_inr && (
                    <span className="absolute left-2 top-2 rounded-full bg-emerald-600 px-2 py-0.5 text-[10px] font-extrabold text-white">
                      {Math.round((1 - p.min_price_inr / p.min_mrp_inr) * 100)}% OFF
                    </span>
                  )}
                  {p.semantic && (
                    <span className="absolute right-2 top-2 rounded-full bg-neutral-800/90 px-2 py-0.5 text-[10px] font-bold text-white">
                      Close match
                    </span>
                  )}
                </div>
                <div className="p-3">
                  <div className="line-clamp-2 min-h-9 text-xs font-bold leading-snug">{p.name}</div>
                  {p.variant_label && (
                    <div className="mt-0.5 truncate text-[10px] font-semibold" style={{ color: "var(--pb-on-surface-muted)" }}>{variantDisplayLabel(p.variant_label, p.weight_grams)}</div>
                  )}
                  <div className="mt-1.5 flex items-baseline gap-1.5">
                    <span className="text-sm font-extrabold">{formatINR(p.min_price_inr)}</span>
                    {(p.min_mrp_inr ?? 0) > p.min_price_inr && (
                      <span className="text-[10px] line-through" style={{ color: "var(--pb-on-surface-muted)" }}>{formatINR(p.min_mrp_inr)}</span>
                    )}
                  </div>
                  {(p.shop_count ?? p.shops_count ?? 0) > 1 && (
                    <div className="mt-1 text-[10px] font-semibold" style={{ color: "var(--pb-on-surface-muted)" }}>
                      {p.shop_count ?? p.shops_count} shops nearby
                    </div>
                  )}
                </div>
              </Link>
              <ShopQuickAdd product={p} compact />
              </div>
            ))}
          </div>
          <div ref={sentinelRef} className="mt-4 flex justify-center pb-2">
            {loadingMore && (
              <span className="inline-flex items-center gap-2 text-xs font-semibold" style={{ color: "var(--pb-on-surface-muted)" }}>
                <Loader2 className="h-4 w-4 animate-spin" /> Loading more…
              </span>
            )}
          </div>
        </>
      )}

      <Sheet open={filterOpen} onClose={() => setFilterOpen(false)} title={`Filters${activeFilterCount ? ` · ${activeFilterCount}` : ""}`}>
        <div className="space-y-6">
          <div>
            {sectionTitle("Sort by")}
            <div className="space-y-1">
              {SORTS.map((s) => (
                <button
                  key={s.key}
                  type="button"
                  onClick={() => setSort(s.key)}
                  className="flex w-full items-center justify-between rounded-xl px-3 py-3 text-sm font-bold"
                  style={sort === s.key ? { backgroundColor: "var(--pb-primary-soft)", color: "var(--pb-primary)" } : undefined}
                >
                  {s.label}
                  {sort === s.key && <Check className="h-4 w-4" />}
                </button>
              ))}
            </div>
          </div>

          <div>
            {sectionTitle("Availability")}
            <div className="space-y-1">
              {toggleRow("In stock", "Only products available right now", inStock, setInStock)}
              {toggleRow("Delivers to me", `Only shops delivering to ${locality.name}`, deliverableOnly, setDeliverableOnly)}
            </div>
          </div>

          <div>
            {sectionTitle("Price (₹)")}
            <div className="flex items-center gap-2">
              <input value={minPrice} onChange={(e) => setMinPrice(e.target.value.replace(/[^0-9]/g, ""))} inputMode="numeric" placeholder={priceRange?.min != null ? `Min ₹${priceRange.min}` : "Min"} className="w-full rounded-xl border px-3 py-3 text-sm" style={{ borderColor: "var(--pb-border)" }} />
              <span className="font-bold">–</span>
              <input value={maxPrice} onChange={(e) => setMaxPrice(e.target.value.replace(/[^0-9]/g, ""))} inputMode="numeric" placeholder={priceRange?.max != null ? `Max ₹${priceRange.max.toLocaleString("en-IN")}` : "Max"} className="w-full rounded-xl border px-3 py-3 text-sm" style={{ borderColor: "var(--pb-border)" }} />
            </div>
          </div>

          <div>
            {sectionTitle("Min discount")}
            <div className="flex flex-wrap gap-2">
              {["10", "20", "30", "40"].map((d) => (
                <Chip key={d} active={minDiscount === d} onClick={() => setMinDiscount(minDiscount === d ? "" : d)}>{d}%+</Chip>
              ))}
            </div>
          </div>

          {subcategories.length > 0 && (
            <div>
              {sectionTitle("Subcategory")}
              <div className="flex flex-wrap gap-2">
                {subcategories.map((s: any) => (
                  <Chip key={s.slug || s.name} active={subcategory === (s.slug || s.name)} onClick={() => setSubcategory(subcategory === (s.slug || s.name) ? "" : (s.slug || s.name))}>
                    {s.name}
                  </Chip>
                ))}
              </div>
            </div>
          )}

          {filterBrands.length > 0 && (
            <div>
              {sectionTitle("Brand")}
              {multiChips(brands, setBrands, filterBrands.map((b) => ({ value: b.slug || b.name, label: b.name, count: b.product_count })))}
            </div>
          )}

          {filterPacks.length > 0 && (
            <div>
              {sectionTitle("Pack size")}
              {multiChips(packSizes, setPackSizes, filterPacks.map((p) => ({ value: p.band, label: p.label, count: p.product_count })))}
            </div>
          )}

          {facetSections.map(({ key, stateKey, label }) => {
            const opts: FacetOption[] = facetGroups[key] || [];
            if (!opts.length) return null;
            const [selected, setter] = facetState[stateKey];
            return (
              <div key={key}>
                {sectionTitle(label)}
                {multiChips(selected, setter, opts.map((o) => ({ value: o.value, label: facetLabel(o.value), count: o.product_count })))}
              </div>
            );
          })}

          {filterTags.length > 0 && (
            <div>
              {sectionTitle("Tags")}
              {multiChips(tags, setTags, filterTags.map((t) => ({ value: t.tag_name, label: t.tag_name, count: t.product_count })))}
            </div>
          )}
        </div>

        {/* Sticky footer — native pattern */}
        <div className="sticky bottom-0 -mx-5 mt-6 flex gap-2.5 border-t px-5 pb-[env(safe-area-inset-bottom)] pt-3" style={{ borderColor: "var(--pb-border)", backgroundColor: "var(--pb-surface-card)" }}>
          <ActionButton onClick={clearAll} className="flex-1 rounded-xl border px-4 py-3.5 text-sm font-bold" style={{ borderColor: "var(--pb-border)" }}>
            Clear all
          </ActionButton>
          <ActionButton onClick={() => setFilterOpen(false)} className="pb-btn-primary flex-1 rounded-xl px-4 py-3.5 text-sm font-bold">
            Show results
          </ActionButton>
        </div>
      </Sheet>
    </div>
  );
}

export default function MobileProducts() {
  return (
    <Suspense fallback={<div className="grid grid-cols-2 gap-3 px-4 pt-3">{Array.from({ length: 6 }).map((_, i) => <ProductCardSkeleton key={i} />)}</div>}>
      <ProductsInner />
    </Suspense>
  );
}
