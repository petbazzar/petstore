"use client";

import React, { createContext, useContext, useEffect, useState } from "react";
import { Capacitor } from "@capacitor/core";
import { Geolocation } from "@capacitor/geolocation";
import { apiFetch } from "@/lib/api";
import { initPushNotifications, syncDeviceToken, removeDeviceToken } from "@/lib/push";
import { trackEvent } from "@/lib/analytics";
import { DogCatchOverlay } from "@/components/mobile/DogLoader";

// Resolved shop branding when the site is served on <shop>.<base-domain>
// (middleware header → root layout → this prop). Null on the normal portal.
export interface ShopSite {
  shop_id: number;
  name: string;
  slug?: string;
  subdomain: string;
  brand_logo_url: string | null;
  brand_color: string | null;
  brand_primary: string | null;
  brand_secondary?: string | null;
  brand_accent: string | null;
  brand_tagline: string | null;
  brand_hero_headline?: string | null;
  brand_hero_text?: string | null;
  brand_hero_cta?: string | null;
  brand_hero_image_url?: string | null;
  image_url?: string | null;
  description?: string | null;
  locality?: string | null;
  address?: string | null;
  phone?: string | null;
  rating?: number | null;
  offers?: {
    products: boolean;
    grooming: boolean;
    hostel: boolean;
    vet: boolean;
    training: boolean;
    mating: boolean;
  } | null;
}

export interface User {
  id: number;
  email: string;
  full_name: string;
  phone?: string;
  verified_email?: string | null;
  role: "customer" | "shop_owner" | "admin";
  default_locality?: string;
  default_pincode?: string;
  default_lat?: number;
  default_lng?: number;
  preferred_shop_id?: number | null;
}

export interface OtpChallenge {
  challenge_id: string;
  resend_after: number;
  channel: "email" | "sms";
  destination: string;
}

export interface Locality {
  name: string;
  pincode: string;
  lat: number;
  lng: number;
  isGps?: boolean;
}

function getClientKey(): string {
  let key = localStorage.getItem("pb_client_key");
  if (!key) {
    key = `g_${Math.random().toString(36).slice(2)}${Date.now().toString(36)}`;
    localStorage.setItem("pb_client_key", key);
  }
  return key;
}

function recordRecentLocation(loc: Locality) {
  // Best-effort history for the location modal; logged-in users are tied to
  // their account, guests to an opaque client key. Never overrides selection.
  const token = localStorage.getItem("pb_token");
  apiFetch("/api/locations/recent", {
    method: "POST",
    body: JSON.stringify({
      name: loc.name,
      pincode: loc.pincode || "",
      lat: loc.lat,
      lng: loc.lng,
      is_gps: !!loc.isGps,
      client_key: token ? undefined : getClientKey(),
    }),
  }).catch(() => {});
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
  requestOtp: (phone?: string, email?: string) => Promise<OtpChallenge>;
  verifyOtp: (challengeId: string, otp: string, fullName?: string) => Promise<User>;
  logout: () => void;
  locality: Locality | null;
  setLocality: (loc: Locality) => void;
  detectCurrentLocation: () => Promise<Locality | null>;
  locatingGps: boolean;
  locationModalOpen: boolean;
  setLocationModalOpen: (open: boolean) => void;
  locationModalTab: "search" | "map";
  openLocationModal: (tab?: "search" | "map") => void;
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
  shopSite: ShopSite | null;
  setPreferredShop: (shopId: number | null) => Promise<void>;
}

const AppContext = createContext<AppContextValue | null>(null);

export function AppProvider({ children, shopSite = null }: { children: React.ReactNode; shopSite?: ShopSite | null }) {
  const [user, setUser] = useState<User | null>(null);
  const [token, setToken] = useState<string | null>(null);
  const [authLoading, setAuthLoading] = useState(true);
  const [locality, setLocalityState] = useState<Locality | null>(null);
  const [locatingGps, setLocatingGps] = useState(false);
  const [locationModalOpen, setLocationModalOpen] = useState(false);
  const [locationModalTab, setLocationModalTab] = useState<"search" | "map">("search");
  const [cart, setCart] = useState<CartItem[]>([]);
  const [treatKey, setTreatKey] = useState(0);
  const [authModalOpen, setAuthModalOpen] = useState(false);
  const [toast, setToast] = useState<string | null>(null);

  const showToast = (msg: string) => {
    setToast(msg);
    setTimeout(() => setToast(null), 3200);
  };

  useEffect(() => {
    let hasLocation = false;
    const savedLoc = localStorage.getItem("pb_locality");
    if (savedLoc) {
      try {
        setLocalityState(JSON.parse(savedLoc));
        hasLocation = true;
      } catch {}
    }
    if (!hasLocation) {
      setLocationModalOpen(true);
      void detectCurrentLocation();
    }
    const savedCart = localStorage.getItem("pb_cart");
    if (savedCart) {
      try {
        setCart(JSON.parse(savedCart));
      } catch {}
    }
    initPushNotifications();
    const savedToken = localStorage.getItem("pb_token");
    if (savedToken) {
      setToken(savedToken);
      apiFetch<{ user: User }>("/api/auth/me", { token: savedToken })
        .then((res) => {
          setUser(res.user);
          syncDeviceToken(savedToken);
        })
        .catch(() => {
          localStorage.removeItem("pb_token");
          setToken(null);
        })
        .finally(() => setAuthLoading(false));
    } else {
      setAuthLoading(false);
    }

  }, []);

  const openLocationModal = (tab: "search" | "map" = "search") => {
    setLocationModalTab(tab);
    setLocationModalOpen(true);
  };

  useEffect(() => {
    localStorage.setItem("pb_cart", JSON.stringify(cart));
  }, [cart]);

  const setLocality = (loc: Locality) => {
    setLocalityState(loc);
    localStorage.setItem("pb_locality", JSON.stringify(loc));
    setLocationModalOpen(false);
    recordRecentLocation(loc);
    showToast(`Delivery location set to ${loc.name}`);
  };

  const detectCurrentLocation = async (): Promise<Locality | null> => {
    const isNative = Capacitor.isNativePlatform();
    if (!isNative && (typeof window === "undefined" || !("geolocation" in navigator))) {
      showToast("GPS location is not supported in this browser");
      return null;
    }
    setLocatingGps(true);
    try {
      let pos: GeolocationPosition;
      if (isNative) {
        // Capacitor plugin triggers the Android runtime permission dialog.
        const perm = await Geolocation.requestPermissions();
        if (perm.location !== "granted" && perm.coarseLocation !== "granted") {
          throw { code: 1 };
        }
        const p = await Geolocation.getCurrentPosition({
          enableHighAccuracy: true,
          timeout: 10000,
          maximumAge: 60000,
        });
        pos = {
          coords: {
            latitude: p.coords.latitude,
            longitude: p.coords.longitude,
            accuracy: p.coords.accuracy,
            altitude: p.coords.altitude,
            altitudeAccuracy: p.coords.altitudeAccuracy,
            heading: p.coords.heading,
            speed: p.coords.speed,
            toJSON: () => ({}),
          },
          timestamp: p.timestamp,
          toJSON: () => ({}),
        } as GeolocationPosition;
      } else {
        pos = await new Promise<GeolocationPosition>((resolve, reject) => {
          navigator.geolocation.getCurrentPosition(resolve, reject, {
            enableHighAccuracy: true,
            timeout: 10000,
            maximumAge: 60000,
          });
        });
      }
      const lat = Number(pos.coords.latitude.toFixed(5));
      const lng = Number(pos.coords.longitude.toFixed(5));
      let label = `Current Location (${lat.toFixed(3)}, ${lng.toFixed(3)})`;
      let pincode = "";

      try {
        const geoRes = await fetch(
          `https://nominatim.openstreetmap.org/reverse?format=json&lat=${lat}&lon=${lng}`,
          { headers: { Accept: "application/json" } }
        );
        if (geoRes.ok) {
          const geo = await geoRes.json();
          const addr = geo.address || {};
          const area =
            addr.suburb ||
            addr.neighbourhood ||
            addr.city_district ||
            addr.town ||
            addr.village ||
            addr.road;
          const city = addr.city || addr.state_district || "Madurai";
          if (area) label = `${area}, ${city}`;
          if (addr.postcode) pincode = String(addr.postcode);
        }
      } catch {
        // Fallback to exact GPS coordinates label if reverse-geocoding is unavailable
      }

      const gpsLoc: Locality = { name: label, pincode, lat, lng, isGps: true };
      setLocalityState(gpsLoc);
      localStorage.setItem("pb_locality", JSON.stringify(gpsLoc));
      setLocationModalOpen(false);
      recordRecentLocation(gpsLoc);
      showToast(`Using current GPS location: ${label}`);
      return gpsLoc;
    } catch (err: any) {
      const msg =
        err?.code === 1
          ? isNative
            ? "Location permission denied — allow it in Android Settings → Apps → Uyimo"
            : "Location permission denied — please allow GPS in browser settings"
          : "Unable to detect current GPS location";
      showToast(msg);
      return null;
    } finally {
      setLocatingGps(false);
    }
  };

  const requestOtp = (phone: string | undefined, email?: string) => apiFetch<OtpChallenge>(
    "/api/auth/otp/request", { method: "POST", body: JSON.stringify({ phone: phone || undefined, email: email || undefined, role: "customer" }) }
  );

  const verifyOtp = async (challengeId: string, otp: string, fullName = "") => {
    const res = await apiFetch<{ access_token: string; user: User }>(
      "/api/auth/otp/verify",
      { method: "POST", body: JSON.stringify({ challenge_id: challengeId, otp, full_name: fullName, role: "customer" }) }
    );
    localStorage.setItem("pb_token", res.access_token);
    setToken(res.access_token);
    setUser(res.user);
    syncDeviceToken(res.access_token);
    setAuthModalOpen(false);
    showToast(`Welcome, ${res.user.full_name}`);
    return res.user;
  };

  const logout = () => {
    const saved = localStorage.getItem("pb_token");
    removeDeviceToken(saved);
    localStorage.removeItem("pb_token");
    setToken(null);
    setUser(null);
    showToast("Signed out");
  };

  const addToCart = (item: Omit<CartItem, "quantity">, qty = 1) => {
    trackEvent("add_to_cart", window.location.pathname, {
      listing_id: item.listing_id,
      variant_id: item.variant_id,
      shop_id: item.shop_id,
      qty,
    });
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
    setTreatKey((k) => k + 1);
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

  // P4 "My shop" — persist the customer's preferred neighborhood shop; the
  // storefront ranks it first whenever it can fulfill.
  const setPreferredShop = async (shopId: number | null) => {
    const res = await apiFetch<{ preferred_shop_id: number | null }>("/api/auth/me/preferred-shop", {
      method: "PUT",
      body: JSON.stringify({ shop_id: shopId }),
      token,
    });
    setUser((u) => (u ? { ...u, preferred_shop_id: res.preferred_shop_id } : u));
    showToast(shopId ? "Saved as your shop — it's now your default" : "Removed your preferred shop");
  };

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
        setLocality,
        detectCurrentLocation,
        locatingGps,
        locationModalOpen,
        setLocationModalOpen,
        locationModalTab,
        openLocationModal,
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
        shopSite,
        setPreferredShop,
      }}
    >
      {children}
      {treatKey > 0 && <DogCatchOverlay key={treatKey} onDone={() => setTreatKey(0)} />}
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
