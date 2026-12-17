import type { Metadata } from "next";
import { Plus_Jakarta_Sans } from "next/font/google";
import "./globals.css";
import { AppProvider } from "@/context/AppContext";
import { ThemeDrawer } from "@/components/ThemeDrawer";

const jakarta = Plus_Jakarta_Sans({
  subsets: ["latin"],
  weight: ["400", "500", "600", "700", "800"],
  variable: "--font-jakarta",
});

export const metadata: Metadata = {
  title: "PawBazaar Shop Owner Portal",
  description: "Manage store pricing, inventory, COD orders, custom requests, and distance delivery slabs.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className={jakarta.variable}>
      <body className="antialiased">
        <AppProvider>
          {children}
          <ThemeDrawer />
        </AppProvider>
      </body>
    </html>
  );
}
