"use client";

import { useEffect, useRef, useState, type FormEvent } from "react";
import { organizationRequest, RequestError, type Access } from "../../lib/organizations";
import { socRequest, type MissionSummary, type TelemetryEvent, type Severity, type EventCategory, type OperationalView, type OperationsSummary } from "../../lib/soc";
import { formatDisplayName } from "../../lib/display-names";
import { CATEGORIES, SEVERITIES, PAGE_SIZE, filterEvents, receivedBuckets, sourceTopology, type EventFilters } from "../../lib/telemetry-view";

import { LogicalGlobe } from "./logical-globe";

export type OperationsView = "mission" | "telemetry";
const describe = (error: unknown) => error instanceof Error ? error.message : "Request failed";
const colors: Record<Severity, string> = {critical: "var(--critical)", high: "var(--high)", medium: "var(--medium)", low: "var(--low)", info: "var(--info)"};
const emptyFilters: EventFilters = { query: "", severity: "", category: "" };
const formatTime = (value: string | number) => new Date(value).toLocaleString();
const number = (value: number) => value.toLocaleString();

export function TenantConsole({ tenant, view, onNavigate }: { tenant: string; view: OperationsView; onNavigate?: (view: OperationsView | OperationalView) => void }) {
  const [access, setAccess] = useState<Access | null>(null);
  const [summary, setSummary] = useState<MissionSummary | null>(null);
  const [operations, setOperations] = useState<OperationsSummary | null>(null);
  const [events, setEvents] = useState<TelemetryEvent[] | null>(null);
  const [snapshot, setSnapshot] = useState<number | null>(null);
  const [offset, setOffset] = useState(0);
  const [more, setMore] = useState(false);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [version, setVersion] = useState(0);
  const [filters, setFilters] = useState<EventFilters>(emptyFilters);
  const [selectedId, setSelectedId] = useState("");
  const [intakeOpen, setIntakeOpen] = useState(false);
  const lock = useRef(false);
  const eventKey = useRef<string | null>(null);

  useEffect(() => {
    let active = true;
    const controller = new AbortController();
    setLoading(true);
    setError("");
    setAccess(null);
    setSummary(null);
    setOperations(null);
    setEvents(null);
    setSnapshot(null);
    setMore(false);
    setSelectedId("");
    (async () => {
      const next = await organizationRequest<Access>(`${tenant}/access`);
      if (!active) return;
      setAccess(next);
      if (view === "mission" && (next.permissions.includes("alerts.read") || next.permissions.includes("incidents.read"))) {
        try {
          const result = await socRequest<OperationsSummary>(tenant, "operations-summary", {signal: controller.signal});
          if (active) setOperations(result);
        } catch (failure) {
          if (active) setError(describe(failure));
        }
      }
      if (!active || !next.permissions.includes("events.read")) return;
      if (view === "mission") {
        const [totals, recent] = await Promise.all([
          socRequest<MissionSummary>(tenant, "summary", { signal: controller.signal }),
          socRequest<{ events: TelemetryEvent[]; has_more: boolean }>(tenant, "events", { offset: 0, signal: controller.signal }),
        ]);
        if (active) {
          setSummary(totals);
          setEvents(recent.events);
          setMore(recent.has_more);
          setSnapshot(Date.now());
        }
      } else {
        const page = await socRequest<{ events: TelemetryEvent[]; has_more: boolean }>(tenant, "events", { offset, signal: controller.signal });
        if (active) {
          setEvents(page.events);
          setMore(page.has_more);
          setSnapshot(Date.now());
        }
      }
    })().catch(failure => {
      if (!active) return;
      if (failure instanceof RequestError && failure.status === 401) location.replace("/sign-in");
      else setError(describe(failure));
    }).finally(() => { if (active) setLoading(false); });
    return () => { active = false; controller.abort(); };
  }, [tenant, view, offset, version]);

  const canRead = access?.permissions.includes("events.read") === true;
  const canIngest = access?.permissions.includes("integrations.manage") === true && access.mfa_enrolled && access.factor_level === "mfa";
  const refresh = () => setVersion(value => value + 1);

  async function ingest(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (lock.current || !canIngest) return;
    lock.current = true;
    setBusy(true);
    setError("");
    setMessage("");
    const form = event.currentTarget;
    const data = new FormData(form);
    try {
      eventKey.current ??= crypto.randomUUID();
      const result = await socRequest<{ accepted: boolean; duplicate: boolean }>(tenant, "events", {
        payload: {
          event_key: eventKey.current, source: String(data.get("source")), category: String(data.get("category")),
          severity: String(data.get("severity")), occurred_at: new Date(String(data.get("occurred"))).toISOString(),
        },
      });
      setMessage(result.duplicate ? "Event identifier already received; no duplicate inserted." : "Telemetry metadata accepted.");
      eventKey.current = null;
      form.reset();
      setIntakeOpen(false);
      setOffset(0);
      refresh();
    } catch (failure) {
      if (failure instanceof RequestError && failure.status === 401) location.replace("/sign-in");
      else setError(describe(failure));
    } finally { lock.current = false; setBusy(false); }
  }

  const filtered = filterEvents(events ?? [], filters);
  const selected = filtered.find(event => event.id === selectedId);
  const changeFilters = (next: EventFilters) => { setFilters(next); setSelectedId(""); };
  const pageLabel = view === "mission" ? "Latest 50 received records" : `Page ${offset / PAGE_SIZE + 1} · up to ${PAGE_SIZE} records`;

  return <>
    <div className="nx-toolbar r5-toolbar">
      <div className="r5-scope"><span className="mono mission-kicker">TENANT SCOPE</span><strong>{formatDisplayName(access?.organization.display_name || access?.organization.slug, "Checking access")}</strong></div>
      <span className="r5-chip">{access?.factor_level === "mfa" ? "MFA verified" : access ? "Session access" : "Checking session"}</span>
      {snapshot !== null && <span className="r5-timestamp">Retrieved {formatTime(snapshot)}</span>}
      <button className="button" disabled={loading || busy} onClick={refresh}>{loading ? "Refreshing…" : "Refresh data"}</button>
    </div>
    {error && <p role="alert" className="nx-error">{error}</p>}
    {message && <p role="status" className="r5-message">{message}</p>}
    {loading && <div className="nx-panel r5-loading" role="status">Loading authorized data…</div>}
    {!loading && !access && <div className="nx-panel"><h2>Access unavailable</h2><p>Refresh to check the organization session again. No operational data is displayed.</p></div>}
    {!loading && access && <>
      {view === "mission" && <>
        <section className="r7-mission-banner">
          <div className="r7-mission-copy"><span className="mono mission-kicker">NOCTYRAX / OPERATIONS</span><h2>Signal to decision.</h2><p>Review authorized telemetry, prioritize alerts and build an evidence-led investigation.</p><div className="r5-actions">{access.permissions.includes("alerts.read") && onNavigate && <button className="button primary" onClick={()=>onNavigate("alerts")}>Review alerts</button>}{access.permissions.includes("incidents.read") && onNavigate && <button className="button" onClick={()=>onNavigate("incidents")}>Investigate cases</button>}</div></div>
          <div className="r7-mission-mark" aria-hidden="true"><svg viewBox="0 0 280 160"><g fill="none" stroke="currentColor"><circle cx="140" cy="80" r="56" opacity=".5"/><ellipse cx="140" cy="80" rx="24" ry="56" opacity=".5"/><ellipse cx="140" cy="80" rx="56" ry="20" opacity=".5"/><ellipse cx="140" cy="80" rx="110" ry="28" transform="rotate(-22 140 80)" opacity=".65"/><circle cx="140" cy="80" r="68" strokeDasharray="2 7" opacity=".45"/><path d="M140 8V152M68 80H212" opacity=".22"/></g><path d="M130 98V62L150 98V62" fill="none" stroke="currentColor" strokeWidth="5" strokeLinecap="round"/></svg></div>
        </section>
        <div className="nx-metrics mission-metrics r5-metrics">
          <Metric label={`Received events / ${summary?.window_hours ?? 24}h`} value={summary ? number(summary.received) : canRead ? "Unavailable" : "Restricted"} note={summary ? "Server aggregate · received time" : canRead ? "Request did not return data" : "Requires events.read"} />
          <Metric label="Critical / high reported" value={summary ? number(summary.severity.filter(item => item.severity === "critical" || item.severity === "high").reduce((total, item) => total + item.count, 0)) : canRead ? "Unavailable" : "Restricted"} note="Reported severity, not verified threats" />
          <Metric label="Recent sources" value={events ? number(new Set(events.map(event => event.source)).size) : canRead ? "Unavailable" : "Restricted"} note="Distinct sources in latest 50 records" />
        </div>
        <div className="nx-metrics mission-metrics r5-metrics">
          <Metric label="Alerts awaiting review" value={operations?.alerts ? number(operations.alerts.open) : access.permissions.includes("alerts.read") ? "Unavailable" : "Restricted"} note={operations?.alerts ? `${number(operations.alerts.total)} total persisted alerts` : "Requires alerts.read"} />
          <Metric label="Open incident cases" value={operations?.incidents ? number(operations.incidents.open) : access.permissions.includes("incidents.read") ? "Unavailable" : "Restricted"} note={operations?.incidents ? `${number(operations.incidents.total)} total persisted cases` : "Requires incidents.read"} />
        </div>
        {summary && events && snapshot !== null ? <>
          <div className="r5-visual-grid">
            <article className="nx-panel r5-panel">
              <PanelHeading kicker="SERVER AGGREGATE" title="Severity distribution" detail={`Last ${summary.window_hours} hours`} />
              <SeverityVolume summary={summary} />
              <p className="mission-note">Severity is reported by the submitting integration, not independently verified.</p>
            </article>
            <article className="nx-panel r5-panel">
              <PanelHeading kicker="BOUNDED RECORD SAMPLE" title="Received-time activity" detail="Latest 50 records" />
              <ActivityChart events={events} snapshot={snapshot} />
              <p className="mission-note">Two-hour buckets over the preceding 24 hours, using only the retrieved page. Not a complete event-rate chart.</p>
            </article>
          </div>
          <article className="nx-panel r5-panel">
            <PanelHeading kicker="OBSERVED METADATA ASSOCIATIONS" title="Logical source globe" detail="Latest 50 records" />
            <Topology events={events} />
            <p className="mission-note">Connections represent submitted source/category pairs. Positions are illustrative, not geographic. No network links, asset identities or attack paths are inferred.</p>
          </article>
        </> : <article className="nx-panel r5-panel">
          <PanelHeading kicker="AUTHORIZED DATA" title="Operational visibility" detail={canRead ? "Unavailable" : "Restricted"} />
          <div className="mission-empty"><span className="mission-empty-icon" aria-hidden="true">◇</span><h3>{canRead ? "Telemetry could not be loaded" : "Telemetry access restricted"}</h3><p>{canRead ? "Retry the data request. Missing data is not reported as zero." : "Your current organization role does not grant events.read. An authorized administrator can assign an appropriate operational role if required."}</p></div>
          <div className="r5-actions">{onNavigate && <button className="button primary" onClick={() => onNavigate("telemetry")}>Open telemetry</button>}<a className="button" href="/demo">Explore synthetic demo ↗</a></div>
        </article>}
        <article className="nx-panel r5-panel">
          <PanelHeading kicker="CAPABILITY STATUS" title="Operational services" detail="Current implementation" />
          <div className="r5-capabilities">
            <Capability name="Metadata intake" state={canIngest ? "Authorized" : "Restricted"} note="Requires integrations.manage and MFA." />
            <Capability name="Telemetry read" state={canRead ? events ? "Available" : "Unavailable" : "Restricted"} note="Requires events.read." />
            <Capability name="Alert detection" state="Rule-based" note="High and critical reported events generate review alerts." />
            <Capability name="Incident cases" state={access.permissions.includes("incidents.read") ? "Authorized" : "Restricted"} note="Escalated alerts can become persistent cases." />
          </div>
          {onNavigate && <div className="r5-actions">
            {canRead && <button className="button" onClick={() => onNavigate("telemetry")}>Telemetry explorer</button>}
            {access.permissions.includes("alerts.read") && <button className="button primary" onClick={() => onNavigate("alerts")}>Open alert queue</button>}
            {access.permissions.includes("incidents.read") && <button className="button" onClick={() => onNavigate("incidents")}>Investigations</button>}
          </div>}
        </article>
      </>}
      {view === "telemetry" && <article className="nx-panel r5-panel">
        <PanelHeading kicker="AUTHORIZED INTAKE" title="Submit event metadata" detail={canIngest ? "Authorized" : "Restricted"} />
        <p>Only submit authorized metadata. Do not enter credentials, personal identifiers, raw logs or secrets.</p>
        {canIngest ? <>
          <button className="button primary r5-open" disabled={busy} aria-expanded={intakeOpen} onClick={() => { setIntakeOpen(open => !open); eventKey.current = null; }}>{intakeOpen ? "Cancel intake" : "+ Submit metadata"}</button>
          {intakeOpen && <form className="nx-form" onSubmit={ingest} onChange={() => { if (!busy) eventKey.current = null; }}>
            <fieldset disabled={busy}>
              <label>Source identifier<input name="source" required maxLength={80} pattern="[A-Za-z0-9_.\\-]+" /></label>
              <label>Category<select name="category">{CATEGORIES.map(category => <option key={category}>{category}</option>)}</select></label>
              <label>Reported severity<select name="severity">{SEVERITIES.map(severity => <option key={severity}>{severity}</option>)}</select></label>
              <label>Occurrence time (local time)<input type="datetime-local" name="occurred" required /></label>
              <button className="button primary" type="submit">{busy ? "Submitting…" : "Submit metadata"}</button>
            </fieldset>
          </form>}
        </> : <p>Intake requires integrations.manage and an MFA-verified session.</p>}
      </article>}
      {events !== null && canRead && <article className="nx-panel r5-panel">
        <PanelHeading kicker="AUTHORIZED RECORDS" title={view === "mission" ? "Recent telemetry" : "Telemetry explorer"} detail={pageLabel} />
        <div className="r5-filters">
          <label>Search current page<input type="search" value={filters.query} onChange={event => changeFilters({ ...filters, query: event.target.value })} placeholder="Source, category or event ID" maxLength={100} /></label>
          <label>Severity<select value={filters.severity} onChange={event => changeFilters({ ...filters, severity: event.target.value as Severity | "" })}><option value="">All severities</option>{SEVERITIES.map(severity => <option key={severity}>{severity}</option>)}</select></label>
          <label>Category<select value={filters.category} onChange={event => changeFilters({ ...filters, category: event.target.value as EventCategory | "" })}><option value="">All categories</option>{CATEGORIES.map(category => <option key={category}>{category}</option>)}</select></label>
          <button className="button" onClick={() => changeFilters(emptyFilters)}>Clear</button>
        </div>
        <p role="status" className="mission-note">{filtered.length} matching / {events.length} retrieved records. Filters apply to this page only.</p>
        {filtered.length ? <div className="nx-table r5-table"><table><thead><tr><th scope="col">Source</th><th scope="col">Category</th><th scope="col">Reported severity</th><th scope="col">Received (local)</th><th scope="col">Details</th></tr></thead><tbody>
          {filtered.map(event => <tr key={event.id} data-selected={event.id === selectedId}><td>{event.source}</td><td>{event.category}</td><td><SeverityTag severity={event.severity} /></td><td><time dateTime={event.received_at}>{formatTime(event.received_at)}</time></td><td><button className="button" aria-expanded={event.id === selectedId} onClick={() => setSelectedId(id => id === event.id ? "" : event.id)}>{event.id === selectedId ? "Close" : "Inspect"}</button></td></tr>)}
        </tbody></table></div> : <p className="r5-no-records">{events.length ? "No matching records on this page." : "No telemetry records returned on this page."}</p>}
        {selected && <section className="r5-inspector" aria-label="Selected event details"><div className="mission-panel-heading"><h3>Event details</h3><button className="button" onClick={() => setSelectedId("")}>Close details</button></div><dl><dt>Event ID</dt><dd>{selected.id}</dd><dt>Source</dt><dd>{selected.source}</dd><dt>Category</dt><dd>{selected.category}</dd><dt>Reported severity</dt><dd><SeverityTag severity={selected.severity} /></dd><dt>Occurred</dt><dd>{formatTime(selected.occurred_at)}</dd><dt>Received</dt><dd>{formatTime(selected.received_at)}</dd></dl></section>}
        {view === "telemetry" ? <div className="nx-toolbar"><button className="button" disabled={offset === 0 || busy} onClick={() => setOffset(value => Math.max(0, value - PAGE_SIZE))}>Previous</button><span>Page {offset / PAGE_SIZE + 1}</span><button className="button" disabled={!more || offset >= 10000 || busy} onClick={() => setOffset(value => value + PAGE_SIZE)}>Next</button></div> : more && onNavigate && <button className="button r5-open" onClick={() => onNavigate("telemetry")}>Browse more records</button>}
      </article>}
      {view === "telemetry" && events === null && <article className="nx-panel"><h2>{canRead ? "Telemetry unavailable" : "Telemetry access restricted"}</h2><p>{canRead ? "Refresh to retry the request." : "Your role does not have events.read permission."}</p></article>}
    </>}
  </>;
}

function Metric({ label, value, note }: { label: string; value: string; note: string }) {
  return <article><span>{label}</span><strong>{value}</strong><small>{note}</small></article>;
}
function PanelHeading({ kicker, title, detail }: { kicker: string; title: string; detail: string }) {
  return <div className="mission-panel-heading"><div><span className="mono mission-kicker">{kicker}</span><h2>{title}</h2></div><span className="mission-state">{detail}</span></div>;
}
function Capability({ name, state, note }: { name: string; state: string; note: string }) {
  return <div><span>{name}</span><strong>{state}</strong><small>{note}</small></div>;
}
function SeverityTag({ severity }: { severity: Severity }) {
  return <span className="r5-severity" style={{ color: colors[severity] }}><i aria-hidden="true" />{severity}</span>;
}

function SeverityVolume({ summary }: { summary: MissionSummary }) {
  const rows = SEVERITIES.map(severity => ({ severity, count: summary.severity.find(item => item.severity === severity)?.count ?? 0 }));
  const maximum = Math.max(1, ...rows.map(row => row.count));
  return <div className="mission-volume">
    <svg viewBox="0 0 420 235" role="img" aria-label={`Reported severity counts: ${rows.map(row => `${row.severity} ${row.count}`).join(", ")}`}>
      {[0, .25, .5, .75, 1].map(fraction => <path key={fraction} d={`M22 ${185 - 140 * fraction} H398`} stroke="var(--line)" strokeDasharray="3 5" fill="none" />)}
      {rows.map((row, i) => {
        const x = 32 + i * 76, y = 185, h = 140 * row.count / maximum, width = 42, depth = 11, top = y - h, color = colors[row.severity];
        return <g key={row.severity}>
          {row.count > 0 ? <>
            <path d={`M${x} ${top} l${depth} -${depth} h${width} l-${depth} ${depth}Z`} fill={color} opacity=".95" />
            <path d={`M${x + width} ${top} l${depth} -${depth} v${h} l-${depth} ${depth}Z`} fill={color} opacity=".55" />
            <rect x={x} y={top} width={width} height={h} fill={color} opacity=".78" />
          </> : <path d={`M${x} ${y} h${width}`} stroke={color} strokeWidth="2" />}
          <text x={x + width / 2} y={top - 17} textAnchor="middle" fill="var(--fg)" fontSize="12" fontWeight="600">{number(row.count)}</text>
          <text x={x + width / 2} y="211" textAnchor="middle" fill="var(--muted)" fontSize="11" style={{ textTransform: "capitalize" }}>{row.severity}</text>
        </g>;
      })}
    </svg>
    {summary.received === 0 && <p className="mission-note">No events received in this window.</p>}
    <div className="mission-counts">{rows.map(row => <div key={row.severity}><SeverityTag severity={row.severity} /><strong>{number(row.count)}</strong></div>)}</div>
  </div>;
}

function ActivityChart({ events, snapshot }: { events: TelemetryEvent[]; snapshot: number }) {
  const buckets = receivedBuckets(events, snapshot);
  const max = Math.max(1, ...buckets.map(bucket => bucket.count));
  const total = buckets.reduce((sum, bucket) => sum + bucket.count, 0);
  const [chosen, setChosen] = useState(11);
  const current = buckets[chosen];
  return <div className="r5-activity-chart">
    <div className="r5-chart-stat"><strong>{total}</strong><span>sampled records received in window</span></div>
    <svg viewBox="0 0 420 235" role="img" aria-label={`Sampled records in two-hour buckets: ${buckets.map(bucket => bucket.count).join(", ")}`}>
      {[0, .25, .5, .75, 1].map(fraction => <path key={fraction} d={`M18 ${185 - 140 * fraction} H402`} stroke="var(--line)" strokeDasharray="3 5" fill="none" />)}
      {buckets.map((bucket, i) => {
        const x = 22 + i * 32, h = 140 * bucket.count / max;
        return <g key={bucket.start} opacity={chosen === i ? 1 : .7}><title>{formatTime(bucket.start)} – {formatTime(bucket.end)}: {bucket.count}</title><rect x={x} y={185 - h} width="21" height={Math.max(h, 1)} rx="2" fill="var(--accent)" />{chosen === i && <rect x={x - 3} y="30" width="27" height="159" rx="4" fill="none" stroke="var(--accent)" strokeDasharray="3 4" />}</g>;
      })}
      <text x="22" y="211" fill="var(--muted)" fontSize="11">−24h</text><text x="210" y="211" textAnchor="middle" fill="var(--muted)" fontSize="11">−12h</text><text x="397" y="211" textAnchor="end" fill="var(--muted)" fontSize="11">Snapshot</text>
    </svg>
    <label className="r5-bucket-control">Inspect time bucket <input type="range" min={0} max={11} value={chosen} onChange={event => setChosen(Number(event.target.value))} /></label>
    <p className="r5-bucket-detail"><strong>{current.count} records</strong><span>{formatTime(current.start)} – {formatTime(current.end)}</span></p>
  </div>;
}

function Topology({ events }: { events: TelemetryEvent[] }) {
  const graph = sourceTopology(events);
  const [chosen, setChosen] = useState("");
  const active = graph.sources.find(source => source.name === chosen);
  const links = active ? graph.links.filter(link => link.source === active.name) : graph.links;
  if (!graph.sources.length) return <div className="r5-no-records">No received records to map. The topology will appear when authorized metadata is available.</div>;
  return <div className="r5-topology">
    <LogicalGlobe events={events} source={active?.name ?? ""}/>
    <label className="r5-source-control">Inspect source<select value={active?.name ?? ""} onChange={event => setChosen(event.target.value)}><option value="">All displayed sources</option>{graph.sources.map(source => <option key={source.name} value={source.name}>{source.name} ({source.count})</option>)}</select></label>
    <div className="r5-links">{links.map(link => <div key={`${link.source}:${link.category}`}><span>{link.source} → {link.category}</span><strong>{link.count}</strong></div>)}</div>
    {graph.omitted > 0 && <p className="mission-note">Showing the six most frequent sources in this sample; {graph.omitted} other sources omitted.</p>}
  </div>;
}
