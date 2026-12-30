"use client";

import { ActionButton, ActionForm } from "@/components/ActionControls";

import React, { useEffect, useRef, useState } from "react";
import { LocateFixed, Loader2, MapPin, Search, X, Bookmark, Clock3, Map } from "lucide-react";
import { useApp, Locality } from "@/context/AppContext";
import { apiFetch } from "@/lib/api";

declare global {
  interface Window {
    L?: any;
  }
}

let leafletPromise: Promise<void> | null = null;
function loadLeaflet(): Promise<void> {
  if (window.L) return Promise.resolve();
  if (leafletPromise) return leafletPromise;
  leafletPromise = new Promise((resolve, reject) => {
    const link = document.createElement("link");
    link.rel = "stylesheet";
    link.href = "https://unpkg.com/leaflet@1.9.4/dist/leaflet.css";
    document.head.appendChild(link);
    const s = document.createElement("script");
    s.src = "https://unpkg.com/leaflet@1.9.4/dist/leaflet.js";
    s.onload = () => resolve();
    s.onerror = () => {
      leafletPromise = null;
      reject(new Error("map load failed"));
    };
    document.body.appendChild(s);
  });
  return leafletPromise;
}

async function reverseGeocode(lat: number, lng: number): Promise<{ name: string; pincode: string }> {
  let name = `Pinned Location (${lat.toFixed(3)}, ${lng.toFixed(3)})`;
  let pincode = "";
  try {
    const res = await fetch(
      `https://nominatim.openstreetmap.org/reverse?format=json&lat=${lat}&lon=${lng}`,
      { headers: { Accept: "application/json" } }
    );
    if (res.ok) {
      const geo = await res.json();
      const addr = geo.address || {};
      const area =
        addr.suburb || addr.neighbourhood || addr.city_district || addr.town || addr.village || addr.road;
      const city = addr.city || addr.state_district || "Madurai";
      if (area) name = `${area}, ${city}`;
      if (addr.postcode) pincode = String(addr.postcode);
    }
  } catch {
    // fall back to coordinate label
  }
  return { name, pincode };
}

export function MapPicker({
  onSelect,
  initial,
  focus,
}: {
  onSelect: (loc: Locality) => void;
  initial?: { lat: number; lng: number };
  focus?: { lat: number; lng: number } | null;
}) {
  const ref = useRef<HTMLDivElement>(null);
  const mapRef = useRef<any>(null);
  const markerRef = useRef<any>(null);
  const [ready, setReady] = useState(false);
  const [failed, setFailed] = useState(false);
  const [picked, setPicked] = useState<{ lat: number; lng: number } | null>(initial ?? null);
  const [confirming, setConfirming] = useState(false);

  useEffect(() => {
    loadLeaflet()
      .then(() => setReady(true))
      .catch(() => setFailed(true));
  }, []);

  useEffect(() => {
    if (!ready || !ref.current || mapRef.current) return;
    const L = window.L;
    const map = L.map(ref.current).setView(
      initial ? [initial.lat, initial.lng] : [9.9252, 78.1198],
      initial ? 16 : 12
    );
    L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
      attribution: "&copy; OpenStreetMap contributors",
      maxZoom: 19,
    }).addTo(map);
    const dropMarker = (latlng: any) => {
      if (markerRef.current) {
        markerRef.current.setLatLng(latlng);
      } else {
        const marker = L.marker(latlng, { draggable: true }).addTo(map);
        marker.on("dragend", () => {
          const p = marker.getLatLng();
          setPicked({ lat: p.lat, lng: p.lng });
        });
        markerRef.current = marker;
      }
      setPicked({ lat: latlng.lat, lng: latlng.lng });
    };
    map.on("click", (e: any) => dropMarker(e.latlng));
    if (initial) dropMarker({ lat: initial.lat, lng: initial.lng });
    mapRef.current = map;
    return () => {
      map.remove();
      mapRef.current = null;
      markerRef.current = null;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [ready]);

  useEffect(() => {
    if (!ready || !focus || !mapRef.current) return;
    const L = window.L;
    mapRef.current.flyTo([focus.lat, focus.lng], 16);
    if (markerRef.current) markerRef.current.setLatLng([focus.lat, focus.lng]);
    else {
      const marker = L.marker([focus.lat, focus.lng], { draggable: true }).addTo(mapRef.current);
      marker.on("dragend", () => {
        const p = marker.getLatLng();
        setPicked({ lat: p.lat, lng: p.lng });
      });
      markerRef.current = marker;
    }
    setPicked({ lat: focus.lat, lng: focus.lng });
  }, [focus, ready]);

  const confirm = async () => {
    if (!picked) return;
    setConfirming(true);
    const { name, pincode } = await reverseGeocode(picked.lat, picked.lng);
    onSelect({ name, pincode, lat: picked.lat, lng: picked.lng });
    setConfirming(false);
  };

  if (failed) {
    return (
      <div className="rounded-xl border p-4 text-center text-xs" style={{ borderColor: "var(--pb-border)", color: "var(--pb-on-surface-muted)" }}>
        Map could not be loaded. Use GPS or pick an area instead.
      </div>
    );
  }

  return (
    <div>
      <div ref={ref} className="h-52 w-full rounded-xl border" style={{ borderColor: "var(--pb-border)" }} />
      <ActionButton
        type="button"
        disabled={!picked || confirming}
        onClick={confirm}
        className="pb-btn-primary mt-2 flex w-full items-center justify-center gap-2 rounded-xl px-4 py-2.5 text-xs font-bold disabled:opacity-50"
      >
        {confirming ? (
          <>
            <Loader2 className="h-3.5 w-3.5 animate-spin" /> Locating address...
          </>
        ) : picked ? (
          `Use pinned point (${picked.lat.toFixed(4)}, ${picked.lng.toFixed(4)})`
        ) : (
          "Tap the map to drop a pin"
        )}
      </ActionButton>
    </div>
  );
}

const MADURAI_CENTER = { lat: 9.9252, lng: 78.1198 };
const SERVICE_AREA_KM = 75;

function kmFromMadurai(lat: number, lng: number): number {
  const r = 6371;
  const dphi = ((lat - MADURAI_CENTER.lat) * Math.PI) / 180;
  const dlambda = ((lng - MADURAI_CENTER.lng) * Math.PI) / 180;
  const a =
    Math.sin(dphi / 2) ** 2 +
    Math.cos((MADURAI_CENTER.lat * Math.PI) / 180) *
      Math.cos((lat * Math.PI) / 180) *
      Math.sin(dlambda / 2) ** 2;
  return 2 * r * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a));
}

export function LocationModal() {
  const {
    user,
    locationModalOpen,
    setLocationModalOpen,
    locality,
    locationModalTab,
    setLocality,
    detectCurrentLocation,
    locatingGps,
    showToast,
  } = useApp();

  const [q, setQ] = useState("");
  const [tab, setTab] = useState<"search" | "map">("search");
  const [searching, setSearching] = useState(false);
  const [searchResults, setSearchResults] = useState<any[] | null>(null);
  const [mapFocus, setMapFocus] = useState<{ lat: number; lng: number } | null>(null);
  const [savedAddresses, setSavedAddresses] = useState<any[]>([]);
  const [recents, setRecents] = useState<any[]>([]);

  useEffect(() => {
    if (!locationModalOpen) return;
    if (user) {
      apiFetch<{ addresses: any[] }>("/api/addresses")
        .then((r) => setSavedAddresses(r.addresses || []))
        .catch(() => {});
    } else {
      setSavedAddresses([]);
    }
    const clientKey = user ? undefined : localStorage.getItem("pb_client_key");
    apiFetch<{ recent: any[] }>(
      `/api/locations/recent${clientKey ? `?client_key=${encodeURIComponent(clientKey)}` : ""}`
    )
      .then((r) => setRecents(r.recent || []))
      .catch(() => {});
  }, [locationModalOpen, user]);

  useEffect(() => {
    if (locationModalOpen) setTab(locationModalTab);
  }, [locationModalOpen, locationModalTab]);

  useEffect(() => {
    if (!locationModalOpen || !locality) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") setLocationModalOpen(false);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [locationModalOpen, locality, setLocationModalOpen]);

  const searchAddress = async (e?: React.FormEvent, signal?: AbortSignal) => {
    e?.preventDefault();
    const query = q.trim();
    if (!query || searching) return;
    setSearching(true);
    try {
      const res = await fetch(
        `https://nominatim.openstreetmap.org/search?format=jsonv2&addressdetails=1&q=${encodeURIComponent(
          query
        )}&countrycodes=in&limit=6&viewbox=77.8,10.3,78.7,9.6`,
        { headers: { Accept: "application/json" }, signal }
      );
      if (!res.ok) throw new Error("search failed");
      const data = await res.json();
      setSearchResults(Array.isArray(data) ? data : []);
    } catch {
      if (!signal?.aborted) setSearchResults([]);
    } finally {
      if (!signal?.aborted) setSearching(false);
    }
  };

  // Google Maps-style autocomplete — debounced suggestions while typing.
  // NOTE: must stay above the `if (!locationModalOpen) return null` below —
  // hooks after an early return crash with React error #310 (hook count
  // changes when the modal opens).
  useEffect(() => {
    const query = q.trim();
    if (query.length < 3) {
      setSearchResults(null);
      return;
    }
    const controller = new AbortController();
    const t = window.setTimeout(() => void searchAddress(undefined, controller.signal), 450);
    return () => {
      window.clearTimeout(t);
      controller.abort();
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [q]);

  if (!locationModalOpen) return null;
  const canClose = Boolean(locality);
  const outsideServiceArea = Boolean(
    locality && kmFromMadurai(locality.lat, locality.lng) > SERVICE_AREA_KM
  );

  const pickSearchResult = (r: any) => {
    setMapFocus({ lat: Number(r.lat), lng: Number(r.lon) });
    setTab("map");
  };

  const pickRecent = (r: any) =>
    setLocality({ name: r.name, pincode: r.pincode || "", lat: r.lat, lng: r.lng, isGps: r.is_gps });

  const pickAddress = (a: any) =>
    setLocality({
      name: `${a.locality || a.label}, ${a.city}`,
      pincode: a.pincode || "",
      lat: a.lat,
      lng: a.lng,
    });

  const saveCurrentAsAddress = async () => {
    if (!locality) return;
    try {
      await apiFetch("/api/addresses", {
        method: "POST",
        body: JSON.stringify({
          label: "Saved",
          locality: locality.name.split(",")[0],
          city: locality.name.split(",")[1]?.trim() || "Madurai",
          pincode: locality.pincode || "",
          lat: locality.lat,
          lng: locality.lng,
        }),
      });
      const r = await apiFetch<{ addresses: any[] }>("/api/addresses");
      setSavedAddresses(r.addresses || []);
      showToast("Location saved to your addresses");
    } catch {
      showToast("Could not save address");
    }
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4 backdrop-blur-sm"
      onClick={() => canClose && setLocationModalOpen(false)}
    >
      <div
        className="pb-card relative max-h-[calc(100dvh-2rem)] w-full max-w-md overflow-y-auto p-6 shadow-2xl"
        onClick={(e) => e.stopPropagation()}
      >
        {canClose && (
          <ActionButton
            onClick={() => setLocationModalOpen(false)}
            className="absolute right-4 top-4 rounded-lg p-1.5 hover:bg-neutral-100"
            aria-label="Close"
          >
            <X className="h-4 w-4" />
          </ActionButton>
        )}

        <div
          className="mx-auto flex h-12 w-12 items-center justify-center rounded-full"
          style={{ backgroundColor: "var(--pb-primary-soft)", color: "var(--pb-primary)" }}
        >
          <MapPin className="h-6 w-6" />
        </div>
        <h2 className="mt-3 text-center text-lg font-extrabold">Set your delivery location</h2>
        <p className="mt-1 text-center text-xs" style={{ color: "var(--pb-on-surface-muted)" }}>
          Location is required to show nearby Madurai shops and exact distance-based delivery.
        </p>

        {outsideServiceArea && (
          <div
            className="mt-3 rounded-xl px-3.5 py-2.5 text-xs font-semibold"
            style={{ backgroundColor: "var(--pb-error-soft)", color: "var(--pb-error)" }}
          >
            We don't deliver to {locality!.name} yet — we currently serve Madurai only.
            You can still browse shops, but checkout won't be available. Pick a Madurai
            area below to shop normally.
          </div>
        )}

        <ActionButton
          type="button"
          disabled={locatingGps}
          onClick={() => void detectCurrentLocation()}
          className="pb-btn-primary mt-5 flex w-full items-center justify-center gap-2 rounded-xl px-4 py-3 text-sm font-bold shadow-sm"
        >
          {locatingGps ? (
            <>
              <Loader2 className="h-4 w-4 animate-spin" /> Detecting your location...
            </>
          ) : (
            <>
              <LocateFixed className="h-4 w-4" /> Use My Current Location (GPS)
            </>
          )}
        </ActionButton>

        {savedAddresses.length > 0 && (
          <div className="mt-4">
            <div className="flex items-center gap-1.5 px-1 text-[10px] font-bold uppercase tracking-wider" style={{ color: "var(--pb-on-surface-muted)" }}>
              <Bookmark className="h-3 w-3" /> Saved Addresses
            </div>
            <div className="mt-1">
              {savedAddresses.map((a) => (
                <ActionButton
                  key={a.id}
                  onClick={() => pickAddress(a)}
                  className="flex w-full items-center justify-between rounded-lg px-3 py-2 text-left text-sm hover:bg-neutral-50"
                >
                  <span>
                    <span className="font-bold">{a.label}</span> — {a.locality || a.address_line}, {a.city} {a.pincode}
                  </span>
                  <MapPin className="h-3.5 w-3.5 opacity-40" />
                </ActionButton>
              ))}
            </div>
          </div>
        )}

        {recents.length > 0 && (
          <div className="mt-3">
            <div className="flex items-center gap-1.5 px-1 text-[10px] font-bold uppercase tracking-wider" style={{ color: "var(--pb-on-surface-muted)" }}>
              <Clock3 className="h-3 w-3" /> Recent Locations
            </div>
            <div className="mt-1">
              {recents.map((r, i) => (
                <ActionButton
                  key={i}
                  onClick={() => pickRecent(r)}
                  className="flex w-full items-center justify-between rounded-lg px-3 py-2 text-left text-sm hover:bg-neutral-50"
                >
                  <span>{r.name}{r.pincode ? ` · ${r.pincode}` : ""}</span>
                  <MapPin className="h-3.5 w-3.5 opacity-40" />
                </ActionButton>
              ))}
            </div>
          </div>
        )}

        <div className="mt-4 flex rounded-xl border p-1 text-xs font-bold" style={{ borderColor: "var(--pb-border)" }}>
          <ActionButton
            type="button"
            onClick={() => setTab("search")}
            className={`flex-1 rounded-lg py-1.5 ${tab === "search" ? "bg-neutral-100" : ""}`}
          >
            Search address / area
          </ActionButton>
          <ActionButton
            type="button"
            onClick={() => setTab("map")}
            className={`flex-1 rounded-lg py-1.5 ${tab === "map" ? "bg-neutral-100" : ""}`}
          >
            <span className="inline-flex items-center gap-1"><Map className="h-3 w-3" /> Pick on map</span>
          </ActionButton>
        </div>

        {tab === "search" ? (
          <>
            <ActionForm
              onSubmit={searchAddress}
              className="mt-3 flex items-center gap-2 rounded-xl border bg-white px-3 py-2"
              style={{ borderColor: "var(--pb-border)" }}
            >
              <Search className="h-4 w-4 shrink-0" style={{ color: "var(--pb-on-surface-muted)" }} />
              <input
                value={q}
                onChange={(e) => setQ(e.target.value)}
                placeholder="Search your street, area or landmark..."
                className="w-full text-base outline-none"
              />
              <ActionButton
                type="submit"
                disabled={searching || !q.trim()}
                className="shrink-0 text-xs font-bold disabled:opacity-50"
                style={{ color: "var(--pb-primary)" }}
              >
                {searching ? "Searching..." : "Search"}
              </ActionButton>
            </ActionForm>
            <div className="mt-1 max-h-60 overflow-y-auto">
              {searching && (
                <div className="px-3 pt-2 text-[11px] font-semibold" style={{ color: "var(--pb-on-surface-muted)" }}>
                  Searching…
                </div>
              )}
              {searchResults === null ? (
                <div className="px-3 py-4 text-center text-xs" style={{ color: "var(--pb-on-surface-muted)" }}>
                  Start typing — suggestions appear as you type. Then confirm the exact pin on the map.
                </div>
              ) : searchResults.length === 0 ? (
                <div className="px-3 py-4 text-center text-xs" style={{ color: "var(--pb-on-surface-muted)" }}>
                  No matches — try a nearby landmark, or drop a pin on the map.
                </div>
              ) : (
                searchResults.map((r, i) => {
                  const primary = r.name || r.display_name.split(",")[0];
                  const secondary = r.display_name.startsWith(primary)
                    ? r.display_name.slice(primary.length).replace(/^,\s*/, "")
                    : r.display_name;
                  return (
                    <ActionButton
                      key={i}
                      onClick={() => pickSearchResult(r)}
                      className="flex w-full items-center gap-2.5 rounded-lg px-3 py-2.5 text-left hover:bg-neutral-50"
                    >
                      <MapPin className="h-4 w-4 shrink-0 opacity-40" />
                      <span className="min-w-0">
                        <span className="block truncate text-sm font-bold">{primary}</span>
                        <span className="block truncate text-xs" style={{ color: "var(--pb-on-surface-muted)" }}>
                          {secondary}
                        </span>
                      </span>
                    </ActionButton>
                  );
                })
              )}
            </div>
          </>
        ) : (
          <div className="mt-3">
            <MapPicker onSelect={(loc) => setLocality(loc)} focus={mapFocus} />
          </div>
        )}

        {user && locality && (
          <ActionButton
            type="button"
            onClick={saveCurrentAsAddress}
            className="mt-4 w-full rounded-xl border px-4 py-2.5 text-xs font-bold hover:bg-neutral-50"
            style={{ borderColor: "var(--pb-border)" }}
          >
            Save &ldquo;{locality.name}&rdquo; to my addresses
          </ActionButton>
        )}
      </div>
    </div>
  );
}

export function LocationGate({ message }: { message?: string }) {
  const { setLocationModalOpen, detectCurrentLocation, locatingGps } = useApp();

  return (
    <div className="pb-card mx-auto max-w-lg p-10 text-center">
      <MapPin className="mx-auto h-12 w-12 opacity-30" />
      <h1 className="mt-4 text-xl font-extrabold">Location needed</h1>
      <p className="mt-2 text-sm" style={{ color: "var(--pb-on-surface-muted)" }}>
        {message || "Set your delivery location to see nearby shops and exact delivery distance."}
      </p>
      <div className="mt-6 flex flex-col justify-center gap-2 sm:flex-row">
        <ActionButton
          type="button"
          disabled={locatingGps}
          onClick={() => void detectCurrentLocation()}
          className="pb-btn-primary inline-flex items-center justify-center gap-2 rounded-xl px-6 py-3 text-sm font-bold"
        >
          {locatingGps ? (
            <>
              <Loader2 className="h-4 w-4 animate-spin" /> Detecting...
            </>
          ) : (
            <>
              <LocateFixed className="h-4 w-4" /> Use Current Location
            </>
          )}
        </ActionButton>
        <ActionButton
          type="button"
          onClick={() => setLocationModalOpen(true)}
          className="rounded-xl border bg-white px-6 py-3 text-sm font-bold"
          style={{ borderColor: "var(--pb-border)" }}
        >
          Choose Area
        </ActionButton>
      </div>
    </div>
  );
}
