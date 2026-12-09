import type { ReactNode } from "react";
import { SignalField } from "../../components/signal-field";
import "./identity.css";

export default function IdentityLayout({ children }: { children: ReactNode }) {
  return (
    <div className="identity-shell">
      <aside className="identity-signal" aria-label="NocTyraX visual identity">
        <div className="identity-scene">
          <a className="brand" href="/"><span className="mark" aria-hidden="true" />NocTyraX</a>
          <div className="identity-scene-copy">
            <span className="mono">IDENTITY / ACCESS CONTROL</span>
            <h2>Detect the unseen.<br/>Investigate the unknown.</h2>
            <p>Secure access to your security operations workspace.</p>
          </div>
          <SignalField />
          <p className="identity-scene-note">Procedural illustration · not live network telemetry</p>
        </div>
      </aside>
      <section className="identity-panel">{children}</section>
    </div>
  );
}
