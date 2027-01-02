"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { getProducts, type ProductsResponse, type ProductSummary, type StorefrontFilters } from "./api";
import { peekCache, readCache, writeCache } from "@/lib/requestCache";
import { useApp, type Locality } from "@/context/AppContext";

export const PRODUCTS_PAGE_SIZE = 24;

interface ProductsCacheEntry {
  items: ProductSummary[];
  filters: StorefrontFilters | null;
  page: number;
  hasMore: boolean;
}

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

export function buildProductsQs(query: ProductQuery, page: number, locality: Locality | null, pageSize = PRODUCTS_PAGE_SIZE) {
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
  qs.set("page_size", String(pageSize));
  // One listing card per sellable variant (Amazon-style).
  qs.set("variant_view", "1");
  return qs.toString();
}

export function useProducts(query: ProductQuery, locality: Locality | null) {
  const { shopSite } = useApp();
  // Shop-mode storefronts always pin to that shop — even if the URL carries
  // another shop_id (shared links).
  const scopedQuery = useMemo(
    () => (shopSite ? { ...query, shopId: String(shopSite.shop_id) } : query),
    [query, shopSite]
  );
  const qs = useMemo(() => buildProductsQs(scopedQuery, 1, locality), [scopedQuery, locality]);
  const cacheKey = `products:${qs}`;
  const [items, setItems] = useState<ProductSummary[]>(() => peekCache<ProductsCacheEntry>(cacheKey)?.items ?? []);
  const [filters, setFilters] = useState<StorefrontFilters | null>(() => peekCache<ProductsCacheEntry>(cacheKey)?.filters ?? null);
  const [page, setPage] = useState(() => peekCache<ProductsCacheEntry>(cacheKey)?.page ?? 1);
  const [hasMore, setHasMore] = useState(() => peekCache<ProductsCacheEntry>(cacheKey)?.hasMore ?? false);
  const [loading, setLoading] = useState(() => peekCache<ProductsCacheEntry>(cacheKey) === undefined);
  const [loadingMore, setLoadingMore] = useState(false);
  const [failed, setFailed] = useState(false);
  const [attempt, setAttempt] = useState(0);
  const seq = useRef(0);
  const itemsRef = useRef(items);
  itemsRef.current = items;

  useEffect(() => {
    if (!locality) return;
    const mySeq = ++seq.current;
    const hit = peekCache<ProductsCacheEntry>(cacheKey);
    if (hit) {
      setItems(hit.items);
      setFilters(hit.filters);
      setPage(hit.page);
      setHasMore(hit.hasMore);
      setFailed(false);
      setLoading(false);
    } else {
      setItems([]);
      setFilters(null);
      setPage(1);
      setHasMore(false);
      setLoading(true);
      setFailed(false);
    }
    // Fresh cache → nothing to fetch. Stale → revalidate silently,
    // refetching every page the user already loaded in one request.
    if (attempt === 0 && readCache(cacheKey) !== undefined) return;
    const want = Math.max(hit?.page ?? 1, 1) * PRODUCTS_PAGE_SIZE;
    const controller = new AbortController();
    getProducts(buildProductsQs(scopedQuery, 1, locality, want), controller.signal)
      .then((res: ProductsResponse) => {
        if (seq.current !== mySeq) return;
        const products = res.products || [];
        const entry: ProductsCacheEntry = {
          items: products,
          filters: res.filters || null,
          page: hit?.page ?? 1,
          hasMore: products.length >= want,
        };
        writeCache(cacheKey, entry);
        setItems(entry.items);
        setFilters(entry.filters);
        setHasMore(entry.hasMore);
        setPage(entry.page);
      })
      .catch(() => {
        if (seq.current === mySeq && !peekCache(cacheKey)) setFailed(true);
      })
      .finally(() => {
        if (seq.current === mySeq) setLoading(false);
      });
    return () => controller.abort();
    // cacheKey serializes scopedQuery + locality, so equal params never refire —
    // object refs in deps would refetch on every render (retry storm on failure).
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [cacheKey, attempt]);

  const loadMore = useCallback(async () => {
    if (!hasMore || loadingMore) return;
    setLoadingMore(true);
    try {
      const nextPage = page + 1;
      const res = await getProducts(buildProductsQs(scopedQuery, nextPage, locality));
      const next = res.products || [];
      const merged = [...itemsRef.current, ...next];
      const more = next.length >= PRODUCTS_PAGE_SIZE;
      setItems(merged);
      setHasMore(more);
      setPage(nextPage);
      writeCache(cacheKey, { items: merged, filters, page: nextPage, hasMore: more });
    } catch {
      // keep existing list
    } finally {
      setLoadingMore(false);
    }
  }, [hasMore, loadingMore, page, scopedQuery, locality, cacheKey, filters]);

  return { items, filters, loading, loadingMore, failed, hasMore, loadMore, retry: () => setAttempt((v) => v + 1) };
}
