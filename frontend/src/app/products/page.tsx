"use client";

import { ActionButton } from "@/components/ActionControls";

import React, { Suspense, useEffect, useState } from "react";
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
} from "lucide-react";
import { StorefrontHeader } from "@/components/StorefrontHeader";
import { StorefrontFooter } from "@/components/StorefrontFooter";
import { Pager } from "@/components/Pager";
import { apiFetch, formatINR } from "@/lib/api";

const PAGE_SIZE = 24;

const PRICE_PRESETS = [
  { label: "Any Price", min: "", max: "" },
  { label: "Under ₹500", min: "", max: "500" },
  { label: "₹500 – ₹1,500", min: "500", max: "1500" },
  { label: "₹1,500 – ₹3,000", min: "1500", max: "3000" },
  { label: "₹3,000 & Above", min: "3000", max: "" },
];

function ProductsContent() {
  const searchParams = useSearchParams();
  const router = useRouter();

  const [pet, setPet] = useState(searchParams.get("pet") || "");
  const [category, setCategory] = useState(searchParams.get("category") || "");
  const [selectedBrands, setSelectedBrands] = useState<string[]>(
    searchParams.get("brand") ? searchParams.get("brand")!.split(",") : []
  );
  const [tag, setTag] = useState(searchParams.get("tag") || "");
  const [minPrice, setMinPrice] = useState(searchParams.get("min_price") || "");
  const [maxPrice, setMaxPrice] = useState(searchParams.get("max_price") || "");
  const [inStockOnly, setInStockOnly] = useState(false);
  const [q, setQ] = useState(searchParams.get("q") || "");
  const [shopId, setShopId] = useState(searchParams.get("shop_id") || "");
  const [shopName, setShopName] = useState(searchParams.get("shop") || "");
  const [sort, setSort] = useState("featured");
  const [brandSearch, setBrandSearch] = useState("");
  const [mobileFilterOpen, setMobileFilterOpen] = useState(false);

  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [page, setPage] = useState(1);

  // Sync URL query params into state when navigating from Header links
  useEffect(() => {
    setPet(searchParams.get("pet") || "");
    setCategory(searchParams.get("category") || "");
    setSelectedBrands(
      searchParams.get("brand") ? searchParams.get("brand")!.split(",") : []
    );
    setTag(searchParams.get("tag") || "");
    setQ(searchParams.get("q") || "");
    setShopId(searchParams.get("shop_id") || "");
    setShopName(searchParams.get("shop") || "");
  }, [searchParams]);

  // Any filter/sort change goes back to the first page
  useEffect(() => {
    setPage(1);
  }, [pet, category, selectedBrands, tag, minPrice, maxPrice, inStockOnly, q, shopId, sort]);

  useEffect(() => {
    setLoading(true);
    const qs = new URLSearchParams();
    if (pet) qs.set("pet", pet);
    if (category) qs.set("category", category);
    if (selectedBrands.length > 0) qs.set("brand", selectedBrands.join(","));
    if (tag) qs.set("tag", tag);
    if (minPrice) qs.set("min_price", minPrice);
    if (maxPrice) qs.set("max_price", maxPrice);
    if (inStockOnly) qs.set("in_stock", "true");
    if (q) qs.set("q", q);
    if (shopId) qs.set("shop_id", shopId);
    qs.set("sort", sort);
    qs.set("page", String(page));
    qs.set("page_size", String(PAGE_SIZE));

    apiFetch(`/api/storefront/products?${qs.toString()}`)
      .then((res) => {
        setData(res);
        // If user navigated straight to a category (e.g. ?category=dog-food), sync effective pet
        if (!pet && res.effective_pet) {
          setPet(res.effective_pet);
        }
      })
      .catch(console.error)
      .finally(() => setLoading(false));
  }, [pet, category, selectedBrands, tag, minPrice, maxPrice, inStockOnly, q, shopId, sort, page]);

  const selectPet = (newPet: string) => {
    setPet(newPet);
    setCategory("");
    setSelectedBrands([]);
    setTag("");
    router.replace(newPet ? `/products?pet=${newPet}` : "/products", { scroll: false });
  };

  const toggleBrand = (slug: string) => {
    setSelectedBrands((prev) =>
      prev.includes(slug) ? prev.filter((b) => b !== slug) : [...prev, slug]
    );
  };

  const clearAllFilters = () => {
    setPet("");
    setCategory("");
    setSelectedBrands([]);
    setTag("");
    setMinPrice("");
    setMaxPrice("");
    setInStockOnly(false);
    setQ("");
    setShopId("");
    setShopName("");
    router.replace("/products", { scroll: false });
  };

  const activeFilterCount =
    (pet ? 1 : 0) +
    (category ? 1 : 0) +
    selectedBrands.length +
    (tag ? 1 : 0) +
    (minPrice || maxPrice ? 1 : 0) +
    (inStockOnly ? 1 : 0) +
    (q ? 1 : 0) +
    (shopId ? 1 : 0);

  const visibleBrands = (data?.filters?.brands || []).filter((b: any) =>
    b.name.toLowerCase().includes(brandSearch.toLowerCase())
  );

  const FilterPanel = (
    <div className="space-y-6">
      {/* Categories — Strictly Scoped to Selected Pet */}
      <div>
        <div className="mb-2.5 flex items-center justify-between">
          <h3 className="text-xs font-extrabold uppercase tracking-wider" style={{ color: "var(--pb-on-surface-muted)" }}>
            {pet ? `${(data?.filters?.pet_types || []).find((p: any) => p.slug === pet)?.name || ""} Categories` : "Categories"}
          </h3>
          {category && (
            <ActionButton onClick={() => setCategory("")} className="text-[11px] font-bold hover:underline" style={{ color: "var(--pb-secondary)" }}>
              Reset
            </ActionButton>
          )}
        </div>
        <div className="space-y-1">
          <ActionButton
            onClick={() => setCategory("")}
            className={`flex w-full items-center justify-between rounded-xl px-3 py-2 text-xs font-semibold transition ${
              !category ? "" : "hover:bg-neutral-100"
            }`}
            style={
              !category
                ? { backgroundColor: "var(--pb-primary-soft)", color: "var(--pb-primary-soft-text)" }
                : { color: "var(--pb-on-surface)" }
            }
          >
            <span>All Categories</span>
          </ActionButton>
          {(data?.filters?.categories || []).map((c: any) => {
            const active = category === c.slug;
            return (
              <ActionButton
                key={c.id}
                onClick={() => setCategory(active ? "" : c.slug)}
                className={`flex w-full items-center justify-between rounded-xl px-3 py-2 text-left text-xs font-semibold transition ${
                  active ? "" : "hover:bg-neutral-100"
                }`}
                style={
                  active
                    ? { backgroundColor: "var(--pb-primary-soft)", color: "var(--pb-primary-soft-text)" }
                    : { color: "var(--pb-on-surface)" }
                }
              >
                <span className="truncate">{c.name}</span>
                <span className="ml-2 rounded-full bg-white/80 px-2 py-0.5 text-[10px] font-bold opacity-75">
                  {c.product_count}
                </span>
              </ActionButton>
            );
          })}
        </div>
      </div>

      {/* Price Range */}
      <div className="border-t pt-5" style={{ borderColor: "var(--pb-border)" }}>
        <h3 className="mb-2.5 flex items-center gap-1.5 text-xs font-extrabold uppercase tracking-wider" style={{ color: "var(--pb-on-surface-muted)" }}>
          <IndianRupee className="h-3.5 w-3.5" /> Shop Price Range
        </h3>
        <div className="space-y-1.5">
          {PRICE_PRESETS.map((pr) => {
            const active = minPrice === pr.min && maxPrice === pr.max;
            return (
              <ActionButton
                key={pr.label}
                onClick={() => {
                  setMinPrice(pr.min);
                  setMaxPrice(pr.max);
                }}
                className={`flex w-full items-center justify-between rounded-xl px-3 py-2 text-xs font-semibold transition ${
                  active ? "" : "hover:bg-neutral-100"
                }`}
                style={
                  active
                    ? { backgroundColor: "var(--pb-primary-soft)", color: "var(--pb-primary-soft-text)" }
                    : { color: "var(--pb-on-surface)" }
                }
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
            value={minPrice}
            onChange={(e) => setMinPrice(e.target.value)}
            className="w-full rounded-xl border bg-white px-2.5 py-1.5 text-xs outline-none"
            style={{ borderColor: "var(--pb-border)" }}
          />
          <input
            type="number"
            placeholder="Max ₹"
            value={maxPrice}
            onChange={(e) => setMaxPrice(e.target.value)}
            className="w-full rounded-xl border bg-white px-2.5 py-1.5 text-xs outline-none"
            style={{ borderColor: "var(--pb-border)" }}
          />
        </div>
      </div>

      {/* Diet / Life Stage / Feature Tags */}
      {(data?.filters?.tags || []).length > 0 && (
        <div className="border-t pt-5" style={{ borderColor: "var(--pb-border)" }}>
          <h3 className="mb-2.5 flex items-center gap-1.5 text-xs font-extrabold uppercase tracking-wider" style={{ color: "var(--pb-on-surface-muted)" }}>
            <Sparkles className="h-3.5 w-3.5" /> Life Stage &amp; Diet
          </h3>
          <div className="flex flex-wrap gap-1.5">
            {(data?.filters?.tags || []).map((t: any) => {
              const active = tag === t.tag_name;
              return (
                <ActionButton
                  key={t.tag_name}
                  onClick={() => setTag(active ? "" : t.tag_name)}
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

      {/* Multi-Select Brands */}
      <div className="border-t pt-5" style={{ borderColor: "var(--pb-border)" }}>
        <div className="mb-2 flex items-center justify-between">
          <h3 className="flex items-center gap-1.5 text-xs font-extrabold uppercase tracking-wider" style={{ color: "var(--pb-on-surface-muted)" }}>
            <Tag className="h-3.5 w-3.5" /> Brands ({(data?.filters?.brands || []).length})
          </h3>
          {selectedBrands.length > 0 && (
            <ActionButton onClick={() => setSelectedBrands([])} className="text-[11px] font-bold hover:underline" style={{ color: "var(--pb-secondary)" }}>
              Clear
            </ActionButton>
          )}
        </div>
        <input
          value={brandSearch}
          onChange={(e) => setBrandSearch(e.target.value)}
          placeholder="Search brands..."
          className="mb-2.5 w-full rounded-xl border bg-white px-2.5 py-1.5 text-xs outline-none"
          style={{ borderColor: "var(--pb-border)" }}
        />
        <div className="max-h-52 space-y-1 overflow-y-auto pr-1">
          {visibleBrands.map((b: any) => {
            const checked = selectedBrands.includes(b.slug);
            return (
              <label
                key={b.id}
                className="flex cursor-pointer items-center justify-between rounded-lg px-2 py-1.5 text-xs hover:bg-neutral-100"
              >
                <span className="flex items-center gap-2 font-medium">
                  <input
                    type="checkbox"
                    checked={checked}
                    onChange={() => toggleBrand(b.slug)}
                    className="h-3.5 w-3.5 rounded accent-[#1B4D3E]"
                  />
                  {b.name}
                </span>
                <span className="text-[11px] opacity-60">({b.product_count})</span>
              </label>
            );
          })}
        </div>
      </div>

      {/* Availability */}
      <div className="border-t pt-5" style={{ borderColor: "var(--pb-border)" }}>
        <label className="flex cursor-pointer items-center justify-between rounded-xl border bg-white p-3 text-xs font-bold" style={{ borderColor: "var(--pb-border)" }}>
          <span>Available to order at Madurai shops</span>
          <input
            type="checkbox"
            checked={inStockOnly}
            onChange={(e) => setInStockOnly(e.target.checked)}
            className="h-4 w-4 accent-[#1B4D3E]"
          />
        </label>
      </div>
    </div>
  );

  return (
    <div className="min-h-screen flex flex-col">
      <StorefrontHeader />

      <main className="mx-auto w-full max-w-7xl flex-1 px-4 py-6 sm:px-6 sm:py-8">
        {/* Top Pet Type Bar */}
        <div className="mb-6 flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-extrabold tracking-tight sm:text-3xl">
              {pet
                ? `${(data?.filters?.pet_types || []).find((p: any) => p.slug === pet)?.name || "Pet"} Supplies`
                : "Shop All Pet Supplies"}
            </h1>
            <p className="mt-1 text-sm" style={{ color: "var(--pb-on-surface-muted)" }}>
              {loading
                ? "Loading catalog..."
                : `${data?.total ?? data?.products?.length ?? 0} products · Prices set independently by verified Madurai shops`}
            </p>
            {shopId && (
              <ActionButton
                onClick={() => {
                  setShopId("");
                  setShopName("");
                }}
                className="mt-2 inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-bold hover:bg-neutral-50"
                style={{ borderColor: "var(--pb-border)", color: "var(--pb-primary)" }}
                title="Clear shop filter"
              >
                <Store className="h-3 w-3" />
                Sold by {shopName || `shop #${shopId}`}
                <X className="h-3 w-3" />
              </ActionButton>
            )}
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {/* Search Box */}
            <div className="flex items-center rounded-xl border bg-white px-3 py-2" style={{ borderColor: "var(--pb-border)" }}>
              <Search className="mr-2 h-4 w-4 opacity-50" />
              <input
                value={q}
                onChange={(e) => setQ(e.target.value)}
                placeholder="Search products, brands..."
                className="w-40 text-xs outline-none sm:w-52 sm:text-sm"
              />
              {q && (
                <ActionButton onClick={() => setQ("")} className="ml-1 opacity-50 hover:opacity-100">
                  <X className="h-3.5 w-3.5" />
                </ActionButton>
              )}
            </div>

            {/* Sort */}
            <select
              value={sort}
              onChange={(e) => setSort(e.target.value)}
              className="rounded-xl border bg-white px-3 py-2 text-xs font-bold outline-none sm:text-sm"
              style={{ borderColor: "var(--pb-border)" }}
            >
              <option value="featured">Sort: Featured</option>
              <option value="price_asc">Price: Low to High</option>
              <option value="price_desc">Price: High to Low</option>
              <option value="newest">Newest Added</option>
            </select>

            {/* Mobile Filter Trigger */}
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

        {/* Visual Pet Switcher Pills */}
        <div className="mb-6 flex gap-2 overflow-x-auto pb-1">
          <ActionButton
            onClick={() => selectPet("")}
            className="shrink-0 rounded-full border px-4 py-2 text-xs font-bold transition"
            style={
              !pet
                ? { backgroundColor: "var(--pb-primary)", color: "#fff", borderColor: "var(--pb-primary)" }
                : { backgroundColor: "#fff", borderColor: "var(--pb-border)", color: "var(--pb-on-surface)" }
            }
          >
            All Pets
          </ActionButton>
          {(data?.filters?.pet_types || []).map((pt: any) => {
            const active = pet === pt.slug;
            return (
              <ActionButton
                key={pt.id}
                onClick={() => selectPet(pt.slug)}
                className="flex shrink-0 items-center gap-2 rounded-full border py-1.5 pl-1.5 pr-4 text-xs font-bold transition"
                style={
                  active
                    ? { backgroundColor: "var(--pb-primary)", color: "#fff", borderColor: "var(--pb-primary)" }
                    : { backgroundColor: "#fff", borderColor: "var(--pb-border)", color: "var(--pb-on-surface)" }
                }
              >
                <img src={pt.image_url} alt={pt.name} className="h-6 w-6 rounded-full object-cover" />
                <span>{pt.name}</span>
                <span className="opacity-70">({pt.product_count})</span>
              </ActionButton>
            );
          })}
        </div>

        {/* Active Filter Chips */}
        {activeFilterCount > 0 && (
          <div className="mb-5 flex flex-wrap items-center gap-2">
            <span className="text-xs font-bold" style={{ color: "var(--pb-on-surface-muted)" }}>Active Filters:</span>
            {category && (
              <ActionButton onClick={() => setCategory("")} className="inline-flex items-center gap-1 rounded-full px-3 py-1 text-xs font-bold" style={{ backgroundColor: "var(--pb-primary-soft)", color: "var(--pb-primary-soft-text)" }}>
                Category: {(data?.filters?.categories || []).find((c: any) => c.slug === category)?.name || category}
                <X className="h-3 w-3" />
              </ActionButton>
            )}
            {selectedBrands.map((bSlug) => (
              <ActionButton key={bSlug} onClick={() => toggleBrand(bSlug)} className="inline-flex items-center gap-1 rounded-full px-3 py-1 text-xs font-bold" style={{ backgroundColor: "var(--pb-primary-soft)", color: "var(--pb-primary-soft-text)" }}>
                Brand: {(data?.filters?.brands || []).find((b: any) => b.slug === bSlug)?.name || bSlug}
                <X className="h-3 w-3" />
              </ActionButton>
            ))}
            {tag && (
              <ActionButton onClick={() => setTag("")} className="inline-flex items-center gap-1 rounded-full px-3 py-1 text-xs font-bold" style={{ backgroundColor: "var(--pb-primary-soft)", color: "var(--pb-primary-soft-text)" }}>
                {tag} <X className="h-3 w-3" />
              </ActionButton>
            )}
            {(minPrice || maxPrice) && (
              <ActionButton onClick={() => { setMinPrice(""); setMaxPrice(""); }} className="inline-flex items-center gap-1 rounded-full px-3 py-1 text-xs font-bold" style={{ backgroundColor: "var(--pb-primary-soft)", color: "var(--pb-primary-soft-text)" }}>
                Price: {minPrice ? `₹${minPrice}` : "₹0"} – {maxPrice ? `₹${maxPrice}` : "Any"}
                <X className="h-3 w-3" />
              </ActionButton>
            )}
            <ActionButton onClick={clearAllFilters} className="ml-1 text-xs font-bold underline" style={{ color: "var(--pb-secondary)" }}>
              Clear All
            </ActionButton>
          </div>
        )}

        {/* Main 2-Column Layout: Sticky Left Filter Sidebar + Product Grid */}
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
          {/* Desktop Sidebar */}
          <aside className="hidden lg:col-span-3 lg:block">
            <div className="pb-card sticky top-24 max-h-[calc(100vh-8rem)] overflow-y-auto p-5">{FilterPanel}</div>
          </aside>

          {/* Product Grid */}
          <div className="lg:col-span-9">
            {loading ? (
              <div className="grid grid-cols-2 gap-4 sm:grid-cols-3">
                {[...Array(9)].map((_, i) => (
                  <div key={i} className="h-72 animate-pulse rounded-2xl bg-neutral-200/70" />
                ))}
              </div>
            ) : (data?.products || []).length === 0 ? (
              <div className="pb-card p-12 text-center">
                <p className="text-lg font-bold">No products match your current filters</p>
                <p className="mt-1 text-sm" style={{ color: "var(--pb-on-surface-muted)" }}>
                  Try broadening the price range or clearing a brand/tag filter.
                </p>
                <ActionButton onClick={clearAllFilters} className="pb-btn-primary mt-5 rounded-xl px-6 py-2.5 text-sm font-bold">
                  Reset All Filters
                </ActionButton>
              </div>
            ) : (
              <div className="grid grid-cols-2 gap-4 sm:grid-cols-3">
                {(data?.products || []).map((p: any) => (
                  <Link
                    key={p.id}
                    href={`/products/${p.slug}`}
                    className="pb-card group flex flex-col overflow-hidden transition hover:-translate-y-0.5 hover:shadow-md"
                  >
                    <div className="relative aspect-[4/3] overflow-hidden bg-neutral-100">
                      <img
                        src={p.image_url}
                        alt={p.name}
                        className="h-full w-full object-cover transition duration-500 group-hover:scale-105"
                      />
                      {p.tags?.[0] && (
                        <span className="absolute left-2.5 top-2.5 rounded-full bg-white/95 px-2.5 py-0.5 text-[10px] font-bold shadow-sm" style={{ color: "var(--pb-primary)" }}>
                          {p.tags[0]}
                        </span>
                      )}
                    </div>
                    <div className="flex flex-1 flex-col p-3.5 sm:p-4">
                      <div className="flex items-center justify-between text-[11px] font-semibold" style={{ color: "var(--pb-on-surface-muted)" }}>
                        <span className="truncate">{p.brand_name}</span>
                        <span className="shrink-0">{p.category_name}</span>
                      </div>
                      <h2 className="mt-1 line-clamp-2 text-sm font-bold leading-snug group-hover:underline">
                        {p.name}
                      </h2>
                      <div className="mt-auto pt-3">
                        <div className="flex items-baseline justify-between">
                          {p.min_price_inr ? (
                            <div>
                              <span className="text-[10px] font-semibold uppercase tracking-wide opacity-65">Shop price from </span>
                              <div className="text-base font-extrabold" style={{ color: "var(--pb-primary)" }}>
                                {formatINR(p.min_price_inr)}
                              </div>
                            </div>
                          ) : (
                            <span className="text-xs font-semibold text-amber-700">Awaiting local shop stock</span>
                          )}
                        </div>
                        <div className="mt-2 flex items-center justify-between border-t pt-2 text-[11px] font-semibold" style={{ borderColor: "var(--pb-border)", color: "var(--pb-on-surface-muted)" }}>
                          <span className="inline-flex items-center gap-1">
                            <Store className="h-3 w-3" style={{ color: "var(--pb-secondary)" }} />
                            {p.shop_count > 0 ? `Compare ${p.shop_count} shops` : "0 shops"}
                          </span>
                          <span>{p.variant_count} {p.variant_count === 1 ? "pack" : "packs"}</span>
                        </div>
                      </div>
                    </div>
                  </Link>
                ))}
              </div>
            )}
            {!loading && (
              <Pager page={page} pageSize={PAGE_SIZE} total={data?.total || 0} onPage={setPage} />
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
            <div className="flex-1 overflow-y-auto p-5">{FilterPanel}</div>
            <div className="flex gap-2 border-t p-4" style={{ borderColor: "var(--pb-border)" }}>
              <ActionButton onClick={clearAllFilters} className="flex-1 rounded-xl border py-2.5 text-xs font-bold" style={{ borderColor: "var(--pb-border)" }}>
                Clear All
              </ActionButton>
              <ActionButton onClick={() => setMobileFilterOpen(false)} className="pb-btn-primary flex-1 rounded-xl py-2.5 text-xs font-bold">
                Show {data?.total ?? data?.products?.length ?? 0} Results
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
