"use client";

import { ActionButton, ActionForm } from "@/components/ActionControls";

import React, { useEffect, useState } from "react";
import { useApp } from "@/context/AppContext";
import { apiFetch, ApiError } from "@/lib/api";

export function MobileLogin() {
  const { requestOtp, verifyOtp } = useApp();
  const [phone, setPhone] = useState("");
  const [needPhone, setNeedPhone] = useState(false);
  const [email, setEmail] = useState("");
  const [otp, setOtp] = useState("");
  const [challenge, setChallenge] = useState("");
  const [sentTo, setSentTo] = useState("");
  const [retryAt, setRetryAt] = useState(0);
  const [remaining, setRemaining] = useState(0);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [channel, setChannel] = useState<"email" | "sms">("email");
  const [testInfo, setTestInfo] = useState<{ enabled: boolean; otp?: string; universal_otp?: string | null; accounts: { phone: string; email: string }[] } | null>(null);
  const emailOtp = channel === "email";

  useEffect(() => {
    apiFetch<{ channel: "email" | "sms" }>("/api/auth/otp/config").then(res => setChannel(res.channel)).catch(() => {});
    apiFetch<{ enabled: boolean; otp?: string; universal_otp?: string | null; accounts: { phone: string; email: string }[] }>("/api/auth/otp/test-accounts").then(setTestInfo).catch(() => {});
  }, []);

  useEffect(() => {
    const update = () => setRemaining(Math.max(0, Math.ceil((retryAt - Date.now()) / 1000)));
    update();
    const timer = setInterval(update, 1000);
    return () => clearInterval(timer);
  }, [retryAt]);

  const send = async () => {
    setBusy(true);
    setError("");
    try {
      const res = await requestOtp(phone || undefined, emailOtp ? email : undefined);
      setChallenge(res.challenge_id);
      setSentTo(res.destination);
      setOtp("");
      setRetryAt(Date.now() + res.resend_after * 1000);
    } catch (err: unknown) {
      if (err instanceof ApiError && err.code === "mobile_required") setNeedPhone(true);
      setError(err instanceof Error ? err.message : "Could not send OTP");
    } finally {
      setBusy(false);
    }
  };

  const submit = async (event: React.FormEvent) => {
    event.preventDefault();
    if (!challenge) return send();
    setBusy(true);
    setError("");
    try {
      await verifyOtp(challenge, otp);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Could not verify OTP");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="mt-5">
      <p className="mb-4 text-xs text-neutral-500">{emailOtp ? "Sign in or register with your email. We'll email you a one-time code — new accounts also add a mobile number. New shops complete their details after verification." : "Sign in or register with your Indian mobile number. New shops complete their details after verification."}</p>
      {error && <div role="alert" className="mb-3 rounded-lg bg-red-50 p-3 text-xs text-red-700">{error}</div>}
      {challenge && <div role="status" className="mb-3 rounded-lg bg-green-50 p-3 text-xs text-green-700">{`OTP sent to ${sentTo}`}</div>}
      <ActionForm onSubmit={submit} className="space-y-3">
        {emailOtp && <label className="block text-xs font-semibold">Email address
          <input type="email" autoComplete="email" required maxLength={254} value={email} disabled={!!challenge || busy} onChange={event => setEmail(event.target.value)} placeholder="you@example.com" className="mt-1 w-full rounded-xl border px-3 py-2.5 text-sm" />
        </label>}
        {(!emailOtp || needPhone) && <label className="block text-xs font-semibold">Mobile number (+91)
          <input type="tel" autoComplete="tel-national" required value={phone} disabled={!!challenge || busy} onChange={event => setPhone(event.target.value)} placeholder="10-digit mobile number" className="mt-1 w-full rounded-xl border px-3 py-2.5 text-sm" />
        </label>}
        {challenge && <label className="block text-xs font-semibold">{emailOtp ? "6-digit OTP from your email (valid for 5 minutes)" : "6-digit OTP (valid for 5 minutes)"}
          <input autoComplete="one-time-code" inputMode="numeric" pattern="[0-9]{6}" maxLength={6} required value={otp} onChange={event => setOtp(event.target.value)} className="mt-1 w-full rounded-xl border px-3 py-2.5 text-sm" />
        </label>}
        <ActionButton disabled={busy || (!challenge && remaining > 0)} type="submit" className="pb-btn-primary w-full rounded-xl py-3 text-sm font-bold">
          {busy ? "Please wait..." : challenge ? "Verify & continue" : remaining > 0 ? `Try again in ${remaining}s` : "Send OTP"}
        </ActionButton>
        {challenge && <div className="flex justify-between text-xs">
          <ActionButton type="button" disabled={busy || remaining > 0} onClick={send}>{remaining > 0 ? `Resend in ${remaining}s` : "Resend OTP"}</ActionButton>
          <ActionButton type="button" disabled={busy} onClick={() => { setChallenge(""); setOtp(""); setError(""); }}>{emailOtp ? "Change details" : "Change number"}</ActionButton>
        </div>}
      </ActionForm>
      {testInfo?.enabled && <div className="mt-4 rounded-xl border p-3 text-xs">
        <p className="font-semibold">{`Development only · OTP: ${testInfo.otp}`}</p>
        {testInfo.universal_otp && <p className="mt-1">{`Any email + OTP ${testInfo.universal_otp} signs in — no email is sent`}</p>}
        {testInfo.accounts.map(account => <ActionButton type="button" key={account.phone} disabled={busy} onClick={() => { setPhone(account.phone.slice(3)); setEmail(account.email); setChallenge(""); setOtp(""); setError(""); }} className="mr-2 mt-2 rounded border px-2 py-1">{emailOtp ? account.email : account.phone}</ActionButton>)}
      </div>}
    </div>
  );
}
