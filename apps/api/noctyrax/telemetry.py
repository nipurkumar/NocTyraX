"""Authenticated metadata intake and permission-scoped operational summaries."""
from datetime import UTC, datetime, timedelta
from typing import Literal
from uuid import UUID

from fastapi import Query, Request, Response
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import text

from noctyrax.access import organization_context
from noctyrax.audit import record_audit
from noctyrax.auth import AuthError
from noctyrax.detection import detect_event
from noctyrax.ioc_matching import link_source_indicators
from noctyrax.policy import authorize


class TelemetryInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    event_key: UUID
    source: str = Field(pattern=r"^[A-Za-z0-9_.-]{1,80}$")
    category: Literal["authentication", "network", "endpoint", "application", "system"]
    severity: Literal["info", "low", "medium", "high", "critical"]
    occurred_at: datetime

    @field_validator("occurred_at")
    @classmethod
    def validate_timestamp(cls, value: datetime) -> datetime:
        if value.utcoffset() is None:
            raise ValueError("Timestamp must include a timezone")
        now = datetime.now(UTC)
        if not now - timedelta(days=30) <= value <= now + timedelta(minutes=5):
            raise ValueError("Timestamp outside accepted window")
        return value.astimezone(UTC)


def attach_telemetry(router, TransactionSession, principal, guard, settings):
    def access(db, request, tenant_id, permission, *, mutation=False):
        current = principal(request, db, csrf=mutation)
        if mutation:
            guard(request, "telemetry_ingest", current.email)
        context = organization_context(
            db, user_id=current.id, tenant_id=tenant_id, factor_level=current.factor_level
        )
        if not authorize(
            context, permission, resource_tenant_id=tenant_id, resource_allowed=True
        ).allowed:
            raise AuthError(403, "telemetry_access_denied", "Telemetry access denied")
        return current, context

    @router.get("/soc/{tenant_id}/summary")
    def summary(tenant_id: UUID, request: Request, db: TransactionSession):
        access(db, request, tenant_id, "events.read")
        rows = db.execute(text("""
            SELECT severity, count(*) AS count FROM noctyrax.telemetry_events
            WHERE tenant_id=:tenant AND received_at >= now() - interval '24 hours'
            GROUP BY severity ORDER BY severity
        """), {"tenant": tenant_id}).mappings().all()
        return {"window_hours": 24, "received": sum(row["count"] for row in rows),
                "severity": [dict(row) for row in rows]}

    @router.get("/soc/{tenant_id}/events")
    def events(
        tenant_id: UUID, request: Request, db: TransactionSession,
        limit: int = Query(50, ge=1, le=100), offset: int = Query(0, ge=0, le=10000),
    ):
        access(db, request, tenant_id, "events.read")
        rows = db.execute(text("""
            SELECT id, source, category, severity, occurred_at, received_at
            FROM noctyrax.telemetry_events WHERE tenant_id=:tenant
            ORDER BY received_at DESC, id DESC LIMIT :limit OFFSET :offset
        """), {"tenant": tenant_id, "limit": limit + 1, "offset": offset}).mappings().all()
        return {"events": [dict(row) for row in rows[:limit]], "has_more": len(rows) > limit}

    @router.post("/soc/{tenant_id}/events", status_code=201)
    def ingest(tenant_id: UUID, body: TelemetryInput, request: Request,
               response: Response, db: TransactionSession):
        current, context = access(db, request, tenant_id, "integrations.manage", mutation=True)
        row = db.execute(text("""
            INSERT INTO noctyrax.telemetry_events
                (tenant_id, actor_id, event_key, source, category, severity, occurred_at)
            VALUES (:tenant, :actor, :event_key, :source, :category, :severity, :occurred_at)
            ON CONFLICT (tenant_id, event_key) DO NOTHING RETURNING id
        """), {**body.model_dump(), "tenant": tenant_id, "actor": current.id}).scalar_one_or_none()
        if row is None:
            response.status_code = 200
            return {"accepted": False, "duplicate": True}
        record_audit(db, tenant_id=tenant_id, actor_id=context.membership_id,
                     action="telemetry.metadata_ingested", outcome="allowed",
                     request_id=request.state.request_id)
        if detect_event(db, tenant_id, row, body.severity):
            record_audit(
                db, tenant_id=tenant_id, actor_id=context.membership_id,
                action="alert.generated", outcome="allowed", request_id=request.state.request_id,
            )
        if link_source_indicators(db, tenant_id, context.membership_id, row, body.source):
            record_audit(
                db, tenant_id=tenant_id, actor_id=context.membership_id,
                action="intelligence.source_matched", outcome="allowed",
                request_id=request.state.request_id,
            )
        return {"accepted": True, "duplicate": False, "id": row}

    from noctyrax.operations import attach_operations

    attach_operations(router, TransactionSession, principal, guard)

    from noctyrax.intelligence import attach_intelligence

    attach_intelligence(router, TransactionSession, principal, guard)

    from noctyrax.advanced import attach_advanced

    attach_advanced(router, TransactionSession, principal, guard, settings)

    from noctyrax.studio import attach_studio

    attach_studio(router, TransactionSession, principal, guard)
