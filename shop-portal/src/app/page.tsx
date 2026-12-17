"use client";

import React, { useEffect, useState } from "react";
import {
  LayoutDashboard,
  Package,
  Boxes,
  ShoppingCart,
  FilePlus2,
  Truck,
  Store,
  AlertTriangle,
  Plus,
  Search,
  History,
  Menu,
  X,
  Pencil,
  LogOut,
  CheckCircle2,
  Phone,
  MapPin,
  Clock,
  RefreshCw,
  ArrowRight,
  XCircle,
} from "lucide-react";
import { useApp } from "@/context/AppContext";
import { apiFetch, formatINR } from "@/lib/api";

type ShopTab = "overview" | "catalog" | "inventory" | "orders" | "custom" | "delivery";

interface ListingModalTarget {
  mode: "create" | "edit";
  listingId?: number;
  variantId: number;
  productName: string;
  variantLabel: string;
  sku: string;
  mrpInr: number;
  priceInr: string;
  stockQty: string;
  lowStockThreshold: string;
  isActive: boolean;
}

export default function ShopPortalPage() {
  const { user, login, logout, showToast } = useApp();
  const [tab, setTab] = useState<ShopTab>("overview");
  const [mobileNav, setMobileNav] = useState(false);

  // Login form state
  const [email, setEmail] = useState("shop@pawbazaar.in");
  const [password, setPassword] = useState("password123");
  const [loginError, setLoginError] = useState("");
  const [loggingIn, setLoggingIn] = useState(false);

  const [dashboard, setDashboard] = useState<any>(null);
  const [listings, setListings] = useState<any[]>([]);
  const [movements, setMovements] = useState<any[]>([]);
  const [masterVariants, setMasterVariants] = useState<any[]>([]);
  const [masterQ, setMasterQ] = useState("");
  const [orders, setOrders] = useState<any[]>([]);
  const [orderFilter, setOrderFilter] = useState<string>("all");
  const [orderSearch, setOrderSearch] = useState<string>("");
  const [updatingOrderId, setUpdatingOrderId] = useState<number | null>(null);
  const [customData, setCustomData] = useState<any>({ requests: [], pet_types: [], categories: [] });
  const [loading, setLoading] = useState(true);

  // Add / Update Listing Modal (Store-Only Pricing!)
  const [modalTarget, setModalTarget] = useState<ListingModalTarget | null>(null);
  const [savingListing, setSavingListing] = useState(false);
  const [modalError, setModalError] = useState("");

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

  const handleLoginSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoginError("");
    setLoggingIn(true);
    try {
      await login(email, password);
    } catch (err: any) {
      setLoginError(err.message || "Login failed");
    } finally {
      setLoggingIn(false);
    }
  };

  const searchMaster = async (q: string) => {
    setMasterQ(q);
    const res = await apiFetch(`/api/shop/master-catalog?q=${encodeURIComponent(q)}`);
    setMasterVariants(res.variants || []);
  };

  const openModalFromMaster = (v: any) => {
    setModalError("");
    const hasExisting = Boolean(v.existing_listing_id);
    setModalTarget({
      mode: hasExisting ? "edit" : "create",
      listingId: v.existing_listing_id || undefined,
      variantId: v.variant_id,
      productName: v.product_name,
      variantLabel: v.variant_label,
      sku: v.sku,
      mrpInr: Number(v.mrp_inr || 0),
      priceInr: hasExisting ? String(Number(v.shop_price_inr)) : "",
      stockQty: hasExisting ? String(v.stock_qty ?? 0) : "15",
      lowStockThreshold: String(v.low_stock_threshold ?? 5),
      isActive: hasExisting ? v.is_active !== false : true,
    });
  };

  const openModalFromListing = (l: any) => {
    setModalError("");
    setModalTarget({
      mode: "edit",
      listingId: l.id,
      variantId: l.variant_id,
      productName: l.product_name,
      variantLabel: l.variant_label,
      sku: l.sku,
      mrpInr: Number(l.mrp_inr || 0),
      priceInr: String(Number(l.price_inr)),
      stockQty: String(l.stock_qty),
      lowStockThreshold: String(l.low_stock_threshold ?? 5),
      isActive: l.is_active !== false,
    });
  };

  const saveListingModal = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!modalTarget) return;
    const priceNum = Number(modalTarget.priceInr);
    const stockNum = Number(modalTarget.stockQty);
    const threshNum = Number(modalTarget.lowStockThreshold);
    if (!priceNum || priceNum <= 0) {
      setModalError("Please enter a valid store selling price in INR.");
      return;
    }
    if (Number.isNaN(stockNum) || stockNum < 0) {
      setModalError("Stock quantity must be 0 or greater.");
      return;
    }
    setSavingListing(true);
    setModalError("");
    try {
      if (modalTarget.mode === "edit" && modalTarget.listingId) {
        await apiFetch(`/api/shop/listings/${modalTarget.listingId}`, {
          method: "PATCH",
          body: JSON.stringify({
            price_inr: priceNum,
            stock_qty: stockNum,
            low_stock_threshold: threshNum,
            is_active: modalTarget.isActive,
          }),
        });
        showToast(`Updated ${modalTarget.productName} to ${formatINR(priceNum)} (${stockNum} in stock)`);
      } else {
        await apiFetch("/api/shop/listings", {
          method: "POST",
          body: JSON.stringify({
            variant_id: modalTarget.variantId,
            price_inr: priceNum,
            stock_qty: stockNum,
            low_stock_threshold: threshNum,
            is_active: modalTarget.isActive,
          }),
        });
        showToast(`Listed ${modalTarget.productName} at ${formatINR(priceNum)} (${stockNum} in stock)`);
      }
      setModalTarget(null);
      await loadAll();
    } catch (err: any) {
      setModalError(err.message || "Failed to save listing");
    } finally {
      setSavingListing(false);
    }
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
    setUpdatingOrderId(orderId);
    try {
      await apiFetch(`/api/shop/orders/${orderId}/status`, {
        method: "PATCH",
        body: JSON.stringify({ status }),
      });
      if (orderFilter !== "all" && status !== "cancelled") {
        setOrderFilter(status);
      }
      showToast(`Order moved to ${status.replace(/_/g, " ")}`);
      await loadAll();
    } finally {
      setUpdatingOrderId(null);
    }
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
        <div className="pb-card w-full max-w-md p-8">
          <div className="text-center">
            <Store className="mx-auto h-12 w-12" style={{ color: "var(--pb-primary)" }} />
            <h1 className="mt-3 text-2xl font-extrabold">PawBazaar Shop Portal</h1>
            <p className="mt-1.5 text-xs" style={{ color: "var(--pb-on-surface-muted)" }}>
              Standalone Seller Web App &middot; Set your own store prices, manage stock, fulfill COD orders &amp; distance slabs.
            </p>
          </div>

          <form onSubmit={handleLoginSubmit} className="mt-6 space-y-3">
            {loginError && (
              <div className="rounded-xl bg-red-50 px-3.5 py-2 text-xs font-semibold text-red-700">{loginError}</div>
            )}
            <input
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="Shop Owner Email"
              className="w-full rounded-xl border px-3.5 py-2.5 text-sm outline-none"
              style={{ borderColor: "var(--pb-border)" }}
            />
            <input
              type="password"
              required
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="Password"
              className="w-full rounded-xl border px-3.5 py-2.5 text-sm outline-none"
              style={{ borderColor: "var(--pb-border)" }}
            />
            <button disabled={loggingIn} type="submit" className="pb-btn-primary w-full rounded-xl py-3 text-sm font-bold">
              {loggingIn ? "Signing in..." : "Sign In to Shop Portal"}
            </button>
          </form>

          <div className="mt-5 border-t pt-4" style={{ borderColor: "var(--pb-border)" }}>
            <div className="mb-2 text-center text-[11px] font-bold uppercase tracking-wider opacity-60">
              Instant Demo Shop Logins
            </div>
            <div className="grid grid-cols-1 gap-2">
              <button
                onClick={() => login("shop@pawbazaar.in", "password123")}
                className="rounded-xl border bg-white py-2 text-xs font-bold hover:bg-neutral-50"
                style={{ borderColor: "var(--pb-border)", color: "var(--pb-primary)" }}
              >
                Meenakshi Pet Mart (Anna Nagar)
              </button>
              <button
                onClick={() => login("koodal@pawbazaar.in", "password123")}
                className="rounded-xl border bg-white py-2 text-xs font-bold hover:bg-neutral-50"
                style={{ borderColor: "var(--pb-border)", color: "var(--pb-primary)" }}
              >
                Koodal Pet Emporium (KK Nagar)
              </button>
              <button
                onClick={() => login("vaigai@pawbazaar.in", "password123")}
                className="rounded-xl border bg-white py-2 text-xs font-bold hover:bg-neutral-50"
                style={{ borderColor: "var(--pb-border)", color: "var(--pb-primary)" }}
              >
                Vaigai Pets &amp; Aquatics (Bypass Road)
              </button>
            </div>
          </div>
        </div>
      </div>
    );
  }

  const navLinks: { key: ShopTab; label: string; icon: any; badge?: number }[] = [
    { key: "overview", label: "Overview", icon: LayoutDashboard },
    { key: "catalog", label: "Master Catalog & Pricing", icon: Package },
    { key: "inventory", label: "Inventory & Stock", icon: Boxes, badge: dashboard?.metrics?.low_stock_count },
    { key: "orders", label: "COD Orders", icon: ShoppingCart, badge: dashboard?.metrics?.pending_orders },
    { key: "custom", label: "Custom Requests", icon: FilePlus2, badge: dashboard?.metrics?.pending_custom_requests },
    { key: "delivery", label: "Delivery Charges (km)", icon: Truck },
  ];

  return (
    <div className="min-h-screen flex flex-col lg:flex-row">
      {/* Left Sidebar */}
      <aside className="w-full shrink-0 border-b bg-white lg:w-64 lg:border-b-0 lg:border-r" style={{ borderColor: "var(--pb-border)" }}>
        <div className="flex items-center justify-between border-b p-4 lg:p-5" style={{ borderColor: "var(--pb-border)" }}>
          <div className="min-w-0">
            <div className="flex items-center gap-2 font-extrabold" style={{ color: "var(--pb-primary)" }}>
              <Store className="h-5 w-5 shrink-0" />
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
            <div className="px-3.5 pb-1 text-[11px] font-semibold opacity-65">
              Signed in as {user?.full_name}
            </div>
            <button
              onClick={logout}
              className="flex w-full items-center gap-2 rounded-xl px-3.5 py-2 text-xs font-bold text-red-600 hover:bg-red-50"
            >
              <LogOut className="h-3.5 w-3.5" /> Sign Out
            </button>
          </div>
        </nav>
      </aside>

      {/* Main Content */}
      <main className="flex-1 p-5 sm:p-8">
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
              + Set Price From Master Catalog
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
                    <div className="mt-1 text-xs" style={{ color: "var(--pb-on-surface-muted)" }}>Store-priced items</div>
                  </div>
                  <div className="pb-card p-5">
                    <div className="text-xs font-semibold" style={{ color: "var(--pb-on-surface-muted)" }}>Low-Stock Alerts</div>
                    <div className="mt-2 text-2xl font-extrabold" style={{ color: "var(--pb-secondary)" }}>
                      {dashboard?.metrics?.low_stock_count}
                    </div>
                    <div className="mt-1 text-xs font-semibold" style={{ color: "var(--pb-secondary)" }}>Needs restock</div>
                  </div>
                </div>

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
                          <th className="px-5 py-3">Your Store Price</th>
                          <th className="px-5 py-3">Stock</th>
                          <th className="px-5 py-3">Actions</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y" style={{ borderColor: "var(--pb-border)" }}>
                        {listings.filter((l) => l.stock_qty <= l.low_stock_threshold).slice(0, 6).map((l) => (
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
                            <td className="px-5 py-3.5 flex gap-2">
                              <button onClick={() => adjustStock(l.id, 10)} className="pb-btn-primary rounded-lg px-3 py-1.5 text-xs font-bold">
                                +10 Units
                              </button>
                              <button onClick={() => openModalFromListing(l)} className="rounded-lg border px-3 py-1.5 text-xs font-bold hover:bg-neutral-50" style={{ borderColor: "var(--pb-border)" }}>
                                Edit Price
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

            {/* MASTER CATALOG SEARCH & STORE-ONLY PRICING */}
            {tab === "catalog" && (
              <div className="pb-card overflow-hidden">
                <div className="flex flex-wrap items-center justify-between gap-3 border-b p-5" style={{ borderColor: "var(--pb-border)" }}>
                  <div>
                    <h2 className="font-bold">Centrally Managed Master Catalog ({masterVariants.length} variants)</h2>
                    <p className="text-xs" style={{ color: "var(--pb-on-surface-muted)" }}>
                      Selling prices are set exclusively by your store. Click <strong>Add to Shop</strong> or <strong>Update Listing</strong> to set your price &amp; stock.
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
                        <th className="px-5 py-3">Ref. MRP</th>
                        <th className="px-5 py-3">Your Store Price &amp; Stock</th>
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
                                  {v.brand_name} &middot; {v.pet_type_name} &middot; {v.variant_label}
                                </div>
                              </div>
                            </div>
                          </td>
                          <td className="px-5 py-3.5 text-xs font-mono">{v.sku}</td>
                          <td className="px-5 py-3.5 text-xs opacity-70">{v.mrp_inr ? formatINR(v.mrp_inr) : "—"}</td>
                          <td className="px-5 py-3.5">
                            {v.existing_listing_id ? (
                              <span
                                className="rounded-full px-2.5 py-0.5 text-xs font-bold"
                                style={
                                  v.is_active === false
                                    ? { backgroundColor: "#F3F4F6", color: "#4B5563" }
                                    : { backgroundColor: "var(--pb-success-soft)", color: "var(--pb-success)" }
                                }
                              >
                                {v.is_active === false ? "Paused · " : ""}
                                {formatINR(v.shop_price_inr)} ({v.stock_qty} qty)
                              </span>
                            ) : (
                              <span className="text-xs opacity-60">Not listed yet</span>
                            )}
                          </td>
                          <td className="px-5 py-3.5">
                            <button
                              onClick={() => openModalFromMaster(v)}
                              className={
                                v.existing_listing_id
                                  ? "inline-flex items-center gap-1.5 rounded-lg border bg-white px-3 py-1.5 text-xs font-bold hover:bg-neutral-50"
                                  : "pb-btn-primary rounded-lg px-3 py-1.5 text-xs font-bold"
                              }
                              style={v.existing_listing_id ? { borderColor: "var(--pb-primary)", color: "var(--pb-primary)" } : undefined}
                            >
                              {v.existing_listing_id ? (
                                <>
                                  <Pencil className="h-3.5 w-3.5" /> Update Listing
                                </>
                              ) : (
                                "+ Add to Shop"
                              )}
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
                    Your Store Listings ({listings.length})
                  </div>
                  <div className="overflow-x-auto">
                    <table className="w-full text-left text-sm">
                      <thead className="text-xs uppercase" style={{ backgroundColor: "var(--pb-surface)", color: "var(--pb-on-surface-muted)" }}>
                        <tr>
                          <th className="px-5 py-3">Product &amp; Variant</th>
                          <th className="px-5 py-3">Your Store Price</th>
                          <th className="px-5 py-3">Stock</th>
                          <th className="px-5 py-3">Quick Stock / Edit</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y" style={{ borderColor: "var(--pb-border)" }}>
                        {listings.map((l) => (
                          <tr key={l.id}>
                            <td className="px-5 py-3.5">
                              <div className="font-bold">
                                {l.product_name}
                                {l.is_active === false && (
                                  <span className="ml-2 rounded bg-neutral-200 px-1.5 py-0.5 text-[10px] font-bold uppercase text-neutral-600">
                                    Paused
                                  </span>
                                )}
                              </div>
                              <div className="text-xs" style={{ color: "var(--pb-on-surface-muted)" }}>
                                {l.variant_label} &middot; {l.sku}
                              </div>
                            </td>
                            <td className="px-5 py-3.5 font-extrabold" style={{ color: "var(--pb-primary)" }}>
                              {formatINR(l.price_inr)}
                            </td>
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
                              <div className="flex flex-wrap items-center gap-1.5">
                                <button
                                  onClick={() => adjustStock(l.id, -1)}
                                  className="rounded-lg border px-2.5 py-1 text-xs font-bold hover:bg-neutral-50"
                                  style={{ borderColor: "var(--pb-border)" }}
                                  title="Decrease stock by 1"
                                >
                                  -1
                                </button>
                                <button
                                  onClick={() => adjustStock(l.id, 1)}
                                  className="pb-btn-primary rounded-lg px-2.5 py-1 text-xs font-bold"
                                  title="Increase stock by 1"
                                >
                                  +1
                                </button>
                                <button
                                  onClick={() => adjustStock(l.id, 5)}
                                  className="rounded-lg border px-2.5 py-1 text-xs font-bold hover:bg-neutral-50"
                                  style={{ borderColor: "var(--pb-border)" }}
                                  title="Quick restock +5"
                                >
                                  +5
                                </button>
                                <button
                                  onClick={() => openModalFromListing(l)}
                                  className="inline-flex items-center gap-1 rounded-lg border bg-white px-2.5 py-1 text-xs font-bold hover:bg-neutral-50"
                                  style={{ borderColor: "var(--pb-primary)", color: "var(--pb-primary)" }}
                                >
                                  <Pencil className="h-3 w-3" /> Update Listing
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

            {/* COD ORDERS MANAGEMENT — FILTERABLE RECEIVING & GUIDED FULFILLMENT DESK */}
            {tab === "orders" && (() => {
              const STATUS_STEPS = [
                { key: "placed", label: "Placed" },
                { key: "confirmed", label: "Confirmed" },
                { key: "packed", label: "Packed" },
                { key: "out_for_delivery", label: "Out for Delivery" },
                { key: "delivered", label: "Delivered" },
              ];
              const NEXT_ACTION: Record<string, { next: string; label: string }> = {
                placed: { next: "confirmed", label: "Accept & Confirm Order" },
                confirmed: { next: "packed", label: "Mark as Packed" },
                packed: { next: "out_for_delivery", label: "Dispatch (Out for Delivery)" },
                out_for_delivery: { next: "delivered", label: "Mark Delivered & COD Collected" },
              };
              const counts: Record<string, number> = { all: orders.length };
              for (const o of orders) {
                counts[o.status] = (counts[o.status] || 0) + 1;
              }
              const filterTabs = [
                { key: "all", label: "All Orders" },
                { key: "placed", label: "New / Placed" },
                { key: "confirmed", label: "Confirmed" },
                { key: "packed", label: "Packed" },
                { key: "out_for_delivery", label: "Out for Delivery" },
                { key: "delivered", label: "Delivered" },
                { key: "cancelled", label: "Cancelled" },
              ];
              const filteredOrders = orders.filter((o) => {
                if (orderFilter !== "all" && o.status !== orderFilter) return false;
                if (orderSearch.trim()) {
                  const needle = orderSearch.toLowerCase();
                  const hit =
                    String(o.order_number || "").toLowerCase().includes(needle) ||
                    String(o.customer_name || "").toLowerCase().includes(needle) ||
                    String(o.customer_phone || "").toLowerCase().includes(needle) ||
                    String(o.delivery_locality || "").toLowerCase().includes(needle);
                  if (!hit) return false;
                }
                return true;
              });

              return (
                <div className="space-y-5">
                  {/* New Orders Alert Banner */}
                  {(counts["placed"] || 0) > 0 && (
                    <div
                      className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border p-4"
                      style={{ backgroundColor: "var(--pb-warning-soft)", borderColor: "#FCD34D" }}
                    >
                      <div className="flex items-center gap-2.5 text-sm font-bold" style={{ color: "var(--pb-warning)" }}>
                        <Clock className="h-5 w-5 shrink-0" />
                        <span>
                          {counts["placed"]} new COD {counts["placed"] === 1 ? "order" : "orders"} waiting for confirmation!
                        </span>
                      </div>
                      <button
                        onClick={() => setOrderFilter("placed")}
                        className="rounded-xl bg-amber-600 px-3.5 py-1.5 text-xs font-bold text-white hover:bg-amber-700"
                      >
                        View New Orders
                      </button>
                    </div>
                  )}

                  {/* Filter Bar + Search + Refresh */}
                  <div className="pb-card p-4 space-y-3">
                    <div className="flex flex-wrap items-center justify-between gap-3">
                      <div className="flex flex-wrap gap-1.5">
                        {filterTabs.map((ft) => {
                          const active = orderFilter === ft.key;
                          const c = counts[ft.key] || 0;
                          return (
                            <button
                              key={ft.key}
                              onClick={() => setOrderFilter(ft.key)}
                              className="inline-flex items-center gap-1.5 rounded-full border px-3 py-1.5 text-xs font-bold transition"
                              style={
                                active
                                  ? { backgroundColor: "var(--pb-primary)", color: "#fff", borderColor: "var(--pb-primary)" }
                                  : { backgroundColor: "#fff", borderColor: "var(--pb-border)", color: "var(--pb-on-surface)" }
                              }
                            >
                              <span>{ft.label}</span>
                              <span
                                className="rounded-full px-1.5 py-0.5 text-[10px]"
                                style={
                                  active
                                    ? { backgroundColor: "rgba(255,255,255,0.2)", color: "#fff" }
                                    : ft.key === "placed" && c > 0
                                    ? { backgroundColor: "var(--pb-secondary)", color: "#fff" }
                                    : { backgroundColor: "var(--pb-surface)", color: "var(--pb-on-surface-muted)" }
                                }
                              >
                                {c}
                              </span>
                            </button>
                          );
                        })}
                      </div>

                      <div className="flex items-center gap-2">
                        <div className="flex items-center rounded-xl border bg-white px-3 py-1.5" style={{ borderColor: "var(--pb-border)" }}>
                          <Search className="mr-2 h-3.5 w-3.5 opacity-50" />
                          <input
                            value={orderSearch}
                            onChange={(e) => setOrderSearch(e.target.value)}
                            placeholder="Order #, customer, phone..."
                            className="w-44 text-xs outline-none"
                          />
                        </div>
                        <button
                          onClick={loadAll}
                          className="inline-flex items-center gap-1 rounded-xl border bg-white px-3 py-1.5 text-xs font-bold hover:bg-neutral-50"
                          style={{ borderColor: "var(--pb-border)" }}
                        >
                          <RefreshCw className="h-3.5 w-3.5" /> Refresh
                        </button>
                      </div>
                    </div>
                  </div>

                  {/* Orders List */}
                  {filteredOrders.length === 0 ? (
                    <div className="pb-card p-10 text-center text-sm" style={{ color: "var(--pb-on-surface-muted)" }}>
                      No orders in this status filter right now.
                    </div>
                  ) : (
                    filteredOrders.map((o) => {
                      const stepIdx = STATUS_STEPS.findIndex((s) => s.key === o.status);
                      const nextAction = NEXT_ACTION[o.status];
                      const isBusy = updatingOrderId === o.id;
                      const isCancelled = o.status === "cancelled";

                      return (
                        <div
                          key={o.id}
                          className="pb-card overflow-hidden border-l-4"
                          style={{
                            borderLeftColor:
                              o.status === "placed"
                                ? "var(--pb-secondary)"
                                : o.status === "delivered"
                                ? "#16A34A"
                                : isCancelled
                                ? "#DC2626"
                                : "var(--pb-primary)",
                          }}
                        >
                          {/* Top Row: Order # + COD Amount + Guided Next-Step Action */}
                          <div className="flex flex-wrap items-start justify-between gap-4 border-b p-5" style={{ borderColor: "var(--pb-border)" }}>
                            <div>
                              <div className="flex flex-wrap items-center gap-2">
                                <span className="text-base font-extrabold">{o.order_number}</span>
                                <span
                                  className="rounded-full px-2.5 py-0.5 text-xs font-bold capitalize"
                                  style={
                                    o.status === "placed"
                                      ? { backgroundColor: "var(--pb-warning-soft)", color: "var(--pb-warning)" }
                                      : o.status === "delivered"
                                      ? { backgroundColor: "var(--pb-success-soft)", color: "var(--pb-success)" }
                                      : isCancelled
                                      ? { backgroundColor: "var(--pb-error-soft)", color: "var(--pb-error)" }
                                      : { backgroundColor: "var(--pb-primary-soft)", color: "var(--pb-primary-soft-text)" }
                                  }
                                >
                                  {o.status.replace(/_/g, " ")}
                                </span>
                                <span className="text-xs opacity-60">
                                  {new Date(o.created_at).toLocaleString()}
                                </span>
                              </div>

                              <div className="mt-2 flex flex-wrap items-center gap-x-4 gap-y-1 text-xs" style={{ color: "var(--pb-on-surface-muted)" }}>
                                <span className="font-bold text-neutral-900">{o.customer_name}</span>
                                <span className="inline-flex items-center gap-1">
                                  <Phone className="h-3 w-3" /> {o.customer_phone}
                                </span>
                                <span className="inline-flex items-center gap-1">
                                  <MapPin className="h-3 w-3" /> {o.delivery_address} ({o.delivery_locality} &middot; {o.distance_km} km)
                                </span>
                              </div>
                            </div>

                            <div className="flex flex-col items-end gap-2">
                              <div className="rounded-xl px-3.5 py-1.5 text-right" style={{ backgroundColor: "var(--pb-surface)" }}>
                                <div className="text-[10px] font-bold uppercase tracking-wider opacity-65">
                                  {o.status === "delivered" ? "COD Collected" : "COD Cash to Collect"}
                                </div>
                                <div className="text-lg font-extrabold" style={{ color: "var(--pb-primary)" }}>
                                  {formatINR(o.total_inr)}
                                </div>
                              </div>

                              {/* Guided 1-Click Next-Step CTA */}
                              <div className="flex flex-wrap items-center gap-2">
                                {nextAction && (
                                  <button
                                    disabled={isBusy}
                                    onClick={() => updateOrderStatus(o.id, nextAction.next)}
                                    className="pb-btn-primary inline-flex items-center gap-1.5 rounded-xl px-4 py-2 text-xs font-bold shadow-sm"
                                  >
                                    {isBusy ? "Updating..." : nextAction.label}
                                    <ArrowRight className="h-3.5 w-3.5" />
                                  </button>
                                )}
                                {o.status !== "delivered" && !isCancelled && (
                                  <button
                                    disabled={isBusy}
                                    onClick={() => updateOrderStatus(o.id, "cancelled")}
                                    className="inline-flex items-center gap-1 rounded-xl border bg-white px-3 py-2 text-xs font-bold text-red-600 hover:bg-red-50"
                                    style={{ borderColor: "var(--pb-border)" }}
                                  >
                                    <XCircle className="h-3.5 w-3.5" /> Cancel
                                  </button>
                                )}
                              </div>
                            </div>
                          </div>

                          {/* Visual 5-Step Fulfillment Stepper */}
                          {!isCancelled && (
                            <div className="grid grid-cols-5 gap-1 border-b px-5 py-3" style={{ borderColor: "var(--pb-border)", backgroundColor: "var(--pb-surface)" }}>
                              {STATUS_STEPS.map((st, idx) => {
                                const done = idx <= stepIdx;
                                const current = idx === stepIdx;
                                return (
                                  <div key={st.key} className="flex flex-col items-center text-center">
                                    <div
                                      className="flex h-6 w-6 items-center justify-center rounded-full text-[11px] font-extrabold"
                                      style={
                                        done
                                          ? { backgroundColor: "var(--pb-primary)", color: "#fff" }
                                          : { backgroundColor: "#E5E7EB", color: "#6B7280" }
                                      }
                                    >
                                      {done ? "✓" : idx + 1}
                                    </div>
                                    <span
                                      className={`mt-1 text-[10px] sm:text-xs ${current ? "font-extrabold" : "font-medium opacity-70"}`}
                                      style={current ? { color: "var(--pb-primary)" } : undefined}
                                    >
                                      {st.label}
                                    </span>
                                  </div>
                                );
                              })}
                            </div>
                          )}

                          {/* Order Items Breakdown */}
                          <div className="p-5">
                            <div className="space-y-2 text-xs">
                              {(o.items || []).map((it: any) => (
                                <div key={it.id} className="flex items-center justify-between">
                                  <span>
                                    <strong>{it.product_name}</strong> ({it.variant_label}) &times; {it.quantity}
                                  </span>
                                  <span className="font-bold">{formatINR(it.line_total_inr)}</span>
                                </div>
                              ))}
                              <div className="flex items-center justify-between border-t pt-2 opacity-75" style={{ borderColor: "var(--pb-border)" }}>
                                <span>Delivery Charge ({o.distance_km} km)</span>
                                <span className="font-semibold">
                                  {Number(o.delivery_charge_inr) === 0 ? "FREE" : formatINR(o.delivery_charge_inr)}
                                </span>
                              </div>
                            </div>
                          </div>
                        </div>
                      );
                    })
                  )}
                </div>
              );
            })()}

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
                    <input required type="number" placeholder="Your Price ₹" value={cpPrice} onChange={(e) => setCpPrice(e.target.value)} className="rounded-xl border px-3 py-2 text-sm" style={{ borderColor: "var(--pb-border)" }} />
                    <input required type="number" placeholder="Ref MRP ₹" value={cpMrp} onChange={(e) => setCpMrp(e.target.value)} className="rounded-xl border px-3 py-2 text-sm" style={{ borderColor: "var(--pb-border)" }} />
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

      {/* ADD / UPDATE LISTING MODAL — STORE-ONLY PRICING */}
      {modalTarget && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4 backdrop-blur-xs">
          <div className="pb-card w-full max-w-md p-6 shadow-2xl">
            <div className="flex items-start justify-between gap-3 border-b pb-3" style={{ borderColor: "var(--pb-border)" }}>
              <div>
                <span className="text-[11px] font-bold uppercase tracking-wider" style={{ color: "var(--pb-secondary)" }}>
                  {modalTarget.mode === "edit" ? "Update Store Listing" : "Add Product to Your Store"}
                </span>
                <h2 className="mt-0.5 text-lg font-extrabold leading-snug">{modalTarget.productName}</h2>
                <p className="text-xs" style={{ color: "var(--pb-on-surface-muted)" }}>
                  {modalTarget.variantLabel} &middot; SKU {modalTarget.sku}
                  {modalTarget.mrpInr > 0 && ` · Ref. MRP ${formatINR(modalTarget.mrpInr)}`}
                </p>
              </div>
              <button onClick={() => setModalTarget(null)} className="rounded-lg p-1 hover:bg-neutral-100">
                <X className="h-5 w-5" />
              </button>
            </div>

            <form onSubmit={saveListingModal} className="mt-4 space-y-4">
              {modalError && (
                <div className="rounded-xl bg-red-50 px-3.5 py-2 text-xs font-semibold text-red-700">{modalError}</div>
              )}

              <div>
                <label className="mb-1 block text-xs font-bold">Your Store Selling Price (INR) *</label>
                <input
                  type="number"
                  required
                  min="1"
                  step="1"
                  value={modalTarget.priceInr}
                  onChange={(e) => setModalTarget({ ...modalTarget, priceInr: e.target.value })}
                  placeholder="Enter your selling price in ₹"
                  className="w-full rounded-xl border bg-white px-3.5 py-2.5 text-sm font-bold outline-none"
                  style={{ borderColor: "var(--pb-primary)" }}
                />
                <p className="mt-1 text-[11px]" style={{ color: "var(--pb-on-surface-muted)" }}>
                  Only your store controls this selling price for customers.
                </p>
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="mb-1 block text-xs font-bold">Stock Quantity *</label>
                  <input
                    type="number"
                    required
                    min="0"
                    value={modalTarget.stockQty}
                    onChange={(e) => setModalTarget({ ...modalTarget, stockQty: e.target.value })}
                    className="w-full rounded-xl border bg-white px-3.5 py-2 text-sm outline-none"
                    style={{ borderColor: "var(--pb-border)" }}
                  />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-bold">Low-Stock Alert At</label>
                  <input
                    type="number"
                    required
                    min="0"
                    value={modalTarget.lowStockThreshold}
                    onChange={(e) => setModalTarget({ ...modalTarget, lowStockThreshold: e.target.value })}
                    className="w-full rounded-xl border bg-white px-3.5 py-2 text-sm outline-none"
                    style={{ borderColor: "var(--pb-border)" }}
                  />
                </div>
              </div>

              <label className="flex cursor-pointer items-center justify-between rounded-xl border px-3.5 py-2.5 text-xs font-bold" style={{ borderColor: "var(--pb-border)", backgroundColor: "var(--pb-surface)" }}>
                <span>Visible to Storefront Customers (Active)</span>
                <input
                  type="checkbox"
                  checked={modalTarget.isActive}
                  onChange={(e) => setModalTarget({ ...modalTarget, isActive: e.target.checked })}
                  className="h-4 w-4 accent-[#1B4D3E]"
                />
              </label>

              <div className="flex gap-2.5 pt-2">
                <button
                  type="button"
                  onClick={() => setModalTarget(null)}
                  className="flex-1 rounded-xl border bg-white py-2.5 text-xs font-bold"
                  style={{ borderColor: "var(--pb-border)" }}
                >
                  Cancel
                </button>
                <button
                  disabled={savingListing}
                  type="submit"
                  className="pb-btn-primary flex-1 inline-flex items-center justify-center gap-1.5 rounded-xl py-2.5 text-xs font-bold"
                >
                  <CheckCircle2 className="h-4 w-4" />
                  {savingListing ? "Saving..." : modalTarget.mode === "edit" ? "Save Changes" : "Publish Listing"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
