"use client";

import { ActionButton, ActionForm } from "@/components/ActionControls";

import React, { useEffect, useRef, useState } from "react";
import Link from "next/link";
import {
  LayoutDashboard,
  ShieldCheck,
  Package,
  Store,
  CheckCircle2,
  AlertTriangle,
  Tags,
  ShoppingCart,
  Menu,
  X,
  Link2,
  PlusCircle,
  XCircle,
  LogOut,
  Film,
  Search,
  ClipboardCheck,
  BarChart3,
} from "lucide-react";
import { useApp } from "@/context/AppContext";
import { apiFetch, formatINR } from "@/lib/api";
import { subscribeEvents } from "@/lib/events";
import { AdminPetDiscoveryTab } from "@/components/AdminPetDiscoveryTab";
import { AdminAnalyticsTab } from "@/components/AdminAnalyticsTab";

type AdminTab = "dashboard" | "approvals" | "pet_discovery" | "products" | "taxonomy" | "shops" | "orders" | "analytics";

const PAGE_SIZES = { products: 15, orders: 20 } as const;

function Pager({
  page,
  pageSize,
  total,
  onPage,
}: {
  page: number;
  pageSize: number;
  total: number;
  onPage: (p: number) => void;
}) {
  const pages = Math.max(1, Math.ceil(total / pageSize));
  if (total <= pageSize) return null;
  const start = (page - 1) * pageSize + 1;
  const end = Math.min(total, page * pageSize);
  return (
    <div
      className="flex items-center justify-between border-t px-5 py-3 text-xs"
      style={{ borderColor: "var(--pb-border)" }}
    >
      <span style={{ color: "var(--pb-on-surface-muted)" }}>
        Showing {start}&ndash;{end} of {total}
      </span>
      <div className="flex items-center gap-1.5">
        <ActionButton
          disabled={page <= 1}
          onClick={() => onPage(page - 1)}
          className="rounded-lg border px-2.5 py-1 font-bold hover:bg-neutral-50 disabled:opacity-40"
          style={{ borderColor: "var(--pb-border)" }}
        >
          Prev
        </ActionButton>
        <span className="px-1 font-semibold">
          Page {page} of {pages}
        </span>
        <ActionButton
          disabled={page >= pages}
          onClick={() => onPage(page + 1)}
          className="rounded-lg border px-2.5 py-1 font-bold hover:bg-neutral-50 disabled:opacity-40"
          style={{ borderColor: "var(--pb-border)" }}
        >
          Next
        </ActionButton>
      </div>
    </div>
  );
}

function timeAgo(iso: string): string {
  const mins = Math.floor((Date.now() - new Date(iso).getTime()) / 60000);
  if (mins < 1) return "just now";
  if (mins < 60) return `${mins}m ago`;
  const hours = Math.floor(mins / 60);
  if (hours < 24) return `${hours}h ago`;
  return `${Math.floor(hours / 24)}d ago`;
}

export default function AdminPortalPage() {
  const { user, login, logout, showToast } = useApp();
  const [tab, setTab] = useState<AdminTab>("approvals");
  const [mobileNav, setMobileNav] = useState(false);

  // Login form state
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [loginError, setLoginError] = useState("");
  const [loggingIn, setLoggingIn] = useState(false);

  const [dashboard, setDashboard] = useState<any>(null);
  const [cprData, setCprData] = useState<any>({ requests: [], all_variants: [] });
  const [sfData, setSfData] = useState<any>({ requests: [] });
  const [sfRejectNotes, setSfRejectNotes] = useState<Record<number, string>>({});
  const [products, setProducts] = useState<any[]>([]);
  const [taxonomy, setTaxonomy] = useState<any>(null);
  const [shops, setShops] = useState<any[]>([]);
  const [orders, setOrders] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);

  const [prodPage, setProdPage] = useState(1);
  const [prodTotal, setProdTotal] = useState(0);
  const [prodQ, setProdQ] = useState("");
  const [prodSubId, setProdSubId] = useState<number | null>(null);
  const [prodNeedsReview, setProdNeedsReview] = useState(false);
  const [prodSort, setProdSort] = useState<string>("newest");
  const [filterOpts, setFilterOpts] = useState<any>(null);
  const [recentUpdated, setRecentUpdated] = useState<any[]>([]);
  const [prodPetId, setProdPetId] = useState<number | null>(null);
  const [prodCatId, setProdCatId] = useState<number | null>(null);
  const [prodBrandId, setProdBrandId] = useState<number | null>(null);
  const [prodStatus, setProdStatus] = useState<string>("all");
  const [ordPage, setOrdPage] = useState(1);
  const [ordTotal, setOrdTotal] = useState(0);
  const [tabLoading, setTabLoading] = useState(false);
  const coreLoaded = useRef(false);
  const searchTimer = useRef<ReturnType<typeof setTimeout> | null>(null);

  const [linkChoice, setLinkChoice] = useState<Record<number, number>>({});

  // Create Master Product form (Store-Only Pricing: Ref MRP is optional)
  const [newName, setNewName] = useState("");
  const [newBrandId, setNewBrandId] = useState(1);
  const [newPetId, setNewPetId] = useState(1);
  const [newCatId, setNewCatId] = useState(1);
  const [newDesc, setNewDesc] = useState("");
  const [newSku, setNewSku] = useState("");
  const [newVarLabel, setNewVarLabel] = useState("1 kg Pack");
  const [newMrp, setNewMrp] = useState("0");

  const isAdmin = user && user.role === "admin";

  // Core always loaded once (sidebar badges); tab data fetched on demand.
  const loadCore = async () => {
    setDashboard(await apiFetch("/api/admin/dashboard"));
  };

  const prodFilterQuery = (
    q = prodQ,
    petId = prodPetId,
    catId = prodCatId,
    subId = prodSubId,
    brandId = prodBrandId,
    status = prodStatus,
    needs = prodNeedsReview
  ) =>
    `q=${encodeURIComponent(q)}${petId ? `&pet_type_id=${petId}` : ""}${catId ? `&category_id=${catId}` : ""}${subId ? `&subcategory_id=${subId}` : ""}${brandId ? `&brand_id=${brandId}` : ""}${status !== "all" ? `&status=${status}` : ""}${needs ? "&needs_review=true" : ""}`;

  const fetchProducts = async (
    page = prodPage,
    q = prodQ,
    petId = prodPetId,
    catId = prodCatId,
    subId = prodSubId,
    brandId = prodBrandId,
    status = prodStatus,
    sort = prodSort,
    needs = prodNeedsReview
  ) => {
    const query = prodFilterQuery(q, petId, catId, subId, brandId, status, needs);
    const [res, opts] = await Promise.all([
      apiFetch(`/api/admin/products?${query}&sort=${sort}&page=${page}&page_size=${PAGE_SIZES.products}`),
      apiFetch(`/api/admin/products/filter-options?${query}`),
    ]);
    setProducts(res.products || []);
    setProdTotal(res.total || 0);
    setFilterOpts(opts);
  };

  const fetchRecent = async () => {
    try {
      const res = await apiFetch("/api/admin/products/recently-updated?limit=10");
      setRecentUpdated(res.products || []);
    } catch (e) {
      console.error(e);
      setRecentUpdated([]);
    }
  };

  const fetchOrders = async (page = ordPage) => {
    const res = await apiFetch(`/api/admin/orders?page=${page}&page_size=${PAGE_SIZES.orders}`);
    setOrders(res.orders || []);
    setOrdTotal(res.total || 0);
  };

  const fetchTaxonomy = async () => {
    if (!taxonomy) setTaxonomy(await apiFetch("/api/admin/taxonomy"));
  };

  // `silent` skips the loading spinner (background SSE refresh).
  const loadTabData = async (t: AdminTab, silent = false) => {
    if (!silent) setTabLoading(true);
    try {
      switch (t) {
        case "approvals":
          setCprData(await apiFetch("/api/admin/custom-requests"));
          setSfData(await apiFetch("/api/admin/storefront-requests"));
          break;
        case "products":
          await Promise.all([fetchProducts(), fetchTaxonomy(), fetchRecent()]);
          break;
        case "taxonomy":
          await fetchTaxonomy();
          break;
        case "shops":
          setShops((await apiFetch("/api/admin/shops")).shops || []);
          break;
        case "orders":
          await fetchOrders();
          break;
        default:
          break;
      }
    } catch (e) {
      console.error(e);
    } finally {
      if (!silent) setTabLoading(false);
    }
  };

  const refreshAll = async () => {
    await Promise.all([loadCore(), loadTabData(tab)]);
  };

  const goProdPage = (p: number) => {
    setProdPage(p);
    fetchProducts(p);
  };

  const searchProducts = (q: string) => {
    setProdQ(q);
    if (searchTimer.current) clearTimeout(searchTimer.current);
    searchTimer.current = setTimeout(() => {
      setProdPage(1);
      fetchProducts(1, q, prodPetId, prodCatId, prodSubId, prodBrandId, prodStatus, prodSort, prodNeedsReview);
    }, 300);
  };

  const changeProdFilter = (
    key: "pet" | "cat" | "sub" | "brand" | "status" | "sort" | "needs",
    value: number | string | boolean | null
  ) => {
    const petId = key === "pet" ? (value as number | null) : prodPetId;
    let catId = key === "cat" ? (value as number | null) : prodCatId;
    let subId = key === "sub" ? (value as number | null) : prodSubId;
    const brandId = key === "brand" ? (value as number | null) : prodBrandId;
    const status = key === "status" ? (value as string) : prodStatus;
    const sort = key === "sort" ? (value as string) : prodSort;
    const needs = key === "needs" ? Boolean(value) : prodNeedsReview;
    if (key === "pet") {
      setProdPetId(petId);
      // Categories are pet-scoped: drop a category that no longer applies.
      if (catId && !(taxonomy?.categories || []).some((c: any) => c.id === catId && (!petId || c.pet_type_id === petId))) {
        catId = null;
        setProdCatId(null);
        subId = null;
        setProdSubId(null);
      }
    }
    if (key === "cat") {
      setProdCatId(catId);
      if (subId && !(taxonomy?.subcategories || []).some((s: any) => s.id === subId && (!catId || s.category_id === catId))) {
        subId = null;
        setProdSubId(null);
      }
    }
    if (key === "sub") setProdSubId(subId);
    if (key === "brand") setProdBrandId(brandId);
    if (key === "status") setProdStatus(status);
    if (key === "sort") setProdSort(sort);
    if (key === "needs") setProdNeedsReview(needs);
    setProdPage(1);
    fetchProducts(1, prodQ, petId, catId, subId, brandId, status, sort, needs);
  };

  const clearProdFilters = () => {
    setProdQ("");
    setProdPetId(null);
    setProdCatId(null);
    setProdSubId(null);
    setProdBrandId(null);
    setProdStatus("all");
    setProdSort("newest");
    setProdNeedsReview(false);
    setProdPage(1);
    fetchProducts(1, "", null, null, null, null, "all", "newest", false);
  };

  const goOrdPage = (p: number) => {
    setOrdPage(p);
    fetchOrders(p);
  };

  // Honor ?tab= deep links (e.g. back navigation from the product editor).
  useEffect(() => {
    const t = new URLSearchParams(window.location.search).get("tab");
    if (t && ["dashboard", "approvals", "pet_discovery", "products", "taxonomy", "shops", "orders", "analytics"].includes(t)) {
      setTab(t as AdminTab);
    }
  }, []);

  useEffect(() => {
    if (!isAdmin) {
      setLoading(false);
      return;
    }
    (async () => {
      setLoading(true);
      try {
        await Promise.all([loadCore(), loadTabData(tab)]);
      } catch (e) {
        console.error(e);
      } finally {
        coreLoaded.current = true;
        setLoading(false);
      }
    })();
  }, [user]);

  useEffect(() => {
    if (isAdmin && coreLoaded.current) loadTabData(tab);
  }, [tab]);

  // Live badge/metric + list updates: the backend SSE stream emits `metrics`
  // on platform changes (new custom/breed request, new shop, new order, ...);
  // re-fetch the lightweight metrics endpoint and silently refresh the
  // visible tab.
  const [petRefreshTick, setPetRefreshTick] = useState(0);
  const [analyticsRefreshTick, setAnalyticsRefreshTick] = useState(0);
  const lastAnalyticsRefresh = useRef(0);
  const tabRef = useRef<AdminTab>("dashboard");
  const loadTabDataRef = useRef(loadTabData);
  useEffect(() => {
    tabRef.current = tab;
    loadTabDataRef.current = loadTabData;
  });
  useEffect(() => {
    if (!isAdmin) return;
    return subscribeEvents("/api/admin/events", (event) => {
      // `analytics` events fire on every tracked page view — don't touch the
      // metrics endpoint for them; just bump the analytics tab (debounced so
      // a burst of visits can't hammer the aggregation queries).
      if (event === "analytics") {
        if (tabRef.current === "analytics" && Date.now() - lastAnalyticsRefresh.current > 5000) {
          lastAnalyticsRefresh.current = Date.now();
          setAnalyticsRefreshTick((t) => t + 1);
        }
        return;
      }
      apiFetch("/api/admin/metrics")
        .then((m) => setDashboard((prev: any) => (prev ? { ...prev, metrics: m } : prev)))
        .catch(() => {});
      if (tabRef.current === "pet_discovery") setPetRefreshTick((t) => t + 1);
      else void loadTabDataRef.current(tabRef.current, true);
    });
  }, [isAdmin]);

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

  const handleApproveLink = async (reqId: number, defaultVariantId?: number) => {
    const vid = linkChoice[reqId] || defaultVariantId;
    if (!vid) {
      showToast("Select a master variant to link");
      return;
    }
    await apiFetch(`/api/admin/custom-requests/${reqId}/approve-link`, {
      method: "POST",
      body: JSON.stringify({
        variant_id: vid,
        admin_notes: "Linked to existing master variant to prevent duplicate catalog entry",
      }),
    });
    showToast("Outcome 1 complete: Linked to Master Variant & published shop offer!");
    await refreshAll();
  };

  const handleApproveCreate = async (reqId: number) => {
    await apiFetch(`/api/admin/custom-requests/${reqId}/approve-create`, {
      method: "POST",
      body: JSON.stringify({
        admin_notes: "Approved & promoted to new centrally managed master product",
      }),
    });
    showToast("Outcome 2 complete: New Master Product & Variant created & published!");
    await refreshAll();
  };

  const handleReject = async (reqId: number) => {
    await apiFetch(`/api/admin/custom-requests/${reqId}/reject`, {
      method: "POST",
      body: JSON.stringify({ admin_notes: "Please verify brand packaging details" }),
    });
    showToast("Custom request rejected");
    await refreshAll();
  };

  const handleStorefrontApprove = async (shopId: number) => {
    const res = await apiFetch(`/api/admin/storefront-requests/${shopId}/approve`, { method: "POST" });
    showToast(res.message || "Shop site approved");
    await refreshAll();
  };

  const handleStorefrontReject = async (shopId: number) => {
    await apiFetch(`/api/admin/storefront-requests/${shopId}/reject`, {
      method: "POST",
      body: JSON.stringify({ admin_notes: sfRejectNotes[shopId]?.trim() || "Site name could not be approved — pick another" }),
    });
    showToast("Shop site request rejected");
    await refreshAll();
  };

  const handleCreateProduct = async (e: React.FormEvent) => {
    e.preventDefault();
    await apiFetch("/api/admin/products", {
      method: "POST",
      body: JSON.stringify({
        name: newName,
        brand_id: Number(newBrandId),
        pet_type_id: Number(newPetId),
        category_id: Number(newCatId),
        description: newDesc,
        variant_sku: newSku,
        variant_label: newVarLabel,
        variant_mrp_inr: Number(newMrp || 0),
      }),
    });
    setNewName("");
    setNewDesc("");
    setNewSku("");
    setNewMrp("0");
    showToast("Master product created! Shops can now list it with their own prices.");
    await refreshAll();
  };

  const updateShopStatus = async (shopId: number, status: string) => {
    await apiFetch(`/api/admin/shops/${shopId}/status`, {
      method: "PATCH",
      body: JSON.stringify({ status }),
    });
    showToast(`Shop status changed to ${status}`);
    await refreshAll();
  };

  if (!isAdmin) {
    return (
      <div className="flex min-h-screen items-center justify-center p-6">
        <div className="pb-card w-full max-w-md p-8">
          <div className="text-center">
            <ShieldCheck className="mx-auto h-12 w-12" style={{ color: "var(--pb-primary)" }} />
            <h1 className="mt-3 text-2xl font-extrabold">Uyimo Admin Portal</h1>
            <p className="mt-1.5 text-xs" style={{ color: "var(--pb-on-surface-muted)" }}>
              Standalone Control Plane &middot; Manage the master catalog, duplicate detection, custom product approvals &amp; shops.
            </p>
          </div>

          <ActionForm onSubmit={handleLoginSubmit} className="mt-6 space-y-3">
            {loginError && (
              <div className="rounded-xl bg-red-50 px-3.5 py-2 text-xs font-semibold text-red-700">{loginError}</div>
            )}
            <input
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="Admin Email"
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
            <ActionButton disabled={loggingIn} type="submit" className="pb-btn-primary w-full rounded-xl py-3 text-sm font-bold">
              {loggingIn ? "Signing in..." : "Sign In to Admin Portal"}
            </ActionButton>
          </ActionForm>
        </div>
      </div>
    );
  }

  const navLinks: { key: AdminTab; label: string; icon: any; badge?: number }[] = [
    { key: "dashboard", label: "Dashboard & Logs", icon: LayoutDashboard },
    { key: "approvals", label: "Custom Approvals", icon: CheckCircle2, badge: dashboard?.metrics?.pending_approvals },
    { key: "pet_discovery", label: "Pet Discovery & Breeds", icon: Film },
    { key: "products", label: "Master Products", icon: Package },
    { key: "taxonomy", label: "Taxonomy & Brands", icon: Tags },
    { key: "shops", label: "Shops", icon: Store },
    { key: "orders", label: "Platform Orders", icon: ShoppingCart },
    { key: "analytics", label: "Site Analytics", icon: BarChart3 },
  ];

  return (
    <div className="min-h-screen flex flex-col lg:flex-row">
      <aside className="w-full shrink-0 border-b bg-white lg:w-64 lg:border-b-0 lg:border-r" style={{ borderColor: "var(--pb-border)" }}>
        <div className="flex items-center justify-between border-b p-4 lg:p-5" style={{ borderColor: "var(--pb-border)" }}>
          <div>
            <div className="flex items-center gap-2 font-extrabold" style={{ color: "var(--pb-primary)" }}>
              <ShieldCheck className="h-5 w-5" />
              Uyimo Admin
            </div>
            <div className="mt-0.5 text-[11px] font-semibold uppercase tracking-wider" style={{ color: "var(--pb-secondary)" }}>
              Control Plane
            </div>
          </div>
          <ActionButton onClick={() => setMobileNav(!mobileNav)} className="rounded-lg border p-1.5 lg:hidden" style={{ borderColor: "var(--pb-border)" }}>
            {mobileNav ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
          </ActionButton>
        </div>

        <nav className={`${mobileNav ? "block" : "hidden"} space-y-1 p-3 lg:block`}>
          {navLinks.map((n) => {
            const active = tab === n.key;
            return (
              <ActionButton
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
              </ActionButton>
            );
          })}

          <Link
            href="/catalog-review"
            className="flex w-full items-center justify-between rounded-xl px-3.5 py-2.5 text-sm font-semibold transition hover:bg-neutral-50"
            style={{ color: "var(--pb-on-surface-muted)" }}
          >
            <span className="flex items-center gap-2.5">
              <ClipboardCheck className="h-4 w-4" />
              Catalog Review
            </span>
          </Link>

          <div className="mt-6 border-t pt-4 space-y-1" style={{ borderColor: "var(--pb-border)" }}>
            <div className="px-3.5 pb-1 text-[11px] font-semibold opacity-65">
              Signed in as {user?.full_name}
            </div>
            <ActionButton
              onClick={logout}
              className="flex w-full items-center gap-2 rounded-xl px-3.5 py-2 text-xs font-bold text-red-600 hover:bg-red-50"
            >
              <LogOut className="h-3.5 w-3.5" /> Sign Out
            </ActionButton>
          </div>
        </nav>
      </aside>

      <main className="flex-1 p-5 sm:p-8">
        <div className="mb-6">
          <div className="text-xs font-medium" style={{ color: "var(--pb-on-surface-muted)" }}>
            Platform Admin / {navLinks.find((n) => n.key === tab)?.label}
          </div>
          <h1 className="mt-0.5 text-2xl font-extrabold tracking-tight">
            {navLinks.find((n) => n.key === tab)?.label}
          </h1>
        </div>

        {loading ? (
          <div className="h-64 animate-pulse rounded-2xl bg-neutral-200/70" />
        ) : (
          <>
            {tabLoading && (
              <div className="mb-4 h-1.5 w-full animate-pulse rounded-full" style={{ backgroundColor: "var(--pb-primary-soft)" }} />
            )}
            {tab === "dashboard" && (
              <div className="space-y-6">
                <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
                  <div className="pb-card p-5">
                    <div className="text-xs font-semibold" style={{ color: "var(--pb-on-surface-muted)" }}>Platform GMV</div>
                    <div className="mt-2 text-2xl font-extrabold">{formatINR(dashboard?.metrics?.platform_gmv_inr)}</div>
                    <div className="mt-1 text-xs" style={{ color: "var(--pb-primary)" }}>{dashboard?.metrics?.total_orders} total COD orders</div>
                  </div>
                  <div className="pb-card p-5">
                    <div className="text-xs font-semibold" style={{ color: "var(--pb-on-surface-muted)" }}>Master Catalog</div>
                    <div className="mt-2 text-2xl font-extrabold">{dashboard?.metrics?.master_products}</div>
                    <div className="mt-1 text-xs" style={{ color: "var(--pb-on-surface-muted)" }}>{dashboard?.metrics?.product_variants} active variants</div>
                  </div>
                  <div className="pb-card p-5">
                    <div className="text-xs font-semibold" style={{ color: "var(--pb-on-surface-muted)" }}>Verified Shops</div>
                    <div className="mt-2 text-2xl font-extrabold">{dashboard?.metrics?.approved_shops}</div>
                    <div className="mt-1 text-xs" style={{ color: "var(--pb-on-surface-muted)" }}>Madurai launch region</div>
                  </div>
                  <div className="pb-card p-5">
                    <div className="text-xs font-semibold" style={{ color: "var(--pb-on-surface-muted)" }}>Pending Approvals</div>
                    <div className="mt-2 text-2xl font-extrabold" style={{ color: "var(--pb-secondary)" }}>{dashboard?.metrics?.pending_approvals}</div>
                    <div className="mt-1 text-xs font-semibold" style={{ color: "var(--pb-secondary)" }}>Custom product queue</div>
                  </div>
                </div>

                <div className="pb-card overflow-hidden">
                  <div className="border-b px-5 py-4 font-bold" style={{ borderColor: "var(--pb-border)" }}>
                    Recent Audit Logs
                  </div>
                  <div className="divide-y px-5" style={{ borderColor: "var(--pb-border)" }}>
                    {(dashboard?.audit_logs || []).map((al: any) => (
                      <div key={al.id} className="flex flex-wrap items-center justify-between gap-2 py-3 text-xs">
                        <div>
                          <span className="font-bold">{al.action}</span> on <span className="font-mono">{al.entity_type}#{al.entity_id}</span>
                          <span className="ml-2 opacity-70">by {al.actor_name || "Admin"}</span>
                        </div>
                        <span className="opacity-60">{new Date(al.created_at).toLocaleString()}</span>
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            )}

            {tab === "approvals" && (
              <div className="space-y-4">
                {(sfData.requests || []).length > 0 && (
                  <>
                    <h2 className="text-sm font-extrabold uppercase tracking-wide" style={{ color: "var(--pb-on-surface-muted)" }}>
                      Shop Site Requests
                    </h2>
                    {(sfData.requests || []).map((s: any) => (
                      <div key={`sf-${s.id}`} className="pb-card p-6">
                        <div className="flex flex-wrap items-start justify-between gap-3">
                          <div>
                            <span
                              className="inline-block rounded-full px-3 py-0.5 text-xs font-bold capitalize"
                              style={
                                s.subdomain_status === "pending"
                                  ? { backgroundColor: "var(--pb-warning-soft)", color: "var(--pb-warning)" }
                                  : s.subdomain_status === "rejected"
                                  ? { backgroundColor: "var(--pb-error-soft)", color: "var(--pb-error)" }
                                  : { backgroundColor: "var(--pb-success-soft)", color: "var(--pb-success)" }
                              }
                            >
                              {s.subdomain_status}
                            </span>
                            <h3 className="mt-2 text-lg font-extrabold">
                              {s.subdomain}.uyimo.in
                            </h3>
                            <p className="mt-1 text-xs" style={{ color: "var(--pb-on-surface-muted)" }}>
                              Shop: <strong>{s.name}</strong> &middot; {s.locality} &middot; {s.phone} &middot; requested{" "}
                              {s.subdomain_requested_at ? new Date(s.subdomain_requested_at).toLocaleString() : "—"}
                            </p>
                            {(s.brand_logo_url || s.brand_color || s.brand_tagline) && (
                              <div className="mt-2 flex items-center gap-2 text-xs" style={{ color: "var(--pb-on-surface-muted)" }}>
                                {s.brand_logo_url && (
                                  // eslint-disable-next-line @next/next/no-img-element
                                  <img src={s.brand_logo_url} alt="logo" className="h-8 w-8 rounded-full border object-cover" />
                                )}
                                {(s.brand_color || s.brand_primary) && (
                                  <span className="inline-flex -space-x-1">
                                    <span
                                      className="inline-block h-4 w-4 rounded-full border"
                                      title={s.brand_primary || s.brand_color}
                                      style={{ backgroundColor: s.brand_primary || sfData.brand_colors?.[s.brand_color]?.primary || "transparent" }}
                                    />
                                    <span
                                      className="inline-block h-4 w-4 rounded-full border"
                                      title={s.brand_secondary || s.brand_color}
                                      style={{ backgroundColor: s.brand_secondary || sfData.brand_colors?.[s.brand_color]?.accent || "transparent" }}
                                    />
                                  </span>
                                )}
                                {s.brand_tagline && <span className="italic">“{s.brand_tagline}”</span>}
                              </div>
                            )}
                            {s.subdomain_admin_notes && s.subdomain_status === "rejected" && (
                              <p className="mt-1 text-xs" style={{ color: "var(--pb-error)" }}>Reason: {s.subdomain_admin_notes}</p>
                            )}
                          </div>
                          <span className="rounded-lg border px-2.5 py-1 text-xs font-mono" style={{ borderColor: "var(--pb-border)" }}>
                            SHOP #{s.id}
                          </span>
                        </div>
                        {s.subdomain_status === "pending" && (
                          <div className="mt-4 flex flex-wrap items-center gap-2">
                            <ActionButton
                              type="button"
                              onClick={() => handleStorefrontApprove(s.id)}
                              className="pb-btn-primary inline-flex items-center gap-1.5 rounded-xl px-4 py-2 text-xs font-bold"
                            >
                              Approve site
                            </ActionButton>
                            <input
                              value={sfRejectNotes[s.id] || ""}
                              onChange={(e) => setSfRejectNotes((m) => ({ ...m, [s.id]: e.target.value }))}
                              placeholder="Rejection reason (shown to shop)"
                              className="min-w-48 flex-1 rounded-xl border px-3 py-2 text-xs outline-none"
                              style={{ borderColor: "var(--pb-border)" }}
                            />
                            <ActionButton
                              type="button"
                              onClick={() => handleStorefrontReject(s.id)}
                              className="pb-btn-secondary inline-flex items-center gap-1.5 rounded-xl px-4 py-2 text-xs font-bold"
                            >
                              Reject
                            </ActionButton>
                          </div>
                        )}
                      </div>
                    ))}
                    <h2 className="pt-2 text-sm font-extrabold uppercase tracking-wide" style={{ color: "var(--pb-on-surface-muted)" }}>
                      Custom Product Requests
                    </h2>
                  </>
                )}
                {(cprData.requests || []).map((r: any) => {
                  const topMatch = r.duplicate_matches?.[0];
                  return (
                    <div key={r.id} className="pb-card p-6">
                      <div className="flex flex-wrap items-start justify-between gap-3">
                        <div>
                          <span
                            className="inline-block rounded-full px-3 py-0.5 text-xs font-bold capitalize"
                            style={
                              r.status === "pending"
                                ? { backgroundColor: "var(--pb-warning-soft)", color: "var(--pb-warning)" }
                                : r.status === "rejected"
                                ? { backgroundColor: "var(--pb-error-soft)", color: "var(--pb-error)" }
                                : { backgroundColor: "var(--pb-success-soft)", color: "var(--pb-success)" }
                            }
                          >
                            {r.status.replace("_", " ")} &middot; Submitted by {r.shop_name}
                          </span>
                          <h2 className="mt-2 text-lg font-extrabold">{r.product_name}</h2>
                          <p className="mt-1 text-xs" style={{ color: "var(--pb-on-surface-muted)" }}>
                            Brand: <strong>{r.brand_name}</strong> &middot; {r.pet_type_name} / {r.category_name} &middot; Variant: <strong>{r.variant_label}</strong> &middot; Shop Price: <strong>{formatINR(r.proposed_price_inr)}</strong> &middot; Initial Stock: {r.initial_stock}
                          </p>
                        </div>
                        <span className="rounded-lg border px-2.5 py-1 text-xs font-mono" style={{ borderColor: "var(--pb-border)" }}>
                          REQ #{r.id}
                        </span>
                      </div>

                      {r.status === "pending" && (
                        <>
                          {topMatch ? (
                            <div
                              className="mt-4 flex flex-wrap items-center justify-between gap-3 rounded-xl border p-3.5 text-xs"
                              style={{ backgroundColor: "var(--pb-warning-soft)", borderColor: "#FCD34D", color: "var(--pb-warning)" }}
                            >
                              <div className="flex items-start gap-2">
                                <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
                                <div>
                                  <strong>Duplicate Detection ({topMatch.match_score}% match):</strong>{" "}
                                  {topMatch.product_name} — {topMatch.variant_label} (SKU: {topMatch.sku}).
                                </div>
                              </div>
                            </div>
                          ) : (
                            <div
                              className="mt-4 rounded-xl px-3.5 py-2.5 text-xs font-semibold"
                              style={{ backgroundColor: "var(--pb-primary-soft)", color: "var(--pb-primary-soft-text)" }}
                            >
                              No close duplicate found in master catalog — safe to create a new centrally managed Master Product.
                            </div>
                          )}

                          <div className="mt-4 flex flex-wrap items-center gap-2.5">
                            <select
                              value={linkChoice[r.id] || topMatch?.variant_id || ""}
                              onChange={(e) => setLinkChoice({ ...linkChoice, [r.id]: Number(e.target.value) })}
                              className="max-w-xs rounded-xl border bg-white px-3 py-2 text-xs"
                              style={{ borderColor: "var(--pb-border)" }}
                            >
                              <option value="">Select master variant to link...</option>
                              {(cprData.all_variants || []).map((v: any) => (
                                <option key={v.variant_id} value={v.variant_id}>
                                  {v.product_name} — {v.variant_label} ({v.sku})
                                </option>
                              ))}
                            </select>

                            <ActionButton
                              onClick={() => handleApproveLink(r.id, topMatch?.variant_id)}
                              className="pb-btn-primary inline-flex items-center gap-1.5 rounded-xl px-4 py-2 text-xs font-bold"
                            >
                              <Link2 className="h-3.5 w-3.5" /> Outcome 1: Link to Existing Master
                            </ActionButton>

                            <ActionButton
                              onClick={() => handleApproveCreate(r.id)}
                              className="pb-btn-secondary inline-flex items-center gap-1.5 rounded-xl px-4 py-2 text-xs font-bold"
                            >
                              <PlusCircle className="h-3.5 w-3.5" /> Outcome 2: Create New Master Product
                            </ActionButton>

                            <ActionButton
                              onClick={() => handleReject(r.id)}
                              className="inline-flex items-center gap-1 rounded-xl border px-3.5 py-2 text-xs font-bold text-red-600 hover:bg-red-50"
                              style={{ borderColor: "var(--pb-border)" }}
                            >
                              <XCircle className="h-3.5 w-3.5" /> Reject
                            </ActionButton>
                          </div>
                        </>
                      )}
                    </div>
                  );
                })}
              </div>
            )}

            {tab === "products" && (
              <div className="space-y-6">
                <ActionForm onSubmit={handleCreateProduct} className="pb-card grid grid-cols-1 gap-3 p-5 sm:grid-cols-4">
                  <div className="sm:col-span-4">
                    <div className="text-sm font-bold">Create New Centrally Managed Master Product</div>
                    <p className="text-xs" style={{ color: "var(--pb-on-surface-muted)" }}>
                      Selling prices are set only by individual stores. Reference MRP is optional.
                    </p>
                  </div>
                  <input required placeholder="Product Name" value={newName} onChange={(e) => setNewName(e.target.value)} className="rounded-xl border px-3 py-2 text-sm sm:col-span-2" style={{ borderColor: "var(--pb-border)" }} />
                  <select value={newBrandId} onChange={(e) => setNewBrandId(Number(e.target.value))} className="rounded-xl border px-3 py-2 text-sm" style={{ borderColor: "var(--pb-border)" }}>
                    {(taxonomy?.brands || []).map((b: any) => <option key={b.id} value={b.id}>{b.name}</option>)}
                  </select>
                  <select
                    value={newPetId}
                    onChange={(e) => {
                      const pid = Number(e.target.value);
                      setNewPetId(pid);
                      const first = (taxonomy?.categories || []).find((c: any) => c.pet_type_id === pid);
                      if (first) setNewCatId(first.id);
                    }}
                    className="rounded-xl border px-3 py-2 text-sm"
                    style={{ borderColor: "var(--pb-border)" }}
                  >
                    {(taxonomy?.pet_types || []).map((pt: any) => <option key={pt.id} value={pt.id}>{pt.name}</option>)}
                  </select>
                  <select value={newCatId} onChange={(e) => setNewCatId(Number(e.target.value))} className="rounded-xl border px-3 py-2 text-sm" style={{ borderColor: "var(--pb-border)" }}>
                    {(taxonomy?.categories || [])
                      .filter((c: any) => c.pet_type_id === newPetId)
                      .map((c: any) => <option key={c.id} value={c.id}>{c.name}</option>)}
                  </select>
                  <input required placeholder="SKU (e.g. RC-LAB-3KG)" value={newSku} onChange={(e) => setNewSku(e.target.value)} className="rounded-xl border px-3 py-2 text-sm" style={{ borderColor: "var(--pb-border)" }} />
                  <input required placeholder="Pack Variant (e.g. 3 kg)" value={newVarLabel} onChange={(e) => setNewVarLabel(e.target.value)} className="rounded-xl border px-3 py-2 text-sm" style={{ borderColor: "var(--pb-border)" }} />
                  <input type="number" placeholder="Optional Ref. MRP ₹ (0 = none)" value={newMrp} onChange={(e) => setNewMrp(e.target.value)} className="rounded-xl border px-3 py-2 text-sm" style={{ borderColor: "var(--pb-border)" }} />
                  <input required placeholder="Short description" value={newDesc} onChange={(e) => setNewDesc(e.target.value)} className="rounded-xl border px-3 py-2 text-sm sm:col-span-3" style={{ borderColor: "var(--pb-border)" }} />
                  <ActionButton type="submit" className="pb-btn-primary rounded-xl py-2 text-sm font-bold">+ Create Product</ActionButton>
                </ActionForm>

                {recentUpdated.length > 0 && (
                  <div className="pb-card overflow-hidden">
                    <div className="flex flex-wrap items-center justify-between gap-2 border-b px-5 py-3" style={{ borderColor: "var(--pb-border)" }}>
                      <div className="text-sm font-bold">Recently Updated</div>
                      <span className="text-[11px]" style={{ color: "var(--pb-on-surface-muted)" }}>
                        Latest catalog changes — click a product to inspect
                      </span>
                    </div>
                    <div className="divide-y" style={{ borderColor: "var(--pb-border)" }}>
                      {recentUpdated.map((p: any) => (
                        <Link
                          key={p.id}
                          href={`/products/${p.id}`}
                          className="flex items-center gap-3 px-5 py-2.5 hover:bg-neutral-50"
                        >
                          <img src={p.image_url} alt={p.name} className="h-9 w-9 rounded-lg object-cover" />
                          <div className="min-w-0 flex-1">
                            <div className="truncate text-sm font-bold">
                              {p.name}
                              {!p.is_active && (
                                <span className="ml-2 rounded-full bg-neutral-200 px-2 py-0.5 text-[10px] font-bold text-neutral-600">
                                  inactive
                                </span>
                              )}
                            </div>
                            <div className="text-[11px]" style={{ color: "var(--pb-on-surface-muted)" }}>
                              {p.updated_by
                                ? `${p.updated_by.name || p.updated_by.email} · ${(p.updated_by.action || "").replace(/_/g, " ")}${p.updated_by.details?.changed ? ` (${Object.keys(p.updated_by.details.changed).join(", ")})` : ""}`
                                : "catalog sync"}
                              {` · ${timeAgo(p.updated_at)}`}
                            </div>
                          </div>
                        </Link>
                      ))}
                    </div>
                  </div>
                )}

                <div className="pb-card overflow-hidden">
                  <div className="flex flex-wrap items-center justify-between gap-3 border-b px-5 py-4" style={{ borderColor: "var(--pb-border)" }}>
                    <div className="font-bold">Master Products ({prodTotal})</div>
                    <div className="flex items-center rounded-xl border bg-white px-3 py-1.5" style={{ borderColor: "var(--pb-border)" }}>
                      <Search className="mr-2 h-4 w-4 opacity-50" />
                      <input
                        value={prodQ}
                        onChange={(e) => searchProducts(e.target.value)}
                        placeholder="Search name, brand, SKU..."
                        className="text-sm outline-none"
                      />
                    </div>
                  </div>
                  <div className="flex flex-wrap items-center gap-2 border-b px-5 py-3" style={{ borderColor: "var(--pb-border)" }}>
                    <select
                      value={prodPetId ?? ""}
                      onChange={(e) => changeProdFilter("pet", e.target.value ? Number(e.target.value) : null)}
                      className="rounded-lg border bg-white px-2.5 py-1.5 text-xs font-semibold"
                      style={{ borderColor: "var(--pb-border)" }}
                    >
                      <option value="">All Pets</option>
                      {(filterOpts?.pet_types || taxonomy?.pet_types || []).map((pt: any) => (
                        <option key={pt.id} value={pt.id} disabled={pt.count === 0 && prodPetId !== pt.id}>
                          {pt.name}{pt.count !== undefined ? ` (${pt.count})` : ""}
                        </option>
                      ))}
                    </select>
                    <select
                      value={prodCatId ?? ""}
                      onChange={(e) => changeProdFilter("cat", e.target.value ? Number(e.target.value) : null)}
                      className="rounded-lg border bg-white px-2.5 py-1.5 text-xs font-semibold"
                      style={{ borderColor: "var(--pb-border)" }}
                    >
                      <option value="">All Categories</option>
                      {(filterOpts?.categories || taxonomy?.categories || [])
                        .filter((c: any) => !prodPetId || c.pet_type_id === prodPetId)
                        .map((c: any) => (
                          <option key={c.id} value={c.id} disabled={c.count === 0 && prodCatId !== c.id}>
                            {c.name}{c.count !== undefined ? ` (${c.count})` : ""}
                          </option>
                        ))}
                    </select>
                    <select
                      value={prodSubId ?? ""}
                      onChange={(e) => changeProdFilter("sub", e.target.value ? Number(e.target.value) : null)}
                      className="rounded-lg border bg-white px-2.5 py-1.5 text-xs font-semibold"
                      style={{ borderColor: "var(--pb-border)" }}
                    >
                      <option value="">All Subcategories</option>
                      {(filterOpts?.subcategories || taxonomy?.subcategories || [])
                        .filter((s: any) => !prodCatId || s.category_id === prodCatId)
                        .map((s: any) => (
                          <option key={s.id} value={s.id} disabled={s.count === 0 && prodSubId !== s.id}>
                            {s.name}{s.count !== undefined ? ` (${s.count})` : ""}
                          </option>
                        ))}
                    </select>
                    <select
                      value={prodBrandId ?? ""}
                      onChange={(e) => changeProdFilter("brand", e.target.value ? Number(e.target.value) : null)}
                      className="rounded-lg border bg-white px-2.5 py-1.5 text-xs font-semibold"
                      style={{ borderColor: "var(--pb-border)" }}
                    >
                      <option value="">All Brands</option>
                      {(filterOpts?.brands || taxonomy?.brands || []).map((b: any) => (
                        <option key={b.id} value={b.id} disabled={b.count === 0 && prodBrandId !== b.id}>
                          {b.name}{b.count !== undefined ? ` (${b.count})` : ""}
                        </option>
                      ))}
                    </select>
                    <select
                      value={prodStatus}
                      onChange={(e) => changeProdFilter("status", e.target.value)}
                      className="rounded-lg border bg-white px-2.5 py-1.5 text-xs font-semibold"
                      style={{ borderColor: "var(--pb-border)" }}
                    >
                      <option value="all">All Statuses</option>
                      {(filterOpts?.statuses || [
                        { value: "active", label: "Active" },
                        { value: "inactive", label: "Inactive" },
                      ]).map((s: any) => (
                        <option key={s.value} value={s.value} disabled={s.count === 0 && prodStatus !== s.value}>
                          {s.label}{s.count !== undefined ? ` (${s.count})` : ""}
                        </option>
                      ))}
                    </select>
                    <select
                      value={prodSort}
                      onChange={(e) => changeProdFilter("sort", e.target.value)}
                      className="rounded-lg border bg-white px-2.5 py-1.5 text-xs font-semibold"
                      style={{ borderColor: "var(--pb-border)" }}
                    >
                      <option value="newest">Newest first</option>
                      <option value="recent">Recently updated</option>
                    </select>
                    <label className="inline-flex cursor-pointer items-center gap-1.5 rounded-lg border border-amber-300 bg-amber-50 px-2.5 py-1.5 text-xs font-bold text-amber-700">
                      <input
                        type="checkbox"
                        checked={prodNeedsReview}
                        onChange={(e) => changeProdFilter("needs", e.target.checked)}
                      />
                      Needs review
                    </label>
                    {(prodQ || prodPetId || prodCatId || prodSubId || prodBrandId || prodStatus !== "all" || prodSort !== "newest" || prodNeedsReview) && (
                      <ActionButton
                        onClick={clearProdFilters}
                        className="inline-flex items-center gap-1 rounded-lg border px-2.5 py-1.5 text-xs font-bold text-red-600 hover:bg-red-50"
                        style={{ borderColor: "var(--pb-border)" }}
                      >
                        <XCircle className="h-3.5 w-3.5" /> Clear Filters
                      </ActionButton>
                    )}
                  </div>
                  <div className="divide-y" style={{ borderColor: "var(--pb-border)" }}>
                    {products.length === 0 && (
                      <div className="p-10 text-center text-sm" style={{ color: "var(--pb-on-surface-muted)" }}>
                        No master products match the current filters.
                      </div>
                    )}
                    {products.map((p) => (
                      <div key={p.id} className="flex flex-wrap items-center justify-between gap-4 p-4">
                        <Link href={`/products/${p.id}`} className="flex items-center gap-3 hover:opacity-80">
                          <img src={p.image_url} alt={p.name} className="h-12 w-12 rounded-xl object-cover" />
                          <div>
                            <div className="flex flex-wrap items-center gap-2 text-sm font-bold underline-offset-2 hover:underline">
                              {p.name}
                              {p.needs_review && (
                                <span className="rounded-full bg-amber-100 px-2 py-0.5 text-[10px] font-bold text-amber-700 no-underline">
                                  Needs review{p.low_confidence?.length ? `: ${p.low_confidence.join(", ")}` : " (missing image)"}
                                </span>
                              )}
                            </div>
                            <div className="text-xs" style={{ color: "var(--pb-on-surface-muted)" }}>
                              {p.brand_name} &middot; {p.pet_type_name} &middot; {p.category_name}
                            </div>
                          </div>
                        </Link>
                        <div className="flex flex-wrap gap-1.5">
                          {(p.variants || []).map((v: any) => (
                            <span key={v.id} className="rounded-lg border px-2.5 py-1 text-xs font-semibold" style={{ borderColor: "var(--pb-border)", backgroundColor: "var(--pb-surface)" }}>
                              {v.label} ({v.active_shops} shops)
                            </span>
                          ))}
                        </div>
                      </div>
                    ))}
                  </div>
                  <Pager page={prodPage} pageSize={PAGE_SIZES.products} total={prodTotal} onPage={goProdPage} />
                </div>
              </div>
            )}

            {tab === "taxonomy" && taxonomy && (
              <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
                <div className="pb-card p-5">
                  <h2 className="mb-3 font-bold">Pet Types ({taxonomy.pet_types.length})</h2>
                  <div className="space-y-2">
                    {taxonomy.pet_types.map((pt: any) => (
                      <div key={pt.id} className="flex items-center gap-2.5 rounded-xl border p-2.5" style={{ borderColor: "var(--pb-border)" }}>
                        <img src={pt.image_url} alt={pt.name} className="h-9 w-9 rounded-lg object-cover" />
                        <span className="text-sm font-bold">{pt.name}</span>
                      </div>
                    ))}
                  </div>
                </div>
                <div className="pb-card p-5">
                  <h2 className="mb-3 font-bold">Categories ({taxonomy.categories.length})</h2>
                  <div className="space-y-1.5 text-sm">
                    {taxonomy.categories.map((c: any) => (
                      <div key={c.id} className="flex justify-between rounded-lg px-2.5 py-1.5" style={{ backgroundColor: "var(--pb-surface)" }}>
                        <span className="font-semibold">{c.name}</span>
                        <span className="text-xs opacity-60">{c.pet_type_name}</span>
                      </div>
                    ))}
                  </div>
                </div>
                <div className="pb-card p-5">
                  <h2 className="mb-3 font-bold">Brands ({taxonomy.brands.length})</h2>
                  <div className="flex flex-wrap gap-2">
                    {taxonomy.brands.map((b: any) => (
                      <span key={b.id} className="rounded-full border px-3 py-1 text-xs font-semibold" style={{ borderColor: "var(--pb-border)" }}>
                        {b.name}
                      </span>
                    ))}
                  </div>
                </div>
              </div>
            )}

            {tab === "shops" && (
              <div className="pb-card overflow-hidden">
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-sm">
                    <thead className="text-xs uppercase" style={{ backgroundColor: "var(--pb-surface)", color: "var(--pb-on-surface-muted)" }}>
                      <tr>
                        <th className="px-5 py-3">Shop</th>
                        <th className="px-5 py-3">Locality &amp; Radius</th>
                        <th className="px-5 py-3">Listings / Orders</th>
                        <th className="px-5 py-3">Status</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y" style={{ borderColor: "var(--pb-border)" }}>
                      {shops.map((s) => (
                        <tr key={s.id}>
                          <td className="px-5 py-3.5">
                            <div className="font-bold">{s.name}</div>
                            <div className="text-xs opacity-70">{s.owner_name} ({s.owner_email})</div>
                          </td>
                          <td className="px-5 py-3.5 text-xs">
                            {s.locality}, Madurai &middot; Max {s.max_delivery_km} km
                          </td>
                          <td className="px-5 py-3.5 text-xs font-semibold">
                            {s.listing_count} listings &middot; {s.order_count} orders
                          </td>
                          <td className="px-5 py-3.5">
                            <select
                              value={s.status}
                              onChange={(e) => updateShopStatus(s.id, e.target.value)}
                              className="rounded-lg border bg-white px-2.5 py-1.5 text-xs font-bold"
                              style={{ borderColor: "var(--pb-border)" }}
                            >
                              <option value="approved">Approved</option>
                              <option value="pending">Pending</option>
                              <option value="suspended">Suspended</option>
                            </select>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            )}

            {tab === "pet_discovery" && <AdminPetDiscoveryTab onToast={showToast} refreshSignal={petRefreshTick} />}

            {tab === "analytics" && <AdminAnalyticsTab refreshSignal={analyticsRefreshTick} />}

            {tab === "orders" && (
              <div className="pb-card overflow-hidden">
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-sm">
                    <thead className="text-xs uppercase" style={{ backgroundColor: "var(--pb-surface)", color: "var(--pb-on-surface-muted)" }}>
                      <tr>
                        <th className="px-5 py-3">Order #</th>
                        <th className="px-5 py-3">Customer</th>
                        <th className="px-5 py-3">Shop</th>
                        <th className="px-5 py-3">Total (COD)</th>
                        <th className="px-5 py-3">Status</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y" style={{ borderColor: "var(--pb-border)" }}>
                      {orders.map((o) => (
                        <tr key={o.id}>
                          <td className="px-5 py-3.5 font-bold">{o.order_number}</td>
                          <td className="px-5 py-3.5 text-xs">{o.customer_name}</td>
                          <td className="px-5 py-3.5 text-xs">{o.shop_name} ({o.distance_km} km)</td>
                          <td className="px-5 py-3.5 font-bold">{formatINR(o.total_inr)}</td>
                          <td className="px-5 py-3.5 capitalize text-xs font-bold">{o.status.replace("_", " ")}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
                <Pager page={ordPage} pageSize={PAGE_SIZES.orders} total={ordTotal} onPage={goOrdPage} />
              </div>
            )}
          </>
        )}
      </main>
    </div>
  );
}
