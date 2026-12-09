"use client";

import { useEffect, useRef, useState, type FormEvent } from "react";
import { organizationRequest, RequestError, type Access } from "../../lib/organizations";
import { socRequest, advancedTitles, type AdvancedAction, type AdvancedView, type SocAction, type OperationalItem } from "../../lib/soc";
import { has, allowed } from "../../lib/advanced-access";
import { CorrelationScene, type CorrelationGroup } from "./correlation-scene";
import { InventoryScene } from "./inventory-scene";
import { PlaybookEditor } from "./playbook-editor";

type RecordRow = { id: string; name?: string; definition?: Record<string, unknown>; created_at?: string; state?: string; requested_by?: string; incident_id?: string; playbook_id?: string; recommendation?: string; scenario?: string; score?: number; source?: string; category?: string; severity?: string; occurred_at?: string; health?: {received_24h: number; last_received: string | null} };
type Page = { items: RecordRow[]; has_more?: boolean; truncated?: boolean; matched?: number; sampled?: number };
type Group = CorrelationGroup;
type Correlation = { groups: Group[]; sampled: number; truncated: boolean };
type Scenario = { id: string; title: string; context: string; questions: { prompt: string; options: string[] }[] };
type Pending = { action: SocAction; payload: Record<string, unknown>; label: string; preview?: boolean };
const categories = ["authentication", "network", "endpoint", "application", "system"];
const severities = ["info", "low", "medium", "high", "critical"];
const readActions: Record<Exclude<AdvancedView, "correlation" | "training">, AdvancedAction> = { hunt: "hunt-saved", sigma: "sigma-rules", playbooks: "playbooks", "playbook-runs": "playbook-runs", assets: "assets", integrations: "integrations" };
function Select({ name, options, empty }: { name: string; options: string[]; empty?: boolean }) {
  return <select name={name} defaultValue={empty ? "" : options[0]}>{empty && <option value="">Any</option>}{options.map(v => <option key={v} value={v}>{v.replaceAll("_", " ")}</option>)}</select>;
}
function Field({ name, label, pattern, maxLength = 80, required = true }: { name: string; label: string; pattern?: string; maxLength?: number; required?: boolean }) {
  return <label>{label}<input name={name} required={required} maxLength={maxLength} pattern={pattern} autoComplete="off"/></label>;
}
function Fields({ data }: { data: Record<string, unknown> }) {
  return <dl className="advanced-fields">{Object.entries(data).filter(([, v]) => v !== null && v !== undefined).map(([k,v]) => <div key={k}><dt>{k.replaceAll("_", " ")}</dt><dd>{typeof v === "object" ? JSON.stringify(v) : String(v)}</dd></div>)}</dl>;
}

export function AdvancedConsole({ tenant, view }: { tenant: string; view: AdvancedView }) {
  const [access, setAccess] = useState<Access | null>(null);
  const [page, setPage] = useState<Page | null>(null);
  const [correlation, setCorrelation] = useState<Correlation | null>(null);
  const [groupIndex, setGroupIndex] = useState(0);
  const [playbookChoices, setPlaybookChoices] = useState<RecordRow[]>([]);
  const [incidentChoices, setIncidentChoices] = useState<OperationalItem[]>([]);
  const [scenarios, setScenarios] = useState<Scenario[]>([]);
  const [scenarioId,setScenarioId] = useState("lab-auth");
  const [preview, setPreview] = useState<Page | null>(null);
  const [offset, setOffset] = useState(0);
  const [revision, setRevision] = useState(0);
  const [pending, setPending] = useState<Pending | null>(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const mounted = useRef(false);
  const lock = useRef(false);
  useEffect(() => { mounted.current = true; return () => { mounted.current = false; }; }, []);
  useEffect(() => {
    let active = true;
    const controller = new AbortController();
    const signal = controller.signal;
    setLoading(true); setAccess(null); setPage(null); setCorrelation(null); setScenarios([]); setPlaybookChoices([]); setIncidentChoices([]); setGroupIndex(0); setError("");
    (async () => {
      const a = await organizationRequest<Access>(`${tenant}/access`);
      if (!active) return;
      setAccess(a);
      if (!allowed(a, view)) return;
      if (view === "correlation") {
        const result = await socRequest<Correlation>(tenant, "correlation", { signal });
        if (active) setCorrelation(result);
      } else if (view === "training") {
        const catalog = await socRequest<{ scenarios: Scenario[] }>(tenant, "training-catalog", { signal });
        const rows = await socRequest<Page>(tenant, "training-attempts", { offset, signal });
        if (active) { setScenarios(catalog.scenarios); setPage(rows); }
      } else {
        const rows = await socRequest<Page>(tenant, readActions[view], { offset, signal });
        if (active) setPage(rows);
        if (view === "playbook-runs" && has(a, "automation.read", "automation.execute", "incidents.read", "alerts.read")) {
          const [books, cases] = await Promise.all([
            socRequest<Page>(tenant, "playbooks", { signal }),
            socRequest<{items: OperationalItem[]}>(tenant, "incidents", { signal }),
          ]);
          if (active) {
            setPlaybookChoices(books.items);
            setIncidentChoices(cases.items.filter(item=>item.state==="open"));
          }
        }
      }
    })().catch(f => {
      if (!active) return;
      if (f instanceof RequestError && f.status === 401) location.replace("/sign-in");
      else setError(f instanceof Error ? f.message : "Request failed");
    }).finally(() => { if (active) setLoading(false); });
    return () => { active = false; controller.abort(); };
  }, [tenant, view, offset, revision]);

  function propose(event: FormEvent<HTMLFormElement>, action: SocAction, label: string, transform: (f: FormData) => Record<string, unknown>, isPreview = false) {
    event.preventDefault();
    try { setError(""); setPending({ action, label, payload: transform(new FormData(event.currentTarget)), preview: isPreview }); }
    catch { setError("Invalid form or rule JSON. Check the supported format."); }
  }
  async function commit() {
    if (!pending || lock.current) return;
    lock.current = true; setBusy(true); setError(""); setMessage(""); setPreview(null);
    try {
      const result = await socRequest<Page & { score?: number; recommendation?: string }>(tenant, pending.action, { payload: pending.payload });
      if (!mounted.current) return;
      if (pending.preview) setPreview(result);
      else { setMessage(result.score !== undefined ? `Synthetic training score: ${result.score}%` : result.recommendation ?? `${pending.label} recorded.`); setOffset(0); setRevision(v => v + 1); }
      setPending(null);
    } catch (f) {
      if (mounted.current) {
        if (f instanceof RequestError && f.status === 401) location.replace("/sign-in");
        else setError(f instanceof Error ? f.message : "Request failed");
      }
    } finally { lock.current = false; if (mounted.current) setBusy(false); }
  }
  const blocked = loading || busy || !!pending;
  const action = (a: SocAction, payload: Record<string, unknown>, label: string, isPreview = false) => setPending({ action: a, payload, label, preview: isPreview });
  const query = (f: FormData) => ({ hours: Number(f.get("hours")), source: f.get("source") || null, category: f.get("category") || null, severity: f.get("severity") || null });
  const canRequest = has(access, "automation.read", "automation.execute", "incidents.read", "alerts.read");
  return <div className="r6-console advanced-console">
    <div className="nx-toolbar r5-toolbar"><div className="r5-scope"><span className="mono mission-kicker">{view === "training" ? "SYNTHETIC TRAINING" : "AUTHORIZED TENANT"}</span><strong>{access?.organization.display_name || access?.organization.slug || "Checking access"}</strong></div><button className="button" disabled={blocked} onClick={() => { setPreview(null); setRevision(v => v + 1); }}>Refresh</button></div>
    {error && <p className="nx-error" role="alert">{error}</p>}{message && <p className="r5-message" role="status">{message}</p>}
    {pending && <section className="nx-panel r6-confirm"><h2>Confirm {pending.label}</h2><p>Scope: current organization. No external commands or system modifications.</p><Fields data={pending.payload}/><div className="r5-actions"><button className="button primary" disabled={busy} onClick={() => void commit()}>{busy ? "Working…" : "Confirm"}</button><button className="button" disabled={busy} onClick={() => setPending(null)}>Cancel</button></div></section>}
    {loading ? <section className="nx-panel" role="status">Loading authorized records…</section> : !allowed(access, view) ? <section className="nx-panel mission-empty"><h2>Access restricted</h2><p>Your current role does not grant this capability, or access could not be verified.</p></section> : <>
      <section className="nx-panel advanced-hero phase24-hero"><span className="mono mission-kicker">{view === "training" ? "ISOLATED SYNTHETIC EXERCISES" : "PERSISTENT SOC OPERATIONS"}</span><h2>{advancedTitles[view]}</h2><p>{{
        correlation: "Same-source observations in fixed 15-minute UTC windows. Heuristic risk, not confirmed attack attribution.",
        hunt: "Search recorded metadata by exact fields and time window. Save reusable queries.",
        sigma: "Restricted Sigma-shaped JSON (YAML 1.2 subset). Exact metadata equality only; preview, not published detection.",
        playbooks: "Immutable named playbooks: severity condition, independent approval, internal recommendation.",
        "playbook-runs": "Approve or reject independently. The requester may execute an approved internal recommendation once.",
        assets: "Manually registered authorized intake sources. No endpoint discovery or scanning.",
        integrations: "Registered manual sources support metadata intake and 24-hour intake health. Planned external adapters are not connected.",
        training: "Practice with synthetic scenarios. Scores are private to your membership and never affect operational records."
      }[view]}</p></section>
      {view === "correlation" && correlation && correlation.groups.length > 0 && <>
        <label className="phase24-group-select">Inspect recorded correlation group<select value={groupIndex} onChange={e=>setGroupIndex(Number(e.target.value))}>{correlation.groups.map((g,i)=><option key={`${g.source}-${g.window_start}`} value={i}>{g.source} · risk {g.risk_score} · {new Date(g.window_start).toLocaleString()}</option>)}</select></label>
        <CorrelationScene key={`${correlation.groups[groupIndex].source}-${correlation.groups[groupIndex].window_start}`} group={correlation.groups[groupIndex]}/>
      </>}
      {view === "correlation" && correlation && <section className="nx-panel"><h2>{correlation.groups.length} correlated groups</h2><p>Latest {correlation.sampled} events within 24 hours. {correlation.truncated ? "Sample capped at 500; results are incomplete." : "Within sample limit."}</p><div className="advanced-grid">{correlation.groups.map(g => <article className="intel-record" key={`${g.source}-${g.window_start}`}><div className="intel-record-heading"><strong>{g.source}</strong><span className="r5-chip">Risk {g.risk_score}/100</span></div><progress max={100} value={g.risk_score}/><p>{g.event_count} events · {new Date(g.window_start).toLocaleString()}</p><p>{g.categories.join(" · ")}</p><details><summary>Recorded event IDs</summary>{g.event_ids.map(id => <small key={id} className="mono">{id}</small>)}</details></article>)}</div>{!correlation.groups.length && <p>No groups of two or more matching source/window events.</p>}</section>}
      {view === "hunt" && <section className="nx-panel"><h2>Log explorer</h2><form className="console-form" onSubmit={e => {
        const submitter = (e.nativeEvent as SubmitEvent).submitter as HTMLButtonElement | null;
        const save = submitter?.value === "save";
        propose(e, save ? "hunt-save" : "hunt-query", save ? "save hunt" : "run hunt", f => save ? { name: String(f.get("name")).trim(), query: query(f) } : query(f), !save);
      }}><fieldset disabled={blocked}><label>Lookback hours (1–168)<input type="number" name="hours" min={1} max={168} defaultValue={24} required/></label><Field name="source" label="Exact source (optional)" required={false} pattern="[A-Za-z0-9_.\-]{1,80}"/><label>Category<Select name="category" options={categories} empty/></label><label>Severity<Select name="severity" options={severities} empty/></label><Field name="name" label="Saved hunt name (for saving only)" required={false}/><div className="r5-actions"><button className="button primary" value="run">Run query</button><button className="button" value="save">Save query</button></div></fieldset></form></section>}
      {view === "sigma" && has(access, "detection.create") && <section className="nx-panel"><h2>Rule authoring</h2><form className="console-form" onSubmit={e => propose(e, "sigma-save", "save Sigma preview rule", f => {
        const rule: unknown = JSON.parse(String(f.get("rule")));
        if (!rule || typeof rule !== "object" || Array.isArray(rule)) throw new Error("Invalid rule");
        return rule as Record<string, unknown>;
      })}><fieldset disabled={blocked}><label>Restricted rule JSON<textarea name="rule" rows={10} maxLength={3000} required defaultValue={JSON.stringify({ title: "High network severity", detection: { selection: { category: "network", severity: ["high", "critical"] }, condition: "selection" } }, null, 2)}/></label><p>Fields: source, category, severity. AND across fields, OR across values. Unsupported modifiers and conditions are rejected.</p><button className="button primary">Review rule</button></fieldset></form></section>}
      {view === "playbooks" && has(access, "automation.read", "automation.create") && <section className="nx-panel"><h2>Build playbook</h2><form className="console-form" onSubmit={e => propose(e, "playbook-save", "save playbook", f => Object.fromEntries(f))}><fieldset disabled={blocked}><Field name="name" label="Playbook name"/><PlaybookEditor/><button className="button primary">Review playbook</button></fieldset></form></section>}
      {view === "playbook-runs" && canRequest && <section className="nx-panel"><h2>Request execution</h2><form className="console-form" onSubmit={e => propose(e, "playbook-request", "request playbook execution", f => Object.fromEntries(f))}><fieldset disabled={blocked}><label>Playbook (first 50)<select name="playbook_id" required defaultValue=""><option value="" disabled>Select saved playbook</option>{playbookChoices.map(row=><option key={row.id} value={row.id}>{row.name}</option>)}</select></label><label>Open incident (first 50 records)<select name="incident_id" required defaultValue=""><option value="" disabled>Select open incident</option>{incidentChoices.map(row=><option key={row.id} value={row.id}>{row.source ?? row.id} · {row.severity ?? "incident"}</option>)}</select></label><button className="button primary">Review request</button></fieldset></form></section>}
      {view === "assets" && (has(access, "assets.manage") || has(access, "integrations.manage")) && <section className="nx-panel"><h2>Register authorized source</h2><form className="console-form" onSubmit={e => propose(e, "asset-register", "register source", f => Object.fromEntries(f))}><fieldset disabled={blocked}><Field name="name" label="Source identifier" pattern="[A-Za-z0-9_.\-]{1,80}"/><label>Type<Select name="kind" options={["endpoint","server","network","application","other"]}/></label><Field name="description" label="Description (no secrets)" maxLength={240} required={false}/><button className="button primary">Review source</button></fieldset></form></section>}
      {view === "integrations" && <section className="nx-panel"><h2>Register integration profile</h2><form className="console-form" onSubmit={e => propose(e, "integration-register", "register integration profile", f => Object.fromEntries(f))}><fieldset disabled={blocked}><Field name="name" label="Exact source identifier" pattern="[A-Za-z0-9_.\-]{1,80}"/><label>Adapter<Select name="adapter" options={["manual_metadata","planned_syslog","planned_edr","planned_siem"]}/></label><Field name="description" label="Description (no credentials)" maxLength={240} required={false}/><button className="button primary">Review profile</button></fieldset></form></section>}
      {view === "training" && scenarios.length > 0 && <section className="nx-panel"><h2>Scenario library</h2><label>Choose one of {scenarios.length} synthetic cases<select value={scenarioId} onChange={e=>setScenarioId(e.target.value)}>{scenarios.map(s=><option key={s.id} value={s.id}>{s.title}</option>)}</select></label><p>Practice with isolated synthetic scenarios. Attempts are stored separately from operational records.</p></section>}
      {view === "training" && scenarios.filter(s=>s.id===scenarioId).map(s => <section className="nx-panel" key={s.id}><span className="r5-chip">Synthetic</span><h2>{s.title}</h2><p>{s.context}</p><form className="console-form" onSubmit={e => propose(e, "training-submit", "submit training answers", f => ({ scenario: s.id, answers: s.questions.map((_,i) => Number(f.get(`q${i}`))) }))}><fieldset disabled={blocked}>{s.questions.map((q,i) => <label key={i}>{q.prompt}<select name={`q${i}`} defaultValue="" required><option value="" disabled>Select an answer</option>{q.options.map((o,j) => <option value={j} key={j}>{o}</option>)}</select></label>)}<button className="button primary">Review answers</button></fieldset></form></section>)}
      {preview && <section className="nx-panel"><h2>Query results</h2><p>{preview.items.length} displayed{preview.matched !== undefined ? ` · ${preview.matched} matches in ${preview.sampled} sampled events` : ""}{preview.truncated ? " · Bounded results; more records may exist" : ""}</p><div className="advanced-grid">{preview.items.map(row => <article key={row.id} className="intel-record"><strong>{row.source} · {row.severity}</strong><p>{row.category} · {row.occurred_at && new Date(row.occurred_at).toLocaleString()}</p><small className="mono">{row.id}</small></article>)}</div>{!preview.items.length && <p>No matching records.</p>}</section>}
      {view === "assets" && page && page.items.length > 0 && <InventoryScene items={page.items}/>}
      {page && <section className="nx-panel"><h2>{view === "training" ? "My training attempts" : view === "playbook-runs" ? "Execution history" : "Saved records"}</h2><div className="advanced-grid">{page.items.map(row => <article className="intel-record" key={row.id}><div className="intel-record-heading"><strong>{row.name ?? row.scenario ?? row.state ?? row.id}</strong>{row.score !== undefined && <span className="r5-chip">{row.score}%</span>}</div>{row.definition && <Fields data={row.definition}/>}
        {view === "integrations" && row.health && <div className="phase24-health"><strong>{row.health.received_24h} received / 24h</strong><span>{row.health.last_received ? `Last received ${new Date(row.health.last_received).toLocaleString()}` : "No intake recorded in this window"}</span></div>}
        {view === "integrations" && row.definition?.adapter === "manual_metadata" && <details className="phase24-intake"><summary>Submit authorized metadata</summary><form className="console-form" onSubmit={e=>propose(e,"events","submit metadata",f=>({event_key:crypto.randomUUID(),source:row.name,category:f.get("category"),severity:f.get("severity"),occurred_at:new Date().toISOString()}))}><fieldset disabled={blocked}><label>Category<Select name="category" options={categories}/></label><label>Reported severity<Select name="severity" options={severities}/></label><button className="button primary">Review intake</button></fieldset></form></details>} {row.incident_id && <Fields data={{ incident_id: row.incident_id, playbook_id: row.playbook_id, requested_by: row.requested_by, state: row.state, recommendation: row.recommendation }}/>}<small className="mono">ID: {row.id}</small><small>{row.created_at && new Date(row.created_at).toLocaleString()}</small>
        <div className="r5-actions">{view === "hunt" && <button className="button" disabled={blocked} onClick={() => action("hunt-run", { id: row.id }, "run saved hunt", true)}>Run</button>}{view === "sigma" && has(access, "detection.test", "events.read") && <button className="button" disabled={blocked} onClick={() => action("sigma-test", { id: row.id, hours: 24 }, "test last 24 hours", true)}>Test 24h</button>}{view === "playbook-runs" && row.state === "pending" && row.requested_by !== access?.membership_id && has(access, "automation.approve") && <><button className="button primary" disabled={blocked} onClick={() => action("playbook-decide", { id: row.id, decision: "approved" }, "approve internal execution")}>Approve</button><button className="button" disabled={blocked} onClick={() => action("playbook-decide", { id: row.id, decision: "rejected" }, "reject execution")}>Reject</button></>}{view === "playbook-runs" && row.state === "approved" && row.requested_by === access?.membership_id && canRequest && <button className="button primary" disabled={blocked} onClick={() => action("playbook-execute", { id: row.id }, "record internal recommendation")}>Execute internally</button>}</div></article>)}</div>{!page.items.length && <p>No records on this page.</p>}<div className="nx-toolbar"><button className="button" disabled={blocked || offset === 0} onClick={() => setOffset(v => Math.max(0,v-50))}>Previous</button><span>Page {offset/50+1}</span><button className="button" disabled={blocked || !page.has_more || offset >= 10000} onClick={() => setOffset(v => v+50)}>Next</button></div></section>}
    </>}
  </div>;
}
