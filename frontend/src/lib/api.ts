export const API_BASE = process.env.NEXT_PUBLIC_API_URL || "";

export class ApiError extends Error {
  constructor(message: string, public readonly status: number, public readonly code?: string) {
    super(message);
    this.name = "ApiError";
  }
}

export async function apiFetch<T = any>(
  path: string,
  options: RequestInit & { token?: string | null } = {}
): Promise<T> {
  const { token, headers, ...rest } = options;
  const authHeader: Record<string, string> = {};
  const effectiveToken =
    token !== undefined
      ? token
      : typeof window !== "undefined"
      ? localStorage.getItem("pb_token")
      : null;

  if (effectiveToken) {
    authHeader["Authorization"] = `Bearer ${effectiveToken}`;
  }

  const res = await fetch(`${API_BASE}${path}`, {
    ...rest,
    headers: {
      "Content-Type": "application/json",
      ...authHeader,
      ...(headers as Record<string, string>),
    },
    cache: "no-store",
  });

  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    let code: string | undefined;
    try {
      const err = await res.json();
      if (err.detail && typeof err.detail === "object" && !Array.isArray(err.detail)) {
        code = err.detail.code;
        detail = err.detail.message || detail;
      } else {
        detail = err.detail || detail;
      }
    } catch {}
    throw new ApiError(detail, res.status, code);
  }
  return res.json();
}

export function formatINR(amount: number | string | null | undefined, maximumFractionDigits = 0): string {
  const num = Number(amount || 0);
  return new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits,
  }).format(num);
}

// Imported catalogs often store the full product title as the variant label.
// For card display prefer a short label — the raw label when brief, the
// pack weight when it isn't, truncated as a last resort.
export function variantDisplayLabel(label: string | null | undefined, weightGrams?: number | null): string {
  const l = (label || "").trim();
  if (l && l.length <= 30) return l;
  const w = Number(weightGrams || 0);
  if (w >= 1000) {
    const kg = w / 1000;
    return `${Number.isInteger(kg) ? kg : kg.toFixed(1)} kg`;
  }
  if (w > 0) return `${w} g`;
  return l ? `${l.slice(0, 30).trimEnd()}…` : "";
}
