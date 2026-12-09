
"use client";

import { useEffect, useRef, useState, type FormEvent } from "react";
import {
  organizationRequest,
  accountRequest,
  RequestError,
} from "../../lib/organizations";

import "../workspace/workspace.css";

export default function AcceptOrganizationInvitation() {
  const [token, setToken] = useState("");
  const [email, setEmail] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const lock = useRef(false);

  useEffect(() => {
    const raw = new URLSearchParams(location.hash.slice(1)).get("token");

    if (raw) {
      if (/^[A-Za-z0-9_-]{43}$/.test(raw)) setToken(raw);

      history.replaceState(null, "", location.pathname);
    }

    accountRequest<{ email: string }>("me")
      .then(result => setEmail(result.email))
      .catch(() => setError("Sign in with the invited email address first."))
      .finally(() => setLoading(false));
  }, []);

  async function accept(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();

    if (lock.current || !email) return;

    lock.current = true;
    setBusy(true);
    setError("");

    try {
      await organizationRequest(
        "invitations/accept",
        "POST",
        { token }
      );

      setToken("");
      location.replace("/workspace");
    } catch (failure) {
      setError(
        failure instanceof RequestError
          ? failure.message
          : "Invitation could not be accepted."
      );
    } finally {
      lock.current = false;
      setBusy(false);
    }
  }

  return (
    <div className="ow">
      <section className="ow-panel" style={{ maxWidth: 560, margin: "40px auto" }}>
        <span className="ow-eyebrow">NOCTYRAX / ORGANIZATION ACCESS</span>
        <h1>Accept invitation</h1>

        {loading && <p role="status">Checking account…</p>}

        {error && <p role="alert" className="ow-error">{error}</p>}

        {!loading && !email && (
          <>
            <p>
              Sign in or register using the invited email address,
              then reopen the original invitation email.
            </p>
            <div className="ow-actions">
              <a className="button primary" href="/sign-in">Sign in</a>
              <a className="button" href="/register">Register</a>
            </div>
          </>
        )}

        {email && (
          <form onSubmit={accept} className="ow-panel">
            <p>Signed in as {email}</p>

            <label>
              Invitation token
              <input
                type="password"
                value={token}
                onChange={event => setToken(event.target.value)}
                minLength={43}
                maxLength={43}
                pattern="[A-Za-z0-9_-]+"
                autoComplete="off"
                required
              />
            </label>

            <p>Privileged roles require an MFA-enabled account and session.</p>

            <button className="button primary" disabled={busy}>
              {busy ? "Accepting…" : "Accept organization invitation"}
            </button>

            <a href="/account">Manage authentication factors</a>
          </form>
        )}
      </section>
    </div>
  );
}
