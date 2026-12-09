import { csrfToken, RequestError } from "./organizations";
export type Severity = "info" | "low" | "medium" | "high" | "critical";
export type EventCategory = "authentication" | "network" | "endpoint" | "application" | "system";
export type TelemetryEvent = { id: string; source: string; category: EventCategory; severity: Severity; occurred_at: string; received_at: string };
export type MissionSummary = { window_hours: number; received: number; severity: {severity: Severity; count: number}[] };
export async function socRequest<T>(tenant: string, action: SocAction, options: {payload?: Record<string, unknown>; offset?: number; id?: string; signal?: AbortSignal} = {}): Promise<T> {
  const headers: Record<string, string> = { Accept: "application/json" };
  if (options.payload) { headers["Content-Type"] = "application/json"; headers["X-NocTyraX-Request"] = "1"; headers["X-CSRF-Token"] = await csrfToken(); }
  const params = new URLSearchParams();
  if (options.offset !== undefined) { params.set("limit", "50"); params.set("offset", String(options.offset)); }
  if (options.id !== undefined) params.set("id", options.id);
  const query = params.size ? `?${params.toString()}` : "";
  const response = await fetch(`/api/soc/${encodeURIComponent(tenant)}/${action}${query}`, { method: options.payload ? "POST" : "GET", headers, body: options.payload ? JSON.stringify(options.payload) : undefined, cache: "no-store", signal: options.signal });
  const result = await response.json().catch(() => ({}));
  if (!response.ok) throw new RequestError(response.status, result.title ?? "Request failed");
  return result as T;
}

export type OperationalView = "detection" | "alerts" | "incidents" | "evidence" | "responses" | "reports" | "audit";
export type IntelligenceView = "intelligence" | "attack";
export const intelligenceTitles: Record<IntelligenceView, string> = { intelligence: "Threat intelligence", attack: "MITRE ATT&CK" };
export type IntelligenceAction = "indicators" | "indicator-observations" | "indicator-create" | "indicator-retire" | "indicator-link" | "attack-catalog" | "attack-assessments" | "attack-assess";
export type SocAction = StudioAction | AdvancedAction | IntelligenceAction | "events" | "summary" | "operations-summary" | OperationalView | "graph" | "backfill" | "triage" | "assign" | "incident-create" | "incident-close" | "evidence-capture" | "response-request" | "response-decide" | "report-generate";
export const operationalTitles: Record<OperationalView, string> = {
  detection: "Detection engine", alerts: "Alert queue", incidents: "Incident investigations",
  evidence: "Evidence vault", responses: "Response approvals", reports: "Reports", audit: "Organization audit",
};
export type OperationalItem = {
  id: string; created_at: string; event_id?: string; rule_code?: string; severity?: Severity;
  risk_score?: number; source?: string; category?: EventCategory; state?: string; assigned_to?: string | null; updated_at?: string;
  alert_id?: string; closed_at?: string | null; incident_id?: string; snapshot?: string;
  sha256?: string; integrity_valid?: boolean; kind?: string; requested_by?: string;
  decided_by?: string | null; decided_at?: string | null; counts?: Record<string, number>;
  actor_id?: string; action?: string; outcome?: string; request_id?: string;
};
export type Investigation = {
  incident_id: string; incident_state: string; incident_created_at: string;
  alert_id: string; rule_code: string; alert_state: string; severity: Severity; risk_score: number;
  alert_created_at: string; event_id: string; source: string; category: EventCategory;
  occurred_at: string; received_at: string;
};

export type OperationsSummary = { alerts?: {total:number;open:number}; incidents?: {total:number;open:number} };

export const advancedTitles = {"correlation": "Event correlation", "hunt": "Threat hunting", "sigma": "Sigma rule lab", "playbooks": "SOAR playbooks", "playbook-runs": "Response execution", "assets": "Asset inventory", "integrations": "Integration registry", "training": "Training lab"} as const;
export type AdvancedView = keyof typeof advancedTitles;
export type AdvancedAction = "correlation" | "hunt-saved" | "sigma-rules" | "playbooks" | "playbook-runs" | "assets" | "integrations" | "training-catalog" | "training-attempts" | "hunt-query" | "hunt-save" | "hunt-run" | "sigma-save" | "sigma-test" | "playbook-save" | "playbook-request" | "playbook-decide" | "playbook-execute" | "asset-register" | "integration-register" | "training-submit";
export function isAdvancedView(view: string): view is AdvancedView { return Object.prototype.hasOwnProperty.call(advancedTitles, view); }

export const studioTitles = { analytics: "Reporting studio", collaboration: "Case collaboration", custody: "Evidence custody", assurance: "Security assurance" } as const;
export type StudioView = keyof typeof studioTitles;
export type StudioAction = "studio-report-kinds" | "studio-reports" | "studio-report-generate" | "studio-report-open" | "case-notes" | "case-tasks" | "case-inbox" | "case-note-add" | "case-task-add" | "case-task-change" | "evidence-files" | "evidence-file-add" | "evidence-file-export" | "studio-admin";
export function isStudioView(view: string): view is StudioView { return Object.prototype.hasOwnProperty.call(studioTitles, view); }
