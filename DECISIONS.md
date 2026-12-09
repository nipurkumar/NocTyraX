# Decisions

- Phase 4 stores global identity and delivery data separately from tenant data. The runtime role gains only the account-table grants needed for this phase. Invitations create onboarding receipts and leave membership grants to Phase 6. Cookie-authenticated changes require an exact Origin and session-bound CSRF token. Email links use fragments and the mail queue encrypts delivery payloads at rest.

| ID | Decision | Reason / status |
| --- | --- | --- |
| D0001 | Use the 30 phases in PLANS.md | Owner directive supersedes historical sequencing; product scope preserved. |
| D0002 | Keep full master text in MASTER_SPEC.md and skill directive in docs/SKILL_ORCHESTRATION.md | Avoid duplicated specifications; preserve supplied text and provenance. |
| D0003 | Work at F:\Portfolio\NocTyraX | Owner-selected location; avoids placing project data on C:. |
| D0004 | Do not relocate Docker/WSL or alter host settings | Docker and Ubuntu virtual disks already reside on F:; no privileged changes authorized. |
| D0005 | Defer dependency versions and architecture choices | Phase 1 and later remain unauthorized; installed versions are observations, not compatibility guarantees. |
| D0006 | Do not bypass protected .git paths | git init was denied; record a blocker and use an owner-controlled terminal to finish initialization. |
| D0007 | No duplicate skill installs | Accessible locations lack the requested collections, but WSL is inaccessible; resolve location before installing. |

Future project-local cache preference: ignored .cache/npm and .cache/uv under this F: workspace, configured per process when installing dependencies. No global cache settings have been changed.


## Final Phase 0 revalidation decisions

| ID | Decision | Reason / status |
| --- | --- | --- |
| D0008 | Accept explicit owner runtime verification with clear attribution | Docker/WSL restrictions affect this sandbox; they do not invalidate owner-observed health. No exact unseen Ubuntu/uv version asserted. |
| D0009 | Close initialization blockers; retain execution limits | Git/main and 26 local skill manifests independently verified. Phase 0 passes; no later phase authorized. D0006 remains the rule against bypassing Git permissions. |
| D0010 | Recommend uv-managed Python 3.12 | Provisional backend baseline; resolve and test dependencies during authorized backend work. Do not alter system Python or reinstall uv. |
| D0011 | Retain modular Docker profiles and F: storage preference | Limited physical RAM and owner-reported 3.827 GiB Docker allocation; guest virtual capacity does not increase host free disk. |
| D0012 | Separate installed instructions from native dispatcher registration | All local instructions are readable; current executor catalog does not expose their identifiers. Do not claim automatic/native invocation. |
| D0013 | Track installer lock and audit inventory; ignore local skill trees | Preserve version provenance without committing 1,830 third-party files. No installed files deleted or modified. |
| D0014 | Project requirements supersede conflicting skill defaults | Preserve authentication architecture, synthetic-data labels, owner design freedom, accessibility and execution authorization. Details in SKILLS.md. |
| D0015 | Defer helper engine/browser setup until relevant phase | Impeccable can download/execute binaries; Playwright absent in current Python. Two safe helper help checks passed; full workflows not claimed. |

D0007's initial missing-skill observation is superseded: all five collections are now present in the project. No duplicate installation was needed.

## Phase 1 decisions

D0005's architecture deferral has been resolved through [Phase 1 ADRs](docs/adr/PHASE_1_DECISIONS.md). Technology version pins await dependency and image checks. Phase 1 is complete and Phase 2 remains subject to owner authorization.


## Phase 2 decisions

- Shared semantic CSS and native HTML controls provide a dependency-free foundation for the later Next.js integration. The isolated showcase uses a local in-memory fixture and persists only the theme preference.
- The NocTyraX identity uses a folded signal mark, graphite and signal lime, and distinct severity tones with text labels. Public graphics use a bounded procedural canvas. Operational surfaces use static tables and panels with restrained motion.


## Phase 3 decisions

- Use separate PostgreSQL bootstrap, migration and runtime roles. Runtime has bounded grants, transaction-local tenant scopes and checks for forced RLS and role privilege drift on the readiness and tenant paths.
- Place durable events in a tenant-scoped transactional outbox. Introduce a dispatcher with the first authorized consumer. Redis holds transient state only, and the Next.js status page queries the API from the server.
- Compose reserves loopback 8730 and the standalone web uses 8731. The disposable integration profile uses project noctyrax-phase3-test, database noctyrax_test and loopback port 8732. Keep rolling image baselines and dependency ranges provisional until registry, compatibility and audit checks pass.


## Phase 5A implementation decisions (pending live verification)

Use a separate persistent Fernet key for TOTP seed encryption. Recovery codes are 128-bit random values stored as SHA-256 digests. User row locks serialize factor use and account changes. TOTP uses the RFC 4226/6238 algorithm with standard-library HMAC and reference vectors, without a new dependency. Password and second factor are submitted together; the first password-only response for an enrolled account grants no new session. Factor changes revoke all sessions. Session listing uses a public UUID rather than a session-token digest. WebAuthn remains pending a maintained, compatible, audited library and verified lockfile.

- Owner-directed preview: build public pages and an explicitly isolated browser-local synthetic workspace before completing MFA/tenant authorization. Use `/demo` routes rather than exposing unfinished `/o/[org]` tenant pages. Preserve `/status` readiness, existing authentication routes and lockfiles. Lightweight procedural SVG is an initial graphics implementation, not the final WebGL cinematic experience.

- Expanded public synthetic workspace before operational modules: derive graph, indicator, hunt, asset and report views from the existing fixture corpus; use explicit local-only labels and no external requests. ATT&CK examples are hypotheses, not verified coverage. Exports are marked synthetic. No operational phase acceptance follows from this preview.

- Studio preview: use an ordered bounded workflow with explicit simulated approval per gate, a strict JSON subset of Sigma-style rules, predeclared synthetic evidence digests and browser Web Crypto, and local training/adapter state. No arbitrary execution, external connections, file uploads or durable chain of custody. Preserve existing route registry, tokens and lockfiles.
