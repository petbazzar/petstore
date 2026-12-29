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

export function getPets(params: URLSearchParams, signal?: AbortSignal) {
  return apiFetch<PetsPage>(`/api/pets?${params}`, { signal });
}

export function getPetsFeed(opts: { species?: string; limit: number; offset: number }, signal?: AbortSignal) {
  const p = new URLSearchParams();
  p.set("mode", "feed");
  p.set("sort", "newest");
  p.set("limit", String(opts.limit));
  p.set("offset", String(opts.offset));
  if (opts.species) p.set("species", opts.species);
  return getPets(p, signal);
}

export function getFavoritePets() {
  return apiFetch<{ pets?: PetListing[]; favorites?: PetListing[] }>("/api/pets/favorites");
}

export function getPetFilters() {
  return apiFetch<PetFiltersMeta>("/api/pets/filters");
}

export function getPetDetail(slug: string, id: string | number, viewer?: string) {
  const qs = viewer ? `?viewer=${encodeURIComponent(viewer)}` : "";
  return apiFetch<{ pet: PetListing; media?: any[] }>(`/api/pets/${encodeURIComponent(slug)}/${id}${qs}`);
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
