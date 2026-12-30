"use client";

import React, { useEffect, useState } from "react";
import {
  Bell,
  PawPrint,
  Plus,
  Trash2,
  User,
  Weight,
} from "lucide-react";
import { ActionButton, ActionForm } from "@/components/ActionControls";
import { EmptyState, RowSkeleton, Sheet } from "@/components/mobile/ui";
import { createPet, deletePet, generatePetSchedule } from "@/features/my-pets/api";
import { useStorefrontRequest } from "@/lib/useStorefrontRequest";
import { useApp } from "@/context/AppContext";

const PET_TYPES = [
  { id: 1, name: "Dog" },
  { id: 2, name: "Cat" },
];

export default function MobileMyPets() {
  const { user, authLoading, setAuthModalOpen, showToast } = useApp();
  const { data, loading, retry } = useStorefrontRequest(user ? "/api/my-pets" : null);
  const [addOpen, setAddOpen] = useState(false);
  const [saving, setSaving] = useState(false);
  const [petName, setPetName] = useState("");
  const [petTypeId, setPetTypeId] = useState(1);
  const [breed, setBreed] = useState("");
  const [dob, setDob] = useState("");
  const [weightKg, setWeightKg] = useState("");
  const [gender, setGender] = useState("Male");
  const [petTypes, setPetTypes] = useState<any[]>(PET_TYPES);

  const pets: any[] = data?.pets || [];

  useEffect(() => {
    // Use server-provided pet types if the API returns them with the list.
    if (data?.pet_types?.length) setPetTypes(data.pet_types);
  }, [data]);

  if (authLoading) return null;

  if (!user) {
    return (
      <EmptyState icon={<User className="h-7 w-7" />} title="Sign in to manage your pets" body="Create pet profiles to get care reminders and tailored product picks.">
        <ActionButton onClick={() => setAuthModalOpen(true)} className="pb-btn-primary rounded-xl px-6 py-3 text-sm font-bold">Sign in</ActionButton>
      </EmptyState>
    );
  }

  const addPet = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    try {
      await createPet({
        name: petName,
        pet_type_id: petTypeId,
        breed,
        date_of_birth: dob || undefined,
        weight_kg: weightKg ? Number(weightKg) : undefined,
        gender,
      });
      showToast(`${petName} added!`);
      setAddOpen(false);
      setPetName("");
      setBreed("");
      setDob("");
      setWeightKg("");
      retry();
    } catch (err: any) {
      showToast(err?.message || "Could not add pet");
    } finally {
      setSaving(false);
    }
  };

  const removePet = async (pet: any) => {
    if (!confirm(`Remove ${pet.name}'s profile and health records?`)) return;
    try {
      await deletePet(pet.id);
      showToast(`${pet.name} removed`);
      retry();
    } catch {
      showToast("Could not remove pet");
    }
  };

  const generateSchedule = async (pet: any) => {
    try {
      const res = await generatePetSchedule(pet.id);
      showToast(res.added_count ? `Added ${res.added_count} care reminders for ${pet.name}` : `${pet.name} already has all reminders`);
      retry();
    } catch {
      showToast("Could not generate schedule");
    }
  };

  return (
    <div className="px-4 py-4 pb-8">
      <div className="flex items-center justify-between">
        <h1 className="text-xl font-extrabold tracking-tight">My Pets</h1>
        <ActionButton onClick={() => setAddOpen(true)} className="pb-btn-primary inline-flex items-center gap-1.5 rounded-xl px-4 py-2.5 text-xs font-bold">
          <Plus className="h-4 w-4" /> Add Pet
        </ActionButton>
      </div>

      {loading && (
        <div className="mt-4 space-y-3.5">
          {Array.from({ length: 3 }).map((_, i) => <RowSkeleton key={i} lines={3} />)}
        </div>
      )}

      {!loading && pets.length === 0 && (
        <EmptyState icon={<PawPrint className="h-7 w-7" />} title="No pets yet" body="Add your pet to get vaccination reminders, diet picks and faster service bookings.">
          <ActionButton onClick={() => setAddOpen(true)} className="pb-btn-primary rounded-xl px-6 py-3 text-sm font-bold">Add your first pet</ActionButton>
        </EmptyState>
      )}

      <div className="mt-4 space-y-3.5">
        {pets.map((pet: any) => {
          const records: any[] = pet.records || [];
          const due = records.filter((r: any) => r.reminder_status === "overdue" || r.reminder_status === "due_soon");
          return (
            <div key={pet.id} className="pb-card overflow-hidden">
              <div className="flex gap-3.5 p-4">
                <div className="h-16 w-16 shrink-0 overflow-hidden rounded-2xl bg-neutral-100">
                  {(pet.image_url || pet.default_pet_image) && (
                    <img src={pet.image_url || pet.default_pet_image} alt={pet.name} className="h-full w-full object-cover" />
                  )}
                </div>
                <div className="min-w-0 flex-1">
                  <div className="text-base font-extrabold">{pet.name}</div>
                  <div className="mt-0.5 text-xs" style={{ color: "var(--pb-on-surface-muted)" }}>
                    {[pet.breed, pet.pet_type_name, pet.age_label].filter(Boolean).join(" · ")}
                  </div>
                  {pet.weight_kg && (
                    <div className="mt-0.5 inline-flex items-center gap-1 text-[11px]" style={{ color: "var(--pb-on-surface-muted)" }}>
                      <Weight className="h-3 w-3" /> {pet.weight_kg} kg
                    </div>
                  )}
                </div>
                <ActionButton aria-label="Remove pet" onClick={() => removePet(pet)} className="h-fit rounded-lg p-2 text-red-500">
                  <Trash2 className="h-4 w-4" />
                </ActionButton>
              </div>

              {due.length > 0 && (
                <div className="border-t px-4 py-2.5" style={{ borderColor: "var(--pb-border)" }}>
                  {due.slice(0, 3).map((r: any) => (
                    <div key={r.id} className="flex items-center gap-1.5 py-0.5 text-[11px] font-semibold" style={{ color: r.reminder_status === "overdue" ? "#dc2626" : "#b45309" }}>
                      <Bell className="h-3 w-3" />
                      {r.title} — {r.reminder_status === "overdue" ? `overdue ${Math.abs(r.days_until_due)}d` : r.days_until_due === 0 ? "due today" : `due in ${r.days_until_due}d`}
                    </div>
                  ))}
                </div>
              )}

              <button
                type="button"
                onClick={() => generateSchedule(pet)}
                className="w-full border-t py-2.5 text-xs font-bold"
                style={{ borderColor: "var(--pb-border)", color: "var(--pb-primary)" }}
              >
                Generate care schedule
              </button>
            </div>
          );
        })}
      </div>

      {/* Add pet sheet */}
      <Sheet open={addOpen} onClose={() => setAddOpen(false)} title="Add your pet">
        <ActionForm onSubmit={addPet} className="space-y-3.5">
          <label className="block text-xs font-bold">
            Pet name *
            <input required value={petName} onChange={(e) => setPetName(e.target.value)} className="mt-1 w-full rounded-xl border px-3 py-3 text-sm" style={{ borderColor: "var(--pb-border)" }} placeholder="e.g. Bruno" />
          </label>
          <div className="grid grid-cols-2 gap-2.5">
            {petTypes.length > 1 && (
              <label className="block text-xs font-bold">
                Type *
                <select value={petTypeId} onChange={(e) => setPetTypeId(Number(e.target.value))} className="mt-1 w-full rounded-xl border px-3 py-3 text-sm font-normal" style={{ borderColor: "var(--pb-border)" }}>
                  {petTypes.map((t: any) => <option key={t.id} value={t.id}>{t.name}</option>)}
                </select>
              </label>
            )}
            <label className="block text-xs font-bold">
              Gender
              <select value={gender} onChange={(e) => setGender(e.target.value)} className="mt-1 w-full rounded-xl border px-3 py-3 text-sm font-normal" style={{ borderColor: "var(--pb-border)" }}>
                <option>Male</option>
                <option>Female</option>
              </select>
            </label>
          </div>
          <label className="block text-xs font-bold">
            Breed
            <input value={breed} onChange={(e) => setBreed(e.target.value)} className="mt-1 w-full rounded-xl border px-3 py-3 text-sm" style={{ borderColor: "var(--pb-border)" }} placeholder="e.g. Beagle" />
          </label>
          <div className="grid grid-cols-2 gap-2.5">
            <label className="block text-xs font-bold">
              Date of birth
              <input type="date" value={dob} max={new Date().toISOString().slice(0, 10)} onChange={(e) => setDob(e.target.value)} className="mt-1 w-full rounded-xl border px-3 py-3 text-sm font-normal" style={{ borderColor: "var(--pb-border)" }} />
            </label>
            <label className="block text-xs font-bold">
              Weight (kg)
              <input inputMode="decimal" value={weightKg} onChange={(e) => setWeightKg(e.target.value.replace(/[^0-9.]/g, ""))} className="mt-1 w-full rounded-xl border px-3 py-3 text-sm font-normal" style={{ borderColor: "var(--pb-border)" }} placeholder="e.g. 8.5" />
            </label>
          </div>
          <ActionButton type="submit" disabled={saving} className="pb-btn-primary w-full rounded-xl py-3.5 text-sm font-extrabold">
            {saving ? "Saving…" : "Add pet"}
          </ActionButton>
        </ActionForm>
      </Sheet>
    </div>
  );
}
