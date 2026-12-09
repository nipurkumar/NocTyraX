"""Versioned, deterministic reported-severity rules, not verified threat attribution."""
from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import text


@dataclass(frozen=True)
class Rule:
    code: str
    severity: str
    risk_score: int


RULES = (
    Rule("reported-high-v1", "high", 70),
    Rule("reported-critical-v1", "critical", 90),
)


def match_rule(severity: str) -> Rule | None:
    return next((rule for rule in RULES if rule.severity == severity), None)


def detect_event(db, tenant: UUID, event_id: UUID, severity: str) -> bool:
    rule = match_rule(severity)
    if rule is None:
        return False
    return db.execute(text("""
        INSERT INTO noctyrax.alerts(tenant_id,event_id,rule_code,severity,risk_score)
        VALUES (:tenant,:event,:rule,:severity,:score)
        ON CONFLICT (tenant_id,event_id,rule_code) DO NOTHING RETURNING id
    """), {
        "tenant": tenant, "event": event_id, "rule": rule.code,
        "severity": rule.severity, "score": rule.risk_score,
    }).scalar_one_or_none() is not None


def backfill(db, tenant: UUID) -> int:
    # A bounded batch; the same rules and uniqueness constraints as live ingestion.
    rows = db.execute(text("""
        SELECT e.id,e.severity FROM noctyrax.telemetry_events e
        WHERE e.tenant_id=:tenant AND e.severity IN ('high','critical')
          AND NOT EXISTS (
              SELECT 1 FROM noctyrax.alerts a
              WHERE a.tenant_id=e.tenant_id AND a.event_id=e.id
          )
        ORDER BY e.received_at,e.id LIMIT 100
    """), {"tenant": tenant}).all()
    return sum(detect_event(db, tenant, row.id, row.severity) for row in rows)
