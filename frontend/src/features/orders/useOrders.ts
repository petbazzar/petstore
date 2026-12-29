"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { getMyOrders, type Order } from "./api";
import { subscribeEvents } from "@/lib/events";

export const ORDERS_PAGE_SIZE = 8;

export function useOrders(authed: boolean) {
  const [orders, setOrders] = useState<Order[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);
  const [loadFailed, setLoadFailed] = useState(false);
  const [refreshTick, setRefreshTick] = useState(0);
  const debounce = useRef<number | undefined>(undefined);

  const fetchOrders = useCallback(async () => {
    if (!authed) return;
    try {
      const res = await getMyOrders(page, ORDERS_PAGE_SIZE);
      setOrders(res.orders);
      setTotal(res.total);
      setLoadFailed(false);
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
