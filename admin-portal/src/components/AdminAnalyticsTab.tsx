"use client";

import { ActionButton } from "@/components/ActionControls";

import React, { useEffect, useState } from "react";
import {
  Eye,
  Users,
  ShoppingCart,
  Film,
  RefreshCw,
  Radio,
  MessageCircle,
  PhoneCall,
} from "lucide-react";
import { apiFetch, formatINR } from "@/lib/api";

const PAGE_LABELS: Record<string, string> = {
  home: "Home",
  pets: "Pets list",
  pet_detail: "Pet detail",
  products: "Products list",
  product_detail: "Product detail",
  services: "Services",
  cart: "Cart",
  orders: "My Orders",
  my_pets: "My Pets",
  other: "Other",
};

function Kpi({
  icon: Icon,
  label,
  value,
  sub,
}: {
  icon: any;
  label: string;
  value: React.ReactNode;
  sub?: React.ReactNode;
}) {
  return (
    <div className="pb-card p-5">
      <div className="flex items-center gap-1.5 text-xs font-semibold" style={{ color: "var(--pb-on-surface-muted)" }}>
        <Icon className="h-3.5 w-3.5" />
        {label}
      </div>
      <div className="mt-2 text-2xl font-extrabold">{value}</div>
      {sub && (
        <div className="mt-1 text-xs" style={{ color: "var(--pb-on-surface-muted)" }}>
          {sub}
        </div>
      )}
    </div>
  );
}

function Th({ children, right }: { children: React.ReactNode; right?: boolean }) {
  return (
    <th className={`px-5 py-3 text-[11px] font-bold uppercase tracking-wide ${right ? "text-right" : "text-left"}`}
      style={{ color: "var(--pb-on-surface-muted)", backgroundColor: "var(--pb-surface)" }}>
      {children}
    </th>
  );
}

function Td({ children, right, bold }: { children: React.ReactNode; right?: boolean; bold?: boolean }) {
  return (
    <td className={`px-5 py-2.5 text-xs ${right ? "text-right" : ""} ${bold ? "font-bold" : "font-medium"}`}>
      {children}
    </td>
  );
}

export function AdminAnalyticsTab({ refreshSignal = 0 }: { refreshSignal?: number }) {
  const [data, setData] = useState<any>(null);
  const [days, setDays] = useState(30);
  const [loading, setLoading] = useState(true);
  const [failed, setFailed] = useState(false);

  const load = (background = false) => {
    if (!background) setLoading(true);
    return apiFetch(`/api/admin/analytics?days=${days}`)
      .then((d) => {
        setData(d);
        setFailed(false);
      })
      .catch(() => setFailed(true))
      .finally(() => {
        if (!background) setLoading(false);
      });
  };

  useEffect(() => {
    load();
  }, [days]);

  // Live refresh: parent bumps refreshSignal on debounced `analytics` SSE
  // events — reload without the spinner.
  useEffect(() => {
    if (refreshSignal) load(true);
  }, [refreshSignal]);

  if (loading && !data) {
    return <div className="h-64 animate-pulse rounded-2xl bg-neutral-200/70" />;
  }
  if (failed && !data) {
    return (
      <div className="pb-card p-8 text-center text-sm font-semibold" style={{ color: "var(--pb-secondary)" }}>
        Could not load analytics.
        <div className="mt-3">
          <ActionButton onClick={() => load()} className="pb-btn-primary rounded-xl px-4 py-2 text-xs font-bold">
            Retry
          </ActionButton>
        </div>
      </div>
    );
  }

  const t = data?.totals || {};
  const funnel = data?.funnel || {};
  const petFunnel = data?.pet_funnel || {};
  const enquiry = data?.enquiry_detail || {};
  const daily: any[] = data?.daily || [];
  const maxViews = Math.max(1, ...daily.map((d) => d.page_views));
  const funnelSteps = [
    { label: "Unique visitors", value: funnel.unique_visitors },
    { label: "Pet / product views", value: funnel.detail_views },
    { label: "Add to cart", value: funnel.add_to_cart },
    { label: "Checkout started", value: funnel.checkout_started },
    { label: "Orders placed", value: funnel.orders },
  ];
  const petFunnelSteps = [
    { label: "Pet detail views", value: petFunnel.pet_detail_views },
    { label: "Call / WhatsApp / share taps", value: petFunnel.contact_clicks },
    { label: "Enquiries submitted", value: petFunnel.enquiries },
  ];
  const CHANNEL_LABELS: Record<string, string> = {
    call: "Calls",
    whatsapp: "WhatsApp to shop",
    share_whatsapp: "WhatsApp shares",
    share_copy: "Link copies",
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2 text-xs font-semibold" style={{ color: "var(--pb-success)" }}>
          <Radio className="h-3.5 w-3.5 animate-pulse" />
          Live — refreshes when new visits arrive
        </div>
        <div className="flex items-center gap-2">
          {[7, 30, 90].map((d) => (
            <ActionButton
              key={d}
              onClick={() => setDays(d)}
              className="rounded-lg border px-3 py-1.5 text-xs font-bold"
              style={
                days === d
                  ? { borderColor: "var(--pb-primary)", backgroundColor: "var(--pb-primary-soft)", color: "var(--pb-primary-soft-text)" }
                  : { borderColor: "var(--pb-border)", color: "var(--pb-on-surface-muted)" }
              }
            >
              {d}d
            </ActionButton>
          ))}
          <ActionButton
            onClick={() => load()}
            className="flex items-center gap-1.5 rounded-lg border px-3 py-1.5 text-xs font-bold"
            style={{ borderColor: "var(--pb-border)", color: "var(--pb-on-surface-muted)" }}
          >
            <RefreshCw className="h-3.5 w-3.5" /> Refresh
          </ActionButton>
        </div>
      </div>

      <div className="grid grid-cols-2 gap-4 lg:grid-cols-3">
        <Kpi icon={Eye} label="Site visits today" value={t.page_views?.today ?? 0}
          sub={`${t.page_views?.d7 ?? 0} in last 7d · ${t.page_views?.window ?? 0} in ${data?.window_days}d`} />
        <Kpi icon={Users} label="Unique visitors today" value={t.unique_visitors?.today ?? 0}
          sub={`${t.unique_visitors?.d7 ?? 0} in 7d · ${t.unique_visitors?.window ?? 0} in ${data?.window_days}d`} />
        <Kpi icon={ShoppingCart} label="Orders today" value={t.orders?.today ?? 0}
          sub={`${formatINR(t.gmv_inr?.today)} GMV today · ${formatINR(t.gmv_inr?.window)} in ${data?.window_days}d`} />
        <Kpi icon={Film} label="Pet views today" value={t.pet_views?.today ?? 0}
          sub={`${t.pet_views?.window ?? 0} in ${data?.window_days}d`} />
        <Kpi icon={MessageCircle} label="Enquiries today" value={t.enquiries?.today ?? 0}
          sub={
            <>
              {t.enquiries?.window ?? 0} in {data?.window_days}d
              {(t.enquiries?.pending ?? 0) > 0 && (
                <span className="font-bold" style={{ color: "var(--pb-secondary)" }}>
                  {" "}· {t.enquiries.pending} awaiting reply
                </span>
              )}
            </>
          } />
        <Kpi icon={PhoneCall} label="Contact taps today" value={t.contact_clicks?.today ?? 0}
          sub={`${t.contact_clicks?.window ?? 0} call/WhatsApp/share taps in ${data?.window_days}d`} />
      </div>

      <div className="pb-card p-5">
        <div className="mb-4 text-sm font-bold">Purchase funnel — last {data?.window_days} days</div>
        <div className="flex flex-wrap items-stretch gap-2">
          {funnelSteps.map((s, i) => {
            const prev = i > 0 ? funnelSteps[i - 1].value : null;
            const pct = prev ? Math.round((100 * (s.value || 0)) / prev) : null;
            return (
              <React.Fragment key={s.label}>
                {i > 0 && (
                  <div className="flex items-center text-xs font-bold" style={{ color: "var(--pb-on-surface-muted)" }}>
                    {pct !== null && <span className="mr-1 rounded-full px-1.5 py-0.5" style={{ backgroundColor: "var(--pb-surface)" }}>{pct}%</span>}
                    →
                  </div>
                )}
                <div className="min-w-[120px] flex-1 rounded-xl border px-3 py-2.5" style={{ borderColor: "var(--pb-border)" }}>
                  <div className="text-lg font-extrabold">{s.value ?? 0}</div>
                  <div className="text-[11px] font-semibold" style={{ color: "var(--pb-on-surface-muted)" }}>{s.label}</div>
                </div>
              </React.Fragment>
            );
          })}
        </div>
      </div>

      <div className="pb-card p-5">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
          <div className="text-sm font-bold">Pet enquiry funnel — last {data?.window_days} days</div>
          <div className="flex flex-wrap gap-1.5 text-[11px] font-bold">
            {Object.entries(enquiry.click_channels || {}).map(([ch, n]) => (
              <span key={ch} className="rounded-full px-2 py-0.5" style={{ backgroundColor: "var(--pb-surface)", color: "var(--pb-on-surface-muted)" }}>
                {CHANNEL_LABELS[ch] || ch}: {n as number}
              </span>
            ))}
          </div>
        </div>
        <div className="flex flex-wrap items-stretch gap-2">
          {petFunnelSteps.map((s, i) => {
            const prev = i > 0 ? petFunnelSteps[i - 1].value : null;
            const pct = prev ? Math.round((100 * (s.value || 0)) / prev) : null;
            return (
              <React.Fragment key={s.label}>
                {i > 0 && (
                  <div className="flex items-center text-xs font-bold" style={{ color: "var(--pb-on-surface-muted)" }}>
                    {pct !== null && <span className="mr-1 rounded-full px-1.5 py-0.5" style={{ backgroundColor: "var(--pb-surface)" }}>{pct}%</span>}
                    →
                  </div>
                )}
                <div className="min-w-[120px] flex-1 rounded-xl border px-3 py-2.5" style={{ borderColor: "var(--pb-border)" }}>
                  <div className="text-lg font-extrabold">{s.value ?? 0}</div>
                  <div className="text-[11px] font-semibold" style={{ color: "var(--pb-on-surface-muted)" }}>{s.label}</div>
                </div>
              </React.Fragment>
            );
          })}
        </div>
        <div className="mt-3 flex flex-wrap gap-1.5 text-[11px] font-bold">
          {["new", "contacted", "closed"].map((st) => (
            <span
              key={st}
              className="rounded-full px-2.5 py-1 capitalize"
              style={
                st === "new"
                  ? { backgroundColor: "var(--pb-secondary-soft)", color: "var(--pb-secondary-soft-text)" }
                  : { backgroundColor: "var(--pb-surface)", color: "var(--pb-on-surface-muted)" }
              }
            >
              {st}: {(enquiry.by_status || {})[st] || 0}
            </span>
          ))}
        </div>
      </div>

      <div className="grid grid-cols-1 gap-6 xl:grid-cols-2">
        <div className="pb-card overflow-hidden">
          <div className="border-b px-5 py-4 font-bold" style={{ borderColor: "var(--pb-border)" }}>
            Enquiries by shop — last {data?.window_days} days
          </div>
          <table className="w-full">
            <thead>
              <tr><Th>Shop</Th><Th right>Enquiries</Th><Th right>Awaiting reply</Th></tr>
            </thead>
            <tbody className="divide-y" style={{ borderColor: "var(--pb-border)" }}>
              {(enquiry.by_shop || []).map((s: any) => (
                <tr key={s.id}>
                  <Td bold>{s.shop_name} <span className="font-medium opacity-60">· {s.locality}</span></Td>
                  <Td right>{s.enquiries}</Td>
                  <Td right>
                    {s.pending > 0 ? (
                      <span className="rounded-full px-2 py-0.5 font-bold" style={{ backgroundColor: "var(--pb-secondary-soft)", color: "var(--pb-secondary-soft-text)" }}>
                        {s.pending}
                      </span>
                    ) : 0}
                  </Td>
                </tr>
              ))}
              {!(enquiry.by_shop || []).length && (
                <tr><td colSpan={3} className="px-5 py-6 text-center text-xs" style={{ color: "var(--pb-on-surface-muted)" }}>No enquiries in this window.</td></tr>
              )}
            </tbody>
          </table>
        </div>

        <div className="pb-card overflow-hidden">
          <div className="border-b px-5 py-4 font-bold" style={{ borderColor: "var(--pb-border)" }}>
            Recent enquiries
          </div>
          <div className="divide-y px-5" style={{ borderColor: "var(--pb-border)" }}>
            {(enquiry.recent || []).map((e: any) => (
              <div key={e.id} className="flex flex-wrap items-center justify-between gap-2 py-3 text-xs">
                <div>
                  <span className="font-bold">{e.customer_name}</span>
                  <span className="opacity-70"> enquired about </span>
                  <span className="font-bold">{e.pet_name}</span>
                  <span className="opacity-60"> ({e.breed}) · {e.shop_name}</span>
                </div>
                <div className="flex items-center gap-2">
                  <span
                    className="rounded-full px-2 py-0.5 font-bold capitalize"
                    style={
                      e.status === "new"
                        ? { backgroundColor: "var(--pb-secondary-soft)", color: "var(--pb-secondary-soft-text)" }
                        : e.status === "contacted"
                        ? { backgroundColor: "var(--pb-primary-soft)", color: "var(--pb-primary-soft-text)" }
                        : { backgroundColor: "var(--pb-surface)", color: "var(--pb-on-surface-muted)" }
                    }
                  >
                    {e.status}
                  </span>
                  <span className="opacity-60">{new Date(e.created_at).toLocaleString()}</span>
                </div>
              </div>
            ))}
            {!(enquiry.recent || []).length && (
              <div className="py-6 text-center text-xs" style={{ color: "var(--pb-on-surface-muted)" }}>No enquiries yet.</div>
            )}
          </div>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-6 xl:grid-cols-2">
        <div className="pb-card overflow-hidden">
          <div className="border-b px-5 py-4 font-bold" style={{ borderColor: "var(--pb-border)" }}>
            Visits by page — last {data?.window_days} days
          </div>
          <table className="w-full">
            <thead>
              <tr><Th>Page</Th><Th right>Visits</Th><Th right>Unique visitors</Th></tr>
            </thead>
            <tbody className="divide-y" style={{ borderColor: "var(--pb-border)" }}>
              {(data?.pages || []).map((p: any) => (
                <tr key={p.page}>
                  <Td bold>{PAGE_LABELS[p.page] || p.page}</Td>
                  <Td right>{p.views}</Td>
                  <Td right>{p.unique_visitors}</Td>
                </tr>
              ))}
              {!(data?.pages || []).length && (
                <tr><td colSpan={3} className="px-5 py-6 text-center text-xs" style={{ color: "var(--pb-on-surface-muted)" }}>No visits recorded yet.</td></tr>
              )}
            </tbody>
          </table>
        </div>

        <div className="pb-card overflow-hidden">
          <div className="border-b px-5 py-4 font-bold" style={{ borderColor: "var(--pb-border)" }}>
            Top pet listings
          </div>
          <table className="w-full">
            <thead>
              <tr><Th>Pet</Th><Th right>Views</Th><Th right>Enquiries</Th><Th right>Favorites</Th></tr>
            </thead>
            <tbody className="divide-y" style={{ borderColor: "var(--pb-border)" }}>
              {(data?.top_pets || []).map((p: any) => (
                <tr key={p.id}>
                  <Td bold>{p.pet_name} <span className="font-medium opacity-60">· {p.breed} ({p.species})</span></Td>
                  <Td right>{p.views_count}</Td>
                  <Td right>{p.enquiries}</Td>
                  <Td right>{p.favorites}</Td>
                </tr>
              ))}
              {!(data?.top_pets || []).length && (
                <tr><td colSpan={4} className="px-5 py-6 text-center text-xs" style={{ color: "var(--pb-on-surface-muted)" }}>No pet listings yet.</td></tr>
              )}
            </tbody>
          </table>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-6 xl:grid-cols-2">
        <div className="pb-card overflow-hidden">
          <div className="border-b px-5 py-4 font-bold" style={{ borderColor: "var(--pb-border)" }}>
            Daily activity — last {data?.window_days} days
          </div>
          <div className="max-h-96 overflow-y-auto">
            <table className="w-full">
              <thead className="sticky top-0">
                <tr><Th>Date</Th><Th>Visits</Th><Th right>Uniques</Th><Th right>Orders</Th><Th right>GMV</Th><Th right>Pet views</Th><Th right>Contact taps</Th><Th right>Enquiries</Th></tr>
              </thead>
              <tbody className="divide-y" style={{ borderColor: "var(--pb-border)" }}>
                {[...daily].reverse().map((d) => (
                  <tr key={d.date}>
                    <Td bold>{d.date}</Td>
                    <td className="px-5 py-2.5">
                      <div className="flex items-center gap-2">
                        <div className="h-2 rounded-full" style={{ width: `${Math.max(2, (100 * d.page_views) / maxViews)}%`, backgroundColor: "var(--pb-primary)", minWidth: 2 }} />
                        <span className="text-xs font-bold">{d.page_views}</span>
                      </div>
                    </td>
                    <Td right>{d.unique_visitors}</Td>
                    <Td right>{d.orders}</Td>
                    <Td right>{d.gmv_inr ? formatINR(d.gmv_inr) : "—"}</Td>
                    <Td right>{d.pet_views}</Td>
                    <Td right>{d.contact_clicks}</Td>
                    <Td right>{d.enquiries}</Td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        <div className="pb-card overflow-hidden">
          <div className="border-b px-5 py-4 font-bold" style={{ borderColor: "var(--pb-border)" }}>
            Top products purchased — last {data?.window_days} days
          </div>
          <table className="w-full">
            <thead>
              <tr><Th>Product</Th><Th right>Qty sold</Th><Th right>Revenue</Th></tr>
            </thead>
            <tbody className="divide-y" style={{ borderColor: "var(--pb-border)" }}>
              {(data?.top_products || []).map((p: any) => (
                <tr key={p.product_name}>
                  <Td bold>{p.product_name}</Td>
                  <Td right>{p.qty}</Td>
                  <Td right>{formatINR(p.revenue_inr)}</Td>
                </tr>
              ))}
              {!(data?.top_products || []).length && (
                <tr><td colSpan={3} className="px-5 py-6 text-center text-xs" style={{ color: "var(--pb-on-surface-muted)" }}>No purchases in this window.</td></tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
