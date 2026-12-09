"use client";

import { useEffect, useState, type FormEvent } from "react";
import { QRCodeSVG } from "qrcode.react";

type Session = {
  id: string; created_at: string; idle_until: string; expires_at: string;
  factor_level: "password" | "mfa"; current: boolean
};
type Security = {
  mfa_enabled: boolean; mfa_available: boolean; sessions: Session[];
  events: { kind: string; created_at: string }[]
};
type Action = "mfa-start" | "mfa-confirm" | "mfa-recovery" | "mfa-disable";

async function readSecurity(): Promise<Security> {
  const response = await fetch("/api/account/security", { cache: "no-store" });
  if (!response.ok) throw new Error("Unable to load account security.");
  return response.json();
}

async function request(action: string, body: Record<string, string>, csrf?: string) {
  const response = await fetch("/api/account/" + action, {
    method: "POST", cache: "no-store",
    headers: {
      "Content-Type": "application/json", "X-NocTyraX-Request": "1",
      ...(csrf ? { "X-CSRF-Token": csrf } : {})
    },
    body: JSON.stringify(body),
  });
  const result = await response.json();
  if (!response.ok) throw new Error(result.title ?? "Request could not be completed.");
  return result;
}

async function mutate(action: string, body: Record<string, string>) {
  const { csrf_token } = await request("csrf", {});
  return request(action, body, csrf_token);
}

export function SecurityPanel({ email }: { email: string }) {
  const [data, setData] = useState<Security | null>(null);
  const [action, setAction] = useState<Action | null>(null);
  const [seed, setSeed] = useState("");
  const [codes, setCodes] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  useEffect(() => {
    let active = true;
    readSecurity().then(value => { if (active) setData(value); })
      .catch(() => { if (active) setError("Unable to load account security."); });
    return () => { active = false; };
  }, []);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!action || busy) return;
    const form = event.currentTarget;
    const body = Object.fromEntries(new FormData(form)) as Record<string, string>;
    setBusy(true);
    setError("");
    try {
      const result = await mutate(action, body);
      form.reset();
      if (action === "mfa-start") {
        setSeed(result.secret);
        setAction("mfa-confirm");
      } else if (action === "mfa-disable") {
        location.assign("/sign-in");
      } else {
        setSeed("");
        setCodes(result.recovery_codes);
        setAction(null);
      }
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : "Try again shortly.");
    } finally { setBusy(false); }
  }

  async function revoke(id: string) {
    if (busy) return;
    setBusy(true);
    setError("");
    try {
      const result = await mutate("revoke-session", { id });
      if (result.current) location.assign("/sign-in");
      else setData(await readSecurity());
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : "Try again shortly.");
    } finally { setBusy(false); }
  }

  if (codes.length) return <section className="security-section" aria-labelledby="recovery-title">
    <h2 id="recovery-title">Save your recovery codes</h2>
    <p>Each code works once. Store these offline in a safe place. They cannot be displayed again.
      All previous sessions have been revoked.</p>
    <ul className="security-codes">{codes.map(code => <li key={code}><code>{code}</code></li>)}</ul>
    <a className="button" href="/sign-in">I saved my codes — sign in</a>
  </section>;

  return <section className="security-section" aria-labelledby="security-title">
    <h2 id="security-title">Multi-factor authentication</h2>
    {error && <p role="alert" className="identity-feedback">{error}</p>}
    {!data && !error && <p role="status">Loading security settings…</p>}
    {data && <>
      <p className="identity-muted">{data.mfa_enabled ? "Authenticator enabled" : "Authenticator not enabled"}</p>
      {!data.mfa_available && <p>Enrollment is unavailable until the server has a separate MFA key and email configuration.</p>}
      <div className="identity-links">
        {!data.mfa_enabled && data.mfa_available && !action && <button className="button" type="button"
          onClick={() => setAction("mfa-start")}>Set up authenticator</button>}
        {data.mfa_enabled && !action && <>
          <button className="button" type="button" onClick={() => setAction("mfa-recovery")}>Regenerate recovery codes</button>
          <button className="button" type="button" onClick={() => setAction("mfa-disable")}>Disable authenticator</button>
        </>}
      </div>
      {action && <form key={action} onSubmit={submit} aria-busy={busy}>

        {action === "mfa-confirm" && seed && (
          <div className="security-enrollment ntx-mfa-enrollment">
            <span className="ntx-mfa-eyebrow">
              ACCOUNT PROTECTION / TOTP
            </span>

            <h3>Connect your authenticator</h3>

            <p className="identity-muted">
              Scan this QR code with Google Authenticator,
              Microsoft Authenticator or another compatible app.
            </p>

            <div className="ntx-mfa-qr">
              <QRCodeSVG
                value={
                  `otpauth://totp/NocTyraX:${encodeURIComponent(email)}` +
                  `?secret=${encodeURIComponent(seed)}` +
                  `&issuer=NocTyraX&algorithm=SHA1&digits=6&period=30`
                }
                size={208}
                level="M"
                marginSize={4}
                bgColor="#ffffff"
                fgColor="#101110"
                title="NocTyraX authenticator setup"
              />
            </div>

            <div className="ntx-mfa-status">
              <span />
              Awaiting authenticator verification
            </div>

            <details className="ntx-mfa-manual">
              <summary>Can't scan the QR code?</summary>
              <p>Enter this setup key manually:</p>
              <code className="ntx-mfa-secret">{seed}</code>
              <p className="identity-muted">
                Time-based · SHA-1 · 6 digits · 30 seconds
              </p>
            </details>

            <p className="ntx-mfa-warning">
              Keep your QR code and setup key private.
              Enrollment expires after 10 minutes.
            </p>

            <p>
              Enter your current password and the six-digit
              authenticator code below.
            </p>
          </div>
        )}

        {action === "mfa-disable" && (
          <p>
            Disabling MFA revokes all sessions and removes
            existing recovery codes and registered passkeys.
          </p>
        )}
        {action === "mfa-recovery" && <p>Regeneration invalidates all old recovery codes and sessions.</p>}
        <div className="identity-field">
          <label htmlFor="mfa-password">Current password</label>
          <input id="mfa-password" name="password" type="password" autoComplete="current-password" required maxLength={128} />
        </div>
        {action !== "mfa-start" && <div className="identity-field">
          <label htmlFor="mfa-code">{action === "mfa-confirm" ? "Authenticator code" : "Authenticator or recovery code"}</label>
          <input
            id="mfa-code"
            name="code"
            autoComplete="one-time-code"
            spellCheck={false}
            autoCapitalize="none"
            inputMode={action === "mfa-confirm" ? "numeric" : "text"}
            pattern={action === "mfa-confirm" ? "[0-9]{6}" : undefined}
            placeholder={action === "mfa-confirm" ? "000000" : "Enter security code"}
            required
            minLength={6}
            maxLength={action === "mfa-confirm" ? 6 : 32}
          />
        </div>}
        <div className="identity-links">
          <button className="button" disabled={busy} type="submit">{busy
            ? "Working…"
            : action === "mfa-start"
              ? "Generate QR code"
              : action === "mfa-confirm"
                ? "Enable authenticator"
                : action === "mfa-recovery"
                  ? "Regenerate recovery codes"
                  : "Disable authenticator"}</button>
          <button className="button" disabled={busy} type="button" onClick={() => { setAction(null); setSeed(""); }}>Cancel</button>
        </div>
      </form>}
      <h2>Active sessions</h2>
      <ul className="security-sessions">{data.sessions.map(session => <li key={session.id}>
        <div><strong>{session.current ? "This session" : "Other session"}</strong>
          <p className="identity-muted">{session.factor_level === "mfa" ? "Multi-factor" : "Password"} · {new Date(session.created_at).toLocaleString()}</p></div>
        <button className="button" type="button" disabled={busy} onClick={() => void revoke(session.id)}>{session.current ? "Sign out" : "Revoke"}</button>
      </li>)}</ul>
      <div className="identity-setting-heading security-activity-link">
        <div><h2>Security activity</h2><p className="identity-muted">Review your recent sign-ins and account security changes.</p></div>
        <a className="button" href="/account/activity">View activity</a>
      </div>
    </>}
  </section>;
}

function eventLabel(kind: string) {
  const text = kind.replaceAll("_", " ");
  return text.charAt(0).toUpperCase() + text.slice(1);
}

export function SecurityActivity() {
  const [events, setEvents] = useState<Security["events"] | null>(null);
  const [error, setError] = useState("");
  const [query, setQuery] = useState("");
  const [kind, setKind] = useState("");
  const [page, setPage] = useState(0);
  const [revision, setRevision] = useState(0);
  useEffect(() => {
    let active = true;
    try {
      const theme = localStorage.getItem("noctyrax-theme");
      if (theme === "light" || theme === "dark") document.documentElement.dataset.theme = theme;
    } catch { /* Optional preference. */ }
    setEvents(null);
    setError("");
    readSecurity().then(data => {
      if (active) setEvents([...data.events].sort((a,b) => Date.parse(b.created_at) - Date.parse(a.created_at)));
    }).catch(() => { if (active) setError("Security activity could not be loaded. Check your session or sign in again."); });
    return () => { active = false; };
  }, [revision]);
  const filtered = (events ?? []).filter(event =>
    (!kind || event.kind === kind) && (!query.trim() || eventLabel(event.kind).toLowerCase().includes(query.trim().toLowerCase()))
  );
  const kinds = [...new Set((events ?? []).map(event => event.kind))].sort();
  const size = 10;
  const pages = Math.max(1, Math.ceil(filtered.length / size));
  const currentPage = Math.min(page, pages - 1);
  return <section className="security-activity-page">
    <nav className="identity-links" aria-label="Activity navigation"><a href="/workspace">Workspace</a><span aria-hidden="true">/</span><a href="/account">Account security</a><span aria-hidden="true">/</span><span aria-current="page">Activity</span></nav>
    <div className="activity-heading"><div><span className="mono activity-kicker">IDENTITY / SECURITY HISTORY</span><h1>Security activity</h1><p className="identity-muted">The latest 20 account events returned by the server. This is not the complete organization audit log.</p></div><button className="button" disabled={!events && !error} onClick={() => { setPage(0); setRevision(v => v + 1); }}>Refresh</button></div>
    {error && <p role="alert" className="identity-feedback">{error} <a href="/sign-in">Sign in</a></p>}
    {!events && !error && <p role="status">Loading account activity…</p>}
    {events && <div className="activity-card">
      <div className="activity-filters"><label>Search activity<input className="field" type="search" value={query} onChange={e => { setQuery(e.target.value); setPage(0); }} placeholder="e.g. password changed"/></label><label>Event type<select className="field" value={kind} onChange={e => { setKind(e.target.value); setPage(0); }}><option value="">All events</option>{kinds.map(k => <option key={k} value={k}>{eventLabel(k)}</option>)}</select></label><button className="button" onClick={() => { setKind(""); setQuery(""); setPage(0); }}>Clear filters</button></div>
      <p role="status" className="identity-muted">{filtered.length} matching events · {events.length} recent records available</p>
      <div className="table-scroll"><table><thead><tr><th scope="col">Event</th><th scope="col">Local time</th></tr></thead><tbody>{filtered.slice(currentPage*size,(currentPage+1)*size).map((event,i) => <tr key={`${event.created_at}-${event.kind}-${i}`}><td><span className="activity-event-dot" aria-hidden="true"/>{eventLabel(event.kind)}</td><td><time dateTime={event.created_at}>{new Date(event.created_at).toLocaleString()}</time></td></tr>)}</tbody></table></div>
      {!filtered.length && <p className="identity-muted">No matching security events.</p>}
      <div className="activity-pagination"><button className="button" disabled={currentPage===0} onClick={() => setPage(currentPage-1)}>Previous</button><span>Page {currentPage+1} of {pages}</span><button className="button" disabled={currentPage+1>=pages} onClick={() => setPage(currentPage+1)}>Next</button></div>
    </div>}
    <a className="button" href="/account">Back to account security</a>
  </section>;
}
