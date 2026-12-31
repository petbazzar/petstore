"use client";

import { ActionButton, ActionForm } from "@/components/ActionControls";

import React, { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import {
  AlertTriangle,
  ArrowLeft,
  CheckCircle2,
  Loader2,
  Package,
  Plus,
  RefreshCw,
  ShieldCheck,
  Star,
  Trash2,
  Upload,
  X,
} from "lucide-react";
import { useApp } from "@/context/AppContext";
import { apiFetch, formatINR, API_BASE } from "@/lib/api";

interface Variant {
  id: number;
  sku: string;
  label: string;
  weight_grams: number;
  mrp_inr: number | string;
  image_url: string | null;
  is_active: boolean;
  total_listings: number;
  active_shops: number;
}

interface ProductImage {
  id: number;
  image_url: string;
  alt_text: string;
  is_primary: boolean;
  sort_order: number;
}

interface Product {
  id: number;
  name: string;
  slug: string;
  brand_id: number | null;
  pet_type_id: number | null;
  category_id: number | null;
  subcategory_id: number | null;
  description: string;
  image_url: string;
  tags: string[];
  specifications_json: Record<string, any>;
  is_featured: boolean;
  is_active: boolean;
  created_at: string;
  updated_at: string | null;
  brand_name: string | null;
  pet_type_name: string | null;
  category_name: string | null;
  subcategory_name: string | null;
  variants: Variant[];
  images: ProductImage[];
  facets: Record<string, string[]>;
}

interface Taxonomy {
  pet_types: { id: number; name: string }[];
  categories: { id: number; name: string; pet_type_id: number }[];
  subcategories: { id: number; name: string; category_id: number }[];
  brands: { id: number; name: string }[];
  tags: { tag_name: string; product_count: number }[];
}

const inputCls = "rounded-xl border bg-white px-3 py-2 text-sm";
const borderStyle = { borderColor: "var(--pb-border)" };
const labelCls = "text-[11px] font-bold uppercase tracking-wide";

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

function ZoomableImg({ src, alt, className, buttonClassName }: { src: string; alt: string; className?: string; buttonClassName?: string }) {
  const [zoomed, setZoomed] = useState(false);
  return (
    <>
      <button type="button" onClick={() => setZoomed(true)} className={buttonClassName || "shrink-0 cursor-zoom-in"} aria-label={`View ${alt} full size`}>
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img src={src} alt={alt} className={className} />
      </button>
      {zoomed && <ImageLightbox src={src} alt={alt} onClose={() => setZoomed(false)} />}
    </>
  );
}
const labelStyle = { color: "var(--pb-on-surface-muted)" };

function Section({ title, desc, children }: { title: string; desc?: string; children: React.ReactNode }) {
  return (
    <div className="pb-card p-5">
      <div className="mb-3">
        <div className="text-sm font-bold">{title}</div>
        {desc && (
          <div className="text-xs" style={{ color: "var(--pb-on-surface-muted)" }}>
            {desc}
          </div>
        )}
      </div>
      {children}
    </div>
  );
}

export default function ProductDetailPage() {
  const params = useParams<{ id: string }>();
  const productId = Number(params.id);
  const { user, authLoading, showToast } = useApp();
  const isAdmin = user && user.role === "admin";

  const [product, setProduct] = useState<Product | null>(null);
  const [taxonomy, setTaxonomy] = useState<Taxonomy | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const load = async () => {
    setLoading(true);
    setError("");
    try {
      const [p, t] = await Promise.all([
        apiFetch<{ product: Product }>(`/api/admin/products/${productId}`),
        apiFetch<Taxonomy>("/api/admin/taxonomy"),
      ]);
      setProduct(p.product);
      setTaxonomy(t);
    } catch (e: any) {
      setError(e.message || "Failed to load product");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (!isAdmin) {
      if (!authLoading) setLoading(false);
      return;
    }
    load();
  }, [user, authLoading, productId]);

  const patchProduct = async (fields: Record<string, any>) => {
    await apiFetch(`/api/admin/products/${productId}`, {
      method: "PATCH",
      body: JSON.stringify(fields),
    });
    showToast("Product updated");
    await load();
  };

  const patchVariant = async (variantId: number, fields: Record<string, any>) => {
    await apiFetch(`/api/admin/variants/${variantId}`, {
      method: "PATCH",
      body: JSON.stringify(fields),
    });
    showToast("Variant updated");
    await load();
  };

  const uploadImageFile = async (file: File, isPrimary: boolean) => {
    const fd = new FormData();
    fd.append("file", file);
    fd.append("is_primary", String(isPrimary));
    const token = typeof window !== "undefined" ? localStorage.getItem("pb_token") : null;
    const res = await fetch(`${API_BASE}/api/admin/products/${productId}/image-upload`, {
      method: "POST",
      headers: token ? { Authorization: `Bearer ${token}` } : {},
      body: fd,
    });
    if (!res.ok) {
      let detail = `Upload failed (${res.status})`;
      try {
        detail = (await res.json()).detail || detail;
      } catch {}
      throw new Error(detail);
    }
    showToast(isPrimary ? "Main image updated — previous file removed" : "Image uploaded to gallery");
    await load();
  };

  const uploadVariantImage = async (variantId: number, file: File) => {
    const fd = new FormData();
    fd.append("file", file);
    const token = typeof window !== "undefined" ? localStorage.getItem("pb_token") : null;
    const res = await fetch(`${API_BASE}/api/admin/variants/${variantId}/image-upload`, {
      method: "POST",
      headers: token ? { Authorization: `Bearer ${token}` } : {},
      body: fd,
    });
    if (!res.ok) {
      let detail = `Upload failed (${res.status})`;
      try {
        detail = (await res.json()).detail || detail;
      } catch {}
      throw new Error(detail);
    }
    showToast("Variant image updated");
    await load();
  };

  if (!isAdmin) {
    if (authLoading) {
      return (
        <div className="flex min-h-screen items-center justify-center p-6">
          <div className="h-40 w-full max-w-md animate-pulse rounded-2xl bg-neutral-200/70" />
        </div>
      );
    }
    return (
      <div className="flex min-h-screen items-center justify-center p-6">
        <div className="pb-card w-full max-w-md p-8 text-center">
          <ShieldCheck className="mx-auto h-12 w-12" style={{ color: "var(--pb-primary)" }} />
          <h1 className="mt-3 text-2xl font-extrabold">Product Editor</h1>
          <p className="mt-1.5 text-xs" style={{ color: "var(--pb-on-surface-muted)" }}>
            This page needs a platform admin sign-in.
          </p>
          <Link href="/" className="pb-btn-primary mt-5 inline-block w-full rounded-xl py-3 text-sm font-bold">
            Go to Admin Sign In
          </Link>
        </div>
      </div>
    );
  }

  const specs = (product?.specifications_json || {}) as Record<string, any>;
  const lowConfidence: string[] = Array.isArray(specs._low_confidence) ? specs._low_confidence : [];
  const missingImage = product ? !(product.image_url || "").trim() : false;
  const needsReview = lowConfidence.length > 0 || missingImage;

  return (
    <div className="min-h-screen">
      <header className="border-b bg-white" style={{ borderColor: "var(--pb-border)" }}>
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3 px-5 py-4">
          <div className="flex items-center gap-3">
            <Link
              href="/?tab=products"
              className="inline-flex items-center gap-1.5 rounded-lg border px-2.5 py-1.5 text-xs font-bold hover:bg-neutral-50"
              style={borderStyle}
            >
              <ArrowLeft className="h-3.5 w-3.5" /> Master Catalog
            </Link>
            <div>
              <h1 className="text-lg font-extrabold tracking-tight">
                {loading ? "Loading…" : product?.name || `Product #${productId}`}
              </h1>
              <div className="text-[11px] font-semibold uppercase tracking-wider" style={{ color: "var(--pb-secondary)" }}>
                {product?.slug}
              </div>
            </div>
          </div>
          <ActionButton
            onClick={load}
            className="inline-flex items-center gap-1.5 rounded-xl border px-3 py-2 text-xs font-bold hover:bg-neutral-50"
            style={borderStyle}
          >
            <RefreshCw className="h-3.5 w-3.5" /> Refresh
          </ActionButton>
        </div>
      </header>

      <main className="mx-auto max-w-6xl space-y-6 p-5 sm:p-8">
        {error && (
          <div className="rounded-xl bg-red-50 px-3.5 py-2 text-xs font-semibold text-red-700">{error}</div>
        )}

        {loading || !product ? (
          <div className="h-64 animate-pulse rounded-2xl bg-neutral-200/70" />
        ) : (
          <>
            <div className="pb-card flex flex-wrap items-center gap-4 p-5">
              {product.image_url.trim() ? (
                <ZoomableImg src={product.image_url} alt={product.name} className="h-20 w-20 rounded-xl border bg-white object-contain" />
              ) : (
                <div
                  className="flex h-20 w-20 items-center justify-center rounded-xl border text-center text-[10px] font-semibold"
                  style={{ ...borderStyle, color: "var(--pb-on-surface-muted)" }}
                >
                  No image
                </div>
              )}
              <div className="min-w-0 flex-1">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="text-base font-extrabold">{product.name}</span>
                  <span
                    className={`rounded-full px-2.5 py-0.5 text-[11px] font-bold ${
                      product.is_active ? "bg-green-100 text-green-700" : "bg-neutral-200 text-neutral-600"
                    }`}
                  >
                    {product.is_active ? "Active" : "Inactive"}
                  </span>
                  {product.is_featured && (
                    <span className="rounded-full bg-amber-100 px-2.5 py-0.5 text-[11px] font-bold text-amber-700">
                      Featured
                    </span>
                  )}
                </div>
                <div className="mt-1 text-xs" style={{ color: "var(--pb-on-surface-muted)" }}>
                  {[product.brand_name, product.pet_type_name, product.category_name, product.subcategory_name]
                    .filter(Boolean)
                    .join(" · ")}
                </div>
                <div className="mt-1 text-[11px]" style={{ color: "var(--pb-on-surface-muted)" }}>
                  Created {new Date(product.created_at).toLocaleString()}
                  {product.updated_at && product.updated_at !== product.created_at
                    ? ` · Updated ${new Date(product.updated_at).toLocaleString()}`
                    : ""}
                </div>
              </div>
              <div className="flex flex-wrap gap-2">
                <ActionButton
                  onClick={() => patchProduct({ is_active: !product.is_active })}
                  className={`rounded-xl border px-3 py-2 text-xs font-bold ${
                    product.is_active ? "text-red-600 hover:bg-red-50" : "text-green-700 hover:bg-green-50"
                  }`}
                  style={borderStyle}
                >
                  {product.is_active ? "Deactivate" : "Activate"}
                </ActionButton>
                <ActionButton
                  onClick={() => patchProduct({ is_featured: !product.is_featured })}
                  className="inline-flex items-center gap-1.5 rounded-xl border px-3 py-2 text-xs font-bold hover:bg-neutral-50"
                  style={borderStyle}
                >
                  <Star className="h-3.5 w-3.5" /> {product.is_featured ? "Unfeature" : "Feature"}
                </ActionButton>
              </div>
            </div>

            {needsReview && (
              <div className="rounded-2xl border border-amber-300 bg-amber-50 p-4">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div className="flex items-start gap-2.5">
                    <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" />
                    <div>
                      <div className="text-sm font-bold text-amber-800">Needs human review</div>
                      <div className="text-xs text-amber-700">
                        {missingImage && "Missing product image"}
                        {specs._verified_on ? `${missingImage ? " · " : ""}verified on ${specs._verified_on}` : ""}
                      </div>
                      {lowConfidence.length > 0 && (
                        <div className="mt-2 flex flex-wrap items-center gap-1.5">
                          <span className="text-xs text-amber-700">Low-confidence fields:</span>
                          {lowConfidence.map((f) => (
                            <span
                              key={f}
                              className="inline-flex items-center gap-1.5 rounded-full border border-amber-300 bg-white px-2.5 py-0.5 text-[11px] font-semibold text-amber-800"
                            >
                              {f}
                              <ActionButton
                                onClick={async () => {
                                  await apiFetch(`/api/admin/products/${productId}/approve`, {
                                    method: "POST",
                                    body: JSON.stringify({ fields: [f] }),
                                  });
                                  showToast(`Approved: ${f}`);
                                  await load();
                                }}
                                className="text-[11px] font-bold text-green-700 hover:underline"
                              >
                                Approve
                              </ActionButton>
                            </span>
                          ))}
                        </div>
                      )}
                    </div>
                  </div>
                  <ActionButton
                    onClick={async () => {
                      await apiFetch(`/api/admin/products/${productId}/approve`, { method: "POST", body: "{}" });
                      showToast("Product approved — low-confidence markers cleared");
                      await load();
                    }}
                    className="inline-flex items-center gap-1.5 rounded-xl bg-amber-600 px-3 py-2 text-xs font-bold text-white hover:bg-amber-700"
                  >
                    <CheckCircle2 className="h-3.5 w-3.5" /> Approve All
                  </ActionButton>
                </div>
              </div>
            )}

            <BasicInfoSection product={product} onSave={patchProduct} />
            <MainImageSection product={product} onUpload={uploadImageFile} />
            <ClassificationSection
              product={product}
              taxonomy={taxonomy}
              onSave={patchProduct}
              onBrandCreated={(b) =>
                setTaxonomy((t) =>
                  t
                    ? {
                        ...t,
                        brands: [...t.brands.filter((x) => x.id !== b.id), b].sort((x, y) =>
                          x.name.localeCompare(y.name)
                        ),
                      }
                    : t
                )
              }
            />
            <TagsSection product={product} taxonomy={taxonomy} onSave={patchProduct} />
            <SpecsSection product={product} onSave={patchProduct} />
            <FacetsSection facets={product.facets} />
            <VariantsSection product={product} onPatchVariant={patchVariant} onUploadImage={uploadVariantImage} onChanged={load} />
            <ImagesSection product={product} onChanged={load} onUpload={uploadImageFile} />
          </>
        )}
      </main>
    </div>
  );
}

function ImageDropzone({
  label,
  onFile,
}: {
  label: string;
  onFile: (file: File) => Promise<void> | void;
}) {
  const [drag, setDrag] = useState(false);
  const [uploading, setUploading] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);
  const { showToast } = useApp();

  const handleFile = (f: File) => {
    if (uploading) return;
    setUploading(true);
    void Promise.resolve(onFile(f))
      .catch((e) => showToast(e instanceof Error ? e.message : "Upload failed. Please try again."))
      .finally(() => setUploading(false));
  };

  return (
    <div
      role="button"
      tabIndex={0}
      aria-busy={uploading || undefined}
      onDragOver={(e) => {
        e.preventDefault();
        setDrag(true);
      }}
      onDragLeave={() => setDrag(false)}
      onDrop={(e) => {
        e.preventDefault();
        setDrag(false);
        const f = e.dataTransfer.files?.[0];
        if (f) handleFile(f);
      }}
      onClick={() => {
        if (!uploading) inputRef.current?.click();
      }}
      onKeyDown={(e) => {
        if (!uploading && (e.key === "Enter" || e.key === " ")) inputRef.current?.click();
      }}
      className={`flex cursor-pointer items-center justify-center gap-2 rounded-xl border-2 border-dashed px-4 py-4 text-xs font-semibold transition ${
        drag ? "border-blue-400 bg-blue-50 text-blue-700" : ""
      } ${uploading ? "pointer-events-none opacity-70" : ""}`}
      style={drag ? undefined : { borderColor: "var(--pb-border)", color: "var(--pb-on-surface-muted)" }}
    >
      {uploading ? (
        <Loader2 aria-hidden="true" className="h-4 w-4 animate-spin" />
      ) : (
        <Upload className="h-4 w-4" />
      )}
      {uploading ? "Uploading…" : label}
      <span className="sr-only" role="status">
        {uploading ? "Uploading image, please wait" : ""}
      </span>
      <input
        ref={inputRef}
        type="file"
        accept="image/*"
        className="hidden"
        onChange={(e) => {
          const f = e.target.files?.[0];
          if (f) handleFile(f);
          e.target.value = "";
        }}
      />
    </div>
  );
}

function BasicInfoSection({
  product,
  onSave,
}: {
  product: Product;
  onSave: (fields: Record<string, any>) => Promise<void>;
}) {
  const [name, setName] = useState(product.name);
  const [description, setDescription] = useState(product.description);
  useEffect(() => {
    setName(product.name);
    setDescription(product.description);
  }, [product.id]);
  const dirty = name !== product.name || description !== product.description;

  return (
    <Section title="Basic Info" desc="Shown to customers and shop owners.">
      <ActionForm
        onSubmit={() => onSave({ name, description })}
        className="grid grid-cols-1 gap-3"
      >
        <div>
          <div className={labelCls} style={labelStyle}>Name</div>
          <input required value={name} onChange={(e) => setName(e.target.value)} className={`${inputCls} mt-1 w-full`} style={borderStyle} />
        </div>
        <div>
          <div className={labelCls} style={labelStyle}>Description</div>
          <textarea required rows={3} value={description} onChange={(e) => setDescription(e.target.value)} className={`${inputCls} mt-1 w-full`} style={borderStyle} />
        </div>
        <div>
          <ActionButton type="submit" disabled={!dirty} className="pb-btn-primary rounded-xl px-4 py-2 text-sm font-bold disabled:opacity-40">
            Save Basic Info
          </ActionButton>
        </div>
      </ActionForm>
    </Section>
  );
}

function MainImageSection({
  product,
  onUpload,
}: {
  product: Product;
  onUpload: (file: File, isPrimary: boolean) => Promise<void>;
}) {
  const hasImage = Boolean(product.image_url.trim());

  return (
    <Section
      title="Main Image"
      desc="The image customers see in search results, shop listings and on the product page. Uploading a new file replaces the current one and deletes the old file."
    >
      <div className="flex flex-wrap items-start gap-4">
        {hasImage ? (
          <ZoomableImg
            src={product.image_url}
            alt={product.name}
            className="h-32 w-32 rounded-xl border bg-white object-contain"
          />
        ) : (
          <div
            className="flex h-32 w-32 items-center justify-center rounded-xl border text-center text-[11px] font-semibold"
            style={{ ...borderStyle, color: "var(--pb-on-surface-muted)" }}
          >
            No image set
          </div>
        )}
        <div className="min-w-64 flex-1">
          <ImageDropzone
            label={hasImage ? "Drop a file or click to upload — replaces the current image" : "Drop a file or click to upload — becomes the main image"}
            onFile={(f) => onUpload(f, true)}
          />
        </div>
      </div>
    </Section>
  );
}

function ClassificationSection({
  product,
  taxonomy,
  onSave,
  onBrandCreated,
}: {
  product: Product;
  taxonomy: Taxonomy | null;
  onSave: (fields: Record<string, any>) => Promise<void>;
  onBrandCreated: (brand: { id: number; name: string }) => void;
}) {
  const { showToast } = useApp();
  const [brandId, setBrandId] = useState<number | null>(product.brand_id);
  const [petId, setPetId] = useState<number | null>(product.pet_type_id);
  const [catId, setCatId] = useState<number | null>(product.category_id);
  const [subId, setSubId] = useState<number | null>(product.subcategory_id);
  const [addingBrand, setAddingBrand] = useState(false);
  const [newBrandName, setNewBrandName] = useState("");
  useEffect(() => {
    setBrandId(product.brand_id);
    setPetId(product.pet_type_id);
    setCatId(product.category_id);
    setSubId(product.subcategory_id);
  }, [product.id]);

  const catOptions = (taxonomy?.categories || []).filter((c) => !petId || c.pet_type_id === petId);
  const subOptions = (taxonomy?.subcategories || []).filter((s) => !catId || s.category_id === catId);
  const dirty =
    brandId !== product.brand_id || petId !== product.pet_type_id ||
    catId !== product.category_id || subId !== product.subcategory_id;

  const onPetChange = (id: number | null) => {
    setPetId(id);
    if (catId && !(taxonomy?.categories || []).some((c) => c.id === catId && c.pet_type_id === id)) {
      setCatId(null);
      setSubId(null);
    }
  };
  const onCatChange = (id: number | null) => {
    setCatId(id);
    if (subId && !(taxonomy?.subcategories || []).some((s) => s.id === subId && s.category_id === id)) {
      setSubId(null);
    }
  };

  const addBrand = async () => {
    const name = newBrandName.trim();
    if (!name) return;
    const res = await apiFetch<{ brand: { id: number; name: string }; created: boolean }>("/api/admin/brands", {
      method: "POST",
      body: JSON.stringify({ name }),
    });
    onBrandCreated(res.brand);
    setBrandId(res.brand.id);
    setNewBrandName("");
    setAddingBrand(false);
    showToast(res.created ? `Brand "${res.brand.name}" created — save classification to apply` : `Brand "${res.brand.name}" already exists — selected`);
  };

  const selectCls = `${inputCls} w-full`;
  return (
    <Section title="Classification" desc="Brand and taxonomy placement — storefront facets re-derive on save.">
      <ActionForm
        onSubmit={() => onSave({ brand_id: brandId, pet_type_id: petId, category_id: catId, subcategory_id: subId })}
        className="grid grid-cols-2 gap-3 sm:grid-cols-4"
      >
        <div>
          <div className={labelCls} style={labelStyle}>Brand</div>
          {addingBrand ? (
            <div className="mt-1 flex items-center gap-1.5">
              <input
                autoFocus
                value={newBrandName}
                onChange={(e) => setNewBrandName(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === "Enter") {
                    e.preventDefault();
                    void addBrand();
                  }
                }}
                placeholder="New brand name"
                className={`${inputCls} min-w-0 flex-1`}
                style={borderStyle}
              />
              <ActionButton
                type="button"
                onClick={addBrand}
                disabled={!newBrandName.trim()}
                className="pb-btn-primary shrink-0 rounded-xl px-3 py-2 text-xs font-bold disabled:opacity-40"
              >
                Add
              </ActionButton>
              <button
                type="button"
                onClick={() => { setAddingBrand(false); setNewBrandName(""); }}
                className="shrink-0 text-neutral-400 hover:text-red-500"
                aria-label="Cancel new brand"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
          ) : (
            <select
              value={brandId ?? ""}
              onChange={(e) => {
                if (e.target.value === "__new__") {
                  setAddingBrand(true);
                  return;
                }
                setBrandId(e.target.value ? Number(e.target.value) : null);
              }}
              className={`${selectCls} mt-1`}
              style={borderStyle}
            >
              <option value="">— None —</option>
              {(taxonomy?.brands || []).map((b) => <option key={b.id} value={b.id}>{b.name}</option>)}
              <option value="__new__">+ Add new brand…</option>
            </select>
          )}
        </div>
        <div>
          <div className={labelCls} style={labelStyle}>Pet Type</div>
          <select value={petId ?? ""} onChange={(e) => onPetChange(e.target.value ? Number(e.target.value) : null)} className={`${selectCls} mt-1`} style={borderStyle}>
            <option value="">— None —</option>
            {(taxonomy?.pet_types || []).map((pt) => <option key={pt.id} value={pt.id}>{pt.name}</option>)}
          </select>
        </div>
        <div>
          <div className={labelCls} style={labelStyle}>Category</div>
          <select value={catId ?? ""} onChange={(e) => onCatChange(e.target.value ? Number(e.target.value) : null)} className={`${selectCls} mt-1`} style={borderStyle}>
            <option value="">— None —</option>
            {catOptions.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
          </select>
        </div>
        <div>
          <div className={labelCls} style={labelStyle}>Subcategory</div>
          <select value={subId ?? ""} onChange={(e) => setSubId(e.target.value ? Number(e.target.value) : null)} className={`${selectCls} mt-1`} style={borderStyle}>
            <option value="">— None —</option>
            {subOptions.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
          </select>
        </div>
        <div className="col-span-2 sm:col-span-4">
          <ActionButton type="submit" disabled={!dirty} className="pb-btn-primary rounded-xl px-4 py-2 text-sm font-bold disabled:opacity-40">
            Save Classification
          </ActionButton>
        </div>
      </ActionForm>
    </Section>
  );
}

function TagsSection({
  product,
  taxonomy,
  onSave,
}: {
  product: Product;
  taxonomy: Taxonomy | null;
  onSave: (fields: Record<string, any>) => Promise<void>;
}) {
  const [tags, setTags] = useState<string[]>(product.tags || []);
  const [draft, setDraft] = useState("");
  useEffect(() => setTags(product.tags || []), [product.id]);
  const dirty = JSON.stringify(tags) !== JSON.stringify(product.tags || []);

  const add = () => {
    const t = draft.trim();
    if (t && !tags.includes(t)) setTags([...tags, t]);
    setDraft("");
  };

  const pool = (taxonomy?.tags || []).map((t) => t.tag_name).filter((n) => !tags.includes(n));
  const needle = draft.trim().toLowerCase();
  const suggestions = (needle ? pool.filter((n) => n.toLowerCase().includes(needle)) : pool).slice(0, 12);

  return (
    <Section title="Tags" desc="Free-form labels; storefront facets are derived from these.">
      <div className="flex flex-wrap gap-2">
        {tags.map((t) => (
          <span key={t} className="inline-flex items-center gap-1 rounded-full border px-3 py-1 text-xs font-semibold" style={borderStyle}>
            {t}
            <button type="button" onClick={() => setTags(tags.filter((x) => x !== t))} className="text-neutral-400 hover:text-red-500" aria-label={`Remove ${t}`}>
              <X className="h-3 w-3" />
            </button>
          </span>
        ))}
        {tags.length === 0 && <span className="text-xs" style={{ color: "var(--pb-on-surface-muted)" }}>No tags</span>}
      </div>
      <div className="mt-3 flex flex-wrap items-center gap-2">
        <input
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
          onKeyDown={(e) => { if (e.key === "Enter") { e.preventDefault(); add(); } }}
          placeholder="Add tag…"
          className={`${inputCls} w-56`}
          style={borderStyle}
        />
        <ActionButton onClick={add} disabled={!draft.trim()} className="inline-flex items-center gap-1 rounded-xl border px-3 py-2 text-xs font-bold disabled:opacity-40" style={borderStyle}>
          <Plus className="h-3.5 w-3.5" /> Add
        </ActionButton>
        <ActionButton onClick={() => onSave({ tags })} disabled={!dirty} className="pb-btn-primary rounded-xl px-4 py-2 text-xs font-bold disabled:opacity-40">
          Save Tags
        </ActionButton>
      </div>
      {suggestions.length > 0 && (
        <div className="mt-3">
          <div className={labelCls} style={labelStyle}>Suggestions</div>
          <div className="mt-1.5 flex flex-wrap gap-1.5">
            {suggestions.map((name) => (
              <button
                key={name}
                type="button"
                onClick={() => { setTags([...tags, name]); setDraft(""); }}
                className="inline-flex items-center gap-1 rounded-full border px-2.5 py-1 text-[11px] font-semibold hover:bg-neutral-50"
                style={borderStyle}
              >
                <Plus className="h-3 w-3" /> {name}
              </button>
            ))}
          </div>
        </div>
      )}
    </Section>
  );
}

function SpecsSection({
  product,
  onSave,
}: {
  product: Product;
  onSave: (fields: Record<string, any>) => Promise<void>;
}) {
  const specs = product.specifications_json || {};
  const editableEntries = Object.entries(specs).filter(([k]) => !k.startsWith("_"));
  const internalEntries = Object.entries(specs).filter(([k]) => k.startsWith("_"));

  const [rows, setRows] = useState<{ key: string; value: string }[]>([]);
  useEffect(() => {
    setRows(
      Object.entries(product.specifications_json || {})
        .filter(([k]) => !k.startsWith("_"))
        .map(([key, v]) => ({ key, value: typeof v === "string" ? v : JSON.stringify(v) }))
    );
  }, [product.id]);

  const parseValue = (raw: string): any => {
    const t = raw.trim();
    if (!t) return "";
    try { return JSON.parse(t); } catch { return t; }
  };

  const save = () => {
    const next: Record<string, any> = {};
    for (const [k, v] of internalEntries) next[k] = v;
    for (const r of rows) {
      const key = r.key.trim();
      if (key) next[key] = parseValue(r.value);
    }
    return onSave({ specifications_json: next });
  };

  return (
    <Section title="Specifications" desc="Key-value product facts. Values may be JSON (numbers, lists, booleans) or plain text.">
      {rows.length === 0 && (
        <div className="text-xs" style={{ color: "var(--pb-on-surface-muted)" }}>No specifications yet.</div>
      )}
      <div className="space-y-2">
        {rows.map((r, i) => (
          <div key={i} className="flex items-center gap-2">
            <input
              value={r.key}
              onChange={(e) => setRows(rows.map((x, j) => (j === i ? { ...x, key: e.target.value } : x)))}
              placeholder="Key (e.g. Life Stage)"
              className={`${inputCls} w-48`}
              style={borderStyle}
            />
            <input
              value={r.value}
              onChange={(e) => setRows(rows.map((x, j) => (j === i ? { ...x, value: e.target.value } : x)))}
              placeholder='Value (e.g. "Adult" or ["Chicken","Rice"])'
              className={`${inputCls} flex-1`}
              style={borderStyle}
            />
            <button type="button" onClick={() => setRows(rows.filter((_, j) => j !== i))} className="text-neutral-400 hover:text-red-500" aria-label="Remove row">
              <Trash2 className="h-4 w-4" />
            </button>
          </div>
        ))}
      </div>
      <div className="mt-3 flex flex-wrap gap-2">
        <ActionButton onClick={() => setRows([...rows, { key: "", value: "" }])} className="inline-flex items-center gap-1 rounded-xl border px-3 py-2 text-xs font-bold" style={borderStyle}>
          <Plus className="h-3.5 w-3.5" /> Add Row
        </ActionButton>
        <ActionButton onClick={save} className="pb-btn-primary rounded-xl px-4 py-2 text-xs font-bold">
          Save Specifications
        </ActionButton>
      </div>
      {internalEntries.length > 0 && (
        <div className="mt-4 rounded-xl border p-3 text-xs" style={{ ...borderStyle, color: "var(--pb-on-surface-muted)" }}>
          <div className="mb-1 font-bold uppercase tracking-wide">Internal (read-only)</div>
          {internalEntries.map(([k, v]) => (
            <div key={k} className="truncate">
              <span className="font-semibold">{k}</span>: {JSON.stringify(v)}
            </div>
          ))}
        </div>
      )}
    </Section>
  );
}

function FacetsSection({ facets }: { facets: Record<string, string[]> }) {
  const entries = Object.entries(facets || {});
  return (
    <Section title="Derived Storefront Facets" desc="Auto-derived from name, tags, and specifications. Edit those fields to change facets.">
      {entries.length === 0 ? (
        <div className="text-xs" style={{ color: "var(--pb-on-surface-muted)" }}>No facets derived.</div>
      ) : (
        <div className="flex flex-wrap gap-x-6 gap-y-2">
          {entries.map(([type, values]) => (
            <div key={type}>
              <div className={labelCls} style={labelStyle}>{type.replace(/_/g, " ")}</div>
              <div className="mt-1 flex flex-wrap gap-1.5">
                {values.map((v) => (
                  <span key={v} className="rounded-full border px-2.5 py-0.5 text-[11px] font-semibold" style={borderStyle}>
                    {v}
                  </span>
                ))}
              </div>
            </div>
          ))}
        </div>
      )}
    </Section>
  );
}

function VariantImageCell({
  variant,
  onPatch,
  onUpload,
}: {
  variant: Variant;
  onPatch: (id: number, fields: Record<string, any>) => Promise<void>;
  onUpload: (variantId: number, file: File) => Promise<void>;
}) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [uploading, setUploading] = useState(false);
  const { showToast } = useApp();

  const handleFile = (f: File) => {
    if (uploading) return;
    setUploading(true);
    void onUpload(variant.id, f)
      .catch((e) => showToast(e instanceof Error ? e.message : "Upload failed. Please try again."))
      .finally(() => setUploading(false));
  };

  return (
    <div className="flex items-center gap-2">
      {variant.image_url ? (
        <ZoomableImg src={variant.image_url} alt={variant.label} className="h-11 w-11 rounded-lg border bg-white object-contain" />
      ) : (
        <div
          className="flex h-11 w-11 items-center justify-center rounded-lg border border-dashed text-center text-[9px] font-semibold"
          style={{ ...borderStyle, color: "var(--pb-on-surface-muted)" }}
        >
          None
        </div>
      )}
      <div className="flex flex-col gap-1">
        <ActionButton
          onClick={() => inputRef.current?.click()}
          className="inline-flex items-center gap-1 rounded-lg border px-2 py-1 text-[11px] font-bold"
          style={borderStyle}
        >
          {uploading ? <Loader2 className="h-3 w-3 animate-spin" /> : <Upload className="h-3 w-3" />}
          {variant.image_url ? "Replace" : "Upload"}
        </ActionButton>
        {variant.image_url && (
          <ActionButton
            onClick={async () => {
              if (!window.confirm("Remove this variant image? The main product image will be shown instead.")) return;
              await onPatch(variant.id, { image_url: null });
            }}
            className="rounded-lg border px-2 py-1 text-[11px] font-bold text-red-600 hover:bg-red-50"
            style={borderStyle}
          >
            Remove
          </ActionButton>
        )}
      </div>
      <input
        ref={inputRef}
        type="file"
        accept="image/*"
        className="hidden"
        onChange={(e) => {
          const f = e.target.files?.[0];
          if (f) handleFile(f);
          e.target.value = "";
        }}
      />
    </div>
  );
}

function VariantRow({
  variant,
  onPatch,
  onUpload,
}: {
  variant: Variant;
  onPatch: (id: number, fields: Record<string, any>) => Promise<void>;
  onUpload: (variantId: number, file: File) => Promise<void>;
}) {
  const [sku, setSku] = useState(variant.sku);
  const [label, setLabel] = useState(variant.label);
  const [weight, setWeight] = useState(String(variant.weight_grams));
  const [mrp, setMrp] = useState(String(variant.mrp_inr));
  useEffect(() => {
    setSku(variant.sku);
    setLabel(variant.label);
    setWeight(String(variant.weight_grams));
    setMrp(String(variant.mrp_inr));
  }, [variant.id]);

  const dirty =
    sku !== variant.sku || label !== variant.label ||
    weight !== String(variant.weight_grams) || mrp !== String(variant.mrp_inr);

  return (
    <tr className={variant.is_active ? "" : "opacity-50"}>
      <td className="px-3 py-2.5">
        <VariantImageCell variant={variant} onPatch={onPatch} onUpload={onUpload} />
      </td>
      <td className="px-3 py-2.5">
        <input value={sku} onChange={(e) => setSku(e.target.value)} className={`${inputCls} w-36 px-2 py-1.5 text-xs`} style={borderStyle} />
      </td>
      <td className="px-3 py-2.5">
        <input value={label} onChange={(e) => setLabel(e.target.value)} className={`${inputCls} w-32 px-2 py-1.5 text-xs`} style={borderStyle} />
      </td>
      <td className="px-3 py-2.5">
        <input type="number" min={0} value={weight} onChange={(e) => setWeight(e.target.value)} className={`${inputCls} w-24 px-2 py-1.5 text-xs`} style={borderStyle} />
      </td>
      <td className="px-3 py-2.5">
        <input type="number" min={0} step="0.01" value={mrp} onChange={(e) => setMrp(e.target.value)} className={`${inputCls} w-24 px-2 py-1.5 text-xs`} style={borderStyle} />
      </td>
      <td className="px-3 py-2.5 text-center text-xs font-semibold">
        {variant.active_shops} / {variant.total_listings}
      </td>
      <td className="px-3 py-2.5 text-center">
        <ActionButton
          onClick={async () => {
            if (variant.is_active && variant.active_shops > 0 &&
                !window.confirm(`This variant is listed by ${variant.active_shops} shop(s). Deactivate anyway?`)) {
              return;
            }
            await onPatch(variant.id, { is_active: !variant.is_active });
          }}
          className={`rounded-lg border px-2.5 py-1 text-[11px] font-bold ${
            variant.is_active ? "bg-green-100 text-green-700" : "bg-neutral-200 text-neutral-600"
          }`}
          style={borderStyle}
        >
          {variant.is_active ? "Active" : "Inactive"}
        </ActionButton>
      </td>
      <td className="px-3 py-2.5 text-right">
        <ActionButton
          onClick={() =>
            onPatch(variant.id, {
              sku,
              label,
              weight_grams: Number(weight) || 0,
              mrp_inr: Number(mrp) || 0,
            })
          }
          disabled={!dirty}
          className="pb-btn-primary rounded-lg px-3 py-1.5 text-[11px] font-bold disabled:opacity-40"
        >
          Save
        </ActionButton>
      </td>
    </tr>
  );
}

function VariantsSection({
  product,
  onPatchVariant,
  onUploadImage,
  onChanged,
}: {
  product: Product;
  onPatchVariant: (id: number, fields: Record<string, any>) => Promise<void>;
  onUploadImage: (variantId: number, file: File) => Promise<void>;
  onChanged: () => Promise<void>;
}) {
  const { showToast } = useApp();
  const [sku, setSku] = useState("");
  const [label, setLabel] = useState("");
  const [weight, setWeight] = useState("1000");
  const [mrp, setMrp] = useState("");

  return (
    <Section title="Variants" desc="Pack sizes and SKUs. Shops set their own selling prices on these. A variant image (e.g. with/without container) is shown to customers when that variant is selected; otherwise the main product image is used.">
      <div className="overflow-x-auto">
        <table className="w-full text-left text-sm">
          <thead className="text-[11px] uppercase" style={{ color: "var(--pb-on-surface-muted)" }}>
            <tr>
              <th className="px-3 py-2">Image</th>
              <th className="px-3 py-2">SKU</th>
              <th className="px-3 py-2">Label</th>
              <th className="px-3 py-2">Weight (g)</th>
              <th className="px-3 py-2">MRP ₹</th>
              <th className="px-3 py-2 text-center">Shop Listings</th>
              <th className="px-3 py-2 text-center">Status</th>
              <th className="px-3 py-2" />
            </tr>
          </thead>
          <tbody className="divide-y" style={{ borderColor: "var(--pb-border)" }}>
            {product.variants.map((v) => (
              <VariantRow key={v.id} variant={v} onPatch={onPatchVariant} onUpload={onUploadImage} />
            ))}
          </tbody>
        </table>
      </div>

      <ActionForm
        onSubmit={async () => {
          await apiFetch(`/api/admin/products/${product.id}/variants`, {
            method: "POST",
            body: JSON.stringify({ sku, label, weight_grams: Number(weight) || 0, mrp_inr: Number(mrp) || 0 }),
          });
          showToast("Variant added");
          setSku(""); setLabel(""); setWeight("1000"); setMrp("");
          await onChanged();
        }}
        className="mt-4 flex flex-wrap items-end gap-2 border-t pt-4"
        style={{ borderColor: "var(--pb-border)" }}
      >
        <div>
          <div className={labelCls} style={labelStyle}>SKU</div>
          <input required value={sku} onChange={(e) => setSku(e.target.value)} placeholder="RC-LAB-3KG" className={`${inputCls} mt-1 w-36`} style={borderStyle} />
        </div>
        <div>
          <div className={labelCls} style={labelStyle}>Label</div>
          <input required value={label} onChange={(e) => setLabel(e.target.value)} placeholder="3 kg Pack" className={`${inputCls} mt-1 w-32`} style={borderStyle} />
        </div>
        <div>
          <div className={labelCls} style={labelStyle}>Weight (g)</div>
          <input type="number" min={0} required value={weight} onChange={(e) => setWeight(e.target.value)} className={`${inputCls} mt-1 w-24`} style={borderStyle} />
        </div>
        <div>
          <div className={labelCls} style={labelStyle}>MRP ₹</div>
          <input type="number" min={0} step="0.01" required value={mrp} onChange={(e) => setMrp(e.target.value)} className={`${inputCls} mt-1 w-24`} style={borderStyle} />
        </div>
        <ActionButton type="submit" className="inline-flex items-center gap-1 rounded-xl border px-3 py-2 text-xs font-bold" style={borderStyle}>
          <Plus className="h-3.5 w-3.5" /> Add Variant
        </ActionButton>
      </ActionForm>
    </Section>
  );
}

function ImagesSection({
  product,
  onChanged,
  onUpload,
}: {
  product: Product;
  onChanged: () => Promise<void>;
  onUpload: (file: File, isPrimary: boolean) => Promise<void>;
}) {
  const { showToast } = useApp();

  const patchImage = async (imageId: number, fields: Record<string, any>) => {
    await apiFetch(`/api/admin/images/${imageId}`, { method: "PATCH", body: JSON.stringify(fields) });
    showToast("Image updated");
    await onChanged();
  };

  return (
    <Section title="Image Gallery" desc="Extra shots shown alongside the main image on the customer product page. Use 'Set as main image' to promote one; variant-level images are set in the Variants table above.">
      {product.images.length === 0 ? (
        <div className="text-xs" style={{ color: "var(--pb-on-surface-muted)" }}>
          No gallery images — the main image above is used everywhere.
        </div>
      ) : (
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          {product.images.map((img) => (
            <div key={img.id} className="rounded-xl border p-2.5" style={borderStyle}>
              <ZoomableImg src={img.image_url} alt={img.alt_text || product.name} className="h-24 w-full rounded-lg bg-white object-contain" buttonClassName="block w-full cursor-zoom-in" />
              <div className="mt-2 truncate text-[11px]" style={{ color: "var(--pb-on-surface-muted)" }}>
                {img.alt_text || img.image_url}
              </div>
              <div className="mt-2 flex items-center justify-between">
                <ActionButton
                  onClick={() => patchImage(img.id, { is_primary: true })}
                  disabled={img.is_primary}
                  className={`inline-flex items-center gap-1 rounded-lg border px-2 py-1 text-[11px] font-bold disabled:opacity-50 ${
                    img.is_primary ? "bg-amber-100 text-amber-700" : ""
                  }`}
                  style={borderStyle}
                >
                  <Star className="h-3 w-3" /> {img.is_primary ? "Main image" : "Set as main image"}
                </ActionButton>
                <ActionButton
                  onClick={async () => {
                    if (!window.confirm("Delete this image?")) return;
                    await apiFetch(`/api/admin/images/${img.id}`, { method: "DELETE" });
                    showToast("Image deleted");
                    await onChanged();
                  }}
                  className="rounded-lg border px-2 py-1 text-[11px] font-bold text-red-600 hover:bg-red-50"
                  style={borderStyle}
                >
                  <Trash2 className="h-3 w-3" />
                </ActionButton>
              </div>
            </div>
          ))}
        </div>
      )}
      <div className="mt-4">
        <ImageDropzone
          label="Drop an image or click to upload — adds to the gallery"
          onFile={(f) => onUpload(f, false)}
        />
      </div>
    </Section>
  );
}
