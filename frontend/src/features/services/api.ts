import { apiFetch } from "@/lib/api";
import type { Locality } from "@/context/AppContext";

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
  duration_label?: string;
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

export interface ServiceBooking {
  id: number;
  shop_id: number;
  shop_name?: string;
  package_id: number;
  package_name?: string;
  booking_date: string;
  time_slot: string;
  status: string;
}

export interface BookingPayload {
  shop_id: number;
  package_id: number;
  pet_type?: string;
  pet_name?: string;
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
