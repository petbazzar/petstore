"use client";

import { ActionButton } from "@/components/ActionControls";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import {
  AlertTriangle,
  ArrowLeft,
  CheckCircle2,
  ClipboardCheck,
  ImageOff,
  Package,
  RefreshCw,
  ShieldCheck,
  XCircle,
} from "lucide-react";
import { useApp } from "@/context/AppContext";
import { apiFetch } from "@/lib/api";

interface FlaggedProduct {
  id: number;
  name: string;
  slug: string;
  brand_name: string;
  category_slug: string;
  has_image: boolean;
  image_url: string | null;
  low_confidence_fields: string[];
  verified_on: string | null;
  variant_count: number;
  is_active: boolean;
}

interface ReviewCategory {
  category_id: number;
  category_name: string;
  category_slug: string;
  total_products: number;
  needs_review: number;
  flagged_products: FlaggedProduct[];
}

interface ReviewPetType {
  pet_type_id: number;
  pet_type_name: string;
  pet_type_slug: string;
  total_products: number;
  needs_review: number;
  categories: ReviewCategory[];
}

interface ReviewResponse {
  pet_types: ReviewPetType[];
  totals: { products: number; needs_review: number };
}

export default function CatalogReviewPage() {
  const { user, authLoading, showToast } = useApp();
  const isAdmin = user && user.role === "admin";

  const [data, setData] = useState<ReviewResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const load = async () => {
    setLoading(true);
    setError("");
    try {
      setData(await apiFetch<ReviewResponse>("/api/admin/catalog/review"));
    } catch (e: any) {
      setError(e.message || "Failed to load catalog review");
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
  }, [user, authLoading]);

  const approveProduct = async (id: number) => {
    await apiFetch(`/api/admin/products/${id}/approve`, { method: "POST", body: "{}" });
    showToast("Product approved — low-confidence markers cleared");
    await load();
  };

  const deactivateProduct = async (id: number) => {
    await apiFetch(`/api/admin/products/${id}/deactivate`, { method: "POST", body: "{}" });
    showToast("Product deactivated — hidden from catalog");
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
          <h1 className="mt-3 text-2xl font-extrabold">Catalog Review</h1>
          <p className="mt-1.5 text-xs" style={{ color: "var(--pb-on-surface-muted)" }}>
            This queue needs a platform admin sign-in.
          </p>
          <Link
            href="/"
            className="pb-btn-primary mt-5 inline-block w-full rounded-xl py-3 text-sm font-bold"
          >
            Go to Admin Sign In
          </Link>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen">
      <header className="border-b bg-white" style={{ borderColor: "var(--pb-border)" }}>
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3 px-5 py-4">
          <div className="flex items-center gap-3">
            <Link
              href="/"
              className="inline-flex items-center gap-1.5 rounded-lg border px-2.5 py-1.5 text-xs font-bold hover:bg-neutral-50"
              style={{ borderColor: "var(--pb-border)" }}
            >
              <ArrowLeft className="h-3.5 w-3.5" /> Admin Portal
            </Link>
            <div>
              <h1 className="text-lg font-extrabold tracking-tight">Catalog Review</h1>
              <div
                className="text-[11px] font-semibold uppercase tracking-wider"
                style={{ color: "var(--pb-secondary)" }}
              >
                Seed Pipeline Quality Gate
              </div>
            </div>
          </div>
          <ActionButton
            onClick={load}
            className="inline-flex items-center gap-1.5 rounded-xl border px-3 py-2 text-xs font-bold hover:bg-neutral-50"
            style={{ borderColor: "var(--pb-border)" }}
          >
            <RefreshCw className="h-3.5 w-3.5" /> Refresh
          </ActionButton>
        </div>
      </header>

      <main className="mx-auto max-w-6xl space-y-6 p-5 sm:p-8">
        <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
          <div className="pb-card p-5">
            <div className="text-xs font-semibold" style={{ color: "var(--pb-on-surface-muted)" }}>
              Products Uploaded
            </div>
            <div className="mt-2 text-2xl font-extrabold">{data?.totals?.products ?? "—"}</div>
            <div className="mt-1 text-xs" style={{ color: "var(--pb-on-surface-muted)" }}>
              Master catalog rows
            </div>
          </div>
          <div className="pb-card p-5">
            <div className="text-xs font-semibold" style={{ color: "var(--pb-on-surface-muted)" }}>
              Pending Review
            </div>
            <div className="mt-2 text-2xl font-extrabold" style={{ color: "var(--pb-secondary)" }}>
              {data?.totals?.needs_review ?? "—"}
            </div>
            <div className="mt-1 text-xs font-semibold" style={{ color: "var(--pb-secondary)" }}>
              Low-confidence or missing image
            </div>
          </div>
        </div>

        {error && (
          <div className="rounded-xl bg-red-50 px-3.5 py-2 text-xs font-semibold text-red-700">{error}</div>
        )}

        {loading ? (
          <div className="h-64 animate-pulse rounded-2xl bg-neutral-200/70" />
        ) : (
          <>
            {(data?.pet_types || []).length === 0 && (
              <div className="pb-card p-10 text-center text-sm" style={{ color: "var(--pb-on-surface-muted)" }}>
                <Package className="mx-auto mb-2 h-8 w-8 opacity-40" />
                No master products found in the catalog.
              </div>
            )}
            {(data?.pet_types || []).map((pt) => (
              <div key={pt.pet_type_id} className="pb-card overflow-hidden">
                <div
                  className="flex flex-wrap items-center justify-between gap-2 border-b px-5 py-4"
                  style={{ borderColor: "var(--pb-border)" }}
                >
                  <div className="flex items-center gap-2 font-extrabold">
                    <ClipboardCheck className="h-4 w-4" style={{ color: "var(--pb-primary)" }} />
                    {pt.pet_type_name}
                  </div>
                  <div className="flex items-center gap-2 text-xs font-bold">
                    <span
                      className="rounded-full px-2.5 py-0.5"
                      style={{ backgroundColor: "var(--pb-primary-soft)", color: "var(--pb-primary-soft-text)" }}
                    >
                      {pt.total_products} uploaded
                    </span>
                    <span
                      className="rounded-full px-2.5 py-0.5"
                      style={
                        pt.needs_review
                          ? { backgroundColor: "var(--pb-warning-soft)", color: "var(--pb-warning)" }
                          : { backgroundColor: "var(--pb-success-soft)", color: "var(--pb-success)" }
                      }
                    >
                      {pt.needs_review} pending review
                    </span>
                  </div>
                </div>

                <div className="divide-y" style={{ borderColor: "var(--pb-border)" }}>
                  {pt.categories.map((c) => (
                    <div key={c.category_id} className="px-5 py-4">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div className="text-sm font-bold">
                          {c.category_name}{" "}
                          <span className="font-mono text-xs font-semibold opacity-60">({c.category_slug})</span>
                        </div>
                        <div className="text-xs font-semibold" style={{ color: "var(--pb-on-surface-muted)" }}>
                          {c.total_products} uploaded &middot; {c.needs_review} pending review
                        </div>
                      </div>

                      {c.flagged_products.length === 0 ? (
                        <div
                          className="mt-3 rounded-xl px-3.5 py-2.5 text-xs font-semibold"
                          style={{ backgroundColor: "var(--pb-success-soft)", color: "var(--pb-success)" }}
                        >
                          All clear — no products awaiting review in this category.
                        </div>
                      ) : (
                        <div className="mt-3 overflow-x-auto rounded-xl border" style={{ borderColor: "var(--pb-border)" }}>
                          <table className="w-full text-left text-sm">
                            <thead
                              className="text-xs uppercase"
                              style={{ backgroundColor: "var(--pb-surface)", color: "var(--pb-on-surface-muted)" }}
                            >
                              <tr>
                                <th className="px-4 py-2.5">Product</th>
                                <th className="px-4 py-2.5">Needs Review</th>
                                <th className="px-4 py-2.5">Source</th>
                                <th className="px-4 py-2.5">Variants</th>
                                <th className="px-4 py-2.5">Actions</th>
                              </tr>
                            </thead>
                            <tbody className="divide-y" style={{ borderColor: "var(--pb-border)" }}>
                              {c.flagged_products.map((p) => (
                                <tr key={p.id}>
                                  <td className="px-4 py-3">
                                    <div className="font-bold">{p.name}</div>
                                    <div className="text-xs" style={{ color: "var(--pb-on-surface-muted)" }}>
                                      {p.brand_name} &middot; <span className="font-mono">{p.slug}</span>
                                      {!p.is_active && (
                                        <span className="ml-1.5 rounded bg-red-50 px-1.5 py-0.5 font-bold text-red-600">
                                          inactive
                                        </span>
                                      )}
                                    </div>
                                  </td>
                                  <td className="px-4 py-3">
                                    <div className="flex flex-wrap gap-1">
                                      {(p.low_confidence_fields || []).map((f) => (
                                        <span
                                          key={f}
                                          className="inline-flex items-center gap-1 rounded-lg border px-2 py-0.5 text-[11px] font-bold"
                                          style={{
                                            borderColor: "#FCD34D",
                                            backgroundColor: "var(--pb-warning-soft)",
                                            color: "var(--pb-warning)",
                                          }}
                                        >
                                          <AlertTriangle className="h-3 w-3" /> {f}
                                        </span>
                                      ))}
                                      {!p.has_image && (
                                        <span
                                          className="inline-flex items-center gap-1 rounded-lg border px-2 py-0.5 text-[11px] font-bold text-red-600"
                                          style={{ borderColor: "var(--pb-border)", backgroundColor: "var(--pb-error-soft)" }}
                                        >
                                          <ImageOff className="h-3 w-3" /> missing image
                                        </span>
                                      )}
                                    </div>
                                  </td>
                                  <td className="px-4 py-3 text-xs font-semibold">{p.verified_on || "—"}</td>
                                  <td className="px-4 py-3 text-xs font-semibold">{p.variant_count}</td>
                                  <td className="px-4 py-3">
                                    <div className="flex flex-wrap gap-1.5">
                                      <ActionButton
                                        onClick={() => approveProduct(p.id)}
                                        className="pb-btn-primary inline-flex items-center gap-1 rounded-lg px-3 py-1.5 text-xs font-bold"
                                      >
                                        <CheckCircle2 className="h-3.5 w-3.5" /> Approve
                                      </ActionButton>
                                      {p.is_active && (
                                        <ActionButton
                                          onClick={() => deactivateProduct(p.id)}
                                          className="inline-flex items-center gap-1 rounded-lg border px-3 py-1.5 text-xs font-bold text-red-600 hover:bg-red-50"
                                          style={{ borderColor: "var(--pb-border)" }}
                                        >
                                          <XCircle className="h-3.5 w-3.5" /> Deactivate
                                        </ActionButton>
                                      )}
                                    </div>
                                  </td>
                                </tr>
                              ))}
                            </tbody>
                          </table>
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              </div>
            ))}
          </>
        )}
      </main>
    </div>
  );
}
