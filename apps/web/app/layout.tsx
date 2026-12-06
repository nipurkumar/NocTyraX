import type { Metadata } from "next";
import type { ReactNode } from "react";
import "../../../packages/ui/tokens.css";
import "../../../packages/ui/components.css";
import "./foundation.css";

export const metadata: Metadata = {
  title: "NocTyraX | Service status",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en">
      <body>
        <a className="skip" href="#main">Skip to content</a>
        <header className="foundation-header">
          <div className="wrap brand"><span className="mark" aria-hidden="true" />NocTyraX</div>
        </header>
        <main id="main" className="wrap foundation-main" tabIndex={-1}>{children}</main>
      </body>
    </html>
  );
}
