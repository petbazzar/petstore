"use client";

import React, { useEffect, useState } from "react";
import { Heart, Plus, CheckCircle2, Calendar, Syringe, Scale, Pill } from "lucide-react";
import { StorefrontHeader } from "@/components/StorefrontHeader";
import { StorefrontFooter } from "@/components/StorefrontFooter";
import { useApp } from "@/context/AppContext";
import { apiFetch } from "@/lib/api";

export default function MyPetsPage() {
  const { user, setAuthModalOpen, showToast } = useApp();
  const [pets, setPets] = useState<any[]>([]);
  const [petTypes, setPetTypes] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [showAddPet, setShowAddPet] = useState(false);

  const [petName, setPetName] = useState("");
  const [petTypeId, setPetTypeId] = useState(1);
  const [breed, setBreed] = useState("");
  const [ageMonths, setAgeMonths] = useState(12);
  const [weightKg, setWeightKg] = useState("10");

  const [recordPetId, setRecordPetId] = useState<number | null>(null);
  const [recType, setRecType] = useState("vaccination");
  const [recTitle, setRecTitle] = useState("");
  const [recDate, setRecDate] = useState("");

  const loadPets = () => {
    if (!user) {
      setLoading(false);
      return;
    }
    setLoading(true);
    apiFetch("/api/my-pets")
      .then((res) => {
        setPets(res.pets || []);
        setPetTypes(res.pet_types || []);
        if (res.pet_types?.[0]) setPetTypeId(res.pet_types[0].id);
      })
      .catch(console.error)
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    loadPets();
  }, [user]);

  const handleAddPet = async (e: React.FormEvent) => {
    e.preventDefault();
    await apiFetch("/api/my-pets", {
      method: "POST",
      body: JSON.stringify({
        name: petName,
        pet_type_id: Number(petTypeId),
        breed,
        age_months: Number(ageMonths),
        weight_kg: Number(weightKg),
      }),
    });
    setPetName("");
    setBreed("");
    setShowAddPet(false);
    showToast("Pet profile added!");
    loadPets();
  };

  const handleAddRecord = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!recordPetId) return;
    await apiFetch(`/api/my-pets/${recordPetId}/records`, {
      method: "POST",
      body: JSON.stringify({
        record_type: recType,
        title: recTitle,
        due_date: recDate || null,
      }),
    });
    setRecTitle("");
    setRecDate("");
    setRecordPetId(null);
    showToast("Health reminder saved!");
    loadPets();
  };

  const toggleRecord = async (recId: number) => {
    await apiFetch(`/api/my-pets/records/${recId}/toggle`, { method: "PATCH" });
    loadPets();
  };

  const iconFor = (type: string) => {
    if (type === "vaccination") return <Syringe className="h-4 w-4" />;
    if (type === "medication") return <Pill className="h-4 w-4" />;
    if (type === "weight") return <Scale className="h-4 w-4" />;
    return <Calendar className="h-4 w-4" />;
  };

  return (
    <div className="min-h-screen flex flex-col">
      <StorefrontHeader />

      <main className="mx-auto w-full max-w-6xl flex-1 px-4 py-8 sm:px-6">
        <div className="mb-6 flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-extrabold tracking-tight sm:text-3xl">My Pets &amp; Health Hub</h1>
            <p className="mt-1 text-sm" style={{ color: "var(--pb-on-surface-muted)" }}>
              Track vaccinations, medication reminders, weight logs, and upcoming vet/grooming visits.
            </p>
          </div>
          {user && (
            <button
              onClick={() => setShowAddPet(!showAddPet)}
              className="pb-btn-primary inline-flex items-center gap-1.5 rounded-xl px-4 py-2.5 text-xs font-bold sm:text-sm"
            >
              <Plus className="h-4 w-4" /> Add Pet Profile
            </button>
          )}
        </div>

        {!user ? (
          <div className="pb-card p-10 text-center">
            <Heart className="mx-auto h-10 w-10 opacity-35" />
            <h2 className="mt-3 text-lg font-bold">Sign in to manage your pet profiles</h2>
            <p className="mt-1 text-sm" style={{ color: "var(--pb-on-surface-muted)" }}>
              Demo Customer account already includes profiles for Bruno (Labrador) and Milo (British Shorthair).
            </p>
            <button onClick={() => setAuthModalOpen(true)} className="pb-btn-primary mt-5 rounded-xl px-6 py-2.5 text-sm font-bold">
              Sign In
            </button>
          </div>
        ) : (
          <>
            {showAddPet && (
              <form onSubmit={handleAddPet} className="pb-card mb-6 grid grid-cols-1 gap-4 p-6 sm:grid-cols-5">
                <input
                  required
                  placeholder="Pet Name (e.g. Bella)"
                  value={petName}
                  onChange={(e) => setPetName(e.target.value)}
                  className="rounded-xl border px-3 py-2 text-sm"
                  style={{ borderColor: "var(--pb-border)" }}
                />
                <select
                  value={petTypeId}
                  onChange={(e) => setPetTypeId(Number(e.target.value))}
                  className="rounded-xl border px-3 py-2 text-sm"
                  style={{ borderColor: "var(--pb-border)" }}
                >
                  {petTypes.map((pt) => (
                    <option key={pt.id} value={pt.id}>{pt.name}</option>
                  ))}
                </select>
                <input
                  required
                  placeholder="Breed (e.g. Beagle)"
                  value={breed}
                  onChange={(e) => setBreed(e.target.value)}
                  className="rounded-xl border px-3 py-2 text-sm"
                  style={{ borderColor: "var(--pb-border)" }}
                />
                <input
                  type="number"
                  placeholder="Weight (kg)"
                  value={weightKg}
                  onChange={(e) => setWeightKg(e.target.value)}
                  className="rounded-xl border px-3 py-2 text-sm"
                  style={{ borderColor: "var(--pb-border)" }}
                />
                <button type="submit" className="pb-btn-primary rounded-xl py-2 text-sm font-bold">
                  Save Pet
                </button>
              </form>
            )}

            {loading ? (
              <div className="h-64 animate-pulse rounded-2xl bg-neutral-200/70" />
            ) : (
              <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
                {pets.map((pet) => (
                  <div key={pet.id} className="pb-card overflow-hidden">
                    <div className="flex items-center gap-4 border-b p-5" style={{ borderColor: "var(--pb-border)", backgroundColor: "var(--pb-surface)" }}>
                      <img
                        src={pet.image_url || pet.default_pet_image}
                        alt={pet.name}
                        className="h-20 w-20 rounded-2xl object-cover shadow-sm"
                      />
                      <div className="flex-1">
                        <div className="flex items-center gap-2">
                          <h2 className="text-xl font-extrabold">{pet.name}</h2>
                          <span className="rounded-full px-2.5 py-0.5 text-xs font-bold" style={{ backgroundColor: "var(--pb-primary-soft)", color: "var(--pb-primary-soft-text)" }}>
                            {pet.pet_type_name}
                          </span>
                        </div>
                        <div className="mt-1 text-xs font-medium" style={{ color: "var(--pb-on-surface-muted)" }}>
                          {pet.breed} &middot; {pet.age_months} mos &middot; {pet.weight_kg} kg
                        </div>
                      </div>
                      <button
                        onClick={() => setRecordPetId(recordPetId === pet.id ? null : pet.id)}
                        className="rounded-xl border bg-white px-3 py-1.5 text-xs font-bold hover:border-[var(--pb-primary)]"
                        style={{ borderColor: "var(--pb-border)" }}
                      >
                        + Reminder
                      </button>
                    </div>

                    {recordPetId === pet.id && (
                      <form onSubmit={handleAddRecord} className="grid grid-cols-1 gap-2 border-b bg-neutral-50 p-4 sm:grid-cols-4" style={{ borderColor: "var(--pb-border)" }}>
                        <select value={recType} onChange={(e) => setRecType(e.target.value)} className="rounded-lg border bg-white px-2 py-1.5 text-xs">
                          <option value="vaccination">Vaccination</option>
                          <option value="medication">Medication</option>
                          <option value="weight">Weight</option>
                          <option value="appointment">Appointment</option>
                        </select>
                        <input required placeholder="Title" value={recTitle} onChange={(e) => setRecTitle(e.target.value)} className="rounded-lg border bg-white px-2.5 py-1.5 text-xs sm:col-span-2" />
                        <button type="submit" className="pb-btn-primary rounded-lg py-1.5 text-xs font-bold">Add</button>
                      </form>
                    )}

                    <div className="divide-y p-5" style={{ borderColor: "var(--pb-border)" }}>
                      {(pet.records || []).map((rec: any) => (
                        <div key={rec.id} className="flex items-center justify-between gap-3 py-3 first:pt-0 last:pb-0">
                          <div className="flex items-center gap-3">
                            <button
                              onClick={() => toggleRecord(rec.id)}
                              className={`flex h-7 w-7 items-center justify-center rounded-full border ${
                                rec.completed ? "border-transparent text-white" : "bg-white"
                              }`}
                              style={rec.completed ? { backgroundColor: "var(--pb-primary)" } : { borderColor: "var(--pb-border)" }}
                            >
                              {rec.completed ? <CheckCircle2 className="h-4 w-4" /> : iconFor(rec.record_type)}
                            </button>
                            <div>
                              <div className={`text-sm font-bold ${rec.completed ? "line-through opacity-50" : ""}`}>
                                {rec.title}
                              </div>
                              <div className="text-xs capitalize" style={{ color: "var(--pb-on-surface-muted)" }}>
                                {rec.record_type} {rec.due_date ? `· Due ${rec.due_date}` : ""} {rec.notes ? `· ${rec.notes}` : ""}
                              </div>
                            </div>
                          </div>
                          {rec.value_text && (
                            <span className="rounded-lg px-2.5 py-1 text-xs font-bold" style={{ backgroundColor: "var(--pb-surface)" }}>
                              {rec.value_text}
                            </span>
                          )}
                        </div>
                      ))}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </>
        )}
      </main>

      <StorefrontFooter />
    </div>
  );
}
