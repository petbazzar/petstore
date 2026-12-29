"use client";

import React, { useEffect } from "react";

/*
 * Hand-drawn SVG dog animations, driven entirely by the `.dog-*` keyframes in
 * globals.css. Body uses the terracotta brand secondary, accents use primary —
 * everything re-themes automatically with the token presets in tokens.css.
 */

const DOG = "var(--pb-secondary)";
const DOG_DARK = "color-mix(in srgb, var(--pb-secondary) 68%, var(--pb-on-surface))";
const INK = "#3F2A1D";
const TONGUE = "#F4978E";
const GOLD = "#E8B04B";
const KIBBLE = "#8C5B33";
const BOX = "#D8A24A";
const TAPE = "#A5713A";
const DROOL = "#A8CCE8";
const TREAT = "#C98B5E";

type DogProps = { size?: number; className?: string };

/** Galloping dog (optionally carrying a parcel) chasing a ball. */
export function RunningDog({
  size = 96,
  speed = 0.55,
  carrying = true,
  className = "",
}: DogProps & { speed?: number; carrying?: boolean }) {
  return (
    <svg
      viewBox="0 0 140 92"
      width={size}
      height={Math.round(size * (92 / 140))}
      className={className}
      style={{ "--dog-speed": `${speed}s` } as React.CSSProperties}
      aria-hidden="true"
    >
      <line
        x1="6" y1="84" x2="134" y2="84"
        strokeWidth="3" strokeLinecap="round"
        className="d-ground"
        style={{ stroke: "var(--pb-border)" }}
      />
      <circle cx="124" cy="77" r="4.5" className="d-ball" style={{ fill: "var(--pb-primary)" }} />
      <g className="d-bob">
        <path
          d="M40 44 Q26 42 20 28"
          fill="none" strokeWidth="7" strokeLinecap="round"
          className="d-tail-run"
          style={{ stroke: DOG }}
        />
        <rect x="46" y="56" width="7" height="24" rx="3.5" className="dog-leg d-leg-b d-far" fill={DOG_DARK} />
        <rect x="80" y="56" width="7" height="24" rx="3.5" className="dog-leg d-leg-f d-far" fill={DOG_DARK} />
        <ellipse cx="48" cy="50" rx="14" ry="12" fill={DOG} />
        <ellipse cx="64" cy="48" rx="25" ry="13" fill={DOG} />
        {carrying && (
          <g className="d-pack">
            <rect x="54" y="30" width="18" height="13" rx="2.5" fill={BOX} />
            <rect x="61.5" y="30" width="4" height="13" fill={TAPE} />
          </g>
        )}
        <ellipse cx="86" cy="44" rx="11" ry="10" fill={DOG} />
        <circle cx="100" cy="28" r="12" fill={DOG} />
        <ellipse cx="93" cy="16" rx="5" ry="9" className="d-ear" fill={DOG_DARK} />
        <rect x="102" y="28" width="16" height="10" rx="5" fill={DOG} />
        <circle cx="116" cy="30" r="3.2" fill={INK} />
        <circle cx="101" cy="24" r="2" fill={INK} />
        <rect x="104" y="37.5" width="7" height="5" rx="2.5" className="d-tongue" fill={TONGUE} />
        <path
          d="M89 39 Q99 47 107 42"
          fill="none" strokeWidth="4.5" strokeLinecap="round"
          style={{ stroke: "var(--pb-primary)" }}
        />
        <circle cx="98" cy="45.5" r="2" fill={GOLD} />
        <rect x="54" y="56" width="7" height="24" rx="3.5" className="dog-leg d-leg-b" fill={DOG} />
        <rect x="88" y="56" width="7" height="24" rx="3.5" className="dog-leg d-leg-f" fill={DOG} />
      </g>
    </svg>
  );
}

/** Sitting dog begging at a bowl — drooling, tail wagging, tongue panting. */
export function HungryDog({
  size = 96,
  fed = false,
  catching = false,
  className = "",
}: DogProps & { fed?: boolean; catching?: boolean }) {
  return (
    <svg
      viewBox="0 0 140 110"
      width={size}
      height={Math.round(size * (110 / 140))}
      className={className}
      aria-hidden="true"
    >
      <ellipse cx="72" cy="105" rx="50" ry="4.5" style={{ fill: "var(--pb-surface-container)" }} />
      <path
        d="M52 88 Q36 92 28 101"
        fill="none" strokeWidth="7" strokeLinecap="round"
        className="d-tail-sit"
        style={{ stroke: DOG }}
      />
      <ellipse cx="54" cy="76" rx="19" ry="16" fill={DOG} />
      <ellipse cx="62" cy="94" rx="10" ry="4.5" fill={DOG} />
      <ellipse cx="76" cy="62" rx="15" ry="20" fill={DOG} />
      <rect x="74" y="66" width="6.5" height="32" rx="3.25" fill={DOG} />
      <rect x="82" y="66" width="6.5" height="32" rx="3.25" fill={DOG} />
      <g className={catching ? "d-gobble" : "d-head-beg"}>
        <circle cx="82" cy="34" r="13" fill={DOG} />
        <ellipse cx="72" cy="20" rx="5.5" ry="10" className="d-ear-sit" fill={DOG_DARK} />
        <rect x="88" y="35" width="14" height="9" rx="4.5" fill={DOG} />
        <circle cx="100" cy="37" r="3.1" fill={INK} />
        <circle cx="85" cy="29" r="2" fill={INK} />
        <path d="M80 24 q4 -2.5 8 -1" fill="none" stroke={INK} strokeWidth="1.6" strokeLinecap="round" />
        <rect x="90" y="44" width="5.5" height="8" rx="2.75" className="d-tongue" fill={TONGUE} />
      </g>
      <circle cx="98" cy="58" r="1.8" className="d-drool" fill={DROOL} />
      {catching && (
        <g className="d-treat">
          <rect x="104" y="34" width="16" height="6" rx="3" fill={TREAT} />
          <circle cx="104" cy="34" r="3" fill={TREAT} />
          <circle cx="104" cy="40" r="3" fill={TREAT} />
          <circle cx="120" cy="34" r="3" fill={TREAT} />
          <circle cx="120" cy="40" r="3" fill={TREAT} />
        </g>
      )}
      <path
        d="M98 92 L130 92 L124 106 L104 106 Z"
        strokeLinejoin="round"
        style={{ fill: "var(--pb-primary)" }}
      />
      {(fed || catching) && (
        <>
          <circle cx="106" cy="89" r="2.6" fill={KIBBLE} />
          <circle cx="114" cy="87.5" r="2.6" fill={KIBBLE} />
          <circle cx="122" cy="89" r="2.6" fill={KIBBLE} />
        </>
      )}
    </svg>
  );
}

/** Dog that "walks" the parcel through the order-status steps. */
export function TrackerDog({ index, total }: { index: number; total: number }) {
  const pct = total > 1 ? Math.max(0, Math.min(1, index / (total - 1))) * 100 : 100;
  const delivered = index >= total - 1;
  return (
    <div className="relative h-11">
      <div
        className="absolute inset-x-3 bottom-1 h-0.5 rounded"
        style={{ backgroundColor: "var(--pb-border)" }}
      />
      <div
        className="absolute bottom-0 transition-[left] duration-700 ease-out"
        style={{ left: `calc(${pct}% - ${delivered ? 16 : 22}px)` }}
      >
        {delivered ? (
          <HungryDog size={36} fed />
        ) : (
          <RunningDog size={48} carrying speed={index >= 3 ? 0.4 : 0.8} />
        )}
      </div>
    </div>
  );
}

/** Non-blocking celebration card shown when an item is added to cart. */
export function DogCatchOverlay({ onDone }: { onDone: () => void }) {
  useEffect(() => {
    const t = setTimeout(onDone, 1550);
    return () => clearTimeout(t);
  }, [onDone]);
  return (
    <div className="pointer-events-none fixed inset-x-0 bottom-[calc(4.5rem+env(safe-area-inset-bottom))] z-[60] flex justify-center px-4">
      <div className="d-pop pb-card flex items-center gap-3 px-5 py-3 shadow-2xl">
        <HungryDog catching fed size={56} />
        <div>
          <div className="text-sm font-extrabold">Woof! Added to cart</div>
          <div className="text-[11px]" style={{ color: "var(--pb-on-surface-muted)" }}>
            One more treat for the good boy
          </div>
        </div>
      </div>
    </div>
  );
}

/** Bottom card shown while the checkout request is in flight. */
export function DogDeliverOverlay() {
  return (
    <div className="pointer-events-none fixed inset-x-0 bottom-[calc(4.5rem+env(safe-area-inset-bottom))] z-[60] flex justify-center px-4">
      <div className="animate-fade-in pb-card flex items-center gap-3 px-5 py-3 shadow-2xl">
        <RunningDog size={60} carrying speed={0.4} />
        <div>
          <div className="text-sm font-extrabold">Placing your order…</div>
          <div className="text-[11px]" style={{ color: "var(--pb-on-surface-muted)" }}>
            Good boy is running it to the shop
          </div>
        </div>
      </div>
    </div>
  );
}
