import type { Metadata } from "next";
import "./globals.css";
import { AppProvider } from "@/context/AppContext";
import { ThemeDrawer } from "@/components/ThemeDrawer";

export const metadata: Metadata = {
  title: "PawBazaar Shop Owner Portal",
  description: "Manage store pricing, inventory, COD orders, custom requests, and distance delivery slabs.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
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
      <body className="antialiased" style={{ fontFamily: '"Plus Jakarta Sans", system-ui, sans-serif' }}>
        <AppProvider>
          {children}
          <ThemeDrawer />
        </AppProvider>
      </body>
    </html>
  );
}
