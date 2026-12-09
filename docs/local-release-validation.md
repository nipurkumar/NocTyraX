# NocTyraX — Local Release Validation

## Validation environment

- Windows with PowerShell 7 and WSL 2
- Docker Desktop
- Intel Core i5-1235U
- 8 GB installed RAM
- Next.js production frontend
- FastAPI, PostgreSQL and Redis backend

## Automated regression

- Backend: 209 tests passed
- Frontend: 46 tests passed
- Total: 255 tests passed
- Ruff, TypeScript and production build passed
- Python and npm dependency audits reported no known vulnerabilities

## Security validation

- Authentication and MFA lifecycle
- Role-based authorization
- Tenant isolation
- PostgreSQL runtime restrictions
- Session revocation
- Independent response approvals
- Evidence integrity verification
- Request boundary validation: 5/5 passed
- Unauthenticated and invalid route rejection

## UI and accessibility

Owner-reported manual acceptance: 48/48.

Owner-reported Lighthouse results:

| Category | Score |
| --- | ---: |
| Performance | 93 |
| Accessibility | 100 |
| Best Practices | 100 |
| SEO | 100 |

## Local performance

Initial measured workload:

- 720 successful requests out of 720
- Zero failed requests
- Maximum tested concurrency: 20
- Initial latency scenarios passed: 11/12
- Peak observed public demo throughput: 436.97 requests/sec
- Landing page P95 at concurrency 20: 64.73 ms
- Demo page P95 at concurrency 20: 75.87 ms
- Backend readiness P95 at concurrency 20: 137.14 ms

The initial backend readiness test at concurrency five
recorded a P95 of 318.55 ms, exceeding the 250 ms target.

Subsequent targeted retesting and authenticated SOC
performance acceptance were confirmed by the owner.
Detailed retest measurements were not supplied.

## Recovery and infrastructure

- Isolated database restoration completed
- Database fingerprints matched during the recovery exercise
- Runtime API and mail worker images synchronized
- PostgreSQL and Redis data volumes preserved
- Post-load container memory snapshot: 248.49 MiB
- Post-load readiness: healthy

## Validation limitations

These results describe bounded local validation.

They do not constitute an independent penetration test,
production capacity certification, formal accessibility
certification or regulatory compliance assessment.

Hosted HTTPS, production ingress, sustained-load testing,
independent image recovery and off-host disaster recovery
require separate verification.

Public demonstrations use isolated synthetic scenarios.
