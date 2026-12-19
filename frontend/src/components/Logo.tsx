export function UyimoMark({ size = 40, className = "" }: { size?: number; className?: string }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 48 48"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      className={className}
      role="img"
      aria-label="Uyimo logo"
    >
      <defs>
        <linearGradient id="uyimo-mark-bg" x1="0" y1="0" x2="48" y2="48" gradientUnits="userSpaceOnUse">
          <stop offset="0" stopColor="var(--pb-primary)" />
          <stop offset="1" stopColor="var(--pb-secondary)" />
        </linearGradient>
      </defs>
      <rect width="48" height="48" rx="13" fill="url(#uyimo-mark-bg)" />
      {/* Paw print: four toes + pad */}
      <g fill="#ffffff">
        <ellipse cx="14.5" cy="17" rx="3.1" ry="4.1" transform="rotate(-18 14.5 17)" />
        <ellipse cx="21.3" cy="12.5" rx="3.1" ry="4.3" transform="rotate(-6 21.3 12.5)" />
        <ellipse cx="28.2" cy="12.7" rx="3.1" ry="4.3" transform="rotate(8 28.2 12.7)" />
        <ellipse cx="34.3" cy="17.4" rx="3" ry="4" transform="rotate(20 34.3 17.4)" />
        <path d="M24.2 21.5c4.9 0 9.6 4.2 9.6 9.3 0 3.1-2.3 5.3-5.3 5.3-1.6 0-2.9-.7-4.3-.7s-2.7.7-4.3.7c-3 0-5.3-2.2-5.3-5.3 0-5.1 4.7-9.3 9.6-9.3Z" />
      </g>
    </svg>
  );
}

export function UyimoLogo({ subtitle = "Madurai Pet Care" }: { subtitle?: string }) {
  return (
    <span className="flex items-center gap-2.5">
      <UyimoMark size={40} className="shadow-sm" />
      <span className="leading-tight">
        <span className="block text-lg font-extrabold tracking-tight" style={{ color: "var(--pb-primary)" }}>
          Uyimo
        </span>
        {subtitle && (
          <span className="hidden text-[11px] font-medium sm:block" style={{ color: "var(--pb-on-surface-muted)" }}>
            {subtitle}
          </span>
        )}
      </span>
    </span>
  );
}
