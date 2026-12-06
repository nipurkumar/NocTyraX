# Telemetry architecture

Bind connector credentials to tenant/source with write-only permissions and rotation. Validate schema, media type, batch size (100 events or 1 MiB uncompressed initially), depth and timestamp. Return per-item rejection reasons without echoing secrets. Return 202 only after durable receipt and outbox commit. Enforce per-tenant token buckets and backlog quotas, with 429/Retry-After or 503 on saturation.

Canonical envelope carries schema_version, source_event_id, tenant_id set by server, source_id, event_id UUID, observed_at, received_at, category, severity, actor, target, attributes, raw_ref, source_digest and normalizer_version. UTC timestamps preserve original offset as metadata, and uncertain clocks carry flags. Normalize with an explicit versioned mapping. Dedupe by tenant/source/external ID or canonical payload digest and bounded window when connector IDs are absent. Duplicate IDs with changed content require a conflict record. Enrich with bounded asynchronous providers and record source, time and missing or stale status.

PostgreSQL owns receipts, normalized events and the outbox. Workers retry transient failures with jitter and a cap (initial 5 attempts), isolate invalid events to restricted dead-letter metadata and only replay through audited operator action. Use fair tenant scheduling, 10,000 queued jobs total and 1,000 per tenant as initial laptop guardrails. Store raw bytes only under retention policy. Detect using approved rule versions and alert dedupe keys. Notify once by alert/version, tenant and recipient.

Treat Wazuh fields, Sigma logsource and ATT&CK IDs as adapter mappings with synthetic contract fixtures. Evaluate OCSF/ECS compatibility by field coverage and preserve original provenance. Provider protocol coverage, fixtures and versions require later validation.

### Alert transitions

New → Assigned via alerts.assign, Assigned → Under investigation via assigned alerts.triage, Under investigation → Escalated via alerts.escalate, Under investigation or Escalated → Resolved / False positive via assigned triage and policy (require reason, manager sign-off for critical items), Resolved or False positive → Reopened via supervisor triage with reason, Reopened → Assigned via alerts.assign. Record reassignment without changing state where allowed. Invalid/stale transitions fail atomically with audit and version checks.

Normalize factors to [0,1]. Initial score rounds 100 × (.30 severity + .20 confidence + .15 asset criticality + .10 intelligence reputation + .10 behavioral context + .15 correlation). Unknown factors use .5 with explicit missing flag and confidence coverage, never silently zero. Store inputs, source versions, contributions and score model version. Recompute on material changes, preserve history and distinguish analyst override from computed score. Calibrate with labeled synthetic fixtures before operational use.
