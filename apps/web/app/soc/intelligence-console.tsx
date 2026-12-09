"use client";

import { useEffect, useRef, useState, type FormEvent } from "react";
import { organizationRequest, RequestError, type Access } from "../../lib/organizations";
import { socRequest, type IntelligenceAction, type IntelligenceView, type TelemetryEvent } from "../../lib/soc";
import { formatDisplayName } from "../../lib/display-names";

type Indicator = { id: string; kind: string; value: string; provenance: string; confidence: string; note: string; status: string; created_at: string; retired_at: string | null };
type Observation = { id: string; indicator_id: string; event_id: string; rationale: string; created_at: string };
type Technique = { id: string; name: string; tactics: string };
type Assessment = { id: string; event_id: string; technique_id: string; confidence: string; rationale: string; created_at: string };
type Page<T> = { items: T[]; has_more: boolean };
type Pending = { action: IntelligenceAction; payload: Record<string, unknown>; label: string };
const PAGE = 50;
const uuid = "[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}";
const time = (value: string) => new Date(value).toLocaleString();
function has(access: Access | null, ...permissions: string[]) {
  return !!access && (!access.privileged || (access.mfa_enrolled && access.factor_level === "mfa"))
    && permissions.every(p => access.permissions.includes(p));
}
function Confidence() {
  return <label>Analyst confidence<select name="confidence" defaultValue="low"><option value="low">Low</option><option value="medium">Medium</option><option value="high">High</option></select></label>;
}
function EventField({ events }: { events: TelemetryEvent[] }) {
  return <label>Recorded event ID<input name="event_id" list="intel-events" pattern={uuid} required placeholder="Select or paste an event UUID"/><datalist id="intel-events">{events.map(e => <option key={e.id} value={e.id}>{e.source} / {e.category} / {e.severity}</option>)}</datalist><small>Suggestions: latest {events.length} authorized events. Older event IDs may be pasted.</small></label>;
}
function Pager({ offset, more, setOffset, busy }: { offset: number; more: boolean; setOffset: (v: number) => void; busy: boolean }) {
  return <div className="nx-toolbar"><button className="button" disabled={busy || offset === 0} onClick={() => setOffset(Math.max(0, offset - PAGE))}>Previous</button><span>Page {offset / PAGE + 1}</span><button className="button" disabled={busy || !more || offset >= 10000} onClick={() => setOffset(offset + PAGE)}>Next</button></div>;
}

export function IntelligenceConsole({ tenant, view }: { tenant: string; view: IntelligenceView }) {
  const [access, setAccess] = useState<Access | null>(null);
  const [indicators, setIndicators] = useState<Page<Indicator> | null>(null);
  const [observations, setObservations] = useState<Page<Observation> | null>(null);
  const [techniques, setTechniques] = useState<Technique[]>([]);
  const [assessments, setAssessments] = useState<Page<Assessment> | null>(null);
  const [events, setEvents] = useState<TelemetryEvent[]>([]);
  const [offset, setOffset] = useState(0);
  const [linkOffset, setLinkOffset] = useState(0);
  const [revision, setRevision] = useState(0);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [filter, setFilter] = useState("");
  const [pending, setPending] = useState<Pending | null>(null);
  const mounted = useRef(false);
  const lock = useRef(false);
  useEffect(() => { mounted.current = true; return () => { mounted.current = false; }; }, []);
  useEffect(() => {
    let active = true;
    const controller = new AbortController();
    const signal = controller.signal;
    setLoading(true); setAccess(null); setIndicators(null); setObservations(null);
    setTechniques([]); setAssessments(null); setEvents([]); setPending(null); setError("");
    (async () => {
      const a = await organizationRequest<Access>(`${tenant}/access`);
      if (!active) return;
      setAccess(a);
      if (!has(a, view === "intelligence" ? "intelligence.read" : "attack.read")) return;
      if (view === "intelligence") {
        const result = await socRequest<Page<Indicator>>(tenant, "indicators", { offset, signal });
        if (active) setIndicators(result);
        if (has(a, "events.read")) {
          const links = await socRequest<Page<Observation>>(tenant, "indicator-observations", { offset: linkOffset, signal });
          if (active) setObservations(links);
        }
      } else {
        const catalog = await socRequest<{ techniques: Technique[] }>(tenant, "attack-catalog", { signal });
        if (active) setTechniques(catalog.techniques);
        if (has(a, "events.read")) {
          const rows = await socRequest<Page<Assessment>>(tenant, "attack-assessments", { offset, signal });
          if (active) setAssessments(rows);
        }
      }
      if (has(a, "intelligence.manage", "events.read")) {
        const recent = await socRequest<{ events: TelemetryEvent[] }>(tenant, "events", { offset: 0, signal });
        if (active) setEvents(recent.events);
      }
    })().catch(failure => {
      if (!active) return;
      if (failure instanceof RequestError && failure.status === 401) location.replace("/sign-in");
      else setError(failure instanceof Error ? failure.message : "Request failed");
    }).finally(() => { if (active) setLoading(false); });
    return () => { active = false; controller.abort(); };
  }, [tenant, view, offset, linkOffset, revision]);

  const canRead = has(access, view === "intelligence" ? "intelligence.read" : "attack.read");
  const canManage = canRead && has(access, "intelligence.manage");
  const canLink = canManage && has(access, "events.read");
  const refresh = () => setRevision(v => v + 1);
  function propose(event: FormEvent<HTMLFormElement>, action: IntelligenceAction, label: string) {
    event.preventDefault();
    setPending({ action, label, payload: Object.fromEntries(new FormData(event.currentTarget)) });
  }
  async function commit() {
    if (!pending || lock.current) return;
    lock.current = true; setBusy(true); setError(""); setMessage("");
    try {
      await socRequest(tenant, pending.action, { payload: pending.payload });
      if (!mounted.current) return;
      setMessage(`${pending.label} saved to this organization.`);
      setPending(null); setOffset(0); setLinkOffset(0); refresh();
    } catch (failure) {
      if (mounted.current) {
        if (failure instanceof RequestError && failure.status === 401) location.replace("/sign-in");
        else setError(failure instanceof Error ? failure.message : "Request failed");
      }
    } finally { lock.current = false; if (mounted.current) setBusy(false); }
  }
  const blocked = loading || busy || !!pending;
  const visible = indicators?.items.filter(i => [i.kind, i.value, i.provenance, i.status, i.confidence].join(" ").toLowerCase().includes(filter.trim().toLowerCase())) ?? [];
  return <div className="r6-console intel-console">
    <div className="nx-toolbar r5-toolbar"><div className="r5-scope"><span className="mono mission-kicker">TENANT SCOPE</span><strong>{formatDisplayName(access?.organization.display_name || access?.organization.slug, "Checking access")}</strong></div><span className="r5-chip">{access?.factor_level === "mfa" ? "MFA verified" : "Session access"}</span><button className="button" disabled={blocked} onClick={refresh}>Refresh data</button></div>
    {error && <p className="nx-error" role="alert">{error}</p>}
    {message && <p className="r5-message" role="status">{message}</p>}
    {pending && <section className="nx-panel r6-confirm" aria-label="Confirm intelligence record"><h2>Confirm: {pending.label}</h2><p>This records an analyst decision, not a verified threat or an external action. It will be audited.</p><div className="r5-actions"><button className="button primary" disabled={busy} onClick={() => void commit()}>{busy ? "Saving…" : "Confirm"}</button><button className="button" disabled={busy} onClick={() => setPending(null)}>Cancel</button></div></section>}
    {loading ? <div className="nx-panel" role="status">Loading authorized intelligence…</div> : !canRead ? <section className="nx-panel mission-empty"><h2>{access ? "Access restricted" : "Access unavailable"}</h2><p>{access ? "Your role does not grant this intelligence capability. No protected records were requested." : "Refresh to verify access."}</p></section> : view === "intelligence" ? <>
      <section className="nx-panel intel-hero"><span className="mono mission-kicker">INTELLIGENCE / LOCAL REGISTRY</span><h2>Indicators of interest</h2><p>Record IP addresses, ASCII domains and SHA-256 digests with provenance and confidence. Values are inert text: no DNS resolution, external lookup or automatic blocking is performed.</p></section>
      {canManage && <details className="nx-panel intel-form"><summary>+ Register indicator</summary><form className="console-form" onSubmit={e => propose(e, "indicator-create", "Register indicator")}><fieldset disabled={blocked}><label>Type<select name="kind"><option value="ip">IP address</option><option value="domain">Domain</option><option value="sha256">SHA-256</option></select></label><label>Value<input name="value" maxLength={253} required autoComplete="off"/></label><label>Provenance<input name="provenance" maxLength={160} required placeholder="Authorized source or lab reference"/></label><Confidence/><label>Context<textarea name="note" maxLength={500}/></label><button className="button primary">Review registration</button></fieldset></form></details>}
      <section className="nx-panel"><h2>Indicator catalog</h2><p className="mission-note">Search the loaded page. Retired records remain visible for historical review.</p><label className="intel-search">Filter this page<input value={filter} onChange={e => setFilter(e.target.value)} placeholder="Value, type, confidence or status"/></label>
      {indicators ? <><div className="intel-records">{visible.map(i => <article key={i.id} className="intel-record"><div className="intel-record-heading"><strong className="mono">{i.value}</strong><span className="r5-chip">{i.status}</span></div><p>{i.kind} · {i.confidence} confidence · {time(i.created_at)}</p><p>Provenance: {i.provenance}</p>{i.note && <p>{i.note}</p>}<small>ID: <span className="mono">{i.id}</span></small>{i.retired_at && <small>Retired: {time(i.retired_at)}</small>}{canManage && i.status === "active" && <button className="button" disabled={blocked} onClick={() => setPending({ action: "indicator-retire", payload: { id: i.id }, label: "Retire indicator" })}>Retire</button>}</article>)}</div>{!visible.length && <p>No indicators on this page match the filter.</p>}<Pager offset={offset} more={indicators.has_more} setOffset={setOffset} busy={blocked}/></> : <p>Catalog unavailable.</p>}</section>
      {canLink && <details className="nx-panel intel-form"><summary>+ Link an indicator to a recorded event</summary><form className="console-form" onSubmit={e => propose(e, "indicator-link", "Record indicator association")}><fieldset disabled={blocked}><label>Active indicator ID<input name="indicator_id" list="intel-indicators" pattern={uuid} required/><datalist id="intel-indicators">{indicators?.items.filter(i => i.status === "active").map(i => <option key={i.id} value={i.id}>{i.value}</option>)}</datalist></label><EventField events={events}/><label>Analyst rationale<textarea name="rationale" required maxLength={500}/></label><button className="button primary">Review association</button></fieldset></form></details>}
      {observations && <section className="nx-panel"><h2>Recorded indicator associations</h2><p className="mission-note">Analyst-authored links, not automated IOC matches.</p><div className="intel-records">{observations.items.map(i => <article key={i.id} className="intel-record"><strong>Indicator association</strong><small>Indicator: {i.indicator_id}</small><small>Event: {i.event_id}</small><p>{i.rationale}</p><small>{time(i.created_at)}</small></article>)}</div>{!observations.items.length && <p>No associations recorded.</p>}<Pager offset={linkOffset} more={observations.has_more} setOffset={setLinkOffset} busy={blocked}/></section>}
    </> : <>
      <section className="nx-panel intel-hero"><span className="mono mission-kicker">ATT&amp;CK / ANALYST ASSESSMENT</span><h2>Behavioral hypotheses</h2><p>Six curated Enterprise ATT&amp;CK technique references. This is not the complete or live-synchronized MITRE catalog. Event assessments require an explicit rationale and are not automatic attribution.</p><a href="https://attack.mitre.org/" target="_blank" rel="noreferrer">Official MITRE ATT&amp;CK reference ↗</a></section>
      <section className="nx-panel"><h2>Technique reference</h2><div className="intel-records">{techniques.map(t => <article key={t.id} className="intel-record"><span className="mono mission-kicker">{t.id}</span><strong>{t.name}</strong><p>{t.tactics}</p><a href={`https://attack.mitre.org/techniques/${t.id}/`} target="_blank" rel="noreferrer">Reference ↗</a></article>)}</div>{!techniques.length && <p>Reference unavailable.</p>}</section>
      {canLink && <details className="nx-panel intel-form"><summary>+ Assess a recorded event</summary><form className="console-form" onSubmit={e => propose(e, "attack-assess", "Record technique hypothesis")}><fieldset disabled={blocked || !techniques.length}><EventField events={events}/><label>Technique<select name="technique_id" required>{techniques.map(t => <option key={t.id} value={t.id}>{t.id} — {t.name}</option>)}</select></label><Confidence/><label>Evidence-based rationale<textarea name="rationale" maxLength={500} required/></label><button className="button primary">Review assessment</button></fieldset></form></details>}
      {assessments && <section className="nx-panel"><h2>Recorded assessments</h2><div className="intel-records">{assessments.items.map(i => <article key={i.id} className="intel-record"><strong>{i.technique_id} · {i.confidence} confidence</strong><small>Event: {i.event_id}</small><p>{i.rationale}</p><small>{time(i.created_at)}</small></article>)}</div>{!assessments.items.length && <p>No assessments recorded.</p>}<Pager offset={offset} more={assessments.has_more} setOffset={setOffset} busy={blocked}/></section>}
    </>}
  </div>;
}
