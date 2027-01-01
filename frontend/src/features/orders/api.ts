import { apiFetch } from "@/lib/api";

export interface OrderItem {
  id: number;
  image_url?: string;
  product_name: string;
  variant_label?: string;
  quantity: number;
  cancelled_quantity: number;
  remaining_quantity: number;
  remaining_line_total_inr: number;
  cancellations?: { id: number; quantity: number; reason: string }[];
}

export interface Order {
  id: number;
  order_number: string;
  shop_id: number;
  payment_method: string;
  status: string;
  subtotal_inr: number;
  total_inr: number;
  discount_inr?: number;
  coupon_code?: string | null;
  delivery_charge_inr: number;
  distance_km?: number;
  shop_name: string;
  delivery_address: string;
  delivery_locality: string;
  delivery_pincode?: string;
  delivery_lat?: number | null;
  delivery_lng?: number | null;
  customer_phone?: string;
  item_cancellation_version: number;
  delivery_change_count?: number;
  created_at: string;
  items: OrderItem[];
}

export interface CheckoutPayload {
  items: { listing_id: number; quantity: number }[];
  delivery_address: string;
  delivery_locality: string;
  delivery_pincode?: string;
  customer_phone: string;
  lat: number;
  lng: number;
  notes?: string;
  // Per-shop promo codes keyed by shop_id (one coupon per shop group).
  coupons?: Record<string, string>;
}

export interface CouponPreview {
  code: string;
  valid: boolean;
  reason: string | null;
  discount_inr: number;
}

export function validateCoupon(shopId: number, code: string, subtotal: number) {
  return apiFetch<CouponPreview>(
    `/api/storefront/coupons/validate?shop_id=${shopId}&code=${encodeURIComponent(code)}&subtotal=${subtotal}`
  );
}

export function getMyOrders(page: number, pageSize: number) {
  return apiFetch<{ orders: Order[]; total: number }>(`/api/orders/my?page=${page}&page_size=${pageSize}`);
}

export function placeOrder(payload: CheckoutPayload) {
  return apiFetch<{ orders: Order[] }>("/api/orders", { method: "POST", body: JSON.stringify(payload) });
}
