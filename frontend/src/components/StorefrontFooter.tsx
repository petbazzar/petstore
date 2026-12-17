import Link from "next/link";

export function StorefrontFooter() {
  return (
    <footer className="mt-16 border-t bg-white" style={{ borderColor: "var(--pb-border)" }}>
      <div className="mx-auto grid max-w-7xl grid-cols-1 gap-8 px-4 py-12 sm:grid-cols-2 sm:px-6 lg:grid-cols-4">
        <div>
          <div className="flex items-center gap-2.5">
            <div
              className="flex h-9 w-9 items-center justify-center rounded-xl text-sm font-extrabold text-white"
              style={{ backgroundColor: "var(--pb-primary)" }}
            >
              PB
            </div>
            <span className="text-lg font-extrabold" style={{ color: "var(--pb-primary)" }}>
              PawBazaar
            </span>
          </div>
          <p className="mt-3 text-sm leading-relaxed" style={{ color: "var(--pb-on-surface-muted)" }}>
            Madurai&apos;s trusted multi-vendor pet care marketplace. Compare genuine sealed pet food, accessories, and doorstep COD delivery from verified neighborhood shops.
          </p>
        </div>

        <div>
          <h3 className="text-sm font-bold">Shop by Pet</h3>
          <ul className="mt-3 space-y-2 text-sm" style={{ color: "var(--pb-on-surface-muted)" }}>
            <li><Link href="/products?pet=dogs" className="hover:underline">Dogs</Link></li>
            <li><Link href="/products?pet=cats" className="hover:underline">Cats</Link></li>
            <li><Link href="/products?pet=birds" className="hover:underline">Birds</Link></li>
            <li><Link href="/products?pet=fish" className="hover:underline">Fish &amp; Aquatics</Link></li>
          </ul>
        </div>

        <div>
          <h3 className="text-sm font-bold">Pet Care Platform</h3>
          <ul className="mt-3 space-y-2 text-sm" style={{ color: "var(--pb-on-surface-muted)" }}>
            <li><Link href="/services" className="hover:underline">Grooming &amp; Vet Services</Link></li>
            <li><Link href="/my-pets" className="hover:underline">My Pets &amp; Reminders</Link></li>
            <li><Link href="/orders" className="hover:underline">Track COD Orders</Link></li>
          </ul>
        </div>

        <div>
          <h3 className="text-sm font-bold">Partner Portals</h3>
          <ul className="mt-3 space-y-2 text-sm" style={{ color: "var(--pb-on-surface-muted)" }}>
            <li>
              <a
                href={process.env.NEXT_PUBLIC_SHOP_PORTAL_URL || "http://localhost:3001"}
                target="_blank"
                rel="noreferrer"
                className="hover:underline"
              >
                Shop Owner Portal (Separate App)
              </a>
            </li>
            <li>
              <a
                href={process.env.NEXT_PUBLIC_ADMIN_PORTAL_URL || "http://localhost:3002"}
                target="_blank"
                rel="noreferrer"
                className="hover:underline"
              >
                Platform Admin Portal (Separate App)
              </a>
            </li>
            <li className="pt-2 text-xs">Support: +91 452 248 9000 &middot; Madurai, TN</li>
          </ul>
        </div>
      </div>
      <div
        className="border-t py-4 text-center text-xs"
        style={{ borderColor: "var(--pb-border)", color: "var(--pb-on-surface-muted)" }}
      >
        &copy; {new Date().getFullYear()} PawBazaar Pet Care Marketplace. Built for Madurai pet families.
      </div>
    </footer>
  );
}
