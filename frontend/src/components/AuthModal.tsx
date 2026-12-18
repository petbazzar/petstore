"use client";

import React, { useEffect, useState } from "react";
import { X } from "lucide-react";
import { useApp } from "@/context/AppContext";
import { apiFetch } from "@/lib/api";

export function AuthModal() {
  const { authModalOpen, setAuthModalOpen, requestOtp, verifyOtp } = useApp();
  const [phone, setPhone] = useState("");
  const [otp, setOtp] = useState("");
  const [teamAccessCode, setTeamAccessCode] = useState("");
  const [fullName, setFullName] = useState("");
  const [challenge, setChallenge] = useState("");
  const [retryAt, setRetryAt] = useState(0);
  const [remaining, setRemaining] = useState(0);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const [testInfo, setTestInfo] = useState<{ enabled: boolean; otp?: string; accounts: string[]; requires_team_code?: boolean } | null>(null);

  useEffect(() => {
    apiFetch<{ enabled: boolean; otp?: string; accounts: string[]; requires_team_code?: boolean }>("/api/auth/otp/test-accounts").then(setTestInfo).catch(() => {});
  }, []);

  useEffect(() => {
    const update = () => setRemaining(Math.max(0, Math.ceil((retryAt - Date.now()) / 1000)));
    update();
    const timer = setInterval(update, 1000);
    return () => clearInterval(timer);
  }, [retryAt]);

  useEffect(() => {
    if (!authModalOpen) {
      setTeamAccessCode("");
      setChallenge("");
      setOtp("");
      setError("");
    }
  }, [authModalOpen]);

  const needsTeamCode = !!testInfo?.requires_team_code && testInfo.accounts.some(number => number === `+91${phone.replace(/[\s()+-]/g, "").replace(/^91(?=[0-9]{10}$)/, "")}`);

  const send = async () => {
    setError("");
    setLoading(true);
    try {
      const res = await requestOtp(phone, needsTeamCode ? teamAccessCode : "");
      setChallenge(res.challenge_id);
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
      await verifyOtp(challenge, otp, fullName, needsTeamCode ? teamAccessCode : "");
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Verification failed");
    } finally {
      setLoading(false);
    }
  };

  if (!authModalOpen) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4 backdrop-blur-xs">
      <div className="pb-card relative w-full max-w-md p-6 sm:p-8" role="dialog" aria-modal="true" aria-label="Mobile sign in">
        <button onClick={() => setAuthModalOpen(false)} className="absolute right-4 top-4 rounded-lg p-1.5 hover:bg-neutral-100" aria-label="Close" disabled={loading}>
          <X className="h-5 w-5" />
        </button>
        <h2 className="mt-2 text-2xl font-bold">Sign in with mobile OTP</h2>
        <p className="mt-2 text-sm text-neutral-500">New here? Verify your number to create an account. No password needed.</p>

        {/* One-click Demo Accounts */}
        {testInfo?.enabled && (
          <div className="my-4 rounded-xl border p-3 text-xs">
            <p className="font-semibold">{testInfo.requires_team_code ? "Team demo · Team access code required · Read-only" : `Development only · OTP: ${testInfo.otp}`}</p>
            {testInfo.accounts.map(number => (
              <button key={number} type="button" disabled={loading} onClick={() => { setPhone(number.slice(3)); setChallenge(""); setOtp(""); setError(""); }} className="mr-2 mt-2 rounded border px-2 py-1">{number}</button>
            ))}
          </div>
        )}

        {error && <div role="alert" className="mt-4 rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700">{error}</div>}
        <form onSubmit={handleSubmit} className="mt-5 space-y-4">
          <label className="block text-xs font-semibold">Mobile number (+91)
            <input type="tel" autoComplete="tel-national" required value={phone} disabled={!!challenge || loading} onChange={event => setPhone(event.target.value)} placeholder="10-digit mobile number" className="mt-1 w-full rounded-lg border px-3 py-2.5 text-sm" />
          </label>
          {!challenge && <label className="block text-xs font-semibold">Your name (optional for existing users)
            <input autoComplete="name" value={fullName} maxLength={150} onChange={event => setFullName(event.target.value)} className="mt-1 w-full rounded-lg border px-3 py-2.5 text-sm" />
          </label>}
          {needsTeamCode && <label className="block text-xs font-semibold">Team access code
            <input type="password" autoComplete="off" required maxLength={256} value={teamAccessCode} onChange={event => setTeamAccessCode(event.target.value)} className="mt-1 w-full rounded-lg border px-3 py-2.5 text-sm" />
          </label>}
          {challenge && <label className="block text-xs font-semibold">6-digit OTP (valid for 5 minutes)
            <input autoComplete="one-time-code" inputMode="numeric" pattern="[0-9]{6}" maxLength={6} required value={otp} onChange={event => setOtp(event.target.value)} className="mt-1 w-full rounded-lg border px-3 py-2.5 text-sm" />
          </label>}
          <button type="submit" disabled={loading || (!challenge && remaining > 0)} className="pb-btn-primary w-full rounded-lg py-2.5 text-sm font-semibold">
            {loading ? "Please wait..." : challenge ? "Verify & continue" : remaining > 0 ? `Try again in ${remaining}s` : "Send OTP"}
          </button>
          {challenge && <div className="flex justify-between text-xs">
            <button type="button" disabled={loading || remaining > 0} onClick={send}>{remaining > 0 ? `Resend in ${remaining}s` : "Resend OTP"}</button>
            <button type="button" disabled={loading} onClick={() => { setChallenge(""); setOtp(""); setError(""); }}>Change number</button>
          </div>}
        </form>
      </div>
    </div>
  );
}
