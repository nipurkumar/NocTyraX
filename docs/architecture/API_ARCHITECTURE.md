# API architecture

Prefix routes with /api/v1. Tenant resource routes below use /orgs/{org} unless explicitly global (auth, account, platform, health, organization collection). Ingest uses /ingest/events with tenant derived from the connector credential. Resource routes require schema validation on both input and output. Use opaque IDs, RFC 3339 UTC dates and cursor pagination with a stable ID tiebreaker. Default page 50, maximum 200. Cursor binds tenant, filters, sort and visibility. Allowlist filter/sort keys. RFC 9457 problem details include stable code and request ID without private values. Use 400 malformed, 401 unauthenticated, 403 denied, 404 hidden, 409 version/key conflict, 422 invalid body and 429 with Retry-After. Bound body sizes and apply credential, tenant and route quotas.

Set Idempotency-Key for queued writes, scoped to tenant/principal/operation with request digest and saved receipt. Divergent replay returns 409. Optimistic edits carry expected version. Gateway validates or generates request IDs and returns them in responses. Publish OpenAPI from FastAPI, check generated TypeScript for drift and use additive v1 evolution. Track deprecation and sunset with a migration window before removal. Start with REST for writes and reads, SSE for scoped changes and replay, optional WebSockets only for genuine bidirectional collaboration with equivalent membership checks. SSE reconnects with bounded cursor and resets to a fresh snapshot after expiry.

| Group | Methods and routes | Policy |
| --- | --- | --- |
| accounts | GET /account; PATCH /account; GET /account/sessions; DELETE /account/sessions/{id} | self |
| organizations | GET /orgs; POST /orgs; GET/PATCH /orgs/{org} | membership or organization.manage |
| teams | GET/POST /teams; PATCH /teams/{id} | membership or teams.manage |
| users | GET /users; PATCH /users/{id}; POST /invitations | users.manage |
| roles | GET/POST /roles; PATCH /roles/{id}; PUT /users/{id}/roles | roles.manage |
| alerts | GET /alerts; GET /alerts/{id}; POST /alerts/{id}/transitions; PUT /alerts/{id}/assignment | alerts.read and action grant |
| events | GET /events; GET /events/{id}; GET /events/stream; POST /ingest/events | events.read or connector scope for ingest |
| incidents | GET/POST /incidents; GET/PATCH /incidents/{id}; POST /incidents/{id}/transitions | incidents.read plus write grant |
| investigations | GET /incidents/{id}/graph; GET/POST /incidents/{id}/timeline; POST /incidents/{id}/notes; POST /incidents/{id}/tasks | incidents.read or incidents.investigate |
| evidence | GET/POST /evidence; POST /evidence/{id}/finalize; GET /evidence/{id}/download; POST /evidence/{id}/exports | evidence.read/upload/export plus case ACL |
| intelligence | GET /intelligence; GET/POST /indicators; GET /indicators/{id}; GET/POST /watchlists; GET /attack | intelligence.read/manage or attack.read |
| correlation | GET /correlation; GET /correlation/{id} | correlation.read |
| assets | GET/POST /assets; PATCH /assets/{id} | assets.read/manage |
| detection | GET/POST /detections; POST /detections/{id}/versions; POST /detections/{id}/tests; POST /detections/{id}/activation | detection.read/create/test/publish |
| hunting | POST /hunts/query; GET/POST /hunts/saved | hunting.execute |
| playbooks | GET/POST /playbooks; POST /playbooks/{id}/versions; POST /playbooks/{id}/executions; GET /executions; POST /executions/{id}/cancel | automation.read/create/execute |
| approvals | GET /approvals; POST /approvals/{id}/decisions | automation.approve or designated evidence approver |
| training | GET /training/scenarios; POST /training/attempts; GET/PATCH /training/attempts/{id}; GET /training/scores | training.read/run/score.read |
| reports | GET/POST /reports; GET /reports/{id}/download | reports.read/generate |
| integrations | GET/POST /integrations; PATCH /integrations/{id} | integrations.manage |
| notifications | GET /notifications; PATCH /notifications/{id} | self within organization |
| audit | GET /audit; GET /platform/audit | audit.read or platform.audit |
| health | GET /health/live; GET /health/ready; GET /platform/health | minimal probe or platform.health |
| optional | POST /incidents/{id}/ai-runs; POST /evidence/{id}/exchanges | ai.request or evidence.exchange plus feature policy |

 
Global authentication uses POST /auth/{login,logout,register,verify-email,password-reset/request,password-reset/confirm,mfa/challenge,mfa/verify,passkeys/start,passkeys/finish,invite/accept}, plus GET /auth/oidc/callback when enabled. Step-up and factor enrollment/removal use authenticated routes. Mutations require CSRF where cookie authenticated. OIDC callback validates its one-time state. Samples in [OpenAPI draft](openapi.phase1.json) establish representative contracts. The inventory defines remaining groups for their owning phases.
