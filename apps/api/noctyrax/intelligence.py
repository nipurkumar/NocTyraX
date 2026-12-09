"""Explicitly authorized, offline intelligence and ATT&CK assessment endpoints."""

from typing import Annotated, Literal
from uuid import UUID

from fastapi import Query, Request
from pydantic import BaseModel, ConfigDict, StringConstraints, field_validator, model_validator
from sqlalchemy import text

from noctyrax.access import organization_context
from noctyrax.audit import record_audit
from noctyrax.auth import AuthError
from noctyrax.intelligence_domain import TECHNIQUES, normalize_indicator
from noctyrax.policy import authorize

Confidence = Literal["low", "medium", "high"]
Rationale = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")

    @field_validator("*")
    @classmethod
    def safe_text(cls, value):
        if isinstance(value, str) and any(
            (ord(char) < 32 and char not in "\n\t") or ord(char) == 127 for char in value
        ):
            raise ValueError("Unsupported control character")
        return value


class Indicator(Input):
    kind: Literal["ip", "domain", "sha256"]
    value: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=253)]
    provenance: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=160)]
    confidence: Confidence
    note: Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)] = ""

    @model_validator(mode="after")
    def normalize(self):
        self.value = normalize_indicator(self.kind, self.value)
        return self


class Target(Input):
    id: UUID


class Observation(Input):
    indicator_id: UUID
    event_id: UUID
    rationale: Rationale


class Assessment(Input):
    event_id: UUID
    technique_id: Literal["T1110", "T1078", "T1059", "T1046", "T1071", "T1562"]
    confidence: Confidence
    rationale: Rationale


QUERIES = {
    "indicators": """SELECT id,kind,value,provenance,confidence,note,status,retired_at,
                      created_at FROM noctyrax.indicators""",
    "observations": """SELECT id,indicator_id,event_id,rationale,created_at
                       FROM noctyrax.indicator_observations""",
    "assessments": """SELECT id,event_id,technique_id,confidence,rationale,created_at
                       FROM noctyrax.technique_assessments""",
}


def attach_intelligence(router, TransactionSession, principal, guard):
    def access(db, request, tenant, permissions, action=None):
        user = principal(request, db, csrf=action is not None)
        if action:
            guard(request, action, user.email)
        ctx = organization_context(
            db, user_id=user.id, tenant_id=tenant, factor_level=user.factor_level,
        )
        if not all(authorize(
            ctx, permission, resource_tenant_id=tenant, resource_allowed=True,
        ).allowed for permission in permissions):
            raise AuthError(403, "intelligence_access_denied", "Intelligence access denied")
        return ctx

    def page(db, tenant, kind, limit, offset):
        rows = db.execute(text(
            QUERIES[kind] + " WHERE tenant_id=:tenant ORDER BY created_at DESC,id DESC"
            " LIMIT :limit OFFSET :offset"
        ), {"tenant": tenant, "limit": limit + 1, "offset": offset}).mappings().all()
        return {"items": [dict(row) for row in rows[:limit]], "has_more": len(rows) > limit}

    def record(db, ctx, request, action, target):
        if target is None:
            raise AuthError(409, "intelligence_conflict", "Record already exists or is retired")
        record_audit(
            db, tenant_id=ctx.tenant_id, actor_id=ctx.membership_id,
            action=action, outcome="allowed", request_id=request.state.request_id,
        )
        return {"id": target}

    def require_event(db, tenant, event):
        if not db.scalar(text("""
            SELECT EXISTS (SELECT 1 FROM noctyrax.telemetry_events
                WHERE tenant_id=:tenant AND id=:event)
        """), {"tenant": tenant, "event": event}):
            raise AuthError(404, "resource_not_found", "Resource not found")

    @router.get("/soc/{tenant_id}/indicators")
    def indicators(tenant_id: UUID, request: Request, db: TransactionSession,
                   limit: int = Query(50, ge=1, le=100), offset: int = Query(0, ge=0, le=10000)):
        access(db, request, tenant_id, ("intelligence.read",))
        return page(db, tenant_id, "indicators", limit, offset)

    @router.post("/soc/{tenant_id}/indicator-create", status_code=201)
    def create(tenant_id: UUID, body: Indicator, request: Request, db: TransactionSession):
        ctx = access(db, request, tenant_id, ("intelligence.read", "intelligence.manage"),
                     "ioc_create")
        target = db.execute(text("""
            INSERT INTO noctyrax.indicators
                (tenant_id,created_by,kind,value,provenance,confidence,note)
            VALUES (:tenant,:member,:kind,:value,:provenance,:confidence,:note)
            ON CONFLICT (tenant_id,kind,value) DO NOTHING RETURNING id
        """), {**body.model_dump(), "tenant": tenant_id,
               "member": ctx.membership_id}).scalar_one_or_none()
        return record(db, ctx, request, "intelligence.indicator_created", target)

    @router.post("/soc/{tenant_id}/indicator-retire")
    def retire(tenant_id: UUID, body: Target, request: Request, db: TransactionSession):
        ctx = access(db, request, tenant_id, ("intelligence.read", "intelligence.manage"),
                     "ioc_retire")
        target = db.execute(text("""
            UPDATE noctyrax.indicators SET status='retired',retired_at=now()
            WHERE tenant_id=:tenant AND id=:id AND status='active' RETURNING id
        """), {"tenant": tenant_id, "id": body.id}).scalar_one_or_none()
        return record(db, ctx, request, "intelligence.indicator_retired", target)

    @router.get("/soc/{tenant_id}/indicator-observations")
    def observations(tenant_id: UUID, request: Request, db: TransactionSession,
                     limit: int = Query(50, ge=1, le=100), offset: int = Query(0, ge=0, le=10000)):
        access(db, request, tenant_id, ("intelligence.read", "events.read"))
        return page(db, tenant_id, "observations", limit, offset)

    @router.post("/soc/{tenant_id}/indicator-link", status_code=201)
    def link(tenant_id: UUID, body: Observation, request: Request, db: TransactionSession):
        ctx = access(db, request, tenant_id,
                     ("intelligence.read", "intelligence.manage", "events.read"), "ioc_link")
        require_event(db, tenant_id, body.event_id)
        indicator = db.execute(text("""
            SELECT status FROM noctyrax.indicators
            WHERE tenant_id=:tenant AND id=:id FOR UPDATE
        """), {"tenant": tenant_id, "id": body.indicator_id}).scalar_one_or_none()
        if indicator is None:
            raise AuthError(404, "resource_not_found", "Resource not found")
        if indicator != "active":
            raise AuthError(409, "intelligence_conflict", "Indicator is retired")
        target = db.execute(text("""
            INSERT INTO noctyrax.indicator_observations
                (tenant_id,created_by,indicator_id,event_id,rationale)
            VALUES (:tenant,:member,:indicator_id,:event_id,:rationale)
            ON CONFLICT (tenant_id,indicator_id,event_id) DO NOTHING RETURNING id
        """), {**body.model_dump(), "tenant": tenant_id,
               "member": ctx.membership_id}).scalar_one_or_none()
        return record(db, ctx, request, "intelligence.event_linked", target)

    @router.get("/soc/{tenant_id}/attack-catalog")
    def catalog(tenant_id: UUID, request: Request, db: TransactionSession):
        access(db, request, tenant_id, ("attack.read",))
        return {"scope": "curated_subset", "techniques": [
            {"id": key, "name": value[0], "tactics": value[1]}
            for key, value in TECHNIQUES.items()
        ]}

    @router.get("/soc/{tenant_id}/attack-assessments")
    def assessments(tenant_id: UUID, request: Request, db: TransactionSession,
                    limit: int = Query(50, ge=1, le=100), offset: int = Query(0, ge=0, le=10000)):
        access(db, request, tenant_id, ("attack.read", "events.read"))
        return page(db, tenant_id, "assessments", limit, offset)

    @router.post("/soc/{tenant_id}/attack-assess", status_code=201)
    def assess(tenant_id: UUID, body: Assessment, request: Request, db: TransactionSession):
        ctx = access(db, request, tenant_id,
                     ("attack.read", "events.read", "intelligence.manage"), "attack_assess")
        require_event(db, tenant_id, body.event_id)
        target = db.execute(text("""
            INSERT INTO noctyrax.technique_assessments
                (tenant_id,created_by,event_id,technique_id,confidence,rationale)
            VALUES (:tenant,:member,:event_id,:technique_id,:confidence,:rationale)
            ON CONFLICT (tenant_id,event_id,technique_id) DO NOTHING RETURNING id
        """), {**body.model_dump(), "tenant": tenant_id,
               "member": ctx.membership_id}).scalar_one_or_none()
        return record(db, ctx, request, "attack.assessment_created", target)
