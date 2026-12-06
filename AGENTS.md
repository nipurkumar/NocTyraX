# NocTyraX engineering instructions

Read MASTER_SPEC.md, PLANS.md, PROGRESS.md, SKILLS.md, DECISIONS.md and SECURITY.md before changes. The complete advanced skill requirements are in docs/SKILL_ORCHESTRATION.md.

- Implement only the phase explicitly authorized by the owner. Phase 0 is the current authorization; do not start Phase 1 until the owner reviews the report and explicitly authorizes it.
- PLANS.md replaces historical phase numbering in both supplied specifications; all functional, visual, security and testing requirements remain.
- Preserve scope; never silently remove requirements or invent completed work, tests, metrics, integrations or production readiness.
- Maintain a working repository, appropriate tests, accurate progress and recorded decisions. Report blockers.
- Verify skill availability and read relevant instructions before use; do not duplicate installations or confuse cached sources with active skills.
- Prioritize security/data integrity, correctness, accessibility, analyst usability, performance, maintainability, visual quality, then decoration.
- Use backend authorization, tenant isolation, safe defaults and explicitly labeled synthetic data.
- Never expose credentials, execute destructive response actions without approval, or transmit evidence to third parties without authorization.
- Do not modify EviNexus. Do not create or push a remote repository without owner authorization.
- Prefer F: for large data and caches. Do not change privileged system configuration or storage locations without authorization.
- No artificial token or usage restrictions. Validate each authorized phase before reporting completion.
