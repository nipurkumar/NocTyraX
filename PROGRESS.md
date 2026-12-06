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
