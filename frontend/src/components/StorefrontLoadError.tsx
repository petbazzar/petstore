import { ActionButton } from "@/components/ActionControls";

export function StorefrontLoadError({ title, onRetry }: { title: string; onRetry: () => void | Promise<void> }) {
  return (
    <div className="pb-card p-6 text-center sm:p-8">
      <div role="alert">
        <p className="text-lg font-extrabold">{title}</p>
        <p className="mt-1 text-sm" style={{ color: "var(--pb-on-surface-muted)" }}>
          Please try again in a moment.
        </p>
      </div>
      <ActionButton type="button" onClick={onRetry} className="pb-btn-primary mt-4 rounded-xl px-5 py-2 text-sm font-bold">
        Try Again
      </ActionButton>
    </div>
  );
}
