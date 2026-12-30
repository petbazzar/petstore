"use client";

import { ActionButton, ActionForm } from "@/components/ActionControls";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import {
  Heart,
  Plus,
  CheckCircle2,
  Calendar,
  Syringe,
  Scale,
  Pill,
  Bell,
  AlertTriangle,
  Clock,
  Sparkles,
  Trash2,
  Edit3,
  Phone,
  Repeat,
  Download,
  Stethoscope,
  Scissors,
  ShieldAlert,
  Cake,
  X,
} from "lucide-react";
import { StorefrontHeader } from "@/components/StorefrontHeader";
import { StorefrontFooter } from "@/components/StorefrontFooter";
import { useApp } from "@/context/AppContext";
import { apiFetch } from "@/lib/api";

const RECURRENCE_OPTIONS = [
  { value: 0, label: "One-time (no repeat)" },
  { value: 7, label: "Weekly (every 7 days)" },
  { value: 30, label: "Monthly (every 30 days)" },
  { value: 90, label: "Quarterly (every 90 days)" },
  { value: 180, label: "Every 6 months (180 days)" },
  { value: 365, label: "Yearly (every 365 days)" },
];

const NOTIFY_OPTIONS = [
  { value: 1, label: "1 day before" },
  { value: 3, label: "3 days before" },
  { value: 7, label: "7 days before" },
  { value: 14, label: "14 days before" },
];

function previewAgeFromDob(dobStr: string): string {
  if (!dobStr) return "";
  const dob = new Date(dobStr);
  const now = new Date();
  if (isNaN(dob.getTime()) || dob > now) return "Invalid date";
  const days = Math.floor((now.getTime() - dob.getTime()) / (1000 * 60 * 60 * 24));
  if (days < 60) {
    const wks = Math.max(1, Math.floor(days / 7));
    return `${wks} wk${wks !== 1 ? "s" : ""} old`;
  }
  let years = now.getFullYear() - dob.getFullYear();
  let months = now.getMonth() - dob.getMonth();
  if (now.getDate() < dob.getDate()) months -= 1;
  if (months < 0) {
    years -= 1;
    months += 12;
  }
  if (years <= 0) return `${Math.max(1, months)} mo${months !== 1 ? "s" : ""} old`;
  if (months === 0) return `${years} yr${years !== 1 ? "s" : ""} old`;
  return `${years} yr${years !== 1 ? "s" : ""} ${months} mo${months !== 1 ? "s" : ""} old`;
}

function downloadIcsReminder(petName: string, rec: any) {
  if (!rec.due_date) return;
  const dt = rec.due_date.replace(/-/g, "");
  const nextDay = new Date(rec.due_date);
  nextDay.setDate(nextDay.getDate() + 1);
  const dtEnd = nextDay.toISOString().split("T")[0].replace(/-/g, "");
  const notifyDays = rec.notify_before_days || 7;
  const ics = [
    "BEGIN:VCALENDAR",
    "VERSION:2.0",
    "PRODID:-//Uyimo//Pet Health Hub//EN",
    "BEGIN:VEVENT",
    `UID:uyimo-pet-rec-${rec.id}@uyimo.in`,
    `DTSTART;VALUE=DATE:${dt}`,
    `DTEND;VALUE=DATE:${dtEnd}`,
    `SUMMARY:${petName}: ${rec.title}`,
    `DESCRIPTION:${(rec.notes || "Scheduled via Uyimo My Pets & Health Hub").replace(/\n/g, " ")}`,
    "BEGIN:VALARM",
    `TRIGGER:-P${notifyDays}D`,
    "ACTION:DISPLAY",
    `DESCRIPTION:Reminder for ${petName}: ${rec.title}`,
    "END:VALARM",
    "END:VEVENT",
    "END:VCALENDAR",
  ].join("\r\n");

  const blob = new Blob([ics], { type: "text/calendar;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = `${petName.toLowerCase().replace(/\s+/g, "-")}-${rec.title.toLowerCase().replace(/[^a-z0-9]+/g, "-")}.ics`;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  URL.revokeObjectURL(url);
}

export default function MyPetsPage() {
  const { user, setAuthModalOpen, showToast } = useApp();
  const [pets, setPets] = useState<any[]>([]);
  const [petTypes, setPetTypes] = useState<any[]>([]);
  const [summary, setSummary] = useState({
    overdue_count: 0,
    due_today_count: 0,
    due_soon_count: 0,
    upcoming_count: 0,
    completed_count: 0,
  });
  const [actionReminders, setActionReminders] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);

  // Pet Create/Edit Modal
  const [petModalOpen, setPetModalOpen] = useState(false);
  const [editingPetId, setEditingPetId] = useState<number | null>(null);
  const [petName, setPetName] = useState("");
  const [petTypeId, setPetTypeId] = useState(1);
  const [breed, setBreed] = useState("");
  const [dob, setDob] = useState(() => {
    const d = new Date();
    d.setFullYear(d.getFullYear() - 1);
    return d.toISOString().split("T")[0];
  });
  const [weightKg, setWeightKg] = useState("10");
  const [gender, setGender] = useState("Male");
  const [isNeutered, setIsNeutered] = useState(false);
  const [microchipId, setMicrochipId] = useState("");
  const [allergies, setAllergies] = useState("");
  const [vetName, setVetName] = useState("");
  const [vetPhone, setVetPhone] = useState("");
  const [petNotes, setPetNotes] = useState("");
  const [autoSchedule, setAutoSchedule] = useState(true);
  const [savingPet, setSavingPet] = useState(false);

  // Add Record Drawer per pet
  const [recordPetId, setRecordPetId] = useState<number | null>(null);
  const [recType, setRecType] = useState("vaccination");
  const [recTitle, setRecTitle] = useState("");
  const [recDate, setRecDate] = useState(() => {
    const d = new Date();
    d.setDate(d.getDate() + 7);
    return d.toISOString().split("T")[0];
  });
  const [recRecurDays, setRecRecurDays] = useState(365);
  const [recNotifyDays, setRecNotifyDays] = useState(7);
  const [recWeightKg, setRecWeightKg] = useState("");
  const [recNotes, setRecNotes] = useState("");
  const [tabByPet, setTabByPet] = useState<Record<number, string>>({});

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
        if (res.summary) setSummary(res.summary);
        setActionReminders(res.action_reminders || []);
        if (res.pet_types?.[0] && !editingPetId) setPetTypeId(res.pet_types[0].id);
      })
      .catch(console.error)
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    loadPets();
  }, [user]);

  const openAddPetModal = () => {
    setEditingPetId(null);
    setPetName("");
    setBreed("");
    const d = new Date();
    d.setFullYear(d.getFullYear() - 1);
    setDob(d.toISOString().split("T")[0]);
    setWeightKg("10");
    setGender("Male");
    setIsNeutered(false);
    setMicrochipId("");
    setAllergies("");
    setVetName("");
    setVetPhone("");
    setPetNotes("");
    setAutoSchedule(true);
    setPetModalOpen(true);
  };

  const openEditPetModal = (pet: any) => {
    setEditingPetId(pet.id);
    setPetName(pet.name || "");
    setPetTypeId(pet.pet_type_id || 1);
    setBreed(pet.breed || "");
    setDob(pet.date_of_birth || "");
    setWeightKg(pet.weight_kg ? String(pet.weight_kg) : "");
    setGender(pet.gender || "Male");
    setIsNeutered(Boolean(pet.is_neutered));
    setMicrochipId(pet.microchip_id || "");
    setAllergies(pet.allergies || "");
    setVetName(pet.vet_name || "");
    setVetPhone(pet.vet_phone || "");
    setPetNotes(pet.notes || "");
    setPetModalOpen(true);
  };

  const handleSavePet = async (e: React.FormEvent) => {
    e.preventDefault();
    setSavingPet(true);
    try {
      if (editingPetId) {
        await apiFetch(`/api/my-pets/${editingPetId}`, {
          method: "PATCH",
          body: JSON.stringify({
            name: petName,
            breed,
            date_of_birth: dob || null,
            weight_kg: weightKg ? Number(weightKg) : null,
            gender,
            is_neutered: isNeutered,
            microchip_id: microchipId,
            allergies,
            vet_name: vetName,
            vet_phone: vetPhone,
            notes: petNotes,
          }),
        });
        showToast(`${petName}'s profile updated!`);
      } else {
        const res = await apiFetch("/api/my-pets", {
          method: "POST",
          body: JSON.stringify({
            name: petName,
            pet_type_id: Number(petTypeId),
            breed,
            date_of_birth: dob || null,
            weight_kg: weightKg ? Number(weightKg) : null,
            gender,
            is_neutered: isNeutered,
            microchip_id: microchipId,
            allergies,
            vet_name: vetName,
            vet_phone: vetPhone,
            notes: petNotes,
            auto_generate_schedule: autoSchedule,
          }),
        });
        showToast(
          res.generated_reminders > 0
            ? `${petName} added with ${res.generated_reminders} recommended care reminders!`
            : `${petName}'s profile added!`
        );
      }
      setPetModalOpen(false);
      loadPets();
    } catch (err: any) {
      showToast(err?.message || "Could not save pet profile");
    } finally {
      setSavingPet(false);
    }
  };

  const handleDeletePet = async (pet: any) => {
    if (!confirm(`Delete ${pet.name}'s profile and all health records?`)) return;
    await apiFetch(`/api/my-pets/${pet.id}`, { method: "DELETE" });
    showToast(`${pet.name} removed`);
    loadPets();
  };

  const handleGenerateSchedule = async (pet: any) => {
    const res = await apiFetch(`/api/my-pets/${pet.id}/generate-schedule`, { method: "POST" });
    showToast(
      res.added_count > 0
        ? `Added ${res.added_count} recommended care reminders for ${pet.name}!`
        : `${pet.name} already has all recommended care reminders active.`
    );
    loadPets();
  };

  const handleAddRecord = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!recordPetId) return;
    const isWeight = recType === "weight";
    await apiFetch(`/api/my-pets/${recordPetId}/records`, {
      method: "POST",
      body: JSON.stringify({
        record_type: recType,
        title: isWeight ? recTitle || `Weight Check (${recWeightKg} kg)` : recTitle,
        due_date: recDate || null,
        recurrence_days: isWeight ? 0 : Number(recRecurDays),
        notify_before_days: isWeight ? 0 : Number(recNotifyDays),
        weight_kg: isWeight && recWeightKg ? Number(recWeightKg) : null,
        notes: recNotes,
      }),
    });
    setRecTitle("");
    setRecWeightKg("");
    setRecNotes("");
    setRecordPetId(null);
    showToast(isWeight ? "Weight logged and pet profile updated!" : "Health reminder scheduled!");
    loadPets();
  };

  const toggleRecord = async (recId: number) => {
    const res = await apiFetch(`/api/my-pets/records/${recId}/toggle`, { method: "PATCH" });
    if (res.next_scheduled_record) {
      showToast(`Marked done! Next recurring dose auto-scheduled for ${res.next_scheduled_record.due_date}.`);
    } else {
      showToast(res.record?.completed ? "Marked completed!" : "Re-opened reminder");
    }
    loadPets();
  };

  const deleteRecord = async (recId: number) => {
    await apiFetch(`/api/my-pets/records/${recId}`, { method: "DELETE" });
    showToast("Reminder deleted");
    loadPets();
  };

  const triggerBrowserNotifications = async () => {
    if (typeof window === "undefined" || !("Notification" in window)) {
      showToast("Browser notifications are not supported on this device — use Add to Calendar (.ics) instead.");
      return;
    }
    const perm = await Notification.requestPermission();
    if (perm !== "granted") {
      showToast("Notification permission declined — you can still export reminders to your calendar (.ics).");
      return;
    }
    if (actionReminders.length === 0) {
      new Notification("Uyimo Pet Health Hub", {
        body: "All your pets are up to date! No overdue or due-soon reminders right now.",
      });
    } else {
      const top = actionReminders[0];
      new Notification(`Uyimo Reminder: ${top.pet_name}`, {
        body: `${top.title} (${top.reminder_status === "overdue" ? `Overdue by ${Math.abs(top.days_until_due)}d` : top.days_until_due === 0 ? "Due Today" : `Due in ${top.days_until_due}d`})`,
      });
    }
    showToast("Browser reminder alerts enabled!");
  };

  const iconFor = (type: string) => {
    if (type === "vaccination") return <Syringe className="h-4 w-4" />;
    if (type === "medication") return <Pill className="h-4 w-4" />;
    if (type === "weight") return <Scale className="h-4 w-4" />;
    if (type === "grooming") return <Scissors className="h-4 w-4" />;
    return <Stethoscope className="h-4 w-4" />;
  };

  const statusBadge = (rec: any) => {
    if (rec.reminder_status === "completed") {
      return (
        <span className="rounded-full bg-emerald-50 px-2 py-0.5 text-[10px] font-bold text-emerald-700">
          Completed
        </span>
      );
    }
    if (rec.reminder_status === "overdue") {
      return (
        <span className="rounded-full bg-red-100 px-2 py-0.5 text-[10px] font-extrabold text-red-700">
          Overdue {Math.abs(rec.days_until_due)}d
        </span>
      );
    }
    if (rec.reminder_status === "due_today") {
      return (
        <span className="rounded-full bg-amber-100 px-2 py-0.5 text-[10px] font-extrabold text-amber-800">
          Due Today
        </span>
      );
    }
    if (rec.reminder_status === "due_soon") {
      return (
        <span className="rounded-full bg-amber-50 px-2 py-0.5 text-[10px] font-bold text-amber-800">
          Due in {rec.days_until_due}d
        </span>
      );
    }
    if (rec.reminder_status === "upcoming") {
      return (
        <span className="rounded-full bg-blue-50 px-2 py-0.5 text-[10px] font-bold text-blue-700">
          In {rec.days_until_due}d
        </span>
      );
    }
    return null;
  };

  return (
    <div className="min-h-screen flex flex-col">
      <StorefrontHeader />

      <main className="mx-auto w-full max-w-6xl flex-1 px-4 py-8 sm:px-6">
        <div className="mb-6 flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-extrabold tracking-tight sm:text-3xl">My Pets &amp; Health Hub</h1>
            <p className="mt-1 text-sm" style={{ color: "var(--pb-on-surface-muted)" }}>
              Auto-calculated pet age from DOB, WSAVA/India vaccination schedules, recurring reminders, weight history, and calendar alerts.
            </p>
          </div>
          {user && (
            <div className="flex flex-wrap items-center gap-2">
              <ActionButton
                onClick={triggerBrowserNotifications}
                className="inline-flex items-center gap-1.5 rounded-xl border bg-white px-3.5 py-2.5 text-xs font-bold hover:border-[var(--pb-primary)]"
                style={{ borderColor: "var(--pb-border)" }}
              >
                <Bell className="h-4 w-4" style={{ color: "var(--pb-secondary)" }} /> Enable Alerts
              </ActionButton>
              <ActionButton
                onClick={openAddPetModal}
                className="pb-btn-primary inline-flex items-center gap-1.5 rounded-xl px-4 py-2.5 text-xs font-bold sm:text-sm"
              >
                <Plus className="h-4 w-4" /> Add Pet Profile
              </ActionButton>
            </div>
          )}
        </div>

        {!user ? (
          <div className="pb-card p-10 text-center">
            <Heart className="mx-auto h-10 w-10 opacity-35" />
            <h2 className="mt-3 text-lg font-bold">Sign in to manage your pet health &amp; reminders</h2>
            <p className="mt-1 text-sm" style={{ color: "var(--pb-on-surface-muted)" }}>
              Track auto-calculated age, vaccination boosters, recurring deworming/tick doses, weight logs, and calendar reminders.
            </p>
            <ActionButton onClick={() => setAuthModalOpen(true)} className="pb-btn-primary mt-5 rounded-xl px-6 py-2.5 text-sm font-bold">
              Sign In
            </ActionButton>
          </div>
        ) : (
          <>
            {/* Reminder Summary KPIs */}
            <div className="mb-6 grid grid-cols-2 gap-3 sm:grid-cols-4">
              <div className="pb-card p-4">
                <div className="flex items-center gap-2 text-xs font-bold text-red-700">
                  <AlertTriangle className="h-4 w-4" /> Overdue
                </div>
                <div className="mt-1 text-2xl font-extrabold text-red-700">{summary.overdue_count}</div>
                <div className="text-[11px]" style={{ color: "var(--pb-on-surface-muted)" }}>Needs immediate action</div>
              </div>
              <div className="pb-card p-4">
                <div className="flex items-center gap-2 text-xs font-bold text-amber-700">
                  <Clock className="h-4 w-4" /> Due Today / Soon
                </div>
                <div className="mt-1 text-2xl font-extrabold text-amber-700">
                  {summary.due_today_count + summary.due_soon_count}
                </div>
                <div className="text-[11px]" style={{ color: "var(--pb-on-surface-muted)" }}>Within alert window</div>
              </div>
              <div className="pb-card p-4">
                <div className="flex items-center gap-2 text-xs font-bold" style={{ color: "var(--pb-primary)" }}>
                  <Calendar className="h-4 w-4" /> Upcoming
                </div>
                <div className="mt-1 text-2xl font-extrabold" style={{ color: "var(--pb-primary)" }}>{summary.upcoming_count}</div>
                <div className="text-[11px]" style={{ color: "var(--pb-on-surface-muted)" }}>Scheduled future care</div>
              </div>
              <div className="pb-card p-4">
                <div className="flex items-center gap-2 text-xs font-bold text-emerald-700">
                  <CheckCircle2 className="h-4 w-4" /> Completed
                </div>
                <div className="mt-1 text-2xl font-extrabold text-emerald-700">{summary.completed_count}</div>
                <div className="text-[11px]" style={{ color: "var(--pb-on-surface-muted)" }}>Logged health history</div>
              </div>
            </div>

            {/* Actionable Reminder Alerts Banner */}
            {actionReminders.length > 0 && (
              <div
                className="mb-6 rounded-2xl border p-4 sm:p-5"
                style={{ borderColor: "#f59e0b", backgroundColor: "#fffbeb" }}
              >
                <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2 text-sm font-extrabold text-amber-900">
                    <Bell className="h-4 w-4 text-amber-600" />
                    Active Care Alerts ({actionReminders.length})
                  </div>
                  <span className="text-[11px] font-medium text-amber-800">
                    Marking a recurring dose done automatically schedules the next due date.
                  </span>
                </div>
                <div className="space-y-2">
                  {actionReminders.slice(0, 5).map((r) => (
                    <div
                      key={r.id}
                      className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-amber-200 bg-white px-3.5 py-2.5 text-xs"
                    >
                      <div className="flex items-center gap-2.5">
                        <span className="font-extrabold text-[var(--pb-primary)]">{r.pet_name}</span>
                        <span className="font-bold">{r.title}</span>
                        {statusBadge(r)}
                        {r.due_date && <span className="text-[11px] opacity-65">({r.due_date})</span>}
                      </div>
                      <div className="flex items-center gap-2">
                        <ActionButton
                          onClick={() => downloadIcsReminder(r.pet_name, r)}
                          className="inline-flex items-center gap-1 rounded-lg border px-2.5 py-1 text-[11px] font-bold hover:bg-neutral-50"
                          style={{ borderColor: "var(--pb-border)" }}
                          title="Export to Google / Apple Calendar"
                        >
                          <Download className="h-3 w-3" /> .ics
                        </ActionButton>
                        <ActionButton
                          onClick={() => toggleRecord(r.id)}
                          className="rounded-lg px-2.5 py-1 text-[11px] font-bold text-white"
                          style={{ backgroundColor: "var(--pb-primary)" }}
                        >
                          Mark Done
                        </ActionButton>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {loading ? (
              <div className="h-64 animate-pulse rounded-2xl bg-neutral-200/70" />
            ) : pets.length === 0 ? (
              <div className="pb-card p-12 text-center">
                <Heart className="mx-auto h-10 w-10 opacity-35" />
                <h2 className="mt-3 text-lg font-bold">No pet profiles yet</h2>
                <p className="mt-1 text-sm" style={{ color: "var(--pb-on-surface-muted)" }}>
                  Add your pet with their Date of Birth and we will auto-calculate their age and set up a recommended vaccination &amp; care schedule.
                </p>
                <ActionButton onClick={openAddPetModal} className="pb-btn-primary mt-5 rounded-xl px-5 py-2.5 text-sm font-bold">
                  + Add Your First Pet
                </ActionButton>
              </div>
            ) : (
              <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
                {pets.map((pet) => {
                  const activeTab = tabByPet[pet.id] || "all";
                  const records: any[] = pet.records || [];
                  const filteredRecords = records.filter((r) => {
                    if (activeTab === "action") return ["overdue", "due_today", "due_soon"].includes(r.reminder_status);
                    if (activeTab === "vaccination") return r.record_type === "vaccination";
                    if (activeTab === "medication") return r.record_type === "medication";
                    if (activeTab === "grooming") return r.record_type === "grooming";
                    if (activeTab === "weight") return r.record_type === "weight";
                    if (activeTab === "completed") return r.completed;
                    return true;
                  });

                  return (
                    <div key={pet.id} className="pb-card flex flex-col overflow-hidden">
                      {/* Pet Header */}
                      <div
                        className="border-b p-5"
                        style={{ borderColor: "var(--pb-border)", backgroundColor: "var(--pb-surface)" }}
                      >
                        <div className="flex items-start gap-4">
                          <img
                            src={pet.image_url || pet.default_pet_image}
                            alt={pet.name}
                            className="h-20 w-20 shrink-0 rounded-2xl object-cover shadow-sm"
                          />
                          <div className="min-w-0 flex-1">
                            <div className="flex flex-wrap items-center gap-2">
                              <h2 className="text-xl font-extrabold">{pet.name}</h2>
                              <span
                                className="rounded-full px-2.5 py-0.5 text-[11px] font-bold"
                                style={{ backgroundColor: "var(--pb-primary-soft)", color: "var(--pb-primary-soft-text)" }}
                              >
                                {pet.life_stage} · {pet.pet_type_name}
                              </span>
                            </div>
                            <div className="mt-1 flex flex-wrap items-center gap-x-2.5 gap-y-1 text-xs font-medium" style={{ color: "var(--pb-on-surface-muted)" }}>
                              <span>{pet.breed}</span>
                              <span>·</span>
                              <strong className="text-[var(--pb-on-surface)]">{pet.age_label}</strong>
                              {pet.weight_kg && (
                                <>
                                  <span>·</span>
                                  <span>{pet.weight_kg} kg</span>
                                </>
                              )}
                              <span>·</span>
                              <span>{pet.gender}{pet.is_neutered ? " (Neutered)" : ""}</span>
                            </div>
                            <div className="mt-1.5 flex flex-wrap items-center gap-3 text-[11px]" style={{ color: "var(--pb-on-surface-muted)" }}>
                              <span className="inline-flex items-center gap-1">
                                <Cake className="h-3 w-3" style={{ color: "var(--pb-secondary)" }} />
                                DOB: {pet.date_of_birth} ({pet.next_birthday_days === 0 ? "Birthday today!" : `B'day in ${pet.next_birthday_days}d`})
                              </span>
                              {pet.microchip_id && <span>Chip: {pet.microchip_id}</span>}
                            </div>
                          </div>
                          <div className="flex items-center gap-1">
                            <ActionButton
                              onClick={() => openEditPetModal(pet)}
                              className="rounded-lg p-1.5 hover:bg-white"
                              title="Edit Pet Profile"
                            >
                              <Edit3 className="h-4 w-4 opacity-70" />
                            </ActionButton>
                            <ActionButton
                              onClick={() => handleDeletePet(pet)}
                              className="rounded-lg p-1.5 text-red-600 hover:bg-red-50"
                              title="Delete Pet"
                            >
                              <Trash2 className="h-4 w-4" />
                            </ActionButton>
                          </div>
                        </div>

                        {/* Allergies & Vet Quick Info */}
                        {(pet.allergies || pet.vet_name || pet.vet_phone) && (
                          <div className="mt-3 flex flex-wrap items-center gap-2 text-[11px]">
                            {pet.allergies && (
                              <span className="inline-flex items-center gap-1 rounded-lg bg-red-50 px-2.5 py-1 font-bold text-red-700">
                                <ShieldAlert className="h-3.5 w-3.5" /> Allergies: {pet.allergies}
                              </span>
                            )}
                            {(pet.vet_name || pet.vet_phone) && (
                              <a
                                href={pet.vet_phone ? `tel:${pet.vet_phone}` : undefined}
                                className="inline-flex items-center gap-1 rounded-lg bg-white px-2.5 py-1 font-bold border hover:border-[var(--pb-primary)]"
                                style={{ borderColor: "var(--pb-border)" }}
                              >
                                <Phone className="h-3 w-3" style={{ color: "var(--pb-primary)" }} />
                                Vet: {pet.vet_name || "Clinic"}{pet.vet_phone ? ` · ${pet.vet_phone}` : ""}
                              </a>
                            )}
                          </div>
                        )}

                        {/* Pet Action Buttons */}
                        <div className="mt-4 flex flex-wrap items-center gap-2">
                          <ActionButton
                            onClick={() => setRecordPetId(recordPetId === pet.id ? null : pet.id)}
                            className="pb-btn-primary inline-flex items-center gap-1 rounded-xl px-3 py-1.5 text-xs font-bold"
                          >
                            <Plus className="h-3.5 w-3.5" /> Add Reminder / Log Weight
                          </ActionButton>
                          <ActionButton
                            onClick={() => handleGenerateSchedule(pet)}
                            className="inline-flex items-center gap-1 rounded-xl border bg-white px-3 py-1.5 text-xs font-bold hover:border-[var(--pb-primary)]"
                            style={{ borderColor: "var(--pb-border)" }}
                          >
                            <Sparkles className="h-3.5 w-3.5" style={{ color: "var(--pb-secondary)" }} /> Auto-Schedule Care
                          </ActionButton>
                          <Link
                            href={`/services?pet=${pet.pet_type_slug || "dogs"}`}
                            className="inline-flex items-center gap-1 rounded-xl border bg-white px-3 py-1.5 text-xs font-bold hover:border-[var(--pb-primary)]"
                            style={{ borderColor: "var(--pb-border)" }}
                          >
                            <Stethoscope className="h-3.5 w-3.5" style={{ color: "var(--pb-primary)" }} /> Book Care
                          </Link>
                        </div>
                      </div>

                      {/* Inline Add Reminder / Weight Form */}
                      {recordPetId === pet.id && (
                        <ActionForm
                          onSubmit={handleAddRecord}
                          className="space-y-3 border-b bg-neutral-50/80 p-4 text-xs"
                          style={{ borderColor: "var(--pb-border)" }}
                        >
                          <div className="flex items-center justify-between">
                            <span className="font-extrabold">New Health Reminder / Log for {pet.name}</span>
                            <ActionButton type="button" onClick={() => setRecordPetId(null)} className="opacity-60 hover:opacity-100">
                              <X className="h-4 w-4" />
                            </ActionButton>
                          </div>
                          <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
                            <select
                              value={recType}
                              onChange={(e) => {
                                const t = e.target.value;
                                setRecType(t);
                                if (t === "vaccination") setRecRecurDays(365);
                                else if (t === "medication") setRecRecurDays(90);
                                else if (t === "grooming") setRecRecurDays(30);
                                else setRecRecurDays(0);
                              }}
                              className="rounded-xl border bg-white px-3 py-2 font-semibold"
                              style={{ borderColor: "var(--pb-border)" }}
                            >
                              <option value="vaccination">Vaccination</option>
                              <option value="medication">Medication / Deworming / Tick-Flea</option>
                              <option value="grooming">Grooming Session</option>
                              <option value="appointment">Vet Appointment</option>
                              <option value="weight">Weight Log (auto-updates pet weight)</option>
                            </select>

                            {recType === "weight" ? (
                              <input
                                required
                                type="number"
                                step="0.1"
                                min="0.1"
                                placeholder="Current Weight (kg) *"
                                value={recWeightKg}
                                onChange={(e) => setRecWeightKg(e.target.value)}
                                className="rounded-xl border bg-white px-3 py-2"
                                style={{ borderColor: "var(--pb-border)" }}
                              />
                            ) : (
                              <input
                                required
                                placeholder="Reminder title (e.g. Anti-Rabies Booster) *"
                                value={recTitle}
                                onChange={(e) => setRecTitle(e.target.value)}
                                className="rounded-xl border bg-white px-3 py-2"
                                style={{ borderColor: "var(--pb-border)" }}
                              />
                            )}

                            <div>
                              <label className="mb-0.5 block text-[10px] font-bold uppercase opacity-65">
                                {recType === "weight" ? "Log Date" : "Due Date"}
                              </label>
                              <input
                                type="date"
                                required={recType !== "weight"}
                                value={recDate}
                                onChange={(e) => setRecDate(e.target.value)}
                                className="w-full rounded-xl border bg-white px-3 py-1.5"
                                style={{ borderColor: "var(--pb-border)" }}
                              />
                            </div>

                            {recType !== "weight" && (
                              <div>
                                <label className="mb-0.5 block text-[10px] font-bold uppercase opacity-65">Repeat Cycle</label>
                                <select
                                  value={recRecurDays}
                                  onChange={(e) => setRecRecurDays(Number(e.target.value))}
                                  className="w-full rounded-xl border bg-white px-3 py-1.5"
                                  style={{ borderColor: "var(--pb-border)" }}
                                >
                                  {RECURRENCE_OPTIONS.map((o) => (
                                    <option key={o.value} value={o.value}>{o.label}</option>
                                  ))}
                                </select>
                              </div>
                            )}

                            {recType !== "weight" && (
                              <div>
                                <label className="mb-0.5 block text-[10px] font-bold uppercase opacity-65">Alert Me Before</label>
                                <select
                                  value={recNotifyDays}
                                  onChange={(e) => setRecNotifyDays(Number(e.target.value))}
                                  className="w-full rounded-xl border bg-white px-3 py-1.5"
                                  style={{ borderColor: "var(--pb-border)" }}
                                >
                                  {NOTIFY_OPTIONS.map((o) => (
                                    <option key={o.value} value={o.value}>{o.label}</option>
                                  ))}
                                </select>
                              </div>
                            )}

                            <input
                              placeholder="Notes (vet name, batch no, brand...)"
                              value={recNotes}
                              onChange={(e) => setRecNotes(e.target.value)}
                              className="rounded-xl border bg-white px-3 py-2"
                              style={{ borderColor: "var(--pb-border)" }}
                            />
                          </div>
                          <div className="flex justify-end gap-2">
                            <ActionButton
                              type="button"
                              onClick={() => setRecordPetId(null)}
                              className="rounded-xl border bg-white px-3 py-1.5 font-bold"
                              style={{ borderColor: "var(--pb-border)" }}
                            >
                              Cancel
                            </ActionButton>
                            <ActionButton type="submit" className="pb-btn-primary rounded-xl px-4 py-1.5 font-bold">
                              Save {recType === "weight" ? "Weight" : "Reminder"}
                            </ActionButton>
                          </div>
                        </ActionForm>
                      )}

                      {/* Filter Tabs */}
                      <div className="flex flex-wrap gap-1.5 border-b px-4 py-2.5 text-[11px]" style={{ borderColor: "var(--pb-border)" }}>
                        {[
                          { k: "all", label: `All (${records.length})` },
                          { k: "action", label: "Due / Overdue" },
                          { k: "vaccination", label: "Vaccines" },
                          { k: "medication", label: "Meds" },
                          { k: "grooming", label: "Grooming" },
                          { k: "weight", label: "Weight Log" },
                          { k: "completed", label: "Done" },
                        ].map((t) => (
                          <ActionButton
                            key={t.k}
                            onClick={() => setTabByPet((prev) => ({ ...prev, [pet.id]: t.k }))}
                            className={`rounded-lg px-2.5 py-1 font-bold transition ${
                              activeTab === t.k ? "text-white" : "hover:bg-neutral-100"
                            }`}
                            style={activeTab === t.k ? { backgroundColor: "var(--pb-primary)" } : {}}
                          >
                            {t.label}
                          </ActionButton>
                        ))}
                      </div>

                      {/* Health Records List */}
                      <div className="flex-1 divide-y p-2" style={{ borderColor: "var(--pb-border)" }}>
                        {filteredRecords.length === 0 ? (
                          <div className="p-6 text-center text-xs" style={{ color: "var(--pb-on-surface-muted)" }}>
                            No records in this view. Click <strong>Auto-Schedule Care</strong> or <strong>+ Add Reminder</strong> above.
                          </div>
                        ) : (
                          filteredRecords.map((rec: any) => (
                            <div
                              key={rec.id}
                              className="flex flex-wrap items-start justify-between gap-2 rounded-xl p-3 hover:bg-neutral-50/70"
                            >
                              <div className="flex min-w-0 flex-1 items-start gap-2.5">
                                <ActionButton
                                  onClick={() => toggleRecord(rec.id)}
                                  className={`mt-0.5 flex h-6 w-6 shrink-0 items-center justify-center rounded-lg border transition ${
                                    rec.completed ? "border-emerald-600 bg-emerald-600 text-white" : "border-neutral-300 bg-white hover:border-[var(--pb-primary)]"
                                  }`}
                                  title={rec.completed ? "Mark incomplete" : "Mark completed"}
                                >
                                  {rec.completed ? <CheckCircle2 className="h-3.5 w-3.5" /> : iconFor(rec.record_type)}
                                </ActionButton>
                                <div className="min-w-0 flex-1">
                                  <div className="flex flex-wrap items-center gap-1.5">
                                    <span className={`text-xs font-extrabold ${rec.completed ? "line-through opacity-55" : ""}`}>
                                      {rec.title}
                                    </span>
                                    {statusBadge(rec)}
                                    {rec.recurrence_days > 0 && (
                                      <span className="inline-flex items-center gap-0.5 rounded-md bg-neutral-100 px-1.5 py-0.5 text-[10px] font-bold text-neutral-600">
                                        <Repeat className="h-2.5 w-2.5" /> {rec.recurrence_days}d
                                      </span>
                                    )}
                                  </div>
                                  <div className="mt-0.5 flex flex-wrap items-center gap-2 text-[11px]" style={{ color: "var(--pb-on-surface-muted)" }}>
                                    {rec.due_date && <span>Date: {rec.due_date}</span>}
                                    {rec.value_text && <span className="font-bold text-[var(--pb-primary)]">{rec.value_text}</span>}
                                    {!rec.completed && rec.notify_before_days > 0 && (
                                      <span>· Alert {rec.notify_before_days}d before</span>
                                    )}
                                  </div>
                                  {rec.notes && (
                                    <p className="mt-0.5 text-[11px] opacity-75">{rec.notes}</p>
                                  )}
                                </div>
                              </div>

                              <div className="flex items-center gap-1">
                                {!rec.completed && rec.due_date && (
                                  <ActionButton
                                    onClick={() => downloadIcsReminder(pet.name, rec)}
                                    className="rounded-lg border px-2 py-1 text-[10px] font-bold hover:bg-white"
                                    style={{ borderColor: "var(--pb-border)" }}
                                    title="Download Calendar Reminder (.ics)"
                                  >
                                    <Download className="h-3 w-3" />
                                  </ActionButton>
                                )}
                                <ActionButton
                                  onClick={() => deleteRecord(rec.id)}
                                  className="rounded-lg p-1 text-neutral-400 hover:bg-red-50 hover:text-red-600"
                                  title="Delete record"
                                >
                                  <Trash2 className="h-3.5 w-3.5" />
                                </ActionButton>
                              </div>
                            </div>
                          ))
                        )}
                      </div>
                    </div>
                  );
                })}
              </div>
            )}
          </>
        )}
      </main>

      {/* Add / Edit Pet Modal */}
      {petModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4 backdrop-blur-xs">
          <div className="pb-card relative max-h-[90dvh] w-full max-w-lg overflow-y-auto p-6 shadow-2xl">
            <ActionButton
              type="button"
              onClick={() => setPetModalOpen(false)}
              className="absolute right-4 top-4 rounded-lg p-1.5 hover:bg-neutral-100"
            >
              <X className="h-4 w-4" />
            </ActionButton>
            <h2 className="text-lg font-extrabold">{editingPetId ? "Edit Pet Profile" : "Add Pet Profile"}</h2>
            <p className="mt-0.5 text-xs" style={{ color: "var(--pb-on-surface-muted)" }}>
              Enter Date of Birth so age &amp; life stage update automatically every day.
            </p>

            <ActionForm onSubmit={handleSavePet} className="mt-4 space-y-3 text-xs">
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <div>
                  <label className="mb-1 block font-bold">Pet Name *</label>
                  <input
                    required
                    value={petName}
                    onChange={(e) => setPetName(e.target.value)}
                    placeholder="e.g. Bella"
                    className="w-full rounded-xl border px-3 py-2"
                    style={{ borderColor: "var(--pb-border)" }}
                  />
                </div>
                {!editingPetId && petTypes.length > 1 && (
                  <div>
                    <label className="mb-1 block font-bold">Pet Type *</label>
                    <select
                      value={petTypeId}
                      onChange={(e) => setPetTypeId(Number(e.target.value))}
                      className="w-full rounded-xl border px-3 py-2"
                      style={{ borderColor: "var(--pb-border)" }}
                    >
                      {petTypes.map((pt) => (
                        <option key={pt.id} value={pt.id}>{pt.name}</option>
                      ))}
                    </select>
                  </div>
                )}
                <div>
                  <label className="mb-1 block font-bold">Breed *</label>
                  <input
                    required
                    value={breed}
                    onChange={(e) => setBreed(e.target.value)}
                    placeholder="e.g. Golden Retriever"
                    className="w-full rounded-xl border px-3 py-2"
                    style={{ borderColor: "var(--pb-border)" }}
                  />
                </div>
                <div>
                  <label className="mb-1 flex items-center justify-between font-bold">
                    <span>Date of Birth *</span>
                    {dob && (
                      <span className="text-[10px]" style={{ color: "var(--pb-primary)" }}>
                        {previewAgeFromDob(dob)}
                      </span>
                    )}
                  </label>
                  <input
                    required
                    type="date"
                    max={new Date().toISOString().split("T")[0]}
                    value={dob}
                    onChange={(e) => setDob(e.target.value)}
                    className="w-full rounded-xl border px-3 py-2"
                    style={{ borderColor: "var(--pb-border)" }}
                  />
                </div>
                <div>
                  <label className="mb-1 block font-bold">Weight (kg)</label>
                  <input
                    type="number"
                    step="0.1"
                    min="0"
                    value={weightKg}
                    onChange={(e) => setWeightKg(e.target.value)}
                    placeholder="e.g. 14.5"
                    className="w-full rounded-xl border px-3 py-2"
                    style={{ borderColor: "var(--pb-border)" }}
                  />
                </div>
                <div>
                  <label className="mb-1 block font-bold">Gender</label>
                  <select
                    value={gender}
                    onChange={(e) => setGender(e.target.value)}
                    className="w-full rounded-xl border px-3 py-2"
                    style={{ borderColor: "var(--pb-border)" }}
                  >
                    <option value="Male">Male</option>
                    <option value="Female">Female</option>
                  </select>
                </div>
                <div>
                  <label className="mb-1 block font-bold">Microchip ID (optional)</label>
                  <input
                    value={microchipId}
                    onChange={(e) => setMicrochipId(e.target.value)}
                    placeholder="e.g. 900118001234567"
                    className="w-full rounded-xl border px-3 py-2"
                    style={{ borderColor: "var(--pb-border)" }}
                  />
                </div>
                <div>
                  <label className="mb-1 block font-bold">Allergies / Diet Notes</label>
                  <input
                    value={allergies}
                    onChange={(e) => setAllergies(e.target.value)}
                    placeholder="e.g. Chicken allergy, grain-free"
                    className="w-full rounded-xl border px-3 py-2"
                    style={{ borderColor: "var(--pb-border)" }}
                  />
                </div>
                <div>
                  <label className="mb-1 block font-bold">Primary Vet Name</label>
                  <input
                    value={vetName}
                    onChange={(e) => setVetName(e.target.value)}
                    placeholder="e.g. Dr. Karthik (Anna Nagar)"
                    className="w-full rounded-xl border px-3 py-2"
                    style={{ borderColor: "var(--pb-border)" }}
                  />
                </div>
                <div>
                  <label className="mb-1 block font-bold">Vet Phone</label>
                  <input
                    value={vetPhone}
                    onChange={(e) => setVetPhone(e.target.value)}
                    placeholder="+91 98421 00000"
                    className="w-full rounded-xl border px-3 py-2"
                    style={{ borderColor: "var(--pb-border)" }}
                  />
                </div>
              </div>

              <label className="flex cursor-pointer items-center gap-2 pt-1 font-semibold">
                <input
                  type="checkbox"
                  checked={isNeutered}
                  onChange={(e) => setIsNeutered(e.target.checked)}
                  className="h-4 w-4 accent-[var(--pb-primary)]"
                />
                Spayed / Neutered
              </label>

              {!editingPetId && (
                <label
                  className="flex cursor-pointer items-start gap-2 rounded-xl border p-3 font-semibold"
                  style={{ borderColor: "var(--pb-border)", backgroundColor: "var(--pb-primary-soft)" }}
                >
                  <input
                    type="checkbox"
                    checked={autoSchedule}
                    onChange={(e) => setAutoSchedule(e.target.checked)}
                    className="mt-0.5 h-4 w-4 accent-[var(--pb-primary)]"
                  />
                  <span>
                    Auto-generate recommended vaccination, deworming, tick/flea &amp; grooming reminders based on species &amp; age
                  </span>
                </label>
              )}

              <div className="flex justify-end gap-2 pt-2">
                <ActionButton
                  type="button"
                  onClick={() => setPetModalOpen(false)}
                  className="rounded-xl border px-4 py-2 font-bold"
                  style={{ borderColor: "var(--pb-border)" }}
                >
                  Cancel
                </ActionButton>
                <ActionButton
                  type="submit"
                  disabled={savingPet}
                  className="pb-btn-primary rounded-xl px-5 py-2 font-bold disabled:opacity-60"
                >
                  {savingPet ? "Saving..." : editingPetId ? "Update Pet" : "Save Pet Profile"}
                </ActionButton>
              </div>
            </ActionForm>
          </div>
        </div>
      )}

      <StorefrontFooter />
    </div>
  );
}
