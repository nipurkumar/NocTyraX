import type { ReactNode } from "react";
import "./identity.css";

export default function IdentityLayout({ children }: { children: ReactNode }) {
  return (
    <div className="identity-shell">
      <div className="identity-signal" aria-hidden="true">
        <div className="signal-ridge" />
      </div>
      <section className="identity-panel">{children}</section>
    </div>
  );
}
