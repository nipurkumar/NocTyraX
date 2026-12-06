# Security policy

Status: documentation-only initialization; no production readiness claim or supported deployed release.

Do not put passwords, tokens, private keys, production logs, real evidence or personal data in Git or public reports. Use synthetic fixtures explicitly labeled as such. Keep secrets outside tracked files and inspect changes before commits.

Permanent controls: server-side authentication and resource authorization, tenant isolation, least privilege and separation of duties; secure account/session lifecycle; validated uploads and evidence integrity; safe logging; restricted integrations and egress; bounded automation with approval for destructive actions; dependency/security validation and recovery testing. Full requirements remain in MASTER_SPEC.md.

Do not run unauthorized scans, unrestricted operating-system commands or SQL, or transmit sensitive evidence to external/AI services automatically. Public demos must be isolated from live operations.

For a suspected vulnerability, privately notify the owner through an established private channel. Do not publish credentials or sensitive evidence in issues. No security contact address or disclosure SLA has been invented.

Phase 0: no services started, secrets generated, remote created, host configuration changed or EviNexus files modified. Read-only inspection failures are documented; no access controls were bypassed. The ignore file is a safeguard, not a substitute for secret review.
