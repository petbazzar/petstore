"use client";

import { useStorefrontRequest } from "@/lib/useStorefrontRequest";
import { useApp, type Locality } from "@/context/AppContext";
import type { HomeData, ProductDetail } from "./api";
import type { ServiceShop } from "@/features/services/api";

function locQs(locality: Locality) {
  return `lat=${locality.lat}&lng=${locality.lng}&pincode=${encodeURIComponent(locality.pincode || "")}`;
}

// Shop-mode scoping: on a <shop>.<domain> storefront every catalog request is
// pinned to that shop, so the subdomain never shows another seller's data.
function useShopScopeQs(): string {
  const { shopSite } = useApp();
  return shopSite ? `&shop_id=${shopSite.shop_id}` : "";
}

export function useHome(locality: Locality | null) {
  const scope = useShopScopeQs();
  return useStorefrontRequest<HomeData>(locality ? `/api/storefront/home?${locQs(locality)}${scope}` : null);
}

export function useProductDetail(slug: string, locality: Locality | null) {
  const scope = useShopScopeQs();
  return useStorefrontRequest<ProductDetail>(
    locality && slug ? `/api/storefront/products/${encodeURIComponent(slug)}?${locQs(locality)}${scope}` : null
  );
}

export function useServices(serviceType: string, locality: Locality | null) {
  const scope = useShopScopeQs();
  const qs = locality
    ? new URLSearchParams({
        service_type: serviceType,
        lat: String(locality.lat),
        lng: String(locality.lng),
        pincode: locality.pincode || "",
      }).toString()
    : "";
  return useStorefrontRequest<{ services: ServiceShop[] }>(locality ? `/api/storefront/services?${qs}${scope}` : null);
}
