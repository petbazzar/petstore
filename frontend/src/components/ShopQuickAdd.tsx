"use client";

import { Minus, Plus, ShoppingBag } from "lucide-react";
import { ActionButton } from "@/components/ActionControls";
import { useApp } from "@/context/AppContext";
import type { ProductSummary } from "@/features/storefront/api";

// One-tap Add to Cart on single-shop listing cards — shop-branded subdomains
// and ?shop_id= views alike. Renders only when the product carries a
// `shop_offer` (API was pinned to one shop with live stock). Adds the card's
// variant listing; shows a qty stepper once the listing is in the cart.
export function ShopQuickAdd({ product, compact = false }: { product: ProductSummary; compact?: boolean }) {
  const { cart, addToCart, updateCartQty, shopSite } = useApp();
  const offer = product.shop_offer;
  if (!offer) return null;

  const wrapClass = compact ? "px-3 pb-3" : "px-3.5 pb-3.5 sm:px-4 sm:pb-4";

  if (!offer.can_deliver) {
    return (
      <div className={wrapClass}>
        <span className="flex w-full items-center justify-center rounded-xl bg-neutral-200 px-3 py-2 text-[11px] font-bold text-neutral-500">
          Delivery unavailable
        </span>
      </div>
    );
  }

  const item = cart.find((c) => c.listing_id === offer.listing_id);

  const add = () =>
    addToCart({
      listing_id: offer.listing_id,
      variant_id: offer.variant_id,
      product_name: product.name,
      product_slug: product.slug,
      variant_label: offer.variant_label || "Standard",
      image_url: offer.image_url || product.image_url || "",
      shop_id: offer.shop_id ?? shopSite?.shop_id ?? 0,
      shop_name: offer.shop_name ?? shopSite?.name ?? "",
      shop_locality: offer.shop_locality ?? shopSite?.locality ?? "",
      price_inr: Number(offer.price_inr),
      delivery_charge_inr: Number(offer.delivery_charge_inr ?? 0),
      free_delivery_above_inr: Number(offer.free_delivery_above_inr ?? 0),
      distance_km: Number(offer.distance_km ?? 0),
      estimated_time: offer.estimated_time || "",
      max_stock: offer.stock_qty,
    });

  return (
    <div className={wrapClass}>
      {item ? (
        <div
          className="flex w-full items-center justify-between gap-1 rounded-xl border-2 px-1.5 py-1"
          style={{ borderColor: "var(--pb-primary)", backgroundColor: "var(--pb-primary-soft)" }}
        >
          <ActionButton
            type="button"
            aria-label="Decrease quantity"
            onClick={() => updateCartQty(offer.listing_id, item.quantity - 1)}
            className="flex h-7 w-7 items-center justify-center rounded-lg bg-white text-xs font-bold shadow-xs hover:bg-neutral-50"
            style={{ color: "var(--pb-primary)" }}
          >
            <Minus className="h-3.5 w-3.5" />
          </ActionButton>
          <span className="min-w-6 text-center text-xs font-extrabold" style={{ color: "var(--pb-primary)" }}>
            {item.quantity}
          </span>
          <ActionButton
            type="button"
            aria-label="Increase quantity"
            disabled={item.quantity >= offer.stock_qty}
            onClick={() => updateCartQty(offer.listing_id, item.quantity + 1)}
            className="flex h-7 w-7 items-center justify-center rounded-lg bg-white text-xs font-bold shadow-xs hover:bg-neutral-50 disabled:opacity-40"
            style={{ color: "var(--pb-primary)" }}
          >
            <Plus className="h-3.5 w-3.5" />
          </ActionButton>
        </div>
      ) : (
        <ActionButton
          type="button"
          onClick={add}
          className={`pb-btn-primary flex w-full items-center justify-center gap-1.5 rounded-xl text-xs font-bold shadow-sm transition ${compact ? "px-3 py-2" : "px-4 py-2.5"}`}
        >
          <ShoppingBag className="h-4 w-4" />
          Add{offer.variant_label && (product.variant_id || (product.variant_count ?? 0) > 1) ? ` · ${offer.variant_label}` : ""}
        </ActionButton>
      )}
    </div>
  );
}
