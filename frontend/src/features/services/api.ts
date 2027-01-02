import { apiFetch, formatINR } from "@/lib/api";
import type { Locality } from "@/context/AppContext";

export interface ServicePriceBand {
  label: string;
  min_kg?: number;
  max_kg?: number | null;
  price_inr: number;
}

export interface ServicePackage {
  id: number;
  variant_name?: string;
  name?: string;
  label?: string;
  service_type: string;
  pet_types?: string[];
  description?: string;
  price_inr?: number;
  price_on_request?: boolean;
  pricing_mode?: string; // flat | weight_band | hourly
  price_bands?: ServicePriceBand[];
  duration_label?: string;
}

/** Display price for a package row — banded/hourly packages keep a compact
 * single-line price so one variant doesn't explode into a long list. */
export function packagePriceLabel(pkg: ServicePackage): string {
  if (pkg.price_on_request) return "On request";
  const price = Number(pkg.price_inr || 0);
  if (!price) return "On request";
  if (pkg.pricing_mode === "weight_band") return `From ${formatINR(price)}`;
  if (pkg.pricing_mode === "hourly") return `${formatINR(price)} / hr`;
  return formatINR(price);
}

/** Resolve which band a declared pet weight falls into (client-side preview;
 * the backend resolves authoritatively at booking). */
export function resolvePriceBand(bands: ServicePriceBand[] | undefined, weightKg: number): ServicePriceBand | null {
  if (!bands?.length) return null;
  const sorted = [...bands].sort((a, b) => (a.max_kg == null ? 1 : 0) - (b.max_kg == null ? 1 : 0) || (a.max_kg ?? 0) - (b.max_kg ?? 0));
  return sorted.find((b) => weightKg >= (b.min_kg ?? 0) && (b.max_kg == null || weightKg < b.max_kg)) || null;
}

export interface ServiceShop {
  shop_id: number;
  name: string;
  locality?: string;
  distance_km?: number;
  rating?: number;
  phone?: string;
  starting_price_inr?: number;
  offers_vet?: boolean;
  vet_specialization?: string;
  grooming_pickup_drop?: boolean;
  hostel_pickup_drop?: boolean;
  pickup_drop_per_km_inr?: number;
  packages: ServicePackage[];
}

export interface ServiceBookingAddon {
  package_id: number;
  service_type?: string;
  variant_name: string;
  price_band_label?: string;
  price_inr: number;
}

export interface ServiceBooking {
  id: number;
  shop_id: number;
  shop_name?: string;
  package_id: number;
  package_name?: string;
  booking_date: string;
  time_slot: string;
  status: string;
  pet_weight_kg?: number;
  price_band_label?: string;
  addons?: ServiceBookingAddon[];
}

export interface BookingPayload {
  shop_id: number;
  package_id: number;
  addon_package_ids?: number[];
  pet_type?: string;
  pet_name?: string;
  pet_weight_kg?: number;
  booking_date: string;
  time_slot: string;
  include_pickup_drop: boolean;
  customer_phone: string;
  customer_address?: string;
  lat: number;
  lng: number;
  notes?: string;
}

export function getServices(serviceType: string, locality: Locality) {
  const qs = new URLSearchParams({
    service_type: serviceType,
    lat: String(locality.lat),
    lng: String(locality.lng),
    pincode: locality.pincode || "",
  });
  return apiFetch<{ services: ServiceShop[] }>(`/api/storefront/services?${qs}`);
}

export function getMyBookings() {
  return apiFetch<{ bookings: ServiceBooking[] }>("/api/services/bookings/my");
}

export function bookService(payload: BookingPayload) {
  return apiFetch<{ booking: ServiceBooking }>("/api/services/bookings", { method: "POST", body: JSON.stringify(payload) });
}
