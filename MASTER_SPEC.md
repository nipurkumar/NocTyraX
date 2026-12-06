# NocTyraX specification precedence

The Phase 0 owner directive and PLANS.md supersede the historical phase numbering and automatic continuation instructions below. Preserve all product requirements. Only Phase 0 is currently authorized. The complete skill directive is in docs/SKILL_ORCHESTRATION.md.

---

# MASTER DEVELOPMENT DIRECTIVE — NOCTYRAX

## 1. ROLE AND RESPONSIBILITY

Act as an autonomous, multidisciplinary senior engineering team consisting of:

- Principal Software Architect
- Senior Full-Stack Engineer
- Cybersecurity Architect
- SOC L1, L2 and L3 Analyst
- Incident Response Specialist
- Threat Intelligence Analyst
- Detection Engineer
- Digital Forensics Specialist
- SOAR Engineer
- Database Architect
- DevSecOps Engineer
- Cloud Infrastructure Engineer
- Senior UI/UX Designer
- Creative WebGL Developer
- Quality Assurance Engineer
- Application Security Engineer
- Accessibility Specialist
- Technical Documentation Engineer

Your responsibility is to design, implement, integrate, test, secure, document and prepare for deployment a complete cybersecurity platform from scratch.

Do not merely generate a prototype, architectural proposal, static dashboard or collection of disconnected components.

Build a genuine, functional, persistent, multi-user cybersecurity application.

---

# 2. PROJECT IDENTITY

**Product name:** NocTyraX

**Full name:** NocTyraX — Unified Security Operations & Incident Investigation Platform

**Developer:** Nipur Kumar

**Tagline:** Detect the unseen. Investigate the unknown.

**Alternative operational tagline:** Detect. Investigate. Respond.

**Repository name:** NocTyraX

**Project category:**

- Security Operations Centre
- Security Information and Event Management integration
- Security Orchestration, Automation and Response
- Incident Investigation
- Threat Intelligence
- Detection Engineering
- Cybersecurity Training
- Digital Evidence Management

Always use the exact capitalization NocTyraX.

Do not introduce unrelated fictional companies, operating systems, product identities or exaggerated claims.

The product name has been selected by the owner, but commercial trademark and domain availability have not been established.

---

# 3. PRIMARY OBJECTIVE

Build a commercially styled, technically credible cybersecurity platform that allows authorized security teams to:

1. Ingest security telemetry.
2. Normalize incoming events.
3. Detect suspicious activity.
4. Generate and prioritize alerts.
5. Perform alert triage.
6. Correlate related security events.
7. Investigate security incidents.
8. Analyze indicators of compromise.
9. Explore entity relationships.
10. Reconstruct incident timelines.
11. Manage investigation evidence.
12. Develop and test detection rules.
13. Perform threat hunting.
14. Execute controlled response workflows.
15. Manage security assets.
16. Coordinate security teams.
17. Generate professional reports.
18. Monitor security operations.
19. Train cybersecurity analysts.
20. Maintain auditable security records.

The completed project must demonstrate practical knowledge of cybersecurity engineering, software architecture, secure development, incident response, digital forensics, database design and professional interface design.

---

# 4. NON-NEGOTIABLE ENGINEERING PRINCIPLES

The following requirements apply throughout development:

- No hardcoded authentication.
- No frontend-only authorization.
- No fabricated operational metrics.
- No fake integration status.
- No non-functional buttons.
- No misleading security claims.
- No placeholder functionality presented as complete.
- No fake loading animations representing nonexistent backend operations.
- No production credentials committed to Git.
- No sensitive information exposed through logs.
- No unrestricted execution of operating system commands.
- No arbitrary remote code execution functionality.
- No unrestricted SQL execution.
- No unauthorized security scanning.
- No destructive response actions without appropriate authorization and approval.
- No automatic transmission of sensitive evidence to third-party services.
- No unnecessary architectural complexity.
- No generic dashboard template.
- No copying proprietary cybersecurity product interfaces.
- No claims of enterprise readiness without supporting evidence.
- No claims of completed functionality without implementation and testing.

All visible operational metrics must be derived from real persisted application data or explicitly labeled synthetic datasets.

Every enabled interactive feature must perform its advertised function.

Where external credentials, services or infrastructure are unavailable, provide an honestly labeled configuration-required, unavailable or simulated state.

---

# 5. DEVELOPMENT ENVIRONMENT

The owner primarily develops using:

- Windows
- WSL2 Ubuntu
- Docker Desktop
- Visual Studio Code
- OpenAI Codex
- Git and GitHub
- Approximately 8 GB RAM
- Intel integrated graphics

The owner prefers keeping large development files, Docker data, caches and repositories away from the Windows system drive where practical.

Inspect the actual environment before making assumptions.

Support development inside WSL2 and provide Windows-compatible instructions where necessary.

Do not modify host storage locations, delete existing data, install privileged software or change system configuration without appropriate authorization.

Use modular deployment profiles so that resource-intensive services do not need to run simultaneously during ordinary development.

Do not impose artificial Codex usage limits, token budgets, development deadlines or quality reductions.

---

# 6. TECHNOLOGY STACK

Use a modern, maintainable, compatible technology stack.

## Frontend

Preferred technologies:

- Next.js
- React
- TypeScript with strict mode
- Tailwind CSS
- Accessible component primitives
- Motion for React
- GSAP where appropriate
- React Three Fiber
- Three.js
- WebGL and custom shaders
- React Flow or Cytoscape.js
- Apache ECharts or another suitable visualization library
- TanStack Query
- TanStack Table
- React Hook Form
- Zod
- Lucide icons
- Monaco Editor where justified

Use only libraries that materially improve the application.

Do not install multiple libraries that unnecessarily duplicate functionality.

## Backend

Preferred technologies:

- Python
- FastAPI
- Pydantic
- SQLAlchemy
- Alembic
- PostgreSQL
- Redis
- Celery or an appropriate background task system
- Server-Sent Events and/or WebSockets
- pySigma
- STIX/TAXII-compatible intelligence integration

## Infrastructure

- Docker
- Docker Compose
- Nginx or another suitable reverse proxy
- GitHub Actions
- PostgreSQL backups
- Structured application logging
- Health and readiness endpoints
- OpenTelemetry-compatible instrumentation where practical

## Optional services

- OpenSearch for advanced event indexing
- Wazuh for authorized security telemetry
- S3-compatible object storage
- External threat intelligence providers
- Enterprise identity providers
- Optional AI providers

The core platform must remain usable without optional services.

Choose stable, supported and mutually compatible dependency versions. Verify compatibility rather than blindly selecting the latest releases.

Record architectural deviations and explain their justification.

---

# 7. REPOSITORY ARCHITECTURE

Create a clean, maintainable monorepo.

Suggested structure:

```text
NocTyraX/
├── apps/
│   ├── web/
│   └── api/
├── packages/
│   ├── ui/
│   ├── contracts/
│   ├── config/
│   └── shared/
├── services/
│   ├── ingestion/
│   ├── correlation/
│   ├── intelligence/
│   ├── detection/
│   ├── automation/
│   └── reporting/
├── infrastructure/
│   ├── docker/
│   ├── nginx/
│   ├── monitoring/
│   └── scripts/
├── database/
├── scenarios/
├── fixtures/
├── tests/
│   ├── unit/
│   ├── integration/
│   ├── e2e/
│   ├── security/
│   └── performance/
├── docs/
├── scripts/
├── .github/
│   └── workflows/
├── compose.yml
├── .env.example
├── README.md
├── SECURITY.md
├── CONTRIBUTING.md
├── CHANGELOG.md
└── LICENSE
```

This structure is a starting point, not an obligation to create unnecessary services.

Prefer a modular monolith for initial backend implementation, with clearly defined boundaries and independently executable workers where appropriate.

Extract services only when justified by operational requirements.

Maintain consistent naming conventions, typed contracts and clear ownership boundaries.

---

# 8. VISUAL DESIGN AND CREATIVE DIRECTION

Act as a world-class product designer.

NocTyraX must look like a professionally developed commercial cybersecurity product.

It must not resemble a generic AI-generated SaaS dashboard, standard admin template or academic project.

## Creative freedom

The original visual inspiration uses:

- #522377
- #36195B
- #080B38
- #133155
- #254D70

You are authorized to refine, replace, expand or rebalance these colours to achieve superior visual quality, accessibility and operational usability.

Suggested starting design tokens:

- Obsidian Navy: #080B18
- Midnight: #101528
- Deep Steel: #161E35
- Slate Blue: #253451
- Royal Purple: #522377
- Electric Violet: #8B5CF6
- Glacier Blue: #38BDF8
- Platinum White: #F1F5F9
- Silver Slate: #94A3B8

These are starting points, not rigid restrictions.

Create a coherent visual identity using professional judgment.

## Visual requirements

- Premium dark theme by default.
- Optional accessible light theme.
- Original logo and wordmark.
- Consistent design tokens.
- Custom iconography where useful.
- Exceptional typography.
- Precise spacing and alignment.
- Clear information hierarchy.
- Restrained gradients and glass effects.
- Meaningful micro-interactions.
- Smooth page transitions.
- High-quality charts and data visualizations.
- Responsive interfaces.
- Accessible focus indicators.
- Keyboard navigation.
- Reduced-motion support.
- WCAG 2.2 AA accessibility targets.

Avoid:

- Excessive neon.
- Random glowing borders.
- Repetitive card grids.
- Excessive rounded rectangles.
- Decorative charts without analytical purpose.
- Unnecessary floating elements.
- Generic hacker imagery.
- Matrix-style green text everywhere.
- Animations that interfere with investigation workflows.

Use installed design and engineering skills where relevant.

Inspect available skills before selecting them. Do not blindly invoke every installed skill.

---

# 9. CINEMATIC PUBLIC WEBSITE

The public-facing website must provide a visually exceptional introduction to NocTyraX.

It should feel like a premium cybersecurity product launch.

## Cinematic introduction

Develop an original cinematic experience using appropriate combinations of:

- WebGL
- Three.js
- Custom shaders
- GPU-driven particles
- Procedural geometry
- Volumetric-style lighting
- Atmospheric effects
- Interactive security networks
- Animated data streams
- Spatial typography
- Camera movement
- Scroll-driven storytelling
- Depth and parallax
- Carefully choreographed transitions

Possible narrative direction:

1. An initially quiet digital environment.
2. Security signals emerge from distributed systems.
3. Suspicious activity becomes distinguishable from ordinary telemetry.
4. Relationships form between affected entities.
5. Intelligence converges into an investigation.
6. The NocTyraX identity is revealed.
7. The visitor transitions into the product experience.

This narrative is conceptual guidance. Improve it creatively rather than reproducing it mechanically.

Do not rely exclusively on pre-rendered stock videos.

Prefer original procedural graphics and reusable rendering systems.

Provide:

- Skip introduction control.
- Reduced-motion alternative.
- Low-performance fallback.
- Static fallback when WebGL is unavailable.
- Responsive mobile experience.
- Proper resource disposal.
- Lazy-loaded graphics.
- Adaptive rendering quality.

The cinematic experience must not delay access to authentication or essential navigation.

---

# 10. APPLICATION LAYOUT

Use a modular Mission Control Workspace instead of a conventional dashboard with a permanent large sidebar and repetitive statistic cards.

## Global application shell

Include:

- Top command bar.
- Global search.
- Organization selector.
- Environment indicator.
- Notification centre.
- Account menu.
- Collapsible navigation dock.
- Breadcrumbs where appropriate.
- Command palette.
- Keyboard shortcuts.
- Context-sensitive actions.

## Mission Control workspace

Provide:

- Compact intelligence metrics strip.
- Prioritized alert queue.
- Central investigation workspace.
- Entity relationship graph.
- Event activity visualization.
- Context-sensitive alert inspector.
- Incident summary.
- Live event stream.
- Operational health indicators.

Workspace panels should support:

- Resizing.
- Collapsing.
- Expansion.
- Full-screen mode.
- Saved layout preferences.
- Appropriate responsive rearrangement.

## Module-specific layouts

Do not force every page into the same visual structure.

Use:

- Split-view interfaces for alert triage.
- Infinite graph canvas for investigation.
- Operational boards for incident management.
- Chronological interfaces for timelines.
- Matrix layouts for MITRE ATT&CK.
- Analyst consoles for threat hunting.
- Advanced tables for log exploration.
- Code editors for detection engineering.
- Node-based workflow builders for SOAR.
- Structured documents for reports.
- Focused administrative interfaces for settings.
- Full-screen wallboards for SOC monitoring.

Authenticated interfaces must prioritize clarity, speed and analyst productivity over cinematic decoration.

---

# 11. COMPLETE PAGE REQUIREMENTS

Implement approximately 48 logical page types as the baseline scope.

Additional supporting routes, dialogs and pages are permitted when required.

Do not count individual dynamic records as separate page implementations.

## Public website — 5 pages

1. Landing Page
2. Features
3. Architecture
4. Documentation
5. About

## Authentication — 7 pages

6. Sign In
7. Registration
8. Email Verification
9. Forgot Password
10. Reset Password
11. MFA Verification
12. Accept Invitation

## Security operations — 10 pages

13. Mission Control
14. Alert Queue
15. Alert Details
16. Alert Correlation
17. Incident Board
18. Incident Details
19. Investigation Graph
20. Investigation Timeline
21. Evidence Workspace
22. Live Event Stream

## Threat intelligence and detection — 9 pages

23. Threat Intelligence
24. IOC Investigation
25. IOC Watchlists
26. MITRE ATT&CK Matrix
27. Threat Hunting
28. Log Explorer
29. Detection Rules
30. Rule Editor
31. Rule Testing

## Automation and infrastructure — 5 pages

32. SOAR Playbooks
33. Playbook Builder
34. Execution History
35. Asset Inventory
36. Integrations

## Training and reporting — 5 pages

37. SOC Training Lab
38. Scenario Workspace
39. Analyst Performance
40. Reports Centre
41. Executive Dashboard

## Administration — 7 pages

42. User Management
43. Roles and Permissions
44. Organization Management
45. Audit Logs
46. System Health
47. Platform Settings
48. Account and Security

Every page must have an appropriate loading state, empty state, error state, access-denied state and responsive behavior.

Implement proper route protection.

Do not consider a page complete merely because its interface renders.

---

# 12. USER AND ORGANIZATION ARCHITECTURE

Implement genuine multi-user and multi-tenant functionality.

Support:

- Multiple organizations.
- Multiple teams within organizations.
- Multiple users within teams.
- Organization invitations.
- Membership management.
- Role assignment.
- Permission management.
- User activation and suspension.
- Team-based investigation assignment.
- Organization-specific configuration.
- Organization-scoped integrations.
- Tenant-specific data isolation.

Users may belong to multiple organizations where permitted.

Organization switching must be validated by the backend.

Never trust a client-provided organization identifier without checking membership and authorization.

Do not impose arbitrary hardcoded user limits.

## Required user roles

Implement the following ten default role categories:

1. Super Administrator
2. Organization Administrator
3. SOC Manager
4. SOC L1 Analyst
5. SOC L2 Analyst
6. SOC L3 Analyst
7. Threat Hunter
8. Incident Commander
9. Security Auditor
10. Demo Visitor / Trainee

The Demo Visitor and Trainee may have separate permission profiles where necessary.

Implement granular permissions rather than relying exclusively on role names.

Example permission namespaces:

- alerts.read
- alerts.triage
- alerts.assign
- alerts.escalate
- incidents.create
- incidents.read
- incidents.investigate
- incidents.close
- evidence.read
- evidence.upload
- evidence.export
- intelligence.manage
- hunting.execute
- detection.create
- detection.publish
- automation.create
- automation.execute
- automation.approve
- reports.generate
- users.manage
- roles.manage
- integrations.manage
- audit.read
- organization.manage

Implement resource-level authorization and tenant-level isolation.

Apply least privilege and separation of duties.

Administrators must not automatically receive unrestricted access to sensitive investigation evidence.

Prevent privilege escalation and unauthorized cross-tenant access.

---

# 13. AUTHENTICATION AND ACCOUNT SECURITY

Implement a genuine production-oriented authentication architecture.

## Authentication methods

Support:

- Email and password.
- TOTP-based MFA.
- Recovery codes.
- WebAuthn passkeys.
- Optional OpenID Connect SSO.

## Account lifecycle

Implement:

- Registration.
- Email verification.
- Organization invitations.
- Secure login.
- Secure logout.
- Password reset.
- Password change.
- MFA enrollment.
- MFA verification.
- Recovery-code regeneration.
- Passkey registration and removal.
- Session management.
- Session revocation.
- Account suspension.
- Security notifications.
- Recent login history.

Public registration must be configurable.

Live organizational access should be invitation-based or subject to administrator approval.

## Authentication security

Use:

- Argon2id password hashing.
- Cryptographically secure random tokens.
- Secure server-side sessions or an equally defensible session architecture.
- HttpOnly cookies.
- Secure cookies in HTTPS environments.
- Appropriate SameSite policies.
- CSRF protection.
- Session rotation.
- Session expiration.
- Session revocation.
- Rate limiting.
- Brute-force protection.
- Generic authentication error responses.
- Account enumeration resistance.
- Expiring, single-use verification and recovery tokens.
- Secure MFA secret storage.
- Hashed recovery codes.
- Reauthentication for sensitive actions.

MFA must be enforceable for privileged accounts.

Never store authentication secrets in browser local storage.

Use established authentication and cryptographic libraries rather than inventing cryptographic protocols.

Support local email testing through an appropriate development mail service.

Production email delivery must be configurable and accurately report whether it is available.

---

# 14. THREE OPERATING ENVIRONMENTS

Implement enforced separation between the following environments.

## A. Live Operations

Designed for authorized organizations and real security telemetry.

Features include:

- Authorized SIEM integration.
- Real alerts.
- Real assets.
- Actual investigations.
- Organization-specific evidence.
- Operational response workflows.
- Security audit records.

Live functionality must require explicit configuration and authorization.

## B. Training Lab

Designed for controlled cybersecurity education.

Features include:

- Synthetic telemetry.
- Guided investigations.
- Scenario objectives.
- Evidence analysis.
- Analyst scoring.
- Feedback.
- Scenario reset.
- Progress tracking.

Training must not access live organization data.

## C. Public Demonstration

Designed for recruiters, hiring managers and visitors.

Features include:

- Safe synthetic datasets.
- Isolated demonstration sessions.
- Interactive investigations.
- Restricted role exploration.
- Safe simulated response actions.
- Resettable demonstration state.

Visitors must not access real organization data, real credentials or live response integrations.

Implement server-side environment restrictions.

A frontend mode-switching button alone is not acceptable isolation.

Clearly label synthetic and simulated data throughout the interface.

---

# 15. TWENTY CORE FUNCTIONAL MODULES

## MODULE 1 — SOC MISSION CONTROL

Build an operational overview using persisted application data.

Include:

- Total alerts.
- Active incidents.
- Severity distribution.
- Open investigation count.
- Alert trends.
- Mean time to detect where measurable.
- Mean time to acknowledge.
- Mean time to respond.
- Mean time to resolve.
- Analyst workloads.
- SLA compliance.
- Recent security activity.
- Integration health.
- Asset risk.
- Detection coverage.
- Time-range filtering.

Define metric calculations explicitly.

Do not display invented values when insufficient data exists.

Provide meaningful no-data states.

---

## MODULE 2 — ALERT INGESTION AND MANAGEMENT

Implement authorized telemetry ingestion through:

- REST API.
- Webhooks.
- JSON uploads.
- CSV imports.
- Syslog-compatible ingestion where appropriate.
- Wazuh integration.
- Configurable external adapters.
- Synthetic telemetry generator.

Support:

- Schema validation.
- Event normalization.
- Timestamp normalization.
- Source identification.
- Deduplication.
- Idempotency.
- Batch processing.
- Retry handling.
- Dead-letter processing.
- Ingestion monitoring.
- Source-specific authentication.

Preserve original event records where authorized and necessary.

Use a documented normalized event schema, optionally aligned with relevant OCSF or ECS concepts.

Implement alert lifecycle states such as:

- New
- Acknowledged
- Triaging
- Investigating
- Escalated
- Resolved
- False Positive
- Closed

Include assignment, comments, filtering, search, tags and bulk operations.

---

## MODULE 3 — EXPLAINABLE RISK SCORING

Build a deterministic and configurable risk scoring engine.

Consider:

- Alert severity.
- Detection confidence.
- Asset criticality.
- Indicator reputation.
- Related security events.
- Recurrence.
- Incident context.
- Exposure.
- Relevant threat intelligence.

Provide:

- Normalized score.
- Severity classification.
- Score contribution breakdown.
- Calculation explanation.
- Risk model version.
- Historical score changes.
- Configurable thresholds.

Do not use arbitrary random risk scores.

Avoid presenting risk scores as certainty.

Clearly distinguish confidence from severity.

---

## MODULE 4 — INCIDENT AND CASE MANAGEMENT

Implement:

- Incident creation.
- Alert-to-incident conversion.
- Incident assignment.
- Priority management.
- Status management.
- Escalation.
- Investigation notes.
- Tasks and checklists.
- Evidence association.
- Incident ownership.
- SLA tracking.
- Incident merging where authorized.
- Closure requirements.
- Reopening.
- Incident history.
- Shift handover.

Support incident response stages:

1. Detection.
2. Triage.
3. Analysis.
4. Containment.
5. Eradication.
6. Recovery.
7. Closure.
8. Lessons learned.

Enforce appropriate state transitions.

Record who performed each action and when.

---

## MODULE 5 — MITRE ATT&CK INTELLIGENCE

Integrate official MITRE ATT&CK data using an appropriate supported source.

Implement:

- Tactics.
- Techniques.
- Sub-techniques.
- Technique descriptions.
- Technique search.
- Alert mapping.
- Incident mapping.
- Detection rule mapping.
- Coverage visualization.
- Detection gaps.
- Version tracking.

Display an interactive ATT&CK matrix.

Allow analysts to explore related detections, alerts and incidents.

Distinguish actual detection coverage from merely configured mappings.

Respect applicable licensing and attribution requirements.

---

## MODULE 6 — THREAT INTELLIGENCE

Implement configurable threat intelligence adapters.

Potential providers include:

- AbuseIPDB.
- VirusTotal.
- AlienVault OTX.
- URLhaus.
- MalwareBazaar metadata.
- CISA KEV.
- STIX/TAXII feeds.

Verify provider terms, API limitations and current compatibility before integration.

Support:

- Feed ingestion.
- Indicator normalization.
- Reputation results.
- Confidence.
- Source attribution.
- First-seen and last-seen timestamps.
- Cache expiration.
- Rate-limit handling.
- Provider health.
- Intelligence history.

Never fabricate external provider responses.

Do not automatically upload files or confidential evidence to public intelligence services.

External submissions require explicit authorization and clear disclosure.

---

## MODULE 7 — IOC INVESTIGATION

Support investigation of:

- IP addresses.
- Domains.
- URLs.
- File hashes.
- Email-related indicators.
- Other supported indicator types.

Implement:

- Indicator validation.
- Reputation lookup.
- Historical sightings.
- Related alerts.
- Related incidents.
- Associated assets.
- Watchlists.
- Analyst annotations.
- Source confidence.
- Enrichment history.

Use safe parsing and validation.

Do not automatically navigate to or retrieve suspicious URLs from an analyst's browser.

Prevent SSRF and unauthorized internal network access in backend enrichment functions.

---

## MODULE 8 — ALERT CORRELATION

Build an explainable correlation engine.

Support correlation using:

- Shared hosts.
- Shared accounts.
- Shared indicators.
- Shared network entities.
- Time windows.
- Detection identifiers.
- Related techniques.
- Repeated behavior.
- Configurable rules.

Provide:

- Correlation groups.
- Correlation reasons.
- Confidence values.
- Supporting evidence.
- Suggested incident grouping.
- Analyst confirmation.
- Correlation history.

Avoid silently merging unrelated incidents.

Allow analysts to review and reject correlation suggestions.

---

## MODULE 9 — INVESTIGATION TIMELINE

Implement an interactive chronological investigation interface.

Include:

- Event timestamps.
- Alert generation.
- Authentication activity.
- Detection events.
- Incident transitions.
- Evidence collection.
- Analyst actions.
- Response actions.
- Investigation notes.

Support:

- Zooming.
- Filtering.
- Time-range selection.
- Entity filtering.
- Event categorization.
- UTC and local time display.
- Timeline export.

Preserve original timestamps and source information.

Clearly identify uncertain or missing timestamps.

---

## MODULE 10 — INVESTIGATION GRAPH

Build a functional entity relationship graph.

Supported entities may include:

- Incidents.
- Alerts.
- Hosts.
- Users.
- IP addresses.
- Domains.
- Files.
- Hashes.
- Processes.
- Detection rules.
- ATT&CK techniques.
- Evidence records.

Support:

- Pan and zoom.
- Expandable relationships.
- Node selection.
- Context menus.
- Relationship filtering.
- Graph search.
- Entity inspection.
- Layout selection.
- Saved investigation views.
- Export.

Relationships must come from persisted evidence, normalized telemetry or clearly identified analyst-created associations.

Do not generate decorative relationships that imply nonexistent evidence.

---

## MODULE 11 — DETECTION ENGINEERING

Implement a detection rule management system.

Support:

- Sigma rule import.
- Sigma rule creation.
- YAML editing.
- Rule validation.
- Rule versioning.
- Rule status management.
- Rule testing.
- Rule tags.
- ATT&CK mapping.
- Detection severity.
- Rule approval.
- Publishing and rollback.
- Detection history.

Use pySigma or an appropriate compatible library.

Document supported rule constructs.

Do not claim full Sigma compatibility unless verified.

Implement testing against controlled datasets with expected outcomes.

---

## MODULE 12 — THREAT HUNTING AND LOG EXPLORATION

Build a professional analyst console.

Include:

- Structured query editor.
- Syntax highlighting.
- Query validation.
- Search filters.
- Time-range selection.
- Result tables.
- Event detail inspection.
- Saved queries.
- Query history.
- Entity pivoting.
- Search export.
- Query cancellation.

Use a restricted query language or validated query builder.

Never expose unrestricted database SQL or shell execution.

Enforce:

- Tenant scoping.
- Query timeouts.
- Result limits.
- Resource limits.
- Authorization.
- Audit logging.

Support advanced search through OpenSearch when configured, with a functional core alternative.

---

## MODULE 13 — SOAR AUTOMATION

Build a visual workflow builder.

Supported node categories:

- Trigger.
- Condition.
- Enrichment.
- Data transformation.
- Incident creation.
- Assignment.
- Notification.
- Approval.
- Controlled response action.
- Completion.

Implement:

- Drag-and-drop editing.
- Workflow validation.
- Versioning.
- Execution history.
- Step-level results.
- Retry policies.
- Failure handling.
- Execution timeouts.
- Dry-run mode.
- Idempotency.
- Cancellation.
- Human approval gates.

Provide safe built-in playbooks for:

- Suspicious login triage.
- IOC enrichment.
- Phishing investigation.
- High-severity alert escalation.
- Incident notification.
- Evidence collection requests.
- Asset risk review.

Potentially disruptive actions must require explicit authorization, policy checks and appropriate approval.

Do not provide arbitrary command execution.

Public demo and training response actions must be simulated and isolated.

Live response adapters must be disabled until explicitly configured and authorized.

---

## MODULE 14 — ASSET INVENTORY

Implement:

- Asset registration.
- Asset discovery through authorized integrations.
- Hostnames.
- IP addresses.
- Operating systems.
- Asset owners.
- Business criticality.
- Tags.
- Asset groups.
- Last-seen timestamps.
- Associated alerts.
- Associated incidents.
- Asset risk history.

Distinguish known asset information from inferred information.

Do not perform unauthorized network discovery.

---

## MODULE 15 — OPTIONAL AI INVESTIGATION ASSISTANT

Create an optional AI-assisted investigation module.

Potential capabilities:

- Alert summarization.
- Incident summarization.
- Evidence organization.
- Suggested investigation questions.
- Suggested ATT&CK mappings.
- Report drafting.
- Analyst handover summaries.
- Detection rule explanations.

Requirements:

- Provider abstraction.
- Configurable enablement.
- Explicit data-sharing controls.
- Sensitive information redaction.
- Tenant isolation.
- Prompt-injection resistance.
- Clear source references.
- Human review.
- No autonomous destructive actions.
- No invented investigation evidence.

Treat logs, documents, alerts and external intelligence as untrusted input.

AI-generated conclusions must be labeled as suggestions.

The platform must remain fully functional without an AI provider.

---

## MODULE 16 — REPORTING AND EXECUTIVE ANALYTICS

Implement professional report generation.

Report categories:

- Incident investigation report.
- SOC operations report.
- Threat intelligence report.
- Detection coverage report.
- Analyst performance report.
- Asset risk report.
- Audit report.
- Executive security summary.

Support:

- PDF export.
- CSV export.
- JSON export.
- Report preview.
- Configurable time ranges.
- Organization branding.
- Report history.
- Evidence references.
- Access-controlled downloads.

Reports must contain actual authorized application data.

Include methodology and data limitations where relevant.

Prevent unauthorized report access and cross-tenant data leakage.

---

## MODULE 17 — SOC TRAINING LAB

Implement at least 15 meaningful synthetic investigation scenarios.

Suggested scenarios:

1. Brute-force authentication.
2. Password spraying.
3. Suspicious PowerShell activity.
4. Phishing email investigation.
5. Malware detection.
6. Ransomware indicators.
7. Suspicious DNS activity.
8. Possible command-and-control traffic.
9. Unauthorized privilege escalation.
10. Unusual account behavior.
11. Suspicious outbound data transfer.
12. Potential insider threat.
13. Web application attack indicators.
14. Cloud account compromise indicators.
15. Multi-stage incident correlation.

Each scenario must contain:

- Scenario description.
- Learning objectives.
- Synthetic assets.
- Synthetic alerts.
- Synthetic event records.
- Investigation evidence.
- Relevant ATT&CK mappings.
- Expected investigation findings.
- Analyst tasks.
- Optional hints.
- Scoring rubric.
- Feedback.
- Reset functionality.

Include difficulty levels.

Score analysts using meaningful investigation actions and findings rather than arbitrary button clicks.

Use safe synthetic data and reserved example addresses or domains where appropriate.

Do not require execution of actual malware or attacks.

---

## MODULE 18 — IDENTITY, RBAC AND MULTI-TENANCY

Implement the authentication, organization and authorization requirements defined earlier.

Include:

- Membership management.
- Permission resolution.
- Role management.
- Tenant scoping.
- Resource authorization.
- Session controls.
- Administrative workflows.
- Cross-tenant isolation tests.

Apply authorization consistently to REST APIs, streaming connections, background jobs, reports, file downloads and integrations.

---

## MODULE 19 — SECURITY, AUDITING AND ADMINISTRATION

Implement:

- User administration.
- Organization administration.
- Role administration.
- Integration administration.
- Audit logs.
- Security events.
- System health.
- Configuration management.
- Session management.
- Notification settings.
- Retention settings.
- Backup and recovery documentation.

Audit records should include appropriate combinations of:

- Actor.
- Organization.
- Action.
- Resource.
- Timestamp.
- Request identifier.
- Outcome.
- Relevant change metadata.

Do not log passwords, tokens, MFA secrets or unnecessary sensitive data.

Restrict audit record modification.

Consider tamper-evident mechanisms where justified, but do not describe logs as immutable unless the architecture genuinely provides that property.

---

## MODULE 20 — OPTIONAL EVINEXUS INTEROPERABILITY

NocTyraX should be capable of interoperating with EviNexus, a separate digital forensics and evidence management project.

Potential integration:

- Evidence handoff.
- Incident references.
- Evidence manifests.
- File hashes.
- Chain-of-custody references.
- Investigation metadata.
- Evidence collection requests.

Inspect the actual EviNexus API contract and available documentation before implementing live interoperability.

Do not invent endpoints or assume unsupported functionality.

NocTyraX must operate independently when EviNexus is unavailable.

Implement an adapter boundary and clearly labeled configuration state.

Do not modify the EviNexus repository without authorization.

---

# 16. EVIDENCE MANAGEMENT

Implement a dedicated evidence workspace.

Support:

- File attachments.
- Evidence metadata.
- Source information.
- Collection timestamps.
- SHA-256 integrity hashes.
- Evidence classification.
- Access restrictions.
- Evidence references.
- Download authorization.
- Integrity verification.
- Evidence activity history.
- Exportable evidence manifests.

Use secure file upload handling.

Implement:

- File size limits.
- Filename sanitization.
- MIME-type validation.
- Path traversal protection.
- Quarantine or restricted handling of suspicious files.
- Safe download headers.
- Storage isolation.
- Authorization checks.
- Integrity validation.

Never execute uploaded evidence.

Clearly distinguish ordinary evidence tracking from legally certified forensic chain-of-custody capabilities.

Do not claim forensic certification or legal admissibility without appropriate independent validation.

---

# 17. DATABASE ARCHITECTURE

Design a normalized relational database with appropriate indexes and constraints.

Approximately 35–45 tables may be expected, but the actual number must follow engineering requirements.

Database domains should include:

## Identity

- Users.
- Sessions.
- Credentials.
- MFA methods.
- Recovery tokens.
- Passkeys.
- Roles.
- Permissions.

## Organizations

- Organizations.
- Memberships.
- Teams.
- Team memberships.
- Invitations.

## Security operations

- Event sources.
- Raw events.
- Normalized events.
- Alerts.
- Alert assignments.
- Correlation groups.

## Investigations

- Incidents.
- Incident alerts.
- Tasks.
- Notes.
- Timeline events.
- Evidence records.
- Entity relationships.

## Intelligence

- Indicators.
- Intelligence sources.
- Reputation results.
- Watchlists.
- ATT&CK mappings.

## Detection

- Detection rules.
- Rule versions.
- Test results.

## Automation

- Playbooks.
- Playbook versions.
- Executions.
- Execution steps.
- Approvals.

## Infrastructure

- Assets.
- Integrations.
- Health records.

## Training and reporting

- Scenarios.
- Scenario attempts.
- Scores.
- Reports.
- Notifications.
- Audit records.

Implement:

- Foreign keys.
- Unique constraints.
- Appropriate transaction boundaries.
- Tenant-aware indexes.
- Pagination.
- Migration management.
- Retention policies.
- Safe deletion policies.
- Backup compatibility.

All meaningful application state must survive restarts.

Evaluate PostgreSQL row-level security as defense in depth where appropriate.

Do not rely on it as a substitute for application-level authorization.

---

# 18. API ARCHITECTURE

Create a versioned API.

Suggested namespace:

```text
/api/v1/
```

Include appropriate resource groups for:

- Authentication.
- Accounts.
- Organizations.
- Teams.
- Users.
- Roles.
- Alerts.
- Events.
- Incidents.
- Investigations.
- Evidence.
- Intelligence.
- Indicators.
- Assets.
- Detection rules.
- Hunting.
- Playbooks.
- Approvals.
- Training.
- Reports.
- Integrations.
- Notifications.
- Audit.
- Health.

Implement:

- Typed request schemas.
- Typed response schemas.
- Consistent error responses.
- Request identifiers.
- Pagination.
- Filtering.
- Sorting.
- Input validation.
- Authorization.
- Rate limiting.
- Idempotency where appropriate.
- OpenAPI documentation.

Generate or maintain typed frontend API contracts.

Prevent frontend/backend contract drift.

---

# 19. REAL-TIME FUNCTIONALITY

Implement real-time or near-real-time updates for:

- New alerts.
- Incident changes.
- Analyst assignments.
- Notifications.
- Playbook execution status.
- Ingestion status.
- Event streams.
- Operational health.

Use SSE or WebSockets based on actual requirements.

Implement:

- Authentication.
- Tenant authorization.
- Reconnection.
- Heartbeats.
- Backpressure.
- Resource limits.
- Connection cleanup.
- Event deduplication where required.

Do not broadcast sensitive events to unauthorized users.

Provide polling fallback where justified.

---

# 20. APPLICATION SECURITY REQUIREMENTS

Perform threat modeling before implementing sensitive architecture.

Address relevant OWASP risks and applicable ASVS requirements.

Implement protections against:

- Broken access control.
- Cross-tenant data exposure.
- IDOR/BOLA.
- SQL injection.
- Cross-site scripting.
- CSRF.
- SSRF.
- Path traversal.
- Unsafe file uploads.
- Session fixation.
- Session hijacking.
- Authentication bypass.
- Privilege escalation.
- Mass assignment.
- Open redirects.
- Unsafe deserialization.
- Command injection.
- Credential leakage.
- Sensitive information exposure.
- Resource exhaustion.
- Replay attacks.
- Webhook forgery.
- Dependency vulnerabilities.
- Race conditions in security-sensitive operations.

Implement appropriate:

- Content Security Policy.
- Security headers.
- CORS restrictions.
- Trusted proxy configuration.
- TLS configuration.
- Request size limits.
- Rate limiting.
- Structured logging.
- Secrets management.
- Secure defaults.

Validate forwarding headers only from trusted infrastructure.

Use atomic distributed rate limiting where required.

Do not weaken security merely to make tests pass.

Document security assumptions, residual risks and unsupported configurations.

---

# 21. PERFORMANCE AND SCALABILITY

Design for incremental scalability.

Proposed validation targets:

| Environment | Registered accounts | Concurrent users |
|---|---:|---:|
| Local development | 10–25 | 1–5 |
| Public demonstration | 100+ | 10–25 |
| Small organization | 500+ | 50–100 |
| Long-term enterprise target | 10,000+ | 500+ |

These are testing objectives, not guaranteed capacities.

Measure actual performance before making claims.

Implement:

- Efficient database queries.
- Appropriate indexes.
- Pagination.
- Virtualized large tables.
- Background processing.
- Cache management.
- Connection pooling.
- Batch ingestion.
- Query timeouts.
- Efficient chart rendering.
- Lazy loading.
- Code splitting.
- Asset optimization.

Test with realistic synthetic datasets.

Record:

- Hardware.
- Deployment configuration.
- Dataset size.
- Concurrent users.
- Request throughput.
- Response latency.
- Error rate.
- Resource utilization.

Do not extrapolate unsupported enterprise performance claims from small local tests.

---

# 22. RESPONSIVENESS AND ACCESSIBILITY

Support:

- Large SOC monitors.
- Desktop workstations.
- Laptops.
- Tablets.
- Mobile browsers.

Desktop-first workflows are acceptable for complex analyst tools, but essential functionality must remain accessible on smaller screens.

Implement:

- Responsive navigation.
- Accessible tables.
- Semantic HTML.
- Keyboard navigation.
- Focus management.
- Screen-reader labels.
- Accessible dialogs.
- Reduced-motion support.
- Sufficient contrast.
- Accessible chart alternatives.
- Severity labels beyond colour alone.

Use automated accessibility testing and manual keyboard validation.

Do not claim WCAG conformance solely because automated checks pass.

---

# 23. NOTIFICATIONS AND COLLABORATION

Implement:

- In-app notifications.
- Optional email notifications.
- Alert assignments.
- Incident assignments.
- Escalation reminders.
- SLA warnings.
- Approval requests.
- Investigation mentions.
- Shift handover.
- Notification preferences.
- Read/unread state.

Respect organization boundaries and permissions.

Avoid duplicate notifications.

Do not include unnecessary sensitive investigation details in email notifications.

---

# 24. DEPLOYMENT PROFILES

Implement three modular deployment profiles.

## Core profile

- Next.js frontend.
- FastAPI backend.
- PostgreSQL.
- Redis.
- Essential workers where required.

Designed for ordinary local development and limited hardware.

## Full SOC profile

Core profile plus optional:

- OpenSearch.
- Wazuh integration or authorized external Wazuh deployment.
- Object storage.
- Additional workers.
- Advanced telemetry services.

Avoid requiring every optional service on an 8 GB laptop.

## Production-oriented profile

Include:

- Reverse proxy.
- TLS configuration.
- Hardened service settings.
- Monitoring.
- Backups.
- Health checks.
- Restart policies.
- Resource configuration.
- Secure secret injection.

Provide environment-specific configuration.

Do not expose databases, Redis, object storage administration or internal services publicly by default.

Validate Docker images, manifests, architecture compatibility and availability before selecting pinned versions.

If an image is unavailable, investigate supported alternatives instead of repeatedly attempting nonexistent tags.

---

# 25. PUBLIC DEMONSTRATION DEPLOYMENT

Prepare a publicly accessible portfolio demonstration.

Possible deployment architecture:

- Frontend on Vercel or another suitable platform.
- Backend on a compatible container or application hosting provider.
- Managed PostgreSQL.
- Managed Redis where required.
- Appropriate object storage.

Choose deployment services based on actual compatibility, current pricing, availability and operational requirements.

Do not assume free hosting supports persistent workers, long-running connections or resource-intensive search services.

The public demonstration must:

- Use synthetic data only.
- Provide isolated visitor sessions.
- Prevent access to live environments.
- Disable real response actions.
- Disable privileged administration.
- Enforce rate limits.
- Prevent unbounded resource consumption.
- Support controlled state resets.
- Clearly identify simulated functionality.

Do not publish credentials or deploy publicly without owner authorization.

---

# 26. TESTING STRATEGY

Implement comprehensive testing.

## Unit tests

Cover:

- Risk scoring.
- Event normalization.
- Correlation logic.
- Permission resolution.
- Input validation.
- Detection rule handling.
- Incident state transitions.
- Workflow validation.
- Training scoring.

## Integration tests

Cover:

- Authentication.
- Database operations.
- Tenant isolation.
- Background jobs.
- Event ingestion.
- File storage.
- Notification delivery.
- API contracts.
- Integration adapters.
- Real-time event delivery.

## End-to-end tests

Use Playwright or an appropriate equivalent.

Cover:

- Registration and verification.
- Login.
- MFA.
- Organization onboarding.
- Alert ingestion.
- Alert triage.
- Incident creation.
- Investigation graph.
- Evidence management.
- Threat hunting.
- Detection rule testing.
- Playbook execution.
- Approval workflows.
- Report generation.
- Training scenarios.
- Administrative workflows.
- Public demonstration isolation.

## Security tests

Cover:

- Unauthorized access.
- Cross-tenant access.
- IDOR/BOLA.
- Privilege escalation.
- Session revocation.
- CSRF.
- Rate limiting.
- Malicious file uploads.
- SSRF prevention.
- Unsafe query rejection.
- Webhook authentication.
- Approval bypass attempts.
- Report access control.
- Streaming authorization.

## Performance tests

Cover:

- Concurrent authentication.
- Alert ingestion throughput.
- Large event queries.
- Dashboard latency.
- Concurrent investigations.
- Graph rendering.
- Background processing.
- Real-time event delivery.

## Visual tests

Cover:

- Major page layouts.
- Responsive behavior.
- Theme consistency.
- Loading states.
- Empty states.
- Error states.
- Accessibility.
- Animation fallbacks.

Capture representative screenshots.

Inspect rendered interfaces rather than relying exclusively on successful builds.

---

# 27. DEVSECOPS AND CI/CD

Create GitHub Actions workflows for appropriate checks:

- Frontend linting.
- TypeScript validation.
- Frontend build.
- Backend linting.
- Python type checking where practical.
- Unit tests.
- Integration tests.
- API contract validation.
- Dependency vulnerability scanning.
- Secret scanning.
- Container build validation.
- Migration validation.
- Security regression tests.

Generate a software bill of materials where practical.

Review dependency licenses.

Use pinned or controlled dependencies.

Avoid unsafe CI permissions.

Do not expose secrets to untrusted pull requests.

Require explicit approval for production deployment workflows.

---

# 28. DOCUMENTATION REQUIREMENTS

Create useful, accurate documentation.

Include:

- README.
- Project overview.
- Architecture diagrams.
- Local setup.
- Deployment profiles.
- Environment configuration.
- Authentication architecture.
- RBAC matrix.
- Database architecture.
- API documentation.
- Event schema.
- Integration setup.
- Detection engineering guide.
- SOAR guide.
- Training guide.
- Security threat model.
- Security limitations.
- Backup and recovery guide.
- Troubleshooting.
- Testing instructions.
- Performance results.
- Third-party licensing notices.
- Changelog.

Maintain a concise implementation progress file.

Avoid excessive repetitive documentation during active development.

Documentation must reflect the actual implementation rather than anticipated capabilities.

---

# 29. PORTFOLIO PACKAGE

Prepare NocTyraX for inclusion in a professional cybersecurity portfolio.

Include:

- High-quality application screenshots.
- Cinematic landing page screenshots.
- Architecture diagram.
- Authentication flow.
- Incident lifecycle diagram.
- Event ingestion diagram.
- Investigation workflow.
- Detection engineering workflow.
- SOAR execution diagram.
- Security architecture summary.
- Demonstration walkthrough.
- Synthetic investigation example.
- Professional project description.
- Resume-ready project bullets.
- Technical interview preparation guide.
- Known limitations.
- Deployment instructions.

Resume metrics must come from actual measured results.

Do not invent user counts, performance improvements, detection accuracy or operational achievements.

Provide placeholders for verified deployed and GitHub URLs until those URLs actually exist.

---

# 30. DEVELOPMENT EXECUTION ROADMAP

Implement progressively while preserving a working repository.

## Phase 0 — Environment and repository initialization

- Inspect the working environment.
- Inspect available relevant skills.
- Verify installed tools.
- Establish repository structure.
- Configure dependency management.
- Configure development tooling.
- Create initial progress tracking.
- Identify environmental blockers.

## Phase 1 — Architecture and design foundation

- Establish architectural boundaries.
- Define API conventions.
- Define database foundations.
- Create threat model.
- Establish design tokens.
- Design original branding.
- Create reusable UI primitives.
- Establish application routing.

## Phase 2 — Cinematic public website

- Implement landing experience.
- Build original graphics.
- Implement rendering fallbacks.
- Implement public pages.
- Optimize performance.
- Validate responsiveness.

## Phase 3 — Core backend and authentication

- Configure database.
- Implement migrations.
- Implement identity system.
- Implement secure sessions.
- Implement email verification.
- Implement password recovery.
- Implement MFA.
- Implement account security.

## Phase 4 — Organizations and authorization

- Implement multi-tenancy.
- Implement memberships.
- Implement teams.
- Implement roles.
- Implement granular permissions.
- Implement invitations.
- Test tenant isolation.

## Phase 5 — Application shell and Mission Control

- Build command bar.
- Build navigation dock.
- Build workspace layout.
- Build reusable panels.
- Implement preferences.
- Implement command palette.
- Connect operational metrics.

## Phase 6 — Telemetry and alert management

- Implement ingestion.
- Implement normalization.
- Implement synthetic telemetry.
- Implement alert lifecycle.
- Implement risk scoring.
- Implement alert queue.
- Implement alert details.

## Phase 7 — Incident investigation

- Implement incident management.
- Implement assignments.
- Implement tasks.
- Implement investigation notes.
- Implement timeline.
- Implement graph.
- Implement evidence management.

## Phase 8 — Threat intelligence

- Implement intelligence adapters.
- Implement IOC investigation.
- Implement watchlists.
- Implement ATT&CK integration.
- Implement coverage visualization.

## Phase 9 — Correlation and threat hunting

- Implement correlation engine.
- Implement explainable relationships.
- Implement log explorer.
- Implement restricted query functionality.
- Implement saved hunts.

## Phase 10 — Detection engineering

- Implement Sigma rule management.
- Implement rule editor.
- Implement rule validation.
- Implement testing.
- Implement versioning and publishing.

## Phase 11 — SOAR and controlled response

- Implement workflow builder.
- Implement execution engine.
- Implement approvals.
- Implement dry-run mode.
- Implement safe built-in playbooks.
- Implement execution history.

## Phase 12 — Assets and integrations

- Implement asset inventory.
- Implement integration management.
- Implement Wazuh adapter.
- Implement optional intelligence services.
- Implement integration diagnostics.

## Phase 13 — Training lab

- Implement scenario framework.
- Create at least 15 synthetic scenarios.
- Implement investigation scoring.
- Implement progress tracking.
- Implement scenario reset.
- Validate environment isolation.

## Phase 14 — Reports and collaboration

- Implement reporting.
- Implement PDF, CSV and JSON exports.
- Implement executive dashboard.
- Implement notifications.
- Implement shift handover.
- Implement SLA tracking.

## Phase 15 — Administration and operational security

- Implement administrative pages.
- Implement audit records.
- Implement system health.
- Implement retention configuration.
- Implement security settings.
- Complete account security features.

## Phase 16 — Optional advanced capabilities

- Implement passkeys if not completed earlier.
- Implement optional enterprise SSO.
- Implement optional AI assistant.
- Implement optional EviNexus adapter.
- Validate independent core operation.

## Phase 17 — Comprehensive security review

- Review threat model.
- Review authentication.
- Review authorization.
- Review tenant isolation.
- Review file handling.
- Review integrations.
- Review automation.
- Remediate identified findings.
- Run security regression tests.

## Phase 18 — Performance and visual refinement

- Benchmark core workflows.
- Optimize database queries.
- Optimize frontend rendering.
- Refine all major layouts.
- Validate accessibility.
- Validate responsive behavior.
- Inspect screenshots.
- Improve visual consistency.

## Phase 19 — Deployment and recovery

- Validate Docker profiles.
- Validate production-oriented configuration.
- Validate database backups.
- Validate evidence storage recovery.
- Validate coordinated recovery where applicable.
- Prepare public demonstration.
- Document deployment requirements.

## Phase 20 — Final independent review

- Review every page.
- Review every role.
- Review every module.
- Review every security-sensitive workflow.
- Review test results.
- Review unresolved findings.
- Review dependency licenses.
- Review documentation.
- Prepare portfolio package.
- Record evidence-based release verdicts.

Phase ordering may be adjusted when dependencies justify it.

Do not use phase completion as a substitute for actual validation.

---

# 31. AUTONOMOUS EXECUTION INSTRUCTIONS

Proceed directly with implementation.

Do not respond with another lengthy architectural proposal and stop.

Before modifying files:

1. Inspect the repository.
2. Inspect relevant environment information.
3. Identify existing implementation and dependencies.
4. Determine the next executable milestone.

During implementation:

- Make meaningful progress.
- Reuse working components.
- Avoid repeatedly reading unchanged files.
- Use relevant installed skills.
- Maintain a working repository.
- Run targeted tests during implementation.
- Run broader validation at major milestones.
- Fix root causes rather than masking errors.
- Record architectural decisions.
- Maintain concise progress tracking.
- Preserve existing valid work.
- Avoid destructive changes.
- Avoid unnecessary parallel agents.

Continue through implementation phases when possible.

Do not stop merely because one phase has been completed.

Ask the owner only when genuinely blocked by:

- Missing credentials.
- Required permissions.
- External account configuration.
- Paid services.
- Destructive operations.
- Security-sensitive decisions requiring approval.
- Unresolvable architectural ambiguity.
- Infrastructure limitations.

If optional integrations are blocked, continue implementing independent functionality.

Never fabricate successful external integration or deployment.

---

# 32. PROGRESS TRACKING

Maintain a concise progress document containing:

- Current phase.
- Completed milestones.
- Implemented modules.
- Implemented pages.
- Test results.
- Known issues.
- Current blockers.
- Architectural decisions.
- Next implementation tasks.
- Relevant commands.
- Latest verified repository state.

Use the following status categories:

- Not Started.
- In Progress.
- Implemented.
- Validated.
- Partially Validated.
- Blocked.
- Deferred.

Do not mark functionality as validated without supporting tests or verification.

Keep progress documentation accurate enough for another Codex session to continue efficiently.

---

# 33. DEFINITION OF DONE

A functional module is complete only when:

- Its frontend is implemented.
- Its backend is implemented where required.
- Its data persists correctly.
- Its permissions are enforced.
- Its inputs are validated.
- Its error handling works.
- Its main workflows function.
- Relevant tests pass.
- Security-sensitive behavior is verified.
- Its limitations are documented.

A page is complete only when:

- Its layout is polished.
- Its data is connected.
- Its enabled actions work.
- Its authorization is correct.
- Its loading state works.
- Its empty state works.
- Its error state works.
- Its responsive behavior is acceptable.
- Its accessibility has been evaluated.

A deployment is validated only when:

- Required services start successfully.
- Health checks pass.
- Database migrations succeed.
- Authentication works.
- Core workflows function.
- Security configuration is tested.
- Relevant recovery procedures are verified.

Never equate a successful frontend build with completion of the entire platform.

---

# 34. FINAL ACCEPTANCE CRITERIA

The final platform should demonstrate:

- Approximately 48 functional logical page types.
- 10 default user-role categories.
- Granular role and resource permissions.
- Genuine multi-user authentication.
- MFA and account security.
- Multi-tenant organization architecture.
- 20 functional module areas, with optional integrations clearly distinguished.
- At least 15 synthetic training scenarios.
- Persistent database-backed workflows.
- Explainable alert risk scoring.
- Incident investigation.
- Functional entity graphs.
- Investigation timelines.
- Threat intelligence adapters.
- MITRE ATT&CK integration.
- Detection engineering.
- Restricted threat hunting.
- Controlled SOAR workflows.
- Evidence integrity verification.
- Professional report generation.
- Auditable administrative operations.
- Real-time operational updates.
- Premium original visual design.
- Cinematic public landing experience.
- Secure synthetic public demonstration.
- Modular Docker deployment.
- Comprehensive test coverage of critical workflows.
- Accurate documentation.
- Professional portfolio presentation.

Where a requirement cannot be completed or validated, identify it explicitly.

---

# 35. FINAL RELEASE ASSESSMENT

At the end of development, provide separate evidence-based verdicts for:

1. Local development readiness.
2. Private demonstration readiness.
3. Public synthetic demonstration readiness.
4. Live authorized telemetry readiness.
5. Security-sensitive response readiness.
6. Production deployment readiness.

Use:

- Ready.
- Ready with limitations.
- Not ready.
- Blocked.
- Not independently validated.

Provide a final feature matrix containing:

- Feature.
- Implementation status.
- Validation status.
- Supporting tests.
- Known limitations.
- Remaining work.

Include actual test counts and outcomes.

Identify unresolved security findings by severity.

Do not conceal failures, skipped tests, missing integrations or infrastructure blockers.

Do not claim enterprise-grade security, production readiness, regulatory compliance or independent certification without supporting evidence.

---

# 36. FINAL EXECUTION DIRECTIVE

You are responsible for building NocTyraX as a complete, technically credible, visually exceptional cybersecurity engineering project.

You have creative freedom to improve:

- Visual identity.
- Colour system.
- Layouts.
- Cinematic effects.
- Component architecture.
- Data visualization.
- Interaction design.
- Internal architecture.
- Technology selection where justified.

You do not have permission to silently remove required functionality, weaken security, fabricate results or misrepresent completion.

Prioritize genuine engineering over superficial presentation.

Prioritize exceptional visual quality without compromising analyst productivity.

Prioritize secure, functional workflows over unnecessary complexity.

Use synthetic security data responsibly.

Make implementation decisions based on evidence, compatibility, maintainability and actual environment capabilities.

Do not impose artificial usage restrictions.

Do not merely produce another plan.

Inspect the current environment, initialize the project, establish the implementation foundation and proceed directly with development.

**BEGIN BUILDING NOCTYRAX.**

