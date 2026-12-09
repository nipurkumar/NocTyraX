# Authorized 30-phase roadmap

This owner-approved roadmap supersedes the original 21-phase roadmap and historical skill phase labels without reducing scope. Phases 0–4 are locally accepted by the owner. The owner requested continued implementation of the remaining roadmap. Phase 5 is in progress; later phases remain unimplemented and must not be accepted before their gates pass.

| Phase | Scope | Status |
| --- | --- | --- |
| 0 | Environment, skills and repository initialization | Passed — see final completion report |
| 1 | System architecture and threat modelling | Passed |
| 2 | Branding and design system | Passed |
| 3 | Database and backend foundation | Accepted |
| 4 | Authentication and account lifecycle | Accepted locally |
| 5 | MFA, passkeys and session security | Partial — automated gates passed; MFA browser enrollment unresolved; passkeys pending |
| 6 | Multi-tenancy, RBAC and organizations | Not authorized |
| 7 | Application shell and navigation | Partial — isolated demo shell only |
| 8 | Cinematic landing page and public website | Partial — public pages and SVG preview |
| 9 | Mission Control dashboard | Partial — synthetic preview only |
| 10 | Telemetry ingestion and normalization | Not authorized |
| 11 | Alert management and risk scoring | Not authorized |
| 12 | Incident and case management | Not authorized |
| 13 | Investigation timeline | Not authorized |
| 14 | Investigation graph | Partial — synthetic preview |
| 15 | Evidence management | Partial — fixture integrity preview |
| 16 | Threat intelligence and IOC investigation | Partial — synthetic preview |
| 17 | MITRE ATT&CK integration | Partial — illustrative hypotheses |
| 18 | Alert correlation engine | Not authorized |
| 19 | Threat hunting and log explorer | Partial — fixture filters |
| 20 | Sigma detection engineering | Partial — restricted JSON subset preview |
| 21 | SOAR workflow builder | Partial — ordered simulation preview |
| 22 | Automation execution and approval engine | Partial — simulated gates only |
| 23 | Asset inventory and external integrations | Partial — synthetic inventory and adapter previews |
| 24 | Training lab and synthetic investigation scenarios | Partial — three guided scenarios |
| 25 | Reports, analytics and collaboration | Partial — synthetic review reports |
| 26 | Administration, optional AI and EviNexus interoperability | Partial — demo preferences only |
| 27 | Comprehensive security review and remediation | Not authorized |
| 28 | Performance, accessibility and visual refinement | Not authorized |
| 29 | Deployment, recovery, portfolio package and final independent review | Not authorized |

## Skill activation remapping

Apply skills by task, not the historical numbers: design foundation → Phase 2; cinematic website → Phase 8; authentication/organizations → Phases 4–6; shell/dashboard → Phases 7 and 9; module-specific skills → Phases 10–26; security → Phase 27; accessibility/performance/visual review → Phase 28; final independent review → Phase 29. Backend security testing remains separate.

## Phase gate

For each phase: review relevant requirements, inspect actual state, implement only authorized scope, validate appropriate behavior, document evidence and limitations, update decisions/progress, then obtain explicit authorization for the next phase. No implementation dependencies are installed in Phase 0.
