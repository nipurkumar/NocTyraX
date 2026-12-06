# Phase 1 architecture decisions

| ADR | Decision | Alternative and rationale | Revisit when |
| --- | --- | --- | --- |
| 001 | Modular monolith plus worker processes | Microservices add network and operational cost before measured need | A domain repeatedly saturates or needs a separate failure boundary |
| 002 | PostgreSQL authoritative plus transactional outbox | Redis-only delivery makes durable receipt and replay harder | Benchmarks show the outbox claim path limits throughput |
| 003 | Tenant authorization plus composite FKs and RLS | Frontend filters or RLS alone leave resource-level gaps | Integration checks find role/partition constraints |
| 004 | Opaque server sessions and same-origin gateway | Self-contained long-lived tokens complicate revocation | A validated separate client requires scoped token issuance |
| 005 | REST plus SSE | WebSockets for all features add connection state | Bidirectional collaboration has a measured need |
| 006 | Separate live, training and public demo deployments | A UI selector cannot bound credentials, storage or egress | Hosting design proves equivalent isolation |
| 007 | Immutable evidence versions and coordinated recovery | DB-only backups cannot establish object integrity | Successful restore drills justify a revised manifest |
| 008 | Explicit human approval and bounded defensive adapters | Generic action execution makes safe authorization and audit difficult | A new reviewed provider capability needs explicit policy |
| 009 | Server-renderable app with isolated lazy graphics | Static export for the authenticated app conflicts with session and route policy | Public-only build can be independently split |
| 010 | Resource profiles and provisional Python 3.12 via uv | Full stack on laptop risks saturation | Dependency and capacity benchmarks are available |

Phase 1 makes architectural choices while leaving version pins, implementation, branding and production host selection to their authorized phases.
