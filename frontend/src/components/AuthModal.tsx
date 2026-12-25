"use client";

import { ActionButton, ActionForm } from "@/components/ActionControls";

import React, { useEffect, useState } from "react";
import { X } from "lucide-react";
import { useApp } from "@/context/AppContext";
import { apiFetch } from "@/lib/api";

export function AuthModal() {
  const { authModalOpen, setAuthModalOpen, requestOtp, verifyOtp } = useApp();
  const [phone, setPhone] = useState("");
  const [email, setEmail] = useState("");
  const [otp, setOtp] = useState("");
  const [fullName, setFullName] = useState("");
  const [challenge, setChallenge] = useState("");
  const [sentTo, setSentTo] = useState("");
  const [retryAt, setRetryAt] = useState(0);
  const [remaining, setRemaining] = useState(0);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const [channel, setChannel] = useState<"email" | "sms">("email");
  const [testInfo, setTestInfo] = useState<{ enabled: boolean; otp?: string; accounts: { phone: string; email: string }[] } | null>(null);
  const emailOtp = channel === "email";

  useEffect(() => {
    apiFetch<{ channel: "email" | "sms" }>("/api/auth/otp/config").then(res => setChannel(res.channel)).catch(() => {});
    apiFetch<{ enabled: boolean; otp?: string; accounts: { phone: string; email: string }[] }>("/api/auth/otp/test-accounts").then(setTestInfo).catch(() => {});
  }, []);

  useEffect(() => {
    const update = () => setRemaining(Math.max(0, Math.ceil((retryAt - Date.now()) / 1000)));
    update();
    const timer = setInterval(update, 1000);
    return () => clearInterval(timer);
  }, [retryAt]);

  useEffect(() => {
    if (!authModalOpen) {
      setChallenge("");
      setOtp("");
      setError("");
    }
  }, [authModalOpen]);

  const send = async () => {
    setError("");
    setLoading(true);
    try {
      const res = await requestOtp(phone, emailOtp ? email : undefined);
      setChallenge(res.challenge_id);
      setSentTo(res.destination);
      setOtp("");
      setRetryAt(Date.now() + res.resend_after * 1000);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Unable to send OTP");
    } finally {
      setLoading(false);
    }
  };

  const handleSubmit = async (event: React.FormEvent) => {
    event.preventDefault();
    if (!challenge) return send();
    setLoading(true);
    setError("");
    try {
      await verifyOtp(challenge, otp, fullName);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Verification failed");
    } finally {
      setLoading(false);
    }
  };

  if (!authModalOpen) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4 backdrop-blur-xs">
      <div className="pb-card relative max-h-[calc(100dvh-2rem)] w-full max-w-md overflow-y-auto p-6 sm:p-8" role="dialog" aria-modal="true" aria-label="Sign in">
        <ActionButton onClick={() => setAuthModalOpen(false)} className="absolute right-4 top-4 rounded-lg p-1.5 hover:bg-neutral-100" aria-label="Close" disabled={loading}>
          <X className="h-5 w-5" />
        </ActionButton>
        <h2 className="mt-2 text-2xl font-bold">{emailOtp ? "Sign in with email OTP" : "Sign in with mobile OTP"}</h2>
        <p className="mt-2 text-sm text-neutral-500">{emailOtp ? "New here? Verify your email to create an account. No password needed." : "New here? Verify your number to create an account. No password needed."}</p>

        {/* One-click Demo Accounts */}
        {testInfo?.enabled && (
          <div className="my-4 rounded-xl border p-3 text-xs">
            <p className="font-semibold">{`Development only · OTP: ${testInfo.otp}`}</p>
            {testInfo.accounts.map(account => (
              <ActionButton key={account.phone} type="button" disabled={loading} onClick={() => { setPhone(account.phone.slice(3)); setEmail(account.email); setChallenge(""); setOtp(""); setError(""); }} className="mr-2 mt-2 rounded border px-2 py-1">{emailOtp ? account.email : account.phone}</ActionButton>
            ))}
          </div>
        )}

        {error && <div role="alert" className="mt-4 rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700">{error}</div>}
        {challenge && <div role="status" className="mt-4 rounded-lg bg-green-50 px-3 py-2 text-sm text-green-700">{`OTP sent to ${sentTo}`}</div>}
        <ActionForm onSubmit={handleSubmit} className="mt-5 space-y-4">
          {emailOtp && <label className="block text-xs font-semibold">Email address
            <input type="email" autoComplete="email" required maxLength={254} value={email} disabled={!!challenge || loading} onChange={event => setEmail(event.target.value)} placeholder="you@example.com" className="mt-1 w-full rounded-lg border px-3 py-2.5 text-base" />
          </label>}
          <label className="block text-xs font-semibold">Mobile number (+91)
            <input type="tel" autoComplete="tel-national" required value={phone} disabled={!!challenge || loading} onChange={event => setPhone(event.target.value)} placeholder="10-digit mobile number" className="mt-1 w-full rounded-lg border px-3 py-2.5 text-base" />
          </label>
          {!challenge && <label className="block text-xs font-semibold">Name
            <input autoComplete="name" value={fullName} maxLength={150} onChange={event => setFullName(event.target.value)} className="mt-1 w-full rounded-lg border px-3 py-2.5 text-base" />
          </label>}
          {challenge && <label className="block text-xs font-semibold">{emailOtp ? "6-digit OTP from your email (valid for 5 minutes)" : "6-digit OTP (valid for 5 minutes)"}
            <input autoComplete="one-time-code" inputMode="numeric" pattern="[0-9]{6}" maxLength={6} required value={otp} onChange={event => setOtp(event.target.value)} className="mt-1 w-full rounded-lg border px-3 py-2.5 text-base" />
          </label>}
          <ActionButton type="submit" disabled={loading || (!challenge && remaining > 0)} className="pb-btn-primary w-full rounded-lg py-2.5 text-sm font-semibold">
            {loading ? "Please wait..." : challenge ? "Verify & continue" : remaining > 0 ? `Try again in ${remaining}s` : "Send OTP"}
          </ActionButton>
          {challenge && <div className="flex justify-between text-xs">
            <ActionButton type="button" disabled={loading || remaining > 0} onClick={send}>{remaining > 0 ? `Resend in ${remaining}s` : "Resend OTP"}</ActionButton>
            <ActionButton type="button" disabled={loading} onClick={() => { setChallenge(""); setOtp(""); setError(""); }}>{emailOtp ? "Change details" : "Change number"}</ActionButton>
          </div>}
        </ActionForm>
      </div>
    </div>
  );
}
