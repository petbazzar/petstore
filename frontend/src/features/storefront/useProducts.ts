"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { getProducts, type ProductsResponse, type ProductSummary, type StorefrontFilters } from "./api";
import type { Locality } from "@/context/AppContext";

export const PRODUCTS_PAGE_SIZE = 24;

export interface ProductQuery {
  q?: string;
  pet?: string;
  category?: string;
  subcategory?: string;
  sort?: string;
  minPrice?: string;
  maxPrice?: string;
  minDiscount?: string;
  shopId?: string;
  brands?: string[];
  tags?: string[];
  packSizes?: string[];
  lifeStage?: string[];
  breedSize?: string[];
  diet?: string[];
  concern?: string[];
  inStock?: boolean;
  deliverableOnly?: boolean;
}

export function buildProductsQs(query: ProductQuery, page: number, locality: Locality | null) {
  const qs = new URLSearchParams();
  if (query.q) qs.set("q", query.q);
  if (query.pet) qs.set("pet", query.pet);
  if (query.category) qs.set("category", query.category);
  if (query.subcategory) qs.set("subcategory", query.subcategory);
  if (query.minPrice) qs.set("min_price", query.minPrice);
  if (query.maxPrice) qs.set("max_price", query.maxPrice);
  if (query.minDiscount) qs.set("min_discount", query.minDiscount);
  if (query.shopId) qs.set("shop_id", query.shopId);
  const csv = (v?: string[]) => (v?.length ? v.join(",") : "");
  const map: [string, string | undefined][] = [
    ["brand", csv(query.brands)],
    ["tags", csv(query.tags)],
    ["pack_size", csv(query.packSizes)],
    ["life_stage", csv(query.lifeStage)],
    ["breed_size", csv(query.breedSize)],
    ["diet", csv(query.diet)],
    ["concern", csv(query.concern)],
  ];
  for (const [k, v] of map) if (v) qs.set(k, v);
  if (query.inStock) qs.set("in_stock", "true");
  if (query.deliverableOnly) qs.set("deliverable_only", "true");
  if (locality) {
    qs.set("lat", String(locality.lat));
    qs.set("lng", String(locality.lng));
    qs.set("pincode", locality.pincode || "");
  }
  qs.set("sort", query.sort || "featured");
  qs.set("page", String(page));
  qs.set("page_size", String(PRODUCTS_PAGE_SIZE));
  return qs.toString();
}

export function useProducts(query: ProductQuery, locality: Locality | null) {
  const [items, setItems] = useState<ProductSummary[]>([]);
  const [filters, setFilters] = useState<StorefrontFilters | null>(null);
  const [page, setPage] = useState(1);
  const [hasMore, setHasMore] = useState(false);
  const [loading, setLoading] = useState(true);
  const [loadingMore, setLoadingMore] = useState(false);
  const [failed, setFailed] = useState(false);
  const [attempt, setAttempt] = useState(0);
  const seq = useRef(0);

  const qs = useMemo(() => buildProductsQs(query, 1, locality), [query, locality]);

  useEffect(() => {
    if (!locality) return;
    const mySeq = ++seq.current;
    const controller = new AbortController();
    setLoading(true);
    setFailed(false);
    getProducts(qs, controller.signal)
      .then((res: ProductsResponse) => {
        if (seq.current !== mySeq) return;
        setItems(res.products || []);
        setFilters(res.filters || null);
        setHasMore((res.products || []).length >= PRODUCTS_PAGE_SIZE);
        setPage(1);
      })
      .catch(() => {
        if (seq.current === mySeq) setFailed(true);
      })
      .finally(() => {
        if (seq.current === mySeq) setLoading(false);
      });
    return () => controller.abort();
  }, [qs, locality, attempt]);

  const loadMore = useCallback(async () => {
    if (!hasMore || loadingMore) return;
    setLoadingMore(true);
    try {
      const nextPage = page + 1;
      const res = await getProducts(buildProductsQs(query, nextPage, locality));
      const next = res.products || [];
      setItems((prev) => [...prev, ...next]);
      setHasMore(next.length >= PRODUCTS_PAGE_SIZE);
      setPage(nextPage);
    } catch {
      // keep existing list
    } finally {
      setLoadingMore(false);
    }
  }, [hasMore, loadingMore, page, query, locality]);

  return { items, filters, loading, loadingMore, failed, hasMore, loadMore, retry: () => setAttempt((v) => v + 1) };
}
