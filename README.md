<h1 align="center">NocTyraX</h1>
<h3 align="center">Unified Security Operations & Incident Investigation Platform</h3>
<p align="center"><em>Detect the unseen. Investigate the unknown.</em></p>
<p align="center">
<img alt="Deployment" src="https://img.shields.io/badge/Deployment-Owner%20confirmed-16836b"/>
<img alt="Next.js" src="https://img.shields.io/badge/Next.js-16-black?logo=nextdotjs"/>
<img alt="FastAPI" src="https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white"/>
<img alt="PostgreSQL" src="https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white"/>
</p>
<p align="center"><a href="https://noctyrax.vercel.app"><img alt="Live application" src="https://img.shields.io/badge/Live%20Application-Launch%20NocTyraX-16836b?style=for-the-badge&logo=vercel"/></a></p>
<p align="center"><a href="https://noctyrax.vercel.app">Live application</a> · <a href="https://nipurkumar.vercel.app/projects/noctyrax">Project exhibition</a> · <a href="SECURITY.md">Security policy</a></p>

## Overview

NocTyraX is a security-focused, multi-user SOC and incident investigation engineering project combining analyst workflows, authenticated APIs, persistent data infrastructure and interactive investigation tools.

**Release status:** Implementation and deployment completed according to the project owner. Independent production security certification is not claimed.

## Capabilities

| Domain | Functionality and scope |
|---|---|
| SOC operations | Alert triage, severity prioritization, authenticated telemetry ingestion, event retrieval and summaries |
| Investigation | Case views, relationship graphs, timelines and structured hunting |
| Evidence | Artifact inspection, SHA-256 verification and investigation reporting |
| Threat intelligence | Indicator catalog, watchlist and illustrative ATT&CK hypotheses |
| Detection engineering | Restricted JSON/Sigma-style matching previews |
| Response | Approval-oriented SOAR simulations |
| Identity | Registration, email verification, password recovery, TOTP, recovery codes, WebAuthn passkeys and session management |
| Training | Guided synthetic scenarios and integration previews |

Synthetic demonstration workflows are not equivalent to live external integrations or autonomous containment.

## Architecture

```mermaid
flowchart TD
    A[Analyst browser] --> B[Next.js frontend]
    B --> C[FastAPI backend]
    C --> D[Identity and access controls]
    C --> E[SOC telemetry and domain services]
    D --> F[(PostgreSQL)]
    E --> F
    C --> G[(Redis)]
    C --> H[Audit and outbox]
    H --> F
```

## Technology stack

| Layer | Technologies |
|---|---|
| Frontend | Next.js 16, React 19, TypeScript |
| Backend | Python, FastAPI, SQLAlchemy, Alembic |
| Data | PostgreSQL, Redis |
| Security | Argon2id, TOTP, WebAuthn, CSRF and session controls |
| Infrastructure | Docker, Compose, Nginx production candidate |
| Validation | Pytest, Ruff, TypeScript, Node test runner, Gitleaks |

## Security engineering

NocTyraX emphasizes tenant-aware access, restricted database roles, secure account lifecycle, auditability and controlled mutations. Never commit credentials, private evidence, local databases or runtime logs. Use synthetic or explicitly authorized data only.

## Repository structure

```text
apps/api/             FastAPI backend
apps/web/             Next.js frontend
apps/design-system/   Standalone design showcase
packages/             Shared packages and UI
infrastructure/       Database and deployment infrastructure
scripts/              Validation and maintenance tooling
docs/                 Architecture and engineering records
compose.yaml          Local infrastructure
compose.test.yaml     Test infrastructure
compose.production.yaml  Production candidate overlay
```

## Local development

Requires Git, Node.js 22+, Python and Docker Compose. Review [.env.example](.env.example) and [PROGRESS.md](PROGRESS.md) for environment setup, infrastructure and migration instructions. Use unique local credentials.

```powershell
Set-Location apps/web
npm ci
npm run dev
```

The development frontend binds to http://127.0.0.1:8731. Backend-dependent features require configured API and database services.

```powershell
npm test
npm run typecheck
npm run build
```

## Recorded validation

| Check | Result |
|---|---|
| Phase 5 backend tests | 42/42 passed, owner-reported |
| Phase 5 frontend tests | 26/26 passed, owner-reported |
| Ruff, TypeScript, build and dependency audits at Phase 5 | Passed, owner-reported |
| MFA and passkey browser acceptance | Passed, owner-reported |
| Gitleaks 8.30.1 historical scan | No leaks detected across three commits, owner-reported |
| Deployment | Completed, owner-confirmed |

Historical validation is not a fresh test run of the current production release.

## Engineering documentation

- [Master specification](MASTER_SPEC.md)
- [Engineering instructions](AGENTS.md)
- [30-phase roadmap](PLANS.md)
- [Progress and validation](PROGRESS.md)
- [Decisions](DECISIONS.md)
- [Security](SECURITY.md)
- [Skill inventory](SKILLS.md)
- [Skill orchestration](docs/SKILL_ORCHESTRATION.md)
- [Phase 0 report](docs/phases/PHASE_0_REPORT.md)
- [Phase 1 architecture](docs/phases/PHASE_1_REPORT.md)
- [Source provenance](docs/phases/SOURCE_PROVENANCE.md)
- [Design showcase](apps/design-system/index.html)

## Author

**Nipur Kumar** — Cybersecurity & Digital Forensics

[Portfolio](https://nipurkumar.vercel.app) · [GitHub](https://github.com/nipurkumar) · [LinkedIn](https://www.linkedin.com/in/nipur-kumar-44621825a)
