"use client";

import { ActionButton, ActionForm } from "@/components/ActionControls";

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
  Copy,
  MessageCircle,
} from "lucide-react";
import { apiFetch, API_BASE } from "@/lib/api";

// Public customer-site origin for shareable pet links. Set
// NEXT_PUBLIC_SITE_URL in production; locally we fall back to the
// customer storefront dev server on :3000.
const CUSTOMER_SITE = (process.env.NEXT_PUBLIC_SITE_URL || "").replace(/\/$/, "");

const petShareUrl = (pet: any) => {
  let base = CUSTOMER_SITE;
  if (!base && typeof window !== "undefined") {
    const { protocol, hostname } = window.location;
    base =
      hostname === "localhost" || hostname === "127.0.0.1"
        ? `${protocol}//${hostname}:3000`
        : window.location.origin;
  }
  return `${base}/pets/${pet.slug || "pet"}/${pet.id}`;
};

const petShareText = (pet: any) =>
  `Check out ${pet.pet_name ? `${pet.pet_name} — ` : ""}${pet.breed_name} (${pet.species_name}) on Uyimo: ${petShareUrl(pet)}`;

const formatInr = (v: any) => `₹${Number(v).toLocaleString("en-IN")}`;

// Pair listings can carry a bundle price (price_inr) plus per-sex prices.
const petPriceLabel = (pet: any) => {
  if (pet.price_type === "contact_for_price") return "Contact shop for price";
  if (pet.gender === "Pair" && (pet.male_price_inr || pet.female_price_inr)) {
    const parts: string[] = [];
    if (pet.price_inr) parts.push(`Pair ${formatInr(pet.price_inr)}`);
    if (pet.male_price_inr) parts.push(`Male ${formatInr(pet.male_price_inr)}`);
    if (pet.female_price_inr) parts.push(`Female ${formatInr(pet.female_price_inr)}`);
    return parts.join(" · ");
  }
  return pet.price_inr ? formatInr(pet.price_inr) : "Contact shop for price";
};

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

function captureVideoFrame(file: File): Promise<File | null> {
  return new Promise((resolve) => {
    const url = URL.createObjectURL(file);
    const video = document.createElement("video");
    let settled = false;
    const done = (result: File | null) => {
      if (settled) return;
      settled = true;
      clearTimeout(timer);
      URL.revokeObjectURL(url);
      resolve(result);
    };
    const timer = setTimeout(() => done(null), 15000);
    video.muted = true;
    video.playsInline = true;
    video.preload = "auto";
    video.onerror = () => done(null);
    video.onloadeddata = () => {
      video.currentTime = Math.min(0.5, Math.max(0, (video.duration || 1) / 2));
    };
    video.onseeked = () => {
      try {
        const canvas = document.createElement("canvas");
        canvas.width = video.videoWidth;
        canvas.height = video.videoHeight;
        const ctx = canvas.getContext("2d");
        if (!ctx || !canvas.width || !canvas.height) return done(null);
        ctx.drawImage(video, 0, 0);
        canvas.toBlob(
          (blob) => done(blob ? new File([blob], "pet-photo.jpg", { type: "image/jpeg" }) : null),
          "image/jpeg",
          0.85
        );
      } catch {
        done(null);
      }
    };
    video.src = url;
  });
}

export function ShopPetDiscoveryTab({ onToast, refreshSignal = 0 }: { onToast: (msg: string) => void; refreshSignal?: number }) {
  const [data, setData] = useState<any>({ listings: [], stats: {}, enquiries: [], breed_requests: [] });
  const [meta, setMeta] = useState<any>({ species: [], breeds: [] });
  const [loading, setLoading] = useState(true);
  const [subTab, setSubTab] = useState<"listings" | "enquiries" | "breed_requests">("listings");
  const [showAdd, setShowAdd] = useState(false);
  const [showBreedReq, setShowBreedReq] = useState(false);

  // Add Pet form state — mandatory fields + inline media + optional parent info
  const [petTypeId, setPetTypeId] = useState<number>(1);
  const [breedId, setBreedId] = useState<string>("");
  const [ageMonths, setAgeMonths] = useState("2");
  const [ageDays, setAgeDays] = useState("0");
  const [gender, setGender] = useState("Male");
  const [priceType, setPriceType] = useState("fixed");
  const [priceInr, setPriceInr] = useState("");
  const [malePriceInr, setMalePriceInr] = useState("");
  const [femalePriceInr, setFemalePriceInr] = useState("");
  const [mainVideoFile, setMainVideoFile] = useState<File | null>(null);
  const [petPhotoFile, setPetPhotoFile] = useState<File | null>(null);
  const [motherMediaFile, setMotherMediaFile] = useState<File | null>(null);
  const [fatherMediaFile, setFatherMediaFile] = useState<File | null>(null);
  const [saving, setSaving] = useState(false);

  // Upload media modal state — video required, photo & parents optional
  const [uploadListing, setUploadListing] = useState<any | null>(null);
  const [mediaCategory, setMediaCategory] = useState("MAIN_VIDEO");
  const [uploadFile, setUploadFile] = useState<File | null>(null);
  const [uploading, setUploading] = useState(false);
  const [uploadedCats, setUploadedCats] = useState<string[]>([]);

  const openUploadModal = (pet: any) => {
    setUploadedCats(((pet?.media || []) as any[]).map((m) => m.media_category));
    setUploadListing(pet);
  };

  const hasMainVideo = uploadedCats.includes("MAIN_VIDEO");
  const hasPetPhoto = uploadedCats.some((c) => c === "PET_PHOTO");
  const hasMother = uploadedCats.some((c) => c === "MOTHER_PHOTO" || c === "MOTHER_VIDEO");
  const hasFather = uploadedCats.some((c) => c === "FATHER_PHOTO" || c === "FATHER_VIDEO");
  const requiredDone = hasMainVideo;

  const tryCloseUpload = () => {
    if (!requiredDone) {
      onToast("Main Video is required before finishing.");
      return;
    }
    setUploadListing(null);
  };

  // Details / edit modal state
  const [detailPet, setDetailPet] = useState<any | null>(null);
  const [dForm, setDForm] = useState<any>({});
  const [savingDetail, setSavingDetail] = useState(false);
  const [mediaPreview, setMediaPreview] = useState<any | null>(null);
  const [dMainVideoFile, setDMainVideoFile] = useState<File | null>(null);
  const [dPetPhotoFile, setDPetPhotoFile] = useState<File | null>(null);
  const [dMotherMediaFile, setDMotherMediaFile] = useState<File | null>(null);
  const [dFatherMediaFile, setDFatherMediaFile] = useState<File | null>(null);

  const openDetail = (pet: any) => {
    setDetailPet(pet);
    setDMainVideoFile(null);
    setDPetPhotoFile(null);
    setDMotherMediaFile(null);
    setDFatherMediaFile(null);
    const totalMonths = Number(pet.computed_age_months ?? pet.age_months ?? 2) || 2;
    const ageM = Math.floor(totalMonths);
    setDForm({
      age_months: String(ageM),
      age_days: String(Math.round((totalMonths - ageM) * 30.4375)),
      pet_name: pet.pet_name || "",
      color: pet.color || "",
      description: pet.description || "",
      gender: pet.gender || "Male",
      date_of_birth: pet.date_of_birth || "",
      price_type: pet.price_type || "fixed",
      price_inr: pet.price_inr ?? "",
      male_price_inr: pet.male_price_inr ?? "",
      female_price_inr: pet.female_price_inr ?? "",
      whatsapp_number: pet.whatsapp_number || "",
      show_shop_phone: pet.show_shop_phone ?? true,
      vaccination_details: pet.vaccination_details || "",
      deworming_details: pet.deworming_details || "",
      vet_exam_details: pet.vet_exam_details || "",
      mother_name: pet.mother_name || "",
      mother_description: pet.mother_description || "",
      father_name: pet.father_name || "",
      father_description: pet.father_description || "",
    });
  };

  const saveDetail = async () => {
    if (!detailPet) return;
    setSavingDetail(true);
    try {
      const { age_days, ...patchBody } = dForm;
      await apiFetch(`/api/shop/pets/${detailPet.id}`, {
        method: "PATCH",
        body: JSON.stringify({
          ...patchBody,
          age_months: Math.max(0.2, (Number(dForm.age_months) || 0) + (Number(age_days) || 0) / 30.4375),
          price_inr: dForm.price_type === "contact_for_price" || dForm.price_inr === "" ? null : Number(dForm.price_inr),
          male_price_inr: dForm.price_type === "contact_for_price" || dForm.male_price_inr === "" ? null : Number(dForm.male_price_inr),
          female_price_inr: dForm.price_type === "contact_for_price" || dForm.female_price_inr === "" ? null : Number(dForm.female_price_inr),
          date_of_birth: dForm.date_of_birth || null,
        }),
      });
      if (dMainVideoFile) await uploadMedia(detailPet.id, dMainVideoFile, "MAIN_VIDEO", true);
      if (dPetPhotoFile) await uploadMedia(detailPet.id, dPetPhotoFile, "PET_PHOTO", false, true);
      if (dMotherMediaFile) await uploadMedia(detailPet.id, dMotherMediaFile, dMotherMediaFile.type.startsWith("video") ? "MOTHER_VIDEO" : "MOTHER_PHOTO", false, true);
      if (dFatherMediaFile) await uploadMedia(detailPet.id, dFatherMediaFile, dFatherMediaFile.type.startsWith("video") ? "FATHER_VIDEO" : "FATHER_PHOTO", false, true);
      onToast("Pet details updated!");
      setDetailPet(null);
      await loadAll();
    } catch (e: any) {
      onToast(e.message || "Failed to update details");
    } finally {
      setSavingDetail(false);
    }
  };

  // Breed request form
  const [reqSpeciesId, setReqSpeciesId] = useState<number>(1);
  const [reqBreedName, setReqBreedName] = useState("");
  const [reqBreedDesc, setReqBreedDesc] = useState("");
  const [reqReason, setReqReason] = useState("");

  const loadAll = (background = false) => {
    if (!background) setLoading(true);
    const listings = apiFetch("/api/shop/pets")
      .then((shopData) => setData(shopData))
      .catch((e) => onToast(e.message || "Failed to load pet listings"));
    const filters = apiFetch("/api/pets/filters")
      .then((fMeta) => {
        setMeta(fMeta);
        if (fMeta.species?.[0]) {
          setPetTypeId((prev) => (fMeta.species.some((s: any) => s.id === prev) ? prev : fMeta.species[0].id));
          setReqSpeciesId((prev) => (fMeta.species.some((s: any) => s.id === prev) ? prev : fMeta.species[0].id));
        }
      })
      .catch((e) => onToast(e.message || "Failed to load pet filters"));
    return Promise.all([listings, filters]).finally(() => {
      if (!background) setLoading(false);
    });
  };

  useEffect(() => {
    loadAll();
  }, []);

  // Live refresh: parent bumps refreshSignal on SSE events (new enquiry,
  // breed-request decision, review update); reload without the spinner.
  useEffect(() => {
    if (refreshSignal) loadAll(true);
  }, [refreshSignal]);

  // Opening the Breed Requests section acknowledges admin decisions and
  // clears the nav badge until the next admin action.
  useEffect(() => {
    if (subTab === "breed_requests") {
      apiFetch("/api/shop/breed-requests/seen", { method: "POST" }).catch(() => {});
    }
  }, [subTab]);

  const updateEnquiryStatus = async (id: number, status: string) => {
    try {
      await apiFetch(`/api/shop/enquiries/${id}`, {
        method: "PATCH",
        body: JSON.stringify({ status }),
      });
      onToast(status === "contacted" ? "Enquiry marked as contacted" : status === "closed" ? "Enquiry closed" : "Enquiry reopened");
      await loadAll();
    } catch (e: any) {
      onToast(e.message || "Could not update enquiry");
    }
  };

  const newEnquiryCount = (data.enquiries || []).filter((e: any) => e.status === "new").length;
  const newBreedReqCount = (data.breed_requests || []).filter((br: any) => br.is_new_update).length;
  const newReviewCount = (data.listings || []).filter((l: any) => l.is_new_update).length;

  const speciesBreeds = (meta.breeds || []).filter((b: any) => b.pet_type_id === Number(petTypeId));

  const uploadMedia = async (listingId: number, file: File, category: string, isPrimary = false, replace = false) => {
    const fd = new FormData();
    fd.append("file", file);
    fd.append("media_category", category);
    fd.append("is_primary", isPrimary ? "true" : "false");
    if (replace) fd.append("replace", "true");
    const token = typeof window !== "undefined" ? localStorage.getItem("pb_token") : "";
    const res = await fetch(`${API_BASE}/api/shop/pets/${listingId}/media`, {
      method: "POST",
      headers: token ? { Authorization: `Bearer ${token}` } : {},
      body: fd,
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.detail || `Upload failed (${res.status})`);
    }
    const data = await res.json().catch(() => ({}));
    return data.media || null;
  };

  const resetAddForm = () => {
    setBreedId("");
    setPriceInr("");
    setMalePriceInr("");
    setFemalePriceInr("");
    setMainVideoFile(null);
    setPetPhotoFile(null);
    setMotherMediaFile(null);
    setFatherMediaFile(null);
  };

  const handleCreatePet = async () => {
    if (!breedId) {
      onToast("Please select a breed from the master list (or request a new breed).");
      return;
    }
    if (!mainVideoFile) {
      onToast("Main Video is required to publish a pet.");
      return;
    }
    setSaving(true);
    try {
      const res = await apiFetch("/api/shop/pets", {
        method: "POST",
        body: JSON.stringify({
          pet_type_id: Number(petTypeId),
          breed_id: Number(breedId),
          age_months: Math.max(0.2, (Number(ageMonths) || 0) + (Number(ageDays) || 0) / 30.4375),
          gender,
          price_type: priceType,
          price_inr: priceType === "contact_for_price" || !priceInr ? null : Number(priceInr),
          male_price_inr: gender !== "Pair" || priceType === "contact_for_price" || !malePriceInr ? null : Number(malePriceInr),
          female_price_inr: gender !== "Pair" || priceType === "contact_for_price" || !femalePriceInr ? null : Number(femalePriceInr),
        }),
      });
      const listingId = res.listing?.id;
      if (!listingId) throw new Error("Listing was not created");
      await uploadMedia(listingId, mainVideoFile, "MAIN_VIDEO", true);
      const photo = petPhotoFile || (await captureVideoFrame(mainVideoFile));
      if (photo) {
        await uploadMedia(listingId, photo, "PET_PHOTO");
      }
      if (motherMediaFile) {
        await uploadMedia(listingId, motherMediaFile, motherMediaFile.type.startsWith("video") ? "MOTHER_VIDEO" : "MOTHER_PHOTO");
      }
      if (fatherMediaFile) {
        await uploadMedia(listingId, fatherMediaFile, fatherMediaFile.type.startsWith("video") ? "FATHER_VIDEO" : "FATHER_PHOTO");
      }
      onToast("Pet published live with video & photos!");
      setShowAdd(false);
      resetAddForm();
      await loadAll();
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
          ? "Marked SOLD — removed from public discovery; auto-deleted after 24 hours."
          : `Updated availability to ${availability_status.toUpperCase()}.`
      );
      await loadAll();
    } catch (e: any) {
      onToast(e.message || "Failed to update status");
    }
  };

  const handleDeletePet = async (listingId: number) => {
    await apiFetch(`/api/shop/pets/${listingId}`, { method: "DELETE" });
    onToast("Listing deleted permanently.");
    await loadAll();
  };

  const copyPetLink = async (pet: any) => {
    try {
      await navigator.clipboard.writeText(petShareUrl(pet));
      onToast("Customer link copied — paste it anywhere to share");
    } catch {
      onToast("Could not copy link");
    }
  };

  const sharePetWhatsApp = (pet: any) => {
    window.open(`https://wa.me/?text=${encodeURIComponent(petShareText(pet))}`, "_blank");
  };

  const isPublicListing = (pet: any) =>
    ["approved", "published"].includes(pet.approval_status) && pet.availability_status !== "sold";

  const handleUploadMedia = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!uploadListing || !uploadFile) return;
    setUploading(true);
    try {
      const newMedia = await uploadMedia(uploadListing.id, uploadFile, mediaCategory, mediaCategory === "MAIN_VIDEO");
      onToast("Uploaded to Supabase Storage successfully!");
      if (newMedia) {
        setUploadListing((prev: any) => (prev ? { ...prev, media: [...(prev.media || []), newMedia] } : prev));
      }
      setUploadedCats((prev) => (prev.includes(mediaCategory) ? prev : [...prev, mediaCategory]));
      if (mediaCategory === "MAIN_VIDEO" && !uploadedCats.includes("PET_PHOTO")) {
        try {
          const frame = await captureVideoFrame(uploadFile);
          if (frame) {
            const photoMedia = await uploadMedia(uploadListing.id, frame, "PET_PHOTO");
            if (photoMedia) {
              setUploadListing((prev: any) => (prev ? { ...prev, media: [...(prev.media || []), photoMedia] } : prev));
            }
            setUploadedCats((prev) => (prev.includes("PET_PHOTO") ? prev : [...prev, "PET_PHOTO"]));
          }
        } catch {}
      }
      setUploadFile(null);
      await loadAll();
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
      onToast("Breed added to the master list!");
      setShowBreedReq(false);
      setReqBreedName("");
      setReqBreedDesc("");
      setReqReason("");
      await loadAll();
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
          <ActionButton
            onClick={() => {
              setShowBreedReq(true);
              if (!(meta.species || []).length) loadAll();
            }}
            className="rounded-xl border bg-white px-3.5 py-2 text-xs font-bold hover:border-[var(--pb-primary)]"
            style={{ borderColor: "var(--pb-border)" }}
          >
            + Request New Breed
          </ActionButton>
          <ActionButton
            onClick={() => {
              setShowAdd(true);
              if (!(meta.species || []).length) loadAll();
            }}
            className="pb-btn-primary inline-flex items-center gap-1.5 rounded-xl px-4 py-2 text-xs font-bold"
          >
            <Plus className="h-4 w-4" /> Add New Pet
          </ActionButton>
        </div>
      </div>

      {/* KPI Cards */}
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
        {[
          { label: "Total Listings", val: st.total || 0 },
          { label: "Available Live", val: st.available || 0, cls: "text-emerald-700" },
          { label: "Reserved", val: st.reserved || 0, cls: "text-amber-700" },
          { label: "Sold (History)", val: st.sold || 0, cls: "text-neutral-600" },
          { label: "Profile Views", val: st.total_views || 0, cls: "text-blue-700" },
          { label: "Shortlisted ❤", val: st.total_favorites || 0, cls: "text-rose-600" },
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
          { key: "listings", label: `Pet Listings (${data.listings?.length || 0})`, icon: Film, alert: newReviewCount },
          { key: "enquiries", label: `Customer Enquiries (${data.enquiries?.length || 0})`, icon: MessageSquare, alert: newEnquiryCount },
          { key: "breed_requests", label: `Breed Requests (${data.breed_requests?.length || 0})`, icon: Sparkles, alert: newBreedReqCount },
        ].map((t) => {
          const Icon = t.icon;
          return (
            <ActionButton
              key={t.key}
              onClick={() => setSubTab(t.key as any)}
              className={`inline-flex items-center gap-1.5 rounded-xl px-3.5 py-2 text-xs font-bold ${
                subTab === t.key ? "text-white" : "border bg-white"
              }`}
              style={subTab === t.key ? { backgroundColor: "var(--pb-primary)" } : { borderColor: "var(--pb-border)" }}
            >
              <Icon className="h-3.5 w-3.5" /> {t.label}
              {!!t.alert && (
                <span className="rounded-full bg-red-600 px-1.5 py-0.5 text-[10px] font-extrabold text-white">
                  {t.alert} new
                </span>
              )}
            </ActionButton>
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
                    {pet.is_new_update && (
                      <span className="rounded-full bg-red-600 px-2.5 py-0.5 text-[10px] font-extrabold uppercase text-white">
                        New Review
                      </span>
                    )}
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
                    {pet.age_label} · {pet.gender} · {petPriceLabel(pet)}
                    {" · "}
                    {(pet.media || []).length} media item(s)
                  </div>
                  <div className="mt-1 flex flex-wrap items-center gap-x-3 gap-y-0.5 text-[11px] font-semibold opacity-75">
                    <span>{pet.views_count || 0} views</span>
                    <span className="text-rose-600">{pet.favorites_count || 0} customer{pet.favorites_count === 1 ? "" : "s"} shortlisted</span>
                    <span>{pet.enquiries_count || 0} enquiries</span>
                  </div>
                  {pet.admin_review_notes && (
                    <div className="mt-1.5 inline-flex items-center gap-1 rounded-lg bg-amber-50 px-2.5 py-1 text-[11px] font-semibold text-amber-800">
                      <AlertCircle className="h-3.5 w-3.5" /> Admin Note: {pet.admin_review_notes}
                    </div>
                  )}
                </div>

                <div className="flex flex-wrap items-center gap-1.5">
                  {isPublicListing(pet) && (
                    <>
                      <ActionButton
                        onClick={() => copyPetLink(pet)}
                        title={petShareUrl(pet)}
                        className="inline-flex items-center gap-1 rounded-xl border bg-white px-3 py-1.5 text-xs font-bold hover:border-[var(--pb-primary)]"
                        style={{ borderColor: "var(--pb-border)" }}
                      >
                        <Copy className="h-3.5 w-3.5" /> Copy Link
                      </ActionButton>
                      <ActionButton
                        onClick={() => sharePetWhatsApp(pet)}
                        className="inline-flex items-center gap-1 rounded-xl bg-emerald-600 px-3 py-1.5 text-xs font-bold text-white hover:bg-emerald-700"
                      >
                        <MessageCircle className="h-3.5 w-3.5" /> WhatsApp
                      </ActionButton>
                    </>
                  )}
                  <ActionButton
                    onClick={() => openDetail(pet)}
                    className="inline-flex items-center gap-1 rounded-xl border bg-white px-3 py-1.5 text-xs font-bold hover:border-[var(--pb-primary)]"
                    style={{ borderColor: "var(--pb-border)" }}
                  >
                    Details
                  </ActionButton>
                  <ActionButton
                    onClick={() => openUploadModal(pet)}
                    className="inline-flex items-center gap-1 rounded-xl border bg-white px-3 py-1.5 text-xs font-bold hover:border-[var(--pb-primary)]"
                    style={{ borderColor: "var(--pb-border)" }}
                  >
                    <Upload className="h-3.5 w-3.5" /> Upload Media
                  </ActionButton>
                  {pet.availability_status !== "reserved" && pet.availability_status !== "sold" && (
                    <ActionButton
                      onClick={() => handleStatusChange(pet.id, "reserved")}
                      className="rounded-xl bg-amber-100 px-3 py-1.5 text-xs font-bold text-amber-900 hover:bg-amber-200"
                    >
                      Mark Reserved
                    </ActionButton>
                  )}
                  {pet.availability_status !== "sold" && (
                    <ActionButton
                      onClick={() => handleStatusChange(pet.id, "sold")}
                      className="rounded-xl bg-red-600 px-3 py-1.5 text-xs font-bold text-white hover:bg-red-700"
                    >
                      Mark Sold
                    </ActionButton>
                  )}
                  {pet.availability_status === "reserved" && (
                    <ActionButton
                      onClick={() => handleStatusChange(pet.id, "available")}
                      className="rounded-xl bg-emerald-600 px-3 py-1.5 text-xs font-bold text-white"
                    >
                      Re-open Available
                    </ActionButton>
                  )}
                  <ActionButton
                    onClick={() => {
                      if (window.confirm(`Delete "${pet.pet_name || pet.breed_name}" permanently? This removes the listing and all its media.`)) {
                        return handleDeletePet(pet.id);
                      }
                    }}
                    className="rounded-xl border border-red-200 bg-white px-3 py-1.5 text-xs font-bold text-red-700 hover:bg-red-50"
                  >
                    Delete
                  </ActionButton>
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
                  <div className="flex items-center gap-1.5">
                    <span
                      className={`rounded-full px-2.5 py-0.5 font-extrabold uppercase ${
                        e.status === "new"
                          ? "bg-red-100 text-red-700"
                          : e.status === "contacted"
                          ? "bg-amber-100 text-amber-800"
                          : "bg-neutral-100 text-neutral-600"
                      }`}
                    >
                      {e.status}
                    </span>
                    <span className="rounded-full bg-emerald-50 px-2.5 py-0.5 font-bold text-emerald-700">
                      For: {e.pet_name || e.breed_name} ({e.breed_name})
                    </span>
                  </div>
                </div>
                <p className="mt-1.5 opacity-80">{e.message}</p>
                {e.customer_email && <p className="mt-1 opacity-60">{e.customer_email}</p>}
                <div className="mt-2.5 flex flex-wrap gap-1.5">
                  {e.status === "new" && (
                    <ActionButton
                      onClick={() => updateEnquiryStatus(e.id, "contacted")}
                      className="rounded-lg bg-amber-100 px-2.5 py-1 font-bold text-amber-900 hover:bg-amber-200"
                    >
                      Mark Contacted
                    </ActionButton>
                  )}
                  {e.status === "contacted" && (
                    <ActionButton
                      onClick={() => updateEnquiryStatus(e.id, "closed")}
                      className="rounded-lg bg-emerald-600 px-2.5 py-1 font-bold text-white hover:bg-emerald-700"
                    >
                      Close Enquiry
                    </ActionButton>
                  )}
                  {e.status === "closed" && (
                    <ActionButton
                      onClick={() => updateEnquiryStatus(e.id, "new")}
                      className="rounded-lg border px-2.5 py-1 font-bold hover:bg-neutral-50"
                      style={{ borderColor: "var(--pb-border)" }}
                    >
                      Reopen
                    </ActionButton>
                  )}
                  {e.customer_phone && (
                    <a
                      href={`tel:${e.customer_phone}`}
                      className="inline-flex items-center rounded-lg border px-2.5 py-1 font-bold hover:bg-neutral-50"
                      style={{ borderColor: "var(--pb-border)" }}
                    >
                      Call Customer
                    </a>
                  )}
                </div>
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
                  <div className="font-extrabold">
                    {br.proposed_name} ({br.species_name})
                    {br.is_new_update && (
                      <span className="ml-2 rounded-full bg-red-600 px-2 py-0.5 text-[10px] font-extrabold uppercase text-white">New</span>
                    )}
                  </div>
                  <div className="opacity-70">{br.description || br.reason}</div>
                  {br.admin_notes && <div className="mt-1 font-semibold text-amber-800">Admin: {br.admin_notes}</div>}
                </div>
                <span
                  className={`rounded-full px-3 py-1 font-extrabold uppercase ${
                    br.status === "approved"
                      ? "bg-emerald-100 text-emerald-800"
                      : br.status === "rejected"
                      ? "bg-red-100 text-red-700"
                      : br.status === "clarification_requested"
                      ? "bg-amber-100 text-amber-800"
                      : "bg-neutral-100"
                  }`}
                >
                  {br.status.replace(/_/g, " ")}
                </span>
              </div>
            ))
          )}
        </div>
      )}

      {/* Guided Add Pet Modal */}
      {showAdd && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/55 p-4 backdrop-blur-xs">
          <div className="pb-card relative max-h-[90vh] w-full max-w-2xl overflow-y-auto p-6 shadow-2xl">
            <ActionButton onClick={() => setShowAdd(false)} className="absolute right-4 top-4 rounded-lg p-1.5 hover:bg-neutral-100">
              <X className="h-4 w-4" />
            </ActionButton>
            <h3 className="text-lg font-extrabold">Add New Pet Listing</h3>
            <p className="text-xs opacity-70">Select a breed from the centralized Breed Master. After saving, upload your showcase video &amp; photos to Supabase Storage.</p>

            <div className="mt-4 space-y-4 text-xs">
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                {(meta.species || []).length > 1 && (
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
                )}
                <div>
                  <label className="mb-1 flex items-center justify-between font-bold">
                    <span>Breed (Master List) *</span>
                    <ActionButton type="button" onClick={() => setShowBreedReq(true)} className="text-[11px] underline" style={{ color: "var(--pb-primary)" }}>
                      Missing? Request Breed
                    </ActionButton>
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
                  <label className="mb-1 block font-bold">Age *</label>
                  <div className="grid grid-cols-2 gap-2">
                    <input type="number" min="0" max="240" value={ageMonths} onChange={(e) => setAgeMonths(e.target.value)} placeholder="Months" className="w-full rounded-xl border px-3 py-2" style={{ borderColor: "var(--pb-border)" }} />
                    <input type="number" min="0" max="30" value={ageDays} onChange={(e) => setAgeDays(e.target.value)} placeholder="Days" className="w-full rounded-xl border px-3 py-2" style={{ borderColor: "var(--pb-border)" }} />
                  </div>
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
                  <label className="mb-1 block font-bold">Price Type</label>
                  <select value={priceType} onChange={(e) => setPriceType(e.target.value)} className="w-full rounded-xl border px-3 py-2" style={{ borderColor: "var(--pb-border)" }}>
                    <option value="fixed">Fixed Price (₹)</option>
                    <option value="negotiable">Negotiable (₹)</option>
                    <option value="contact_for_price">Contact Shop for Price</option>
                  </select>
                </div>
                {priceType !== "contact_for_price" && (
                  <div>
                    <label className="mb-1 block font-bold">{gender === "Pair" ? "Pair Price — both together (INR)" : "Price (INR)"}</label>
                    <input type="number" min="0" value={priceInr} onChange={(e) => setPriceInr(e.target.value)} placeholder="e.g. 25000" className="w-full rounded-xl border px-3 py-2" style={{ borderColor: "var(--pb-border)" }} />
                  </div>
                )}
                {priceType !== "contact_for_price" && gender === "Pair" && (
                  <>
                    <div>
                      <label className="mb-1 block font-bold">Male Price (INR)</label>
                      <input type="number" min="0" value={malePriceInr} onChange={(e) => setMalePriceInr(e.target.value)} placeholder="e.g. 15000" className="w-full rounded-xl border px-3 py-2" style={{ borderColor: "var(--pb-border)" }} />
                    </div>
                    <div>
                      <label className="mb-1 block font-bold">Female Price (INR)</label>
                      <input type="number" min="0" value={femalePriceInr} onChange={(e) => setFemalePriceInr(e.target.value)} placeholder="e.g. 12000" className="w-full rounded-xl border px-3 py-2" style={{ borderColor: "var(--pb-border)" }} />
                    </div>
                  </>
                )}
              </div>

              {/* Media pickers — video required, photo & parents optional */}
              <div className="grid grid-cols-1 gap-3 rounded-xl bg-neutral-50 p-3 sm:grid-cols-2">
                <div>
                  <label className="mb-1 block font-bold">Main Video (MP4/WebM) <span className="text-red-500">*</span></label>
                  <input type="file" accept="video/mp4,video/webm,video/quicktime" onChange={(e) => setMainVideoFile(e.target.files?.[0] || null)} className="w-full rounded-xl border bg-white p-2" style={{ borderColor: "var(--pb-border)" }} />
                </div>
                <div>
                  <label className="mb-1 block font-bold">Pet Photo (JPG/PNG/WebP) <span className="font-normal opacity-60">(optional)</span></label>
                  <input type="file" accept="image/jpeg,image/png,image/webp" onChange={(e) => setPetPhotoFile(e.target.files?.[0] || null)} className="w-full rounded-xl border bg-white p-2" style={{ borderColor: "var(--pb-border)" }} />
                </div>
                <div>
                  <label className="mb-1 block font-bold">Mother Photo / Video <span className="font-normal opacity-60">(optional)</span></label>
                  <input type="file" accept="video/mp4,video/webm,video/quicktime,image/jpeg,image/png,image/webp" onChange={(e) => setMotherMediaFile(e.target.files?.[0] || null)} className="w-full rounded-xl border bg-white p-2" style={{ borderColor: "var(--pb-border)" }} />
                </div>
                <div>
                  <label className="mb-1 block font-bold">Father Photo / Video <span className="font-normal opacity-60">(optional)</span></label>
                  <input type="file" accept="video/mp4,video/webm,video/quicktime,image/jpeg,image/png,image/webp" onChange={(e) => setFatherMediaFile(e.target.files?.[0] || null)} className="w-full rounded-xl border bg-white p-2" style={{ borderColor: "var(--pb-border)" }} />
                </div>
              </div>

              <div className="flex justify-end gap-2 pt-2">
                <ActionButton type="button" disabled={saving} onClick={() => handleCreatePet()} className="pb-btn-primary rounded-xl px-5 py-2 font-bold">
                  {saving ? "Publishing..." : "Publish Pet"}
                </ActionButton>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Details / Edit Modal — see full listing & add more details */}
      {detailPet && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/55 p-4 backdrop-blur-xs">
          <div className="pb-card relative max-h-[90vh] w-full max-w-2xl overflow-y-auto p-6 shadow-2xl">
            <ActionButton onClick={() => setDetailPet(null)} className="absolute right-4 top-4 rounded-lg p-1.5 hover:bg-neutral-100">
              <X className="h-4 w-4" />
            </ActionButton>
            <h3 className="text-lg font-extrabold">{detailPet.pet_name || detailPet.breed_name}</h3>
            <p className="text-xs opacity-70">
              {detailPet.species_name} · {detailPet.breed_name} · {detailPet.age_label} · {detailPet.gender}
              {" · "}{petPriceLabel(detailPet)}
            </p>

            {/* Media preview — how it looks publicly */}
            {(detailPet.media || []).length > 0 && (
              <div className="mt-3 flex gap-2 overflow-x-auto pb-1">
                {(detailPet.media as any[]).map((m: any) => (
                  <ActionButton key={m.id} type="button" onClick={() => setMediaPreview(m)} className="shrink-0 text-center" title="Click to view full size">
                    {m.media_type === "video" ? (
                      <video src={m.url} preload="metadata" playsInline className="h-20 w-28 cursor-pointer rounded-xl object-cover bg-black" />
                    ) : (
                      <img src={m.url} alt={m.media_category} className="h-20 w-28 cursor-pointer rounded-xl object-cover bg-neutral-100" />
                    )}
                    <div className="mt-0.5 text-[9px] font-bold uppercase opacity-60">{m.media_category.replace("_", " ")}</div>
                  </ActionButton>
                ))}
              </div>
            )}

            <div className="mt-4 grid grid-cols-1 gap-3 text-xs sm:grid-cols-2">
              <div>
                <label className="mb-1 block font-bold">Pet Name</label>
                <input value={dForm.pet_name} onChange={(e) => setDForm({ ...dForm, pet_name: e.target.value })} className="w-full rounded-xl border px-3 py-2" style={{ borderColor: "var(--pb-border)" }} />
              </div>
              <div>
                <label className="mb-1 block font-bold">Colour</label>
                <input value={dForm.color} onChange={(e) => setDForm({ ...dForm, color: e.target.value })} placeholder="e.g. Cream / Fawn" className="w-full rounded-xl border px-3 py-2" style={{ borderColor: "var(--pb-border)" }} />
              </div>
              <div>
                <label className="mb-1 block font-bold">Gender</label>
                <select value={dForm.gender} onChange={(e) => setDForm({ ...dForm, gender: e.target.value })} className="w-full rounded-xl border px-3 py-2" style={{ borderColor: "var(--pb-border)" }}>
                  <option value="Male">Male</option>
                  <option value="Female">Female</option>
                  <option value="Pair">Pair</option>
                  <option value="Unknown">Unknown</option>
                </select>
              </div>
              <div>
                <label className="mb-1 block font-bold">Age</label>
                <div className="grid grid-cols-2 gap-2">
                  <input type="number" min="0" max="240" value={dForm.age_months} onChange={(e) => setDForm({ ...dForm, age_months: e.target.value })} placeholder="Months" className="w-full rounded-xl border px-3 py-2" style={{ borderColor: "var(--pb-border)" }} />
                  <input type="number" min="0" max="30" value={dForm.age_days} onChange={(e) => setDForm({ ...dForm, age_days: e.target.value })} placeholder="Days" className="w-full rounded-xl border px-3 py-2" style={{ borderColor: "var(--pb-border)" }} />
                </div>
              </div>
              <div>
                <label className="mb-1 block font-bold">Price Type</label>
                <select value={dForm.price_type} onChange={(e) => setDForm({ ...dForm, price_type: e.target.value })} className="w-full rounded-xl border px-3 py-2" style={{ borderColor: "var(--pb-border)" }}>
                  <option value="fixed">Fixed Price (₹)</option>
                  <option value="negotiable">Negotiable (₹)</option>
                  <option value="contact_for_price">Contact Shop for Price</option>
                </select>
              </div>
              {dForm.price_type !== "contact_for_price" && (
                <div>
                  <label className="mb-1 block font-bold">{dForm.gender === "Pair" ? "Pair Price — both together (INR)" : "Price (INR)"}</label>
                  <input type="number" min="0" value={dForm.price_inr} onChange={(e) => setDForm({ ...dForm, price_inr: e.target.value })} className="w-full rounded-xl border px-3 py-2" style={{ borderColor: "var(--pb-border)" }} />
                </div>
              )}
              {dForm.price_type !== "contact_for_price" && dForm.gender === "Pair" && (
                <>
                  <div>
                    <label className="mb-1 block font-bold">Male Price (INR)</label>
                    <input type="number" min="0" value={dForm.male_price_inr} onChange={(e) => setDForm({ ...dForm, male_price_inr: e.target.value })} className="w-full rounded-xl border px-3 py-2" style={{ borderColor: "var(--pb-border)" }} />
                  </div>
                  <div>
                    <label className="mb-1 block font-bold">Female Price (INR)</label>
                    <input type="number" min="0" value={dForm.female_price_inr} onChange={(e) => setDForm({ ...dForm, female_price_inr: e.target.value })} className="w-full rounded-xl border px-3 py-2" style={{ borderColor: "var(--pb-border)" }} />
                  </div>
                </>
              )}
              <div>
                <label className="mb-1 block font-bold">WhatsApp Number</label>
                <input value={dForm.whatsapp_number} onChange={(e) => setDForm({ ...dForm, whatsapp_number: e.target.value })} placeholder="919842100001" className="w-full rounded-xl border px-3 py-2" style={{ borderColor: "var(--pb-border)" }} />
              </div>
              <div className="flex items-end pb-1">
                <label className="flex items-center gap-2 font-semibold">
                  <input type="checkbox" checked={dForm.show_shop_phone} onChange={(e) => setDForm({ ...dForm, show_shop_phone: e.target.checked })} />
                  Show shop phone publicly
                </label>
              </div>
            </div>

            <div className="mt-3">
              <label className="mb-1 block text-xs font-bold">Description</label>
              <textarea rows={2} value={dForm.description} onChange={(e) => setDForm({ ...dForm, description: e.target.value })} placeholder="Temperament, diet, home-raised notes..." className="w-full rounded-xl border px-3 py-2 text-xs" style={{ borderColor: "var(--pb-border)" }} />
            </div>

            <div className="mt-3 grid grid-cols-1 gap-2 text-xs sm:grid-cols-3">
              <input value={dForm.vaccination_details} onChange={(e) => setDForm({ ...dForm, vaccination_details: e.target.value })} placeholder="Vaccination details" className="rounded-xl border px-3 py-2" style={{ borderColor: "var(--pb-border)" }} />
              <input value={dForm.deworming_details} onChange={(e) => setDForm({ ...dForm, deworming_details: e.target.value })} placeholder="Deworming details" className="rounded-xl border px-3 py-2" style={{ borderColor: "var(--pb-border)" }} />
              <input value={dForm.vet_exam_details} onChange={(e) => setDForm({ ...dForm, vet_exam_details: e.target.value })} placeholder="Vet exam details" className="rounded-xl border px-3 py-2" style={{ borderColor: "var(--pb-border)" }} />
            </div>

            <div className="mt-3 grid grid-cols-1 gap-2 text-xs sm:grid-cols-2">
              <input value={dForm.mother_name} onChange={(e) => setDForm({ ...dForm, mother_name: e.target.value })} placeholder="Mother name" className="rounded-xl border px-3 py-2" style={{ borderColor: "var(--pb-border)" }} />
              <input value={dForm.father_name} onChange={(e) => setDForm({ ...dForm, father_name: e.target.value })} placeholder="Father name" className="rounded-xl border px-3 py-2" style={{ borderColor: "var(--pb-border)" }} />
              <input value={dForm.mother_description} onChange={(e) => setDForm({ ...dForm, mother_description: e.target.value })} placeholder="Mother description" className="rounded-xl border px-3 py-2" style={{ borderColor: "var(--pb-border)" }} />
              <input value={dForm.father_description} onChange={(e) => setDForm({ ...dForm, father_description: e.target.value })} placeholder="Father description" className="rounded-xl border px-3 py-2" style={{ borderColor: "var(--pb-border)" }} />
            </div>

            {/* Media pickers — replace existing media on Save (append via Upload Media) */}
            <div className="mt-3 grid grid-cols-1 gap-3 rounded-xl bg-neutral-50 p-3 text-xs sm:grid-cols-2">
              <div>
                <label className="mb-1 block font-bold">Replace Main Video (MP4/WebM)</label>
                <input type="file" accept="video/mp4,video/webm,video/quicktime" onChange={(e) => setDMainVideoFile(e.target.files?.[0] || null)} className="w-full rounded-xl border bg-white p-2" style={{ borderColor: "var(--pb-border)" }} />
              </div>
              <div>
                <label className="mb-1 block font-bold">Replace Pet Photo (JPG/PNG/WebP) <span className="font-normal opacity-60">(optional)</span></label>
                <input type="file" accept="image/jpeg,image/png,image/webp" onChange={(e) => setDPetPhotoFile(e.target.files?.[0] || null)} className="w-full rounded-xl border bg-white p-2" style={{ borderColor: "var(--pb-border)" }} />
              </div>
              <div>
                <label className="mb-1 block font-bold">Replace Mother Photo / Video <span className="font-normal opacity-60">(optional)</span></label>
                <input type="file" accept="video/mp4,video/webm,video/quicktime,image/jpeg,image/png,image/webp" onChange={(e) => setDMotherMediaFile(e.target.files?.[0] || null)} className="w-full rounded-xl border bg-white p-2" style={{ borderColor: "var(--pb-border)" }} />
              </div>
              <div>
                <label className="mb-1 block font-bold">Replace Father Photo / Video <span className="font-normal opacity-60">(optional)</span></label>
                <input type="file" accept="video/mp4,video/webm,video/quicktime,image/jpeg,image/png,image/webp" onChange={(e) => setDFatherMediaFile(e.target.files?.[0] || null)} className="w-full rounded-xl border bg-white p-2" style={{ borderColor: "var(--pb-border)" }} />
              </div>
            </div>

            <div className="mt-5 flex justify-end gap-2">
              <ActionButton onClick={() => openUploadModal(detailPet)} className="inline-flex items-center gap-1 rounded-xl border px-4 py-2 text-xs font-bold" style={{ borderColor: "var(--pb-border)" }}>
                <Upload className="h-3.5 w-3.5" /> Add More Media
              </ActionButton>
              <ActionButton onClick={saveDetail} disabled={savingDetail} className="pb-btn-primary rounded-xl px-5 py-2 text-xs font-extrabold disabled:opacity-60">
                {savingDetail ? "Saving..." : "Save Details"}
              </ActionButton>
            </div>
          </div>
        </div>
      )}

      {/* Upload Media to Supabase Storage Modal — video required, photo & parents optional */}
      {uploadListing && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/55 p-4 backdrop-blur-xs">
          <div className="pb-card relative w-full max-w-md p-6 shadow-2xl">
            <ActionButton onClick={tryCloseUpload} className="absolute right-4 top-4 rounded-lg p-1.5 hover:bg-neutral-100">
              <X className="h-4 w-4" />
            </ActionButton>
            <h3 className="text-base font-extrabold">Upload Media to Supabase Storage</h3>
            <p className="mt-0.5 text-xs opacity-70">
              Listing: <strong>{uploadListing.pet_name || uploadListing.breed_name || `#${uploadListing.id}`}</strong>
            </p>

            {/* Already-uploaded media for this listing */}
            {(uploadListing.media || []).length > 0 && (
              <div className="mt-3 flex gap-2 overflow-x-auto pb-1">
                {(uploadListing.media as any[]).map((m: any) => (
                  <ActionButton key={m.id} type="button" onClick={() => setMediaPreview(m)} className="shrink-0 text-center" title="Click to view full size">
                    {m.media_type === "video" ? (
                      <video src={m.url} preload="metadata" playsInline className="h-20 w-28 cursor-pointer rounded-xl object-cover bg-black" />
                    ) : (
                      <img src={m.url} alt={m.media_category} className="h-20 w-28 cursor-pointer rounded-xl object-cover bg-neutral-100" />
                    )}
                    <div className="mt-0.5 text-[9px] font-bold uppercase opacity-60">{m.media_category.replace("_", " ")}</div>
                  </ActionButton>
                ))}
              </div>
            )}

            {/* Required / optional media checklist */}
            <div className="mt-3 space-y-1.5 rounded-xl bg-neutral-50 p-3 text-[11px] font-bold">
              <div className={`flex items-center gap-1.5 ${hasMainVideo ? "text-emerald-700" : "text-neutral-700"}`}>
                {hasMainVideo ? <CheckCircle2 className="h-3.5 w-3.5" /> : <Clock className="h-3.5 w-3.5" />}
                Main Video <span className="text-red-500">*required</span>
              </div>
              <div className={`flex items-center gap-1.5 ${hasPetPhoto ? "text-emerald-700" : "text-neutral-700"}`}>
                {hasPetPhoto ? <CheckCircle2 className="h-3.5 w-3.5" /> : <Clock className="h-3.5 w-3.5" />}
                Pet Photo <span className="opacity-60">optional — auto from video</span>
              </div>
              <div className={`flex items-center gap-1.5 ${hasMother ? "text-emerald-700" : "text-neutral-500"}`}>
                {hasMother ? <CheckCircle2 className="h-3.5 w-3.5" /> : <Clock className="h-3.5 w-3.5" />}
                Mother Photo / Video <span className="opacity-60">optional</span>
              </div>
              <div className={`flex items-center gap-1.5 ${hasFather ? "text-emerald-700" : "text-neutral-500"}`}>
                {hasFather ? <CheckCircle2 className="h-3.5 w-3.5" /> : <Clock className="h-3.5 w-3.5" />}
                Father Photo / Video <span className="opacity-60">optional</span>
              </div>
            </div>

            <ActionForm onSubmit={handleUploadMedia} className="mt-4 space-y-3 text-xs">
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
              <ActionButton
                type="submit"
                disabled={uploading || !uploadFile}
                className="pb-btn-primary w-full rounded-xl py-2.5 font-extrabold disabled:opacity-60"
              >
                {uploading ? "Uploading to Supabase Storage..." : "Upload Media"}
              </ActionButton>
            </ActionForm>

            <ActionButton
              onClick={tryCloseUpload}
              disabled={!requiredDone}
              className={`mt-3 w-full rounded-xl py-2.5 text-xs font-extrabold ${
                requiredDone ? "bg-emerald-600 text-white hover:bg-emerald-700" : "cursor-not-allowed bg-neutral-200 text-neutral-500"
              }`}
            >
              {requiredDone ? "Done — Pet is Live" : "Upload Main Video to Finish"}
            </ActionButton>
          </div>
        </div>
      )}

      {/* Full-size media lightbox */}
      {mediaPreview && (
        <div className="fixed inset-0 z-[60] flex items-center justify-center bg-black/80 p-4 backdrop-blur-xs" onClick={() => setMediaPreview(null)}>
          <div className="relative max-h-[90vh] w-full max-w-3xl" onClick={(e) => e.stopPropagation()}>
            <ActionButton onClick={() => setMediaPreview(null)} className="absolute -right-2 -top-2 z-10 rounded-full bg-white p-1.5 shadow-lg hover:bg-neutral-100">
              <X className="h-4 w-4" />
            </ActionButton>
            {mediaPreview.media_type === "video" ? (
              <video src={mediaPreview.url} controls autoPlay playsInline className="max-h-[80vh] w-full rounded-2xl bg-black object-contain" />
            ) : (
              <img src={mediaPreview.url} alt={mediaPreview.media_category} className="max-h-[80vh] w-full rounded-2xl bg-black object-contain" />
            )}
            <div className="mt-2 text-center text-[10px] font-bold uppercase text-white/70">
              {mediaPreview.media_category.replace("_", " ")}
            </div>
          </div>
        </div>
      )}

      {/* Request New Breed Modal */}
      {showBreedReq && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/55 p-4 backdrop-blur-xs">
          <div className="pb-card relative w-full max-w-md p-6 shadow-2xl">
            <ActionButton onClick={() => setShowBreedReq(false)} className="absolute right-4 top-4 rounded-lg p-1.5 hover:bg-neutral-100">
              <X className="h-4 w-4" />
            </ActionButton>
            <h3 className="text-base font-extrabold">Add New Centralized Breed</h3>
            <p className="mt-0.5 text-xs opacity-70">New breeds are added to the master list instantly for all shops.</p>
            <ActionForm onSubmit={handleSubmitBreedRequest} className="mt-4 space-y-3 text-xs">
              {(meta.species || []).length > 1 && (
                <select value={reqSpeciesId} onChange={(e) => setReqSpeciesId(Number(e.target.value))} className="w-full rounded-xl border px-3 py-2" style={{ borderColor: "var(--pb-border)" }}>
                  {(meta.species || []).map((s: any) => (
                    <option key={s.id} value={s.id}>{s.name}</option>
                  ))}
                </select>
              )}
              <input required placeholder="Proposed Breed Name *" value={reqBreedName} onChange={(e) => setReqBreedName(e.target.value)} className="w-full rounded-xl border px-3 py-2" style={{ borderColor: "var(--pb-border)" }} />
              <textarea rows={2} placeholder="Short Breed Description" value={reqBreedDesc} onChange={(e) => setReqBreedDesc(e.target.value)} className="w-full rounded-xl border px-3 py-2" style={{ borderColor: "var(--pb-border)" }} />
              <input placeholder="Reason for request" value={reqReason} onChange={(e) => setReqReason(e.target.value)} className="w-full rounded-xl border px-3 py-2" style={{ borderColor: "var(--pb-border)" }} />
              <ActionButton type="submit" className="pb-btn-primary w-full rounded-xl py-2.5 font-extrabold">
                Add Breed
              </ActionButton>
            </ActionForm>
          </div>
        </div>
      )}
    </div>
  );
}
