import type { Metadata } from "next";
import type { ReactNode } from "react";
import { SiteHeader } from "../components/site-header";
import "../../../packages/ui/tokens.css";
import "../../../packages/ui/components.css";
import "./foundation.css";
import "./product.css";

export const metadata: Metadata = {
  title: { default: "NocTyraX — Detect the unseen", template: "%s | NocTyraX" },
  description: "An investigation-first security operations platform in development. Explore the isolated synthetic workspace.",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en">
      <body>
        <a className="skip" href="#main">Skip to content</a>
        <SiteHeader />
        <main id="main" className="foundation-main" tabIndex={-1}>{children}</main>
      </body>
    </html>
  );
}
