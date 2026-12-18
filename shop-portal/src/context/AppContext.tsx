"use client";

import React, { createContext, useContext, useEffect, useState } from "react";
import { apiFetch } from "@/lib/api";

export interface User {
  id: number;
  email: string;
  full_name: string;
  phone?: string;
  is_demo?: boolean;
  needs_shop_onboarding?: boolean;
  role: "customer" | "shop_owner" | "admin";
  default_locality?: string;
  default_pincode?: string;
  default_lat?: number;
  default_lng?: number;
}

export interface Locality {
  name: string;
  pincode: string;
  lat: number;
  lng: number;
}

export interface CartItem {
  listing_id: number;
  variant_id: number;
  product_name: string;
  product_slug: string;
  variant_label: string;
  image_url: string;
  shop_id: number;
  shop_name: string;
  shop_locality: string;
  price_inr: number;
  delivery_charge_inr: number;
  free_delivery_above_inr: number;
  distance_km: number;
  estimated_time: string;
  max_stock: number;
  quantity: number;
}

interface AppContextValue {
  user: User | null;
  token: string | null;
  authLoading: boolean;
  requestOtp: (phone: string, teamAccessCode?: string) => Promise<{ challenge_id: string; resend_after: number }>;
  verifyOtp: (challengeId: string, otp: string, teamAccessCode?: string) => Promise<User>;
  logout: () => void;
  locality: Locality;
  localities: Locality[];
  setLocality: (loc: Locality) => void;
  cart: CartItem[];
  addToCart: (item: Omit<CartItem, "quantity">, qty?: number) => void;
  updateCartQty: (listingId: number, qty: number) => void;
  removeFromCart: (listingId: number) => void;
  clearCart: () => void;
  cartCount: number;
  authModalOpen: boolean;
  setAuthModalOpen: (open: boolean) => void;
  toast: string | null;
  showToast: (msg: string) => void;
}

const DEFAULT_LOCALITY: Locality = {
  name: "Anna Nagar, Madurai",
  pincode: "625020",
  lat: 9.9252,
  lng: 78.149,
};

const AppContext = createContext<AppContextValue | null>(null);

export function AppProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [token, setToken] = useState<string | null>(null);
  const [authLoading, setAuthLoading] = useState(true);
  const [localities, setLocalities] = useState<Locality[]>([DEFAULT_LOCALITY]);
  const [locality, setLocalityState] = useState<Locality>(DEFAULT_LOCALITY);
  const [cart, setCart] = useState<CartItem[]>([]);
  const [authModalOpen, setAuthModalOpen] = useState(false);
  const [toast, setToast] = useState<string | null>(null);

  const showToast = (msg: string) => {
    setToast(msg);
    setTimeout(() => setToast(null), 3200);
  };

  useEffect(() => {
    const savedLoc = localStorage.getItem("pb_locality");
    if (savedLoc) {
      try {
        setLocalityState(JSON.parse(savedLoc));
      } catch {}
    }
    const savedCart = localStorage.getItem("pb_cart");
    if (savedCart) {
      try {
        setCart(JSON.parse(savedCart));
      } catch {}
    }
    const savedToken = localStorage.getItem("pb_token");
    if (savedToken) {
      setToken(savedToken);
      apiFetch<{ user: User }>("/api/auth/me", { token: savedToken })
        .then((res) => setUser(res.user))
        .catch(() => {
          localStorage.removeItem("pb_token");
          setToken(null);
        })
        .finally(() => setAuthLoading(false));
    } else {
      setAuthLoading(false);
    }

    apiFetch<{ localities: Locality[] }>("/api/storefront/localities")
      .then((res) => {
        if (res.localities?.length) setLocalities(res.localities);
      })
      .catch(() => {});
  }, []);

  useEffect(() => {
    localStorage.setItem("pb_cart", JSON.stringify(cart));
  }, [cart]);

  const setLocality = (loc: Locality) => {
    setLocalityState(loc);
    localStorage.setItem("pb_locality", JSON.stringify(loc));
    showToast(`Delivery location set to ${loc.name}`);
  };

  const requestOtp = (phone: string, teamAccessCode = "") => apiFetch<{ challenge_id: string; resend_after: number }>(
    "/api/auth/otp/request", { method: "POST", body: JSON.stringify({ phone, role: "shop_owner", team_access_code: teamAccessCode }) }
  );

  const verifyOtp = async (challengeId: string, otp: string, teamAccessCode = "") => {
    const res = await apiFetch<{ access_token: string; user: User }>(
      "/api/auth/otp/verify",
      { method: "POST", body: JSON.stringify({ challenge_id: challengeId, otp, role: "shop_owner", team_access_code: teamAccessCode }) }
    );
    localStorage.setItem("pb_token", res.access_token);
    setToken(res.access_token);
    setUser(res.user);
    setAuthModalOpen(false);
    showToast(`Welcome, ${res.user.full_name}`);
    return res.user;
  };

  const logout = () => {
    localStorage.removeItem("pb_token");
    setToken(null);
    setUser(null);
    showToast("Signed out");
  };

  const addToCart = (item: Omit<CartItem, "quantity">, qty = 1) => {
    setCart((prev) => {
      const idx = prev.findIndex((c) => c.listing_id === item.listing_id);
      if (idx >= 0) {
        const next = [...prev];
        next[idx] = {
          ...next[idx],
          quantity: Math.min(item.max_stock, next[idx].quantity + qty),
        };
        return next;
      }
      return [...prev, { ...item, quantity: qty }];
    });
    showToast(`Added ${item.product_name} (${item.shop_name}) to cart`);
  };

  const updateCartQty = (listingId: number, qty: number) => {
    if (qty <= 0) {
      setCart((prev) => prev.filter((c) => c.listing_id !== listingId));
      return;
    }
    setCart((prev) =>
      prev.map((c) =>
        c.listing_id === listingId
          ? { ...c, quantity: Math.min(c.max_stock, qty) }
          : c
      )
    );
  };

  const removeFromCart = (listingId: number) => {
    setCart((prev) => prev.filter((c) => c.listing_id !== listingId));
  };

  const clearCart = () => setCart([]);

  const cartCount = cart.reduce((sum, i) => sum + i.quantity, 0);

  return (
    <AppContext.Provider
      value={{
        user,
        token,
        authLoading,
        requestOtp,
        verifyOtp,
        logout,
        locality,
        localities,
        setLocality,
        cart,
        addToCart,
        updateCartQty,
        removeFromCart,
        clearCart,
        cartCount,
        authModalOpen,
        setAuthModalOpen,
        toast,
        showToast,
      }}
    >
      {children}
      {user?.is_demo && <div role="status" className="fixed bottom-0 left-0 right-0 z-50 bg-amber-100 px-4 py-2 text-center text-xs font-semibold text-amber-950">Team demo · Read-only · Orders, listings, uploads and other changes are disabled.</div>}
      {toast && (
        <div
          className="fixed bottom-6 right-6 z-50 rounded-xl px-5 py-3 text-sm font-medium text-white shadow-xl transition-all"
          style={{ backgroundColor: "var(--pb-primary)" }}
        >
          {toast}
        </div>
      )}
    </AppContext.Provider>
  );
}

export function useApp() {
  const ctx = useContext(AppContext);
  if (!ctx) throw new Error("useApp must be used inside AppProvider");
  return ctx;
}
