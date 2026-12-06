# Domain ownership

Each row owns its writes. Every tenant-domain command requires a verified principal, organization and resource policy. Read projections carry tenant scope and provenance. Cross-domain references use published IDs. Phase 3 supplies persistence/outbox and audit primitives, Phase 6 supplies enforcement before product routes, and earlier phases use private or development-only interfaces where prerequisites are absent.

| Domain | Phase | Entities | Responsibility | Dependencies | Failure behavior |
| --- | --- | --- | --- | --- | --- |
| Identity | 4–5 | Users, Credentials, Sessions, Factors | Verify identity and manage recovery | — | Fail closed |
| Organizations and permissions | 6 | Organizations, Memberships, Teams, Roles | Resolve tenant and permissions | Identity | Deny absent or stale membership |
| Mission Control | 9 | Read projections | Aggregate authorized queues and incident counts | Alerts, Incidents | Show stale timestamps |
| Ingestion and normalization | 10 | Sources, Raw Events, Events | Authenticate, validate, normalize and deduplicate | Organizations | Backpressure and quarantine |
| Alert triage and risk | 11 | Alerts, Assignments, Risk Assessments | Route findings and explain priorities | Ingestion | Keep last score labeled stale |
| Incidents | 12 | Incidents, Incident Alerts, Tasks, Notes | Group alerts and manage response | Alerts | Reject stale mutations |
| Timeline | 13 | Timeline Entries | Order and annotate evidence-backed events | Incidents | Flag uncertain timestamps |
| Graph | 14 | Entities, Edges | Explore bounded relationships with provenance | Incidents | Trim with explicit truncation |
| Evidence | 15 | Evidence, Evidence Access | Quarantine, preserve and export objects | Incidents | Deny access until verified |
| Threat intelligence and IOC | 16 | Indicators, Intel Sources, Reputation, Watchlists | Normalize and score provider observations | Organizations | Use labeled stale observations |
| MITRE ATT&CK | 17 | ATT&CK Objects, Mappings | Version catalog and internal references | Organizations | Keep last validated catalog |
| Correlation | 18 | Correlation Groups, Members | Link signals within tenant and time window | Alerts, Ingestion | Retry bounded jobs |
| Hunting and log explorer | 19 | Saved Hunts, Events | Filter with typed bounded predicates | Ingestion | Timeout and return limit status |
| Detection engineering | 20 | Rules, Rule Versions, Rule Tests | Parse, test, approve, activate and roll back | Ingestion, ATT&CK | Keep previous active rules |
| SOAR builder | 21 | Playbooks, Playbook Versions | Validate and version typed DAGs | Organizations | Reject invalid graph |
| SOAR execution | 22 | Executions, Steps, Approvals | Simulate or execute approved defensive actions | SOAR builder, Incidents | Pause when outcome uncertain |
| Assets and integrations | 23 | Assets, Integrations, Health Records | Manage inventory and provider configuration | Organizations | Circuit-break failed providers |
| Training | 24 | Scenarios, Attempts, Scores | Evaluate synthetic investigations | Organizations | Reset sandbox attempt |
| Reporting and collaboration | 25 | Reports, Notifications | Publish scoped summaries and alerts | Incidents, Alerts | Retain queued status |
| Administration and audit | 3, 6, 26 | Audit Events, Health Records | Capture audit from foundation and expose permitted views | Organizations | Fail closed for unauditable privileged mutations |
| Optional AI | 26 | AI Runs | Summarize selected redacted material for review | Incidents | Disable or fall back to manual |
| Optional EviNexus | 26 | Exchange Receipts | Exchange approved manifests via adapter | Evidence | Retain local evidence and reconcile receipts |


Detection and correlation submit findings through an Alerts-facing application port in later phases. Alerts consumes the finding envelope without importing either producer. Initial asset scoring uses an explicit unknown asset until Phase 23. Incident evidence, graph and timeline extend case policy once implemented. Training uses synthetic copies and separate infrastructure. Public marketing, 48-page placement, accessibility, security review and release work remain in the roadmap.
