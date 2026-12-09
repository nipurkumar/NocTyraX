
export type Organization = {
  organization_id: string;
  slug: string;
  membership_id: string;
  policy_version: number;
  display_name?: string;
};

export type Profile = {
  display_name: string;
  industry: string;
  country: string;
  timezone: string;
  website: string;
  description: string;
  size: string;
};

export type Access = {
  organization: Profile & {
    id: string;
    slug: string;
    policy_version: number;
  };
  membership_id: string;
  permissions: string[];
  factor_level: string;
  mfa_enrolled: boolean;
  privileged: boolean;
};

export type Member = {
  membership_id: string;
  user_id: string;
  display_name: string;
  email: string;
  membership_status: "active" | "suspended" | "removed";
  account_status: string;
  joined_at: string;
  roles: string[];
  mfa_enrolled: boolean;
};

export type Team = {
  team_id: string;
  description: string;
  lead_id: string | null;
  name: string;
  created_at: string;
  member_count: number;
  membership_ids: string[];
};

export type Invitation = {
  invitation_id: string;
  email: string;
  role_name: string;
  status: "pending" | "accepted" | "expired" | "revoked";
  created_at: string;
  expires_at: string;
};

export const roles = [
  "SOC Manager",
  "SOC L1 Analyst",
  "SOC L2 Analyst",
  "SOC L3 Analyst",
  "Threat Hunter",
  "Incident Commander",
  "Security Auditor",
] as const;

export class RequestError extends Error {
  constructor(
    public status: number,
    message: string
  ) {
    super(message);
  }
}

async function decode<T>(response: Response): Promise<T> {
  const result = await response.json().catch(() => ({}));

  if (!response.ok) {
    throw new RequestError(
      response.status,
      result.title ?? "Request could not be completed."
    );
  }

  return result as T;
}

export async function accountRequest<T>(action: string) {
  return decode<T>(
    await fetch(`/api/account/${action}`, {
      cache: "no-store",
    })
  );
}

export async function csrfToken() {
  const result = await decode<{ csrf_token: string }>(
    await fetch("/api/account/csrf", {
      method: "POST",
      cache: "no-store",
      headers: {
        "Content-Type": "application/json",
        "X-NocTyraX-Request": "1",
      },
      body: "{}",
    })
  );

  return result.csrf_token;
}

export async function organizationRequest<T>(
  path = "",
  method = "GET",
  payload?: Record<string, unknown>
): Promise<T> {
  const headers: Record<string, string> = {
    Accept: "application/json",
  };

  if (method !== "GET") {
    headers["Content-Type"] = "application/json";
    headers["X-NocTyraX-Request"] = "1";
    headers["X-CSRF-Token"] = await csrfToken();
  }

  return decode<T>(
    await fetch(`/api/organizations${path ? "/" + path : ""}`, {
      method,
      headers,
      cache: "no-store",
      body: payload === undefined
        ? undefined
        : JSON.stringify(payload),
    })
  );
}

export async function updateDisplayName(display_name: string) {
  return decode<{display_name: string}>(await fetch("/api/account/profile", {
    method: "POST", cache: "no-store", headers: {"Content-Type":"application/json", "X-NocTyraX-Request":"1", "X-CSRF-Token": await csrfToken()}, body: JSON.stringify({display_name})
  }));
}
