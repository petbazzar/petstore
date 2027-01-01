"use client";

import { useEffect, useMemo, useState } from "react";
import { getServiceability, type Serviceability } from "@/features/storefront/api";
import { placeOrder, validateCoupon, type Order } from "@/features/orders/api";
import { trackEvent } from "@/lib/analytics";
import { peekCache, readCache, writeCache } from "@/lib/requestCache";
import type { CartItem, Locality } from "@/context/AppContext";

export interface ShopGroup {
  shop_id: number;
  shop_name: string;
  shop_locality: string;
  distance_km: number;
  estimated_time: string;
  free_delivery_above_inr: number;
  base_delivery_charge: number;
  items: CartItem[];
  subtotal: number;
  delivery_charge: number;
}

export interface AppliedCoupon {
  code: string;
  discount_inr: number;
}

export function useCheckout(cart: CartItem[], locality: Locality | null) {
  const [serviceability, setServiceability] = useState<Record<number, Serviceability>>({});
  const [svcChecking, setSvcChecking] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");
  const [confirmedOrders, setConfirmedOrders] = useState<Order[] | null>(null);
  // P5: applied coupons keyed by shop_id; per-shop validation errors are
  // returned by applyCoupon rather than thrown.
  const [coupons, setCoupons] = useState<Record<number, AppliedCoupon>>({});

  const groupedByShop = useMemo<ShopGroup[]>(() => {
    const map = new Map<number, ShopGroup>();
    for (const item of cart) {
      if (!map.has(item.shop_id)) {
        map.set(item.shop_id, {
          shop_id: item.shop_id,
          shop_name: item.shop_name,
          shop_locality: item.shop_locality,
          distance_km: item.distance_km,
          estimated_time: item.estimated_time,
          free_delivery_above_inr: item.free_delivery_above_inr,
          base_delivery_charge: item.delivery_charge_inr,
          items: [],
          subtotal: 0,
          delivery_charge: item.delivery_charge_inr,
        });
      }
      const g = map.get(item.shop_id)!;
      g.items.push(item);
      g.subtotal += item.price_inr * item.quantity;
    }
    for (const g of map.values()) {
      g.delivery_charge =
        g.free_delivery_above_inr > 0 && g.subtotal >= g.free_delivery_above_inr
          ? 0
          : g.base_delivery_charge;
    }
    return Array.from(map.values());
  }, [cart]);

  useEffect(() => {
    if (!locality || groupedByShop.length === 0) {
      setServiceability({});
      setSvcChecking(false);
      return;
    }
    const keyOf = (g: ShopGroup) => `svc:${g.shop_id}:${g.subtotal}:${locality.lat},${locality.lng}`;
    const cached: Record<number, Serviceability> = {};
    for (const g of groupedByShop) {
      const hit = peekCache<Serviceability>(keyOf(g));
      if (hit) cached[g.shop_id] = hit;
    }
    if (Object.keys(cached).length) {
      setServiceability((prev) => ({ ...cached, ...prev }));
    }
    // Every shop has a fresh cached answer → show it instantly, no fetch.
    if (groupedByShop.every((g) => readCache(keyOf(g)) !== undefined)) {
      setSvcChecking(false);
      return;
    }
    let cancelled = false;
    setSvcChecking(groupedByShop.some((g) => !cached[g.shop_id]));
    Promise.all(
      groupedByShop.map((g) =>
        getServiceability(g.shop_id, g.subtotal, locality)
          .then((res) => [g.shop_id, res, keyOf(g)] as const)
          .catch(() => null)
      )
    ).then((entries) => {
      if (cancelled) return;
      const map: Record<number, Serviceability> = {};
      for (const e of entries) if (e) {
        map[e[0]] = e[1];
        writeCache(e[2], e[1]);
      }
      setServiceability(map);
      setSvcChecking(false);
    });
    return () => {
      cancelled = true;
    };
  }, [locality, groupedByShop]);

  const blockedShop = groupedByShop.find(
    (g) => serviceability[g.shop_id] && (!serviceability[g.shop_id].deliverable || serviceability[g.shop_id].below_min_order)
  );
  const unverifiedShop = groupedByShop.find((g) => !svcChecking && !serviceability[g.shop_id]);

  const groupDeliveryFee = (g: ShopGroup) => {
    const s = serviceability[g.shop_id];
    if (s) return s.deliverable ? Number(s.delivery_fee_inr ?? 0) : 0;
    return g.delivery_charge;
  };
  const groupEta = (g: ShopGroup) => serviceability[g.shop_id]?.estimated_time ?? g.estimated_time;

  const groupDiscount = (g: ShopGroup) => coupons[g.shop_id]?.discount_inr ?? 0;
  const grandSubtotal = groupedByShop.reduce((s, g) => s + g.subtotal, 0);
  const grandDelivery = groupedByShop.reduce((s, g) => s + groupDeliveryFee(g), 0);
  const grandDiscount = groupedByShop.reduce((s, g) => s + groupDiscount(g), 0);
  const grandTotal = grandSubtotal - grandDiscount + grandDelivery;

  // Validate a code against the group's live subtotal; returns an error
  // string to display, or null when the coupon was applied.
  const applyCoupon = async (shopId: number, code: string): Promise<string | null> => {
    const group = groupedByShop.find((g) => g.shop_id === shopId);
    if (!group || !code.trim()) return null;
    try {
      const res = await validateCoupon(shopId, code.trim(), group.subtotal);
      if (!res.valid) {
        setCoupons((prev) => {
          const next = { ...prev };
          delete next[shopId];
          return next;
        });
        return res.reason || "Invalid coupon";
      }
      setCoupons((prev) => ({ ...prev, [shopId]: { code: res.code, discount_inr: res.discount_inr } }));
      return null;
    } catch {
      return "Couldn't validate that coupon — try again";
    }
  };

  const removeCoupon = (shopId: number) =>
    setCoupons((prev) => {
      const next = { ...prev };
      delete next[shopId];
      return next;
    });

  // Coupons can become stale when the cart total drops below min_order;
  // drop any whose group disappeared or shrank.
  useEffect(() => {
    setCoupons((prev) => {
      const stale = Object.entries(prev).filter(([sid]) => {
        const g = groupedByShop.find((grp) => grp.shop_id === Number(sid));
        return !g;
      });
      if (stale.length === 0) return prev;
      const next = { ...prev };
      for (const [sid] of stale) delete next[Number(sid)];
      return next;
    });
  }, [groupedByShop]);

  const submit = async (fields: { address: string; phone: string; notes: string }) => {
    if (!locality) return false;
    setError("");
    setSubmitting(true);
    trackEvent("checkout_started", "/m/cart", {
      shops: groupedByShop.length,
      items: cart.reduce((s, c) => s + c.quantity, 0),
      total_inr: grandTotal,
    });
    try {
      const res = await placeOrder({
        items: cart.map((c) => ({ listing_id: c.listing_id, quantity: c.quantity })),
        delivery_address: fields.address,
        delivery_locality: locality.name,
        delivery_pincode: locality.pincode,
        customer_phone: fields.phone,
        lat: locality.lat,
        lng: locality.lng,
        notes: fields.notes,
        coupons: Object.fromEntries(
          Object.entries(coupons).map(([sid, c]) => [sid, c.code])
        ),
      });
      setConfirmedOrders(res.orders);
      return true;
    } catch (err: any) {
      setError(err?.message || "Could not place order");
      return false;
    } finally {
      setSubmitting(false);
    }
  };

  return {
    groupedByShop, serviceability, svcChecking,
    blockedShop, unverifiedShop,
    groupDeliveryFee, groupEta, groupDiscount,
    grandSubtotal, grandDelivery, grandDiscount, grandTotal,
    coupons, applyCoupon, removeCoupon,
    submitting, error, confirmedOrders, submit,
  };
}
