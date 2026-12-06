# Proposed monorepo

| Path | Owner and purpose |
| --- | --- |
| apps/web | Next.js route groups, analyst UI and isolated public graphics |
| apps/api | FastAPI transport and Python domain packages by bounded context |
| apps/worker | Service entry points for ingestion, outbox, detectors, reports and controlled response |
| packages/contracts | OpenAPI, versioned event schemas and generated TypeScript clients |
| packages/ui, packages/config, packages/shared | Accessible primitives, build configuration and reusable pure types |
| infrastructure/adapters | Provider HTTP, storage, Redis, search and egress implementations |
| infrastructure/docker, infrastructure/nginx, infrastructure/monitoring | Deployment profiles, TLS and dashboards |
| database | Alembic revisions, migration checks and local seeds |
| fixtures, scenarios | Labeled synthetic demos and versioned learning fixtures |
| tests/unit, tests/integration, tests/e2e, tests/security, tests/performance | Contract and acceptance suites |
| docs, scripts, .github/workflows | Decisions, policies, reproducible development and CI |

Use kebab-case files in web, snake_case Python packages and SQL tables, PascalCase React components and stable opaque identifiers. Transport imports application, application imports domain and declared ports, adapters implement ports and composition roots wire them. No domain imports transport or a neighbor's private repositories. Workers use the same use cases and distinct runtime DB roles. Dependency checks enforce package ownership and prohibit cycles. Existing master structure remains a proposal for later scaffolding.
