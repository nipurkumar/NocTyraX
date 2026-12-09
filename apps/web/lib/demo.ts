// Fictional, browser-local data. No API, identity, tenant, or storage access.
export const severities = ["Critical", "High", "Medium", "Low"] as const;
export type Severity = typeof severities[number];
export type DemoAlert = { id: string; title: string; severity: Severity; source: string; time: string; asset: string; actor: string; indicator: string; caseId: string; summary: string; next: string };
export const alerts: readonly DemoAlert[] = [
  { id: "NTX-1042", title: "Unusual service account sign-in", severity: "Critical", source: "Identity", time: "09:42:16", asset: "LAB-APP-07", actor: "svc-build", indicator: "192.0.2.42", caseId: "INC-021", summary: "A fictional service identity signed in outside its baseline access window.", next: "Compare the sign-in with approved deployment windows and the identity baseline." },
  { id: "NTX-1041", title: "Endpoint policy changed", severity: "High", source: "Endpoint", time: "09:35:02", asset: "LAB-APP-07", actor: "svc-build", indicator: "policy:monitoring", caseId: "INC-021", summary: "A synthetic endpoint monitoring policy was modified on the same host.", next: "Review the policy change record and confirm the change was authorized." },
  { id: "NTX-1040", title: "New external DNS pattern", severity: "Medium", source: "Network", time: "09:27:51", asset: "LAB-APP-07", actor: "resolver-lab", indicator: "sync.example.test", caseId: "INC-021", summary: "A fictional resolver observed a destination absent from its baseline.", next: "Inspect the related DNS observations and document whether the destination is expected." },
  { id: "NTX-1039", title: "Asset inventory mismatch", severity: "Low", source: "Inventory", time: "09:14:08", asset: "LAB-WS-12", actor: "inventory-agent", indicator: "version:baseline", caseId: "INC-022", summary: "A synthetic workstation reports a software version differing from inventory.", next: "Compare the inventory snapshot with the approved software baseline." },
  { id: "NTX-1038", title: "Unexpected role assignment", severity: "High", source: "Identity", time: "09:03:24", asset: "LAB-ID-02", actor: "lab-operator", indicator: "role:operator", caseId: "INC-023", summary: "A fictional identity received a role outside its documented baseline.", next: "Verify the associated approval and review recent account activity." },
  { id: "NTX-1037", title: "Repeated sign-in failures", severity: "Medium", source: "Identity", time: "08:56:12", asset: "LAB-ID-02", actor: "lab-operator", indicator: "198.51.100.18", caseId: "INC-023", summary: "A sequence of synthetic failed sign-ins preceded the role change.", next: "Compare timestamps and account activity before drawing a conclusion." },
  { id: "NTX-1036", title: "New software inventory entry", severity: "Low", source: "Inventory", time: "08:45:09", asset: "LAB-WS-12", actor: "inventory-agent", indicator: "package:sample", caseId: "INC-022", summary: "The fictional inventory snapshot contains a new software entry.", next: "Check the approved change history for this asset." },
  { id: "NTX-1035", title: "Unusual connection volume", severity: "High", source: "Network", time: "08:32:40", asset: "LAB-APP-07", actor: "svc-build", indicator: "203.0.113.8", caseId: "INC-021", summary: "A synthetic host produced an elevated connection count relative to its example baseline.", next: "Compare network observations with the host's scheduled workload." },
];
export const cases = [
  { id: "INC-021", title: "Service identity investigation", owner: "Demo analyst A" },
  { id: "INC-022", title: "Inventory baseline review", owner: "Demo analyst B" },
  { id: "INC-023", title: "Identity permission review", owner: "Demo analyst A" },
] as const;
export const views = [
  { id: "mission-control", label: "Mission Control", short: "MC", description: "Prioritize signals and inspect related observations." },
  { id: "alerts", label: "Alert queue", short: "AQ", description: "Search, filter and review fictional alerts." },
  { id: "incidents", label: "Incident board", short: "IB", description: "Track review progress across the example cases." },
  { id: "timeline", label: "Timeline", short: "TL", description: "Explore the chronology of the fictional observations." },
  { id: "graph", label: "Investigation graph", short: "IG", description: "Trace observed relationships between assets, identities and signals." },
  { id: "intelligence", label: "Threat intelligence", short: "TI", description: "Inspect synthetic indicators and curate a temporary watchlist." },
  { id: "attack", label: "ATT&CK mapping", short: "AT", description: "Explore example technique hypotheses and their supporting observations." },
  { id: "hunt", label: "Threat hunting", short: "TH", description: "Query the local fixture corpus using structured filters." },
  { id: "assets", label: "Asset inventory", short: "AI", description: "Explore assets, associated identities and review workload." },
  { id: "reports", label: "Reports", short: "RP", description: "Generate a local review summary from actual demo decisions." },
  { id: "soar", label: "SOAR Studio", short: "SO", description: "Build and simulate a conditional, approval-gated playbook." },
  { id: "detection", label: "Detection engineering", short: "DE", description: "Validate and test a restricted Sigma-style rule on fictional observations." },
  { id: "evidence", label: "Evidence vault", short: "EV", description: "Inspect fixture artifacts and verify their SHA-256 integrity." },
  { id: "training", label: "Training lab", short: "TR", description: "Practice investigation decisions using guided fictional cases." },
  { id: "integrations", label: "Integration centre", short: "IC", description: "Preview local adapter normalization without live connections." },
  {
    id: "telemetry",
    label: "Telemetry explorer",
    short: "TE",
    description: "Replay and inspect fictional security events."
  },
  {
  id: "correlation",
  label: "Correlation engine",
  short: "CE",
  description: "Discover related observations through explainable association rules."
},
{
  id: "risk",
  label: "Risk scoring",
  short: "RS",
  description: "Prioritize investigation workload using transparent scoring."
},
{
  id: "war-room",
  label: "Incident war room",
  short: "WR",
  description: "Coordinate investigation tasks, notes and case reviews."
},
{
  id: "threat-map",
  label: "Threat operations map",
  short: "TM",
  description: "Explore security signals through interactive asset clusters."
},
  { id: "settings", label: "Workspace settings", short: "WS", description: "Control demo appearance and reset temporary review decisions." },
] as const;
export type DemoView = typeof views[number]["id"];
export type ReviewState = Record<string, boolean>;
export function isView(value: string): value is DemoView { return views.some(v => v.id === value); }
export function demoPath(view: DemoView) { return view === "mission-control" ? "/demo" : `/demo/${view}`; }
export function filterAlerts(query: string, severity: string, status: string, reviewed: ReviewState): DemoAlert[] {
  const q = query.trim().toLowerCase();
  return alerts.filter(a => (!severity || a.severity === severity) && (!status || (status === "reviewed" ? !!reviewed[a.id] : !reviewed[a.id])) && [a.id, a.title, a.source, a.asset, a.actor, a.indicator, a.caseId].join(" ").toLowerCase().includes(q)).sort((a, b) => severities.indexOf(a.severity) - severities.indexOf(b.severity) || b.time.localeCompare(a.time));
}
export function reviewAlert(state: ReviewState, id: string): ReviewState {
  if (!alerts.some(a => a.id === id)) return state;
  return { ...state, [id]: !state[id] };
}
export function caseProgress(id: string, reviewed: ReviewState) {
  const records = alerts.filter(a => a.caseId === id);
  const done = records.filter(a => reviewed[a.id]).length;
  return { total: records.length, done, stage: done === 0 ? "Queued" : done === records.length ? "Reviewed" : "In review" };
}
export function metrics(reviewed: ReviewState) {
  const open = alerts.filter(a => !reviewed[a.id]);
  return { total: alerts.length, open: open.length, critical: open.filter(a => a.severity === "Critical").length, reviewed: alerts.length - open.length, cases: cases.filter(c => caseProgress(c.id, reviewed).stage !== "Reviewed").length };
}

// All module data is derived from the same fictional observation corpus.
export type EntityKind = "Asset" | "Identity" | "Indicator" | "Signal";
export type EntityNode = { id: string; kind: EntityKind; label: string; records: DemoAlert[] };
export function entityGraph(caseId: string) {
  const records = alerts.filter(a => !caseId || a.caseId === caseId);
  const nodes: EntityNode[] = [];
  const edges: { from: string; to: string }[] = [];
  function add(kind: EntityKind, label: string, a: DemoAlert) {
    const id = `${kind}:${label}`;
    let node = nodes.find(n => n.id === id);
    if (!node) { node = { id, kind, label, records: [] }; nodes.push(node); }
    node.records.push(a); return id;
  }
  for (const a of records) {
    const from = add("Signal", a.id, a);
    for (const [kind, label] of [["Asset", a.asset], ["Identity", a.actor], ["Indicator", a.indicator]] as const) { edges.push({ from, to: add(kind, label, a) }); }
  }
  return { nodes, edges };
}
export function indicatorKind(value: string) { return /^\d+\.\d+\.\d+\.\d+$/.test(value) ? "IP address" : value.endsWith(".test") ? "Domain" : "Context marker"; }
export function indicatorRecords(query = "", kind = "") {
  return [...new Set(alerts.map(a => a.indicator))].map(value => ({ value, kind: indicatorKind(value), records: alerts.filter(a => a.indicator === value) })).filter(i => (!kind || i.kind === kind) && i.value.toLowerCase().includes(query.trim().toLowerCase()));
}
// Small educational mapping, not a complete ATT&CK dataset or verified detection coverage.
export const techniques = [
  { id: "T1078", name: "Valid Accounts", tactic: "Initial access", records: ["NTX-1042"], rationale: "Unusual account use warrants review; it does not establish credential compromise." },
  { id: "T1098", name: "Account Manipulation", tactic: "Persistence", records: ["NTX-1038"], rationale: "An unexpected role assignment may merit investigation for account manipulation." },
  { id: "T1562.001", name: "Disable or Modify Tools", tactic: "Defense evasion", records: ["NTX-1041"], rationale: "A monitoring policy change is a possible lead, not proof of defense evasion." },
  { id: "T1110", name: "Brute Force", tactic: "Credential access", records: ["NTX-1037"], rationale: "Repeated failures alone cannot distinguish malicious guessing from user error." },
  { id: "T1071.004", name: "DNS", tactic: "Command and control", records: ["NTX-1040"], rationale: "An unfamiliar DNS destination is not evidence of a command-and-control channel." },
] as const;
export type HuntFilters = { query: string; source: string; severity: string; caseId: string; from: string; to: string };
export const emptyHunt: HuntFilters = { query: "", source: "", severity: "", caseId: "", from: "", to: "" };
export function huntRecords(filters: HuntFilters) {
  const timePattern = /^(?:[01]\d|2[0-3]):[0-5]\d$/;
  if ((filters.from && !timePattern.test(filters.from)) || (filters.to && !timePattern.test(filters.to)) || (filters.from && filters.to && filters.from > filters.to)) return { records: [] as DemoAlert[], error: "Choose a valid UTC time range." };
  const records = filterAlerts(filters.query, filters.severity, "", {}).filter(a => (!filters.source || a.source === filters.source) && (!filters.caseId || a.caseId === filters.caseId) && (!filters.from || a.time.slice(0, 5) >= filters.from) && (!filters.to || a.time.slice(0, 5) <= filters.to)).sort((a, b) => b.time.localeCompare(a.time));
  return { records, error: "" };
}
export function assetRecords(reviewed: ReviewState) {
  return [...new Set(alerts.map(a => a.asset))].map(asset => {
    const records = alerts.filter(a => a.asset === asset); const open = records.filter(a => !reviewed[a.id]);
    return { asset, records, open: open.length, identities: [...new Set(records.map(a => a.actor))], sources: [...new Set(records.map(a => a.source))], highest: severities.find(s => open.some(a => a.severity === s)) ?? null };
  });
}
export function observationsCsv(records: readonly DemoAlert[]) {
  const cell = (s: string) => `"${(/^[=+\-@\t\r\n]/.test(s) ? "'" + s : s).replace(/"/g, '""')}"`;
  return [["dataset", "id", "title", "severity", "source", "asset", "identity", "indicator", "case", "utc"], ...records.map(a => ["SYNTHETIC", a.id, a.title, a.severity, a.source, a.asset, a.actor, a.indicator, a.caseId, a.time])].map(row => row.map(cell).join(",")).join("\r\n") + "\r\n";
}
export function reviewReport(reviewed: ReviewState, caseId = "") {
  const records = alerts.filter(a => !caseId || a.caseId === caseId); const done = records.filter(a => reviewed[a.id]).length;
  const lines = ["# NocTyraX — Synthetic review summary", "", "Fictional scenario only. Not operational evidence or incident closure.", `Scope: ${caseId || "All example cases"}`, `Reviewed: ${done}/${records.length}`, `Unreviewed: ${records.length - done}`, "", "## Observations", ...records.map(a => `- ${a.id} | ${a.severity} | ${a.time} UTC | ${a.title} | ${reviewed[a.id] ? "Reviewed" : "Unreviewed"}`), "", "## Limitations", "Review decisions are temporary. No live telemetry, external enrichment, verified compromise or chain of custody.", ""];
  return lines.join("\n");
}
