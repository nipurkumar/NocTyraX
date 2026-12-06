# Security policy

Status: documentation-only initialization; no production readiness claim or supported deployed release.

Do not put passwords, tokens, private keys, production logs, real evidence or personal data in Git or public reports. Use synthetic fixtures explicitly labeled as such. Keep secrets outside tracked files and inspect changes before commits.

Permanent controls: server-side authentication and resource authorization, tenant isolation, least privilege and separation of duties; secure account/session lifecycle; validated uploads and evidence integrity; safe logging; restricted integrations and egress; bounded automation with approval for destructive actions; dependency/security validation and recovery testing. Full requirements remain in MASTER_SPEC.md.

Do not run unauthorized scans, unrestricted operating-system commands or SQL, or transmit sensitive evidence to external/AI services automatically. Public demos must be isolated from live operations.

For a suspected vulnerability, privately notify the owner through an established private channel. Do not publish credentials or sensitive evidence in issues. No security contact address or disclosure SLA has been invented.

Phase 0: no services started, secrets generated, remote created, host configuration changed or EviNexus files modified. Read-only inspection failures are documented; no access controls were bypassed. The ignore file is a safeguard, not a substitute for secret review.

## Phase 1 design baseline

The [threat model](docs/security/THREAT_MODEL.md), [risk register](docs/security/RISK_REGISTER.md) and [control matrix](docs/security/SECURITY_CONTROL_MATRIX.md) define threats, prevention, detection and required verification. Controls and recovery objectives await implementation and evidence in their owning phases.


## Phase 3 verification gaps

Owner output confirms image metadata only. The npm audit ran outside the project. Restricted-role integration, including tenant reset on the same PostgreSQL connection and audit/outbox commit and rollback checks, remains pending in the disposable test stack.
The owner subsequently accepted Phase 3 and confirmed the runtime, audits and restricted-role suite passed.

The Phase 4 owner audit reported PYSEC-2026-3552 on cryptography 49.0.0. The package declaration now selects 50.0.2, past the published 50.0.0 fix. Phase 4 uses Fernet, and failed payload authentication now stops delivery before changing the queued row. No key rotation or ciphertext rewrite is part of the upgrade. The resolved lockfile, patched-image audit and compatibility tests still require execution.

Phase 4 uses explicit HTTPS origins and host-only secure cookies by default. Loopback HTTP and local mail files require explicit development mode. Database mail payloads are encrypted with a separate key and cleared on terminal delivery outcomes. External SMTP delivery, live migration and the complete authentication suite still need owner validation. Invitation acceptance records consent without granting membership. The current Redis source quota uses the trusted connection peer, which is a shared quota behind the web proxy. Per-user account limits remain independent.

PostgreSQL runtime role grants, tenant isolation and migration rollback require live integration verification. Verify dependency resolution and audit results before pinning or deploying. Local Compose credentials must be unique and excluded from Git. Production still requires injected secrets and verified private transport. The API currently exposes health and API schema endpoints. Tenant transactions require a server-verified identity and use membership checks. Real identity verification, application authorization and privileged audit verification belong to their assigned phases.
