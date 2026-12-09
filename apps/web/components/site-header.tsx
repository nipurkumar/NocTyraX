"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

export function SiteHeader() {
  const pathname = usePathname();
  const identityRoutes = new Set(["/sign-in", "/register", "/forgot-password", "/reset-password", "/verify-email", "/resend-verification", "/accept-invitation", "/account", "/account/activity"]);
  if (identityRoutes.has(pathname) || pathname === "/workspace" || pathname.startsWith("/workspace/") ||
      pathname === "/soc" || pathname.startsWith("/soc/")) return null;
  return (
    <header className="foundation-header">
          <div className="wrap product-header">
            <Link href="/" className="brand"><span className="mark" aria-hidden="true" />NocTyraX</Link>
            <nav aria-label="Main navigation" className="product-nav">
              <Link href="/features">Capabilities</Link><Link href="/architecture">Architecture</Link>
              <Link href="/docs">Docs</Link><Link href="/about">About</Link>
            </nav>
            <div className="header-actions"><Link href="/sign-in">Sign in</Link><Link href="/workspace">Workspace</Link><Link className="button primary" href="/demo">Explore demo <span aria-hidden="true">↗</span></Link></div>
          </div>
        </header>
  );
}
