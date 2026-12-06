"use client";

import { useEffect, useRef, useState, type FormEvent } from "react";

import { flows, type Flow } from "./flows";

async function post(action: string, body: Record<string, string>, csrf?: string) {
  const response = await fetch("/api/account/" + action, {
    method: "POST",
    headers: { "Content-Type": "application/json", "X-NocTyraX-Request": "1",
               ...(csrf ? { "X-CSRF-Token": csrf } : {}) },
    body: JSON.stringify(body),
  });
  const result = await response.json();
  if (!response.ok) throw new Error(result.title ?? "The request could not be completed.");
  return result;
}

function Password({ name, label, existing }: { name: string; label: string; existing: boolean }) {
  const [visible, setVisible] = useState(false);
  return (
    <div className="identity-field">
      <label htmlFor={name}>{label}</label>
      <div className="identity-password">
        <input id={name} name={name} required minLength={existing ? undefined : 15}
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
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [account, setAccount] = useState("");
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
      if (localStorage.getItem("noctyrax-theme") === "light") {
        document.documentElement.dataset.theme = "light";
      }
    } catch {}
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
    setBusy(true);
    setError("");
    setMessage("");
    try {
      const secured = ["logout", "change-password", "accept-invitation"].includes(action);
      const csrf = secured ? (await post("csrf", {})).csrf_token : undefined;
      await post(action, values, csrf);
      if (action === "login") {
        location.assign("/account");
      } else if (action === "logout" || action === "change-password") {
        location.assign("/sign-in");
      } else if (email) {
        setMessage("If the address is eligible, you’ll receive an email with next steps.");
      } else {
        setLinkToken("");
        setMessage(action === "accept-invitation"
          ? "Invitation accepted. Organization access is managed separately."
          : "Done. You can now sign in.");
      }
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : "Try again shortly.");
    } finally {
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
          try { localStorage.setItem("noctyrax-theme", theme); } catch {}
          setLight(!light);
        }}>Light theme</button>
    </div>
    <h1>{content.title}</h1>
    {account && <p className="identity-muted">{account}</p>}
    {error && <p className="identity-feedback" ref={feedback} tabIndex={-1} role="alert">{error}</p>}
    {message && <p className="identity-feedback" ref={feedback} tabIndex={-1} role="status">{message}</p>}
    {(!message || email) && (flow !== "account" || account) && (
      <form onSubmit={submit} aria-busy={busy}>
        {email && <div className="identity-field">
          <label htmlFor="identity-email">Email address</label>
          <input id="identity-email" name="email" type="email" maxLength={254}
            autoComplete="email" required />
        </div>}
        {link && (linkToken ? <input type="hidden" name="token" value={linkToken} /> : (
          <div className="identity-field">
            <label htmlFor="identity-token">Link token</label>
            <input id="identity-token" name="token" required minLength={43} maxLength={43}
              pattern="[A-Za-z0-9_\u002d]+" autoComplete="off" />
          </div>
        ))}
        {flow === "account" && <Password name="current_password" label="Current password" existing />}
        {["sign-in", "register", "verify-email", "reset-password", "account"].includes(flow) &&
          <Password name="password"
            label={flow === "account" ? "New password" : flow === "verify-email" ? "Registration password" : "Password"}
            existing={flow === "sign-in" || flow === "verify-email"} />}
        <button className="button identity-submit" disabled={busy} type="submit">
          {busy ? "Working…" : content.submit}
        </button>
      </form>
    )}
    <nav className="identity-links" aria-label="Account actions">
      {flow !== "sign-in" && <a href="/sign-in">Sign in</a>}
      {flow === "sign-in" && <>
        <a href="/register">Create account</a>
        <a href="/forgot-password">Forgot password?</a>
        <a href="/resend-verification">Resend verification</a>
      </>}
      {flow === "account" && account && <button className="button" type="button"
        disabled={busy} onClick={() => void act("logout", {})}>Sign out</button>}
    </nav>
  </>;
}
