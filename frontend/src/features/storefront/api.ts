import { apiFetch } from "@/lib/api";
import type { Locality } from "@/context/AppContext";

// ---- Domain types (mobile storefront) ----

export interface ProductSummary {
  id: number;
  slug: string;
  name: string;
  image_url?: string;
  brand_name?: string;
  pet_type_name?: string;
  category_name?: string;
  min_price_inr: number;
  min_mrp_inr?: number;
  max_price_inr?: number;
  discount_pct?: number;
  shop_count?: number;
  variant_count?: number;
  semantic?: boolean;
  // variant_view listings emit one row per sellable variant.
  variant_id?: number;
  variant_label?: string;
  weight_grams?: number;
  // Present only when the catalog is pinned to one shop (?shop_id= or a shop
  // subdomain): that shop's cheapest in-stock listing + delivery quote, for
  // one-tap Add to Cart on the listing card. Null when the shop has no live
  // stock for the product.
  shop_offer?: ShopQuickOffer | null;
}

export interface ShopQuickOffer {
  listing_id: number;
  variant_id: number;
  variant_label?: string;
  price_inr: number;
  stock_qty: number;
  image_url?: string | null;
  shop_id?: number;
  shop_name?: string;
  shop_locality?: string;
  can_deliver: boolean;
  delivery_charge_inr?: number | null;
  distance_km?: number;
  estimated_time?: string;
  free_delivery_above_inr?: number;
  below_min_order?: boolean;
}

export interface ProductOffer {
  listing_id: number;
  shop_id: number;
  shop_name: string;
  shop_slug?: string;
  locality: string;
  price_inr: number;
  stock_qty: number;
  stock_status?: string;
  distance_km: number;
  rating?: number;
  review_count?: number;
  free_delivery_above_inr?: number;
  delivery?: {
    can_deliver?: boolean;
    delivery_charge_inr?: number;
    estimated_time?: string;
    below_min_order?: boolean;
    min_order_inr?: number;
  };
}

export interface ProductVariant {
  id: number;
  label?: string;
  name?: string;
  sku?: string;
  mrp_inr?: number;
  image_url?: string | null;
  offers: ProductOffer[];
}

export interface ProductDetail {
  product: {
    id: number;
    slug: string;
    name: string;
    image_url?: string;
    brand_name?: string;
    pet_type_name?: string;
    pet_type_slug?: string;
    category_name?: string;
    category_slug?: string;
    description?: string;
    tags?: string[];
    specifications_json?: string;
  };
  variants: ProductVariant[];
  images?: { url?: string; image_url?: string }[];
}

export interface FacetOption {
  value: string;
  product_count?: number;
}

export interface StorefrontFilters {
  categories?: { slug: string; name: string }[];
  subcategories?: { slug: string; name: string; category_slug?: string; parent_slug?: string }[];
  pet_types?: { slug: string; name: string; image_url?: string }[];
  brands?: { slug: string; name: string; product_count?: number }[];
  tags?: { tag_name: string; product_count?: number }[];
  pack_sizes?: { band: string; label: string; product_count?: number }[];
  price_range?: { min: number | null; max: number | null };
  facet_groups?: Record<string, FacetOption[]>;
}

export interface ProductsResponse {
  products: ProductSummary[];
  filters?: StorefrontFilters;
  total?: number;
  semantic_count?: number;
}

export interface HomeShop {
  id: number;
  name: string;
  slug?: string;
  locality?: string;
  city?: string;
  image_url?: string | null;
  rating?: number;
  distance_km?: number;
  delivery?: { can_deliver?: boolean; estimated_time?: string; delivery_charge_inr?: number };
}

export interface HomeData {
  pet_types?: { slug: string; name: string; image_url?: string; tagline?: string }[];
  categories?: { slug: string; name: string; image_url?: string; pet_slug?: string }[];
  featured_products?: ProductSummary[];
  shops?: HomeShop[];
  featured_services?: any[];
}

export interface Serviceability {
  deliverable: boolean;
  below_min_order?: boolean;
  min_order_inr?: number;
  delivery_fee_inr?: number;
  distance_km?: number;
  estimated_time?: string;
}

// ---- API calls ----

function locParams(locality: Locality) {
  return `lat=${locality.lat}&lng=${locality.lng}&pincode=${encodeURIComponent(locality.pincode || "")}`;
}

export function getHome(locality: Locality) {
  return apiFetch<HomeData>(`/api/storefront/home?${locParams(locality)}`);
}

export function getProducts(qs: string, signal?: AbortSignal) {
  return apiFetch<ProductsResponse>(`/api/storefront/products?${qs}`, { signal });
}

export function getProduct(slug: string, locality: Locality) {
  return apiFetch<ProductDetail>(`/api/storefront/products/${encodeURIComponent(slug)}?${locParams(locality)}`);
}

export function getServiceability(shopId: number, subtotal: number, locality: Locality) {
  return apiFetch<Serviceability>(
    `/api/storefront/serviceability?shop_id=${shopId}&${locParams(locality)}&subtotal=${subtotal}`
  );
}
