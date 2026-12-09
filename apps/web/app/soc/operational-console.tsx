"use client";

import { useEffect, useRef, useState } from "react";
import { organizationRequest, RequestError, type Access } from "../../lib/organizations";
import { socRequest, type Investigation, type OperationalItem, type OperationalView, type SocAction } from "../../lib/soc";
import { formatDisplayName } from "../../lib/display-names";
import { investigationNodes, investigationEdges, projectGraph } from "../../lib/soc-graph";

import { fitInvestigation, initialOrbit } from "../../lib/orbit-scene";
import { OrbitViewport } from "./orbit-viewport";

type Rule = { code: string; severity: string; risk_score: number };
type Page = { items: OperationalItem[]; has_more: boolean };
type Pending = { action: SocAction; payload: Record<string, unknown>; label: string };
const required: Record<OperationalView, string[]> = {
  detection: [], alerts: ["alerts.read"], incidents: ["incidents.read"],
  evidence: ["evidence.read"], responses: ["incidents.read"], reports: ["reports.read"], audit: ["audit.read"],
};
const time = (value?: string | null) => value ? new Date(value).toLocaleString() : "—";
const short = (value?: string | null) => value ? value.slice(0, 8).toUpperCase() : "—";
const human = (value?: string) => value?.replaceAll("_", " ").replaceAll(".", " / ") ?? "—";
const errorText = (error: unknown) => error instanceof Error ? error.message : "Request failed";
function has(access: Access | null, ...permissions: string[]) {
  return !!access && (!access.privileged || (access.mfa_enrolled && access.factor_level === "mfa"))
    && permissions.every(permission => access.permissions.includes(permission));
}
function canView(access: Access, view: OperationalView) {
  if (!has(access, ...required[view])) return false;
  if (view === "detection") return has(access, "detection.read") || has(access, "integrations.manage");
  if (view === "responses") return ["automation.read", "automation.create", "automation.approve"].some(p => has(access, p));
  return true;
}
function label(item: OperationalItem, view: OperationalView) {
  if (view === "alerts") return item.rule_code ?? "Alert";
  if (view === "incidents") return `Case ${short(item.id)}`;
  if (view === "evidence") return `Snapshot ${short(item.id)}`;
  if (view === "responses") return human(item.kind);
  if (view === "reports") return `Report ${short(item.id)}`;
  return human(item.action);
}
function status(item: OperationalItem, view: OperationalView) {
  if (view === "evidence") return item.integrity_valid ? "Hash verified" : "Integrity mismatch";
  if (view === "reports") return "Saved snapshot";
  return human(item.state ?? item.outcome);
}

export function OperationalConsole({ tenant, view }: { tenant: string; view: OperationalView }) {
  const [access, setAccess] = useState<Access | null>(null);
  const [page, setPage] = useState<Page | null>(null);
  const [rules, setRules] = useState<Rule[]>([]);
  const [offset, setOffset] = useState(0);
  const [revision, setRevision] = useState(0);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [query, setQuery] = useState("");
  const [state, setState] = useState("");
  const [selected, setSelected] = useState("");
  const [pending, setPending] = useState<Pending | null>(null);
  const [graph, setGraph] = useState<Investigation | null>(null);
  const [graphError, setGraphError] = useState("");
  const [graphLoading, setGraphLoading] = useState(false);
  const [responseKind, setResponseKind] = useState("review_endpoint");
  const lock = useRef(false);
  const mounted = useRef(false);
  useEffect(() => { mounted.current = true; return () => { mounted.current = false; }; }, []);
  const handleError = (failure: unknown) => {
    if (failure instanceof RequestError && failure.status === 401) location.replace("/sign-in");
    else setError(errorText(failure));
  };
  useEffect(() => {
    let active = true;
    const controller = new AbortController();
    setLoading(true); setAccess(null); setPage(null); setRules([]); setSelected(""); setPending(null); setGraph(null); setError("");
    (async () => {
      const next = await organizationRequest<Access>(`${tenant}/access`);
      if (!active) return;
      setAccess(next);
      if (!canView(next, view)) return;
      if (view === "detection") {
        const result = await socRequest<{ rules: Rule[] }>(tenant, view, { signal: controller.signal });
        if (active) setRules(result.rules);
      } else {
        const result = await socRequest<Page>(tenant, view, { offset, signal: controller.signal });
        if (active) setPage(result);
      }
    })().catch(failure => { if (active) handleError(failure); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; controller.abort(); };
  }, [tenant, view, offset, revision]);

  const item = page?.items.find(row => row.id === selected);
  const canGraph = view === "incidents" && has(access, "incidents.read", "alerts.read", "events.read", "correlation.read");
  useEffect(() => {
    setGraph(null); setGraphError(""); setGraphLoading(false);
    if (!canGraph || !selected) return;
    let active = true;
    const controller = new AbortController();
    setGraphLoading(true);
    socRequest<Investigation>(tenant, "graph", { id: selected, signal: controller.signal })
      .then(result => { if (active) setGraph(result); })
      .catch(failure => { if (active) setGraphError(errorText(failure)); })
      .finally(() => { if (active) setGraphLoading(false); });
    return () => { active = false; controller.abort(); };
  }, [tenant, selected, canGraph]);

  const refresh = () => setRevision(value => value + 1);
  const propose = (action: SocAction, payload: Record<string, unknown>, text: string) => setPending({ action, payload, label: text });
  async function commit() {
    if (!pending || lock.current) return;
    lock.current = true; setBusy(true); setError(""); setMessage("");
    try {
      const result = await socRequest<{ generated?: number; id?: string; executed?: boolean }>(tenant, pending.action, { payload: pending.payload });
      if (!mounted.current) return;
      setMessage(pending.action === "backfill" ? `${result.generated ?? 0} review alerts generated in this batch.` :
        pending.action === "response-decide" ? "Decision recorded. No external action was executed." :
        `${pending.label} completed.`);
      setPending(null); setOffset(0); refresh();
    } catch (failure) { if (mounted.current) handleError(failure); }
    finally { lock.current = false; if (mounted.current) setBusy(false); }
  }

  const visible = page?.items.filter(row => {
    const haystack = [row.id, label(row, view), row.severity, row.state, row.outcome, row.incident_id, row.alert_id, row.event_id, row.source, row.category].join(" ").toLowerCase();
    return haystack.includes(query.trim().toLowerCase()) && (!state || status(row, view) === state);
  }) ?? [];
  const states = [...new Set(page?.items.map(row => status(row, view)) ?? [])];
  const canCapture = has(access, "evidence.upload", "incidents.read", "alerts.read", "events.read");
  const canRespond = has(access, "automation.create", "incidents.read");

  return <div className="r6-console">
    <div className="nx-toolbar r5-toolbar">
      <div className="r5-scope"><span className="mono mission-kicker">TENANT SCOPE</span><strong>{formatDisplayName(access?.organization.display_name || access?.organization.slug, "Checking access")}</strong></div>
      <span className="r5-chip">{access?.factor_level === "mfa" ? "MFA verified" : "Session access"}</span>
      <button className="button" disabled={busy || loading} onClick={refresh}>Refresh data</button>
    </div>
    {error && <p className="nx-error" role="alert">{error}</p>}
    {message && <p className="r5-message" role="status">{message}</p>}
    {pending && <section className="nx-panel r6-confirm" aria-label="Confirm operation">
      <h2>Confirm: {pending.label}</h2><p>{pending.action.startsWith("response") ? "This records a review request or decision only. It does not execute a command or change an external system." : "This operation will be persisted in the selected organization and recorded in its audit history."}</p>
      <div className="r5-actions"><button className="button primary" disabled={busy} onClick={() => void commit()}>{busy ? "Saving…" : "Confirm"}</button><button className="button" disabled={busy} onClick={() => setPending(null)}>Cancel</button></div>
    </section>}
    {loading ? <div className="nx-panel" role="status">Loading authorized records…</div> :
      !access ? <div className="nx-panel"><h2>Access unavailable</h2><p>Refresh to verify the session.</p></div> :
      !canView(access, view) ? <div className="nx-panel mission-empty"><span className="mission-empty-icon">◇</span><h2>Access restricted</h2><p>Your role or authentication level does not grant this capability. No records have been requested.</p></div> :
      view === "detection" ? <section className="nx-panel">
        <span className="mission-kicker mono">VERSIONED RULES / INGESTION</span><h2>Reported-severity detection</h2>
        <p>High and critical metadata events create one review alert per matching rule in the same transaction. Scores are fixed prioritization weights, not threat probabilities.</p>
        <div className="r6-rule-grid">{rules.map(rule => <article className="r6-rule" key={rule.code}><span className="r6-severity" data-severity={rule.severity}>{rule.severity}</span><strong>{rule.code}</strong><div className="r6-score">{rule.risk_score}<small>/100 priority</small></div><p>Match reported severity = {rule.severity}</p></article>)}</div>
        {has(access, "detection.create", "events.read", "alerts.read") && <div className="r5-actions"><button className="button primary" disabled={busy || !!pending} onClick={() => propose("backfill", {}, "Evaluate up to 100 historical events")}>Evaluate historical events</button></div>}
        <p className="mission-note">Historical evaluation is bounded and idempotent. Custom rule editing, Sigma and cross-event correlation are not implemented here.</p>
      </section> : page ? <>
        <section className="nx-panel">
          <div className="mission-panel-heading"><div><span className="mission-kicker mono">PERSISTENT RECORDS</span><h2>{view === "audit" ? "Organization audit history" : "Record explorer"}</h2></div>
            {view === "reports" && has(access, "reports.generate") && <button className="button primary" disabled={busy || !!pending} onClick={() => propose("report-generate", {}, "Generate aggregate report")}>+ Generate report</button>}
          </div>
          {view === "alerts" && <p className="mission-note">Sorted by priority weight, then newest. Alerts are review candidates derived from reported severity, not independently verified incidents.</p>}
          {view === "evidence" && <p className="mission-note">Immutable metadata snapshots, not original forensic files. SHA-256 is recalculated on retrieval.</p>}
          {view === "responses" && <p className="mission-note">Manual review approvals only. The requester cannot approve their own request. No external execution.</p>}
          {view === "reports" && <p className="mission-note">Stored, aggregate-only organization snapshots. Counts reflect the database at generation time.</p>}
          {view === "audit" && <p className="mission-note">Recorded organization audit events. This is distinct from personal security activity and does not claim to include every denied request.</p>}
          {view === "alerts" && <div className="r7-queue-summary" aria-label="Retrieved alert page counts">{["critical","high"].map(severity=><div key={severity}><span className="r6-severity" data-severity={severity}>{severity}</span><strong>{page.items.filter(row=>row.severity===severity).length}</strong><small>On this page</small></div>)}<div><span>Awaiting review</span><strong>{page.items.filter(row=>row.state==="open"||row.state==="in_review").length}</strong><small>On this page</small></div></div>}
          <div className="r6-filters"><label>Search this page<input value={query} onChange={event => { setQuery(event.target.value); setSelected(""); setPending(null); }} disabled={busy} placeholder="ID, rule, status or event" /></label><label>State<select value={state} disabled={busy} onChange={event => { setState(event.target.value); setSelected(""); setPending(null); }}><option value="">All states</option>{states.map(value => <option key={value}>{value}</option>)}</select></label><button className="button" disabled={busy} onClick={() => { setQuery(""); setState(""); }}>Clear filters</button></div>
          <p className="mission-note">{visible.length} of {page.items.length} records on this page · Page {offset / 50 + 1}</p>
          <div className="r6-records">
            {visible.map(row => <button key={row.id} type="button" className="r6-record" aria-pressed={selected === row.id} disabled={busy} onClick={() => { setSelected(row.id); setPending(null); }}>
              <span className="r6-record-main"><strong>{label(row, view)}</strong><small>{short(row.id)} · {time(row.created_at)}{row.source ? ` · ${row.source}` : ""}</small></span>
              {row.severity && <span className="r6-severity" data-severity={row.severity}>{row.severity}</span>}
              {row.risk_score !== undefined && <span className="r6-risk">{row.risk_score}/100</span>}
              <span className="r5-chip">{status(row, view)}</span><span aria-hidden="true">›</span>
            </button>)}
            {!visible.length && <div className="mission-empty"><h3>{page.items.length ? "No matching records" : "No records yet"}</h3><p>{page.items.length ? "Clear the page filters." : "Records appear here when the authorized workflow creates them."}</p></div>}
          </div>
          <div className="r5-actions"><button className="button" disabled={busy || offset === 0} onClick={() => setOffset(value => Math.max(0, value - 50))}>Previous</button><button className="button" disabled={busy || !page.has_more || offset >= 10000} onClick={() => setOffset(value => value + 50)}>Next</button></div>
        </section>
        {item && <section className="nx-panel r6-inspector">
          <div className="mission-panel-heading"><div><span className="mission-kicker mono">RECORD INSPECTOR</span><h2>{label(item, view)}</h2></div><button className="button" disabled={busy} onClick={() => { setSelected(""); setPending(null); }}>Close inspector</button></div>
          <dl><dt>Record ID</dt><dd>{item.id}</dd><dt>Created</dt><dd>{time(item.created_at)}</dd><dt>Status</dt><dd>{status(item, view)}</dd>
            {item.event_id && <><dt>Event ID</dt><dd>{item.event_id}</dd></>}{item.source && <><dt>Reported source</dt><dd>{item.source}</dd><dt>Category</dt><dd>{item.category}</dd></>}
            {item.alert_id && <><dt>Alert ID</dt><dd>{item.alert_id}</dd></>}
            {item.incident_id && <><dt>Incident ID</dt><dd>{item.incident_id}</dd></>}
            {view === "alerts" && <><dt>Priority weight</dt><dd>{item.risk_score}/100</dd><dt>Assigned membership</dt><dd>{item.assigned_to ?? "Unassigned"}</dd><dt>Updated</dt><dd>{time(item.updated_at)}</dd></>}
            {view === "incidents" && <><dt>Closed</dt><dd>{time(item.closed_at)}</dd></>}
            {item.sha256 && <><dt>Integrity check</dt><dd className="r7-integrity" data-valid={item.integrity_valid===true}>{item.integrity_valid===true?"SHA-256 matches stored digest":"Integrity not verified — do not rely on this snapshot"}</dd><dt>SHA-256</dt><dd className="mono">{item.sha256}</dd></>}
            {item.requested_by && <><dt>Requester</dt><dd>{item.requested_by}</dd><dt>Decider</dt><dd>{item.decided_by ?? "Pending"}</dd><dt>Decision time</dt><dd>{time(item.decided_at)}</dd></>}
            {item.actor_id && <><dt>Actor membership</dt><dd>{item.actor_id}</dd><dt>Request ID</dt><dd>{item.request_id}</dd></>}
          </dl>
          {view === "alerts" && <div className="r5-actions">
            {has(access, "alerts.triage") && ["open", "false_positive"].includes(item.state ?? "") && <button className="button primary" disabled={busy || !!pending} onClick={() => propose("triage", {id:item.id,state:"in_review"}, "Start review")}>Start review</button>}
            {has(access, "alerts.triage") && ["open","in_review"].includes(item.state ?? "") && <button className="button" disabled={busy || !!pending} onClick={() => propose("triage", {id:item.id,state:"false_positive"}, "Mark false positive")}>False positive</button>}
            {has(access, "alerts.escalate") && ["open","in_review"].includes(item.state ?? "") && <button className="button" disabled={busy || !!pending} onClick={() => propose("triage", {id:item.id,state:"escalated"}, "Escalate alert")}>Escalate</button>}
            {has(access, "alerts.assign") && !item.assigned_to && ["open","in_review"].includes(item.state ?? "") && <button className="button" disabled={busy || !!pending} onClick={() => propose("assign", {id:item.id}, "Assign to me")}>Assign to me</button>}
            {has(access, "incidents.create") && item.state === "escalated" && <button className="button primary" disabled={busy || !!pending} onClick={() => propose("incident-create", {id:item.id}, "Create incident")}>Create incident</button>}
          </div>}
          {view === "incidents" && <>
            {graphLoading && <p role="status">Loading investigation relationships…</p>}
            {graphError && <p role="alert">{graphError}</p>}
            {graph && <InvestigationGraph graph={graph}/>}
            {!canGraph && <p className="mission-note">Graph requires incidents.read, alerts.read, events.read and correlation.read.</p>}
            <div className="r5-actions">
              {canCapture && <button className="button" disabled={busy || !!pending} onClick={() => propose("evidence-capture", {id:item.id}, "Capture immutable metadata snapshot")}>Capture evidence</button>}
              {item.state === "open" && has(access, "incidents.close") && <button className="button" disabled={busy || !!pending} onClick={() => propose("incident-close", {id:item.id}, "Close incident")}>Close incident</button>}
            </div>
            {item.state === "open" && canRespond && <div className="r6-filters"><label>Manual review recommendation<select value={responseKind} onChange={event => setResponseKind(event.target.value)} disabled={busy}><option value="review_endpoint">Review endpoint</option><option value="review_network">Review network</option><option value="review_account">Review account</option></select></label><button className="button primary" disabled={busy || !!pending} onClick={() => propose("response-request", {id:item.id,kind:responseKind}, "Request independent review")}>Request approval</button></div>}
          </>}
          {view === "responses" && item.state === "pending" && has(access, "automation.approve") && item.requested_by !== access.membership_id && <div className="r5-actions"><button className="button primary" disabled={busy || !!pending} onClick={() => propose("response-decide", {id:item.id,decision:"approved"}, "Approve manual review")}>Approve review</button><button className="button" disabled={busy || !!pending} onClick={() => propose("response-decide", {id:item.id,decision:"rejected"}, "Reject request")}>Reject</button></div>}
          {view === "responses" && item.requested_by === access.membership_id && <p className="mission-note">You requested this review. An independent approver is required.</p>}
          {item.snapshot && <details><summary>Inspect exact hashed metadata</summary><pre className="r6-payload">{item.snapshot}</pre></details>}
          {item.counts && <div className="r6-rule-grid">{Object.entries(item.counts).map(([key,value]) => <article key={key} className="r6-rule"><span>{human(key)}</span><strong className="r6-score">{value.toLocaleString()}</strong></article>)}</div>}
        </section>}
      </> : <div className="nx-panel"><h2>Records unavailable</h2><p>Retry the request. Missing data is not reported as zero.</p></div>}
  </div>;
}

function InvestigationGraph({ graph }: { graph: Investigation }) {
  const [orbit, setOrbit] = useState(initialOrbit);
  const [chosen, setChosen] = useState("incident");
  // A small actual 3D scene projected into SVG, with no invented relationships.
  const nodes = investigationNodes(graph);
  const projected = fitInvestigation(projectGraph(nodes, orbit.yaw, orbit.pitch), orbit.zoom);
  const active = nodes.find(node => node.id === chosen);
  const edges = investigationEdges;
  const timeline = [
    {label:"Event occurrence (reported)", value:graph.occurred_at},
    {label:"Event received", value:graph.received_at},
    {label:"Alert generated", value:graph.alert_created_at},
    {label:"Incident created", value:graph.incident_created_at},
  ].sort((a,b) => Date.parse(a.value)-Date.parse(b.value));
  return <div className="r6-graph">
    <div className="mission-panel-heading"><div><span className="mission-kicker mono">OBSERVED RELATIONSHIPS / 3D PROJECTION</span><h3>Investigation topology</h3></div><span className="r5-chip">{nodes.length} nodes · {edges.length} links</span></div>
    <OrbitViewport orbit={orbit} onChange={setOrbit} label="Incident links to alert, alert links to received event, event links to reported source.">
      <ellipse cx="300" cy="170" rx="230" ry="100" fill="none" stroke="var(--line)" strokeDasharray="3 7"/>
      {edges.map(([i,j]) => <g key={`${i}-${j}`}><line x1={projected[i].x} y1={projected[i].y} x2={projected[j].x} y2={projected[j].y} stroke="var(--accent)" strokeWidth="7" opacity=".10"/><line x1={projected[i].x} y1={projected[i].y} x2={projected[j].x} y2={projected[j].y} stroke="var(--accent)" strokeWidth="1.6" opacity=".8"/></g>)}
      {[...projected].sort((a,b) => a.depth-b.depth).map(node => <g key={node.id}>
        <circle cx={node.x} cy={node.y} r={23*node.scale} fill={node.color} opacity=".10"/>
        <circle cx={node.x} cy={node.y} r={20*node.scale} fill="none" stroke={node.color} strokeDasharray="2 5" opacity=".6"/>
        <circle cx={node.x} cy={node.y} r={12*node.scale} fill="var(--panel)" stroke={node.color} strokeWidth={chosen===node.id?3:1.5}/>
        <circle cx={node.x} cy={node.y} r={4*node.scale} fill={node.color}/>
        <text x={Math.max(58,Math.min(542,node.x))} y={Math.max(24,Math.min(308,node.y+32*node.scale))} textAnchor="middle" fill="var(--fg)" fontSize="12">{node.label}</text>
      </g>)}
    </OrbitViewport>
    <div className="r5-actions">{nodes.map(node => <button className="button" key={node.id} aria-pressed={chosen===node.id} onClick={() => setChosen(node.id)}>{node.label}</button>)}</div>
    <p className="r6-node-detail"><strong>{active?.label}</strong> {active?.detail}</p>
    <p className="mission-note">Reported source and category: {graph.source} / {graph.category}. These are metadata associations, not verified network paths.</p>
    <h3>Investigation timeline</h3><ol className="r6-timeline">{timeline.map(entry => <li key={entry.label}><strong>{entry.label}</strong><time dateTime={entry.value}>{time(entry.value)}</time></li>)}</ol>
  </div>;
}
