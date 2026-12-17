"use client";

import React, { useState } from "react";
import { X, ShieldCheck, Store, User as UserIcon } from "lucide-react";
import { useApp } from "@/context/AppContext";
import { useRouter } from "next/navigation";

export function AuthModal() {
  const { authModalOpen, setAuthModalOpen, login, register } = useApp();
  const router = useRouter();
  const [mode, setMode] = useState<"login" | "register">("login");
  const [email, setEmail] = useState("customer@pawbazaar.in");
  const [password, setPassword] = useState("password123");
  const [fullName, setFullName] = useState("");
  const [phone, setPhone] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  if (!authModalOpen) return null;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      if (mode === "login") {
        const u = await login(email, password);
        if (u.role === "shop_owner") router.push("/shop");
        if (u.role === "admin") router.push("/admin");
      } else {
        await register({ email, password, full_name: fullName, phone });
      }
    } catch (err: any) {
      setError(err.message || "Authentication failed");
    } finally {
      setLoading(false);
    }
  };

  const quickLogin = async (demoEmail: string, redirectPath?: string) => {
    setError("");
    setLoading(true);
    try {
      await login(demoEmail, "password123");
      if (redirectPath) router.push(redirectPath);
    } catch (err: any) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4 backdrop-blur-xs">
      <div className="pb-card relative w-full max-w-md p-6 sm:p-8">
        <button
          onClick={() => setAuthModalOpen(false)}
          className="absolute right-4 top-4 rounded-lg p-1.5 text-neutral-500 hover:bg-neutral-100"
          aria-label="Close"
        >
          <X className="h-5 w-5" />
        </button>

        <div className="mb-5">
          <span
            className="inline-block rounded-full px-3 py-1 text-xs font-semibold"
            style={{
              backgroundColor: "var(--pb-primary-soft)",
              color: "var(--pb-primary-soft-text)",
            }}
          >
            PawBazaar Account
          </span>
          <h2 className="mt-2 text-2xl font-bold tracking-tight">
            {mode === "login" ? "Sign in to continue" : "Create your account"}
          </h2>
          <p className="mt-1 text-sm" style={{ color: "var(--pb-on-surface-muted)" }}>
            FastAPI JWT auth — one click below to preview any role.
          </p>
        </div>

        {/* One-click Demo Accounts */}
        <div className="mb-5 grid grid-cols-1 gap-2 rounded-xl border p-3" style={{ borderColor: "var(--pb-border)", backgroundColor: "var(--pb-surface)" }}>
          <div className="text-xs font-semibold uppercase tracking-wider" style={{ color: "var(--pb-on-surface-muted)" }}>
            Instant Demo Logins (password: password123)
          </div>
          <div className="grid grid-cols-3 gap-2">
            <button
              type="button"
              disabled={loading}
              onClick={() => quickLogin("customer@pawbazaar.in")}
              className="flex flex-col items-center gap-1 rounded-lg border bg-white px-2 py-2 text-xs font-medium hover:border-[var(--pb-primary)]"
              style={{ borderColor: "var(--pb-border)" }}
            >
              <UserIcon className="h-4 w-4" style={{ color: "var(--pb-primary)" }} />
              Customer
            </button>
            <button
              type="button"
              disabled={loading}
              onClick={() => quickLogin("shop@pawbazaar.in", "/shop")}
              className="flex flex-col items-center gap-1 rounded-lg border bg-white px-2 py-2 text-xs font-medium hover:border-[var(--pb-primary)]"
              style={{ borderColor: "var(--pb-border)" }}
            >
              <Store className="h-4 w-4" style={{ color: "var(--pb-secondary)" }} />
              Shop Owner
            </button>
            <button
              type="button"
              disabled={loading}
              onClick={() => quickLogin("admin@pawbazaar.in", "/admin")}
              className="flex flex-col items-center gap-1 rounded-lg border bg-white px-2 py-2 text-xs font-medium hover:border-[var(--pb-primary)]"
              style={{ borderColor: "var(--pb-border)" }}
            >
              <ShieldCheck className="h-4 w-4" style={{ color: "var(--pb-primary)" }} />
              Admin
            </button>
          </div>
        </div>

        {error && (
          <div
            className="mb-4 rounded-lg px-3 py-2 text-sm font-medium"
            style={{ backgroundColor: "var(--pb-error-soft)", color: "var(--pb-error)" }}
          >
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-3.5">
          {mode === "register" && (
            <>
              <div>
                <label className="mb-1 block text-xs font-semibold">Full Name</label>
                <input
                  type="text"
                  required
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  className="w-full rounded-lg border bg-white px-3.5 py-2.5 text-sm outline-none focus:border-[var(--pb-primary)]"
                  style={{ borderColor: "var(--pb-border)" }}
                  placeholder="Santhosh Kumar"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-semibold">Phone</label>
                <input
                  type="text"
                  required
                  value={phone}
                  onChange={(e) => setPhone(e.target.value)}
                  className="w-full rounded-lg border bg-white px-3.5 py-2.5 text-sm outline-none focus:border-[var(--pb-primary)]"
                  style={{ borderColor: "var(--pb-border)" }}
                  placeholder="+91 98421 00000"
                />
              </div>
            </>
          )}

          <div>
            <label className="mb-1 block text-xs font-semibold">Email</label>
            <input
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className="w-full rounded-lg border bg-white px-3.5 py-2.5 text-sm outline-none focus:border-[var(--pb-primary)]"
              style={{ borderColor: "var(--pb-border)" }}
            />
          </div>

          <div>
            <label className="mb-1 block text-xs font-semibold">Password</label>
            <input
              type="password"
              required
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="w-full rounded-lg border bg-white px-3.5 py-2.5 text-sm outline-none focus:border-[var(--pb-primary)]"
              style={{ borderColor: "var(--pb-border)" }}
            />
          </div>

          <button
            type="submit"
            disabled={loading}
            className="pb-btn-primary w-full rounded-lg py-2.5 text-sm font-semibold"
          >
            {loading ? "Please wait..." : mode === "login" ? "Sign In" : "Create Account"}
          </button>
        </form>

        <div className="mt-4 text-center text-xs" style={{ color: "var(--pb-on-surface-muted)" }}>
          {mode === "login" ? (
            <>
              New to PawBazaar?{" "}
              <button
                type="button"
                onClick={() => setMode("register")}
                className="font-semibold underline"
                style={{ color: "var(--pb-primary)" }}
              >
                Create an account
              </button>
            </>
          ) : (
            <>
              Already have an account?{" "}
              <button
                type="button"
                onClick={() => setMode("login")}
                className="font-semibold underline"
                style={{ color: "var(--pb-primary)" }}
              >
                Sign in
              </button>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
