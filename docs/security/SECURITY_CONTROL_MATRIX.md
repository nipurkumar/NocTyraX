# Security control matrix

| Control | Prevent | Detect | Future automated validation | Reference mapping |
| --- | --- | --- | --- | --- |
| C01 | Resolve tenant and resource on server, enforce composite FKs and RLS, deny nondelegable grants | Log denied scope and role changes | VT01 two-tenant API/DB/cache/job/stream matrix and pooled reuse | ASVS Authorization, API1/3/5 |
| C02 | Argon2id, factor and recovery replay defense, rotate and revoke sessions, CSRF guards | Auth anomaly and revocation signals | VT02 cookie/CSRF/expiry/reset/MFA/revocation test | ASVS Authentication, Session Management, API2 |
| C03 | Bind source, validate schema and provenance, dedupe and bound ingest | Monitor reject rate, conflicts and dead letters | VT03 malformed/duplicate receipts and overload test | ASVS Validation, API4/8 |
| C04 | Encode untrusted rendering, CSP, typed bound SQL | CSP reports and rejected query metrics | VT04 inert log rendering and typed query regression | ASVS Encoding and Sanitization, API8 |
| C05 | Allowlisted provider endpoints, DNS/address and redirect policy, authenticated egress proxy | Egress denies and provider circuit metrics | VT05 simulated forbidden egress and untrusted provider response | ASVS API and Web Service, API7/10 |
| C06 | Quarantine, limits, classification ACL, verified digest and short-lived download | Access and integrity audit | VT06 deny before verified, verify bytes and scoped download | ASVS File Handling, API1/4 |
| C07 | Bounded parser, typed predicates, isolated resource-limited worker and independent rule activation | Parser failure, timeouts and approval history | VT07 rejected unsupported operators and timeout/load tests | ASVS Validation and Business Logic, API4/6 |
| C08 | Scoped allowlisted actions, step-up and independent approval, effect keys, reconciliation | Audit policy/approval/dispatch plus outcome alerts | VT08 mocked adapter verifies no effect without fresh approval and no duplicate dispatch on replay | ASVS Authorization and Business Logic, API5/6 |
| C09 | Transactional audit, append-only permissions and external integrity checkpoints | Sequence and signature alerts | VT09 verify denied edits, failed mutation and checkpoint drift | ASVS Security Logging and Error Handling |
| C10 | Bound queues, fair admission, pools and bounded retries | Saturation and queue-age monitors | VT10 parallel tenant load and dependency outage | ASVS Validation and Business Logic, API4 |
| C11 | Secret store, redaction, pinned builds, SBOM and audited dependencies | CI scans and signer drift checks | VT11 CI rejects secret fixtures, unapproved image and vulnerable dependencies | ASVS Configuration and Secure Communication, API8/9 |
| C12 | Separate deployments, credentials, origins and network restrictions | Unexpected mode and egress alerts | VT12 synthetic demo/training tokens and network routes cannot access live resources | ASVS Configuration and Authorization, API5/8 |
| C13 | Treat content as data, no agent tools, redact inputs, consent and review | Log provider policy decisions and output flags | VT13 fixture instructions cannot cause egress or action, DLP checks | ASVS Data Protection, API10 |
| C14 | Coordinated encrypted backups, retained versions and restore reconciliation | Backup lag, digest and drill alerts | VT14 isolated restore validates tenant counts, object hashes and objectives | ASVS Data Protection |

References are thematic mappings, with requirement-level IDs to be reviewed as controls are implemented. See [OWASP ASVS 5.0](https://asvs.owasp.org/), [OWASP API Security Top 10 2023](https://api-security.owasp.org/), [PostgreSQL row security](https://www.postgresql.org/docs/current/ddl-rowsecurity.html) and [RFC 9457](https://www.rfc-editor.org/rfc/rfc9457). Mappings support validation and do not establish compliance.
