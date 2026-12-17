import type { Metadata } from "next";
import { Plus_Jakarta_Sans } from "next/font/google";
import "./globals.css";
import { AppProvider } from "@/context/AppContext";
import { AuthModal } from "@/components/AuthModal";
import { ThemeDrawer } from "@/components/ThemeDrawer";

const jakarta = Plus_Jakarta_Sans({
  subsets: ["latin"],
  weight: ["400", "500", "600", "700", "800"],
  variable: "--font-jakarta",
});

export const metadata: Metadata = {
  title: "PawBazaar — Madurai Multi-Vendor Pet Care Marketplace",
  description:
    "Compare genuine pet food, treats, grooming & local vet services across verified Madurai pet shops with distance-based COD delivery.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" className={jakarta.variable}>
      <body>
        <AppProvider>
          {children}
          <AuthModal />
          <ThemeDrawer />
        </AppProvider>
      </body>
    </html>
  );
}
