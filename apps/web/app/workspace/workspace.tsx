"use client";

import { useEffect, useRef, useState, type FormEvent } from "react";
import {
  accountRequest,
  csrfToken,
  updateDisplayName,
  organizationRequest as api,
  RequestError,
  roles,
  type Organization,
  type Profile,
  type Access,
  type Member,
  type Team,
  type Invitation,
} from "../../lib/organizations";
import { TenantConsole } from "../soc/shell";
import { OperationalConsole } from "../soc/operational-console";
import { StudioConsole } from "../soc/studio-console";
import { AdvancedConsole } from "../soc/advanced-console";
import { IntelligenceConsole } from "../soc/intelligence-console";
import { studioTitles, isStudioView, type StudioView, advancedTitles, isAdvancedView, type AdvancedView, intelligenceTitles, type IntelligenceView, operationalTitles, type OperationalView } from "../../lib/soc";
import { formatDisplayName, displayInitials } from "../../lib/display-names";
import { OrganizationBranding } from "./organization-branding";
type View = "overview" | "members" | "teams" | "invitations" | "roles" | "settings";
type ConsoleView = "mission" | "telemetry" | "organization" | OperationalView | IntelligenceView | AdvancedView | StudioView;
type NamedOrganization = Organization & { display_name?: string };

async function resolveOrganizationNames(items: Organization[]): Promise<NamedOrganization[]> {
  const result: NamedOrganization[] = [];
  for (let i = 0; i < items.length; i += 4) {
    result.push(...await Promise.all(items.slice(i, i + 4).map(async item => {
      try {
        const access = await api<Access>(`${item.organization_id}/access`);
        return { ...item, display_name: access.organization.display_name };
      } catch { return item; }
    })));
  }
  return result;
}

const PAGE_SIZE = 50;
const profileFields = [["display_name", "Organization name", 120], ["industry", "Industry", 100], ["country", "Country", 100], ["timezone", "Time zone", 80], ["website", "Website", 300], ["size", "Organization size", 80], ["description", "Description", 2000]] as const;
function ProfileFields({ profile }: { profile?: Profile }) {
  return <div className="ow-profile-grid">{profileFields.map(([key, label, max]) => <label key={key}>{label}{key === "description" ? <textarea name={key} maxLength={max} defaultValue={profile?.[key] ?? ""} /> : <input name={key} maxLength={max} required={key === "display_name"} defaultValue={profile?.[key] ?? ""} />}</label>)}</div>;
}
function profileValues(input: Record<string, FormDataEntryValue>) {
  return Object.fromEntries(profileFields.map(([key]) => [key, String(input[key] ?? "").trim()]));
}
function slugify(name: string) { return name.toLowerCase().normalize("NFKD").replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "").slice(0, 63).replace(/-+$/g, ""); }


function confirmAction(message: string): Promise<boolean> {
  return new Promise(resolve => {
    const previous = document.activeElement;
    const dialog = document.createElement("dialog");
    dialog.className = "ow-confirm";
    const id = crypto.randomUUID();
    const heading = document.createElement("h2");
    heading.id = `confirm-${id}`;
    heading.textContent = "Confirm action";
    const detail = document.createElement("p");
    detail.id = `detail-${id}`;
    detail.textContent = message;
    dialog.setAttribute("aria-labelledby", heading.id);
    dialog.setAttribute("aria-describedby", detail.id);
    const form = document.createElement("form");
    form.method = "dialog";
    const actions = document.createElement("div");
    actions.className = "ow-dialog-actions";
    const cancel = document.createElement("button");
    cancel.type = "submit"; cancel.value = "cancel"; cancel.textContent = "Cancel";
    cancel.className = "button"; cancel.autofocus = true;
    const accept = document.createElement("button");
    accept.type = "submit"; accept.value = "confirm"; accept.textContent = "Confirm";
    accept.className = "button primary";
    actions.append(cancel, accept); form.append(heading, detail, actions);
    dialog.append(form); document.body.append(dialog);
    dialog.addEventListener("close", () => {
      const confirmed = dialog.returnValue === "confirm";
      dialog.remove();
      if (previous instanceof HTMLElement && previous.isConnected) previous.focus();
      resolve(confirmed);
    }, { once: true });
    try { dialog.showModal(); cancel.focus(); }
    catch { dialog.remove(); resolve(false); }
  });
}

function describe(error: unknown) {
  return error instanceof Error
    ? error.message
    : "Operation could not be completed.";
}

function values(event: FormEvent<HTMLFormElement>) {
  event.preventDefault();
  return Object.fromEntries(new FormData(event.currentTarget));
}

function date(value: string) {
  return new Date(value).toLocaleDateString();
}

function Status({ value }: { value: string }) {
  return <span className={`ow-status ow-status-${value}`}>{value}</span>;
}

export function OrganizationWorkspace() {
  const [email, setEmail] = useState("");
  const [consoleView, setConsoleView] = useState<ConsoleView>("mission");
  const [createOpen, setCreateOpen] = useState(false);
  const [light, setLight] = useState(false);
  const [navOpen, setNavOpen] = useState(false);
  const [signingOut, setSigningOut] = useState(false);
  const titleRef = useRef<HTMLHeadingElement>(null);
  const accountMenu = useRef<HTMLDetailsElement>(null);
  const logoutLock = useRef(false);
  const [displayName, setDisplayName] = useState("");
  const [profileOpen, setProfileOpen] = useState(false);
  const [profileVersion, setProfileVersion] = useState(0);
  const [organizations, setOrganizations] = useState<NamedOrganization[]>([]);
  const [tenant, setTenant] = useState("");
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const lock = useRef(false);

  async function discover(preferred?: string) {
    const result = await api<{ organizations: Organization[] }>();

    setOrganizations(await resolveOrganizationNames(result.organizations));

    setTenant(previous => {
      const desired = preferred ?? previous;

      return result.organizations.some(
        item => item.organization_id === desired
      )
        ? desired
        : result.organizations[0]?.organization_id ?? "";
    });
  }

  useEffect(() => {
    let active = true;
    try {
      const saved = localStorage.getItem("noctyrax-theme");
      if (saved === "light" || saved === "dark") document.documentElement.dataset.theme = saved;
    } catch { /* Theme storage is optional. */ }
    setLight(document.documentElement.dataset.theme === "light");

    async function initialize() {
      try {
        const account = await accountRequest<{ email: string; display_name: string }>("me");

        if (!active) return;

        setEmail(account.email);
        setDisplayName(account.display_name);

        const result = await api<{ organizations: Organization[] }>();

        if (!active) return;

        const named = await resolveOrganizationNames(result.organizations);
        if (!active) return;
        setOrganizations(named);
        setTenant(result.organizations[0]?.organization_id ?? "");
      } catch (failure) {
        if (!active) return;

        if (failure instanceof RequestError && failure.status === 401) {
          location.replace("/sign-in");
          return;
        }

        setError(describe(failure));
      } finally {
        if (active) setLoading(false);
      }
    }

    void initialize();

    return () => { active = false; };
  }, []);

  async function create(event: FormEvent<HTMLFormElement>) {
    const form = event.currentTarget;
    const input = values(event);

    if (lock.current) return;

    lock.current = true;
    setBusy(true);
    setError("");

    try {
      const result = await api<{ id: string }>(
        "",
        "POST",
        { ...profileValues(input), slug: slugify(String(input.display_name)) }
      );

      form.reset();
      await discover(result.id);
      setCreateOpen(false);
      setConsoleView("organization");
    } catch (failure) {
      setError(describe(failure));
    } finally {
      lock.current = false;
      setBusy(false);
    }
  }

  function navigate(next: ConsoleView) {
    setConsoleView(next);
    setCreateOpen(false);
    setProfileOpen(false);
    setNavOpen(false);
    requestAnimationFrame(() => titleRef.current?.focus());
  }

  function toggleTheme() {
    const next = light ? "dark" : "light";
    document.documentElement.dataset.theme = next;
    try { localStorage.setItem("noctyrax-theme", next); } catch { /* Optional preference. */ }
    setLight(next === "light");
  }

  async function logout() {
    if (logoutLock.current) return;
    logoutLock.current = true;
    setSigningOut(true);
    setError("");
    try {
      const csrf = await csrfToken();
      const response = await fetch("/api/account/logout", {
        method: "POST", cache: "no-store",
        headers: { "Content-Type": "application/json", "X-NocTyraX-Request": "1", "X-CSRF-Token": csrf },
        body: "{}",
      });
      if (!response.ok && response.status !== 401) throw new Error("Sign-out failed. Please retry.");
      location.replace("/sign-in");
    } catch (failure) {
      setError(describe(failure));
    } finally {
      logoutLock.current = false;
      setSigningOut(false);
    }
  }

  const title = { mission: "Mission Control", telemetry: "Telemetry", organization: "Organization management", ...operationalTitles, ...intelligenceTitles, ...advancedTitles, ...studioTitles }[consoleView];
  const current = organizations.find(item => item.organization_id === tenant);
  const organizationName = formatDisplayName(current?.display_name || current?.slug, "No organization");
  const accountName = displayName || email.split("@")[0] || "Account";
  const disabled = busy || signingOut;

  if (loading) return <div className="ow ow-loading" role="status">Establishing authenticated workspace…</div>;
  if (!email) return <div className="ow ow-loading"><p role="alert">{error || "Session unavailable."}</p><a className="button" href="/sign-in">Sign in</a></div>;

  return (
    <div className="ow console-frame">
      <aside className="console-sidebar" aria-label="Application sidebar">
        <div className="console-brand-row">
          <a href="/workspace" className="brand"><span className="mark" aria-hidden="true"/>NocTyraX</a>
          <button className="console-mobile button" type="button" aria-expanded={navOpen} aria-controls="console-nav" onClick={() => setNavOpen(v => !v)}>Menu</button>
        </div>
        <div className="console-tenant">
          <span className="console-label">ORGANIZATION</span>
          <label className="console-select">
            <span className="console-avatar" aria-hidden="true">{displayInitials(organizationName)}</span>
            <select aria-label="Active organization" title={organizationName} value={tenant} disabled={disabled} onChange={event => {
              setTenant(event.target.value); setError(""); setCreateOpen(false); setProfileOpen(false);
            }}>
              {!organizations.length && <option value="">No organizations</option>}
              {organizations.map(item => <option key={item.organization_id} value={item.organization_id}>{formatDisplayName(item.display_name || item.slug)}</option>)}
            </select>
          </label>
          <span className="console-tenant-name">{organizationName}</span>
        </div>
        <nav id="console-nav" className="console-nav" data-open={navOpen} aria-label="Security operations navigation">
          <span className="console-label">OPERATIONS</span>
          <button type="button" disabled={disabled} aria-current={consoleView === "mission" ? "page" : undefined} onClick={() => navigate("mission")}><ConsoleIcon name="mission"/>Mission Control</button>
          <button type="button" disabled={disabled} aria-current={consoleView === "telemetry" ? "page" : undefined} onClick={() => navigate("telemetry")}><ConsoleIcon name="telemetry"/>Telemetry</button>
          {(["detection", "alerts", "incidents", "evidence", "responses", "reports"] as const).map(item => <button key={item} type="button" disabled={disabled} aria-current={consoleView === item ? "page" : undefined} onClick={() => navigate(item)}><ConsoleIcon name={item === "alerts" || item === "detection" ? "telemetry" : item === "responses" ? "security" : "docs"}/>{operationalTitles[item]}</button>)}
          <span className="console-label">ANALYSIS & RESPONSE</span>
          {(Object.keys(advancedTitles) as AdvancedView[]).map(item => <button key={item} type="button" disabled={disabled} aria-current={consoleView === item ? "page" : undefined} onClick={() => navigate(item)}><ConsoleIcon name="docs"/>{advancedTitles[item]}</button>)}
          <span className="console-label">ADMINISTRATION</span>
          {(["intelligence", "attack"] as const).map(item => <button key={item} type="button" disabled={disabled} aria-current={consoleView === item ? "page" : undefined} onClick={() => navigate(item)}><ConsoleIcon name="docs"/>{intelligenceTitles[item]}</button>)}
          <span className="console-label">ASSURANCE & COLLABORATION</span>
          {(Object.keys(studioTitles) as StudioView[]).map(item => <button key={item} type="button" disabled={disabled} aria-current={consoleView === item ? "page" : undefined} onClick={() => navigate(item)}><ConsoleIcon name="docs"/>{studioTitles[item]}</button>)}
          <button type="button" disabled={disabled} aria-current={consoleView === "audit" ? "page" : undefined} onClick={() => navigate("audit")}><ConsoleIcon name="docs"/>Organization audit</button>
          <button type="button" disabled={disabled} aria-current={consoleView === "organization" ? "page" : undefined} onClick={() => navigate("organization")}><ConsoleIcon name="organization"/>Organization</button>
          <a href="/account"><ConsoleIcon name="security"/>Account security</a>
          <a href="/account/activity"><ConsoleIcon name="docs"/>Security activity</a>
          <div className="console-nav-bottom"><a href="/demo"><ConsoleIcon name="external"/>Synthetic demo <span aria-hidden="true">↗</span></a><a href="/docs"><ConsoleIcon name="docs"/>Documentation</a></div>
        </nav>
        <div className="console-mode"><span aria-hidden="true"/>Authorized workspace<small>Development environment</small></div>
      </aside>
      <div className="console-body">
        <header className="console-topbar">
          <div className="console-breadcrumb"><span>Workspace</span><span aria-hidden="true">/</span><strong>{title}</strong></div>
          <div className="console-top-actions">
            <button className="button console-theme" type="button" aria-pressed={light} onClick={toggleTheme}>{light ? "Dark theme" : "Light theme"}</button>
            <details ref={accountMenu} className="console-account">
              <summary><span className="console-avatar" aria-hidden="true">{accountName.slice(0, 2).toUpperCase()}</span><span className="console-account-name">{accountName}</span><span aria-hidden="true">⌄</span></summary>
              <div className="console-account-menu">
                <p>{email}</p>
                <button className="button" type="button" disabled={disabled} onClick={() => { setProfileOpen(v => !v); setCreateOpen(false); if (accountMenu.current) accountMenu.current.open = false; }}>Edit my profile</button>
                <a className="button" href="/account">Account security</a>
                <a className="button" href="/account/activity">Security activity</a>
                <button className="button" type="button" disabled={disabled} onClick={() => void logout()}>{signingOut ? "Signing out…" : "Sign out"}</button>
              </div>
            </details>
          </div>
        </header>
        <section className="console-content" aria-label={title}>
          <div className="console-heading">
            <div><span className="ow-eyebrow">SECURITY OPERATIONS / {consoleView === "organization" ? "ADMINISTRATION" : "MONITORING"}</span><h1 ref={titleRef} tabIndex={-1}>{title}</h1><p>{consoleView === "mission" ? "Monitor authorized telemetry and available operational capabilities." : consoleView === "telemetry" ? "Review received event metadata and manage authorized intake." : consoleView === "organization" ? "Manage your organization, membership and access policies." : "Work with authorized, persistent organization records."}</p></div>
            {consoleView === "organization" && <div className="ow-actions"><a className="button" href="/accept-organization-invitation">Accept invitation</a><button className="button primary" type="button" disabled={disabled} aria-expanded={createOpen} onClick={() => { setCreateOpen(v => !v); setProfileOpen(false); }}>{createOpen ? "Cancel" : "+ Create organization"}</button></div>}
          </div>
          {error && <p role="alert" className="ow-error">{error}</p>}
          {profileOpen && <form className="ow-panel console-form" onSubmit={async event => {
            const input = values(event); if (lock.current) return; lock.current = true; setBusy(true); setError("");
            try { const result = await updateDisplayName(String(input.display_name ?? "")); setDisplayName(result.display_name); setProfileOpen(false); setProfileVersion(v => v + 1); }
            catch (failure) { setError(describe(failure)); } finally { lock.current = false; setBusy(false); }
          }}><h2>Edit my profile</h2><label>Display name<input name="display_name" maxLength={100} defaultValue={displayName}/></label><p>Your name is visible to authorized organization member managers. Leave blank to use your email.</p><div className="ow-actions"><button className="button" type="button" disabled={disabled} onClick={() => setProfileOpen(false)}>Cancel</button><button className="button primary" disabled={disabled}>Save profile</button></div></form>}
          {consoleView === "organization" && createOpen && <form onSubmit={create} className="ow-panel console-form"><h2>Create organization</h2><p>An MFA-enabled session is required. Your organization has its own access policy and data boundary.</p><ProfileFields/><div className="ow-actions"><button className="button" type="button" disabled={disabled} onClick={() => setCreateOpen(false)}>Cancel</button><button className="button primary" disabled={disabled}>{busy ? "Creating…" : "Create organization"}</button></div></form>}
          {!tenant ? <section className="ow-panel console-empty"><h2>No organization selected</h2><p>Create an organization using an MFA-enabled session, or accept an invitation from an administrator.</p><div className="ow-actions"><button className="button primary" type="button" disabled={disabled} onClick={() => { navigate("organization"); setCreateOpen(true); }}>Create organization</button><a className="button" href="/accept-organization-invitation">Accept invitation</a><a href="/account">Manage authentication factors</a></div></section>
          : consoleView === "organization" ? <TenantWorkspace key={`${tenant}-${profileVersion}`} tenant={tenant} onNameChange={(id, name) => setOrganizations(items => items.map(item => item.organization_id === id ? {...item, display_name: name} : item))}/>
          : <section className="nx-content console-operations" aria-label="Authorized operations">{consoleView === "mission" || consoleView === "telemetry" ? <TenantConsole key={`${tenant}-${consoleView}`} tenant={tenant} view={consoleView} onNavigate={navigate}/> : consoleView === "intelligence" || consoleView === "attack" ? <IntelligenceConsole key={`${tenant}-${consoleView}`} tenant={tenant} view={consoleView}/> : isStudioView(consoleView) ? <StudioConsole key={`${tenant}-${consoleView}`} tenant={tenant} view={consoleView}/> : isAdvancedView(consoleView) ? <AdvancedConsole key={`${tenant}-${consoleView}`} tenant={tenant} view={consoleView}/> : <OperationalConsole key={`${tenant}-${consoleView}`} tenant={tenant} view={consoleView}/>}</section>}
        </section>
      </div>
    </div>
  );
}

function ConsoleIcon({ name }: { name: "mission" | "telemetry" | "organization" | "security" | "external" | "docs" }) {
  const paths = {
    mission: <><rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/></>,
    telemetry: <path d="M2 12h5l3-7 4 14 3-7h5"/>,
    organization: <><rect x="8" y="3" width="8" height="6" rx="1"/><path d="M12 9v5M5 14h14M5 14v3M19 14v3"/><rect x="2" y="17" width="6" height="4" rx="1"/><rect x="16" y="17" width="6" height="4" rx="1"/></>,
    security: <><path d="M12 3 4 6v6c0 5 4 8 8 10 4-2 8-5 8-10V6z"/><path d="m9 12 2 2 4-4"/></>,
    external: <><path d="M13 4h7v7M20 4l-9 9"/><path d="M10 4H5a1 1 0 0 0-1 1v14a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1v-5"/></>,
    docs: <><path d="M5 3h10l4 4v14H5zM14 3v5h5M8 12h8M8 16h8"/></>,
  };
  return <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">{paths[name]}</svg>;
}

function TenantWorkspace({ tenant, onNameChange }: { tenant: string; onNameChange: (id: string, name: string) => void }) {
  const [access, setAccess] = useState<Access | null>(null);
  const [roleCatalog, setRoleCatalog] = useState<{ roles: { name: string; grants: string[]; member_count: number }[]; permissions: { code: string; description: string }[]; privileged: string[] } | null>(null);
  const [view, setView] = useState<View>("overview");
  const [summary, setSummary] = useState<{ members: number; teams: number; invitations: number; activity: { action: string; created_at: string; outcome: string }[] } | null>(null);
  const [directory, setDirectory] = useState<Pick<Member, "membership_id" | "display_name" | "email">[]>([]);
  const [candidatePage, setCandidatePage] = useState(0);
  const [candidateQuery, setCandidateQuery] = useState("");
  const [candidateError, setCandidateError] = useState("");
  const [candidateLoading, setCandidateLoading] = useState(false);
  const [search, setSearch] = useState("");
  const [memberSearch, setMemberSearch] = useState("");
  const [members, setMembers] = useState<Member[]>([]);
  const [teams, setTeams] = useState<Team[]>([]);
  const [invitations, setInvitations] = useState<Invitation[]>([]);
  const [offset, setOffset] = useState(0);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const lock = useRef(false);
  const generation = useRef(0);
  const contentHeading = useRef<HTMLHeadingElement>(null);

  const allowed = (permission: string) =>
    access?.permissions.includes(permission) === true;

  const canManageMembers = allowed("users.manage");
  const canManageRoles = allowed("roles.manage");
  const canManageTeams = allowed("teams.manage");

  useEffect(() => {
    if (view !== "teams" || !canManageTeams || loading) return;
    let active = true;
    setCandidateLoading(true);
    setCandidateError("");
    setDirectory([]);
    api<{ candidates: typeof directory }>(`${tenant}/team-candidates?limit=50&offset=${candidatePage}&search=${encodeURIComponent(candidateQuery)}`)
      .then(result => { if (active) setDirectory(result.candidates); })
      .catch(failure => { if (active) setCandidateError(describe(failure)); })
      .finally(() => { if (active) setCandidateLoading(false); });
    return () => { active = false; };
  }, [tenant, view, canManageTeams, loading, candidatePage, candidateQuery]);

  const tabs: { id: View; label: string; visible: boolean }[] = [
    { id: "overview", label: "Overview", visible: true },
    { id: "members", label: "Members", visible: canManageMembers },
    { id: "teams", label: "Teams", visible: canManageTeams },
    { id: "invitations", label: "Invitations", visible: canManageMembers },
    { id: "roles", label: "Roles & permissions", visible: canManageRoles },
    { id: "settings", label: "Settings & branding", visible: true },
  ];

  async function refresh(target: View, page: number) {
    const requestId = ++generation.current;

    setLoading(true);
    setError("");
    setMembers([]);
    setTeams([]);
    setInvitations([]);

    try {
      const next = await api<Access>(`${tenant}/access`);

      if (generation.current !== requestId) return;

      setAccess(next);
      onNameChange(tenant, next.organization.display_name);
      setSummary(null);
      setRoleCatalog(null);
      if (target === "roles" && next.permissions.includes("roles.manage")) {
        const catalog = await api<NonNullable<typeof roleCatalog>>(`${tenant}/roles`);
        if (generation.current === requestId) setRoleCatalog(catalog);
      }
      if (target === "overview" && next.permissions.includes("organization.manage")) {
        const data = await api<NonNullable<typeof summary>>(`${tenant}/summary`);
        if (generation.current === requestId) setSummary(data);
      }
      const query = `?limit=${PAGE_SIZE}&offset=${page}`;

      if (
        target === "members" &&
        next.permissions.includes("users.manage")
      ) {
        const result = await api<{ members: Member[] }>(
          `${tenant}/members${query}`
        );

        if (generation.current === requestId) setMembers(result.members);
      } else if (
        target === "teams" &&
        next.permissions.includes("teams.manage")
      ) {
        const result = await api<{ teams: Team[] }>(
          `${tenant}/teams${query}`
        );

        if (generation.current === requestId) setTeams(result.teams);
      } else if (
        target === "invitations" &&
        next.permissions.includes("users.manage")
      ) {
        const result = await api<{ invitations: Invitation[] }>(
          `${tenant}/invitations${query}`
        );

        if (generation.current === requestId) {
          setInvitations(result.invitations);
        }
      }
    } catch (failure) {
      if (generation.current !== requestId) return;

      if (failure instanceof RequestError && failure.status === 401) {
        location.replace("/sign-in");
        return;
      }

      setAccess(null);
      setError(describe(failure));
    } finally {
      if (generation.current === requestId) setLoading(false);
    }
  }

  useEffect(() => {
    void refresh(view, offset);

    return () => { generation.current += 1; };
  }, [tenant, view, offset]);

  async function mutate(
    path: string,
    method: string,
    payload?: Record<string, unknown>,
    confirmation?: string
  ) {
    if (lock.current || loading) return;

    if (confirmation && !(await confirmAction(confirmation))) return;
    if (lock.current || loading) return;

    lock.current = true;
    setBusy(true);
    setError("");
    setMessage("");

    try {
      await api(`${tenant}/${path}`, method, payload);
      setMessage("Operation completed.");
      await refresh(view, offset);
    } catch (failure) {
      setError(describe(failure));

      if (failure instanceof RequestError && failure.status === 401) {
        location.replace("/sign-in");
      }
    } finally {
      lock.current = false;
      setBusy(false);
    }
  }

  function navigate(next: View) {
    setMessage("");
    setError("");
    setOffset(0);
    setView(next);
    requestAnimationFrame(() => contentHeading.current?.focus());
  }

  const count = view === "members"
    ? members.length
    : view === "teams"
      ? teams.length
      : invitations.length;

  const disabled = busy || loading;

  return (
    <div className="ow-layout">
      <aside className="ow-sidebar">

        <nav aria-label="Organization navigation">
          {tabs.filter(tab => tab.visible).map(tab => (
            <button
              key={tab.id}
              type="button"
              disabled={busy}
              aria-current={view === tab.id ? "page" : undefined}
              onClick={() => navigate(tab.id)}
            >
              {tab.label}
            </button>
          ))}
        </nav>

      </aside>

      <section className="ow-content" aria-busy={disabled}>
        <div className="ow-section-header">
          <h2 ref={contentHeading} tabIndex={-1} className="ow-view-heading">{tabs.find(tab => tab.id === view)?.label}</h2>
          <button
            className="button"
            disabled={disabled}
            onClick={() => void refresh(view, offset)}
          >
            Refresh
          </button>
        </div>

        {error && <p role="alert" className="ow-error">{error}</p>}
        {message && <p role="status" className="ow-success">{message}</p>}
        {loading && <p role="status">Loading organization data…</p>}

        {!loading && access && (
          <>
            {view === "overview" && (
              <>
                <section className="ow-panel"><h2>{formatDisplayName(access.organization.display_name || access.organization.slug)}</h2><p>{access.organization.description || "No description configured."}</p><div className="ow-profile-grid">{profileFields.filter(([key]) => key !== "display_name" && key !== "description").map(([key, label]) => <div key={key}><span>{label}</span><p>{access.organization[key] || "Not configured"}</p></div>)}</div></section>
                {summary && <><div className="ow-metrics">{([["Active members", summary.members], ["Teams", summary.teams], ["Pending invitations", summary.invitations]] as const).map(([label, value]) => <div className="ow-panel" key={label}><span>{label}</span><strong>{value}</strong></div>)}</div><section className="ow-panel"><h3>Recent organization activity</h3>{summary.activity.length === 0 && <p>No recorded activity.</p>}{summary.activity.map((item, i) => <p key={i}>{item.action.replaceAll(".", " · ")} — {date(item.created_at)} · {item.outcome}</p>)}</section></>}

                <div className="ow-metrics">
                  <div className="ow-panel">
                    <span>Policy version</span>
                    <strong>{access.organization.policy_version}</strong>
                  </div>
                  <div className="ow-panel">
                    <span>Effective permissions</span>
                    <strong>{access.permissions.length}</strong>
                  </div>
                  <div className="ow-panel">
                    <span>Authentication</span>
                    <strong>{access.factor_level.toUpperCase()}</strong>
                  </div>
                </div>

                <section className="ow-panel">
                  <h3>Effective access</h3>
                  <p>
                    {access.privileged ? "Privileged membership" : "Standard membership"}
                    {" · "}
                    {access.mfa_enrolled ? "MFA enrolled" : "MFA not enrolled"}
                  </p>

                  <div className="ow-permissions">
                    {access.permissions.map(permission => (
                      <code key={permission}>{permission}</code>
                    ))}
                  </div>
                </section>
              </>
            )}

            {view === "settings" && (
              <>
                <OrganizationBranding
                  key={tenant}
                  tenant={tenant}
                  name={formatDisplayName(access.organization.display_name || access.organization.slug)}
                  canManage={
                    allowed("organization.manage") &&
                    access.mfa_enrolled &&
                    access.factor_level === "mfa"
                  }
                  confirmRemoval={confirmAction}
                />
                {allowed("organization.manage") && <details className="ow-panel"><summary>Edit organization profile</summary><form className="ow-panel" onSubmit={event => { const input = values(event); void mutate("profile", "PATCH", profileValues(input)); }}><ProfileFields profile={{ ...access.organization, display_name: access.organization.display_name || access.organization.slug }} /><button className="button primary" disabled={disabled}>Save profile</button></form></details>}
                <section className="ow-panel ow-security-panel">
                  <h3>Session security</h3>
                  <div className="ow-security-grid">
                    <div className="ow-security-item"><span>Authentication level</span><strong>{access.factor_level === "mfa" ? "MFA verified" : "Standard session"}</strong></div>
                    <div className="ow-security-item"><span>MFA enrollment</span><strong>{access.mfa_enrolled ? "Enabled" : "Not enrolled"}</strong></div>
                    <div className="ow-security-item"><span>Effective permissions</span><strong>{access.permissions.length}</strong></div>
                    <div className="ow-security-item"><span>Membership</span><strong>{access.privileged ? "Privileged" : "Standard"}</strong></div>
                  </div>
                  <a className="button" href="/account">Manage account security</a>
                </section>
              </>
            )}

            {view === "members" && canManageMembers && (
              <>
                {!members.length && <p>No members on this page.</p>}

                <label>Filter current member page<input value={memberSearch} onChange={event => setMemberSearch(event.target.value)} placeholder="Name, email or role" /></label>
                {members.filter(member => [member.display_name, member.email, ...member.roles].join(" ").toLowerCase().includes(memberSearch.trim().toLowerCase())).map(member => {
                  const protectedMember =
                    member.membership_id === access.membership_id ||
                    member.roles.includes("Organization Administrator");

                  const editable =
                    !protectedMember &&
                    member.membership_status !== "removed";

                  return (
                    <article className="ow-panel" key={member.membership_id}>
                      <div className="ow-section-header">
                        <div>
                          <div className="ow-person"><span className="ow-avatar" aria-hidden="true">{(member.display_name || member.email).slice(0, 2).toUpperCase()}</span><div><h3>{member.display_name || member.email}</h3>{member.display_name && <p>{member.email}</p>}</div></div>
                          <p>Account: {member.account_status}</p>
                          <p>
                            Joined {date(member.joined_at)}
                            {" · "}
                            {member.mfa_enrolled ? "MFA enabled" : "No MFA"}
                          </p>
                        </div>
                        <Status value={member.membership_status} />
                      </div>

                      <div className="ow-permissions">
                        {member.roles.map(role => <span key={role}>{role}</span>)}
                      </div>

                      {editable && (
                        <div className="ow-actions">
                          <button
                            className="button"
                            disabled={disabled}
                            onClick={() => void mutate(
                              `members/${member.membership_id}/status`,
                              "PATCH",
                              {
                                status: member.membership_status === "active"
                                  ? "suspended" : "active",
                              },
                              "Change this member's access status?"
                            )}
                          >
                            {member.membership_status === "active"
                              ? "Suspend" : "Reactivate"}
                          </button>

                          <button
                            className="button ow-danger"
                            disabled={disabled}
                            onClick={() => void mutate(
                              `members/${member.membership_id}`,
                              "DELETE",
                              undefined,
                              "Permanently remove this member? Roles and team associations will be deleted. This cannot be undone."
                            )}
                          >
                            Remove permanently
                          </button>
                        </div>
                      )}

                      {editable && canManageRoles && (
                        <form
                          className="ow-inline"
                          onSubmit={event => {
                            const input = values(event);

                            void mutate(
                              `members/${member.membership_id}/roles`,
                              "PATCH",
                              {
                                role_name: input.role,
                                assign: input.operation === "assign",
                              },
                              "Change this member's role assignment?"
                            );
                          }}
                        >
                          <label>
                            Role
                            <select name="role">
                              {roles.map(role => <option key={role}>{role}</option>)}
                            </select>
                          </label>

                          <label>
                            Operation
                            <select name="operation">
                              <option value="assign">Assign</option>
                              <option value="remove">Remove</option>
                            </select>
                          </label>

                          <button className="button" disabled={disabled}>
                            Apply role
                          </button>
                        </form>
                      )}

                      {protectedMember && <p>Protected administrator membership.</p>}
                    </article>
                  );
                })}
              </>
            )}

            {view === "teams" && canManageTeams && (
              <>
                <form
                  className="ow-panel ow-inline"
                  onSubmit={event => {
                    const input = values(event);
                    void mutate("teams", "POST", { name: input.name });
                  }}
                >
                  <label>
                    Team name
                    <input name="name" required maxLength={80} placeholder="SOC L1 Team" />
                  </label>

                  <button className="button primary" disabled={disabled}>
                    Create team
                  </button>
                </form>

                <form className="ow-panel ow-inline" onSubmit={event => {
                  event.preventDefault(); setCandidatePage(0); setCandidateQuery(search.trim());
                }}>
                  <label>Find assignment candidates<input value={search} maxLength={100} onChange={event => setSearch(event.target.value)} placeholder="Name or email" /></label>
                  <button className="button" disabled={candidateLoading}>Search</button>
                  <button type="button" className="button" disabled={candidateLoading || candidatePage === 0} onClick={() => setCandidatePage(p => Math.max(0, p - 50))}>Previous candidates</button>
                  <button type="button" className="button" disabled={candidateLoading || directory.length < 50 || candidatePage >= 100000} onClick={() => setCandidatePage(p => p + 50)}>Next candidates</button>
                  <p role="status">{candidateLoading ? "Loading candidates…" : `${directory.length} active candidates · page ${candidatePage / 50 + 1}`}</p>
                  {candidateError && <p role="alert">{candidateError}</p>}
                </form>
                {!teams.length && <p>No teams on this page.</p>}

                {teams.map(team => (
                  <article className="ow-panel" key={team.team_id}>
                    <div className="ow-section-header">
                      <div>
                        <h3>{formatDisplayName(team.name, "Team")}</h3>
                        <p>{team.member_count} assigned members</p>
                        <p>{team.description || "No description provided"}</p>
                      </div>

                      <button
                        className="button ow-danger"
                        disabled={disabled}
                        onClick={() => void mutate(
                          `teams/${team.team_id}`,
                          "DELETE",
                          undefined,
                          "Delete this team and its membership associations?"
                        )}
                      >
                        Delete team
                      </button>
                    </div>

                    <form
                      className="ow-inline"
                      onSubmit={event => {
                        const input = values(event);

                        void mutate(
                          `teams/${team.team_id}`,
                          "PATCH",
                          { name: input.name }
                        );
                      }}
                    >
                      <label>
                        Rename
                        <input name="name" defaultValue={team.name}
                          maxLength={80} required />
                      </label>
                      <button className="button" disabled={disabled}>Save name</button>
                    </form>

                    <form
                      className="ow-inline"
                      onSubmit={event => {
                        const input = values(event);

                        void mutate(
                          `teams/${team.team_id}/members/${encodeURIComponent(String(input.member))}`,
                          "PUT"
                        );
                      }}
                    >
                      <label>Active member<select name="member" required defaultValue=""><option value="" disabled>Select member</option>{directory.filter(m => !team.membership_ids.includes(m.membership_id)).map(m => <option key={m.membership_id} value={m.membership_id}>{m.display_name ? `${m.display_name} (${m.email})` : m.email}</option>)}</select></label>
                      <button className="button" disabled={disabled || candidateLoading || !!candidateError}>Add member</button>
                    </form>

                    <form className="ow-inline" onSubmit={event => {
                      const input = values(event);
                      void mutate(`teams/${team.team_id}/details`, "PATCH", {
                        description: String(input.description ?? ""), lead_id: input.lead || null
                      });
                    }}>
                      <label>Description<textarea name="description" maxLength={1000} defaultValue={team.description} /></label>
                      <label>Team lead<select key={`${candidatePage}-${candidateQuery}-${candidateLoading}`} name="lead" defaultValue={team.lead_id ?? ""}>
                        <option value="">No lead assigned</option>
                        {team.lead_id && !directory.some(m => m.membership_id === team.lead_id) && <option value={team.lead_id}>Current lead</option>}
                        {directory.filter(m => team.membership_ids.includes(m.membership_id)).map(m => <option key={m.membership_id} value={m.membership_id}>{m.display_name || m.email}</option>)}
                      </select></label>
                      <button className="button" disabled={disabled || candidateLoading || !!candidateError}>Save team details</button>
                    </form>
                    <ul className="ow-list">
                      {team.membership_ids.map(id => (
                        <li key={id}>
                          <span>{directory.find(member => member.membership_id === id)?.email ?? "Member details unavailable"}</span>
                          <button
                            className="button"
                            disabled={disabled}
                            onClick={() => void mutate(
                              `teams/${team.team_id}/members/${id}`,
                              "DELETE"
                            )}
                          >
                            Detach
                          </button>
                        </li>
                      ))}
                    </ul>
                  </article>
                ))}
              </>
            )}

            {view === "invitations" && canManageMembers && (
              <>
                {canManageRoles && (
                  <form
                    className="ow-panel ow-inline"
                    onSubmit={event => {
                      const input = values(event);

                      void mutate("invitations", "POST", {
                        email: input.email,
                        role_name: input.role,
                      });
                    }}
                  >
                    <label>
                      Recipient email
                      <input name="email" type="email" required maxLength={254} />
                    </label>

                    <label>
                      Initial role
                      <select name="role" defaultValue="SOC L1 Analyst">
                        {roles.map(role => <option key={role}>{role}</option>)}
                      </select>
                    </label>

                    <button className="button primary" disabled={disabled}>
                      Send invitation
                    </button>
                  </form>
                )}

                {!invitations.length && <p>No invitations on this page.</p>}

                {invitations.map(invitation => (
                  <article className="ow-panel" key={invitation.invitation_id}>
                    <div className="ow-section-header">
                      <div>
                        <h3>{invitation.email}</h3>
                        <p>{invitation.role_name}</p>
                      </div>
                      <Status value={invitation.status} />
                    </div>

                    <p>
                      Created {date(invitation.created_at)}
                      {" · "}
                      Expires {date(invitation.expires_at)}
                    </p>

                    {["pending", "expired"].includes(invitation.status) && (
                      <button
                        className="button ow-danger"
                        disabled={disabled}
                        onClick={() => void mutate(
                          `invitations/${invitation.invitation_id}`,
                          "DELETE",
                          undefined,
                          "Revoke this invitation?"
                        )}
                      >
                        Revoke invitation
                      </button>
                    )}
                  </article>
                ))}
              </>
            )}

            {view === "roles" && canManageRoles && roleCatalog && <section className="ow-panel"><h3>Role permission matrix</h3><p>Read-only policy catalog. Member assignments are managed in Members.</p><div className="ow-matrix"><table><thead><tr><th>Permission</th>{roleCatalog.roles.map(r => <th key={r.name}>{r.name}<small>{r.member_count} active memberships</small></th>)}</tr></thead><tbody>{roleCatalog.permissions.map(permission => <tr key={permission.code}><th scope="row" title={permission.description}>{permission.code}{roleCatalog.privileged.includes(permission.code) && <small>Privileged · MFA</small>}</th>{roleCatalog.roles.map(r => <td key={r.name}>{r.grants.includes(permission.code) ? "Granted" : "—"}</td>)}</tr>)}</tbody></table></div></section>}
            {(view === "members" || view === "teams" || view === "invitations") && (
              <div className="ow-pagination">
                <button
                  className="button"
                  disabled={disabled || offset === 0}
                  onClick={() => setOffset(Math.max(0, offset - PAGE_SIZE))}
                >
                  Previous
                </button>
                <span>Page {Math.floor(offset / PAGE_SIZE) + 1}</span>
                <button
                  className="button"
                  disabled={disabled || count < PAGE_SIZE}
                  onClick={() => setOffset(offset + PAGE_SIZE)}
                >
                  Next
                </button>
              </div>
            )}
          </>
        )}
      </section>
    </div>
  );
}
