"use client";

import React, { Suspense, useEffect, useState } from "react";
import Link from "next/link";
import { useSearchParams, useRouter } from "next/navigation";
import { Search, SlidersHorizontal, X } from "lucide-react";
import { StorefrontHeader } from "@/components/StorefrontHeader";
import { StorefrontFooter } from "@/components/StorefrontFooter";
import { apiFetch, formatINR } from "@/lib/api";

function ProductsContent() {
  const searchParams = useSearchParams();
  const router = useRouter();

  const pet = searchParams.get("pet") || "";
  const category = searchParams.get("category") || "";
  const brand = searchParams.get("brand") || "";
  const q = searchParams.get("q") || "";
  const sort = searchParams.get("sort") || "featured";

  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [localQ, setLocalQ] = useState(q);

  useEffect(() => {
    setLocalQ(q);
    setLoading(true);
    const params = new URLSearchParams();
    if (pet) params.set("pet", pet);
    if (category) params.set("category", category);
    if (brand) params.set("brand", brand);
    if (q) params.set("q", q);
    if (sort) params.set("sort", sort);

    apiFetch(`/api/storefront/products?${params.toString()}`)
      .then((res) => setData(res))
      .catch(console.error)
      .finally(() => setLoading(false));
  }, [pet, category, brand, q, sort]);

  const updateFilter = (key: string, val: string) => {
    const params = new URLSearchParams(searchParams.toString());
    if (val) params.set(key, val);
    else params.delete(key);
    router.push(`/products?${params.toString()}`);
  };

  const clearAll = () => router.push("/products");

  return (
    <main className="mx-auto max-w-7xl flex-1 px-4 py-8 sm:px-6">
      {/* Header & Sort */}
      <div className="mb-6 flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-extrabold tracking-tight sm:text-3xl">
            Pet Care Catalog
          </h1>
          <p className="mt-1 text-sm" style={{ color: "var(--pb-on-surface-muted)" }}>
            {loading
              ? "Loading products..."
              : `${data?.products?.length || 0} master products available across Madurai shops`}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              updateFilter("q", localQ.trim());
            }}
            className="flex overflow-hidden rounded-xl border bg-white"
            style={{ borderColor: "var(--pb-border)" }}
          >
            <input
              type="text"
              value={localQ}
              onChange={(e) => setLocalQ(e.target.value)}
              placeholder="Filter by keyword..."
              className="w-44 px-3 py-2 text-sm outline-none sm:w-56"
            />
            <button type="submit" className="px-3" style={{ color: "var(--pb-primary)" }}>
              <Search className="h-4 w-4" />
            </button>
          </form>

          <select
            value={sort}
            onChange={(e) => updateFilter("sort", e.target.value)}
            className="rounded-xl border bg-white px-3.5 py-2 text-sm font-medium outline-none"
            style={{ borderColor: "var(--pb-border)" }}
          >
            <option value="featured">Sort: Featured</option>
            <option value="price_asc">Price: Low to High</option>
            <option value="price_desc">Price: High to Low</option>
            <option value="newest">Newest Arrivals</option>
          </select>
        </div>
      </div>

      {/* Pet Type Quick Pill Selector with Photos */}
      <div className="mb-6 flex gap-2.5 overflow-x-auto pb-2">
        <button
          onClick={() => updateFilter("pet", "")}
          className={`shrink-0 rounded-full border px-4 py-2 text-xs font-bold transition ${
            !pet ? "text-white" : "bg-white hover:border-[var(--pb-primary)]"
          }`}
          style={
            !pet
              ? { backgroundColor: "var(--pb-primary)", borderColor: "var(--pb-primary)" }
              : { borderColor: "var(--pb-border)" }
          }
        >
          All Pets
        </button>
        {(data?.filters?.pet_types || []).map((pt: any) => (
          <button
            key={pt.id}
            onClick={() => updateFilter("pet", pt.slug)}
            className={`flex shrink-0 items-center gap-2 rounded-full border py-1 pl-1.5 pr-4 text-xs font-bold transition ${
              pet === pt.slug ? "text-white" : "bg-white hover:border-[var(--pb-primary)]"
            }`}
            style={
              pet === pt.slug
                ? { backgroundColor: "var(--pb-primary)", borderColor: "var(--pb-primary)" }
                : { borderColor: "var(--pb-border)" }
            }
          >
            <img src={pt.image_url} alt={pt.name} className="h-6 w-6 rounded-full object-cover" />
            {pt.name}
          </button>
        ))}
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        {/* Sidebar Filters */}
        <aside className="lg:col-span-3">
          <div className="pb-card sticky top-28 space-y-5 p-5">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2 text-sm font-bold">
                <SlidersHorizontal className="h-4 w-4" style={{ color: "var(--pb-primary)" }} />
                Filters
              </div>
              {(pet || category || brand || q) && (
                <button
                  onClick={clearAll}
                  className="flex items-center gap-1 text-xs font-semibold hover:underline"
                  style={{ color: "var(--pb-secondary)" }}
                >
                  <X className="h-3.5 w-3.5" /> Reset
                </button>
              )}
            </div>

            <div>
              <div className="mb-2 text-xs font-bold uppercase tracking-wider" style={{ color: "var(--pb-on-surface-muted)" }}>
                Categories
              </div>
              <div className="space-y-1">
                <button
                  onClick={() => updateFilter("category", "")}
                  className={`block w-full rounded-lg px-2.5 py-1.5 text-left text-sm ${
                    !category ? "font-bold" : "hover:bg-neutral-50"
                  }`}
                  style={!category ? { backgroundColor: "var(--pb-primary-soft)", color: "var(--pb-primary-soft-text)" } : {}}
                >
                  All Categories
                </button>
                {(data?.filters?.categories || []).map((c: any) => (
                  <button
                    key={c.id}
                    onClick={() => updateFilter("category", c.slug)}
                    className={`block w-full rounded-lg px-2.5 py-1.5 text-left text-sm ${
                      category === c.slug ? "font-bold" : "hover:bg-neutral-50"
                    }`}
                    style={category === c.slug ? { backgroundColor: "var(--pb-primary-soft)", color: "var(--pb-primary-soft-text)" } : {}}
                  >
                    {c.name}
                  </button>
                ))}
              </div>
            </div>

            <div>
              <div className="mb-2 text-xs font-bold uppercase tracking-wider" style={{ color: "var(--pb-on-surface-muted)" }}>
                Brands
              </div>
              <div className="flex flex-wrap gap-1.5">
                {(data?.filters?.brands || []).map((b: any) => (
                  <button
                    key={b.id}
                    onClick={() => updateFilter("brand", brand === b.slug ? "" : b.slug)}
                    className={`rounded-lg border px-2.5 py-1 text-xs font-medium transition ${
                      brand === b.slug ? "font-bold text-white" : "bg-white hover:border-[var(--pb-primary)]"
                    }`}
                    style={
                      brand === b.slug
                        ? { backgroundColor: "var(--pb-primary)", borderColor: "var(--pb-primary)" }
                        : { borderColor: "var(--pb-border)" }
                    }
                  >
                    {b.name}
                  </button>
                ))}
              </div>
            </div>
          </div>
        </aside>

        {/* Product Grid */}
        <div className="lg:col-span-9">
          {loading ? (
            <div className="grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-3">
              {[1, 2, 3, 4, 5, 6].map((n) => (
                <div key={n} className="h-80 animate-pulse rounded-2xl bg-neutral-200/70" />
              ))}
            </div>
          ) : (data?.products || []).length === 0 ? (
            <div className="pb-card p-12 text-center">
              <h3 className="text-lg font-bold">No matching products found</h3>
              <p className="mt-1 text-sm" style={{ color: "var(--pb-on-surface-muted)" }}>
                Try clearing filters or searching for another brand or pet type.
              </p>
              <button onClick={clearAll} className="pb-btn-primary mt-4 rounded-xl px-5 py-2 text-sm font-bold">
                Show All Products
              </button>
            </div>
          ) : (
            <div className="grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-3">
              {(data?.products || []).map((prod: any) => (
                <Link
                  key={prod.id}
                  href={`/products/${prod.slug}`}
                  className="pb-card group flex flex-col overflow-hidden transition-all duration-200 hover:-translate-y-1 hover:border-[var(--pb-primary)]"
                >
                  <div className="relative aspect-square overflow-hidden bg-[var(--pb-surface-low)]">
                    <img
                      src={prod.image_url}
                      alt={prod.name}
                      className="h-full w-full object-cover transition-transform duration-300 group-hover:scale-105"
                    />
                    <span
                      className="absolute bottom-3 right-3 rounded-full bg-white/95 px-2.5 py-1 text-[11px] font-bold shadow-sm"
                      style={{ color: "var(--pb-secondary-hover)" }}
                    >
                      {prod.shop_count} Madurai {prod.shop_count === 1 ? "shop" : "shops"}
                    </span>
                  </div>
                  <div className="flex flex-1 flex-col p-4">
                    <div className="text-[11px] font-bold uppercase tracking-wider" style={{ color: "var(--pb-primary)" }}>
                      {prod.brand_name} &middot; {prod.category_name}
                    </div>
                    <h3 className="mt-1 line-clamp-2 text-sm font-bold group-hover:text-[var(--pb-primary)]">
                      {prod.name}
                    </h3>
                    <div className="mt-auto flex items-baseline justify-between pt-4">
                      <div>
                        <span className="text-lg font-extrabold">{formatINR(prod.min_price_inr)}</span>
                        {Number(prod.min_mrp_inr) > Number(prod.min_price_inr) && (
                          <span className="ml-1.5 text-xs line-through opacity-50">
                            {formatINR(prod.min_mrp_inr)}
                          </span>
                        )}
                      </div>
                      <span
                        className="rounded-lg px-2.5 py-1 text-xs font-bold"
                        style={{ backgroundColor: "var(--pb-primary-soft)", color: "var(--pb-primary-soft-text)" }}
                      >
                        View Offers
                      </span>
                    </div>
                  </div>
                </Link>
              ))}
            </div>
          )}
        </div>
      </div>
    </main>
  );
}

export default function ProductsPage() {
  return (
    <div className="min-h-screen flex flex-col">
      <StorefrontHeader />
      <Suspense fallback={<div className="p-12 text-center">Loading catalog...</div>}>
        <ProductsContent />
      </Suspense>
      <StorefrontFooter />
    </div>
  );
}
