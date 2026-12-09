
"use client";

import { useEffect, useState, type FormEvent } from "react";

type Passkey = {
  id: string;
  name: string;
  created_at: string;
  last_used_at: string | null;
};

type PasskeyData = {
  available: boolean;
  mfa_enabled: boolean;
  passkeys: Passkey[];
};

async function post(
  action: string,
  body: Record<string, unknown>,
  csrf?: string
) {
  const response = await fetch("/api/account/" + action, {
    method: "POST",
    cache: "no-store",
    headers: {
      "Content-Type": "application/json",
      "X-NocTyraX-Request": "1",
      ...(csrf ? { "X-CSRF-Token": csrf } : {}),
    },
    body: JSON.stringify(body),
  });

  const result = await response.json();

  if (!response.ok) {
    throw new Error(result.title ?? "Request could not be completed.");
  }

  return result;
}

async function secured(
  action: string,
  body: Record<string, unknown>
) {
  const { csrf_token } = await post("csrf", {});
  return post(action, body, csrf_token);
}

function supported() {
  return (
    window.isSecureContext &&
    typeof PublicKeyCredential !== "undefined" &&
    typeof PublicKeyCredential.parseCreationOptionsFromJSON === "function" &&
    typeof PublicKeyCredential.parseRequestOptionsFromJSON === "function" &&
    typeof PublicKeyCredential.prototype.toJSON === "function"
  );
}

function describeError(error: unknown) {
  if (error instanceof DOMException) {
    if (error.name === "NotAllowedError") {
      return "Passkey operation cancelled or timed out. Please try again.";
    }
    if (error.name === "InvalidStateError") {
      return "This authenticator may already have a registered passkey.";
    }
    if (error.name === "SecurityError") {
      return "Passkeys are unavailable for this website origin.";
    }
  }

  return error instanceof Error
    ? error.message
    : "Passkey operation could not be completed.";
}

export function PasskeySignIn() {
  const [available, setAvailable] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    setAvailable(
      supported() && location.hostname !== "127.0.0.1"
    );
  }, []);

  async function signIn() {
    if (busy) return;

    setBusy(true);
    setError("");

    try {
      const start = await post("passkey-login-start", {});

      const credential = await navigator.credentials.get({
        publicKey:
          PublicKeyCredential.parseRequestOptionsFromJSON(
            start.options
          ),
      });

      if (!(credential instanceof PublicKeyCredential)) {
        throw new Error("No passkey was selected.");
      }

      await post("passkey-login-finish", {
        flow: start.flow,
        credential: credential.toJSON(),
      });

      location.assign("/account");
    } catch (failure) {
      setError(describeError(failure));
    } finally {
      setBusy(false);
    }
  }

  if (!available) return null;

  return (
    <section className="ntx-passkey-signin">
      <div className="ntx-passkey-divider">
        <span>OR</span>
      </div>

      <button
        className="button ntx-passkey-button"
        type="button"
        disabled={busy}
        onClick={() => void signIn()}
      >
        <PasskeyIcon />
        {busy ? "Waiting for authenticator…" : "Sign in with a passkey"}
      </button>

      <p className="identity-muted">
        Use Windows Hello, your device PIN or a security key.
      </p>

      {error && (
        <p className="identity-feedback" role="alert">{error}</p>
      )}
    </section>
  );
}

function PasskeyIcon() {
  return (
    <svg
      width="23"
      height="23"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.5"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      <circle cx="8" cy="9" r="5" />
      <path d="m12 12 9 9M17 17l3-3M19 19l3-3" />
      <circle cx="8" cy="9" r="1" />
    </svg>
  );
}

export function PasskeyPanel() {
  const [data, setData] = useState<PasskeyData | null>(null);
  const [available, setAvailable] = useState(false);
  const [action, setAction] = useState<"register" | "remove" | null>(null);
  const [target, setTarget] = useState<Passkey | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;

    setAvailable(supported());

    fetch("/api/account/passkeys", { cache: "no-store" })
      .then(async response => {
        if (!response.ok) {
          throw new Error("Unable to load passkeys.");
        }

        const result = await response.json();

        if (active) setData(result);
      })
      .catch(() => {
        if (active) setError("Unable to load passkeys.");
      });

    return () => { active = false; };
  }, []);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();

    if (busy || !action) return;

    const form = event.currentTarget;
    const values = Object.fromEntries(new FormData(form));

    setBusy(true);
    setError("");

    try {
      if (action === "register") {
        const start = await secured(
          "passkey-register-start",
          values
        );

        form.reset();

        const credential = await navigator.credentials.create({
          publicKey:
            PublicKeyCredential.parseCreationOptionsFromJSON(
              start.options
            ),
        });

        if (!(credential instanceof PublicKeyCredential)) {
          throw new Error("Passkey registration was cancelled.");
        }

        await secured("passkey-register-finish", {
          flow: start.flow,
          credential: credential.toJSON(),
        });
      } else if (target) {
        await secured("passkey-remove", {
          ...values,
          id: target.id,
        });
      }

      form.reset();
      location.assign("/sign-in");
    } catch (failure) {
      setError(describeError(failure));
    } finally {
      setBusy(false);
    }
  }

  return (
    <section
      className="security-section ntx-passkey-panel"
      aria-labelledby="passkey-title"
    >
      <div className="ntx-passkey-heading">
        <PasskeyIcon />

        <div>
          <h2 id="passkey-title">Passkeys</h2>
          <p className="identity-muted">
            Phishing-resistant authentication
          </p>
        </div>
      </div>

      <p className="identity-muted">
        Sign in securely with a device PIN, biometrics or
        a compatible hardware security key.
      </p>

      {error && (
        <p role="alert" className="identity-feedback">{error}</p>
      )}

      {!data && !error && (
        <p role="status">Loading passkeys…</p>
      )}

      {data && (
        <>
          <div className="ntx-passkey-count">
            <span>REGISTERED CREDENTIALS</span>
            <strong>{data.passkeys.length} / 10</strong>
          </div>

          {!data.mfa_enabled && (
            <p>Enable your authenticator before registering a passkey.</p>
          )}

          {(!available || !data.available) && (
            <p>
              Registration requires a supported browser and
              localhost or a configured HTTPS domain.
            </p>
          )}

          {data.passkeys.length === 0 && (
            <div className="ntx-passkey-empty">
              <PasskeyIcon />
              <strong>No registered passkeys</strong>
              <p className="identity-muted">
                Add your first credential to enable passwordless sign-in.
              </p>
            </div>
          )}

          <ul className="security-sessions">
            {data.passkeys.map(key => (
              <li key={key.id}>
                <div>
                  <strong>{key.name}</strong>

                  <p className="identity-muted">
                    Added {new Date(key.created_at).toLocaleDateString()}
                  </p>

                  <p className="identity-muted">
                    {key.last_used_at
                      ? `Last used ${new Date(key.last_used_at).toLocaleString()}`
                      : "Not used yet"}
                  </p>
                </div>

                <button
                  className="button"
                  type="button"
                  disabled={busy || action !== null}
                  onClick={() => {
                    setTarget(key);
                    setAction("remove");
                    setError("");
                  }}
                >
                  Remove
                </button>
              </li>
            ))}
          </ul>

          {available &&
            data.available &&
            data.mfa_enabled &&
            data.passkeys.length < 10 &&
            !action && (
              <button
                className="button ntx-passkey-button"
                type="button"
                onClick={() => {
                  setAction("register");
                  setError("");
                }}
              >
                <PasskeyIcon />
                Register a passkey
              </button>
          )}

          {action && (
            <form key={action} onSubmit={submit} aria-busy={busy}>
              <h3>
                {action === "register"
                  ? "Register a new passkey"
                  : `Remove ${target?.name}`}
              </h3>

              {action === "register" && (
                <div className="identity-field">
                  <label htmlFor="passkey-name">Device name</label>
                  <input
                    id="passkey-name"
                    name="name"
                    placeholder="My Windows laptop"
                    maxLength={80}
                    required
                  />
                </div>
              )}

              <div className="identity-field">
                <label htmlFor="passkey-password">
                  Current password
                </label>

                <input
                  id="passkey-password"
                  name="password"
                  type="password"
                  autoComplete="current-password"
                  maxLength={128}
                  required
                />
              </div>

              <div className="identity-field">
                <label htmlFor="passkey-totp">
                  Fresh authenticator code
                </label>

                <input
                  id="passkey-totp"
                  name="code"
                  inputMode="numeric"
                  autoComplete="one-time-code"
                  pattern="[0-9]{6}"
                  maxLength={6}
                  minLength={6}
                  required
                />
              </div>

              <p className="identity-muted">
                Completing this action revokes all existing sessions.
                You will need to sign in again.
              </p>

              <div className="identity-links">
                <button className="button" type="submit" disabled={busy}>
                  {busy
                    ? "Working…"
                    : action === "register"
                      ? "Create passkey"
                      : "Remove passkey"}
                </button>

                <button
                  className="button"
                  type="button"
                  disabled={busy}
                  onClick={() => {
                    setAction(null);
                    setTarget(null);
                    setError("");
                  }}
                >
                  Cancel
                </button>
              </div>
            </form>
          )}
        </>
      )}
    </section>
  );
}
