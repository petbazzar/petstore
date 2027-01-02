"use client";

import { ActionButton, ActionForm } from "@/components/ActionControls";

import React, { useEffect, useRef, useState } from "react";
import Image from "next/image";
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
  Sparkles,
  Trash2,
  Stethoscope,
  Home,
  Film,
  MessageSquare,
  Navigation,
  Share2,
  Map,
  Palette,
  Globe,
  BadgePercent,
} from "lucide-react";
import { useApp } from "@/context/AppContext";
import { apiFetch, formatINR } from "@/lib/api";
import { subscribeEvents } from "@/lib/events";
import { ShopPetDiscoveryTab } from "@/components/ShopPetDiscoveryTab";
import { BrandSiteTab } from "@/components/BrandSiteTab";
import { CouponsTab } from "@/components/CouponsTab";
import { MobileLogin } from "@/components/MobileLogin";
import { UnavailableItemDialog, type UnavailableItemTarget } from "@/components/UnavailableItemDialog";
import { OrderMapPreview } from "@/components/OrderMapPreview";

type ShopTab = "overview" | "catalog" | "inventory" | "orders" | "my_pets" | "services" | "custom" | "brand" | "delivery" | "offers";

const PAGE_SIZES = { listings: 15, master: 20, orders: 10 } as const;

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

function ImageLightbox({ src, alt, onClose }: { src: string; alt: string; onClose: () => void }) {
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") onClose(); };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);
  return (
    <div className="fixed inset-0 z-[80] flex items-center justify-center bg-black/90 p-4" role="dialog" aria-modal="true" onClick={onClose}>
      <button
        type="button"
        aria-label="Close"
        onClick={onClose}
        className="absolute right-4 top-4 flex h-10 w-10 items-center justify-center rounded-full bg-white/10 text-white hover:bg-white/25"
      >
        <X className="h-5 w-5" />
      </button>
      {/* eslint-disable-next-line @next/next/no-img-element */}
      <img src={src} alt={alt} className="max-h-full max-w-full rounded-lg object-contain" onClick={(e) => e.stopPropagation()} />
    </div>
  );
}

function ZoomableImg({ src, alt, className }: { src: string; alt: string; className?: string }) {
  const [zoomed, setZoomed] = useState(false);
  return (
    <>
      <button type="button" onClick={() => setZoomed(true)} className="shrink-0 cursor-zoom-in" aria-label={`View ${alt} full size`}>
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img src={src} alt={alt} className={className} />
      </button>
      {zoomed && <ImageLightbox src={src} alt={alt} onClose={() => setZoomed(false)} />}
    </>
  );
}

function ProductDetailModal({
  detail,
  loading,
  onClose,
  onPickVariant,
}: {
  detail: any | null;
  loading: boolean;
  onClose: () => void;
  onPickVariant: (variant: any) => void;
}) {
  const product = detail?.product;
  const variants: any[] = detail?.variants || [];
  const gallery: any[] = detail?.images || [];
  const specs = (product?.specifications_json && typeof product.specifications_json === "object" ? product.specifications_json : {}) as Record<string, any>;
  const visibleSpecs = Object.entries(specs).filter(([k, v]) => !k.startsWith("_") && v !== null && v !== "" && typeof v !== "object");
  return (
    <div className="fixed inset-0 z-[60] flex items-center justify-center bg-black/50 p-4 backdrop-blur-xs" onClick={onClose} role="dialog" aria-modal="true">
      <div className="pb-card flex max-h-[90vh] w-full max-w-2xl flex-col overflow-hidden shadow-2xl" onClick={(e) => e.stopPropagation()}>
        <div className="flex items-start justify-between gap-3 border-b px-5 py-4" style={{ borderColor: "var(--pb-border)" }}>
          <div className="min-w-0">
            <span className="text-[11px] font-bold uppercase tracking-wider" style={{ color: "var(--pb-secondary)" }}>
              Master Catalog Product
            </span>
            <h2 className="mt-0.5 truncate text-lg font-extrabold leading-snug">{product?.name || "Loading..."}</h2>
            {product && (
              <p className="text-xs" style={{ color: "var(--pb-on-surface-muted)" }}>
                {[product.brand_name, product.pet_type_name, product.category_name, product.subcategory_name].filter(Boolean).join(" · ")}
              </p>
            )}
          </div>
          <ActionButton onClick={onClose} className="shrink-0 rounded-lg p-1 hover:bg-neutral-100" aria-label="Close product details">
            <X className="h-5 w-5" />
          </ActionButton>
        </div>

        <div className="overflow-y-auto p-5">
          {loading && <p className="py-10 text-center text-sm" style={{ color: "var(--pb-on-surface-muted)" }}>Loading product details...</p>}
          {!loading && !product && <p className="py-10 text-center text-sm text-red-600">Product details unavailable.</p>}
          {product && (
            <div className="space-y-5">
              <div className="flex items-start gap-4">
                {product.image_url ? (
                  <ZoomableImg src={product.image_url} alt={product.name} className="h-24 w-24 rounded-xl border bg-white object-contain" />
                ) : (
                  <div className="flex h-24 w-24 items-center justify-center rounded-xl border bg-neutral-50 text-neutral-300" style={{ borderColor: "var(--pb-border)" }}>
                    <Package className="h-8 w-8" />
                  </div>
                )}
                <div className="min-w-0 flex-1">
                  {product.description && <p className="text-xs leading-relaxed" style={{ color: "var(--pb-on-surface-muted)" }}>{product.description}</p>}
                  {visibleSpecs.length > 0 && (
                    <div className="mt-2 flex flex-wrap gap-1.5">
                      {visibleSpecs.slice(0, 8).map(([k, v]) => (
                        <span key={k} className="rounded-full border px-2 py-0.5 text-[10px] font-semibold" style={{ borderColor: "var(--pb-border)", color: "var(--pb-on-surface-muted)" }}>
                          {k.replace(/_/g, " ")}: {String(v)}
                        </span>
                      ))}
                    </div>
                  )}
                </div>
              </div>

              {gallery.length > 0 && (
                <div className="flex gap-2 overflow-x-auto pb-1">
                  {gallery.map((img: any, i: number) => (
                    <ZoomableImg key={i} src={img.image_url} alt={img.alt_text || product.name} className="h-14 w-14 rounded-lg border bg-white object-contain" />
                  ))}
                </div>
              )}

              <div>
                <h3 className="mb-2 text-xs font-bold uppercase tracking-wider" style={{ color: "var(--pb-on-surface-muted)" }}>
                  Variants ({variants.length}) — pick one to list in your shop
                </h3>
                <div className="divide-y overflow-hidden rounded-xl border" style={{ borderColor: "var(--pb-border)" }}>
                  {variants.map((v: any) => (
                    <div key={v.variant_id} className="flex flex-wrap items-center gap-3 px-3.5 py-2.5">
                      {v.image_url ? (
                        <ZoomableImg src={v.image_url} alt={`${product.name} ${v.variant_label}`} className="h-12 w-12 rounded-lg border bg-white object-contain" />
                      ) : (
                        <div className="flex h-12 w-12 shrink-0 items-center justify-center rounded-lg border bg-neutral-50 text-neutral-300" style={{ borderColor: "var(--pb-border)" }}>
                          <Package className="h-5 w-5" />
                        </div>
                      )}
                      <div className="min-w-0 flex-1">
                        <div className="text-sm font-bold">{v.variant_label}</div>
                        <div className="text-[11px] font-mono" style={{ color: "var(--pb-on-surface-muted)" }}>
                          {v.sku}
                          {v.mrp_inr ? ` · MRP ${formatINR(v.mrp_inr)}` : ""}
                        </div>
                      </div>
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
                        <span className="text-xs opacity-60">Not listed</span>
                      )}
                      <ActionButton
                        onClick={() => onPickVariant(v)}
                        className={
                          v.existing_listing_id
                            ? "inline-flex items-center gap-1 rounded-lg border bg-white px-2.5 py-1.5 text-xs font-bold hover:bg-neutral-50"
                            : "pb-btn-primary rounded-lg px-2.5 py-1.5 text-xs font-bold"
                        }
                        style={v.existing_listing_id ? { borderColor: "var(--pb-primary)", color: "var(--pb-primary)" } : undefined}
                      >
                        {v.existing_listing_id ? (
                          <>
                            <Pencil className="h-3 w-3" /> Update
                          </>
                        ) : (
                          "+ Add"
                        )}
                      </ActionButton>
                    </div>
                  ))}
                  {variants.length === 0 && (
                    <p className="px-4 py-6 text-center text-xs" style={{ color: "var(--pb-on-surface-muted)" }}>No active variants for this product.</p>
                  )}
                </div>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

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

interface ShopOrderItem {
  id: number;
  product_name: string;
  variant_label: string;
  quantity: number;
  remaining_quantity: number;
  cancelled_quantity: number;
  unit_price_inr: number;
  remaining_line_total_inr: number;
}

export default function ShopPortalPage() {
  const { user, logout, showToast } = useApp();
  const [tab, setTab] = useState<ShopTab>("overview");
  const [mobileNav, setMobileNav] = useState(false);

  // Login / Onboarding form state
  const [authMode, setAuthMode] = useState<"login" | "onboard">("login");
  const [loginError, setLoginError] = useState("");
  const [loggingIn, setLoggingIn] = useState(false);

  // Onboarding fields
  const [obName, setObName] = useState("");
  const [obShopName, setObShopName] = useState("");
  const [obLocality, setObLocality] = useState("Anna Nagar, Madurai");
  const [obAddress, setObAddress] = useState("");
  const [obCaps, setObCaps] = useState({
    offers_products: true,
    offers_grooming: true,
    offers_hostel: false,
    offers_vet: false,
    offers_training: false,
    offers_mating: false,
    vet_specialization: "",
    grooming_pickup_drop: true,
    hostel_pickup_drop: false,
    pickup_drop_per_km_inr: "20",
  });

  // Services & Settings state (editable anytime)
  const [svcSettings, setSvcSettings] = useState({
    offers_products: true,
    offers_grooming: false,
    offers_hostel: false,
    offers_vet: false,
    offers_training: false,
    offers_mating: false,
    vet_specialization: "",
    grooming_pickup_drop: false,
    hostel_pickup_drop: false,
    pickup_drop_per_km_inr: "20",
  });
  const [svcPackages, setSvcPackages] = useState<any[]>([]);
  const [savingSvcSettings, setSavingSvcSettings] = useState(false);
  const [newPkg, setNewPkg] = useState({
    service_type: "grooming",
    variant_name: "",
    pet_types: ["Dogs", "Cats"],
    description: "",
    price_inr: "",
    price_on_request: false,
    pricing_mode: "flat",
    price_bands: [] as { label: string; min_kg: string; max_kg: string; price_inr: string }[],
    duration_label: "60 mins",
  });
  const [editingPkg, setEditingPkg] = useState<any | null>(null);

  const [dashboard, setDashboard] = useState<any>(null);
  const [listings, setListings] = useState<any[]>([]);
  const [masterVariants, setMasterVariants] = useState<any[]>([]);
  const [masterQ, setMasterQ] = useState("");
  const [masterPetId, setMasterPetId] = useState<number | null>(null);
  const [masterCatId, setMasterCatId] = useState<number | null>(null);
  const [masterBrandId, setMasterBrandId] = useState<number | null>(null);
  const [masterListed, setMasterListed] = useState<string>("all");
  const [masterFilters, setMasterFilters] = useState<any>({ pet_types: [], categories: [], brands: [] });
  const [orders, setOrders] = useState<any[]>([]);
  const [orderFilter, setOrderFilter] = useState<string>("all");
  const [orderSearch, setOrderSearch] = useState<string>("");
  const [updatingOrderId, setUpdatingOrderId] = useState<number | null>(null);
  const [mapOpenFor, setMapOpenFor] = useState<number | null>(null);
  const [waFor, setWaFor] = useState<number | null>(null);
  const [waNumber, setWaNumber] = useState(() =>
    typeof window !== "undefined" ? localStorage.getItem("pb_delivery_whatsapp") || "" : ""
  );
  const [unavailableItem, setUnavailableItem] = useState<UnavailableItemTarget | null>(null);
  const [customData, setCustomData] = useState<any>({ requests: [], pet_types: [], categories: [] });
  const [loading, setLoading] = useState(true);

  // Server-side pagination state (per list)
  const [listingsPage, setListingsPage] = useState(1);
  const [listingsTotal, setListingsTotal] = useState(0);
  const [invQ, setInvQ] = useState("");
  const [invPetId, setInvPetId] = useState<number | null>(null);
  const [invCatId, setInvCatId] = useState<number | null>(null);
  const [invBrandId, setInvBrandId] = useState<number | null>(null);
  const [invAvail, setInvAvail] = useState<string>("all"); // all | in | low | out | paused
  const [invSort, setInvSort] = useState<string>("low_stock");
  const [masterPage, setMasterPage] = useState(1);
  const [masterTotal, setMasterTotal] = useState(0);
  const [ordersPage, setOrdersPage] = useState(1);
  const [ordersTotal, setOrdersTotal] = useState(0);
  const [orderCounts, setOrderCounts] = useState<Record<string, number>>({});
  const [tabLoading, setTabLoading] = useState(false);
  const coreLoaded = useRef(false);
  const searchTimer = useRef<ReturnType<typeof setTimeout> | null>(null);

  // Add / Update Listing Modal (Store-Only Pricing!)
  const [modalTarget, setModalTarget] = useState<ListingModalTarget | null>(null);
  const [savingListing, setSavingListing] = useState(false);
  const [modalError, setModalError] = useState("");

  // Image zoom + product detail modal
  const [zoomSrc, setZoomSrc] = useState<string | null>(null);
  const [detailProductId, setDetailProductId] = useState<number | null>(null);
  const [productDetail, setProductDetail] = useState<any | null>(null);
  const [productDetailLoading, setProductDetailLoading] = useState(false);

  // Delivery slab editor state
  const [maxKm, setMaxKm] = useState(12);
  const [freeAbove, setFreeAbove] = useState(1499);
  const [slabs, setSlabs] = useState<any[]>([]);

  // Delivery coverage configuration (enable/disable, mode, pincodes, min order)
  const [delEnabled, setDelEnabled] = useState(true);
  const [delMode, setDelMode] = useState<"radius" | "pincode" | "both">("radius");
  const [delMinOrder, setDelMinOrder] = useState(0);
  const [delEta, setDelEta] = useState("Same Day");
  const [delPincodes, setDelPincodes] = useState("");
  const [delExcluded, setDelExcluded] = useState("");
  const [savingDelConfig, setSavingDelConfig] = useState(false);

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

  const isAllowed = user && !user.needs_shop_onboarding && (user.role === "shop_owner" || user.role === "admin");

  // Core config always loaded once (sidebar badges, delivery/services settings)
  const loadCore = async () => {
    const [d, sv, dc] = await Promise.all([
      apiFetch("/api/shop/dashboard"),
      apiFetch("/api/shop/service-settings"),
      apiFetch("/api/shop/delivery-config").catch(() => null),
    ]);
    setDashboard(d);
    setMaxKm(Number(d.shop.max_delivery_km));
    setFreeAbove(Number(d.shop.free_delivery_above_inr));
    setSlabs(d.delivery_slabs || []);
    if (sv?.settings) {
      setSvcSettings({
        ...sv.settings,
        pickup_drop_per_km_inr: String(sv.settings.pickup_drop_per_km_inr ?? 0),
      });
    }
    setSvcPackages(sv?.packages || []);
    if (dc) {
      setDelEnabled(Boolean(dc.delivery_enabled));
      setDelMode(dc.delivery_mode || "radius");
      setDelMinOrder(Number(dc.min_order_inr || 0));
      setDelEta(dc.default_eta_label || "Same Day");
      setDelPincodes((dc.serviceable_pincodes || []).join(", "));
      setDelExcluded((dc.excluded_pincodes || []).join(", "));
    }
  };

  const fetchListings = async (
    page = listingsPage,
    size: number = PAGE_SIZES.listings,
    f: { q?: string; petId?: number | null; catId?: number | null; brandId?: number | null; avail?: string; sort?: string } = {}
  ) => {
    const q = f.q ?? invQ;
    const petId = f.petId ?? invPetId;
    const catId = f.catId ?? invCatId;
    const brandId = f.brandId ?? invBrandId;
    const avail = f.avail ?? invAvail;
    const sort = f.sort ?? invSort;
    const stockParam = avail === "in" || avail === "low" || avail === "out" ? `&stock=${avail}` : "";
    const statusParam = avail === "paused" ? "&status=paused" : "";
    const res = await apiFetch(
      `/api/shop/listings?q=${encodeURIComponent(q)}${petId ? `&pet_type_id=${petId}` : ""}${catId ? `&category_id=${catId}` : ""}${brandId ? `&brand_id=${brandId}` : ""}${stockParam}${statusParam}${sort !== "low_stock" ? `&sort=${sort}` : ""}&page=${page}&page_size=${size}`
    );
    setListings(res.listings || []);
    setListingsTotal(res.total || 0);
  };

  const fetchMaster = async (
    q = masterQ,
    petId = masterPetId,
    catId = masterCatId,
    brandId = masterBrandId,
    listed = masterListed,
    page = masterPage
  ) => {
    const res = await apiFetch(
      `/api/shop/master-catalog?q=${encodeURIComponent(q)}${petId ? `&pet_type_id=${petId}` : ""}${catId ? `&category_id=${catId}` : ""}${brandId ? `&brand_id=${brandId}` : ""}${listed !== "all" ? `&listed=${listed}` : ""}&page=${page}&page_size=${PAGE_SIZES.master}`
    );
    setMasterVariants(res.variants || []);
    setMasterTotal(typeof res.total === "number" ? res.total : (res.variants || []).length);
  };

  const fetchMasterFilters = async () => {
    setMasterFilters(await apiFetch("/api/shop/catalog-filters"));
  };

  const fetchOrders = async (page = ordersPage, status = orderFilter, q = orderSearch) => {
    const res = await apiFetch(
      `/api/shop/orders?status=${encodeURIComponent(status)}&q=${encodeURIComponent(q)}&page=${page}&page_size=${PAGE_SIZES.orders}`
    );
    setOrders(res.orders || []);
    setOrdersTotal(res.total || 0);
    setOrderCounts(res.counts || {});
  };

  const fetchCustom = async () => {
    setCustomData(await apiFetch("/api/shop/custom-requests"));
  };

  // Lazy per-tab data: each tab fetches only what it renders, on demand.
  // `silent` skips the loading spinner + error toast (background SSE refresh).
  const loadTabData = async (t: ShopTab, silent = false) => {
    if (!silent) setTabLoading(true);
    try {
      switch (t) {
        case "overview":
          await fetchListings(1, 6); // low-stock rows sort first server-side
          break;
        case "catalog":
          await Promise.all([fetchMaster(), fetchMasterFilters()]);
          break;
        case "inventory":
          await Promise.all([fetchListings(), fetchMasterFilters()]);
          break;
        case "orders":
          await fetchOrders();
          break;
        case "custom":
          await fetchCustom();
          break;
        default:
          break;
      }
    } catch (e: any) {
      console.error(e);
      if (!silent) showToast(e?.message || "Could not load this section — please retry");
    } finally {
      if (!silent) setTabLoading(false);
    }
  };

  const refreshAll = async () => {
    await Promise.all([loadCore(), loadTabData(tab)]);
  };

  useEffect(() => {
    if (!isAllowed) {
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
    if (isAllowed && coreLoaded.current) loadTabData(tab);
  }, [tab]);

  // Live badge + list updates: the backend SSE stream emits `metrics` whenever
  // a relevant change lands (new order, enquiry, admin decision, ...); re-fetch
  // the lightweight metrics endpoint and silently refresh the visible tab.
  const [petRefreshTick, setPetRefreshTick] = useState(0);
  const tabRef = useRef<ShopTab>("overview");
  const loadTabDataRef = useRef(loadTabData);
  useEffect(() => {
    tabRef.current = tab;
    loadTabDataRef.current = loadTabData;
  });
  useEffect(() => {
    if (!isAllowed) return;
    return subscribeEvents("/api/shop/events", () => {
      apiFetch("/api/shop/metrics")
        .then((m) => setDashboard((prev: any) => (prev ? { ...prev, metrics: m } : prev)))
        .catch(() => {});
      // Pet-discovery data lives in the child tab component — poke it via prop.
      if (tabRef.current === "my_pets") setPetRefreshTick((t) => t + 1);
      else void loadTabDataRef.current(tabRef.current, true);
    });
  }, [isAllowed]);

  const handleOnboardSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoginError("");
    setLoggingIn(true);
    try {
      const res = await apiFetch<{ access_token: string }>("/api/shop/onboard", {
        method: "POST",
        body: JSON.stringify({
          full_name: obName,
          shop_name: obShopName,
          locality: obLocality,
          address: obAddress,
          offers_products: obCaps.offers_products,
          offers_grooming: obCaps.offers_grooming,
          offers_hostel: obCaps.offers_hostel,
          offers_vet: obCaps.offers_vet,
          offers_training: obCaps.offers_training,
          offers_mating: obCaps.offers_mating,
          vet_specialization: obCaps.vet_specialization,
          grooming_pickup_drop: obCaps.grooming_pickup_drop,
          hostel_pickup_drop: obCaps.hostel_pickup_drop,
          pickup_drop_per_km_inr: Number(obCaps.pickup_drop_per_km_inr || 0),
        }),
      });
      localStorage.setItem("pb_token", res.access_token);
      window.location.reload();
    } catch (err: any) {
      setLoginError(err.message || "Could not onboard shop");
    } finally {
      setLoggingIn(false);
    }
  };

  const saveServiceSettings = async (e: React.FormEvent) => {
    e.preventDefault();
    setSavingSvcSettings(true);
    try {
      await apiFetch("/api/shop/service-settings", {
        method: "PATCH",
        body: JSON.stringify({
          ...svcSettings,
          pickup_drop_per_km_inr: Number(svcSettings.pickup_drop_per_km_inr || 0),
        }),
      });
      showToast("Shop capabilities & pickup/drop settings saved!");
      await refreshAll();
    } finally {
      setSavingSvcSettings(false);
    }
  };

  const DEFAULT_BANDS = [
    { label: "Small (below 5 kg)", min_kg: "0", max_kg: "5", price_inr: "" },
    { label: "Medium (5 – 15 kg)", min_kg: "5", max_kg: "15", price_inr: "" },
    { label: "Large (15 – 25 kg)", min_kg: "15", max_kg: "25", price_inr: "" },
    { label: "XL (25 – 40 kg)", min_kg: "25", max_kg: "40", price_inr: "" },
    { label: "Giant (above 40 kg)", min_kg: "40", max_kg: "", price_inr: "" },
  ];

  const resetPackageForm = () => {
    setEditingPkg(null);
    setNewPkg({
      service_type: "grooming",
      variant_name: "",
      pet_types: ["Dogs", "Cats"],
      description: "",
      price_inr: "",
      price_on_request: false,
      pricing_mode: "flat",
      price_bands: [],
      duration_label: "60 mins",
    });
  };

  const startEditPackage = (pkg: any) => {
    setEditingPkg(pkg);
    setNewPkg({
      service_type: pkg.service_type,
      variant_name: pkg.variant_name,
      pet_types: pkg.pet_types?.length ? pkg.pet_types : ["Dogs"],
      description: pkg.description || "",
      price_inr: pkg.price_on_request || pkg.pricing_mode === "weight_band" ? "" : String(pkg.price_inr ?? ""),
      price_on_request: Boolean(pkg.price_on_request),
      pricing_mode: pkg.pricing_mode || "flat",
      price_bands: (pkg.price_bands || []).map((b: any) => ({
        label: b.label ?? "",
        min_kg: b.min_kg != null ? String(b.min_kg) : "",
        max_kg: b.max_kg != null ? String(b.max_kg) : "",
        price_inr: b.price_inr != null ? String(b.price_inr) : "",
      })),
      duration_label: pkg.duration_label || "",
    });
  };

  const saveServicePackage = async (e: React.FormEvent) => {
    e.preventDefault();
    const isBanded = newPkg.pricing_mode === "weight_band";
    if (!newPkg.variant_name.trim() || (!isBanded && !newPkg.price_on_request && !Number(newPkg.price_inr))) return;
    if (isBanded && !newPkg.price_bands.some((b) => Number(b.price_inr) > 0)) {
      showToast("Fill a price for at least one weight band");
      return;
    }
    const payload = {
      ...newPkg,
      price_inr: newPkg.price_on_request || isBanded ? 0 : Number(newPkg.price_inr),
      price_bands: newPkg.price_bands
        .map((b) => ({
          label: b.label,
          min_kg: b.min_kg === "" ? 0 : Number(b.min_kg),
          max_kg: b.max_kg === "" ? null : Number(b.max_kg),
          price_inr: Number(b.price_inr) || 0,
        }))
        .filter((b) => b.label.trim() && b.price_inr > 0),
    };
    if (editingPkg) {
      await apiFetch(`/api/shop/service-packages/${editingPkg.id}`, {
        method: "PATCH",
        body: JSON.stringify(payload),
      });
      showToast("Service variant updated");
    } else {
      await apiFetch("/api/shop/service-packages", {
        method: "POST",
        body: JSON.stringify(payload),
      });
      showToast("Service variant published to storefront!");
    }
    resetPackageForm();
    await refreshAll();
  };

  const toggleServicePackage = async (pkg: any) => {
    await apiFetch(`/api/shop/service-packages/${pkg.id}`, {
      method: "PATCH",
      body: JSON.stringify({ is_active: !pkg.is_active }),
    });
    showToast(pkg.is_active ? "Variant paused" : "Variant activated");
    await refreshAll();
  };

  const deleteServicePackage = async (pkgId: number) => {
    await apiFetch(`/api/shop/service-packages/${pkgId}`, { method: "DELETE" });
    showToast("Service variant removed");
    await refreshAll();
  };

  const searchMaster = (q: string) => {
    setMasterQ(q);
    if (searchTimer.current) clearTimeout(searchTimer.current);
    searchTimer.current = setTimeout(() => {
      setMasterPage(1);
      fetchMaster(q, masterPetId, masterCatId, masterBrandId, masterListed, 1);
    }, 300);
  };

  const selectMasterPet = (petId: number | null) => {
    setMasterPetId(petId);
    setMasterPage(1);
    // Categories are pet-scoped: drop a category that no longer applies.
    const stillValid = masterCatId && (masterFilters.categories || []).some((c: any) => c.id === masterCatId && (!petId || c.pet_type_id === petId));
    const nextCat = stillValid ? masterCatId : null;
    setMasterCatId(nextCat);
    fetchMaster(masterQ, petId, nextCat, masterBrandId, masterListed, 1);
  };

  const selectMasterCat = (catId: number | null) => {
    setMasterCatId(catId);
    setMasterPage(1);
    fetchMaster(masterQ, masterPetId, catId, masterBrandId, masterListed, 1);
  };

  const selectMasterBrand = (brandId: number | null) => {
    setMasterBrandId(brandId);
    setMasterPage(1);
    fetchMaster(masterQ, masterPetId, masterCatId, brandId, masterListed, 1);
  };

  const selectMasterListed = (listed: string) => {
    setMasterListed(listed);
    setMasterPage(1);
    fetchMaster(masterQ, masterPetId, masterCatId, masterBrandId, listed, 1);
  };

  const clearMasterFilters = () => {
    setMasterQ("");
    setMasterPetId(null);
    setMasterCatId(null);
    setMasterBrandId(null);
    setMasterListed("all");
    setMasterPage(1);
    fetchMaster("", null, null, null, "all", 1);
  };

  const goMasterPage = (p: number) => {
    setMasterPage(p);
    fetchMaster(masterQ, masterPetId, masterCatId, masterBrandId, masterListed, p);
  };

  const searchListings = (q: string) => {
    setInvQ(q);
    if (searchTimer.current) clearTimeout(searchTimer.current);
    searchTimer.current = setTimeout(() => {
      setListingsPage(1);
      fetchListings(1, PAGE_SIZES.listings, { q });
    }, 300);
  };

  const selectInvPet = (petId: number | null) => {
    setInvPetId(petId);
    setListingsPage(1);
    // Categories are pet-scoped: drop a category that no longer applies.
    const stillValid = invCatId && (masterFilters.categories || []).some((c: any) => c.id === invCatId && (!petId || c.pet_type_id === petId));
    const nextCat = stillValid ? invCatId : null;
    setInvCatId(nextCat);
    fetchListings(1, PAGE_SIZES.listings, { petId, catId: nextCat });
  };

  const selectInvCat = (catId: number | null) => {
    setInvCatId(catId);
    setListingsPage(1);
    fetchListings(1, PAGE_SIZES.listings, { catId });
  };

  const selectInvBrand = (brandId: number | null) => {
    setInvBrandId(brandId);
    setListingsPage(1);
    fetchListings(1, PAGE_SIZES.listings, { brandId });
  };

  const selectInvAvail = (avail: string) => {
    setInvAvail(avail);
    setListingsPage(1);
    fetchListings(1, PAGE_SIZES.listings, { avail });
  };

  const selectInvSort = (sort: string) => {
    setInvSort(sort);
    setListingsPage(1);
    fetchListings(1, PAGE_SIZES.listings, { sort });
  };

  const clearInvFilters = () => {
    setInvQ("");
    setInvPetId(null);
    setInvCatId(null);
    setInvBrandId(null);
    setInvAvail("all");
    setInvSort("low_stock");
    setListingsPage(1);
    fetchListings(1, PAGE_SIZES.listings, { q: "", petId: null, catId: null, brandId: null, avail: "all", sort: "low_stock" });
  };

  const goListingsPage = (p: number) => {
    setListingsPage(p);
    fetchListings(p);
  };

  const goOrdersPage = (p: number) => {
    setOrdersPage(p);
    fetchOrders(p);
  };

  const changeOrderFilter = (status: string) => {
    setOrderFilter(status);
    setOrdersPage(1);
    fetchOrders(1, status, orderSearch);
  };

  const changeOrderSearch = (q: string) => {
    setOrderSearch(q);
    if (searchTimer.current) clearTimeout(searchTimer.current);
    searchTimer.current = setTimeout(() => {
      setOrdersPage(1);
      fetchOrders(1, orderFilter, q);
    }, 300);
  };

  const openProductDetail = async (productId: number) => {
    setDetailProductId(productId);
    setProductDetail(null);
    setProductDetailLoading(true);
    try {
      const res = await apiFetch(`/api/shop/master-products/${productId}`);
      setProductDetail(res);
    } catch (err: any) {
      showToast(err.message || "Failed to load product details");
      setDetailProductId(null);
    } finally {
      setProductDetailLoading(false);
    }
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
      await refreshAll();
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
    refreshAll();
  };

  const updateOrderStatus = async (orderId: number, status: string, version: number) => {
    setUpdatingOrderId(orderId);
    try {
      await apiFetch(`/api/shop/orders/${orderId}/status`, {
        method: "PATCH",
        body: JSON.stringify({ status, expected_item_cancellation_version: version }),
      });
      const nextFilter = orderFilter !== "all" && status !== "cancelled" ? status : orderFilter;
      if (nextFilter !== orderFilter) {
        setOrderFilter(nextFilter);
        setOrdersPage(1);
      }
      showToast(`Order moved to ${status.replace(/_/g, " ")}`);
      await loadCore();
      await fetchOrders(1, nextFilter, orderSearch);
    } catch (error) {
      await fetchOrders().catch(() => {});
      throw error;
    } finally {
      setUpdatingOrderId(null);
    }
  };

  const orderMapUrl = (o: any) =>
    o.delivery_lat != null && o.delivery_lng != null
      ? `https://www.google.com/maps/search/?api=1&query=${o.delivery_lat},${o.delivery_lng}`
      : `https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(
          `${o.delivery_address}, ${o.delivery_locality} ${o.delivery_pincode || ""}`.trim()
        )}`;

  const orderShareText = (o: any) =>
    [
      `Delivery for order ${o.order_number}`,
      `Customer: ${o.customer_name || "-"} · ${o.customer_phone}`,
      `Address: ${o.delivery_address}, ${o.delivery_locality}${o.delivery_pincode ? ` - ${o.delivery_pincode}` : ""}`,
      `Map: ${orderMapUrl(o)}`,
      `COD to collect: ${formatINR(o.total_inr, 2)}`,
    ].join("\n");

  const shareOrder = async (o: any) => {
    const text = orderShareText(o);
    try {
      if (navigator.share) {
        await navigator.share({ title: `Order ${o.order_number}`, text });
        return;
      }
    } catch {
      return;
    }
    try {
      await navigator.clipboard.writeText(text);
      showToast("Delivery details copied — paste to share with your team");
    } catch {
      showToast("Could not share — open the map link and copy it manually");
    }
  };

  const sendWhatsApp = (o: any) => {
    const digits = waNumber.replace(/\D/g, "");
    if (digits.length < 10 || digits.length > 15) {
      showToast("Enter a valid WhatsApp number (10–15 digits, e.g. 919842100001)");
      return;
    }
    localStorage.setItem("pb_delivery_whatsapp", digits);
    window.open(
      `https://wa.me/${digits}?text=${encodeURIComponent(orderShareText(o))}`,
      "_blank"
    );
    setWaFor(null);
  };

  const cancelUnavailableItem = async (target: UnavailableItemTarget, quantity: number) => {
    setUpdatingOrderId(target.orderId);
    try {
      const { order } = await apiFetch<{ order: { status: string } }>(
        `/api/shop/orders/${target.orderId}/items/${target.itemId}/cancel-unavailable`,
        {
          method: "POST",
          body: JSON.stringify({ quantity, expected_item_cancellation_version: target.version }),
        }
      );
      setUnavailableItem(null);
      const fullyCancelled = order.status === "cancelled";
      const nextFilter = fullyCancelled && orderFilter !== "all" ? "cancelled" : orderFilter;
      if (nextFilter !== orderFilter) {
        setOrderFilter(nextFilter);
        setOrdersPage(1);
      }
      showToast(fullyCancelled ? "Order cancelled — nothing to collect" : "Order updated and COD total reduced");
      await Promise.all([loadCore(), fetchOrders(nextFilter === orderFilter ? ordersPage : 1, nextFilter)]);
    } catch (error) {
      setUnavailableItem(null);
      await fetchOrders().catch(() => {});
      throw error;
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
    showToast("Product published to your inventory!");
    refreshAll();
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
    refreshAll();
  };

  const parsePincodes = (raw: string) =>
    raw.split(/[,\s]+/).map((p) => p.trim()).filter(Boolean);

  const saveDeliveryConfig = async (e: React.FormEvent) => {
    e.preventDefault();
    setSavingDelConfig(true);
    try {
      await apiFetch("/api/shop/delivery-config", {
        method: "PUT",
        body: JSON.stringify({
          delivery_enabled: delEnabled,
          delivery_mode: delMode,
          min_order_inr: Number(delMinOrder),
          default_eta_label: delEta,
          serviceable_pincodes: parsePincodes(delPincodes),
          excluded_pincodes: parsePincodes(delExcluded),
        }),
      });
      showToast("Delivery coverage settings saved!");
      refreshAll();
    } catch (err: any) {
      showToast(err?.message || "Could not save delivery settings");
    } finally {
      setSavingDelConfig(false);
    }
  };

  if (!isAllowed) {
    return (
      <div className="flex min-h-screen items-center justify-center p-6">
        <div className="pb-card w-full max-w-md p-8">
          <div className="text-center">
            <Image src="/images/uyimo-logo.webp" alt="UYIMO — Care, Shop, Love" width={96} height={96} priority className="mx-auto rounded-full object-contain" />
            <h1 className="mt-3 text-2xl font-extrabold">Uyimo Shop Portal</h1>
            <p className="mt-1.5 text-xs" style={{ color: "var(--pb-on-surface-muted)" }}>
              Standalone Seller Web App &middot; Set your own store prices, manage stock, fulfill COD orders &amp; distance slabs.
            </p>
          </div>

          <div className="mt-5 grid grid-cols-2 gap-1 rounded-xl border p-1" style={{ borderColor: "var(--pb-border)", backgroundColor: "var(--pb-surface)" }}>
            <ActionButton
              type="button"
              onClick={() => { setAuthMode("login"); setLoginError(""); }}
              className={`rounded-lg py-2 text-xs font-bold transition ${authMode === "login" ? "text-white shadow-sm" : ""}`}
              style={authMode === "login" ? { backgroundColor: "var(--pb-primary)" } : {}}
            >
              Sign In
            </ActionButton>
            <ActionButton
              type="button"
              onClick={() => { setAuthMode("onboard"); setLoginError(""); }}
              className={`rounded-lg py-2 text-xs font-bold transition ${authMode === "onboard" ? "text-white shadow-sm" : ""}`}
              style={authMode === "onboard" ? { backgroundColor: "var(--pb-primary)" } : {}}
            >
              Onboard New Shop
            </ActionButton>
          </div>

          {!user?.needs_shop_onboarding ? (
            <MobileLogin />
          ) : (
            <ActionForm onSubmit={handleOnboardSubmit} className="mt-5 space-y-3 text-left">
              {loginError && (
                <div className="rounded-xl bg-red-50 px-3.5 py-2 text-xs font-semibold text-red-700">{loginError}</div>
              )}
              <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
                <input required value={obShopName} onChange={(e) => setObShopName(e.target.value)} placeholder="Shop / Clinic Name *" className="rounded-xl border px-3 py-2 text-xs outline-none" style={{ borderColor: "var(--pb-border)" }} />
                <input required value={obName} onChange={(e) => setObName(e.target.value)} placeholder="Owner Full Name *" className="rounded-xl border px-3 py-2 text-xs outline-none" style={{ borderColor: "var(--pb-border)" }} />
                <p className="text-xs font-semibold">Verified mobile: {user.phone}</p>
                <input required value={obLocality} onChange={(e) => setObLocality(e.target.value)} placeholder="Madurai Locality *" className="rounded-xl border px-3 py-2 text-xs outline-none" style={{ borderColor: "var(--pb-border)" }} />
              </div>
              <input required value={obAddress} onChange={(e) => setObAddress(e.target.value)} placeholder="Full Shop Street Address *" className="w-full rounded-xl border px-3 py-2 text-xs outline-none" style={{ borderColor: "var(--pb-border)" }} />

              <div className="rounded-xl border p-3 space-y-2" style={{ borderColor: "var(--pb-border)", backgroundColor: "var(--pb-surface)" }}>
                <div className="text-[11px] font-extrabold uppercase tracking-wider" style={{ color: "var(--pb-primary)" }}>
                  What does your shop offer?
                </div>
                <div className="grid grid-cols-2 gap-1.5 text-xs font-semibold">
                  <label className="flex items-center gap-1.5"><input type="checkbox" checked={obCaps.offers_products} onChange={(e) => setObCaps({ ...obCaps, offers_products: e.target.checked })} /> Sell Pet Products</label>
                  <label className="flex items-center gap-1.5"><input type="checkbox" checked={obCaps.offers_grooming} onChange={(e) => setObCaps({ ...obCaps, offers_grooming: e.target.checked })} /> Pet Grooming</label>
                  <label className="flex items-center gap-1.5"><input type="checkbox" checked={obCaps.offers_hostel} onChange={(e) => setObCaps({ ...obCaps, offers_hostel: e.target.checked })} /> Pet Hostel</label>
                  <label className="flex items-center gap-1.5"><input type="checkbox" checked={obCaps.offers_vet} onChange={(e) => setObCaps({ ...obCaps, offers_vet: e.target.checked })} /> Vet Specialist</label>
                  <label className="flex items-center gap-1.5"><input type="checkbox" checked={obCaps.offers_training} onChange={(e) => setObCaps({ ...obCaps, offers_training: e.target.checked })} /> Pet Training</label>
                  <label className="flex items-center gap-1.5"><input type="checkbox" checked={obCaps.offers_mating} onChange={(e) => setObCaps({ ...obCaps, offers_mating: e.target.checked })} /> Mating / Stud Service</label>
                </div>

                {obCaps.offers_vet && (
                  <input
                    value={obCaps.vet_specialization}
                    onChange={(e) => setObCaps({ ...obCaps, vet_specialization: e.target.value })}
                    placeholder="Vet Doctor Name & Specialization (e.g. Dr. Raja, BVSc)"
                    className="w-full rounded-lg border bg-white px-2.5 py-1.5 text-xs outline-none"
                    style={{ borderColor: "var(--pb-border)" }}
                  />
                )}

                {(obCaps.offers_grooming || obCaps.offers_hostel) && (
                  <div className="space-y-1.5 border-t pt-2" style={{ borderColor: "var(--pb-border)" }}>
                    <div className="text-[11px] font-bold">Pickup &amp; Drop (Grooming &amp; Hostel)</div>
                    <div className="flex flex-wrap gap-3 text-xs">
                      {obCaps.offers_grooming && (
                        <label className="flex items-center gap-1.5"><input type="checkbox" checked={obCaps.grooming_pickup_drop} onChange={(e) => setObCaps({ ...obCaps, grooming_pickup_drop: e.target.checked })} /> Grooming Pickup/Drop</label>
                      )}
                      {obCaps.offers_hostel && (
                        <label className="flex items-center gap-1.5"><input type="checkbox" checked={obCaps.hostel_pickup_drop} onChange={(e) => setObCaps({ ...obCaps, hostel_pickup_drop: e.target.checked })} /> Hostel Pickup/Drop</label>
                      )}
                    </div>
                    {(obCaps.grooming_pickup_drop || obCaps.hostel_pickup_drop) && (
                      <input
                        type="number"
                        min="0"
                        value={obCaps.pickup_drop_per_km_inr}
                        onChange={(e) => setObCaps({ ...obCaps, pickup_drop_per_km_inr: e.target.value })}
                        placeholder="Pickup & Drop Charge per km (₹)"
                        className="w-full rounded-lg border bg-white px-2.5 py-1.5 text-xs outline-none"
                        style={{ borderColor: "var(--pb-border)" }}
                      />
                    )}
                  </div>
                )}
              </div>

              <ActionButton disabled={loggingIn} type="submit" className="pb-btn-primary w-full rounded-xl py-2.5 text-sm font-bold">
                {loggingIn ? "Onboarding Shop..." : "Register & Open Shop Portal"}
              </ActionButton>
            </ActionForm>
          )}

          {user?.needs_shop_onboarding && <ActionButton type="button" onClick={logout} className="mt-4 text-xs underline">Use a different mobile number</ActionButton>}
        </div>
      </div>
    );
  }

  const navLinks: { key: ShopTab; label: string; icon: any; badge?: number }[] = [
    { key: "overview", label: "Overview", icon: LayoutDashboard },
    { key: "catalog", label: "Master Catalog & Pricing", icon: Package },
    { key: "inventory", label: "Inventory & Stock", icon: Boxes, badge: dashboard?.metrics?.low_stock_count },
    { key: "orders", label: "COD Orders", icon: ShoppingCart, badge: dashboard?.metrics?.pending_orders },
    {
      key: "my_pets",
      label: "My Pets (Discovery)",
      icon: Film,
      badge:
        (dashboard?.metrics?.new_pet_enquiries || 0) +
        (dashboard?.metrics?.breed_request_updates || 0) +
        (dashboard?.metrics?.pet_review_updates || 0),
    },
    { key: "services", label: "Services & Settings", icon: Sparkles, badge: svcPackages.filter((p) => p.is_active).length },
    { key: "custom", label: "Custom Requests", icon: FilePlus2, badge: dashboard?.metrics?.pending_custom_requests },
    { key: "brand", label: "My Brand", icon: Palette },
    { key: "offers", label: "Offers & Coupons", icon: BadgePercent },
    { key: "delivery", label: "Delivery Charges (km)", icon: Truck },
  ];

  return (
    <div className="min-h-screen flex flex-col lg:flex-row">
      {/* Left Sidebar */}
      <aside className="w-full shrink-0 border-b bg-white lg:w-64 lg:border-b-0 lg:border-r" style={{ borderColor: "var(--pb-border)" }}>
        <div className="flex items-center justify-between border-b p-4 lg:p-5" style={{ borderColor: "var(--pb-border)" }}>
          <div className="flex min-w-0 items-center gap-2.5">
            <Image src="/images/uyimo-logo.webp" alt="UYIMO — Care, Shop, Love" width={56} height={56} priority className="shrink-0 rounded-full object-contain" />
            <div className="min-w-0">
              <div className="truncate font-extrabold" style={{ color: "var(--pb-primary)" }}>
                {dashboard?.shop?.name || "Shop Portal"}
              </div>
              <div className="mt-0.5 text-[11px] font-semibold uppercase tracking-wider" style={{ color: "var(--pb-secondary)" }}>
                Shop Owner Portal
              </div>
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
            <ActionButton onClick={() => setTab("custom")} className="rounded-xl border bg-white px-3.5 py-2 text-xs font-bold" style={{ borderColor: "var(--pb-border)" }}>
              + Submit Missing Product
            </ActionButton>
            <ActionButton onClick={() => setTab("catalog")} className="pb-btn-primary rounded-xl px-3.5 py-2 text-xs font-bold">
              + Set Price From Master Catalog
            </ActionButton>
          </div>
        </div>

        {loading ? (
          <div className="h-64 animate-pulse rounded-2xl bg-neutral-200/70" />
        ) : (
          <>
            {tabLoading && (
              <div className="mb-4 h-1.5 w-full animate-pulse rounded-full" style={{ backgroundColor: "var(--pb-primary-soft)" }} />
            )}
            {/* OVERVIEW TAB */}
            {tab === "overview" && (
              <div className="space-y-6">
                {dashboard?.shop?.subdomain_status !== "approved" && (
                  <div className="pb-card flex flex-wrap items-center justify-between gap-3 p-5" style={{ background: "linear-gradient(100deg, var(--pb-primary) 0%, var(--pb-secondary) 130%)", color: "#fff" }}>
                    <div className="flex items-center gap-3">
                      <Globe size={26} className="shrink-0" />
                      <div>
                        <div className="text-sm font-extrabold">Put your name on it — get your own shop site</div>
                        <div className="mt-0.5 text-xs opacity-90">
                          {dashboard?.shop?.subdomain_status === "pending"
                            ? `${dashboard.shop.subdomain}.uyimo.in is under review`
                            : dashboard?.shop?.subdomain_status === "rejected"
                            ? "Your last site request wasn't approved — pick a new name"
                            : "yourname.uyimo.in with your logo — customers see only your products"}
                        </div>
                      </div>
                    </div>
                    <ActionButton type="button" onClick={() => setTab("brand")}
                      className="rounded-full bg-white px-4 py-2 text-xs font-extrabold" style={{ color: "var(--pb-primary)" }}>
                      {dashboard?.shop?.subdomain_status === "pending" ? "View request" : "Create my brand site"}
                    </ActionButton>
                  </div>
                )}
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

                {(() => {
                  const m = dashboard?.metrics || {};
                  const parts: string[] = [];
                  if (m.new_pet_enquiries) parts.push(`${m.new_pet_enquiries} new pet enquir${m.new_pet_enquiries === 1 ? "y" : "ies"} waiting`);
                  if (m.breed_request_updates) parts.push(`${m.breed_request_updates} breed request update${m.breed_request_updates === 1 ? "" : "s"}`);
                  if (m.pet_review_updates) parts.push(`${m.pet_review_updates} pet listing review update${m.pet_review_updates === 1 ? "" : "s"}`);
                  if (!parts.length) return null;
                  return (
                    <div
                      className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border p-4"
                      style={{ backgroundColor: "var(--pb-warning-soft)", borderColor: "#FCD34D" }}
                    >
                      <div className="flex items-center gap-2.5 text-sm font-bold" style={{ color: "var(--pb-warning)" }}>
                        <MessageSquare className="h-5 w-5 shrink-0" />
                        <span>{parts.join(" · ")}</span>
                      </div>
                      <ActionButton
                        onClick={() => setTab("my_pets")}
                        className="rounded-xl bg-amber-600 px-3.5 py-1.5 text-xs font-bold text-white hover:bg-amber-700"
                      >
                        Open My Pets
                      </ActionButton>
                    </div>
                  );
                })()}

                <div className="pb-card overflow-hidden">
                  <div className="flex items-center justify-between border-b px-5 py-4" style={{ borderColor: "var(--pb-border)" }}>
                    <div className="flex items-center gap-2 font-bold">
                      <AlertTriangle className="h-4 w-4 text-amber-600" />
                      Low-Stock Items
                    </div>
                    <ActionButton onClick={() => setTab("inventory")} className="text-xs font-bold hover:underline" style={{ color: "var(--pb-primary)" }}>
                      Manage all inventory &rarr;
                    </ActionButton>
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
                              <ActionButton onClick={() => adjustStock(l.id, 10)} className="pb-btn-primary rounded-lg px-3 py-1.5 text-xs font-bold">
                                +10 Units
                              </ActionButton>
                              <ActionButton onClick={() => openModalFromListing(l)} className="rounded-lg border px-3 py-1.5 text-xs font-bold hover:bg-neutral-50" style={{ borderColor: "var(--pb-border)" }}>
                                Edit Price
                              </ActionButton>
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
                    <h2 className="font-bold">Centrally Managed Master Catalog ({masterTotal} variants)</h2>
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
                <div className="flex flex-wrap items-center gap-1.5 border-b px-5 py-3" style={{ borderColor: "var(--pb-border)" }}>
                  <span className="mr-1 text-[11px] font-bold uppercase tracking-wider" style={{ color: "var(--pb-on-surface-muted)" }}>
                    Pet:
                  </span>
                  <ActionButton
                    onClick={() => selectMasterPet(null)}
                    className="rounded-full border px-3 py-1 text-xs font-bold transition"
                    style={
                      masterPetId === null
                        ? { backgroundColor: "var(--pb-primary)", color: "#fff", borderColor: "var(--pb-primary)" }
                        : { backgroundColor: "#fff", borderColor: "var(--pb-border)", color: "var(--pb-on-surface)" }
                    }
                  >
                    All Pets
                  </ActionButton>
                  {(masterFilters.pet_types || []).map((pt: any) => (
                    <ActionButton
                      key={pt.id}
                      onClick={() => selectMasterPet(pt.id)}
                      className="rounded-full border px-3 py-1 text-xs font-bold transition"
                      style={
                        masterPetId === pt.id
                          ? { backgroundColor: "var(--pb-primary)", color: "#fff", borderColor: "var(--pb-primary)" }
                          : { backgroundColor: "#fff", borderColor: "var(--pb-border)", color: "var(--pb-on-surface)" }
                      }
                    >
                      {pt.name}
                    </ActionButton>
                  ))}
                </div>
                <div className="flex flex-wrap items-center gap-2 border-b px-5 py-3" style={{ borderColor: "var(--pb-border)" }}>
                  <select
                    value={masterCatId ?? ""}
                    onChange={(e) => selectMasterCat(e.target.value ? Number(e.target.value) : null)}
                    className="rounded-lg border bg-white px-2.5 py-1.5 text-xs font-semibold"
                    style={{ borderColor: "var(--pb-border)" }}
                  >
                    <option value="">All Categories</option>
                    {(masterFilters.categories || [])
                      .filter((c: any) => !masterPetId || c.pet_type_id === masterPetId)
                      .map((c: any) => (
                        <option key={c.id} value={c.id}>{c.name}</option>
                      ))}
                  </select>
                  <select
                    value={masterBrandId ?? ""}
                    onChange={(e) => selectMasterBrand(e.target.value ? Number(e.target.value) : null)}
                    className="rounded-lg border bg-white px-2.5 py-1.5 text-xs font-semibold"
                    style={{ borderColor: "var(--pb-border)" }}
                  >
                    <option value="">All Brands</option>
                    {(masterFilters.brands || []).map((b: any) => (
                      <option key={b.id} value={b.id}>{b.name}</option>
                    ))}
                  </select>
                  <select
                    value={masterListed}
                    onChange={(e) => selectMasterListed(e.target.value)}
                    className="rounded-lg border bg-white px-2.5 py-1.5 text-xs font-semibold"
                    style={{ borderColor: "var(--pb-border)" }}
                  >
                    <option value="all">All Variants</option>
                    <option value="listed">Listed in My Shop</option>
                    <option value="not_listed">Not Listed Yet</option>
                    <option value="paused">Paused Listings</option>
                  </select>
                  {(masterQ || masterPetId || masterCatId || masterBrandId || masterListed !== "all") && (
                    <ActionButton
                      onClick={clearMasterFilters}
                      className="inline-flex items-center gap-1 rounded-lg border px-2.5 py-1.5 text-xs font-bold text-red-600 hover:bg-red-50"
                      style={{ borderColor: "var(--pb-border)" }}
                    >
                      <XCircle className="h-3.5 w-3.5" /> Clear Filters
                    </ActionButton>
                  )}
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
                      {masterVariants.length === 0 && (
                        <tr>
                          <td colSpan={5} className="px-5 py-10 text-center text-sm" style={{ color: "var(--pb-on-surface-muted)" }}>
                            No master catalog variants match the current filters.
                          </td>
                        </tr>
                      )}
                      {masterVariants.map((v) => (
                        <tr key={v.variant_id}>
                          <td className="px-5 py-3.5">
                            <button
                              type="button"
                              onClick={() => openProductDetail(v.product_id)}
                              className="flex items-center gap-3 text-left"
                              title="View product details & all variants"
                            >
                              {v.image_url ? (
                                <img src={v.image_url} alt={v.product_name} className="h-10 w-10 rounded-lg border bg-white object-contain" style={{ borderColor: "var(--pb-border)" }} />
                              ) : (
                                <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg border bg-neutral-50 text-neutral-300" style={{ borderColor: "var(--pb-border)" }}>
                                  <Package className="h-4 w-4" />
                                </div>
                              )}
                              <div>
                                <div className="font-bold underline-offset-2 hover:underline">{v.product_name}</div>
                                <div className="text-xs" style={{ color: "var(--pb-on-surface-muted)" }}>
                                  {v.brand_name} &middot; {v.pet_type_name} &middot; {v.variant_label}
                                </div>
                              </div>
                            </button>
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
                            <ActionButton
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
                            </ActionButton>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
                <Pager page={masterPage} pageSize={PAGE_SIZES.master} total={masterTotal} onPage={goMasterPage} />
              </div>
            )}

            {/* INVENTORY & STOCK */}
            {tab === "inventory" && (
              <div className="space-y-6">
                <div className="pb-card overflow-hidden">
                  <div className="flex flex-wrap items-center justify-between gap-3 border-b px-5 py-4" style={{ borderColor: "var(--pb-border)" }}>
                    <div className="font-bold">Your Store Listings ({listingsTotal})</div>
                    <div className="flex items-center rounded-xl border bg-white px-3 py-1.5" style={{ borderColor: "var(--pb-border)" }}>
                      <Search className="mr-2 h-4 w-4 opacity-50" />
                      <input
                        value={invQ}
                        onChange={(e) => searchListings(e.target.value)}
                        placeholder="Search your listings..."
                        className="text-sm outline-none"
                      />
                    </div>
                  </div>
                  <div className="flex flex-wrap items-center gap-1.5 border-b px-5 py-3" style={{ borderColor: "var(--pb-border)" }}>
                    <span className="mr-1 text-[11px] font-bold uppercase tracking-wider" style={{ color: "var(--pb-on-surface-muted)" }}>
                      Pet:
                    </span>
                    <ActionButton
                      onClick={() => selectInvPet(null)}
                      className="rounded-full border px-3 py-1 text-xs font-bold transition"
                      style={
                        invPetId === null
                          ? { backgroundColor: "var(--pb-primary)", color: "#fff", borderColor: "var(--pb-primary)" }
                          : { backgroundColor: "#fff", borderColor: "var(--pb-border)", color: "var(--pb-on-surface)" }
                      }
                    >
                      All Pets
                    </ActionButton>
                    {(masterFilters.pet_types || []).map((pt: any) => (
                      <ActionButton
                        key={pt.id}
                        onClick={() => selectInvPet(pt.id)}
                        className="rounded-full border px-3 py-1 text-xs font-bold transition"
                        style={
                          invPetId === pt.id
                            ? { backgroundColor: "var(--pb-primary)", color: "#fff", borderColor: "var(--pb-primary)" }
                            : { backgroundColor: "#fff", borderColor: "var(--pb-border)", color: "var(--pb-on-surface)" }
                        }
                      >
                        {pt.name}
                      </ActionButton>
                    ))}
                  </div>
                  <div className="flex flex-wrap items-center gap-2 border-b px-5 py-3" style={{ borderColor: "var(--pb-border)" }}>
                    <select
                      value={invCatId ?? ""}
                      onChange={(e) => selectInvCat(e.target.value ? Number(e.target.value) : null)}
                      className="rounded-lg border bg-white px-2.5 py-1.5 text-xs font-semibold"
                      style={{ borderColor: "var(--pb-border)" }}
                    >
                      <option value="">All Categories</option>
                      {(masterFilters.categories || [])
                        .filter((c: any) => !invPetId || c.pet_type_id === invPetId)
                        .map((c: any) => (
                          <option key={c.id} value={c.id}>{c.name}</option>
                        ))}
                    </select>
                    <select
                      value={invBrandId ?? ""}
                      onChange={(e) => selectInvBrand(e.target.value ? Number(e.target.value) : null)}
                      className="rounded-lg border bg-white px-2.5 py-1.5 text-xs font-semibold"
                      style={{ borderColor: "var(--pb-border)" }}
                    >
                      <option value="">All Brands</option>
                      {(masterFilters.brands || []).map((b: any) => (
                        <option key={b.id} value={b.id}>{b.name}</option>
                      ))}
                    </select>
                    <select
                      value={invAvail}
                      onChange={(e) => selectInvAvail(e.target.value)}
                      className="rounded-lg border bg-white px-2.5 py-1.5 text-xs font-semibold"
                      style={{ borderColor: "var(--pb-border)" }}
                    >
                      <option value="all">All Listings</option>
                      <option value="in">In Stock</option>
                      <option value="low">Low Stock</option>
                      <option value="out">Out of Stock</option>
                      <option value="paused">Paused</option>
                    </select>
                    <select
                      value={invSort}
                      onChange={(e) => selectInvSort(e.target.value)}
                      className="rounded-lg border bg-white px-2.5 py-1.5 text-xs font-semibold"
                      style={{ borderColor: "var(--pb-border)" }}
                    >
                      <option value="low_stock">Low Stock First</option>
                      <option value="name">Name A-Z</option>
                      <option value="qty">Stock: Low to High</option>
                      <option value="price">Price: Low to High</option>
                      <option value="updated">Recently Updated</option>
                    </select>
                    {(invQ || invPetId || invCatId || invBrandId || invAvail !== "all" || invSort !== "low_stock") && (
                      <ActionButton
                        onClick={clearInvFilters}
                        className="inline-flex items-center gap-1 rounded-lg border px-2.5 py-1.5 text-xs font-bold text-red-600 hover:bg-red-50"
                        style={{ borderColor: "var(--pb-border)" }}
                      >
                        <XCircle className="h-3.5 w-3.5" /> Clear Filters
                      </ActionButton>
                    )}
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
                        {listings.length === 0 && (
                          <tr>
                            <td colSpan={4} className="px-5 py-10 text-center text-sm" style={{ color: "var(--pb-on-surface-muted)" }}>
                              No listings match the current filters.
                            </td>
                          </tr>
                        )}
                        {listings.map((l) => (
                          <tr key={l.id}>
                            <td className="px-5 py-3.5">
                              <button
                                type="button"
                                onClick={() => openProductDetail(l.product_id)}
                                className="flex items-center gap-3 text-left"
                                title="View product details & all variants"
                              >
                                {l.image_url ? (
                                  <img src={l.image_url} alt={l.product_name} className="h-10 w-10 rounded-lg border bg-white object-contain" style={{ borderColor: "var(--pb-border)" }} />
                                ) : (
                                  <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg border bg-neutral-50 text-neutral-300" style={{ borderColor: "var(--pb-border)" }}>
                                    <Package className="h-4 w-4" />
                                  </div>
                                )}
                                <div>
                                  <div className="font-bold underline-offset-2 hover:underline">
                                    {l.product_name}
                                    {l.is_active === false && (
                                      <span className="ml-2 rounded bg-neutral-200 px-1.5 py-0.5 text-[10px] font-bold uppercase text-neutral-600">
                                        Paused
                                      </span>
                                    )}
                                  </div>
                                  <div className="text-xs" style={{ color: "var(--pb-on-surface-muted)" }}>
                                    {l.brand_name} &middot; {l.category_name} &middot; {l.variant_label} &middot; {l.sku}
                                  </div>
                                </div>
                              </button>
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
                                <ActionButton
                                  onClick={() => adjustStock(l.id, -1)}
                                  className="rounded-lg border px-2.5 py-1 text-xs font-bold hover:bg-neutral-50"
                                  style={{ borderColor: "var(--pb-border)" }}
                                  title="Decrease stock by 1"
                                >
                                  -1
                                </ActionButton>
                                <ActionButton
                                  onClick={() => adjustStock(l.id, 1)}
                                  className="pb-btn-primary rounded-lg px-2.5 py-1 text-xs font-bold"
                                  title="Increase stock by 1"
                                >
                                  +1
                                </ActionButton>
                                <ActionButton
                                  onClick={() => adjustStock(l.id, 5)}
                                  className="rounded-lg border px-2.5 py-1 text-xs font-bold hover:bg-neutral-50"
                                  style={{ borderColor: "var(--pb-border)" }}
                                  title="Quick restock +5"
                                >
                                  +5
                                </ActionButton>
                                <ActionButton
                                  onClick={() => openModalFromListing(l)}
                                  className="inline-flex items-center gap-1 rounded-lg border bg-white px-2.5 py-1 text-xs font-bold hover:bg-neutral-50"
                                  style={{ borderColor: "var(--pb-primary)", color: "var(--pb-primary)" }}
                                >
                                  <Pencil className="h-3 w-3" /> Update Listing
                                </ActionButton>
                              </div>
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                  <Pager page={listingsPage} pageSize={PAGE_SIZES.listings} total={listingsTotal} onPage={goListingsPage} />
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
              const counts: Record<string, number> = {
                ...orderCounts,
                all: Object.values(orderCounts).reduce((a, b) => a + b, 0),
              };
              const filterTabs = [
                { key: "all", label: "All Orders" },
                { key: "placed", label: "New / Placed" },
                { key: "confirmed", label: "Confirmed" },
                { key: "packed", label: "Packed" },
                { key: "out_for_delivery", label: "Out for Delivery" },
                { key: "delivered", label: "Delivered" },
                { key: "cancelled", label: "Cancelled" },
              ];
              const filteredOrders = orders;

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
                      <ActionButton
                        onClick={() => changeOrderFilter("placed")}
                        className="rounded-xl bg-amber-600 px-3.5 py-1.5 text-xs font-bold text-white hover:bg-amber-700"
                      >
                        View New Orders
                      </ActionButton>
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
                            <ActionButton
                              key={ft.key}
                              onClick={() => changeOrderFilter(ft.key)}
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
                            </ActionButton>
                          );
                        })}
                      </div>

                      <div className="flex items-center gap-2">
                        <div className="flex items-center rounded-xl border bg-white px-3 py-1.5" style={{ borderColor: "var(--pb-border)" }}>
                          <Search className="mr-2 h-3.5 w-3.5 opacity-50" />
                          <input
                            value={orderSearch}
                            onChange={(e) => changeOrderSearch(e.target.value)}
                            placeholder="Order #, customer, phone..."
                            className="w-44 text-xs outline-none"
                          />
                        </div>
                        <ActionButton
                          onClick={refreshAll}
                          className="inline-flex items-center gap-1 rounded-xl border bg-white px-3 py-1.5 text-xs font-bold hover:bg-neutral-50"
                          style={{ borderColor: "var(--pb-border)" }}
                        >
                          <RefreshCw className="h-3.5 w-3.5" /> Refresh
                        </ActionButton>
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
                      const items: ShopOrderItem[] = o.items;
                      const canCancelItem = o.payment_method === "COD" && ["placed", "confirmed", "packed"].includes(o.status);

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
                                <a href={`tel:${o.customer_phone}`} className="inline-flex items-center gap-1 hover:underline">
                                  <Phone className="h-3 w-3" /> {o.customer_phone}
                                </a>
                                <span className="inline-flex items-center gap-1">
                                  <MapPin className="h-3 w-3" /> {o.delivery_address}, {o.delivery_locality}
                                  {o.delivery_pincode ? ` - ${o.delivery_pincode}` : ""} ({o.distance_km} km)
                                </span>
                                {Number(o.delivery_change_count || 0) > 0 && (
                                  <span
                                    className="inline-flex items-center rounded-full px-2 py-0.5 text-[10px] font-bold"
                                    style={{ backgroundColor: "var(--pb-warning-soft)", color: "var(--pb-warning)" }}
                                  >
                                    Customer updated delivery address
                                  </span>
                                )}
                              </div>
                              <div className="mt-2 flex flex-wrap items-center gap-2">
                                <a
                                  href={orderMapUrl(o)}
                                  target="_blank"
                                  rel="noreferrer"
                                  className="inline-flex items-center gap-1.5 rounded-xl border bg-white px-3 py-1.5 text-xs font-bold hover:bg-neutral-50"
                                  style={{ borderColor: "var(--pb-border)", color: "var(--pb-primary)" }}
                                >
                                  <Navigation className="h-3.5 w-3.5" />
                                  {o.delivery_lat != null && o.delivery_lng != null ? "Delivery pin on map" : "Locate address on map"}
                                </a>
                                <ActionButton
                                  onClick={() => shareOrder(o)}
                                  className="inline-flex items-center gap-1.5 rounded-xl border bg-white px-3 py-1.5 text-xs font-bold hover:bg-neutral-50"
                                  style={{ borderColor: "var(--pb-border)" }}
                                >
                                  <Share2 className="h-3.5 w-3.5" /> Share with team
                                </ActionButton>
                                {o.delivery_lat != null && o.delivery_lng != null && (
                                  <ActionButton
                                    onClick={() => setMapOpenFor(mapOpenFor === o.id ? null : o.id)}
                                    className="inline-flex items-center gap-1.5 rounded-xl border bg-white px-3 py-1.5 text-xs font-bold hover:bg-neutral-50"
                                    style={{ borderColor: "var(--pb-border)" }}
                                  >
                                    <Map className="h-3.5 w-3.5" /> {mapOpenFor === o.id ? "Hide pin" : "View pin"}
                                  </ActionButton>
                                )}
                                <ActionButton
                                  onClick={() => setWaFor(waFor === o.id ? null : o.id)}
                                  className="inline-flex items-center gap-1.5 rounded-xl border bg-white px-3 py-1.5 text-xs font-bold hover:bg-neutral-50"
                                  style={{ borderColor: "var(--pb-border)" }}
                                >
                                  <MessageSquare className="h-3.5 w-3.5" /> WhatsApp
                                </ActionButton>
                              </div>
                              {waFor === o.id && (
                                <ActionForm
                                  onSubmit={async (e) => {
                                    e.preventDefault();
                                    sendWhatsApp(o);
                                  }}
                                  className="mt-2 flex flex-wrap items-center gap-2"
                                >
                                  <input
                                    value={waNumber}
                                    onChange={(e) => setWaNumber(e.target.value)}
                                    placeholder="Driver WhatsApp no. e.g. 919842100001"
                                    className="w-64 rounded-xl border bg-white px-3 py-1.5 text-xs outline-none"
                                    style={{ borderColor: "var(--pb-border)" }}
                                  />
                                  <ActionButton type="submit" className="pb-btn-primary rounded-xl px-3 py-1.5 text-xs font-bold">
                                    Send location
                                  </ActionButton>
                                </ActionForm>
                              )}
                              {mapOpenFor === o.id && o.delivery_lat != null && o.delivery_lng != null && (
                                <div className="mt-2 w-full max-w-md">
                                  <OrderMapPreview
                                    delivery={{
                                      lat: Number(o.delivery_lat),
                                      lng: Number(o.delivery_lng),
                                      label: `${o.delivery_address}, ${o.delivery_locality}`,
                                    }}
                                    shop={
                                      dashboard?.shop?.latitude != null && dashboard?.shop?.longitude != null
                                        ? {
                                            lat: Number(dashboard.shop.latitude),
                                            lng: Number(dashboard.shop.longitude),
                                            label: dashboard.shop.name || "Shop",
                                          }
                                        : null
                                    }
                                  />
                                </div>
                              )}
                            </div>

                            <div className="flex flex-col items-end gap-2">
                              <div className="rounded-xl px-3.5 py-1.5 text-right" style={{ backgroundColor: "var(--pb-surface)" }}>
                                <div className="text-[10px] font-bold uppercase tracking-wider opacity-65">
                                  {o.status === "delivered" ? "COD Collected" : "COD Cash to Collect"}
                                </div>
                                <div className="text-lg font-extrabold" style={{ color: "var(--pb-primary)" }}>
                                  {formatINR(o.total_inr, 2)}
                                </div>
                              </div>

                              {/* Guided 1-Click Next-Step CTA */}
                              <div className="flex flex-wrap items-center gap-2">
                                {nextAction && (
                                  <ActionButton
                                    disabled={isBusy}
                                    onClick={() => updateOrderStatus(o.id, nextAction.next, o.item_cancellation_version)}
                                    className="pb-btn-primary inline-flex items-center gap-1.5 rounded-xl px-4 py-2 text-xs font-bold shadow-sm"
                                  >
                                    {isBusy ? "Updating..." : nextAction.label}
                                    <ArrowRight className="h-3.5 w-3.5" />
                                  </ActionButton>
                                )}
                                {o.status !== "delivered" && !isCancelled && (
                                  <ActionButton
                                    disabled={isBusy}
                                    onClick={() => updateOrderStatus(o.id, "cancelled", o.item_cancellation_version)}
                                    className="inline-flex items-center gap-1 rounded-xl border bg-white px-3 py-2 text-xs font-bold text-red-600 hover:bg-red-50"
                                    style={{ borderColor: "var(--pb-border)" }}
                                  >
                                    <XCircle className="h-3.5 w-3.5" /> Cancel
                                  </ActionButton>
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
                              {items.map((it) => (
                                <div key={it.id} className="flex flex-wrap items-start justify-between gap-2">
                                  <div>
                                    <strong>{it.product_name}</strong> ({it.variant_label}) · {it.quantity} ordered
                                    {it.cancelled_quantity > 0 && (
                                      <p className="mt-1 font-semibold text-amber-800">
                                        {it.cancelled_quantity} cancelled (unavailable) · {it.remaining_quantity} remaining
                                      </p>
                                    )}
                                    {canCancelItem && it.remaining_quantity > 0 && (
                                      <ActionButton
                                        type="button"
                                        disabled={isBusy}
                                        onClick={() => setUnavailableItem({
                                          orderId: o.id,
                                          itemId: it.id,
                                          productName: it.product_name,
                                          variantLabel: it.variant_label,
                                          remainingQuantity: it.remaining_quantity,
                                          orderRemainingQuantity: items.reduce((sum, item) => sum + item.remaining_quantity, 0),
                                          unitPrice: Number(it.unit_price_inr),
                                          orderTotal: Number(o.total_inr),
                                          deliveryCharge: Number(o.delivery_charge_inr),
                                          version: o.item_cancellation_version,
                                        })}
                                        className="mt-1 rounded-md px-2 py-1 font-bold text-red-700 hover:bg-red-50 disabled:opacity-50"
                                      >
                                        Cancel unavailable item
                                      </ActionButton>
                                    )}
                                  </div>
                                  <span className="font-bold">{formatINR(it.remaining_line_total_inr, 2)}</span>
                                </div>
                              ))}
                              <div className="flex items-center justify-between border-t pt-2 opacity-75" style={{ borderColor: "var(--pb-border)" }}>
                                <span>Delivery Charge ({o.distance_km} km)</span>
                                <span className="font-semibold">
                                  {Number(o.delivery_charge_inr) === 0 ? "FREE" : formatINR(o.delivery_charge_inr, 2)}
                                </span>
                              </div>
                            </div>
                          </div>
                        </div>
                      );
                    })
                  )}

                  {unavailableItem && (
                    <UnavailableItemDialog
                      target={unavailableItem}
                      busy={updatingOrderId === unavailableItem.orderId}
                      onDismiss={() => setUnavailableItem(null)}
                      onConfirm={(quantity) => cancelUnavailableItem(unavailableItem, quantity)}
                    />
                  )}
                  {ordersTotal > PAGE_SIZES.orders && (
                    <div className="pb-card overflow-hidden">
                      <Pager page={ordersPage} pageSize={PAGE_SIZES.orders} total={ordersTotal} onPage={goOrdersPage} />
                    </div>
                  )}
                </div>
              );
            })()}

            {/* CUSTOM PRODUCT REQUESTS */}
            {tab === "brand" && <BrandSiteTab />}

            {tab === "offers" && <CouponsTab />}

            {tab === "custom" && (
              <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
                <ActionForm onSubmit={submitCustomProduct} className="pb-card space-y-3.5 p-6 lg:col-span-5">
                  <h2 className="text-base font-extrabold">Submit Missing Product</h2>
                  <p className="text-xs" style={{ color: "var(--pb-on-surface-muted)" }}>
                    Submissions are auto-approved — a master product is created and the variant goes live in your inventory instantly.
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
                  <ActionButton type="submit" className="pb-btn-primary w-full rounded-xl py-2.5 text-sm font-bold">
                    Submit &amp; Publish
                  </ActionButton>
                </ActionForm>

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
              <div className="max-w-3xl space-y-6">
              <ActionForm onSubmit={saveDeliveryConfig} className="pb-card space-y-5 p-6">
                <div className="flex items-start justify-between gap-4">
                  <div>
                    <h2 className="text-lg font-extrabold">Delivery Coverage</h2>
                    <p className="mt-1 text-xs" style={{ color: "var(--pb-on-surface-muted)" }}>
                      Control whether you deliver, how coverage is decided (radius, pincode, or both), minimum order, and excluded areas.
                    </p>
                  </div>
                  <label className="flex cursor-pointer items-center gap-2 text-xs font-bold">
                    <input
                      type="checkbox"
                      checked={delEnabled}
                      onChange={(e) => setDelEnabled(e.target.checked)}
                      className="h-4 w-4 accent-[var(--pb-primary)]"
                    />
                    Delivery {delEnabled ? "Enabled" : "Disabled"}
                  </label>
                </div>

                <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
                  <div>
                    <label className="mb-1 block text-xs font-bold">Coverage Method</label>
                    <select
                      value={delMode}
                      onChange={(e) => setDelMode(e.target.value as any)}
                      className="w-full rounded-xl border bg-white px-3.5 py-2 text-sm"
                      style={{ borderColor: "var(--pb-border)" }}
                    >
                      <option value="radius">Radius only (km)</option>
                      <option value="pincode">Pincode only</option>
                      <option value="both">Radius OR Pincode</option>
                    </select>
                  </div>
                  <div>
                    <label className="mb-1 block text-xs font-bold">Minimum Order (INR, 0 = none)</label>
                    <input type="number" min={0} value={delMinOrder} onChange={(e) => setDelMinOrder(Number(e.target.value))} className="w-full rounded-xl border px-3.5 py-2 text-sm" style={{ borderColor: "var(--pb-border)" }} />
                  </div>
                  <div>
                    <label className="mb-1 block text-xs font-bold">Default ETA Label</label>
                    <input value={delEta} onChange={(e) => setDelEta(e.target.value)} className="w-full rounded-xl border px-3.5 py-2 text-sm" style={{ borderColor: "var(--pb-border)" }} />
                  </div>
                </div>

                {(delMode === "pincode" || delMode === "both") && (
                  <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                    <div>
                      <label className="mb-1 block text-xs font-bold">Serviceable Pincodes (comma separated)</label>
                      <textarea
                        rows={2}
                        value={delPincodes}
                        onChange={(e) => setDelPincodes(e.target.value)}
                        placeholder="625020, 625002, 625001"
                        className="w-full rounded-xl border bg-white px-3.5 py-2 text-sm"
                        style={{ borderColor: "var(--pb-border)" }}
                      />
                    </div>
                    <div>
                      <label className="mb-1 block text-xs font-bold">Excluded Pincodes (never deliver)</label>
                      <textarea
                        rows={2}
                        value={delExcluded}
                        onChange={(e) => setDelExcluded(e.target.value)}
                        placeholder="625999"
                        className="w-full rounded-xl border bg-white px-3.5 py-2 text-sm"
                        style={{ borderColor: "var(--pb-border)" }}
                      />
                    </div>
                  </div>
                )}
                {delMode === "radius" && (
                  <div>
                    <label className="mb-1 block text-xs font-bold">Excluded Pincodes (optional)</label>
                    <input
                      value={delExcluded}
                      onChange={(e) => setDelExcluded(e.target.value)}
                      placeholder="Pincodes to block even inside radius"
                      className="w-full rounded-xl border bg-white px-3.5 py-2 text-sm"
                      style={{ borderColor: "var(--pb-border)" }}
                    />
                  </div>
                )}

                <ActionButton type="submit" disabled={savingDelConfig} className="pb-btn-primary rounded-xl px-6 py-2.5 text-sm font-bold">
                  {savingDelConfig ? "Saving..." : "Save Coverage Settings"}
                </ActionButton>
              </ActionForm>

              <ActionForm onSubmit={saveDeliverySlabs} className="pb-card space-y-5 p-6">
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
                    <ActionButton
                      type="button"
                      onClick={() => setSlabs([...slabs, { min_km: 0, max_km: 5, charge_inr: 30, estimated_time_label: "2–3 hrs" }])}
                      className="inline-flex items-center gap-1 text-xs font-bold"
                      style={{ color: "var(--pb-primary)" }}
                    >
                      <Plus className="h-3.5 w-3.5" /> Add Slab
                    </ActionButton>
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

                <ActionButton type="submit" className="pb-btn-primary rounded-xl px-6 py-2.5 text-sm font-bold">
                  Save Delivery Rules
                </ActionButton>
              </ActionForm>
              </div>
            )}

            {/* SERVICES, CAPABILITIES, VARIANTS & PICKUP/DROP SETTINGS */}
            {tab === "my_pets" && <ShopPetDiscoveryTab onToast={showToast} refreshSignal={petRefreshTick} />}

            {tab === "services" && (
              <div className="space-y-6">
                {/* Capabilities & Pickup/Drop Settings */}
                <ActionForm onSubmit={saveServiceSettings} className="pb-card max-w-3xl space-y-5 p-6">
                  <div>
                    <h2 className="text-base font-extrabold">Shop Business Capabilities &amp; Pickup / Drop Settings</h2>
                    <p className="mt-1 text-xs" style={{ color: "var(--pb-on-surface-muted)" }}>
                      Only enabled capabilities appear to Madurai customers on the Storefront Services directory — no dummy listings. Update anytime.
                    </p>
                  </div>

                  <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
                    {[
                      { key: "offers_products", label: "Selling Pet Products" },
                      { key: "offers_grooming", label: "Pet Grooming Studio" },
                      { key: "offers_hostel", label: "Pet Hostel / Boarding" },
                      { key: "offers_vet", label: "Vet Specialist / Clinic" },
                      { key: "offers_training", label: "Pet Training" },
                      { key: "offers_mating", label: "Mating / Stud Services" },
                    ].map((cap) => (
                      <label
                        key={cap.key}
                        className="flex cursor-pointer items-center justify-between rounded-xl border px-3.5 py-3 text-xs font-bold"
                        style={{
                          borderColor: (svcSettings as any)[cap.key] ? "var(--pb-primary)" : "var(--pb-border)",
                          backgroundColor: (svcSettings as any)[cap.key] ? "var(--pb-primary-soft)" : "white",
                        }}
                      >
                        <span>{cap.label}</span>
                        <input
                          type="checkbox"
                          checked={Boolean((svcSettings as any)[cap.key])}
                          onChange={(e) => setSvcSettings({ ...svcSettings, [cap.key]: e.target.checked })}
                          className="h-4 w-4 accent-[var(--pb-primary)]"
                        />
                      </label>
                    ))}
                  </div>

                  {svcSettings.offers_vet && (
                    <div>
                      <label className="mb-1 block text-xs font-bold">Vet Specialist Name &amp; Qualifications</label>
                      <input
                        value={svcSettings.vet_specialization}
                        onChange={(e) => setSvcSettings({ ...svcSettings, vet_specialization: e.target.value })}
                        placeholder="e.g. Dr. Karthik Raja (BVSc & AH) — General Medicine, Vaccination & Surgery"
                        className="w-full rounded-xl border bg-white px-3.5 py-2.5 text-sm outline-none"
                        style={{ borderColor: "var(--pb-border)" }}
                      />
                    </div>
                  )}

                  {(svcSettings.offers_grooming || svcSettings.offers_hostel) && (
                    <div className="rounded-xl border p-4 space-y-3" style={{ borderColor: "var(--pb-border)", backgroundColor: "var(--pb-surface)" }}>
                      <div className="flex items-center gap-2 text-xs font-extrabold uppercase tracking-wider" style={{ color: "var(--pb-primary)" }}>
                        <Truck className="h-4 w-4" /> Doorstep Pickup &amp; Drop (Grooming &amp; Hostel)
                      </div>
                      <div className="flex flex-wrap gap-5 text-xs font-bold">
                        {svcSettings.offers_grooming && (
                          <label className="flex cursor-pointer items-center gap-2">
                            <input
                              type="checkbox"
                              checked={svcSettings.grooming_pickup_drop}
                              onChange={(e) => setSvcSettings({ ...svcSettings, grooming_pickup_drop: e.target.checked })}
                              className="h-4 w-4 accent-[var(--pb-primary)]"
                            />
                            Enable Pickup &amp; Drop for Grooming
                          </label>
                        )}
                        {svcSettings.offers_hostel && (
                          <label className="flex cursor-pointer items-center gap-2">
                            <input
                              type="checkbox"
                              checked={svcSettings.hostel_pickup_drop}
                              onChange={(e) => setSvcSettings({ ...svcSettings, hostel_pickup_drop: e.target.checked })}
                              className="h-4 w-4 accent-[var(--pb-primary)]"
                            />
                            Enable Pickup &amp; Drop for Pet Hostel
                          </label>
                        )}
                      </div>
                      {(svcSettings.grooming_pickup_drop || svcSettings.hostel_pickup_drop) && (
                        <div className="max-w-xs">
                          <label className="mb-1 block text-xs font-bold">Pickup &amp; Drop Price per km (₹)</label>
                          <input
                            type="number"
                            min="0"
                            step="1"
                            value={svcSettings.pickup_drop_per_km_inr}
                            onChange={(e) => setSvcSettings({ ...svcSettings, pickup_drop_per_km_inr: e.target.value })}
                            className="w-full rounded-xl border bg-white px-3.5 py-2 text-sm font-bold outline-none"
                            style={{ borderColor: "var(--pb-primary)" }}
                          />
                          <p className="mt-1 text-[11px]" style={{ color: "var(--pb-on-surface-muted)" }}>
                            Customers see exact round-trip cost calculated from their GPS distance.
                          </p>
                        </div>
                      )}
                    </div>
                  )}

                  <ActionButton disabled={savingSvcSettings} type="submit" className="pb-btn-primary rounded-xl px-6 py-2.5 text-sm font-bold">
                    {savingSvcSettings ? "Saving..." : "Save Capabilities & Pickup/Drop Settings"}
                  </ActionButton>
                </ActionForm>

                {/* Add Service Variant (e.g. Grooming: Normal / Premium; Hostel: Non-AC / AC; Vet: Consultation) */}
                <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
                  <ActionForm onSubmit={saveServicePackage} className="pb-card space-y-3 p-6 lg:col-span-5">
                    <h3 className="text-base font-extrabold">
                      {editingPkg ? `Edit Service Variant — ${editingPkg.variant_name}` : "Add Service Variant & Price"}
                    </h3>
                    <p className="text-xs" style={{ color: "var(--pb-on-surface-muted)" }}>
                      Create custom tiers such as Grooming (Normal, Premium Spa, Tick Bath), Hostel (Non-AC, AC Suite), or Vet Consultation.
                    </p>
                    <div>
                      <label className="mb-1 block text-xs font-bold">Service Category</label>
                      <select
                        value={newPkg.service_type}
                        onChange={(e) => setNewPkg({ ...newPkg, service_type: e.target.value })}
                        className="w-full rounded-xl border bg-white px-3 py-2 text-sm"
                        style={{ borderColor: "var(--pb-border)" }}
                      >
                        <option value="grooming">Grooming</option>
                        <option value="hostel">Pet Hostel / Boarding</option>
                        <option value="vet">Vet Specialist Consultation</option>
                        <option value="training">Pet Training</option>
                        <option value="mating">Mating / Stud Service</option>
                      </select>
                    </div>
                    <div>
                      <label className="mb-1 block text-xs font-bold">Variant Name *</label>
                      <input
                        required
                        value={newPkg.variant_name}
                        onChange={(e) => setNewPkg({ ...newPkg, variant_name: e.target.value })}
                        placeholder="e.g. Premium Spa & Full Styling"
                        className="w-full rounded-xl border bg-white px-3 py-2 text-sm outline-none"
                        style={{ borderColor: "var(--pb-border)" }}
                      />
                    </div>
                    <div>
                      <label className="mb-1 block text-xs font-bold">Pricing Type</label>
                      <div className="flex flex-wrap gap-2">
                        {[
                          { value: "flat", label: "One price" },
                          { value: "weight_band", label: "By pet weight" },
                          { value: "hourly", label: "Per hour" },
                        ].map((m) => (
                          <button
                            key={m.value}
                            type="button"
                            onClick={() =>
                              setNewPkg({
                                ...newPkg,
                                pricing_mode: m.value,
                                price_bands:
                                  m.value === "weight_band" && !newPkg.price_bands.length ? DEFAULT_BANDS.map((b) => ({ ...b })) : newPkg.price_bands,
                              })
                            }
                            className={`rounded-full border px-3 py-1.5 text-xs font-bold transition ${
                              newPkg.pricing_mode === m.value ? "pb-btn-primary" : "bg-white"
                            }`}
                            style={{ borderColor: "var(--pb-border)" }}
                          >
                            {m.label}
                          </button>
                        ))}
                      </div>
                    </div>
                    {newPkg.pricing_mode === "weight_band" ? (
                      <div>
                        <div className="mb-1 flex items-center justify-between">
                          <label className="text-xs font-bold">Price by pet weight (₹) *</label>
                          <button
                            type="button"
                            onClick={() =>
                              setNewPkg({ ...newPkg, price_bands: [...newPkg.price_bands, { label: "", min_kg: "", max_kg: "", price_inr: "" }] })
                            }
                            className="text-[11px] font-bold"
                            style={{ color: "var(--pb-primary)" }}
                          >
                            + Add band
                          </button>
                        </div>
                        <div className="space-y-1.5">
                          <div className="grid grid-cols-[1.6fr_0.8fr_0.8fr_0.9fr_24px] gap-1.5 text-[10px] font-bold uppercase" style={{ color: "var(--pb-on-surface-muted)" }}>
                            <span>Band label</span>
                            <span>Min kg</span>
                            <span>Max kg</span>
                            <span>Price ₹</span>
                            <span></span>
                          </div>
                          {newPkg.price_bands.map((b, i) => (
                            <div key={i} className="grid grid-cols-[1.6fr_0.8fr_0.8fr_0.9fr_24px] items-center gap-1.5">
                              <input
                                value={b.label}
                                onChange={(e) => setNewPkg({ ...newPkg, price_bands: newPkg.price_bands.map((x, j) => (j === i ? { ...x, label: e.target.value } : x)) })}
                                placeholder="Small (below 5 kg)"
                                className="w-full rounded-lg border bg-white px-2 py-1.5 text-xs outline-none"
                                style={{ borderColor: "var(--pb-border)" }}
                              />
                              <input
                                type="number" min="0" step="0.5" value={b.min_kg}
                                onChange={(e) => setNewPkg({ ...newPkg, price_bands: newPkg.price_bands.map((x, j) => (j === i ? { ...x, min_kg: e.target.value } : x)) })}
                                className="w-full rounded-lg border bg-white px-2 py-1.5 text-xs outline-none"
                                style={{ borderColor: "var(--pb-border)" }}
                              />
                              <input
                                type="number" min="0" step="0.5" value={b.max_kg}
                                onChange={(e) => setNewPkg({ ...newPkg, price_bands: newPkg.price_bands.map((x, j) => (j === i ? { ...x, max_kg: e.target.value } : x)) })}
                                placeholder="No cap"
                                className="w-full rounded-lg border bg-white px-2 py-1.5 text-xs outline-none"
                                style={{ borderColor: "var(--pb-border)" }}
                              />
                              <input
                                type="number" min="1" step="1" value={b.price_inr}
                                onChange={(e) => setNewPkg({ ...newPkg, price_bands: newPkg.price_bands.map((x, j) => (j === i ? { ...x, price_inr: e.target.value } : x)) })}
                                placeholder="499"
                                className="w-full rounded-lg border bg-white px-2 py-1.5 text-xs font-bold outline-none"
                                style={{ borderColor: "var(--pb-border)" }}
                              />
                              <button
                                type="button"
                                onClick={() => setNewPkg({ ...newPkg, price_bands: newPkg.price_bands.filter((_, j) => j !== i) })}
                                className="text-neutral-400 hover:text-red-600"
                                title="Remove band"
                              >
                                <Trash2 className="h-3.5 w-3.5" />
                              </button>
                            </div>
                          ))}
                        </div>
                        <p className="mt-1.5 text-[11px]" style={{ color: "var(--pb-on-surface-muted)" }}>
                          One row per weight category — customers see a single &quot;from ₹…&quot; price and enter their pet&apos;s weight while booking. Empty &quot;Max kg&quot; = no upper limit. Rows without a price are skipped.
                        </p>
                      </div>
                    ) : (
                      <div className="grid grid-cols-2 gap-3">
                        <div>
                          <label className="mb-1 block text-xs font-bold">
                            {newPkg.pricing_mode === "hourly" ? "Rate per hour (INR)" : "Price (INR)"} {newPkg.price_on_request ? "" : "*"}
                          </label>
                          <input
                            type="number"
                            required={!newPkg.price_on_request}
                            disabled={newPkg.price_on_request}
                            min="1"
                            value={newPkg.price_on_request ? "" : newPkg.price_inr}
                            onChange={(e) => setNewPkg({ ...newPkg, price_inr: e.target.value })}
                            placeholder="999"
                            className="w-full rounded-xl border bg-white px-3 py-2 text-sm font-bold outline-none disabled:bg-neutral-100"
                            style={{ borderColor: "var(--pb-border)" }}
                          />
                          <label className="mt-1.5 flex cursor-pointer items-center gap-1.5 text-[11px] font-semibold">
                            <input
                              type="checkbox"
                              checked={newPkg.price_on_request}
                              onChange={(e) => setNewPkg({ ...newPkg, price_on_request: e.target.checked })}
                            />
                            Price on request — customers call you / send a booking request for pricing
                          </label>
                        </div>
                        <div>
                          <label className="mb-1 block text-xs font-bold">Duration / Unit</label>
                          <input
                            value={newPkg.duration_label}
                            onChange={(e) => setNewPkg({ ...newPkg, duration_label: e.target.value })}
                            placeholder="90 mins / Per Night"
                            className="w-full rounded-xl border bg-white px-3 py-2 text-sm outline-none"
                            style={{ borderColor: "var(--pb-border)" }}
                          />
                        </div>
                      </div>
                    )}
                    {newPkg.pricing_mode === "weight_band" && (
                      <div>
                        <label className="mb-1 block text-xs font-bold">Duration / Unit</label>
                        <input
                          value={newPkg.duration_label}
                          onChange={(e) => setNewPkg({ ...newPkg, duration_label: e.target.value })}
                          placeholder="90 mins / Per Night"
                          className="w-full rounded-xl border bg-white px-3 py-2 text-sm outline-none"
                          style={{ borderColor: "var(--pb-border)" }}
                        />
                      </div>
                    )}
                    <div>
                      <label className="mb-1 block text-xs font-bold">Supported Pets</label>
                      <div className="flex flex-wrap gap-2 text-xs">
                        {((masterFilters.service_pet_types?.length ? masterFilters.service_pet_types : masterFilters.pet_types) || [{ name: "Dogs" }]).map((pt: any) => pt.name).map((pet: string) => {
                          const checked = newPkg.pet_types.includes(pet);
                          return (
                            <label key={pet} className="inline-flex cursor-pointer items-center gap-1 rounded-full border bg-white px-2.5 py-1 font-semibold" style={{ borderColor: "var(--pb-border)" }}>
                              <input
                                type="checkbox"
                                checked={checked}
                                onChange={(e) => {
                                  const next = e.target.checked
                                    ? [...newPkg.pet_types, pet]
                                    : newPkg.pet_types.filter((p) => p !== pet);
                                  setNewPkg({ ...newPkg, pet_types: next.length ? next : ["Dogs"] });
                                }}
                              />
                              {pet}
                            </label>
                          );
                        })}
                      </div>
                    </div>
                    <div>
                      <label className="mb-1 block text-xs font-bold">What&apos;s Included</label>
                      <textarea
                        rows={2}
                        value={newPkg.description}
                        onChange={(e) => setNewPkg({ ...newPkg, description: e.target.value })}
                        placeholder="Bath, blow-dry, breed styling, nail trim..."
                        className="w-full rounded-xl border bg-white px-3 py-2 text-sm outline-none"
                        style={{ borderColor: "var(--pb-border)" }}
                      />
                    </div>
                    <div className="flex gap-2">
                      <ActionButton type="submit" className="pb-btn-primary flex-1 rounded-xl py-2.5 text-sm font-bold">
                        {editingPkg ? "Save Changes" : "+ Add Service Variant"}
                      </ActionButton>
                      {editingPkg && (
                        <ActionButton
                          type="button"
                          onClick={resetPackageForm}
                          className="rounded-xl border px-4 py-2.5 text-sm font-bold hover:bg-neutral-50"
                          style={{ borderColor: "var(--pb-border)" }}
                        >
                          Cancel
                        </ActionButton>
                      )}
                    </div>
                  </ActionForm>

                  {/* Active Service Packages List */}
                  <div className="pb-card p-6 lg:col-span-7">
                    <h3 className="text-base font-extrabold">Your Published Service Variants ({svcPackages.length})</h3>
                    {svcPackages.length === 0 ? (
                      <p className="mt-4 text-sm" style={{ color: "var(--pb-on-surface-muted)" }}>
                        No service variants added yet. Add Normal / Premium Grooming, Hostel, or Vet Consultation packages on the left.
                      </p>
                    ) : (
                      <div className="mt-4 space-y-3">
                        {svcPackages.map((pkg) => (
                          <div key={pkg.id} className="flex flex-wrap items-start justify-between gap-3 rounded-xl border p-3.5" style={{ borderColor: "var(--pb-border)", backgroundColor: pkg.is_active ? "white" : "#fafaf9" }}>
                            <div>
                              <div className="flex flex-wrap items-center gap-2">
                                <span className="rounded-full px-2 py-0.5 text-[10px] font-bold uppercase" style={{ backgroundColor: "var(--pb-primary-soft)", color: "var(--pb-primary-soft-text)" }}>
                                  {pkg.service_type}
                                </span>
                                <span className="text-sm font-extrabold">{pkg.variant_name}</span>
                                {!pkg.is_active && <span className="rounded bg-neutral-200 px-1.5 py-0.5 text-[10px] font-bold text-neutral-600">Paused</span>}
                              </div>
                              {pkg.description && <p className="mt-1 text-xs" style={{ color: "var(--pb-on-surface-muted)" }}>{pkg.description}</p>}
                              <div className="mt-1.5 flex flex-wrap items-center gap-2 text-[11px] font-semibold opacity-75">
                                <span>Pets: {(pkg.pet_types || []).join(", ")}</span>
                                {pkg.duration_label && <span>· {pkg.duration_label}</span>}
                              </div>
                            </div>
                            <div className="flex items-center gap-2">
                              <span className="text-right">
                                <span className="block text-base font-extrabold" style={{ color: "var(--pb-primary)" }}>
                                  {pkg.price_on_request
                                    ? "On Request"
                                    : pkg.pricing_mode === "weight_band"
                                      ? `From ${formatINR(pkg.price_inr)}`
                                      : pkg.pricing_mode === "hourly"
                                        ? `${formatINR(pkg.price_inr)} / hr`
                                        : formatINR(pkg.price_inr)}
                                </span>
                                {pkg.pricing_mode === "weight_band" && !pkg.price_on_request && (
                                  <span className="mt-0.5 inline-block rounded-full bg-neutral-100 px-2 py-0.5 text-[10px] font-bold text-neutral-600">
                                    {(pkg.price_bands || []).length} weight bands
                                  </span>
                                )}
                                {pkg.price_on_request && (
                                  <span className="mt-0.5 inline-block rounded-full bg-amber-50 px-2 py-0.5 text-[10px] font-bold text-amber-800">
                                    Customers call you / send a booking request for price
                                  </span>
                                )}
                              </span>
                              <ActionButton
                                type="button"
                                onClick={() => startEditPackage(pkg)}
                                className="rounded-lg border p-1.5 hover:bg-neutral-50"
                                style={{ borderColor: "var(--pb-border)" }}
                                title="Edit variant"
                              >
                                <Pencil className="h-3.5 w-3.5" />
                              </ActionButton>
                              <ActionButton
                                type="button"
                                onClick={() => toggleServicePackage(pkg)}
                                className="rounded-lg border px-2.5 py-1 text-[11px] font-bold hover:bg-neutral-50"
                                style={{ borderColor: "var(--pb-border)" }}
                              >
                                {pkg.is_active ? "Pause" : "Activate"}
                              </ActionButton>
                              <ActionButton
                                type="button"
                                onClick={() => {
                                  if (window.confirm(`Delete "${pkg.variant_name}" permanently? Variants with bookings cannot be deleted — pause them instead.`)) {
                                    deleteServicePackage(pkg.id);
                                  }
                                }}
                                className="rounded-lg border border-red-200 p-1.5 text-red-600 hover:bg-red-50"
                                title="Delete variant"
                              >
                                <Trash2 className="h-3.5 w-3.5" />
                              </ActionButton>
                            </div>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                </div>
              </div>
            )}
          </>
        )}
      </main>

      {/* PRODUCT DETAIL MODAL — ALL VARIANTS OF A MASTER PRODUCT */}
      {detailProductId !== null && (
        <ProductDetailModal
          detail={productDetail}
          loading={productDetailLoading}
          onClose={() => setDetailProductId(null)}
          onPickVariant={(v) => {
            setDetailProductId(null);
            openModalFromMaster({ ...v, product_name: productDetail?.product?.name });
          }}
        />
      )}

      {/* FULLSCREEN IMAGE ZOOM */}
      {zoomSrc && <ImageLightbox src={zoomSrc} alt="Product image" onClose={() => setZoomSrc(null)} />}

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
              <ActionButton onClick={() => setModalTarget(null)} className="rounded-lg p-1 hover:bg-neutral-100">
                <X className="h-5 w-5" />
              </ActionButton>
            </div>

            <ActionForm onSubmit={saveListingModal} className="mt-4 space-y-4">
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
                  className="h-4 w-4 accent-[var(--pb-primary)]"
                />
              </label>

              <div className="flex gap-2.5 pt-2">
                <ActionButton
                  type="button"
                  onClick={() => setModalTarget(null)}
                  className="flex-1 rounded-xl border bg-white py-2.5 text-xs font-bold"
                  style={{ borderColor: "var(--pb-border)" }}
                >
                  Cancel
                </ActionButton>
                <ActionButton
                  disabled={savingListing}
                  type="submit"
                  className="pb-btn-primary flex-1 inline-flex items-center justify-center gap-1.5 rounded-xl py-2.5 text-xs font-bold"
                >
                  <CheckCircle2 className="h-4 w-4" />
                  {savingListing ? "Saving..." : modalTarget.mode === "edit" ? "Save Changes" : "Publish Listing"}
                </ActionButton>
              </div>
            </ActionForm>
          </div>
        </div>
      )}
    </div>
  );
}
