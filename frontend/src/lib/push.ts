"use client";

import { Capacitor } from "@capacitor/core";
import { PushNotifications } from "@capacitor/push-notifications";
import { apiFetch } from "@/lib/api";

const TOKEN_KEY = "pb_fcm_token";
let wired = false;

async function sendTokenToBackend(token: string, auth: string | null) {
  try {
    await apiFetch("/api/device-tokens", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        ...(auth ? { Authorization: `Bearer ${auth}` } : {}),
      },
      body: JSON.stringify({ token, platform: "android" }),
    });
  } catch {
    // Token sync is best-effort; retried on next registration/login.
  }
}

/** Re-send the cached FCM token after login/logout so it binds to the user. */
export async function syncDeviceToken(auth: string | null) {
  const token = localStorage.getItem(TOKEN_KEY);
  if (token) await sendTokenToBackend(token, auth);
}

/** Remove this device's token on logout. */
export async function removeDeviceToken(auth: string | null) {
  const token = localStorage.getItem(TOKEN_KEY);
  if (!token || !auth) return;
  try {
    await apiFetch("/api/device-tokens", {
      method: "DELETE",
      headers: { "Content-Type": "application/json", Authorization: `Bearer ${auth}` },
      body: JSON.stringify({ token }),
    });
  } catch {
    /* best-effort */
  }
}

/**
 * Wire the Capacitor push plugin: permission → registration → token upload →
 * notification taps. Taps are dispatched as `uyimo:push-open` CustomEvents;
 * MobileShell listens and routes to the deep_link inside `data`.
 */
export function initPushNotifications() {
  if (!Capacitor.isNativePlatform() || wired) return;
  wired = true;

  try {
    PushNotifications.addListener("registration", ({ value }) => {
      localStorage.setItem(TOKEN_KEY, value);
      sendTokenToBackend(value, localStorage.getItem("pb_token"));
    });

    PushNotifications.addListener("pushNotificationActionPerformed", (event) => {
      const link = event.notification?.data?.deep_link;
      if (typeof link === "string" && link.startsWith("/m")) {
        window.dispatchEvent(new CustomEvent("uyimo:push-open", { detail: link }));
      }
    });

    PushNotifications.requestPermissions()
      .then((res) => {
        if (res.receive === "granted") PushNotifications.register();
      })
      .catch(() => {});
  } catch {
    // Plugin not present in the installed native build — push stays off.
  }
}
