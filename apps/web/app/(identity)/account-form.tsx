"use client";

import { useEffect, useRef, useState, type FormEvent } from "react";

import { flows, type Flow } from "./flows";
import { SecurityPanel } from "./security-panel";
import { PasskeyPanel, PasskeySignIn } from "./passkey-panel";

async function post(action: string, body: Record<string, string>, csrf?: string) {
  const response = await fetch("/api/account/" + action, {
    method: "POST",
    headers: {
      "Content-Type": "application/json", "X-NocTyraX-Request": "1",
      ...(csrf ? { "X-CSRF-Token": csrf } : {})
    },
    body: JSON.stringify(body),
    cache: "no-store",
  });
  const result = await response.json();
  if (!response.ok) throw new Error(result.title ?? "The request could not be completed.");
  return result;
}

function Password({ name, label, existing }: { name: string; label: string; existing: boolean }) {
  const [visible, setVisible] = useState(false);
  const field = useRef<HTMLInputElement>(null);
  useEffect(() => {
    const form = field.current?.form;
    const hide = () => setVisible(false);
    form?.addEventListener("submit", hide);
    return () => form?.removeEventListener("submit", hide);
  }, []);
  return (
    <div className="identity-field">
      <label htmlFor={name}>{label}</label>
      <div className="identity-password">
        <input ref={field} id={name} name={name} required minLength={existing ? undefined : 15}
          maxLength={128} type={visible ? "text" : "password"}
          autoComplete={existing ? "current-password" : "new-password"} />
        <button type="button" onClick={() => setVisible(!visible)} aria-pressed={visible}
          aria-controls={name}>{visible ? "Hide" : "Show"}</button>
      </div>
    </div>
  );
}

export function AccountForm({ flow }: { flow: Flow }) {
  const content = flows[flow];
  const [light, setLight] = useState(false);
  const [busy, setBusy] = useState(false);
  const pending = useRef(false);
  const formRef = useRef<HTMLFormElement>(null);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [account, setAccount] = useState("");
  const [passwordOpen, setPasswordOpen] = useState(false);
  const [factorRequired, setFactorRequired] = useState(false);
  const [linkToken, setLinkToken] = useState("");
  const feedback = useRef<HTMLParagraphElement>(null);
  const link = ["reset-password", "verify-email", "accept-invitation"].includes(flow);
  const email = ["sign-in", "register", "resend-verification", "forgot-password"].includes(flow);

  useEffect(() => {
    const params = new URLSearchParams(location.hash.slice(1));
    const value = params.get("token");
    if (value) {
      setLinkToken(value);
      history.replaceState(null, "", location.pathname);
    }
    try {
      const saved = localStorage.getItem("noctyrax-theme");
      if (saved === "light" || saved === "dark") document.documentElement.dataset.theme = saved;
    } catch { }
    setLight(document.documentElement.dataset.theme === "light");
    if (flow === "account") {
      fetch("/api/account/me", { cache: "no-store" }).then(async (response) => {
        if (!response.ok) throw new Error("Sign in to manage account security.");
        setAccount((await response.json()).email);
      }).catch(() => setError("Sign in to manage account security."));
    }
  }, [flow]);

  useEffect(() => { if (error || message) feedback.current?.focus(); }, [error, message]);

  async function act(action: string, values: Record<string, string>) {
    if (pending.current) return;
    pending.current = true;
    setBusy(true);
    setError("");
    setMessage("");
    try {
      const secured = ["logout", "change-password", "accept-invitation"].includes(action);
      const csrf = secured ? (await post("csrf", {})).csrf_token : undefined;
      const result = await post(action, values, csrf);
      if (action === "login") {
        if (result.mfa_required === true) {
          setFactorRequired(true);
          setMessage("Enter a fresh authenticator code or an unused recovery code.");
        } else {
          formRef.current?.reset();
          location.replace("/workspace");
        }
      } else if (action === "logout" || action === "change-password") {
        formRef.current?.reset();
        location.replace("/sign-in");
      } else if (email) {
        formRef.current?.reset();
        setMessage("If the address is eligible, you’ll receive an email with next steps.");
      } else {
        formRef.current?.reset();
        setLinkToken("");
        setMessage(action === "accept-invitation"
          ? "Invitation accepted. Organization access is managed separately."
          : "Done. You can now sign in.");
      }
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : "Try again shortly.");
    } finally {
      pending.current = false;
      setBusy(false);
    }
  }

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const values = Object.fromEntries(new FormData(event.currentTarget)) as Record<string, string>;
    void act(content.action, values);
  }

  return <>
    <div className="identity-top">
      <a href="/" className="identity-wordmark">NocTyraX</a>
      <button className="button" type="button" aria-pressed={light}
        onClick={() => {
          const theme = light ? "dark" : "light";
          document.documentElement.dataset.theme = theme;
          try { localStorage.setItem("noctyrax-theme", theme); } catch { }
          setLight(!light);
        }}>{light ? "Dark theme" : "Light theme"}</button>
    </div>
    <h1>{content.title}</h1>
    {account && <p className="identity-muted">{account}</p>}
    {error && <p className="identity-feedback" ref={feedback} tabIndex={-1} role="alert">{error}</p>}
    {message && <p className="identity-feedback" ref={feedback} tabIndex={-1} role="status">{message}</p>}
    {flow === "account" && account && (
      <section className="identity-password-card" aria-labelledby="password-heading">
        <div className="identity-setting-heading">
          <div><h2 id="password-heading">Password</h2><p className="identity-muted">Change your password only when needed. You will need to sign in again.</p></div>
          <button className="button" type="button" aria-expanded={passwordOpen} aria-controls="account-password-form" disabled={busy}
            onClick={() => { setPasswordOpen(v => !v); setError(""); setMessage(""); }}>
            {passwordOpen ? "Cancel" : "Change password"}
          </button>
        </div>
        {passwordOpen && <form id="account-password-form" ref={formRef} onSubmit={submit} aria-busy={busy}>
          <Password name="current_password" label="Current password" existing />
          <Password name="password" label="New password" existing={false} />
          <button className="button primary identity-submit" disabled={busy} type="submit">{busy ? "Working…" : "Update password"}</button>
        </form>}
      </section>
    )}
    {flow !== "account" && (!message || (flow === "sign-in" && factorRequired)) && (
      <form ref={formRef} onSubmit={submit} aria-busy={busy} autoComplete={flow === "forgot-password" || flow === "resend-verification" ? "off" : undefined}>
        {email && <div className="identity-field">
          <label htmlFor={`identity-${flow}-email`}>Email address</label>
          <input id={`identity-${flow}-email`} name="email" type="email" maxLength={254}
            autoComplete={flow === "sign-in" ? "username" : flow === "register" ? "email" : "off"} required />
        </div>}
        {link && (linkToken ? <input type="hidden" name="token" value={linkToken} /> : (
          <div className="identity-field">
            <label htmlFor="identity-token">Link token</label>
            <input id="identity-token" name="token" required minLength={43} maxLength={43}
              pattern="[A-Za-z0-9_\u002d]+" autoComplete="off" />
          </div>
        ))}
        {["sign-in", "register", "verify-email", "reset-password"].includes(flow) &&
          <Password name="password"
            label={flow === "verify-email" ? "Registration password" : "Password"}
            existing={flow === "sign-in" || flow === "verify-email"} />}
        {flow === "sign-in" && factorRequired && <div className="identity-field">
          <label htmlFor="second-factor">Authenticator or recovery code</label>
          <input id="second-factor" name="second_factor" required minLength={6} maxLength={32}
            autoComplete="one-time-code" spellCheck={false} />
        </div>}
        <button className="button identity-submit" disabled={busy} type="submit">
          {busy ? "Working…" : content.submit}
        </button>
      </form>
    )}
    {message && flow === "forgot-password" && <p className="identity-muted">Check your inbox for the reset link. You can return to sign in below.</p>}
    {flow === "sign-in" && <PasskeySignIn />}

    {flow === "account" && account && (
      <>
        <SecurityPanel email={account} />
        <PasskeyPanel />
      </>
    )}
    <nav className="identity-links" aria-label="Account actions">
      {flow !== "sign-in" && !account && (
        <a href="/sign-in">Sign in</a>
      )}
      {flow === "sign-in" && <>
        <a href="/register">Create account</a>
        <a href="/forgot-password">Forgot password?</a>
        <a href="/resend-verification">Resend verification</a>
      </>}
      {flow === "account" && account && (
        <>
          <a className="button primary" href="/workspace">
            Open workspace
          </a>

          <button
            className="button"
            type="button"
            disabled={busy}
            onClick={() => void act("logout", {})}
          >
            Sign out
          </button>
        </>
      )}
    </nav>
  </>;
}
