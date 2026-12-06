# Risk register

| ID | Threat | STRIDE | Surface | L | I | Risk | Controls | Residual exposure | Phase |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| T01 | Cross-tenant leakage | I/E | API, DB, jobs, cache | 3 | 3 | High | C01 | Uncovered new surface | 6, 27 |
| T02 | Broken object access or unauthorized evidence | I/E | Cases, downloads | 3 | 3 | High | C01 C06 | Authorized insider | 15, 27 |
| T03 | Session theft | S/I | Browser, SSE | 2 | 3 | High | C02 | Compromised endpoint | 5 |
| T04 | Credential compromise or recovery fraud | S/E | Identity | 3 | 3 | High | C02 | Email/provider compromise | 4, 5 |
| T05 | Malicious or forged telemetry | S/T | Ingest | 3 | 2 | High | C03 | Compromised approved source | 10 |
| T06 | Stored XSS through logs or notes | T/E | Web UI | 3 | 3 | High | C04 | Browser/library bug | 7, 19 |
| T07 | SQL injection or unchecked predicates | T/E | DB, hunting | 2 | 3 | High | C04 C07 | New query path | 3, 19 |
| T08 | SSRF or provider response abuse | I/E | Adapters | 2 | 3 | High | C05 | Approved provider compromise | 16, 23 |
| T09 | Malicious uploads | T/D | Evidence | 3 | 3 | High | C06 | Scanner false negative | 15 |
| T10 | Unsafe detection rules | T/D | Rule worker | 2 | 3 | High | C07 | Complex supported predicate | 20 |
| T11 | Automation abuse or duplicate effects | T/E | SOAR worker | 2 | 3 | High | C08 | Provider cannot reconcile | 22 |
| T12 | Privilege escalation or self approval | E | RBAC and approvals | 2 | 3 | High | C01 C08 | Colluding approvers | 6, 22 |
| T13 | Audit tampering or denial of action | R/T | Audit | 2 | 3 | High | C09 | Privileged sink compromise | 26, 27 |
| T14 | Queue exhaustion | D | Ingress and workers | 3 | 3 | High | C03 C10 | Sustained legitimate flood | 10, 28 |
| T15 | Secret exposure | I | Config, logs, builds | 2 | 3 | High | C11 | Host compromise | 3, 27 |
| T16 | Dependency and build supply chain | T/E | CI, images, skills | 2 | 3 | High | C11 | Trusted upstream compromise | 27, 29 |
| T17 | Public demo escape | E/I | Demo infrastructure | 2 | 3 | High | C12 | Infrastructure misconfiguration | 8, 29 |
| T18 | Training escape | E/I | Training infrastructure | 2 | 3 | High | C12 | Host isolation defect | 24 |
| T19 | Optional AI prompt injection | T/I | AI adapter | 3 | 3 | High | C13 C05 | Misleading output | 26 |
| T20 | Partial recovery or integrity loss | T/D | DB and object store | 2 | 3 | High | C14 C09 | Regional shared failure | 29 |

All findings are open until their assigned phase produces verification evidence. High risks block release if unresolved. Security review reassesses likelihood and impact after controls. High priorities are tenant and environment isolation, restricted response actions, trusted credential handling and ingestion saturation.
