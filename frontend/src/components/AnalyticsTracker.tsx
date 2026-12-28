"use client";

import { useEffect } from "react";
import { usePathname, useSearchParams } from "next/navigation";
import { trackEvent } from "@/lib/analytics";

// Counts one page_view per load and per client-side navigation. Mounted once
// in the root layout; renders nothing.
export function AnalyticsTracker() {
  const pathname = usePathname();
  const searchParams = useSearchParams();

  useEffect(() => {
    const q = searchParams?.toString();
    trackEvent("page_view", q ? `${pathname}?${q}` : pathname);
  }, [pathname, searchParams]);

  return null;
}
