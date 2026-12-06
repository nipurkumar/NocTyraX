# Performance budgets

Provisional budgets on core with 4 Docker CPUs, about 3.8 GiB allocation and integrated GPU. Benchmark warm and cold paths, record hardware, dataset, p50/p95, throughput, peak RSS, browser long tasks and storage growth. Baseline dataset 3 tenants, 100k events, 5k alerts and 20 concurrent analysts.

| Surface | Proposed target | Mechanism |
| --- | --- | --- |
| Public | LCP ≤2.5 s, CLS ≤0.1, INP ≤200 ms at p75 | Defer graphics, adaptive quality, static fallback |
| Authentication | Interactive login API p95 ≤750 ms at five concurrent logins | Bounded Argon2 pool and queue |
| Dashboard | p95 API ≤500 ms, usable web ≤2.5 s | Authorized projections and lazy panels |
| Alert queue | p95 ≤350 ms for 50 rows | Keyset indexes and virtualization |
| Ingestion | 50 events/s sustained for 15 min, p95 durable ack ≤500 ms | Bounded batches and backpressure |
| Graph | ≤500 nodes, ≤1k edges, initial p95 ≤1.2 s | Bound expansion and offload layout |
| Timeline | p95 ≤400 ms per page | Cursor and virtualization |
| Log explorer | p95 ≤1.5 s for indexed 24h filters, cap 5 s | Query budgets and cancellation |
| DB | p95 ≤100 ms for indexed point reads | Pool limits and query-plan checks |
| Workers | p95 ≤10 s queue age under nominal load | Leases, priority and tenant fairness |
| SSE | 40 concurrent clients, p95 fan-out ≤2 s | Scoped event hints, reconnect and replay |

Graceful degradation trims graph expansion, pauses noncritical refresh, falls back to last valid projection with age shown and disables optional jobs under pressure. Future performance tests set a repeatable baseline before adjusting budgets.
