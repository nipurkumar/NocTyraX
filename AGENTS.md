# NocTyraX engineering instructions

Read MASTER_SPEC.md, PLANS.md, PROGRESS.md, SKILLS.md, DECISIONS.md and SECURITY.md before changes. The complete advanced skill requirements are in docs/SKILL_ORCHESTRATION.md.

- Implement only the phase explicitly authorized by the owner. Check PROGRESS.md for the current checkpoint and obtain explicit authorization before starting the next phase.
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


## Mandatory quality gates

- Inspect architecture, dependency declarations and lockfiles before implementation. Verify package compatibility and security before adding or upgrading dependencies. Commit reproducible lockfiles.
- Run targeted lint and tests during development, then run all relevant checks before phase acceptance. Verify Linux and Docker behavior for Windows-authored files, migration upgrade and rollback, and frontend/backend API contracts.
- Review security-sensitive code and foreseeable runtime failures before handoff. Fix every discovered blocker that can be resolved in the workspace. Never weaken controls, suppress legitimate errors, or claim unexecuted validation.
- Integration tests must be repeatable independently and in consecutive full runs against persistent disposable stores; do not rely on fixed tokens or execution order.
- Combine remaining owner checks into one repository-specific sequence. Use reusable validation scripts where practical that report independent failures and preserve diagnostics. Stop dependent or destructive operations when prerequisites fail.

## Reporting and continuation

- Keep PROGRESS.md concise and use it as the primary continuation record. Record significant architectural decisions in DECISIONS.md and security findings or unresolved risks in SECURITY.md.
- Preserve existing documentation. Avoid extensive individual phase reports, redundant Markdown, lengthy planning, repeated inspections and restatements of the master specification or architecture.
- Report meaningful implementation changes, validation results, blockers and remaining work. Reserve comprehensive reports for major engineering milestones and final release validation.
- Prioritize functional implementation, security, visual quality and testing. Do not reduce quality to conserve usage or impose artificial usage or token limits.
- End routine phases with only the completion verdict, functionality implemented, tests passed/failed/skipped, unresolved blockers, Git checkpoint status and next-phase readiness. Expand only for significant failures or security risks.
