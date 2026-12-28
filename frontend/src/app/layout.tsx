import type { Metadata } from "next";
import { Suspense } from "react";
import "./globals.css";
import { AppProvider } from "@/context/AppContext";
import { AuthModal } from "@/components/AuthModal";
import { LocationModal } from "@/components/LocationModal";
import { ThemeDrawer } from "@/components/ThemeDrawer";
import { AnalyticsTracker } from "@/components/AnalyticsTracker";

export const metadata: Metadata = {
  icons: { icon: "/images/uyimo-logo.webp", apple: "/images/uyimo-logo.webp" },
  title: "Uyimo — Madurai Multi-Vendor Pet Care Marketplace",
  description:
    "Compare genuine pet food, treats, grooming & local vet services across verified Madurai pet shops with distance-based COD delivery.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <head>
        <link rel="preconnect" href="https://fonts.googleapis.com" />
        <link rel="preconnect" href="https://fonts.gstatic.com" crossOrigin="anonymous" />
        <link
          href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap"
          rel="stylesheet"
        />
      </head>
      <body style={{ fontFamily: '"Plus Jakarta Sans", system-ui, sans-serif' }}>
        <AppProvider>
          {children}
          <AuthModal />
          <LocationModal />
          <ThemeDrawer />
          <Suspense fallback={null}>
            <AnalyticsTracker />
          </Suspense>
        </AppProvider>
      </body>
    </html>
  );
}
