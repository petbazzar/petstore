"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import {
  LayoutDashboard,
  Package,
  Boxes,
  ShoppingCart,
  FilePlus2,
  Truck,
  Store,
  ArrowLeft,
  AlertTriangle,
  Plus,
  Search,
  History,
  Menu,
  X,
} from "lucide-react";
import { useApp } from "@/context/AppContext";
import { apiFetch, formatINR } from "@/lib/api";

type ShopTab = "overview" | "catalog" | "inventory" | "orders" | "custom" | "delivery";

export default function ShopPortalPage() {
  const { user, login, setAuthModalOpen, showToast } = useApp();
  const [tab, setTab] = useState<ShopTab>("overview");
  const [mobileNav, setMobileNav] = useState(false);

  const [dashboard, setDashboard] = useState<any>(null);
  const [listings, setListings] = useState<any[]>([]);
  const [movements, setMovements] = useState<any[]>([]);
  const [masterVariants, setMasterVariants] = useState<any[]>([]);
  const [masterQ, setMasterQ] = useState("");
  const [orders, setOrders] = useState<any[]>([]);
  const [customData, setCustomData] = useState<any>({ requests: [], pet_types: [], categories: [] });
  const [loading, setLoading] = useState(true);

  // Delivery slab editor state
  const [maxKm, setMaxKm] = useState(12);
  const [freeAbove, setFreeAbove] = useState(1499);
  const [slabs, setSlabs] = useState<any[]>([]);

  // Custom product submission form
  const [cpName, setCpName] = useState("");
  const [cpBrand, setCpBrand] = useState("");
  const [cpPetId, setCpPetId] = useState(1);
  const [cpCatId, setCpCatId] = useState(1);
  const [cpVariant, setCpVariant] = useState("2 kg Pack");
  const [cpPrice, setCpPrice] = useState("1450");
  const [cpMrp, setCpMrp] = useState("1590");
  const [cpStock, setCpStock] = useState("10");
  const [cpDesc, setCpDesc] = useState("");

  const isAllowed = user && (user.role === "shop_owner" || user.role === "admin");

  const loadAll = async () => {
    if (!isAllowed) {
      setLoading(false);
      return;
    }
    setLoading(true);
    try {
      const [d, l, m, o, cr, mc] = await Promise.all([
        apiFetch("/api/shop/dashboard"),
        apiFetch("/api/shop/listings"),
        apiFetch("/api/shop/stock-movements"),
        apiFetch("/api/shop/orders"),
        apiFetch("/api/shop/custom-requests"),
        apiFetch(`/api/shop/master-catalog?q=${encodeURIComponent(masterQ)}`),
      ]);
      setDashboard(d);
      setMaxKm(Number(d.shop.max_delivery_km));
      setFreeAbove(Number(d.shop.free_delivery_above_inr));
      setSlabs(d.delivery_slabs || []);
      setListings(l.listings || []);
      setMovements(m.movements || []);
      setOrders(o.orders || []);
      setCustomData(cr);
      setMasterVariants(mc.variants || []);
    } catch (e) {
      console.error(e);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAll();
  }, [user]);

  const searchMaster = async (q: string) => {
    setMasterQ(q);
    const res = await apiFetch(`/api/shop/master-catalog?q=${encodeURIComponent(q)}`);
    setMasterVariants(res.variants || []);
  };

  const addMasterToShop = async (v: any) => {
    const defaultPrice = Math.round(Number(v.mrp_inr) * 0.94);
    await apiFetch("/api/shop/listings", {
      method: "POST",
      body: JSON.stringify({
        variant_id: v.variant_id,
        price_inr: defaultPrice,
        stock_qty: 12,
        low_stock_threshold: 5,
      }),
    });
    showToast(`Listed ${v.product_name} (${v.variant_label}) at ${formatINR(defaultPrice)}`);
    loadAll();
  };

  const adjustStock = async (listingId: number, delta: number) => {
    await apiFetch(`/api/shop/listings/${listingId}/adjust-stock`, {
      method: "POST",
      body: JSON.stringify({
        change_qty: delta,
        reason: delta > 0 ? "restock" : "manual_deduction",
        note: `Quick adjustment (${delta > 0 ? "+" : ""}${delta})`,
      }),
    });
    showToast("Stock updated & logged");
    loadAll();
  };

  const updateOrderStatus = async (orderId: number, status: string) => {
    await apiFetch(`/api/shop/orders/${orderId}/status`, {
      method: "PATCH",
      body: JSON.stringify({ status }),
    });
    showToast(`Order marked as ${status.replace("_", " ")}`);
    loadAll();
  };

  const submitCustomProduct = async (e: React.FormEvent) => {
    e.preventDefault();
    await apiFetch("/api/shop/custom-requests", {
      method: "POST",
      body: JSON.stringify({
        product_name: cpName,
        brand_name: cpBrand,
        pet_type_id: Number(cpPetId),
        category_id: Number(cpCatId),
        variant_label: cpVariant,
        proposed_price_inr: Number(cpPrice),
        mrp_inr: Number(cpMrp),
        initial_stock: Number(cpStock),
        description: cpDesc,
      }),
    });
    setCpName("");
    setCpBrand("");
    setCpDesc("");
    showToast("Submitted for Platform Admin approval");
    loadAll();
  };

  const saveDeliverySlabs = async (e: React.FormEvent) => {
    e.preventDefault();
    await apiFetch("/api/shop/delivery-slabs", {
      method: "PUT",
      body: JSON.stringify({
        max_delivery_km: Number(maxKm),
        free_delivery_above_inr: Number(freeAbove),
        slabs: slabs.map((s) => ({
          min_km: Number(s.min_km),
          max_km: Number(s.max_km),
          charge_inr: Number(s.charge_inr),
          estimated_time_label: s.estimated_time_label,
        })),
      }),
    });
    showToast("Distance-based delivery charges saved!");
    loadAll();
  };

  if (!isAllowed) {
    return (
      <div className="flex min-h-screen items-center justify-center p-6">
        <div className="pb-card max-w-md p-8 text-center">
          <Store className="mx-auto h-12 w-12" style={{ color: "var(--pb-primary)" }} />
          <h1 className="mt-4 text-2xl font-extrabold">Shop Owner Web Portal</h1>
          <p className="mt-2 text-sm" style={{ color: "var(--pb-on-surface-muted)" }}>
            Sign in with a Shop Owner account to manage listings, stock, COD orders, custom product submissions, and distance-based delivery charges.
          </p>
          <div className="mt-6 flex flex-col gap-2.5">
            <button
              onClick={() => login("shop@pawbazaar.in", "password123")}
              className="pb-btn-primary rounded-xl py-3 text-sm font-bold"
            >
              Instant Demo Login: Meenakshi Pet Mart
            </button>
            <button
              onClick={() => setAuthModalOpen(true)}
              className="rounded-xl border bg-white py-2.5 text-sm font-semibold"
              style={{ borderColor: "var(--pb-border)" }}
            >
              Sign in with another account
            </button>
            <Link href="/" className="mt-2 text-xs font-semibold hover:underline" style={{ color: "var(--pb-primary)" }}>
              &larr; Back to Customer Storefront
            </Link>
          </div>
        </div>
      </div>
    );
  }

  const navLinks: { key: ShopTab; label: string; icon: any; badge?: number }[] = [
    { key: "overview", label: "Overview", icon: LayoutDashboard },
    { key: "catalog", label: "Add Master Products", icon: Package },
    { key: "inventory", label: "Inventory & Stock", icon: Boxes, badge: dashboard?.metrics?.low_stock_count },
    { key: "orders", label: "COD Orders", icon: ShoppingCart, badge: dashboard?.metrics?.pending_orders },
    { key: "custom", label: "Custom Requests", icon: FilePlus2, badge: dashboard?.metrics?.pending_custom_requests },
    { key: "delivery", label: "Delivery Charges (km)", icon: Truck },
  ];

  return (
    <div className="min-h-screen flex flex-col lg:flex-row">
      {/* Left Sidebar */}
      <aside
        className="w-full shrink-0 border-b bg-white lg:w-64 lg:border-b-0 lg:border-r"
        style={{ borderColor: "var(--pb-border)" }}
      >
        <div className="flex items-center justify-between border-b p-4 lg:p-5" style={{ borderColor: "var(--pb-border)" }}>
          <div>
            <div className="flex items-center gap-2 font-extrabold" style={{ color: "var(--pb-primary)" }}>
              <Store className="h-5 w-5" />
              <span className="truncate">{dashboard?.shop?.name || "Shop Portal"}</span>
            </div>
            <div className="mt-0.5 text-[11px] font-semibold uppercase tracking-wider" style={{ color: "var(--pb-secondary)" }}>
              Shop Owner Portal
            </div>
          </div>
          <button onClick={() => setMobileNav(!mobileNav)} className="rounded-lg border p-1.5 lg:hidden" style={{ borderColor: "var(--pb-border)" }}>
            {mobileNav ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
          </button>
        </div>

        <nav className={`${mobileNav ? "block" : "hidden"} space-y-1 p-3 lg:block`}>
          {navLinks.map((n) => {
            const active = tab === n.key;
            return (
              <button
                key={n.key}
                onClick={() => {
                  setTab(n.key);
                  setMobileNav(false);
                }}
                className={`flex w-full items-center justify-between rounded-xl px-3.5 py-2.5 text-sm font-semibold transition ${
                  active ? "" : "hover:bg-neutral-50"
                }`}
                style={
                  active
                    ? { backgroundColor: "var(--pb-primary-soft)", color: "var(--pb-primary-soft-text)" }
                    : { color: "var(--pb-on-surface-muted)" }
                }
              >
                <span className="flex items-center gap-2.5">
                  <n.icon className="h-4 w-4" />
                  {n.label}
                </span>
                {!!n.badge && (
                  <span className="rounded-full px-2 py-0.5 text-[11px] font-bold text-white" style={{ backgroundColor: "var(--pb-secondary)" }}>
                    {n.badge}
                  </span>
                )}
              </button>
            );
          })}

          <div className="mt-6 border-t pt-4 space-y-1" style={{ borderColor: "var(--pb-border)" }}>
            <Link
              href="/"
              className="flex items-center gap-2 rounded-xl px-3.5 py-2 text-xs font-bold hover:bg-neutral-50"
              style={{ color: "var(--pb-primary)" }}
            >
              <ArrowLeft className="h-3.5 w-3.5" /> Storefront View
            </Link>
            <Link
              href="/admin"
              className="flex items-center gap-2 rounded-xl px-3.5 py-2 text-xs font-semibold hover:bg-neutral-50"
              style={{ color: "var(--pb-on-surface-muted)" }}
            >
              Platform Admin Portal &rarr;
            </Link>
          </div>
        </nav>
      </aside>

      {/* Main Content */}
      <main className="flex-1 p-5 sm:p-8">
        {/* Breadcrumb Header */}
        <div className="mb-6 flex flex-wrap items-center justify-between gap-4">
          <div>
            <div className="text-xs font-medium" style={{ color: "var(--pb-on-surface-muted)" }}>
              Shop Portal / {navLinks.find((n) => n.key === tab)?.label}
            </div>
            <h1 className="mt-0.5 text-2xl font-extrabold tracking-tight">
              {navLinks.find((n) => n.key === tab)?.label}
            </h1>
          </div>
          <div className="flex gap-2">
            <button onClick={() => setTab("custom")} className="rounded-xl border bg-white px-3.5 py-2 text-xs font-bold" style={{ borderColor: "var(--pb-border)" }}>
              + Submit Missing Product
            </button>
            <button onClick={() => setTab("catalog")} className="pb-btn-primary rounded-xl px-3.5 py-2 text-xs font-bold">
              + Add From Master Catalog
            </button>
          </div>
        </div>

        {loading ? (
          <div className="h-64 animate-pulse rounded-2xl bg-neutral-200/70" />
        ) : (
          <>
            {/* OVERVIEW TAB */}
            {tab === "overview" && (
              <div className="space-y-6">
                <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
                  <div className="pb-card p-5">
                    <div className="text-xs font-semibold" style={{ color: "var(--pb-on-surface-muted)" }}>Shop Revenue (COD)</div>
                    <div className="mt-2 text-2xl font-extrabold">{formatINR(dashboard?.metrics?.total_revenue_inr)}</div>
                    <div className="mt-1 text-xs font-semibold" style={{ color: "var(--pb-primary)" }}>{dashboard?.metrics?.total_orders} orders</div>
                  </div>
                  <div className="pb-card p-5">
                    <div className="text-xs font-semibold" style={{ color: "var(--pb-on-surface-muted)" }}>Pending Orders</div>
                    <div className="mt-2 text-2xl font-extrabold">{dashboard?.metrics?.pending_orders}</div>
                    <div className="mt-1 text-xs" style={{ color: "var(--pb-on-surface-muted)" }}>Awaiting packing / dispatch</div>
                  </div>
                  <div className="pb-card p-5">
                    <div className="text-xs font-semibold" style={{ color: "var(--pb-on-surface-muted)" }}>Active Listings</div>
                    <div className="mt-2 text-2xl font-extrabold">{dashboard?.metrics?.active_listings}</div>
                    <div className="mt-1 text-xs" style={{ color: "var(--pb-on-surface-muted)" }}>Linked to Master Catalog</div>
                  </div>
                  <div className="pb-card p-5">
                    <div className="text-xs font-semibold" style={{ color: "var(--pb-on-surface-muted)" }}>Low-Stock Alerts</div>
                    <div className="mt-2 text-2xl font-extrabold" style={{ color: "var(--pb-secondary)" }}>
                      {dashboard?.metrics?.low_stock_count}
                    </div>
                    <div className="mt-1 text-xs font-semibold" style={{ color: "var(--pb-secondary)" }}>Needs restock</div>
                  </div>
                </div>

                {/* Low Stock Quick Alert */}
                <div className="pb-card overflow-hidden">
                  <div className="flex items-center justify-between border-b px-5 py-4" style={{ borderColor: "var(--pb-border)" }}>
                    <div className="flex items-center gap-2 font-bold">
                      <AlertTriangle className="h-4 w-4 text-amber-600" />
                      Low-Stock Items
                    </div>
                    <button onClick={() => setTab("inventory")} className="text-xs font-bold hover:underline" style={{ color: "var(--pb-primary)" }}>
                      Manage all inventory &rarr;
                    </button>
                  </div>
                  <div className="overflow-x-auto">
                    <table className="w-full text-left text-sm">
                      <thead className="text-xs uppercase" style={{ backgroundColor: "var(--pb-surface)", color: "var(--pb-on-surface-muted)" }}>
                        <tr>
                          <th className="px-5 py-3">Product</th>
                          <th className="px-5 py-3">Price</th>
                          <th className="px-5 py-3">Stock</th>
                          <th className="px-5 py-3">Quick Restock</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y" style={{ borderColor: "var(--pb-border)" }}>
                        {listings.filter((l) => l.stock_qty <= l.low_stock_threshold).slice(0, 5).map((l) => (
                          <tr key={l.id}>
                            <td className="px-5 py-3.5 font-semibold">
                              {l.product_name} <span className="text-xs font-normal opacity-70">({l.variant_label})</span>
                            </td>
                            <td className="px-5 py-3.5 font-bold">{formatINR(l.price_inr)}</td>
                            <td className="px-5 py-3.5">
                              <span className="rounded-full px-2.5 py-0.5 text-xs font-bold" style={{ backgroundColor: "var(--pb-warning-soft)", color: "var(--pb-warning)" }}>
                                {l.stock_qty} left
                              </span>
                            </td>
                            <td className="px-5 py-3.5">
                              <button onClick={() => adjustStock(l.id, 10)} className="pb-btn-primary rounded-lg px-3 py-1.5 text-xs font-bold">
                                +10 Units
                              </button>
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              </div>
            )}

            {/* MASTER CATALOG SEARCH & ADD LISTING */}
            {tab === "catalog" && (
              <div className="pb-card overflow-hidden">
                <div className="flex flex-wrap items-center justify-between gap-3 border-b p-5" style={{ borderColor: "var(--pb-border)" }}>
                  <div>
                    <h2 className="font-bold">Centrally Managed Master Catalog</h2>
                    <p className="text-xs" style={{ color: "var(--pb-on-surface-muted)" }}>
                      Select any master product variant to publish your shop&apos;s price &amp; stock immediately.
                    </p>
                  </div>
                  <div className="flex items-center rounded-xl border bg-white px-3 py-1.5" style={{ borderColor: "var(--pb-border)" }}>
                    <Search className="mr-2 h-4 w-4 opacity-50" />
                    <input
                      value={masterQ}
                      onChange={(e) => searchMaster(e.target.value)}
                      placeholder="Search master catalog..."
                      className="text-sm outline-none"
                    />
                  </div>
                </div>
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-sm">
                    <thead className="text-xs uppercase" style={{ backgroundColor: "var(--pb-surface)", color: "var(--pb-on-surface-muted)" }}>
                      <tr>
                        <th className="px-5 py-3">Master Product &amp; Variant</th>
                        <th className="px-5 py-3">SKU</th>
                        <th className="px-5 py-3">MRP</th>
                        <th className="px-5 py-3">Shop Status</th>
                        <th className="px-5 py-3">Action</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y" style={{ borderColor: "var(--pb-border)" }}>
                      {masterVariants.map((v) => (
                        <tr key={v.variant_id}>
                          <td className="px-5 py-3.5">
                            <div className="flex items-center gap-3">
                              <img src={v.image_url} alt={v.product_name} className="h-10 w-10 rounded-lg object-cover" />
                              <div>
                                <div className="font-bold">{v.product_name}</div>
                                <div className="text-xs" style={{ color: "var(--pb-on-surface-muted)" }}>
                                  {v.brand_name} &middot; {v.variant_label}
                                </div>
                              </div>
                            </div>
                          </td>
                          <td className="px-5 py-3.5 text-xs font-mono">{v.sku}</td>
                          <td className="px-5 py-3.5 font-semibold">{formatINR(v.mrp_inr)}</td>
                          <td className="px-5 py-3.5">
                            {v.existing_listing_id ? (
                              <span className="rounded-full px-2.5 py-0.5 text-xs font-bold" style={{ backgroundColor: "var(--pb-success-soft)", color: "var(--pb-success)" }}>
                                Listed at {formatINR(v.shop_price_inr)} ({v.stock_qty} qty)
                              </span>
                            ) : (
                              <span className="text-xs opacity-60">Not listed</span>
                            )}
                          </td>
                          <td className="px-5 py-3.5">
                            <button onClick={() => addMasterToShop(v)} className="pb-btn-primary rounded-lg px-3 py-1.5 text-xs font-bold">
                              {v.existing_listing_id ? "Update Listing" : "+ Add to Shop"}
                            </button>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            )}

            {/* INVENTORY & STOCK MOVEMENTS */}
            {tab === "inventory" && (
              <div className="space-y-6">
                <div className="pb-card overflow-hidden">
                  <div className="border-b px-5 py-4 font-bold" style={{ borderColor: "var(--pb-border)" }}>
                    Shop Listings &amp; Manual Stock Adjustment ({listings.length})
                  </div>
                  <div className="overflow-x-auto">
                    <table className="w-full text-left text-sm">
                      <thead className="text-xs uppercase" style={{ backgroundColor: "var(--pb-surface)", color: "var(--pb-on-surface-muted)" }}>
                        <tr>
                          <th className="px-5 py-3">Product &amp; Variant</th>
                          <th className="px-5 py-3">Shop Price</th>
                          <th className="px-5 py-3">Stock</th>
                          <th className="px-5 py-3">Adjust Stock</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y" style={{ borderColor: "var(--pb-border)" }}>
                        {listings.map((l) => (
                          <tr key={l.id}>
                            <td className="px-5 py-3.5">
                              <div className="font-bold">{l.product_name}</div>
                              <div className="text-xs" style={{ color: "var(--pb-on-surface-muted)" }}>
                                {l.variant_label} &middot; {l.sku}
                              </div>
                            </td>
                            <td className="px-5 py-3.5 font-bold">{formatINR(l.price_inr)}</td>
                            <td className="px-5 py-3.5">
                              <span
                                className="rounded-full px-2.5 py-0.5 text-xs font-bold"
                                style={
                                  l.stock_qty <= l.low_stock_threshold
                                    ? { backgroundColor: "var(--pb-warning-soft)", color: "var(--pb-warning)" }
                                    : { backgroundColor: "var(--pb-success-soft)", color: "var(--pb-success)" }
                                }
                              >
                                {l.stock_qty} units
                              </span>
                            </td>
                            <td className="px-5 py-3.5">
                              <div className="flex items-center gap-1.5">
                                <button onClick={() => adjustStock(l.id, -1)} className="rounded-lg border px-2.5 py-1 text-xs font-bold hover:bg-neutral-50" style={{ borderColor: "var(--pb-border)" }}>
                                  -1
                                </button>
                                <button onClick={() => adjustStock(l.id, 5)} className="pb-btn-primary rounded-lg px-2.5 py-1 text-xs font-bold">
                                  +5
                                </button>
                                <button onClick={() => adjustStock(l.id, 20)} className="rounded-lg border px-2.5 py-1 text-xs font-bold hover:bg-neutral-50" style={{ borderColor: "var(--pb-border)" }}>
                                  +20
                                </button>
                              </div>
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>

                <div className="pb-card overflow-hidden">
                  <div className="flex items-center gap-2 border-b px-5 py-4 font-bold" style={{ borderColor: "var(--pb-border)" }}>
                    <History className="h-4 w-4" style={{ color: "var(--pb-primary)" }} />
                    Stock Movement History
                  </div>
                  <div className="overflow-x-auto">
                    <table className="w-full text-left text-xs">
                      <thead className="uppercase" style={{ backgroundColor: "var(--pb-surface)", color: "var(--pb-on-surface-muted)" }}>
                        <tr>
                          <th className="px-5 py-3">Product</th>
                          <th className="px-5 py-3">Change</th>
                          <th className="px-5 py-3">Prev &rarr; New</th>
                          <th className="px-5 py-3">Reason</th>
                          <th className="px-5 py-3">Time</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y" style={{ borderColor: "var(--pb-border)" }}>
                        {movements.slice(0, 15).map((m) => (
                          <tr key={m.id}>
                            <td className="px-5 py-3 font-semibold">{m.product_name} ({m.variant_label})</td>
                            <td className={`px-5 py-3 font-bold ${m.change_qty >= 0 ? "text-green-700" : "text-red-600"}`}>
                              {m.change_qty > 0 ? `+${m.change_qty}` : m.change_qty}
                            </td>
                            <td className="px-5 py-3">{m.previous_qty} &rarr; {m.new_qty}</td>
                            <td className="px-5 py-3 capitalize">{m.reason.replace("_", " ")} {m.note ? `(${m.note})` : ""}</td>
                            <td className="px-5 py-3 opacity-70">{new Date(m.created_at).toLocaleString()}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              </div>
            )}

            {/* COD ORDERS MANAGEMENT */}
            {tab === "orders" && (
              <div className="space-y-4">
                {orders.map((o) => (
                  <div key={o.id} className="pb-card p-5">
                    <div className="flex flex-wrap items-center justify-between gap-4 border-b pb-3" style={{ borderColor: "var(--pb-border)" }}>
                      <div>
                        <span className="text-base font-extrabold">{o.order_number}</span>
                        <span className="ml-2 rounded-full px-2.5 py-0.5 text-xs font-bold" style={{ backgroundColor: "var(--pb-primary-soft)", color: "var(--pb-primary-soft-text)" }}>
                          COD &middot; {formatINR(o.total_inr)}
                        </span>
                        <div className="mt-1 text-xs" style={{ color: "var(--pb-on-surface-muted)" }}>
                          Customer: <strong>{o.customer_name}</strong> ({o.customer_phone}) &middot; {o.delivery_locality} ({o.distance_km} km)
                        </div>
                      </div>
                      <select
                        value={o.status}
                        onChange={(e) => updateOrderStatus(o.id, e.target.value)}
                        className="rounded-xl border bg-white px-3 py-2 text-xs font-bold"
                        style={{ borderColor: "var(--pb-primary)" }}
                      >
                        <option value="placed">Placed</option>
                        <option value="confirmed">Confirmed</option>
                        <option value="packed">Packed</option>
                        <option value="out_for_delivery">Out for Delivery</option>
                        <option value="delivered">Delivered (COD Collected)</option>
                        <option value="cancelled">Cancelled</option>
                      </select>
                    </div>
                    <div className="mt-3 space-y-1.5 text-xs">
                      {(o.items || []).map((it: any) => (
                        <div key={it.id} className="flex justify-between">
                          <span>{it.product_name} ({it.variant_label}) &times; {it.quantity}</span>
                          <span className="font-bold">{formatINR(it.line_total_inr)}</span>
                        </div>
                      ))}
                    </div>
                  </div>
                ))}
              </div>
            )}

            {/* CUSTOM PRODUCT REQUESTS */}
            {tab === "custom" && (
              <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
                <form onSubmit={submitCustomProduct} className="pb-card space-y-3.5 p-6 lg:col-span-5">
                  <h2 className="text-base font-extrabold">Submit Missing Product</h2>
                  <p className="text-xs" style={{ color: "var(--pb-on-surface-muted)" }}>
                    Submitted items stay hidden from customers until Platform Admin approves and links or creates a master product.
                  </p>
                  <input required placeholder="Product Name" value={cpName} onChange={(e) => setCpName(e.target.value)} className="w-full rounded-xl border px-3 py-2 text-sm" style={{ borderColor: "var(--pb-border)" }} />
                  <input required placeholder="Brand Name (e.g. Acana)" value={cpBrand} onChange={(e) => setCpBrand(e.target.value)} className="w-full rounded-xl border px-3 py-2 text-sm" style={{ borderColor: "var(--pb-border)" }} />
                  <div className="grid grid-cols-2 gap-3">
                    <select value={cpPetId} onChange={(e) => setCpPetId(Number(e.target.value))} className="rounded-xl border px-3 py-2 text-sm" style={{ borderColor: "var(--pb-border)" }}>
                      {(customData.pet_types || []).map((pt: any) => <option key={pt.id} value={pt.id}>{pt.name}</option>)}
                    </select>
                    <select value={cpCatId} onChange={(e) => setCpCatId(Number(e.target.value))} className="rounded-xl border px-3 py-2 text-sm" style={{ borderColor: "var(--pb-border)" }}>
                      {(customData.categories || []).map((c: any) => <option key={c.id} value={c.id}>{c.name}</option>)}
                    </select>
                  </div>
                  <div className="grid grid-cols-3 gap-2">
                    <input required placeholder="Pack Size" value={cpVariant} onChange={(e) => setCpVariant(e.target.value)} className="rounded-xl border px-3 py-2 text-sm" style={{ borderColor: "var(--pb-border)" }} />
                    <input required type="number" placeholder="Price INR" value={cpPrice} onChange={(e) => setCpPrice(e.target.value)} className="rounded-xl border px-3 py-2 text-sm" style={{ borderColor: "var(--pb-border)" }} />
                    <input required type="number" placeholder="MRP INR" value={cpMrp} onChange={(e) => setCpMrp(e.target.value)} className="rounded-xl border px-3 py-2 text-sm" style={{ borderColor: "var(--pb-border)" }} />
                  </div>
                  <input required type="number" placeholder="Initial Stock Qty" value={cpStock} onChange={(e) => setCpStock(e.target.value)} className="w-full rounded-xl border px-3 py-2 text-sm" style={{ borderColor: "var(--pb-border)" }} />
                  <textarea rows={2} placeholder="Short product description..." value={cpDesc} onChange={(e) => setCpDesc(e.target.value)} className="w-full rounded-xl border px-3 py-2 text-sm" style={{ borderColor: "var(--pb-border)" }} />
                  <button type="submit" className="pb-btn-primary w-full rounded-xl py-2.5 text-sm font-bold">
                    Submit for Admin Approval
                  </button>
                </form>

                <div className="pb-card overflow-hidden lg:col-span-7">
                  <div className="border-b px-5 py-4 font-bold" style={{ borderColor: "var(--pb-border)" }}>
                    Submission Status Tracker
                  </div>
                  <div className="divide-y p-5" style={{ borderColor: "var(--pb-border)" }}>
                    {(customData.requests || []).map((r: any) => (
                      <div key={r.id} className="flex flex-wrap items-center justify-between gap-2 py-3 first:pt-0">
                        <div>
                          <div className="text-sm font-bold">{r.product_name}</div>
                          <div className="text-xs" style={{ color: "var(--pb-on-surface-muted)" }}>
                            {r.brand_name} &middot; {r.variant_label} &middot; Proposed {formatINR(r.proposed_price_inr)}
                          </div>
                          {r.admin_notes && <div className="mt-1 text-xs italic opacity-75">Admin: {r.admin_notes}</div>}
                        </div>
                        <span
                          className="rounded-full px-3 py-1 text-xs font-bold capitalize"
                          style={
                            r.status === "pending"
                              ? { backgroundColor: "var(--pb-warning-soft)", color: "var(--pb-warning)" }
                              : r.status === "rejected"
                              ? { backgroundColor: "var(--pb-error-soft)", color: "var(--pb-error)" }
                              : { backgroundColor: "var(--pb-success-soft)", color: "var(--pb-success)" }
                          }
                        >
                          {r.status.replace("_", " ")}
                        </span>
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            )}

            {/* DISTANCE-BASED DELIVERY CHARGES SETTINGS */}
            {tab === "delivery" && (
              <form onSubmit={saveDeliverySlabs} className="pb-card max-w-3xl space-y-5 p-6">
                <div>
                  <h2 className="text-lg font-extrabold">Distance-Based Delivery Charges</h2>
                  <p className="mt-1 text-xs" style={{ color: "var(--pb-on-surface-muted)" }}>
                    Set your maximum Madurai delivery radius and charge slabs by road distance (km). Changes apply immediately on the storefront.
                  </p>
                </div>

                <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                  <div>
                    <label className="mb-1 block text-xs font-bold">Maximum Delivery Distance (km)</label>
                    <input type="number" step="0.5" value={maxKm} onChange={(e) => setMaxKm(Number(e.target.value))} className="w-full rounded-xl border px-3.5 py-2 text-sm" style={{ borderColor: "var(--pb-border)" }} />
                  </div>
                  <div>
                    <label className="mb-1 block text-xs font-bold">Free Delivery Above Order Value (INR)</label>
                    <input type="number" value={freeAbove} onChange={(e) => setFreeAbove(Number(e.target.value))} className="w-full rounded-xl border px-3.5 py-2 text-sm" style={{ borderColor: "var(--pb-border)" }} />
                  </div>
                </div>

                <div className="space-y-3">
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-bold uppercase tracking-wider" style={{ color: "var(--pb-on-surface-muted)" }}>
                      Distance Slabs
                    </span>
                    <button
                      type="button"
                      onClick={() => setSlabs([...slabs, { min_km: 0, max_km: 5, charge_inr: 30, estimated_time_label: "2–3 hrs" }])}
                      className="inline-flex items-center gap-1 text-xs font-bold"
                      style={{ color: "var(--pb-primary)" }}
                    >
                      <Plus className="h-3.5 w-3.5" /> Add Slab
                    </button>
                  </div>

                  {slabs.map((s, idx) => (
                    <div key={idx} className="grid grid-cols-2 gap-2 rounded-xl border p-3 sm:grid-cols-4" style={{ borderColor: "var(--pb-border)", backgroundColor: "var(--pb-surface)" }}>
                      <input type="number" step="0.5" value={s.min_km} onChange={(e) => { const n = [...slabs]; n[idx].min_km = e.target.value; setSlabs(n); }} placeholder="Min km" className="rounded-lg border bg-white px-2.5 py-1.5 text-xs" />
                      <input type="number" step="0.5" value={s.max_km} onChange={(e) => { const n = [...slabs]; n[idx].max_km = e.target.value; setSlabs(n); }} placeholder="Max km" className="rounded-lg border bg-white px-2.5 py-1.5 text-xs" />
                      <input type="number" value={s.charge_inr} onChange={(e) => { const n = [...slabs]; n[idx].charge_inr = e.target.value; setSlabs(n); }} placeholder="Charge INR" className="rounded-lg border bg-white px-2.5 py-1.5 text-xs" />
                      <input value={s.estimated_time_label} onChange={(e) => { const n = [...slabs]; n[idx].estimated_time_label = e.target.value; setSlabs(n); }} placeholder="ETA label" className="rounded-lg border bg-white px-2.5 py-1.5 text-xs" />
                    </div>
                  ))}
                </div>

                <button type="submit" className="pb-btn-primary rounded-xl px-6 py-2.5 text-sm font-bold">
                  Save Delivery Rules
                </button>
              </form>
            )}
          </>
        )}
      </main>
    </div>
  );
}
