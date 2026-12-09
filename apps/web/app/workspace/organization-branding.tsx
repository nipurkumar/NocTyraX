
"use client";

import { useEffect, useRef, useState } from "react";

import {
  organizationRequest as api,
} from "../../lib/organizations";

type Branding = {
  display_name: string;
  logo: string | null;
  updated_at: string | null;
};

type Props = {
  tenant: string;
  name: string;
  canManage: boolean;
  confirmRemoval: (message: string) => Promise<boolean>;
};

const MAX_FILE_SIZE = 262144;

const ACCEPTED_TYPES = [
  "image/png",
  "image/jpeg",
  "image/webp",
];

function initials(name: string) {
  return name
    .trim()
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map(word => word[0].toUpperCase())
    .join("") || "NX";
}

async function encodeFile(file: File): Promise<string> {
  const bytes = new Uint8Array(await file.arrayBuffer());

  let binary = "";

  for (let index = 0; index < bytes.length; index++) {
    binary += String.fromCharCode(bytes[index]);
  }

  return btoa(binary);
}

export function OrganizationBranding({
  tenant,
  name,
  canManage,
  confirmRemoval,
}: Props) {
  const [branding, setBranding] =
    useState<Branding | null>(null);

  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [selected, setSelected] =
    useState<File | null>(null);

  const input = useRef<HTMLInputElement>(null);
  const lock = useRef(false);

  useEffect(() => {
    let active = true;

    api<Branding>(`${tenant}/branding`)
      .then(result => {
        if (active) setBranding(result);
      })
      .catch(failure => {
        if (active) {
          setError(
            failure instanceof Error
              ? failure.message
              : "Branding could not be loaded."
          );
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [tenant]);

  function selectFile(file?: File) {
    setError("");
    setMessage("");
    setSelected(null);

    if (!file) return;

    if (!ACCEPTED_TYPES.includes(file.type)) {
      setError("Choose a PNG, JPEG or WebP image.");
      return;
    }

    if (
      file.size === 0 ||
      file.size > MAX_FILE_SIZE
    ) {
      setError("The logo must be smaller than 256 KiB.");
      return;
    }

    setSelected(file);
  }

  async function save() {
    if (!selected || !canManage || lock.current) return;

    lock.current = true;
    setBusy(true);
    setError("");
    setMessage("");

    try {
      const image = await encodeFile(selected);

      await api(
        `${tenant}/branding`,
        "PUT",
        { image }
      );

      const result = await api<Branding>(
        `${tenant}/branding`
      );

      setBranding(result);
      setSelected(null);

      if (input.current) {
        input.current.value = "";
      }

      setMessage("Organization logo updated.");
    } catch (failure) {
      setError(
        failure instanceof Error
          ? failure.message
          : "Logo update failed."
      );
    } finally {
      lock.current = false;
      setBusy(false);
    }
  }

  async function remove() {
    if (!canManage || lock.current) return;

    const confirmed = await confirmRemoval(
      "Remove the organization logo?"
    );

    if (!confirmed || lock.current) return;

    lock.current = true;
    setBusy(true);
    setError("");
    setMessage("");

    try {
      await api(`${tenant}/branding`, "DELETE");

      const result = await api<Branding>(
        `${tenant}/branding`
      );

      setBranding(result);
      setSelected(null);

      if (input.current) {
        input.current.value = "";
      }

      setMessage("Organization logo removed.");
    } catch (failure) {
      setError(
        failure instanceof Error
          ? failure.message
          : "Logo removal failed."
      );
    } finally {
      lock.current = false;
      setBusy(false);
    }
  }

  return (
    <section
      className="ow-panel ow-branding"
      aria-label="Organization branding"
      aria-busy={loading || busy}
    >
      <div className="ow-branding-header">
        <div className="ow-branding-avatar">
          {branding?.logo ? (
            /* eslint-disable-next-line @next/next/no-img-element */
            <img
              src={`data:image/png;base64,${branding.logo}`}
              alt={`${name} organization logo`}
              width={80}
              height={80}
            />
          ) : (
            <span aria-hidden="true">
              {initials(name)}
            </span>
          )}
        </div>

        <div>
          <span className="ow-eyebrow">
            ORGANIZATION IDENTITY
          </span>

          <h2>{name}</h2>

          <p>
            {loading
              ? "Loading branding…"
              : branding?.logo
                ? "Custom organization logo"
                : "Default organization identity"}
          </p>
        </div>
      </div>

      {canManage && (
        <div className="ow-branding-controls">
          <label htmlFor="organization-logo">
            Organization logo
          </label>

          <input
            ref={input}
            id="organization-logo"
            type="file"
            accept="image/png,image/jpeg,image/webp"
            disabled={loading || busy}
            onChange={event =>
              selectFile(event.target.files?.[0])
            }
            aria-describedby="organization-logo-help"
          />

          <p id="organization-logo-help">
            PNG, JPEG or WebP. Maximum 256 KiB and
            2048 × 2048 pixels.
          </p>

          {selected && (
            <p>Selected: {selected.name}</p>
          )}

          <div className="ow-branding-actions">
            <button
              type="button"
              className="button primary"
              disabled={!selected || loading || busy}
              onClick={() => void save()}
            >
              {busy ? "Saving…" : "Save logo"}
            </button>

            {branding?.logo && (
              <button
                type="button"
                className="button"
                disabled={loading || busy}
                onClick={() => void remove()}
              >
                Remove logo
              </button>
            )}
          </div>
        </div>
      )}

      {error && <p role="alert">{error}</p>}
      {message && <p role="status">{message}</p>}
    </section>
  );
}
