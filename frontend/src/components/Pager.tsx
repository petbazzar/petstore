"use client";

import { ActionButton } from "@/components/ActionControls";

export function Pager({
  page,
  pageSize,
  total,
  onPage,
}: {
  page: number;
  pageSize: number;
  total: number;
  onPage: (p: number) => void;
}) {
  const pages = Math.max(1, Math.ceil(total / pageSize));
  if (total <= pageSize) return null;
  const start = (page - 1) * pageSize + 1;
  const end = Math.min(total, page * pageSize);
  return (
    <div className="flex items-center justify-between px-1 py-3 text-xs">
      <span style={{ color: "var(--pb-on-surface-muted)" }}>
        Showing {start}&ndash;{end} of {total}
      </span>
      <div className="flex items-center gap-1.5">
        <ActionButton
          disabled={page <= 1}
          onClick={() => onPage(page - 1)}
          className="rounded-lg border bg-white px-2.5 py-1 font-bold hover:bg-neutral-50 disabled:opacity-40"
          style={{ borderColor: "var(--pb-border)" }}
        >
          Prev
        </ActionButton>
        <span className="px-1 font-semibold">
          Page {page} of {pages}
        </span>
        <ActionButton
          disabled={page >= pages}
          onClick={() => onPage(page + 1)}
          className="rounded-lg border bg-white px-2.5 py-1 font-bold hover:bg-neutral-50 disabled:opacity-40"
          style={{ borderColor: "var(--pb-border)" }}
        >
          Next
        </ActionButton>
      </div>
    </div>
  );
}
