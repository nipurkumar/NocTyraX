"""Tenant-scoped advanced SOC APIs. All response actions are internal recommendations."""

import json
from typing import Literal
from uuid import UUID

from fastapi import Query, Request
from pydantic import Field
from sqlalchemy import text

from noctyrax.access import organization_context
from noctyrax.advanced_domain import (
    RECOMMENDATIONS,
    Asset,
    Hunt,
    Input,
    Integration,
    Playbook,
    SavedHunt,
    SigmaRule,
    TrainingSubmission,
    correlate,
    eligible,
    matches,
    training_catalog,
    training_score,
)
from noctyrax.audit import record_audit
from noctyrax.auth import AuthError
from noctyrax.mail import enqueue_mail
from noctyrax.policy import authorize
from noctyrax.roles import PRIVILEGED_PERMISSIONS


class Target(Input):
    id: UUID


class RuleTest(Target):
    hours: int = Field(default=24, ge=1, le=168, strict=True)


class RunRequest(Input):
    playbook_id: UUID
    incident_id: UUID


class Decision(Target):
    decision: Literal["approved", "rejected"]


def attach_advanced(router, TransactionSession, principal, guard, settings):
    def access(db, request, tenant, permissions=(), *, action=None, any_of=()):
        user = principal(request, db, csrf=action is not None)
        if action:
            guard(request, action, user.email)
        ctx = organization_context(
            db, user_id=user.id, tenant_id=tenant, factor_level=user.factor_level,
        )

        if ctx.grants & PRIVILEGED_PERMISSIONS and (
            not ctx.mfa_enrolled or ctx.factor_level != "mfa"
        ):
            raise AuthError(403, "mfa_required", "MFA required")

        def permits(permission):
            return authorize(ctx, permission, resource_tenant_id=tenant, resource_allowed=True).allowed

        if not all(permits(p) for p in permissions) or (any_of and not any(permits(p) for p in any_of)):
            raise AuthError(403, "advanced_access_denied", "Advanced SOC access denied")
        return ctx

    def audit(db, ctx, request, action):
        record_audit(db, tenant_id=ctx.tenant_id, actor_id=ctx.membership_id,
                     action=action, outcome="allowed", request_id=request.state.request_id)

    def missing():
        return AuthError(404, "resource_not_found", "Resource not found")

    def conflict():
        return AuthError(409, "advanced_conflict", "Operation conflicts with current state")

    def page(db, sql, params, limit, offset):
        rows = db.execute(text(sql + " ORDER BY created_at DESC,id DESC LIMIT :limit OFFSET :offset"),
                          {**params, "limit": limit + 1, "offset": offset}).mappings().all()
        return {"items": [dict(row) for row in rows[:limit]], "has_more": len(rows) > limit}

    def definitions(db, tenant, kind, limit, offset):
        return page(db, """
            SELECT id,name,definition,created_at FROM noctyrax.advanced_definitions
            WHERE tenant_id=:tenant AND kind=:kind
        """, {"tenant": tenant, "kind": kind}, limit, offset)

    def definition(db, tenant, kind, target):
        row = db.scalar(text("""
            SELECT definition FROM noctyrax.advanced_definitions
            WHERE tenant_id=:tenant AND kind=:kind AND id=:id
        """), {"tenant": tenant, "kind": kind, "id": target})
        if row is None:
            raise missing()
        return row

    def save(db, ctx, request, kind, name, payload):
        target = db.scalar(text("""
            INSERT INTO noctyrax.advanced_definitions(tenant_id,created_by,kind,name,definition)
            VALUES (:tenant,:member,:kind,:name,CAST(:definition AS jsonb))
            ON CONFLICT (tenant_id,kind,name) DO NOTHING RETURNING id
        """), {"tenant": ctx.tenant_id, "member": ctx.membership_id, "kind": kind,
               "name": name, "definition": json.dumps(payload, ensure_ascii=True)})
        if target is None:
            raise conflict()
        audit(db, ctx, request, f"advanced.{kind}_created")
        return {"id": target}

    def events(db, tenant, query, cap=500):
        rows = db.execute(text("""
            SELECT id,source,category,severity,occurred_at,received_at
            FROM noctyrax.telemetry_events
            WHERE tenant_id=:tenant
              AND occurred_at>=now()-make_interval(hours=>:hours)
              AND occurred_at<=now()
              AND (CAST(:source AS text) IS NULL OR source=:source)
              AND (CAST(:category AS text) IS NULL OR category=:category)
              AND (CAST(:severity AS text) IS NULL OR severity=:severity)
            ORDER BY occurred_at DESC,id DESC LIMIT :cap
        """), {"tenant": tenant, **query.model_dump(), "cap": cap + 1}).mappings().all()
        return [dict(row) for row in rows[:cap]], len(rows) > cap

    @router.get("/soc/{tenant_id}/correlation")
    def correlation(tenant_id: UUID, request: Request, db: TransactionSession):
        access(db, request, tenant_id, ("correlation.read", "events.read"))
        rows, truncated = events(db, tenant_id, Hunt())
        return {"groups": correlate(rows), "sampled": len(rows), "truncated": truncated,
                "hours": 24, "bucket_minutes": 15, "mode": "source_time_heuristic"}

    @router.get("/soc/{tenant_id}/hunt-saved")
    def hunts(tenant_id: UUID, request: Request, db: TransactionSession,
              limit: int = Query(50, ge=1, le=100), offset: int = Query(0, ge=0, le=10000)):
        access(db, request, tenant_id, ("hunting.execute", "events.read"))
        return definitions(db, tenant_id, "hunt", limit, offset)

    def hunt_result(db, ctx, request, query):
        rows, truncated = events(db, ctx.tenant_id, query, 100)
        audit(db, ctx, request, "advanced.hunt_executed")
        return {"items": rows, "truncated": truncated, "limit": 100}

    @router.post("/soc/{tenant_id}/hunt-query")
    def hunt(tenant_id: UUID, body: Hunt, request: Request, db: TransactionSession):
        ctx = access(db, request, tenant_id, ("hunting.execute", "events.read"), action="hunt_query")
        return hunt_result(db, ctx, request, body)

    @router.post("/soc/{tenant_id}/hunt-save", status_code=201)
    def save_hunt(tenant_id: UUID, body: SavedHunt, request: Request, db: TransactionSession):
        ctx = access(db, request, tenant_id, ("hunting.execute", "events.read"), action="hunt_save")
        return save(db, ctx, request, "hunt", body.name, body.query.model_dump())

    @router.post("/soc/{tenant_id}/hunt-run")
    def run_hunt(tenant_id: UUID, body: Target, request: Request, db: TransactionSession):
        ctx = access(db, request, tenant_id, ("hunting.execute", "events.read"), action="hunt_run")
        query = Hunt.model_validate(definition(db, tenant_id, "hunt", body.id))
        return hunt_result(db, ctx, request, query)

    @router.get("/soc/{tenant_id}/sigma-rules")
    def sigma_rules(tenant_id: UUID, request: Request, db: TransactionSession,
                    limit: int = Query(50, ge=1, le=100), offset: int = Query(0, ge=0, le=10000)):
        access(db, request, tenant_id, ("detection.read",))
        return definitions(db, tenant_id, "sigma", limit, offset)

    @router.post("/soc/{tenant_id}/sigma-save", status_code=201)
    def sigma_save(tenant_id: UUID, body: SigmaRule, request: Request, db: TransactionSession):
        ctx = access(db, request, tenant_id, ("detection.read", "detection.create"), action="sigma_save")
        return save(db, ctx, request, "sigma", body.title, body.model_dump())

    @router.post("/soc/{tenant_id}/sigma-test")
    def sigma_test(tenant_id: UUID, body: RuleTest, request: Request, db: TransactionSession):
        ctx = access(db, request, tenant_id, ("detection.read", "detection.test", "events.read"),
                     action="sigma_test")
        rule = SigmaRule.model_validate(definition(db, tenant_id, "sigma", body.id))
        rows, truncated = events(db, tenant_id, Hunt(hours=body.hours))
        matched = [row for row in rows if matches(rule, row)]
        audit(db, ctx, request, "advanced.sigma_tested")
        return {"items": matched[:100], "matched": len(matched), "sampled": len(rows),
                "truncated": truncated or len(matched) > 100, "mode": "preview_only"}

    @router.get("/soc/{tenant_id}/playbooks")
    def playbooks(tenant_id: UUID, request: Request, db: TransactionSession,
                  limit: int = Query(50, ge=1, le=100), offset: int = Query(0, ge=0, le=10000)):
        access(db, request, tenant_id, any_of=("automation.read", "automation.approve"))
        return definitions(db, tenant_id, "playbook", limit, offset)

    @router.post("/soc/{tenant_id}/playbook-save", status_code=201)
    def playbook_save(tenant_id: UUID, body: Playbook, request: Request, db: TransactionSession):
        ctx = access(db, request, tenant_id, ("automation.read", "automation.create"),
                     action="playbook_save")
        return save(db, ctx, request, "playbook", body.name, body.model_dump())

    @router.get("/soc/{tenant_id}/playbook-runs")
    def runs(tenant_id: UUID, request: Request, db: TransactionSession,
             limit: int = Query(50, ge=1, le=100), offset: int = Query(0, ge=0, le=10000)):
        access(db, request, tenant_id, ("incidents.read",),
               any_of=("automation.read", "automation.approve"))
        return page(db, """
            SELECT id,playbook_id,incident_id,requested_by,state,decided_by,decided_at,
                   executed_at,recommendation,created_at FROM noctyrax.playbook_runs
            WHERE tenant_id=:tenant
        """, {"tenant": tenant_id}, limit, offset)

    def open_incident(db, tenant, incident):
        row = db.execute(text("""
            SELECT i.state,a.severity FROM noctyrax.incidents i
            JOIN noctyrax.alerts a ON a.tenant_id=i.tenant_id AND a.id=i.alert_id
            WHERE i.tenant_id=:tenant AND i.id=:id FOR UPDATE OF i
        """), {"tenant": tenant, "id": incident}).one_or_none()
        if row is None:
            raise missing()
        if row.state != "open":
            raise conflict()
        return row.severity

    @router.post("/soc/{tenant_id}/playbook-request", status_code=201)
    def request_run(tenant_id: UUID, body: RunRequest, request: Request, db: TransactionSession):
        ctx = access(db, request, tenant_id, ("automation.read", "automation.execute", "incidents.read", "alerts.read"),
                     action="playbook_request")
        playbook = Playbook.model_validate(definition(db, tenant_id, "playbook", body.playbook_id))
        if not eligible(playbook, open_incident(db, tenant_id, body.incident_id)):
            raise conflict()
        target = db.scalar(text("""
            INSERT INTO noctyrax.playbook_runs(tenant_id,playbook_id,incident_id,requested_by)
            VALUES (:tenant,:playbook_id,:incident_id,:member)
            ON CONFLICT (tenant_id,playbook_id,incident_id) DO NOTHING RETURNING id
        """), {**body.model_dump(), "tenant": tenant_id, "member": ctx.membership_id})
        if target is None:
            raise conflict()
        audit(db, ctx, request, "advanced.playbook_requested")
        return {"id": target, "state": "pending"}

    def run_row(db, tenant, target):
        row = db.execute(text("""
            SELECT id,playbook_id,incident_id,requested_by,state,decided_by
            FROM noctyrax.playbook_runs WHERE tenant_id=:tenant AND id=:id
        """), {"tenant": tenant, "id": target}).one_or_none()
        if row is None:
            raise missing()
        return row

    @router.post("/soc/{tenant_id}/playbook-decide")
    def decide(tenant_id: UUID, body: Decision, request: Request, db: TransactionSession):
        ctx = access(db, request, tenant_id, ("automation.approve", "incidents.read"), action="playbook_decide")
        row = run_row(db, tenant_id, body.id)
        if row.requested_by == ctx.membership_id:
            raise AuthError(403, "independent_approval_required", "Independent approval required")
        if body.decision == "approved":
            open_incident(db, tenant_id, row.incident_id)
        target = db.scalar(text("""
            UPDATE noctyrax.playbook_runs SET state=:decision,decided_by=:member,decided_at=now()
            WHERE tenant_id=:tenant AND id=:id AND state='pending' AND requested_by<>:member
            RETURNING id
        """), {**body.model_dump(), "tenant": tenant_id, "member": ctx.membership_id})
        if target is None:
            raise conflict()
        audit(db, ctx, request, f"advanced.playbook_{body.decision}")
        if settings.auth_mail_key:
            recipient = db.scalar(text("""
                SELECT u.email FROM noctyrax.memberships m
                JOIN noctyrax.users u ON u.id=m.user_id
                WHERE m.tenant_id=:tenant AND m.id=:member
                  AND m.status='active' AND u.status='active'
            """), {"tenant": tenant_id, "member": row.requested_by})
            if recipient:
                enqueue_mail(db, settings, recipient, "playbook_decision")
        return {"id": target, "state": body.decision}

    @router.post("/soc/{tenant_id}/playbook-execute")
    def execute(tenant_id: UUID, body: Target, request: Request, db: TransactionSession):
        ctx = access(db, request, tenant_id, ("automation.execute", "automation.read", "incidents.read", "alerts.read"),
                     action="playbook_execute")
        row = run_row(db, tenant_id, body.id)
        if row.requested_by != ctx.membership_id:
            raise AuthError(403, "requester_required", "Only the requesting analyst may execute")
        if row.state != "approved":
            raise conflict()
        severity = open_incident(db, tenant_id, row.incident_id)
        playbook = Playbook.model_validate(definition(db, tenant_id, "playbook", row.playbook_id))
        if not eligible(playbook, severity):
            raise conflict()
        # No external side effects. The only execution is a recorded internal recommendation.
        target = db.scalar(text("""
            UPDATE noctyrax.playbook_runs SET state='executed',executed_at=now(),
                recommendation=:recommendation
            WHERE tenant_id=:tenant AND id=:id AND state='approved' AND requested_by=:member
            RETURNING id
        """), {"tenant": tenant_id, "id": body.id, "member": ctx.membership_id,
               "recommendation": RECOMMENDATIONS[playbook.action]})
        if target is None:
            raise conflict()
        audit(db, ctx, request, "advanced.playbook_executed")
        return {"id": target, "state": "executed", "recommendation": RECOMMENDATIONS[playbook.action]}

    @router.get("/soc/{tenant_id}/assets")
    def assets(tenant_id: UUID, request: Request, db: TransactionSession,
               limit: int = Query(50, ge=1, le=100), offset: int = Query(0, ge=0, le=10000)):
        access(db, request, tenant_id, ("assets.read",))
        return definitions(db, tenant_id, "asset", limit, offset)

    @router.post("/soc/{tenant_id}/asset-register", status_code=201)
    def register_asset(tenant_id: UUID, body: Asset, request: Request, db: TransactionSession):
        # Admin may register authorized intake sources; no grant to modify endpoints.
        ctx = access(db, request, tenant_id, ("assets.read",),
                     any_of=("assets.manage", "integrations.manage"), action="asset_register")
        return save(db, ctx, request, "asset", body.name, body.model_dump())

    @router.get("/soc/{tenant_id}/integrations")
    def integrations(tenant_id: UUID, request: Request, db: TransactionSession,
                     limit: int = Query(50, ge=1, le=100), offset: int = Query(0, ge=0, le=10000)):
        access(db, request, tenant_id, ("integrations.manage",))
        result = definitions(db, tenant_id, "integration", limit, offset)
        # Integration managers may inspect aggregate intake health of their registered sources.
        # No raw telemetry or unrelated source names are exposed.
        names = [row["name"] for row in result["items"]
                 if row["definition"]["adapter"] == "manual_metadata"]
        health = {}
        if names:
            rows = db.execute(text("""
                SELECT source,count(*) AS received_24h,max(received_at) AS last_received
                FROM noctyrax.telemetry_events
                WHERE tenant_id=:tenant AND source=ANY(CAST(:names AS text[]))
                  AND received_at>=now()-interval '24 hours'
                GROUP BY source
            """), {"tenant": tenant_id, "names": names}).mappings().all()
            health = {row["source"]: dict(row) for row in rows}
        for row in result["items"]:
            if row["definition"]["adapter"] == "manual_metadata":
                row["health"] = health.get(row["name"], {
                    "received_24h": 0, "last_received": None,
                })
        return result

    @router.post("/soc/{tenant_id}/integration-register", status_code=201)
    def register_integration(tenant_id: UUID, body: Integration, request: Request, db: TransactionSession):
        ctx = access(db, request, tenant_id, ("integrations.manage",), action="integration_register")
        return save(db, ctx, request, "integration", body.name, body.model_dump())

    @router.get("/soc/{tenant_id}/training-catalog")
    def catalog(tenant_id: UUID, request: Request, db: TransactionSession):
        access(db, request, tenant_id)
        return {"mode": "synthetic_training", "scenarios": training_catalog()}

    @router.get("/soc/{tenant_id}/training-attempts")
    def attempts(tenant_id: UUID, request: Request, db: TransactionSession,
                 limit: int = Query(50, ge=1, le=100), offset: int = Query(0, ge=0, le=10000)):
        ctx = access(db, request, tenant_id)
        return page(db, """
            SELECT id,scenario,score,created_at FROM noctyrax.training_attempts
            WHERE tenant_id=:tenant AND member_id=:member
        """, {"tenant": tenant_id, "member": ctx.membership_id}, limit, offset)

    @router.post("/soc/{tenant_id}/training-submit", status_code=201)
    def submit(tenant_id: UUID, body: TrainingSubmission, request: Request, db: TransactionSession):
        ctx = access(db, request, tenant_id, action="training_submit")
        score = training_score(body)
        target = db.scalar(text("""
            INSERT INTO noctyrax.training_attempts(tenant_id,member_id,scenario,score)
            VALUES (:tenant,:member,:scenario,:score) RETURNING id
        """), {"tenant": tenant_id, "member": ctx.membership_id, "scenario": body.scenario, "score": score})
        return {"id": target, "score": score, "mode": "synthetic_training"}
