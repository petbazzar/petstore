"use client";

import React, { useEffect, useState } from "react";
import { CheckCircle2, XCircle, ShieldCheck, Plus, Film, Tags } from "lucide-react";
import { apiFetch } from "@/lib/api";

export function AdminPetDiscoveryTab({ onToast }: { onToast: (msg: string) => void }) {
  const [data, setData] = useState<any>({ listings: [], breeds: [], breed_requests: [] });
  const [species, setSpecies] = useState<any[]>([]);
  const [subTab, setSubTab] = useState<"listings" | "breed_requests" | "breeds">("listings");
  const [loading, setLoading] = useState(true);

  const [newSpeciesId, setNewSpeciesId] = useState(1);
  const [newBreedName, setNewBreedName] = useState("");
  const [newOrigin, setNewOrigin] = useState("");
  const [newSize, setNewSize] = useState("Medium");
  const [newDesc, setNewDesc] = useState("");

  const load = () => {
    setLoading(true);
    Promise.all([apiFetch("/api/admin/pet-discovery"), apiFetch("/api/pets/filters")])
      .then(([d, f]) => {
        setData(d);
        setSpecies(f.species || []);
      })
      .catch((e) => onToast(e.message || "Failed to load Pet Discovery admin data"))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    load();
  }, []);

  const reviewListing = async (id: number, action: string, verifyHealth?: boolean) => {
    let notes = "";
    if (action === "reject" || action === "modifications_requested") {
      notes = prompt(`Enter reason / notes for ${action}:`) || "";
    }
    try {
      await apiFetch(`/api/admin/pets/${id}/review`, {
        method: "PATCH",
        body: JSON.stringify({
          action,
          admin_review_notes: notes,
          health_verified_by_platform: verifyHealth,
        }),
      });
      onToast(`Listing #${id} updated (${action})`);
      load();
    } catch (e: any) {
      onToast(e.message || "Review failed");
    }
  };

  const reviewBreedReq = async (id: number, action: string) => {
    const notes = action === "approve" ? "Approved into centralized breed master" : prompt("Admin notes:") || "";
    try {
      await apiFetch(`/api/admin/breed-requests/${id}`, {
        method: "PATCH",
        body: JSON.stringify({ action, admin_notes: notes }),
      });
      onToast(action === "approve" ? "Breed approved & added to centralized Breed Master!" : `Breed request ${action}`);
      load();
    } catch (e: any) {
      onToast(e.message || "Action failed");
    }
  };

  const addBreed = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiFetch("/api/admin/breeds", {
        method: "POST",
        body: JSON.stringify({
          pet_type_id: Number(newSpeciesId),
          name: newBreedName,
          origin: newOrigin,
          size_category: newSize,
          description: newDesc,
        }),
      });
      onToast(`Added breed '${newBreedName}' to Breed Master!`);
      setNewBreedName("");
      setNewOrigin("");
      setNewDesc("");
      load();
    } catch (e: any) {
      onToast(e.message || "Could not add breed");
    }
  };

  const toggleBreed = async (breed: any) => {
    await apiFetch(`/api/admin/breeds/${breed.id}`, {
      method: "PATCH",
      body: JSON.stringify({ is_active: !breed.is_active }),
    });
    onToast(`Breed '${breed.name}' ${breed.is_active ? "deactivated" : "activated"}`);
    load();
  };

  const pendingListings = (data.listings || []).filter((l: any) => l.approval_status === "pending_approval").length;
  const pendingBreedReqs = (data.breed_requests || []).filter((r: any) => r.status === "pending").length;

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-xl font-extrabold">Pet Discovery Moderation &amp; Breed Master</h2>
        <p className="text-xs opacity-70">
          Review shop pet video listings before publishing, approve new centralized breeds, and manage active/inactive breed taxonomy.
        </p>
      </div>

      <div className="flex flex-wrap gap-2">
        {[
          { key: "listings", label: `Pet Listings (${data.listings?.length || 0} · ${pendingListings} pending)`, icon: Film },
          { key: "breed_requests", label: `Breed Requests (${pendingBreedReqs} pending)`, icon: CheckCircle2 },
          { key: "breeds", label: `Breed Master (${data.breeds?.length || 0})`, icon: Tags },
        ].map((t) => {
          const Icon = t.icon;
          return (
            <button
              key={t.key}
              onClick={() => setSubTab(t.key as any)}
              className={`inline-flex items-center gap-1.5 rounded-xl px-4 py-2 text-xs font-bold ${
                subTab === t.key ? "text-white" : "border bg-white"
              }`}
              style={subTab === t.key ? { backgroundColor: "var(--pb-primary)" } : { borderColor: "var(--pb-border)" }}
            >
              <Icon className="h-3.5 w-3.5" /> {t.label}
            </button>
          );
        })}
      </div>

      {loading ? (
        <div className="h-48 animate-pulse rounded-2xl bg-neutral-200/70" />
      ) : subTab === "listings" ? (
        <div className="space-y-3">
          {(data.listings || []).map((pet: any) => (
            <div key={pet.id} className="pb-card flex flex-col gap-4 p-4 sm:flex-row sm:items-center">
              <img src={pet.thumbnail_url} alt={pet.breed_name} className="h-20 w-20 shrink-0 rounded-xl object-cover" />
              <div className="min-w-0 flex-1 text-xs">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="text-sm font-extrabold">{pet.pet_name || pet.breed_name}</span>
                  <span className="rounded-full bg-neutral-100 px-2.5 py-0.5 font-bold">{pet.species_name} · {pet.breed_name}</span>
                  <span className="rounded-full bg-blue-50 px-2.5 py-0.5 font-extrabold text-blue-700">{pet.approval_status.toUpperCase()}</span>
                  <span className="rounded-full bg-emerald-50 px-2.5 py-0.5 font-bold text-emerald-700">{pet.availability_status.toUpperCase()}</span>
                </div>
                <div className="mt-1 opacity-75">
                  Shop: <strong>{pet.shop_name}</strong> ({pet.shop_locality}) · {pet.age_label} · {pet.gender} ·{" "}
                  {pet.price_inr ? `₹${Number(pet.price_inr).toLocaleString("en-IN")}` : "Contact for price"}
                </div>
              </div>
              <div className="flex flex-wrap gap-1.5">
                <button
                  onClick={() => reviewListing(pet.id, "approve", true)}
                  className="inline-flex items-center gap-1 rounded-xl bg-emerald-600 px-3 py-1.5 text-xs font-bold text-white hover:bg-emerald-700"
                >
                  <ShieldCheck className="h-3.5 w-3.5" /> Approve &amp; Verify
                </button>
                <button
                  onClick={() => reviewListing(pet.id, "modifications_requested")}
                  className="rounded-xl bg-amber-100 px-3 py-1.5 text-xs font-bold text-amber-900"
                >
                  Request Edits
                </button>
                <button
                  onClick={() => reviewListing(pet.id, "reject")}
                  className="inline-flex items-center gap-1 rounded-xl bg-red-600 px-3 py-1.5 text-xs font-bold text-white"
                >
                  <XCircle className="h-3.5 w-3.5" /> Reject
                </button>
              </div>
            </div>
          ))}
        </div>
      ) : subTab === "breed_requests" ? (
        <div className="space-y-3">
          {(data.breed_requests || []).length === 0 ? (
            <div className="pb-card p-8 text-center text-sm opacity-70">No breed requests submitted yet.</div>
          ) : (
            data.breed_requests.map((br: any) => (
              <div key={br.id} className="pb-card flex flex-wrap items-center justify-between gap-4 p-4 text-xs">
                <div>
                  <div className="text-sm font-extrabold">{br.proposed_name} ({br.species_name})</div>
                  <div className="opacity-75">Requested by: <strong>{br.shop_name}</strong> · {br.description || br.reason}</div>
                </div>
                <div className="flex items-center gap-2">
                  <span className="rounded-full bg-neutral-100 px-2.5 py-1 font-extrabold uppercase">{br.status}</span>
                  {br.status === "pending" && (
                    <>
                      <button onClick={() => reviewBreedReq(br.id, "approve")} className="rounded-xl bg-emerald-600 px-3 py-1.5 font-bold text-white">
                        Approve
                      </button>
                      <button onClick={() => reviewBreedReq(br.id, "clarification_requested")} className="rounded-xl bg-amber-100 px-3 py-1.5 font-bold text-amber-900">
                        Clarify
                      </button>
                      <button onClick={() => reviewBreedReq(br.id, "reject")} className="rounded-xl bg-red-600 px-3 py-1.5 font-bold text-white">
                        Reject
                      </button>
                    </>
                  )}
                </div>
              </div>
            ))
          )}
        </div>
      ) : (
        <div className="space-y-5">
          <form onSubmit={addBreed} className="pb-card grid grid-cols-1 gap-3 p-4 text-xs sm:grid-cols-5">
            <select value={newSpeciesId} onChange={(e) => setNewSpeciesId(Number(e.target.value))} className="rounded-xl border px-3 py-2" style={{ borderColor: "var(--pb-border)" }}>
              {species.map((s) => (
                <option key={s.id} value={s.id}>{s.name}</option>
              ))}
            </select>
            <input required placeholder="Breed Name *" value={newBreedName} onChange={(e) => setNewBreedName(e.target.value)} className="rounded-xl border px-3 py-2" style={{ borderColor: "var(--pb-border)" }} />
            <input placeholder="Origin (e.g. India)" value={newOrigin} onChange={(e) => setNewOrigin(e.target.value)} className="rounded-xl border px-3 py-2" style={{ borderColor: "var(--pb-border)" }} />
            <input placeholder="Short description" value={newDesc} onChange={(e) => setNewDesc(e.target.value)} className="rounded-xl border px-3 py-2" style={{ borderColor: "var(--pb-border)" }} />
            <button type="submit" className="pb-btn-primary inline-flex items-center justify-center gap-1 rounded-xl px-4 py-2 font-bold">
              <Plus className="h-3.5 w-3.5" /> Add Breed
            </button>
          </form>

          <div className="pb-card overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b bg-neutral-50 font-bold" style={{ borderColor: "var(--pb-border)" }}>
                <tr>
                  <th className="px-4 py-3">Species</th>
                  <th className="px-4 py-3">Breed</th>
                  <th className="px-4 py-3">Origin / Size</th>
                  <th className="px-4 py-3">Listings</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y" style={{ borderColor: "var(--pb-border)" }}>
                {(data.breeds || []).map((b: any) => (
                  <tr key={b.id}>
                    <td className="px-4 py-2.5 font-semibold">{b.species_name}</td>
                    <td className="px-4 py-2.5 font-extrabold">{b.name}</td>
                    <td className="px-4 py-2.5 opacity-75">{b.origin || "-"} {b.size_category ? `· ${b.size_category}` : ""}</td>
                    <td className="px-4 py-2.5 font-bold">{b.listing_count}</td>
                    <td className="px-4 py-2.5">
                      <span className={`rounded-full px-2.5 py-0.5 text-[10px] font-extrabold ${b.is_active ? "bg-emerald-100 text-emerald-800" : "bg-neutral-200 text-neutral-600"}`}>
                        {b.is_active ? "ACTIVE" : "INACTIVE"}
                      </span>
                    </td>
                    <td className="px-4 py-2.5 text-right">
                      <button onClick={() => toggleBreed(b)} className="rounded-lg border px-2.5 py-1 text-[11px] font-bold hover:bg-neutral-50" style={{ borderColor: "var(--pb-border)" }}>
                        {b.is_active ? "Deactivate" : "Activate"}
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
