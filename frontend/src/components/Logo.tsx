import Image from "next/image";

export function UyimoMark({ size = 64, className = "" }: { size?: number; className?: string }) {
  return (
    <span className={`inline-flex shrink-0 ${className}`}>
      {/* Paw print: four toes + pad */}
      <Image
        src="/images/uyimo-logo.webp"
        alt="UYIMO — Care, Shop, Love"
        width={size}
        height={size}
        className="rounded-full object-contain"
        priority
      />
    </span>
  );
}

export function UyimoLogo({ subtitle = "Madurai Pet Care" }: { subtitle?: string }) {
  return (
    <span className="flex items-center gap-2.5">
      <UyimoMark size={72} />
      {subtitle && (
        <span className="hidden text-[11px] font-medium sm:block" style={{ color: "var(--pb-on-surface-muted)" }}>
          {subtitle}
        </span>
      )}
    </span>
  );
}
