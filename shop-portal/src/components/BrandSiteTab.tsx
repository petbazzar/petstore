"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { apiFetch, API_BASE } from "@/lib/api";
import { ActionButton } from "@/components/ActionControls";
import { useApp } from "@/context/AppContext";
import {
  ArrowRight,
  CheckCircle2,
  Clock,
  Copy,
  Download,
  Globe,
  Link2,
  MessageCircle,
  Pencil,
  QrCode,
  ShieldCheck,
  ShoppingBag,
  Sparkles,
  Store,
  Upload,
  X,
} from "lucide-react";
import * as QRCode from "qrcode";

interface Storefront {
  subdomain: string | null;
  status: "pending" | "approved" | "rejected" | null;
  url: string | null;
  requested_at: string | null;
  reviewed_at: string | null;
  admin_notes: string | null;
  brand_logo_url: string | null;
  brand_color: string | null;
  brand_primary: string | null;
  brand_secondary: string | null;
  brand_tagline: string | null;
  brand_hero_headline: string | null;
  brand_hero_text: string | null;
  brand_hero_cta: string | null;
  brand_hero_image_url: string | null;
}

type BrandColors = Record<string, { primary: string; accent: string }>;

interface Availability {
  name: string;
  available: boolean;
  reason: string | null;
}

export function BrandSiteTab() {
  const { showToast } = useApp();
  const [loading, setLoading] = useState(true);
  const [shopName, setShopName] = useState("");
  const [storefront, setStorefront] = useState<Storefront | null>(null);
  const [colors, setColors] = useState<BrandColors>({});
  const [wizard, setWizard] = useState(false);
  const [step, setStep] = useState(0);

  const [sub, setSub] = useState("");
  const [check, setCheck] = useState<Availability | null>(null);
  const [checking, setChecking] = useState(false);
  const [logoFile, setLogoFile] = useState<File | null>(null);
  const [logoPreview, setLogoPreview] = useState<string | null>(null);
  const [color, setColor] = useState("teal");
  const [customPrimary, setCustomPrimary] = useState("");
  const [customSecondary, setCustomSecondary] = useState("");
  const [tagline, setTagline] = useState("");
  const [heroHeadline, setHeroHeadline] = useState("");
  const [heroText, setHeroText] = useState("");
  const [heroCta, setHeroCta] = useState("");
  const [heroFile, setHeroFile] = useState<File | null>(null);
  const [heroPreview, setHeroPreview] = useState<string | null>(null);
  const [qrUrl, setQrUrl] = useState<string | null>(null);
  const [editingBrand, setEditingBrand] = useState(false);
  const seq = useRef(0);

  const load = useCallback(async () => {
    try {
      const res = await apiFetch<{ shop_name: string; storefront: Storefront; brand_colors: BrandColors }>(
        "/api/shop/storefront"
      );
      setShopName(res.shop_name);
      setStorefront(res.storefront);
      setColors(res.brand_colors || {});
      setColor(res.storefront.brand_color && res.brand_colors?.[res.storefront.brand_color] ? res.storefront.brand_color : "teal");
      setCustomPrimary(res.storefront.brand_primary || "");
      setCustomSecondary(res.storefront.brand_secondary || "");
      setTagline(res.storefront.brand_tagline || "");
      setHeroHeadline(res.storefront.brand_hero_headline || "");
      setHeroText(res.storefront.brand_hero_text || "");
      setHeroCta(res.storefront.brand_hero_cta || "");
      setHeroPreview(res.storefront.brand_hero_image_url);
      setSub(res.storefront.subdomain || "");
      setLogoPreview(res.storefront.brand_logo_url);
      setWizard(!res.storefront.subdomain);
    } catch (e: any) {
      showToast(e?.message || "Could not load your shop site");
    } finally {
      setLoading(false);
    }
  }, [showToast]);

  useEffect(() => {
    void load();
  }, [load]);

  // Debounced availability check while typing in the wizard.
  useEffect(() => {
    if (!wizard || step !== 0) return;
    const value = sub.trim().toLowerCase();
    const mySeq = ++seq.current;
    setCheck(null);
    if (value.length < 3) {
      setChecking(false);
      return;
    }
    setChecking(true);
    const t = setTimeout(async () => {
      try {
        const res = await apiFetch<Availability>(`/api/shop/storefront/availability?name=${encodeURIComponent(value)}`);
        if (seq.current === mySeq) setCheck(res);
      } catch {
        if (seq.current === mySeq) setCheck(null);
      } finally {
        if (seq.current === mySeq) setChecking(false);
      }
    }, 350);
    return () => clearTimeout(t);
  }, [sub, wizard, step]);

  // QR data URL for the approved site's address.
  useEffect(() => {
    if (!storefront?.url || storefront.status !== "approved") return;
    QRCode.toDataURL(storefront.url, { width: 512, margin: 1 })
      .then(setQrUrl)
      .catch(() => setQrUrl(null));
  }, [storefront?.url, storefront?.status]);

  const pickLogo = (f: File | null) => {
    setLogoFile(f);
    if (!f) return;
    const r = new FileReader();
    r.onload = () => setLogoPreview(String(r.result));
    r.readAsDataURL(f);
  };

  const uploadLogo = async () => {
    if (!logoFile) return;
    const fd = new FormData();
    fd.append("file", logoFile);
    const res = await fetch(`${API_BASE}/api/shop/storefront/logo`, {
      method: "POST",
      headers: { Authorization: `Bearer ${localStorage.getItem("pb_token") || ""}` },
      body: fd,
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(data.detail || "Logo upload failed");
    setLogoFile(null);
  };

  const pickHero = (f: File | null) => {
    setHeroFile(f);
    if (!f) return;
    const r = new FileReader();
    r.onload = () => setHeroPreview(String(r.result));
    r.readAsDataURL(f);
  };

  const uploadHero = async () => {
    if (!heroFile) return;
    const fd = new FormData();
    fd.append("file", heroFile);
    const res = await fetch(`${API_BASE}/api/shop/storefront/logo?kind=hero`, {
      method: "POST",
      headers: { Authorization: `Bearer ${localStorage.getItem("pb_token") || ""}` },
      body: fd,
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(data.detail || "Banner upload failed");
    setHeroFile(null);
  };

  const heroBody = {
    brand_hero_headline: heroHeadline,
    brand_hero_text: heroText,
    brand_hero_cta: heroCta,
  };

  const submitWizard = async () => {
    await uploadLogo();
    await uploadHero();
    const body: Record<string, string> = { brand_color: color, brand_tagline: tagline, brand_primary: customPrimary, brand_secondary: customSecondary, ...heroBody };
    if (sub.trim() && sub.trim().toLowerCase() !== storefront?.subdomain) body.subdomain = sub.trim();
    await apiFetch("/api/shop/storefront", { method: "PATCH", body: JSON.stringify(body) });
    showToast("Shop site sent for admin approval — we'll review it shortly.");
    setWizard(false);
    setCheck(null);
    await load();
  };

  const saveBranding = async () => {
    await uploadLogo();
    await uploadHero();
    await apiFetch("/api/shop/storefront", {
      method: "PATCH",
      body: JSON.stringify({ brand_color: color, brand_tagline: tagline, brand_primary: customPrimary, brand_secondary: customSecondary, ...heroBody }),
    });
    showToast("Branding updated");
    setEditingBrand(false);
    setLogoFile(null);
    setHeroFile(null);
    await load();
  };

  const cancelRequest = async () => {
    await apiFetch("/api/shop/storefront", { method: "PATCH", body: JSON.stringify({ action: "cancel" }) });
    showToast("Request cancelled");
    await load();
  };

  const copyLink = async () => {
    if (!storefront?.url) return;
    await navigator.clipboard.writeText(storefront.url);
    showToast("Link copied");
  };

  const whatsappShare = () => {
    if (!storefront?.url) return;
    const text = `Order pet supplies from ${shopName} on our own site: ${storefront.url}`;
    window.open(`https://wa.me/?text=${encodeURIComponent(text)}`, "_blank");
  };

  // A5-style promo poster: QR + shop name + tagline + UYIMO partner strip.
  const downloadPoster = async () => {
    const url = storefront?.url;
    if (!url || !shopName) return;
    const draw = async (withLogo: boolean) => {
      const canvas = document.createElement("canvas");
      canvas.width = 640;
      canvas.height = 900;
      const ctx = canvas.getContext("2d")!;
      const brand = colors[storefront.brand_color || "teal"] || { primary: "#0f766e", accent: "#14b8a6" };
      ctx.fillStyle = "#ffffff";
      ctx.fillRect(0, 0, 640, 900);
      ctx.fillStyle = brand.primary;
      ctx.fillRect(0, 0, 640, 150);
      let logoImg: HTMLImageElement | null = null;
      if (withLogo && storefront.brand_logo_url) {
        logoImg = await new Promise((res) => {
          const img = new Image();
          img.crossOrigin = "anonymous";
          img.onload = () => res(img);
          img.onerror = () => res(null);
          img.src = storefront.brand_logo_url!;
        });
      }
      if (logoImg) {
        ctx.save();
        ctx.beginPath();
        ctx.arc(320, 75, 44, 0, Math.PI * 2);
        ctx.clip();
        ctx.drawImage(logoImg, 276, 31, 88, 88);
        ctx.restore();
      } else {
        ctx.fillStyle = "#ffffff";
        ctx.font = "700 34px system-ui, sans-serif";
        ctx.textAlign = "center";
        ctx.fillText(shopName, 320, 88);
      }
      ctx.fillStyle = "#111827";
      ctx.font = "800 36px system-ui, sans-serif";
      ctx.textAlign = "center";
      if (logoImg) ctx.fillText(shopName, 320, 210);
      else ctx.fillText(shopName, 320, 140);
      const qrData = await QRCode.toDataURL(url, { width: 420, margin: 1 });
      const qr = await new Promise<HTMLImageElement>((res, rej) => {
        const img = new Image();
        img.onload = () => res(img);
        img.onerror = rej;
        img.src = qrData;
      });
      ctx.drawImage(qr, 110, 260, 420, 420);
      ctx.fillStyle = "#374151";
      ctx.font = "600 24px system-ui, sans-serif";
      ctx.fillText(storefront.brand_tagline || "Scan to order from us", 320, 740);
      ctx.fillStyle = brand.primary;
      ctx.font = "700 22px system-ui, sans-serif";
      ctx.fillText(url.replace(/^https?:\/\//, ""), 320, 782);
      ctx.fillStyle = "#f3f4f6";
      ctx.fillRect(0, 830, 640, 70);
      ctx.fillStyle = "#6b7280";
      ctx.font = "600 20px system-ui, sans-serif";
      ctx.fillText("in partnership with UYIMO · uyimo.in", 320, 874);
      return canvas;
    };
    let canvas: HTMLCanvasElement;
    try {
      canvas = await draw(true);
      canvas.toDataURL(); // throws if the logo tainted the canvas
    } catch {
      canvas = await draw(false);
    }
    const a = document.createElement("a");
    a.href = canvas.toDataURL("image/png");
    a.download = `${storefront.subdomain}-poster.png`;
    a.click();
  };

  const preset = colors[color] || { primary: "#0f766e", accent: "#14b8a6" };
  // Custom hexes win over the selected swatch — same rule as the backend.
  const brand = customPrimary
    ? { primary: customPrimary, accent: customSecondary || customPrimary }
    : preset;
  const canNext = step === 0 ? Boolean(check?.available) : true;
  const domain = sub.trim() ? `${sub.trim().toLowerCase()}.uyimo.in` : `yourname.uyimo.in`;

  if (loading) {
    return (
      <div className="pb-card p-10 text-center text-sm font-semibold" style={{ color: "var(--pb-on-surface-muted)" }}>
        Loading your shop site…
      </div>
    );
  }

  const previewHeader = (
    <div className="overflow-hidden rounded-2xl border shadow-xl" style={{ borderColor: "var(--pb-border)" }}>
      {/* mock browser chrome — makes "your own website" tangible */}
      <div className="flex items-center gap-2 border-b bg-neutral-100 px-3 py-2" style={{ borderColor: "var(--pb-border)" }}>
        <div className="flex shrink-0 gap-1">
          <span className="h-2.5 w-2.5 rounded-full bg-red-400" />
          <span className="h-2.5 w-2.5 rounded-full bg-amber-400" />
          <span className="h-2.5 w-2.5 rounded-full bg-emerald-400" />
        </div>
        <div className="flex min-w-0 flex-1 items-center gap-1.5 rounded-full bg-white px-3 py-1 text-[11px] font-semibold text-neutral-600">
          <ShieldCheck size={11} className="shrink-0 text-emerald-500" />
          <span className="truncate">{domain}</span>
        </div>
      </div>
      <div className="px-4 pb-4 pt-5 text-center" style={{ background: brand.primary }}>
        {logoPreview ? (
          // eslint-disable-next-line @next/next/no-img-element
          <img src={logoPreview} alt="logo" className="mx-auto h-14 w-14 rounded-full border-2 border-white object-cover" />
        ) : (
          <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-full bg-white text-lg font-extrabold" style={{ color: brand.primary }}>
            {(shopName || "S").charAt(0).toUpperCase()}
          </div>
        )}
        <div className="mt-2 text-base font-extrabold text-white">{shopName || "Your Shop"}</div>
        <div className="text-[11px] font-semibold text-white/80">{tagline || "Everything your pet needs"}</div>
      </div>
      <div className="space-y-2 bg-white p-4">
        {["Dry Food 1kg", "Chew Treats", "Grooming Combo"].map((p) => (
          <div key={p} className="flex items-center justify-between rounded-xl border px-3 py-2">
            <div className="flex items-center gap-2">
              <div className="h-8 w-8 rounded-lg" style={{ background: `${brand.accent}33` }} />
              <span className="text-xs font-semibold">{p}</span>
            </div>
            <span className="text-xs font-bold" style={{ color: brand.primary }}>₹—</span>
          </div>
        ))}
      </div>
      <div className="bg-neutral-50 px-4 py-2 text-center text-[10px] font-semibold text-neutral-500">
        Powered by UYIMO
      </div>
    </div>
  );

  const customColorRow = (
    <div className="mt-3 flex flex-wrap items-center gap-3 rounded-xl border p-3" style={{ borderColor: "var(--pb-border)" }}>
      <span className="text-[11px] font-bold" style={{ color: "var(--pb-on-surface-muted)" }}>Or your own:</span>
      {[
        { label: "Primary", val: customPrimary, set: setCustomPrimary, fb: preset.primary },
        { label: "Secondary", val: customSecondary, set: setCustomSecondary, fb: preset.accent },
      ].map(({ label, val, set, fb }) => (
        <label key={label} className="flex items-center gap-1.5 text-[11px] font-bold" style={{ color: "var(--pb-on-surface-muted)" }}>
          <input
            type="color"
            value={val || fb}
            onChange={(e) => set(e.target.value)}
            className="h-8 w-10 shrink-0 cursor-pointer rounded-lg border bg-white p-0.5"
            style={{ borderColor: "var(--pb-border)" }}
          />
          <span className="flex flex-col gap-0.5">
            {label}
            <input
              type="text"
              value={val}
              placeholder={fb}
              onChange={(e) => set(e.target.value.startsWith("#") ? e.target.value : `#${e.target.value}`)}
              className="w-20 rounded border px-1.5 py-0.5 font-mono text-[10px] outline-none"
              style={{ borderColor: "var(--pb-border)" }}
            />
          </span>
        </label>
      ))}
      {customPrimary && (
        <button
          type="button"
          onClick={() => { setCustomPrimary(""); setCustomSecondary(""); }}
          className="text-[11px] font-bold underline"
          style={{ color: "var(--pb-primary)" }}
        >
          Use preset colors
        </button>
      )}
    </div>
  );

  // Home hero card overrides — the big banner at the top of the shop site.
  const heroFields = (
    <div className="space-y-3 rounded-xl border p-3" style={{ borderColor: "var(--pb-border)" }}>
      <div className="text-[11px] font-bold" style={{ color: "var(--pb-on-surface-muted)" }}>
        Home page banner card (optional — leave blank for the defaults)
      </div>
      <input
        value={heroHeadline}
        onChange={(e) => setHeroHeadline(e.target.value.slice(0, 140))}
        placeholder={`Headline — e.g. Welcome to ${shopName || "your shop"}`}
        className="w-full rounded-xl border px-3 py-2 text-xs outline-none"
        style={{ borderColor: "var(--pb-border)" }}
      />
      <textarea
        value={heroText}
        onChange={(e) => setHeroText(e.target.value.slice(0, 240))}
        placeholder="Intro line under the headline (your tagline shows if blank)"
        rows={2}
        className="w-full resize-none rounded-xl border px-3 py-2 text-xs outline-none"
        style={{ borderColor: "var(--pb-border)" }}
      />
      <input
        value={heroCta}
        onChange={(e) => setHeroCta(e.target.value.slice(0, 40))}
        placeholder={`Button label — e.g. Shop ${shopName || "your shop"}`}
        className="w-full rounded-xl border px-3 py-2 text-xs outline-none"
        style={{ borderColor: "var(--pb-border)" }}
      />
      <div className="flex items-center gap-3">
        {heroPreview ? (
          // eslint-disable-next-line @next/next/no-img-element
          <img src={heroPreview} alt="banner preview" className="h-14 w-24 rounded-lg border object-cover" />
        ) : (
          <div className="flex h-14 w-24 items-center justify-center rounded-lg border-2 border-dashed text-neutral-400">
            <Upload size={16} />
          </div>
        )}
        <label className="cursor-pointer rounded-full border px-4 py-2 text-xs font-bold" style={{ borderColor: "var(--pb-border)" }}>
          {heroPreview ? "Change banner image" : "Banner image"}
          <input type="file" accept="image/*" className="hidden" onChange={(e) => pickHero(e.target.files?.[0] || null)} />
        </label>
      </div>
    </div>
  );

  // ---------- Wizard ----------
  if (wizard) {
    return (
      <div className="pb-card space-y-6 p-6 lg:max-w-5xl">
        <div className="relative overflow-hidden rounded-2xl p-5 text-white" style={{ background: `linear-gradient(120deg, ${brand.primary}, ${brand.accent})` }}>
          <div className="flex items-center gap-2 text-base font-extrabold">
            <Sparkles size={16} /> Your shop. Your site.
          </div>
          <p className="mt-1 max-w-md text-xs leading-5 text-white/85">
            Claim <span className="font-extrabold">{domain}</span> with your logo and colors — customers see only your products, pets &amp; services. Free, and we review every site before it goes live.
          </p>
        </div>

        {/* why it helps — sell the idea before the form */}
        <div className="grid gap-2 sm:grid-cols-3">
          {[
            { icon: Link2, hue: "#2563eb", tint: "#eff6ff", title: "Your own link", text: "happypaws.uyimo.in — easy to say, on your board, bills & bags" },
            { icon: Store, hue: "#0d9488", tint: "#f0fdfa", title: "Only your shop", text: "Visitors see your products, pets & services — no other sellers" },
            { icon: QrCode, hue: "#d97706", tint: "#fffbeb", title: "Free promo kit", text: "QR code + printable poster — orders arrive in your Orders tab as usual" },
          ].map(({ icon: Icon, hue, tint, title, text }) => (
            <div key={title} className="rounded-2xl border p-3" style={{ borderColor: `${hue}33`, background: tint }}>
              <div className="flex h-7 w-7 items-center justify-center rounded-lg" style={{ background: hue }}>
                <Icon size={14} className="text-white" />
              </div>
              <div className="mt-2 text-xs font-extrabold" style={{ color: hue }}>{title}</div>
              <p className="mt-0.5 text-[11px] leading-4 text-neutral-600">{text}</p>
            </div>
          ))}
        </div>

        <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_300px]">
        <div className="space-y-6">
        <div className="flex items-center gap-2 text-[11px] font-bold">
          {["Address", "Branding", "Preview"].map((s, i) => {
            const done = i < step;
            const active = i === step;
            return (
              <span key={s} className="flex items-center gap-1.5 rounded-full px-3 py-1"
                style={active
                  ? { background: "var(--pb-primary)", color: "#fff" }
                  : done
                    ? { background: "#ecfdf5", color: "#059669" }
                    : { border: "1px solid var(--pb-border)", color: "var(--pb-on-surface-muted)" }}>
                {done ? <CheckCircle2 size={12} /> : `${i + 1}.`} {s}
              </span>
            );
          })}
        </div>

        {step === 0 && (
          <div className="space-y-3">
            <label className="text-xs font-bold">Pick your site address</label>
            <div className="flex items-stretch overflow-hidden rounded-xl border" style={{ borderColor: "var(--pb-border)" }}>
              <input
                value={sub}
                onChange={(e) => setSub(e.target.value.replace(/[^a-zA-Z0-9-]/g, "").slice(0, 30))}
                placeholder="happypaws"
                className="min-w-0 flex-1 px-3 py-2 text-xs lowercase outline-none"
              />
              <span className="flex items-center px-3 text-sm font-extrabold text-white" style={{ background: "var(--pb-primary)" }}>.uyimo.in</span>
            </div>
            <div className="min-h-5 text-xs font-semibold">
              {checking && <span style={{ color: "var(--pb-on-surface-muted)" }}>Checking…</span>}
              {!checking && check?.available && (
                <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2.5 py-1 text-emerald-700"><CheckCircle2 size={13} /> {domain} is yours</span>
              )}
              {!checking && check && !check.available && (
                <span className="inline-flex items-center gap-1 rounded-full bg-red-50 px-2.5 py-1 text-red-600"><X size={13} /> {check.reason}</span>
              )}
            </div>
            {storefront?.status === "approved" && (
              <div className="flex items-start gap-2 rounded-xl border border-amber-200 bg-amber-50 p-3 text-[11px] font-semibold leading-4 text-amber-800">
                <Clock size={13} className="mt-0.5 shrink-0" />
                Changing your address pauses your site until the new name is approved. Logo, color &amp; tagline edits apply instantly.
              </div>
            )}
          </div>
        )}

        {step === 1 && (
          <div className="space-y-5">
            <div>
              <label className="text-xs font-bold">Shop logo (shows on your site)</label>
              <div className="mt-2 flex items-center gap-3">
                {logoPreview ? (
                  // eslint-disable-next-line @next/next/no-img-element
                  <img src={logoPreview} alt="logo preview" className="h-16 w-16 rounded-full border object-cover" />
                ) : (
                  <div className="flex h-16 w-16 items-center justify-center rounded-full border-2 border-dashed text-neutral-400">
                    <Upload size={18} />
                  </div>
                )}
                <label className="cursor-pointer rounded-full border px-4 py-2 text-xs font-bold" style={{ borderColor: "var(--pb-border)" }}>
                  Choose image
                  <input type="file" accept="image/*" className="hidden" onChange={(e) => pickLogo(e.target.files?.[0] || null)} />
                </label>
              </div>
            </div>
            <div>
              <label className="text-xs font-bold">Brand color</label>
              <div className="mt-2 flex flex-wrap gap-2">
                {Object.entries(colors).map(([key, c]) => (
                  <button
                    key={key}
                    type="button"
                    onClick={() => setColor(key)}
                    title={key}
                    className={`h-9 w-9 rounded-full border-4 ${color === key ? "border-neutral-800" : "border-transparent"}`}
                    style={{ background: c.primary }}
                  />
                ))}
              </div>
              {customColorRow}
            </div>
            <div>
              <label className="text-xs font-bold">Tagline (optional)</label>
              <input
                value={tagline}
                onChange={(e) => setTagline(e.target.value.slice(0, 120))}
                placeholder="Everything your pet needs"
                className="mt-2 w-full rounded-xl border px-3 py-2 text-xs outline-none" style={{ borderColor: "var(--pb-border)" }}
              />
            </div>
            {heroFields}
          </div>
        )}

        {step === 2 && (
          <div className="grid gap-5 sm:grid-cols-2">
            <div>
              <div className="text-xs font-bold">This is your site</div>
              <div className="mt-1 flex items-center gap-1.5 text-sm font-extrabold" style={{ color: "var(--pb-primary)" }}>
                <Globe size={14} /> {domain}
              </div>
              <p className="mt-2 text-xs leading-5" style={{ color: "var(--pb-on-surface-muted)" }}>
                Share it on WhatsApp, print it on your bags — customers who visit see only your shop. UYIMO shows as your delivery partner.
              </p>
            </div>
            <div className="lg:hidden">{previewHeader}</div>
          </div>
        )}

        <div className="flex items-center justify-between border-t pt-4" style={{ borderColor: "var(--pb-border)" }}>
          <div>
            {storefront?.subdomain && (
              <ActionButton type="button" onClick={() => setWizard(false)} className="text-xs font-bold underline" style={{ color: "var(--pb-on-surface-muted)" }}>
                Back
              </ActionButton>
            )}
          </div>
          <div className="flex gap-2">
            {step > 0 && (
              <ActionButton type="button" onClick={() => setStep(step - 1)} className="rounded-full border px-4 py-2 text-xs font-bold" style={{ borderColor: "var(--pb-border)" }}>
                Previous
              </ActionButton>
            )}
            {step < 2 && (
              <ActionButton type="button" disabled={!canNext} onClick={() => setStep(step + 1)}
                className="rounded-full px-4 py-2 text-xs font-bold text-white disabled:opacity-40" style={{ background: "var(--pb-primary)" }}>
                Next
              </ActionButton>
            )}
            {step === 2 && (
              <ActionButton type="button" onClick={submitWizard}
                className="rounded-full px-4 py-2 text-xs font-bold text-white" style={{ background: "var(--pb-primary)" }}>
                Submit for review
              </ActionButton>
            )}
          </div>
        </div>
        </div>

        {/* live preview beside the form — updates as they type */}
        <div className="hidden lg:block">
          <div className="sticky top-4 space-y-2">
            <div className="text-xs font-bold" style={{ color: "var(--pb-on-surface-muted)" }}>
              Live preview — updates as you type
            </div>
            {previewHeader}
          </div>
        </div>
        </div>
      </div>
    );
  }

  // ---------- Status cards ----------
  const status = storefront?.status;
  return (
    <div className="max-w-2xl space-y-4">
      {status === "pending" && (
        <div className="pb-card space-y-3 p-6">
          <div className="flex items-center gap-2 text-base font-extrabold">
            <span className="flex h-8 w-8 items-center justify-center rounded-full bg-amber-100">
              <Clock size={16} className="text-amber-600" />
            </span>
            Your shop site is under review
          </div>
          <div className="flex items-center gap-1.5 text-sm font-bold" style={{ color: "var(--pb-primary)" }}>
            <Globe size={14} /> {storefront?.subdomain}.uyimo.in
          </div>
          <p className="text-xs" style={{ color: "var(--pb-on-surface-muted)" }}>
            Submitted {storefront?.requested_at ? new Date(storefront.requested_at).toLocaleString() : "recently"}. UYIMO reviews every site before it goes live.
          </p>
          <div className="flex flex-wrap items-center gap-2 rounded-2xl border p-3 text-[11px] font-bold" style={{ borderColor: "var(--pb-border)", color: "var(--pb-on-surface-muted)" }}>
            <span className="flex items-center gap-1 text-emerald-600"><CheckCircle2 size={12} /> Request sent</span>
            <ArrowRight size={12} />
            <span className="flex items-center gap-1 text-amber-600"><Clock size={12} /> UYIMO is reviewing</span>
            <ArrowRight size={12} />
            <span>Site goes live — share away</span>
          </div>
          <div className="flex gap-2">
            <ActionButton type="button" onClick={() => { setWizard(true); setStep(0); }}
              className="rounded-full border px-4 py-2 text-xs font-bold" style={{ borderColor: "var(--pb-border)" }}>
              <Pencil size={12} className="mr-1 inline" /> Edit request
            </ActionButton>
            <ActionButton type="button" onClick={cancelRequest}
              className="rounded-full border px-4 py-2 text-xs font-bold text-red-600" style={{ borderColor: "var(--pb-border)" }}>
              Cancel request
            </ActionButton>
          </div>
        </div>
      )}

      {status === "rejected" && (
        <div className="pb-card space-y-3 border-red-200 p-6">
          <div className="flex items-center gap-2 text-base font-extrabold text-red-600">
            <X size={18} /> Request not approved
          </div>
          <p className="text-xs" style={{ color: "var(--pb-on-surface-muted)" }}>
            {storefront?.admin_notes || "This site name couldn't be approved. Pick a different one and resubmit."}
          </p>
          <ActionButton type="button" onClick={() => { setWizard(true); setStep(0); }}
            className="rounded-full px-4 py-2 text-xs font-bold text-white" style={{ background: "var(--pb-primary)" }}>
            Try another name
          </ActionButton>
        </div>
      )}

      {status === "approved" && (
        <div className="pb-card overflow-hidden">
          <div className="p-5 text-white" style={{ background: `linear-gradient(120deg, ${brand.primary}, ${brand.accent})` }}>
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2 text-sm font-extrabold">
                <Sparkles size={15} /> Your shop site
              </div>
              <span className="flex items-center gap-1.5 rounded-full bg-white/20 px-3 py-1 text-[11px] font-extrabold tracking-wide">
                <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-emerald-300" /> LIVE
              </span>
            </div>
            <div className="mt-1.5 flex items-center gap-1.5 text-lg font-extrabold">
              <Globe size={16} /> {storefront?.url}
            </div>
          </div>
          <div className="space-y-5 p-6">

          <div className="flex flex-wrap gap-2">
            <ActionButton type="button" onClick={copyLink} className="inline-flex items-center gap-1.5 rounded-full border px-4 py-2 text-xs font-bold" style={{ borderColor: "var(--pb-border)" }}>
              <Copy size={13} /> Copy link
            </ActionButton>
            <ActionButton type="button" onClick={whatsappShare} className="inline-flex items-center gap-1.5 rounded-full border px-4 py-2 text-xs font-bold" style={{ borderColor: "var(--pb-border)" }}>
              <MessageCircle size={13} /> Share on WhatsApp
            </ActionButton>
            {qrUrl && (
              <>
                <a href={qrUrl} download={`${storefront?.subdomain}-qr.png`} className="inline-flex items-center gap-1.5 rounded-full border px-4 py-2 text-xs font-bold" style={{ borderColor: "var(--pb-border)" }}>
                  <Download size={13} /> QR code
                </a>
                <ActionButton type="button" onClick={downloadPoster} className="inline-flex items-center gap-1.5 rounded-full px-4 py-2 text-xs font-bold text-white" style={{ background: "var(--pb-primary)" }}>
                  <Download size={13} /> Print poster
                </ActionButton>
              </>
            )}
          </div>

          {qrUrl && (
            <div className="flex items-start gap-4 rounded-2xl border p-4" style={{ borderColor: "var(--pb-border)" }}>
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img src={qrUrl} alt="Site QR code" className="h-28 w-28 rounded-xl border" />
              <p className="text-xs leading-5" style={{ color: "var(--pb-on-surface-muted)" }}>
                Print the poster or QR for your counter and bags — customers who scan it land on your site and see only your shop. Their orders still come to you through UYIMO.
              </p>
            </div>
          )}

          {/* how to use it — turn the live link into footfall */}
          <div>
            <div className="text-xs font-bold" style={{ color: "var(--pb-on-surface-muted)" }}>Ways to spread the word</div>
            <div className="mt-2 grid gap-2 sm:grid-cols-3">
              {[
                { icon: MessageCircle, hue: "#16a34a", text: "Post the link on your WhatsApp status & customer groups" },
                { icon: QrCode, hue: "#7c3aed", text: "Keep the QR at your billing counter — one scan opens your shop" },
                { icon: ShoppingBag, hue: "#d97706", text: "Print the poster on bags & bills so every order advertises" },
              ].map(({ icon: Icon, hue, text }) => (
                <div key={text} className="flex items-start gap-2 rounded-2xl border p-3" style={{ borderColor: `${hue}33`, background: `${hue}0d` }}>
                  <Icon size={14} className="mt-0.5 shrink-0" style={{ color: hue }} />
                  <span className="text-[11px] font-semibold leading-4 text-neutral-600">{text}</span>
                </div>
              ))}
            </div>
          </div>

          <div className="border-t pt-4" style={{ borderColor: "var(--pb-border)" }}>
            <button type="button" onClick={() => setEditingBrand(!editingBrand)} className="text-xs font-bold underline" style={{ color: "var(--pb-primary)" }}>
              {editingBrand ? "Hide branding editor" : "Edit logo, color & tagline"}
            </button>
            {editingBrand && (
              <div className="mt-3 space-y-4">
                <p className="rounded-xl bg-neutral-50 px-3 py-2 text-[11px] font-semibold leading-4" style={{ color: "var(--pb-on-surface-muted)" }}>
                  Logo, color &amp; tagline update on your live site instantly. Changing the address needs a fresh review and pauses the site meanwhile.
                </p>
                <div className="flex items-center gap-3">
                  {logoPreview ? (
                    // eslint-disable-next-line @next/next/no-img-element
                    <img src={logoPreview} alt="logo" className="h-14 w-14 rounded-full border object-cover" />
                  ) : (
                    <div className="flex h-14 w-14 items-center justify-center rounded-full border-2 border-dashed text-neutral-400"><Upload size={16} /></div>
                  )}
                  <label className="cursor-pointer rounded-full border px-4 py-2 text-xs font-bold" style={{ borderColor: "var(--pb-border)" }}>
                    Change logo
                    <input type="file" accept="image/*" className="hidden" onChange={(e) => pickLogo(e.target.files?.[0] || null)} />
                  </label>
                </div>
                <div className="flex flex-wrap gap-2">
                  {Object.entries(colors).map(([key, c]) => (
                    <button key={key} type="button" onClick={() => setColor(key)} title={key}
                      className={`h-8 w-8 rounded-full border-4 ${color === key ? "border-neutral-800" : "border-transparent"}`}
                      style={{ background: c.primary }} />
                  ))}
                </div>
                {customColorRow}
                <input value={tagline} onChange={(e) => setTagline(e.target.value.slice(0, 120))} placeholder="Tagline" className="w-full rounded-xl border px-3 py-2 text-xs outline-none" style={{ borderColor: "var(--pb-border)" }} />
                {heroFields}
                <div className="flex gap-2">
                  <ActionButton type="button" onClick={saveBranding} className="rounded-full px-4 py-2 text-xs font-bold text-white" style={{ background: "var(--pb-primary)" }}>
                    Save branding
                  </ActionButton>
                  <ActionButton type="button" onClick={() => { setWizard(true); setStep(0); }} className="rounded-full border px-4 py-2 text-xs font-bold" style={{ borderColor: "var(--pb-border)" }}>
                    Change address (re-reviewed)
                  </ActionButton>
                </div>
              </div>
            )}
          </div>
          </div>
        </div>
      )}
    </div>
  );
}
