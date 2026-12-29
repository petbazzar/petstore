"use client";

import { useStorefrontRequest } from "@/lib/useStorefrontRequest";
import type { Locality } from "@/context/AppContext";
import type { HomeData, ProductDetail } from "./api";
import type { ServiceShop } from "@/features/services/api";

function locQs(locality: Locality) {
  return `lat=${locality.lat}&lng=${locality.lng}&pincode=${encodeURIComponent(locality.pincode || "")}`;
}

export function useHome(locality: Locality | null) {
  return useStorefrontRequest<HomeData>(locality ? `/api/storefront/home?${locQs(locality)}` : null);
}

export function useProductDetail(slug: string, locality: Locality | null) {
  return useStorefrontRequest<ProductDetail>(
    locality && slug ? `/api/storefront/products/${encodeURIComponent(slug)}?${locQs(locality)}` : null
  );
}

export function useServices(serviceType: string, locality: Locality | null) {
  const qs = locality
    ? new URLSearchParams({
        service_type: serviceType,
        lat: String(locality.lat),
        lng: String(locality.lng),
        pincode: locality.pincode || "",
      }).toString()
    : "";
  return useStorefrontRequest<{ services: ServiceShop[] }>(locality ? `/api/storefront/services?${qs}` : null);
}
