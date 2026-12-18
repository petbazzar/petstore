"use client";

import React, { useEffect, useState } from "react";
import {
  Plus,
  Upload,
  CheckCircle2,
  Clock,
  Tag,
  X,
  Film,
  MessageSquare,
  AlertCircle,
  Sparkles,
} from "lucide-react";
import { apiFetch, API_BASE } from "@/lib/api";

const MEDIA_CATEGORIES = [
  { value: "MAIN_VIDEO", label: "Main Showcase Video (Primary)" },
  { value: "PET_PHOTO", label: "Pet Photograph" },
  { value: "PLAYING_VIDEO", label: "Playing / Activity Video" },
  { value: "MOTHER_PHOTO", label: "Mother Photograph" },
  { value: "MOTHER_VIDEO", label: "Mother Video" },
  { value: "FATHER_PHOTO", label: "Father Photograph" },
  { value: "FATHER_VIDEO", label: "Father Video" },
  { value: "OTHER", label: "Other / Health Document" },
];

export function ShopPetDiscoveryTab({ onToast }: { onToast: (msg: string) => void }) {
  const [data, setData] = useState<any>({ listings: [], stats: {}, enquiries: [], breed_requests: [] });
  const [meta, setMeta] = useState<any>({ species: [], breeds: [] });
  const [loading, setLoading] = useState(true);
  const [subTab, setSubTab] = useState<"listings" | "enquiries" | "breed_requests">("listings");
  const [showAdd, setShowAdd] = useState(false);
  const [showBreedReq, setShowBreedReq] = useState(false);

  // Add Pet form state
  const [petTypeId, setPetTypeId] = useState<number>(1);
  const [breedId, setBreedId] = useState<string>("");
  const [petName, setPetName] = useState("");
  const [ageMonths, setAgeMonths] = useState("2");
  const [dob, setDob] = useState("");
  const [gender, setGender] = useState("Male");
  const [color, setColor] = useState("");
  const [description, setDescription] = useState("");
  const [priceType, setPriceType] = useState("fixed");
  const [priceInr, setPriceInr] = useState("");
  const [vaccination, setVaccination] = useState("");
  const [deworming, setDeworming] = useState("");
  const [vetExam, setVetExam] = useState("");
  const [motherName, setMotherName] = useState("");
  const [motherDesc, setMotherDesc] = useState("");
  const [fatherName, setFatherName] = useState("");
  const [fatherDesc, setFatherDesc] = useState("");
  const [whatsapp, setWhatsapp] = useState("");
  const [showPhone, setShowPhone] = useState(true);
  const [saving, setSaving] = useState(false);

  // Upload media modal state
  const [uploadListing, setUploadListing] = useState<any | null>(null);
  const [mediaCategory, setMediaCategory] = useState("MAIN_VIDEO");
  const [uploadFile, setUploadFile] = useState<File | null>(null);
  const [uploading, setUploading] = useState(false);

  // Breed request form
  const [reqSpeciesId, setReqSpeciesId] = useState<number>(1);
  const [reqBreedName, setReqBreedName] = useState("");
  const [reqBreedDesc, setReqBreedDesc] = useState("");
  const [reqReason, setReqReason] = useState("");

  const loadAll = () => {
    setLoading(true);
    Promise.all([apiFetch("/api/shop/pets"), apiFetch("/api/pets/filters")])
      .then(([shopData, fMeta]) => {
        setData(shopData);
        setMeta(fMeta);
        if (fMeta.species?.[0]) {
          setPetTypeId((prev) => prev || fMeta.species[0].id);
          setReqSpeciesId((prev) => prev || fMeta.species[0].id);
        }
      })
      .catch((e) => onToast(e.message || "Failed to load pet listings"))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    loadAll();
  }, []);

  const speciesBreeds = (meta.breeds || []).filter((b: any) => b.pet_type_id === Number(petTypeId));

  const handleCreatePet = async (submitForApproval: boolean) => {
    if (!breedId) {
      onToast("Please select a breed from the master list (or request a new breed).");
      return;
    }
    setSaving(true);
    try {
      const res = await apiFetch("/api/shop/pets", {
        method: "POST",
        body: JSON.stringify({
          pet_type_id: Number(petTypeId),
          breed_id: Number(breedId),
          pet_name: petName,
          age_months: Number(ageMonths || 2),
          date_of_birth: dob || null,
          gender,
          color,
          description,
          price_type: priceType,
          price_inr: priceType === "contact_for_price" || !priceInr ? null : Number(priceInr),
          submit_for_approval: submitForApproval,
          vaccination_details: vaccination,
          deworming_details: deworming,
          vet_exam_details: vetExam,
          mother_name: motherName,
          mother_description: motherDesc,
          father_name: fatherName,
          father_description: fatherDesc,
          show_shop_phone: showPhone,
          whatsapp_number: whatsapp,
        }),
      });
      onToast(submitForApproval ? "Pet submitted for admin approval! Now upload a video/photos." : "Draft saved!");
      setShowAdd(false);
      setPetName("");
      setDescription("");
      setPriceInr("");
      loadAll();
      if (res.listing) setUploadListing(res.listing);
    } catch (e: any) {
      onToast(e.message || "Could not create pet listing");
    } finally {
      setSaving(false);
    }
  };

  const handleStatusChange = async (listingId: number, availability_status: string) => {
    try {
      await apiFetch(`/api/shop/pets/${listingId}`, {
        method: "PATCH",
        body: JSON.stringify({ availability_status }),
      });
      onToast(
        availability_status === "sold"
          ? "Marked SOLD — removed immediately from public discovery while retaining history."
          : `Updated availability to ${availability_status.toUpperCase()}.`
      );
      loadAll();
    } catch (e: any) {
      onToast(e.message || "Failed to update status");
    }
  };

  const handleUploadMedia = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!uploadListing || !uploadFile) return;
    setUploading(true);
    try {
      const fd = new FormData();
      fd.append("file", uploadFile);
      fd.append("media_category", mediaCategory);
      fd.append("is_primary", mediaCategory === "MAIN_VIDEO" ? "true" : "false");
      const token = typeof window !== "undefined" ? localStorage.getItem("pb_token") : "";
      const res = await fetch(`${API_BASE}/api/shop/pets/${uploadListing.id}/media`, {
        method: "POST",
        headers: token ? { Authorization: `Bearer ${token}` } : {},
        body: fd,
      });
      if (!res.ok) {
        const err = await res.json().catch(() => ({}));
        throw new Error(err.detail || `Upload failed (${res.status})`);
      }
      onToast("Uploaded to Supabase Storage successfully!");
      setUploadFile(null);
      loadAll();
    } catch (err: any) {
      onToast(err.message || "Upload failed");
    } finally {
      setUploading(false);
    }
  };

  const handleSubmitBreedRequest = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiFetch("/api/shop/breed-requests", {
        method: "POST",
        body: JSON.stringify({
          pet_type_id: Number(reqSpeciesId),
          proposed_name: reqBreedName,
          description: reqBreedDesc,
          reason: reqReason,
        }),
      });
      onToast("Breed request submitted for Admin review!");
      setShowBreedReq(false);
      setReqBreedName("");
      setReqBreedDesc("");
      setReqReason("");
      loadAll();
    } catch (e: any) {
      onToast(e.message || "Could not submit breed request");
    }
  };

  const st = data.stats || {};

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-extrabold">My Pets — Pet Discovery Listings</h2>
          <p className="text-xs opacity-70">
            Publish individual pets with videos stored in Supabase Storage, manage availability (Available / Reserved / Sold), and respond to enquiries.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <button
            onClick={() => setShowBreedReq(true)}
            className="rounded-xl border bg-white px-3.5 py-2 text-xs font-bold hover:border-[var(--pb-primary)]"
            style={{ borderColor: "var(--pb-border)" }}
          >
            + Request New Breed
          </button>
          <button
            onClick={() => setShowAdd(true)}
            className="pb-btn-primary inline-flex items-center gap-1.5 rounded-xl px-4 py-2 text-xs font-bold"
          >
            <Plus className="h-4 w-4" /> Add New Pet
          </button>
        </div>
      </div>

      {/* KPI Cards */}
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
        {[
          { label: "Total Listings", val: st.total || 0 },
          { label: "Available Live", val: st.available || 0, cls: "text-emerald-700" },
          { label: "Reserved", val: st.reserved || 0, cls: "text-amber-700" },
          { label: "Sold (History)", val: st.sold || 0, cls: "text-neutral-600" },
          { label: "Pending Approval", val: st.pending_approval || 0, cls: "text-blue-700" },
          { label: "Rejected / Edits", val: st.rejected || 0, cls: "text-red-700" },
        ].map((k) => (
          <div key={k.label} className="pb-card p-3.5">
            <div className="text-[11px] font-bold opacity-65">{k.label}</div>
            <div className={`mt-1 text-2xl font-extrabold ${k.cls || ""}`}>{k.val}</div>
          </div>
        ))}
      </div>

      {/* Sub-tabs */}
      <div className="flex flex-wrap gap-2">
        {[
          { key: "listings", label: `Pet Listings (${data.listings?.length || 0})`, icon: Film },
          { key: "enquiries", label: `Customer Enquiries (${data.enquiries?.length || 0})`, icon: MessageSquare },
          { key: "breed_requests", label: `Breed Requests (${data.breed_requests?.length || 0})`, icon: Sparkles },
        ].map((t) => {
          const Icon = t.icon;
          return (
            <button
              key={t.key}
              onClick={() => setSubTab(t.key as any)}
              className={`inline-flex items-center gap-1.5 rounded-xl px-3.5 py-2 text-xs font-bold ${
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
        <div className="space-y-4">
          {(data.listings || []).length === 0 ? (
            <div className="pb-card p-8 text-center text-sm opacity-75">
              No pet listings yet. Click <strong>+ Add New Pet</strong> to create your first video listing.
            </div>
          ) : (
            data.listings.map((pet: any) => (
              <div key={pet.id} className="pb-card flex flex-col gap-4 p-4 sm:flex-row sm:items-center">
                <img
                  src={pet.thumbnail_url}
                  alt={pet.breed_name}
                  className="h-24 w-24 shrink-0 rounded-2xl object-cover bg-neutral-100"
                />
                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="text-sm font-extrabold">{pet.pet_name || pet.breed_name}</span>
                    <span className="rounded-full bg-neutral-100 px-2.5 py-0.5 text-[10px] font-bold">
                      {pet.species_name} · {pet.breed_name}
                    </span>
                    <span className="rounded-full bg-blue-50 px-2.5 py-0.5 text-[10px] font-extrabold text-blue-700">
                      {pet.approval_status.replace("_", " ").toUpperCase()}
                    </span>
                    <span
                      className={`rounded-full px-2.5 py-0.5 text-[10px] font-extrabold ${
                        pet.availability_status === "sold"
                          ? "bg-red-100 text-red-700"
                          : pet.availability_status === "reserved"
                          ? "bg-amber-100 text-amber-800"
                          : "bg-emerald-100 text-emerald-800"
                      }`}
                    >
                      {pet.availability_status.toUpperCase()}
                    </span>
                  </div>
                  <div className="mt-1 text-xs opacity-75">
                    {pet.age_label} · {pet.gender} ·{" "}
                    {pet.price_type === "contact_for_price" || !pet.price_inr
                      ? "Contact shop for price"
                      : `₹${Number(pet.price_inr).toLocaleString("en-IN")}`}
                    {" · "}
                    {(pet.media || []).length} media item(s)
                  </div>
                  {pet.admin_review_notes && (
                    <div className="mt-1.5 inline-flex items-center gap-1 rounded-lg bg-amber-50 px-2.5 py-1 text-[11px] font-semibold text-amber-800">
                      <AlertCircle className="h-3.5 w-3.5" /> Admin Note: {pet.admin_review_notes}
                    </div>
                  )}
                </div>

                <div className="flex flex-wrap items-center gap-1.5">
                  <button
                    onClick={() => setUploadListing(pet)}
                    className="inline-flex items-center gap-1 rounded-xl border bg-white px-3 py-1.5 text-xs font-bold hover:border-[var(--pb-primary)]"
                    style={{ borderColor: "var(--pb-border)" }}
                  >
                    <Upload className="h-3.5 w-3.5" /> Upload Media
                  </button>
                  {pet.availability_status !== "reserved" && pet.availability_status !== "sold" && (
                    <button
                      onClick={() => handleStatusChange(pet.id, "reserved")}
                      className="rounded-xl bg-amber-100 px-3 py-1.5 text-xs font-bold text-amber-900 hover:bg-amber-200"
                    >
                      Mark Reserved
                    </button>
                  )}
                  {pet.availability_status !== "sold" && (
                    <button
                      onClick={() => handleStatusChange(pet.id, "sold")}
                      className="rounded-xl bg-red-600 px-3 py-1.5 text-xs font-bold text-white hover:bg-red-700"
                    >
                      Mark Sold
                    </button>
                  )}
                  {pet.availability_status === "reserved" && (
                    <button
                      onClick={() => handleStatusChange(pet.id, "available")}
                      className="rounded-xl bg-emerald-600 px-3 py-1.5 text-xs font-bold text-white"
                    >
                      Re-open Available
                    </button>
                  )}
                </div>
              </div>
            ))
          )}
        </div>
      ) : subTab === "enquiries" ? (
        <div className="space-y-3">
          {(data.enquiries || []).length === 0 ? (
            <div className="pb-card p-8 text-center text-sm opacity-70">No customer enquiries yet.</div>
          ) : (
            data.enquiries.map((e: any) => (
              <div key={e.id} className="pb-card p-4 text-xs">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="font-extrabold">{e.customer_name} · {e.customer_phone}</span>
                  <span className="rounded-full bg-emerald-50 px-2.5 py-0.5 font-bold text-emerald-700">
                    For: {e.pet_name || e.breed_name} ({e.breed_name})
                  </span>
                </div>
                <p className="mt-1.5 opacity-80">{e.message}</p>
              </div>
            ))
          )}
        </div>
      ) : (
        <div className="space-y-3">
          {(data.breed_requests || []).length === 0 ? (
            <div className="pb-card p-8 text-center text-sm opacity-70">No breed requests submitted yet.</div>
          ) : (
            data.breed_requests.map((br: any) => (
              <div key={br.id} className="pb-card flex items-center justify-between p-4 text-xs">
                <div>
                  <div className="font-extrabold">{br.proposed_name} ({br.species_name})</div>
                  <div className="opacity-70">{br.description || br.reason}</div>
                  {br.admin_notes && <div className="mt-1 font-semibold text-amber-800">Admin: {br.admin_notes}</div>}
                </div>
                <span className="rounded-full bg-neutral-100 px-3 py-1 font-extrabold uppercase">{br.status}</span>
              </div>
            ))
          )}
        </div>
      )}

      {/* Guided Add Pet Modal */}
      {showAdd && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/55 p-4 backdrop-blur-xs">
          <div className="pb-card relative max-h-[90vh] w-full max-w-2xl overflow-y-auto p-6 shadow-2xl">
            <button onClick={() => setShowAdd(false)} className="absolute right-4 top-4 rounded-lg p-1.5 hover:bg-neutral-100">
              <X className="h-4 w-4" />
            </button>
            <h3 className="text-lg font-extrabold">Add New Pet Listing</h3>
            <p className="text-xs opacity-70">Select a breed from the centralized Breed Master. After saving, upload your showcase video &amp; photos to Supabase Storage.</p>

            <div className="mt-4 space-y-4 text-xs">
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <div>
                  <label className="mb-1 block font-bold">Species *</label>
                  <select
                    value={petTypeId}
                    onChange={(e) => {
                      setPetTypeId(Number(e.target.value));
                      setBreedId("");
                    }}
                    className="w-full rounded-xl border px-3 py-2"
                    style={{ borderColor: "var(--pb-border)" }}
                  >
                    {(meta.species || []).map((s: any) => (
                      <option key={s.id} value={s.id}>{s.name}</option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="mb-1 flex items-center justify-between font-bold">
                    <span>Breed (Master List) *</span>
                    <button type="button" onClick={() => setShowBreedReq(true)} className="text-[11px] underline" style={{ color: "var(--pb-primary)" }}>
                      Missing? Request Breed
                    </button>
                  </label>
                  <select
                    value={breedId}
                    onChange={(e) => setBreedId(e.target.value)}
                    className="w-full rounded-xl border px-3 py-2"
                    style={{ borderColor: "var(--pb-border)" }}
                  >
                    <option value="">Select breed...</option>
                    {speciesBreeds.map((b: any) => (
                      <option key={b.id} value={b.id}>{b.name}</option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="mb-1 block font-bold">Pet Name (optional)</label>
                  <input value={petName} onChange={(e) => setPetName(e.target.value)} placeholder="e.g. Milo" className="w-full rounded-xl border px-3 py-2" style={{ borderColor: "var(--pb-border)" }} />
                </div>
                <div>
                  <label className="mb-1 block font-bold">Age (Months) *</label>
                  <input type="number" step="0.5" min="0.5" value={ageMonths} onChange={(e) => setAgeMonths(e.target.value)} className="w-full rounded-xl border px-3 py-2" style={{ borderColor: "var(--pb-border)" }} />
                </div>
                <div>
                  <label className="mb-1 block font-bold">Date of Birth (optional)</label>
                  <input type="date" value={dob} onChange={(e) => setDob(e.target.value)} className="w-full rounded-xl border px-3 py-2" style={{ borderColor: "var(--pb-border)" }} />
                </div>
                <div>
                  <label className="mb-1 block font-bold">Gender *</label>
                  <select value={gender} onChange={(e) => setGender(e.target.value)} className="w-full rounded-xl border px-3 py-2" style={{ borderColor: "var(--pb-border)" }}>
                    <option value="Male">Male</option>
                    <option value="Female">Female</option>
                    <option value="Pair">Pair</option>
                    <option value="Unknown">Unknown</option>
                  </select>
                </div>
                <div>
                  <label className="mb-1 block font-bold">Colour</label>
                  <input value={color} onChange={(e) => setColor(e.target.value)} placeholder="e.g. Cream / Fawn" className="w-full rounded-xl border px-3 py-2" style={{ borderColor: "var(--pb-border)" }} />
                </div>
                <div>
                  <label className="mb-1 block font-bold">Price Type</label>
                  <select value={priceType} onChange={(e) => setPriceType(e.target.value)} className="w-full rounded-xl border px-3 py-2" style={{ borderColor: "var(--pb-border)" }}>
                    <option value="fixed">Fixed Price (₹)</option>
                    <option value="negotiable">Negotiable (₹)</option>
                    <option value="contact_for_price">Contact Shop for Price</option>
                  </select>
                </div>
                {priceType !== "contact_for_price" && (
                  <div>
                    <label className="mb-1 block font-bold">Price (INR)</label>
                    <input type="number" min="0" value={priceInr} onChange={(e) => setPriceInr(e.target.value)} placeholder="e.g. 15000" className="w-full rounded-xl border px-3 py-2" style={{ borderColor: "var(--pb-border)" }} />
                  </div>
                )}
                <div>
                  <label className="mb-1 block font-bold">WhatsApp Number</label>
                  <input value={whatsapp} onChange={(e) => setWhatsapp(e.target.value)} placeholder="919842100001" className="w-full rounded-xl border px-3 py-2" style={{ borderColor: "var(--pb-border)" }} />
                </div>
              </div>

              <div>
                <label className="mb-1 block font-bold">Description</label>
                <textarea rows={2} value={description} onChange={(e) => setDescription(e.target.value)} placeholder="Temperament, diet, home-raised notes..." className="w-full rounded-xl border px-3 py-2" style={{ borderColor: "var(--pb-border)" }} />
              </div>

              <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
                <input value={vaccination} onChange={(e) => setVaccination(e.target.value)} placeholder="Vaccination details" className="rounded-xl border px-3 py-2" style={{ borderColor: "var(--pb-border)" }} />
                <input value={deworming} onChange={(e) => setDeworming(e.target.value)} placeholder="Deworming details" className="rounded-xl border px-3 py-2" style={{ borderColor: "var(--pb-border)" }} />
                <input value={vetExam} onChange={(e) => setVetExam(e.target.value)} placeholder="Vet exam details" className="rounded-xl border px-3 py-2" style={{ borderColor: "var(--pb-border)" }} />
              </div>

              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <input value={motherName} onChange={(e) => setMotherName(e.target.value)} placeholder="Mother name (optional)" className="rounded-xl border px-3 py-2" style={{ borderColor: "var(--pb-border)" }} />
                <input value={fatherName} onChange={(e) => setFatherName(e.target.value)} placeholder="Father name (optional)" className="rounded-xl border px-3 py-2" style={{ borderColor: "var(--pb-border)" }} />
                <input value={motherDesc} onChange={(e) => setMotherDesc(e.target.value)} placeholder="Mother description (optional)" className="rounded-xl border px-3 py-2" style={{ borderColor: "var(--pb-border)" }} />
                <input value={fatherDesc} onChange={(e) => setFatherDesc(e.target.value)} placeholder="Father description (optional)" className="rounded-xl border px-3 py-2" style={{ borderColor: "var(--pb-border)" }} />
              </div>

              <label className="flex items-center gap-2 font-semibold">
                <input type="checkbox" checked={showPhone} onChange={(e) => setShowPhone(e.target.checked)} />
                Display shop phone number publicly on this listing
              </label>

              <div className="flex justify-end gap-2 pt-2">
                <button type="button" disabled={saving} onClick={() => handleCreatePet(false)} className="rounded-xl border px-4 py-2 font-bold" style={{ borderColor: "var(--pb-border)" }}>
                  Save Draft
                </button>
                <button type="button" disabled={saving} onClick={() => handleCreatePet(true)} className="pb-btn-primary rounded-xl px-5 py-2 font-bold">
                  {saving ? "Saving..." : "Submit for Admin Approval"}
                </button>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Upload Media to Supabase Storage Modal */}
      {uploadListing && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/55 p-4 backdrop-blur-xs">
          <div className="pb-card relative w-full max-w-md p-6 shadow-2xl">
            <button onClick={() => setUploadListing(null)} className="absolute right-4 top-4 rounded-lg p-1.5 hover:bg-neutral-100">
              <X className="h-4 w-4" />
            </button>
            <h3 className="text-base font-extrabold">Upload Media to Supabase Storage</h3>
            <p className="mt-0.5 text-xs opacity-70">
              Listing: <strong>{uploadListing.pet_name || uploadListing.breed_name || `#${uploadListing.id}`}</strong>
            </p>
            <form onSubmit={handleUploadMedia} className="mt-4 space-y-3 text-xs">
              <div>
                <label className="mb-1 block font-bold">Media Category</label>
                <select
                  value={mediaCategory}
                  onChange={(e) => setMediaCategory(e.target.value)}
                  className="w-full rounded-xl border px-3 py-2"
                  style={{ borderColor: "var(--pb-border)" }}
                >
                  {MEDIA_CATEGORIES.map((c) => (
                    <option key={c.value} value={c.value}>{c.label}</option>
                  ))}
                </select>
              </div>
              <div>
                <label className="mb-1 block font-bold">Video (MP4/WebM) or Photo (JPG/PNG/WebP)</label>
                <input
                  type="file"
                  required
                  accept="video/mp4,video/webm,video/quicktime,image/jpeg,image/png,image/webp,application/pdf"
                  onChange={(e) => setUploadFile(e.target.files?.[0] || null)}
                  className="w-full rounded-xl border p-2"
                  style={{ borderColor: "var(--pb-border)" }}
                />
              </div>
              <button
                type="submit"
                disabled={uploading || !uploadFile}
                className="pb-btn-primary w-full rounded-xl py-2.5 font-extrabold disabled:opacity-60"
              >
                {uploading ? "Uploading to Supabase Storage..." : "Upload Media"}
              </button>
            </form>
          </div>
        </div>
      )}

      {/* Request New Breed Modal */}
      {showBreedReq && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/55 p-4 backdrop-blur-xs">
          <div className="pb-card relative w-full max-w-md p-6 shadow-2xl">
            <button onClick={() => setShowBreedReq(false)} className="absolute right-4 top-4 rounded-lg p-1.5 hover:bg-neutral-100">
              <X className="h-4 w-4" />
            </button>
            <h3 className="text-base font-extrabold">Request New Centralized Breed</h3>
            <p className="mt-0.5 text-xs opacity-70">Admin reviews and adds approved breeds to the master list for all shops.</p>
            <form onSubmit={handleSubmitBreedRequest} className="mt-4 space-y-3 text-xs">
              <select value={reqSpeciesId} onChange={(e) => setReqSpeciesId(Number(e.target.value))} className="w-full rounded-xl border px-3 py-2" style={{ borderColor: "var(--pb-border)" }}>
                {(meta.species || []).map((s: any) => (
                  <option key={s.id} value={s.id}>{s.name}</option>
                ))}
              </select>
              <input required placeholder="Proposed Breed Name *" value={reqBreedName} onChange={(e) => setReqBreedName(e.target.value)} className="w-full rounded-xl border px-3 py-2" style={{ borderColor: "var(--pb-border)" }} />
              <textarea rows={2} placeholder="Short Breed Description" value={reqBreedDesc} onChange={(e) => setReqBreedDesc(e.target.value)} className="w-full rounded-xl border px-3 py-2" style={{ borderColor: "var(--pb-border)" }} />
              <input placeholder="Reason for request" value={reqReason} onChange={(e) => setReqReason(e.target.value)} className="w-full rounded-xl border px-3 py-2" style={{ borderColor: "var(--pb-border)" }} />
              <button type="submit" className="pb-btn-primary w-full rounded-xl py-2.5 font-extrabold">
                Submit Breed Request
              </button>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
