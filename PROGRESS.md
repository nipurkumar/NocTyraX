# Progress

- Phase 0 passed with the verification limits in [its report](docs/phases/PHASE_0_REPORT.md).
- Phase 1 passed for architecture and threat modelling. Its verification limits were accepted. [Phase 1 report](docs/phases/PHASE_1_REPORT.md)
- Phase 2 passed for the local design system. Shared theme and component CSS are in packages/ui. Open apps/design-system/index.html for the interactive synthetic showcase.
- Validation passed for JavaScript syntax, 56 contrast checks, browser interactions and four responsive widths. Desktop screenshot reviewed. CDP timed out, so physical keyboard traversal, Escape and browser-level reduced-motion emulation remain unverified.
- Phase 2 accepted with its browser limits. Keyboard traversal, Escape and browser-level reduced-motion checks remain open.

Phase 3 accepted by the owner. Owner validation passed 18/18 backend tests, Ruff, dependency audits, Alembic upgrade/rollback, PostgreSQL, Redis, Docker, and the production frontend connection. Starlette emitted one non-blocking TestClient httpx deprecation warning. Phase 4 is authorized.

Phase 4 account lifecycle is implemented. The production Next.js build and TypeScript, Compose configuration, Python compilation and a host Argon2id smoke check passed. Docker Engine is inaccessible in this session and the npm audit registry lookup failed. Ruff, Pytest, live restricted-role migration/integration, SMTP and interactive browser checks remain unverified. The local Git checkpoint was refused by the sandbox's Git metadata permissions after checking worktree paths for ignored credentials/generated artifacts and scanning for common secret signatures.

### Phase 4 owner validation

Run `pwsh -NoProfile -File .\scripts\validate-phase4.ps1` from the repository root. The validator preserves the existing lockfile and limits rollback to the disposable NocTyraX test stack.

Owner validation confirmed 12/14 gates, 22 backend tests passing and zero known vulnerabilities with cryptography 50.0.2 and the resolved lockfile. The remaining failures traced to missing test fixture padding and a missing email projection in the login query. Both fixes passed isolated reproduction checks and static validation. Docker Pytest on the corrected image remains pending.

For browser and mail inspection after the script passes, use the existing mail key and loopback settings in the local stack. Run `docker compose --profile mail up -d --no-build --wait` with `NOCTYRAX_AUTH_LOCAL_DEV=true`, `NOCTYRAX_AUTH_ORIGIN=http://127.0.0.1:8731`, and `NOCTYRAX_AUTH_MAIL_DIRECTORY=/app/mail`. Then run `npm run start` from `apps/web`.

Open http://127.0.0.1:8731/register. Register a synthetic address, then use `docker compose exec mail ls -t /app/mail` in the configured shell and read the relevant local .eml with `docker compose exec mail cat /app/mail/<message-id>.eml`. Do not share the link outside the local environment. Verify registration, sign-in, recovery, password change and logout. Check keyboard focus, password visibility, responsive widths and reduced motion. Invitation issuance uses `docker compose exec api /app/.venv/bin/python -m noctyrax.account_admin invite <verified-email> --organization <existing-uuid>` and does not create membership.

Phase 5 still requires explicit authorization after Phase 4 acceptance.


### Phase 4 closure (owner-reported)

Owner confirmed 25/25 backend tests twice without database reset, final Ruff, 3/3 frontend tests, audits, migrations, local stack readiness and interactive registration, verification, sign-in, password recovery/change, logout, protected account access, keyboard/focus, responsive layout and reduced motion. External SMTP and production readiness remain unverified; Starlette TestClient deprecation warning remains. The owner reported completing the Git checkpoint; the uploaded source archive contains the corrected unique invitation fixture, but not the final closure record.

### Phase 5A — TOTP, recovery codes and session management (partial)

Implemented migration 0003, separate encrypted TOTP seed storage, expiring enrollment, password + factor login without issuing a partial session, replay-resistant TOTP counters, hashed single-use recovery codes, password/factor reauthentication for factor changes, session revocation, security notifications, session listing and recent activity, and matching account UI. No dependency or lockfile changes. Manual authenticator setup key rather than QR. Existing password-only accounts continue to work; password recovery does not remove enrolled MFA. The login form resubmits the password with the second factor rather than creating a separate challenge record; passkeys and privileged-account enforcement are not implemented. The latter must be integrated with Phase 6 role policies before privileged access is enabled.

Sandbox validation: 13 MFA primitive and configuration tests passed (RFC HOTP/TOTP vectors, replay/window, Fernet and recovery codes), 3 existing frontend readiness tests passed, Python compilation, TypeScript/TSX transpile syntax and offline Alembic upgrade/downgrade SQL generation passed. Python 3.13/cryptography 46.0.4 and Node 22.16 were used, not the pinned owner runtime. Docker, PostgreSQL, Redis, Ruff, complete backend tests, Next.js full typecheck/build, browser tests and dependency audits could not be executed here. Three new database integration tests are provided but unexecuted. Run scripts/validate-phase5a.ps1 on the owner machine. Do not mark Phase 5 complete or advance to Phase 6 on this evidence alone. The five external skill collections were not included in the Git archive and are not available in this environment; existing design tokens were reused.

### Owner-directed public pages and synthetic workspace preview (out of sequence)

Owner validation of Phase 5A passed all 16 automated gates: 41 backend tests twice, 13 MFA primitive tests, 3 frontend tests, Ruff, audits, locked builds, isolated migrations and Next.js production build. Two non-blocking deprecation warnings remain. Initial authenticator enrollment failed in the browser and subsequent requests were rate-limited; Windows/Docker clocks differed by one second. Root cause and remaining MFA browser checks are unresolved. Owner requested deferring MFA troubleshooting to work on pages. No auth or rate-limit controls were changed; Phase 5 remains partial and Phase 6 remains pending.

Added five public pages, moved readiness to /status, and implemented isolated /demo, /demo/alerts, /demo/incidents and /demo/timeline with fixture-derived metrics, alert filters/review, relationship visualization, case progress, timeline sorting, navigation, command dialog and theme controls. Public art uses lightweight procedural SVG/CSS with pause and reduced-motion support. No tenant data, account API calls or live actions are available in the demo; review state is temporary. This is an early increment of Phases 7–9, not acceptance of those phases or operational modules. Full cinematic WebGL, tenant shell, persistence, live data and authorization remain pending.

Validation here: 8 frontend unit tests passed, 24 TS/TSX files transpiled without syntax errors, demo data module passed strict TypeScript, changed CSS parsed, and static initial-state markup (mocked React/Next, not a running app) had no horizontal document overflow at 1440, 1024, 390 and 320 px across landing and four demo views. Registry DNS and missing Next.js dependencies prevent full build and actual interactive browser validation here. Run npm test and npm run build on the owner machine. Existing lockfiles, API, credentials and volumes unchanged. External design skill manifests remain unavailable in this archive.

### Expanded synthetic investigation workspace

Owner requested continued page development. Added six demo views: case-scoped selectable entity graph with zoom, local indicator catalog and temporary watchlist, five illustrative ATT&CK technique hypotheses, structured fixture hunting with CSV export, derived asset inventory, and downloadable Markdown review reports. All reuse the existing eight observations and session review state. No external lookup, live telemetry, arbitrary query execution, persistent watchlist, tenant access or operational response. No auth/backend changes. Existing pages remain intact; Phase 5 browser enrollment and Phase 6 remain open.

Validation: 16 frontend unit tests passed (eight new), strict TypeScript for demo data, syntax transpilation of 25 TS/TSX files, CSS parsing and 24 static initial-state viewport checks at 1440/1024/390/320 px. Static mock previews are not a running Next.js app; full build/typecheck and interactive browser checks remain owner-side. No dependency changes. The prior pages update has not been independently confirmed built on the owner machine.

### Studio preview — owner-directed continuation

Owner confirmed the consolidated frontend built and ran after installing locked dependencies; 16/16 existing tests passed. Added six synthetic views: ordered SOAR simulation with individual approval gates and severity conditions, restricted JSON/Sigma-style exact-match detection, three fixture artifacts with actual SHA-256 verification and temporary verification activity, three guided training scenarios, four local adapter previews, and shared appearance/review settings. The shared route registry now contains 16 demo views. No backend, dependencies, lockfiles, credentials or volumes changed. Full Sigma compatibility, DAG editing, durable evidence, 15+ training scenarios, real integrations and advanced cinematic WebGL remain pending. MFA enrollment and tenant authorization remain unresolved. No operational phase is accepted by these previews.

Validation in the source workspace: 26/26 frontend unit tests passed, strict TypeScript for the two fixture logic modules, 27 TS/TSX syntax transpilation checks, CSS parse and 24 static initial-state viewport checks at 1440/1024/390/320 px passed. The latter used mocked React/Next markup, not an interactive application. Locked npm packages were not cached in this environment; full Next.js typecheck/build and interactive browser validation remain owner-side. External design skill collections are not present in the consolidated source. No Git commit or remote push was made.
### Phase 5 closure — Owner accepted

Phase 5A and 5B accepted for local development.
TOTP, QR enrollment, recovery codes, session revocation,
security activity and WebAuthn passkeys verified.

Backend: 42/42 passed.
Frontend: 26/26 passed.
Ruff, TypeScript, production build and dependency audits passed.
All MFA and passkey browser acceptance checks passed.

Production HTTPS, external SMTP and browser extension-related
hydration warning investigation remain open.

Phase 6 authorized by owner.