"use client";

import { ActionButton } from "@/components/ActionControls";

import React, { useState } from "react";
import { Palette, X, RotateCcw } from "lucide-react";

export function ThemeDrawer() {
  const [open, setOpen] = useState(false);
  const [primary, setPrimary] = useState("#1B4D3E");
  const [secondary, setSecondary] = useState("#D47352");
  const [surface, setSurface] = useState("#FAF8F5");

  const applyColor = (cssVar: string, val: string) => {
    document.documentElement.style.setProperty(cssVar, val);
  };

  const resetTheme = () => {
    document.documentElement.removeAttribute("data-theme");
    ["--pb-primary", "--pb-secondary", "--pb-surface"].forEach((v) =>
      document.documentElement.style.removeProperty(v)
    );
    setPrimary("#1B4D3E");
    setSecondary("#D47352");
    setSurface("#FAF8F5");
  };

  const applyMintPreset = () => {
    document.documentElement.setAttribute("data-theme", "mint");
    ["--pb-primary", "--pb-secondary", "--pb-surface"].forEach((v) =>
      document.documentElement.style.removeProperty(v)
    );
    setPrimary("#003629");
    setSecondary("#994628");
    setSurface("#F4FBF6");
  };

  return (
    <div className="fixed bottom-5 left-5 z-40">
      {open ? (
        <div className="pb-card w-72 p-4 shadow-2xl">
          <div className="mb-3 flex items-center justify-between">
            <div className="flex items-center gap-2 text-sm font-bold">
              <Palette className="h-4 w-4" style={{ color: "var(--pb-primary)" }} />
              Theme Color Tokens
            </div>
            <ActionButton onClick={() => setOpen(false)} className="rounded p-1 hover:bg-neutral-100">
              <X className="h-4 w-4" />
            </ActionButton>
          </div>
          <p className="mb-3 text-xs" style={{ color: "var(--pb-on-surface-muted)" }}>
            Live-test colors across all 3 portals. Permanent tokens live in{" "}
            <code className="rounded bg-neutral-100 px-1">src/styles/tokens.css</code>.
          </p>
          <div className="space-y-2.5 text-xs">
            <label className="flex items-center justify-between rounded-lg border px-3 py-2" style={{ borderColor: "var(--pb-border)" }}>
              <span className="font-medium">Primary Accent</span>
              <input
                type="color"
                value={primary}
                onChange={(e) => {
                  setPrimary(e.target.value);
                  applyColor("--pb-primary", e.target.value);
                }}
                className="h-6 w-8 cursor-pointer border-0 bg-transparent"
              />
            </label>
            <label className="flex items-center justify-between rounded-lg border px-3 py-2" style={{ borderColor: "var(--pb-border)" }}>
              <span className="font-medium">Secondary Accent</span>
              <input
                type="color"
                value={secondary}
                onChange={(e) => {
                  setSecondary(e.target.value);
                  applyColor("--pb-secondary", e.target.value);
                }}
                className="h-6 w-8 cursor-pointer border-0 bg-transparent"
              />
            </label>
            <label className="flex items-center justify-between rounded-lg border px-3 py-2" style={{ borderColor: "var(--pb-border)" }}>
              <span className="font-medium">Page Canvas</span>
              <input
                type="color"
                value={surface}
                onChange={(e) => {
                  setSurface(e.target.value);
                  applyColor("--pb-surface", e.target.value);
                }}
                className="h-6 w-8 cursor-pointer border-0 bg-transparent"
              />
            </label>
          </div>
          <div className="mt-3 grid grid-cols-1 gap-2">
            {[
              { id: "navy", label: "Navy & Orange", primary: "#082B68", secondary: "#B84D00", surface: "#F5F7FC" },
              { id: "sunset", label: "Warm Orange & Navy", primary: "#AA4500", secondary: "#082B68", surface: "#FFFAF3" },
            ].map((preset) => (
              <ActionButton
                key={preset.id}
                onClick={() => {
                  document.documentElement.setAttribute("data-theme", preset.id);
                  ["--pb-primary", "--pb-secondary", "--pb-surface"].forEach((v) => document.documentElement.style.removeProperty(v));
                  setPrimary(preset.primary);
                  setSecondary(preset.secondary);
                  setSurface(preset.surface);
                }}
                className="flex items-center gap-2 rounded-lg border px-3 py-2 text-left text-xs font-semibold hover:bg-neutral-50"
                style={{ borderColor: "var(--pb-border)" }}
              >
                <span className="h-4 w-4 rounded-full" style={{ background: preset.primary }} />
                <span className="h-4 w-4 rounded-full" style={{ background: preset.secondary }} />
                {preset.label}
              </ActionButton>
            ))}
          </div>
          <div className="mt-3 flex gap-2">
            <ActionButton
              onClick={resetTheme}
              className="flex flex-1 items-center justify-center gap-1 rounded-lg border px-2 py-1.5 text-xs font-semibold hover:bg-neutral-50"
              style={{ borderColor: "var(--pb-border)" }}
            >
              <RotateCcw className="h-3.5 w-3.5" /> Warm
            </ActionButton>
            <ActionButton
              onClick={applyMintPreset}
              className="flex-1 rounded-lg border px-2 py-1.5 text-xs font-semibold hover:bg-neutral-50"
              style={{ borderColor: "var(--pb-border)" }}
            >
              Mint Preset
            </ActionButton>
          </div>
        </div>
      ) : (
        <ActionButton
          onClick={() => setOpen(true)}
          className="flex items-center gap-2 rounded-full border bg-white px-3.5 py-2 text-xs font-semibold shadow-lg transition hover:scale-105"
          style={{ borderColor: "var(--pb-border)", color: "var(--pb-on-surface)" }}
          title="Customize Brand Colors"
        >
          <Palette className="h-4 w-4" style={{ color: "var(--pb-primary)" }} />
          Colors
        </ActionButton>
      )}
    </div>
  );
}
