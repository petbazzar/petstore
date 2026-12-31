"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { getMyOrders, type Order } from "./api";
import { subscribeEvents } from "@/lib/events";
import { peekCache, writeCache } from "@/lib/requestCache";

export const ORDERS_PAGE_SIZE = 8;

interface OrdersCacheEntry {
  orders: Order[];
  total: number;
}

export function useOrders(authed: boolean) {
  const [page, setPage] = useState(1);
  const cacheKey = `orders:${page}`;
  const [orders, setOrders] = useState<Order[]>(() => (authed ? peekCache<OrdersCacheEntry>(cacheKey)?.orders ?? [] : []));
  const [total, setTotal] = useState(() => (authed ? peekCache<OrdersCacheEntry>(cacheKey)?.total ?? 0 : 0));
  const [loading, setLoading] = useState(() => !authed || peekCache<OrdersCacheEntry>(cacheKey) === undefined);
  const [loadFailed, setLoadFailed] = useState(false);
  const [refreshTick, setRefreshTick] = useState(0);
  const debounce = useRef<number | undefined>(undefined);

  const fetchOrders = useCallback(async () => {
    if (!authed) return;
    const key = `orders:${page}`;
    const hit = peekCache<OrdersCacheEntry>(key);
    if (hit) {
      setOrders(hit.orders);
      setTotal(hit.total);
      setLoadFailed(false);
      setLoading(false);
    }
    try {
      const res = await getMyOrders(page, ORDERS_PAGE_SIZE);
      setOrders(res.orders);
      setTotal(res.total);
      setLoadFailed(false);
      writeCache(key, { orders: res.orders, total: res.total });
    } catch {
      setLoadFailed(true);
    } finally {
      setLoading(false);
    }
  }, [authed, page]);

  useEffect(() => {
    if (!authed) {
      setOrders([]);
      setLoading(false);
      return;
    }
    void fetchOrders();
  }, [authed, fetchOrders, refreshTick]);

  // Live refresh via the same SSE stream as the web portal.
  useEffect(() => {
    if (!authed) return;
    return subscribeEvents("/api/events", () => {
      window.clearTimeout(debounce.current);
      debounce.current = window.setTimeout(() => setRefreshTick((t) => t + 1), 1500);
    });
  }, [authed]);

  const totalPages = Math.max(1, Math.ceil(total / ORDERS_PAGE_SIZE));

  return {
    orders, setOrders, total, page, setPage, totalPages,
    loading, setLoading, loadFailed, refresh: fetchOrders,
  };
}
