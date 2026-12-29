"use client";

import React, { useEffect, useRef, useState } from "react";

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

export function OrderMapPreview({
  delivery,
  shop,
}: {
  delivery: { lat: number; lng: number; label: string };
  shop?: { lat: number; lng: number; label: string } | null;
}) {
  const ref = useRef<HTMLDivElement>(null);
  const mapRef = useRef<any>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    let cancelled = false;
    loadLeaflet()
      .then(() => {
        if (cancelled || !ref.current || mapRef.current) return;
        const L = window.L;
        const map = L.map(ref.current);
        L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
          attribution: "&copy; OpenStreetMap contributors",
          maxZoom: 19,
        }).addTo(map);
        const points: [number, number][] = [[delivery.lat, delivery.lng]];
        L.marker([delivery.lat, delivery.lng])
          .addTo(map)
          .bindTooltip(`Delivery: ${delivery.label}`);
        if (shop && shop.lat != null && shop.lng != null) {
          points.push([shop.lat, shop.lng]);
          const brandColor =
            getComputedStyle(document.documentElement).getPropertyValue("--pb-primary").trim() || "#082B68";
          L.circleMarker([shop.lat, shop.lng], {
            radius: 7,
            color: brandColor,
            weight: 2,
            fillColor: brandColor,
            fillOpacity: 0.85,
          })
            .addTo(map)
            .bindTooltip(`Shop: ${shop.label}`);
        }
        map.fitBounds(points, { padding: [30, 30], maxZoom: 15 });
        mapRef.current = map;
      })
      .catch(() => {
        if (!cancelled) setFailed(true);
      });
    return () => {
      cancelled = true;
      if (mapRef.current) {
        mapRef.current.remove();
        mapRef.current = null;
      }
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [delivery.lat, delivery.lng, shop?.lat, shop?.lng]);

  if (failed) {
    return (
      <div
        className="rounded-xl border p-3 text-center text-xs"
        style={{ borderColor: "var(--pb-border)", color: "var(--pb-on-surface-muted)" }}
      >
        Map could not be loaded — use the "Delivery pin on map" link instead.
      </div>
    );
  }

  return (
    <div
      ref={ref}
      className="h-52 w-full rounded-xl border"
      style={{ borderColor: "var(--pb-border)" }}
    />
  );
}
