import { apiFetch } from "@/lib/api";

export interface PetListing {
  id: number;
  slug: string;
  pet_name?: string;
  breed_name: string;
  species_name?: string;
  age_label?: string;
  gender?: string;
  color?: string;
  price_inr?: number;
  male_price_inr?: number;
  female_price_inr?: number;
  price_type?: "fixed" | "negotiable" | "contact_for_price";
  availability_status?: string;
  health_verified_by_platform?: boolean;
  favorites_count?: number;
  is_favorited?: boolean;
  shop_name: string;
  shop_locality?: string;
  shop_city?: string;
  thumbnail_url?: string;
  main_video?: { url: string } | null;
}

export interface PetFiltersMeta {
  species?: { slug: string; name: string }[];
  breeds?: any[];
  shops?: any[];
  locations?: any[];
}

export interface PetsPage {
  pets: PetListing[];
  has_more?: boolean;
}

const inr = (v: number) => `₹${Number(v).toLocaleString("en-IN")}`;

// Pair listings can carry a bundle price (price_inr) plus per-sex prices;
// everything else shows the single listing price.
export function petPriceLabel(
  pet: PetListing,
  opts: { contactLabel?: string; negotiableSuffix?: string } = {}
): string {
  const contact = opts.contactLabel ?? "Contact shop for price";
  const neg = pet.price_type === "negotiable" ? (opts.negotiableSuffix ?? " (Negotiable)") : "";
  if (pet.price_type === "contact_for_price") return contact;
  if (pet.gender === "Pair" && (pet.male_price_inr || pet.female_price_inr)) {
    const parts: string[] = [];
    if (pet.price_inr) parts.push(`Pair ${inr(pet.price_inr)}`);
    if (pet.male_price_inr) parts.push(`Male ${inr(pet.male_price_inr)}`);
    if (pet.female_price_inr) parts.push(`Female ${inr(pet.female_price_inr)}`);
    return parts.join(" · ") + neg;
  }
  return pet.price_inr ? inr(pet.price_inr) + neg : contact;
}

export function getPets(params: URLSearchParams, signal?: AbortSignal) {
  return apiFetch<PetsPage>(`/api/pets?${params}`, { signal });
}

export function getPetsFeed(opts: { species?: string; limit: number; offset: number; shopId?: number | null }, signal?: AbortSignal) {
  const p = new URLSearchParams();
  p.set("mode", "feed");
  p.set("sort", "newest");
  p.set("limit", String(opts.limit));
  p.set("offset", String(opts.offset));
  if (opts.species) p.set("species", opts.species);
  if (opts.shopId) p.set("shop_id", String(opts.shopId));
  return getPets(p, signal);
}

export function getFavoritePets() {
  return apiFetch<{ pets?: PetListing[]; favorites?: PetListing[] }>("/api/pets/favorites");
}

export function getPetFilters(shopId?: number | null) {
  return apiFetch<PetFiltersMeta>(`/api/pets/filters${shopId ? `?shop_id=${shopId}` : ""}`);
}

export function getPetDetail(slug: string, id: string | number, viewer?: string, shopId?: number | null) {
  const p = new URLSearchParams();
  if (viewer) p.set("viewer", viewer);
  if (shopId) p.set("shop_id", String(shopId));
  const qs = p.toString();
  return apiFetch<{ pet: PetListing; media?: any[] }>(`/api/pets/${encodeURIComponent(slug)}/${id}${qs ? `?${qs}` : ""}`);
}

export function togglePetFavorite(petId: number) {
  return apiFetch<{ favorited: boolean; favorites_count: number }>(`/api/pets/${petId}/favorite`, { method: "POST" });
}

export function sendPetEnquiry(
  petId: number,
  body: { customer_name: string; customer_phone: string; customer_email?: string; message: string }
) {
  return apiFetch(`/api/pets/${petId}/enquiries`, { method: "POST", body: JSON.stringify(body) });
}
