# NocTyraX | Phases 25–29 implementation and acceptance

**Status:** implementation candidate; local unit and type validation performed; owner-side runtime acceptance pending. This is not a production certification.

## Implemented

- Migration `0030_operations_studio`: four new tenant-scoped tables (`report_snapshots`, `case_notes`, `case_tasks`, `evidence_files`). Forced RLS, tenant-composite foreign keys, no destructive runtime grants, immutable notes/report/file rows, task-only update columns. Readiness now checks 26 tenant tables. No role-template or account changes.
- Reporting studio: eight category-specific aggregate report types, UTC 7/14/30 calendar-day windows, zero-filled observed counts, saved canonical SHA-256 snapshots, permission-filtered history, audited open, JSON/CSV exports and browser print/Save PDF. Organization name in the print header is current display name, not a historical brand snapshot. CSV contains daily counts; JSON includes methodology and integrity hash. Team activity counts are not analyst productivity rankings. Detection and asset reports measure recorded activity, not coverage or risk estimates.
- Collaboration: append-only observations/decisions/handover notes, task creation with due times, self-claim/release/complete, commander cancellation with recorded reason, work inbox and overdue indicator. Incident closure refuses pending response decisions, pending playbooks and unfinished tasks. Approved playbooks remain internal recommendations; no external action execution. No background notification scheduler or read/unread preference system.
- Evidence custody: original bytes in PostgreSQL, 1–262144 bytes per file, 32 files per incident, 512 files per tenant, serialized quota checks, canonical Base64, SHA-256 DB check and export revalidation, duplicate rejection, metadata-only list, audited manifest or inert `.bin` export requiring evidence.export. Original filenames are metadata only. No file preview, decompression, execution, or malware scanning. This is bounded custody for small artifacts, not disk-image or memory-dump storage, WORM, legal hold or independently notarized chain of custody. Protect database volumes and backups at rest.
- Assurance view: administrator-only runtime boundary check, configured capability limits, explicit external AI disabled and manual evidence-manifest handoff only. No automatic EviNexus transport, no claims of compatible import without checking the EviNexus API.
- Fifteen synthetic scored training scenarios, preserved existing scenario IDs, no live event ingestion from training, server-side answer validation and per-member attempt history.
- WebGL report activity surface with metric and orbit controls, no continuous render loop, device-pixel-ratio cap, GPU cleanup, fallback message and accessible exact-value table. Responsive layouts, focus outlines, reduced-motion background, print styles. GPU/browser compatibility and visual acceptance are not yet tested here.
- Production candidate overlay: separate Compose project, HTTPS gateway, non-published API/database/Redis ports, dedicated production env and TLS mount, preflight script. Not deployed. See production candidate guide.

## Role acceptance

Use authorized synthetic records in a test organization. Existing role grants are unchanged. Do not grant administrator access to evidence merely to make a page visible.

1. Organization Administrator: Security assurance returns runtime check passed. Reporting and custody remain denied unless separately granted. Register authorized synthetic metadata through existing integration workflow.
2. SOC L2 Analyst: escalate an alert, create incident, append handover, create task, claim it, release or complete it. Upload a small synthetic text/log file, verify its size and SHA-256 in custody. File export must be denied without evidence.export. Check duplicate upload rejection and closed-incident restrictions.
3. Incident Commander: attempt to close an incident with an unfinished task (must fail); cancel a duplicate task with reason, or let its claimant complete it. Export manifest and inert .bin, compare SHA-256 with `Get-FileHash`. Close after outstanding approvals/tasks resolved. Generate 7/14/30-day reports; inspect actual counts, reload saved snapshot, export CSV/JSON, use Print / Save PDF. Rotate the WebGL chart and switch metric; verify table values. Test keyboard and narrow viewport.
4. Security Auditor: open allowed saved reports but cannot generate without reports.generate. Audit report generation additionally requires audit.read. Audit records should include case/report/evidence actions. No raw case/evidence access from reports alone.
5. Switch organizations: no stale case data, reports or files from previous tenant. Test no-CSRF, foreign origin, cross-tenant ID, malformed base64, oversized request and immutable row grants using the automated suite.
6. Training: choose multiple synthetic cases, submit answers, confirm scores and attempts are member-local. Verify no new live alerts/events from training.
7. SMTP: existing persisted Gmail config is preserved. Test registration/verification, invitation and password reset using a controlled recipient; local URLs work on this computer only. Never share app passwords, token links or `.env`.

## Validation

Installer verifies source hashes before changes, backs up changed files outside repo, validates isolated test Compose project, runs migrations, Ruff, full backend tests, disposable restore and fingerprint comparisons, online audits, TypeScript, frontend tests, production build and unauthenticated HTTP boundary smoke tests. Only then does `-DeployLocal` stop writers, take a private database dump, migrate the local database and restart the stack. No volume deletion, no automatic downgrade, no dependency-lock changes, no credential regeneration. If a gate fails, stop and report the exact failure. A failed deployment after migration requires forward repair or explicit owner-approved restore, not automatic rollback.

Local authoring checks: 89 selected backend unit tests passed; 46 frontend tests passed; TypeScript no-emit and Python AST checks passed. Docker, live PostgreSQL/Redis, Ruff, full Next production build, PowerShell execution, SMTP and browser/GPU tests were unavailable in the authoring environment. Installer gates are not yet results.

## Open release requirements

- Full ATT&CK catalog, richer Sigma grammar/publishing, live SIEM/EDR adapters, arbitrary SOAR workflows, forensic-scale storage and external EviNexus exchange are not completed by this update.
- Optional external AI/enterprise SSO not configured; no provider keys or identity provider were supplied. No fake AI or connector success.
- Reports are aggregate activity snapshots, not full per-incident narrative reports, risk scoring, or compliance certification. PDF uses browser print, not server-side PDF rendering.
- Retention automation, encryption-at-rest/KMS policy, legal hold, notifications/read state/preferences, real SLA policy, complete security assessment, penetration testing, accessibility/browser screenshots, measured load/latency, production TLS/client attribution, pinned images and off-host recovery remain release gates.
- Existing auth rate limiting applies per account/action, including new mutations; sustained workloads require measured tuning, not bypassing limits.
- Keep development on F:; production candidate requires a separate adequately sized host, trusted DNS/TLS, dedicated secrets, authorized data and independent acceptance. Never expose the development server publicly.
