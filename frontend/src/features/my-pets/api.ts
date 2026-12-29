import { apiFetch } from "@/lib/api";

export interface PetRecord {
  id: number;
  title: string;
  reminder_status?: "overdue" | "due_soon" | "ok";
  days_until_due?: number;
}

export interface MyPet {
  id: number;
  name: string;
  pet_type_id?: number;
  pet_type_name?: string;
  breed?: string;
  date_of_birth?: string;
  age_label?: string;
  weight_kg?: number;
  gender?: string;
  image_url?: string;
  default_pet_image?: string;
  records?: PetRecord[];
}

export interface CreatePetPayload {
  name: string;
  pet_type_id: number;
  breed?: string;
  date_of_birth?: string;
  weight_kg?: number;
  gender?: string;
}

export function getMyPets() {
  return apiFetch<{ pets: MyPet[]; pet_types?: { id: number; name: string }[] }>("/api/my-pets");
}

export function createPet(payload: CreatePetPayload) {
  return apiFetch("/api/my-pets", { method: "POST", body: JSON.stringify(payload) });
}

export function deletePet(petId: number) {
  return apiFetch(`/api/my-pets/${petId}`, { method: "DELETE" });
}

export function generatePetSchedule(petId: number) {
  return apiFetch<{ added_count?: number }>(`/api/my-pets/${petId}/generate-schedule`, { method: "POST" });
}
