"""Operational SOC API: tenant-scoped, bounded, explicit permission checks."""
import hashlib
from dataclasses import asdict
from typing import Literal
from uuid import UUID

from fastapi import Query, Request
from pydantic import BaseModel, ConfigDict
from sqlalchemy import text

from noctyrax.access import organization_context
from noctyrax.audit import record_audit
from noctyrax.auth import AuthError
from noctyrax.detection import RULES, backfill
from noctyrax.policy import authorize
from noctyrax.soc_domain import allowed_transition, canonical_snapshot


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Target(Input):
    id: UUID


class Triage(Target):
    state: Literal["in_review", "false_positive", "escalated"]


class ResponseInput(Target):
    kind: Literal["review_endpoint", "review_network", "review_account"]


class DecisionInput(Target):
    decision: Literal["approved", "rejected"]


def conflict():
    return AuthError(409, "operation_conflict", "Operation conflicts with the current state")


def missing():
    return AuthError(404, "resource_not_found", "Resource not found")


# Fixed SQL fragments; no identifiers or predicates originate from requests.
LISTS = {
    "alerts": """SELECT id,event_id,rule_code,severity,risk_score,state,assigned_to,
                        created_at,updated_at FROM noctyrax.alerts""",
    "incidents": """SELECT id,alert_id,state,created_at,closed_at FROM noctyrax.incidents""",
    "evidence": """SELECT id,incident_id,snapshot,sha256,created_at
                   FROM noctyrax.evidence_snapshots""",
    "responses": """SELECT id,incident_id,kind,state,requested_by,decided_by,
                    decided_at,created_at FROM noctyrax.response_requests""",
    "reports": """SELECT id,counts,created_at FROM noctyrax.soc_reports""",
    "audit": """SELECT id,actor_id,action,outcome,request_id,created_at
                FROM noctyrax.audit_events""",
}

GRAPH = """
    SELECT i.id AS incident_id,i.state AS incident_state,i.created_at AS incident_created_at,
           a.id AS alert_id,a.rule_code,a.state AS alert_state,a.severity,a.risk_score,
           a.created_at AS alert_created_at,e.id AS event_id,e.source,e.category,
           e.occurred_at,e.received_at
    FROM noctyrax.incidents i
    JOIN noctyrax.alerts a ON a.tenant_id=i.tenant_id AND a.id=i.alert_id
    JOIN noctyrax.telemetry_events e ON e.tenant_id=a.tenant_id AND e.id=a.event_id
    WHERE i.tenant_id=:tenant AND i.id=:id
"""


def attach_operations(router, TransactionSession, principal, guard):
    def context(db, request, tenant, permissions, *, action=None, any_of=()):
        user = principal(request, db, csrf=action is not None)
        if action:
            guard(request, action, user.email)
        ctx = organization_context(
            db, user_id=user.id, tenant_id=tenant, factor_level=user.factor_level
        )

        def permits(permission):
            return authorize(
                ctx, permission, resource_tenant_id=tenant, resource_allowed=True
            ).allowed

        if not all(permits(p) for p in permissions) or (
            any_of and not any(permits(p) for p in any_of)
        ):
            raise AuthError(403, "soc_access_denied", "Operational access denied")
        return ctx

    def audit(db, ctx, request, action):
        record_audit(
            db, tenant_id=ctx.tenant_id, actor_id=ctx.membership_id,
            action=action, outcome="allowed", request_id=request.state.request_id,
        )

    def page(db, tenant, kind, limit, offset, *, event_details=False):
        query = LISTS[kind]
        if kind == "alerts" and event_details:
            query = """
                SELECT a.id,a.event_id,a.rule_code,a.severity,a.risk_score,a.state,
                    a.assigned_to,a.created_at,a.updated_at,
                    (SELECT e.source FROM noctyrax.telemetry_events e
                        WHERE e.tenant_id=a.tenant_id AND e.id=a.event_id) AS source,
                    (SELECT e.category FROM noctyrax.telemetry_events e
                        WHERE e.tenant_id=a.tenant_id AND e.id=a.event_id) AS category
                FROM noctyrax.alerts a
            """
        order = "risk_score DESC,created_at DESC,id DESC" if kind == "alerts" else "created_at DESC,id DESC"
        rows = db.execute(text(
            query + " WHERE tenant_id=:tenant"
            + f" ORDER BY {order} LIMIT :limit OFFSET :offset"
        ), {"tenant": tenant, "limit": limit + 1, "offset": offset}).mappings().all()
        items = [dict(row) for row in rows[:limit]]
        if kind == "evidence":
            for item in items:
                item["integrity_valid"] = (
                    hashlib.sha256(item["snapshot"].encode("utf-8")).hexdigest()
                    == item["sha256"]
                )
        return {"items": items, "has_more": len(rows) > limit}

    def locked_incident(db, tenant, target):
        row = db.execute(text("""
            SELECT id,state FROM noctyrax.incidents
            WHERE tenant_id=:tenant AND id=:id FOR UPDATE
        """), {"tenant": tenant, "id": target}).one_or_none()
        if row is None:
            raise missing()
        if row.state != "open":
            raise conflict()
        return row

    @router.get("/soc/{tenant_id}/detection")
    def detection(tenant_id: UUID, request: Request, db: TransactionSession):
        context(db, request, tenant_id, (), any_of=("detection.read", "integrations.manage"))
        return {"rules": [asdict(rule) for rule in RULES], "mode": "reported_severity"}

    @router.post("/soc/{tenant_id}/backfill")
    def historical_detection(tenant_id: UUID, request: Request, db: TransactionSession):
        ctx = context(db, request, tenant_id, ("detection.create", "events.read", "alerts.read"),
                      action="soc_backfill")
        count = backfill(db, tenant_id)
        audit(db, ctx, request, "detection.backfill")
        return {"generated": count, "batch_limit": 100}

    @router.get("/soc/{tenant_id}/operations-summary")
    def operations_summary(tenant_id: UUID, request: Request, db: TransactionSession):
        ctx = context(db, request, tenant_id, (), any_of=("alerts.read", "incidents.read"))
        result = {}
        if authorize(ctx, "alerts.read", resource_tenant_id=tenant_id, resource_allowed=True).allowed:
            row = db.execute(text("""
                SELECT count(*) AS total,
                    count(*) FILTER (WHERE state IN ('open','in_review')) AS open
                FROM noctyrax.alerts WHERE tenant_id=:tenant
            """), {"tenant": tenant_id}).mappings().one()
            result["alerts"] = dict(row)
        if authorize(ctx, "incidents.read", resource_tenant_id=tenant_id, resource_allowed=True).allowed:
            row = db.execute(text("""
                SELECT count(*) AS total,count(*) FILTER (WHERE state='open') AS open
                FROM noctyrax.incidents WHERE tenant_id=:tenant
            """), {"tenant": tenant_id}).mappings().one()
            result["incidents"] = dict(row)
        return result

    @router.get("/soc/{tenant_id}/alerts")
    def alerts(tenant_id: UUID, request: Request, db: TransactionSession,
               limit: int = Query(50, ge=1, le=100), offset: int = Query(0, ge=0, le=10000)):
        ctx = context(db, request, tenant_id, ("alerts.read",))
        event_details = authorize(
            ctx, "events.read", resource_tenant_id=tenant_id, resource_allowed=True
        ).allowed
        return page(db, tenant_id, "alerts", limit, offset, event_details=event_details)

    @router.post("/soc/{tenant_id}/triage")
    def triage(tenant_id: UUID, body: Triage, request: Request, db: TransactionSession):
        permission = "alerts.escalate" if body.state == "escalated" else "alerts.triage"
        ctx = context(db, request, tenant_id, ("alerts.read", permission), action="soc_triage")
        row = db.execute(text("""
            SELECT state FROM noctyrax.alerts
            WHERE tenant_id=:tenant AND id=:id FOR UPDATE
        """), {"tenant": tenant_id, "id": body.id}).one_or_none()
        if row is None:
            raise missing()
        if not allowed_transition(row.state, body.state):
            raise conflict()
        db.execute(text("""
            UPDATE noctyrax.alerts SET state=:state,updated_at=now()
            WHERE tenant_id=:tenant AND id=:id
        """), {"tenant": tenant_id, "id": body.id, "state": body.state})
        audit(db, ctx, request, f"alert.{body.state}")
        return {"id": body.id, "state": body.state}

    @router.post("/soc/{tenant_id}/assign")
    def assign(tenant_id: UUID, body: Target, request: Request, db: TransactionSession):
        ctx = context(db, request, tenant_id, ("alerts.read", "alerts.assign"),
                      action="soc_assign")
        row = db.execute(text("""
            UPDATE noctyrax.alerts SET assigned_to=:member,updated_at=now()
            WHERE tenant_id=:tenant AND id=:id AND state IN ('open','in_review')
              AND (assigned_to IS NULL OR assigned_to=:member) RETURNING id
        """), {"tenant": tenant_id, "id": body.id, "member": ctx.membership_id}).scalar_one_or_none()
        if row is None:
            raise conflict()
        audit(db, ctx, request, "alert.assigned")
        return {"id": row}

    @router.get("/soc/{tenant_id}/incidents")
    def incidents(tenant_id: UUID, request: Request, db: TransactionSession,
                  limit: int = Query(50, ge=1, le=100), offset: int = Query(0, ge=0, le=10000)):
        context(db, request, tenant_id, ("incidents.read",))
        return page(db, tenant_id, "incidents", limit, offset)

    @router.post("/soc/{tenant_id}/incident-create", status_code=201)
    def create_incident(tenant_id: UUID, body: Target, request: Request, db: TransactionSession):
        ctx = context(db, request, tenant_id, ("alerts.read", "incidents.create"),
                      action="soc_incident_create")
        row = db.execute(text("""
            SELECT state FROM noctyrax.alerts WHERE tenant_id=:tenant AND id=:id FOR UPDATE
        """), {"tenant": tenant_id, "id": body.id}).one_or_none()
        if row is None:
            raise missing()
        if row.state != "escalated":
            raise conflict()
        target = db.execute(text("""
            INSERT INTO noctyrax.incidents(tenant_id,alert_id,created_by)
            VALUES (:tenant,:id,:member) ON CONFLICT (tenant_id,alert_id) DO NOTHING RETURNING id
        """), {"tenant": tenant_id, "id": body.id, "member": ctx.membership_id}).scalar_one_or_none()
        if target is None:
            raise conflict()
        audit(db, ctx, request, "incident.created")
        return {"id": target}

    @router.post("/soc/{tenant_id}/incident-close")
    def close_incident(tenant_id: UUID, body: Target, request: Request, db: TransactionSession):
        ctx = context(db, request, tenant_id, ("incidents.read", "incidents.close"),
                      action="soc_incident_close")
        locked_incident(db, tenant_id, body.id)
        pending = db.scalar(text("""
            SELECT EXISTS (SELECT 1 FROM noctyrax.response_requests
                WHERE tenant_id=:tenant AND incident_id=:id AND state='pending')
                OR EXISTS (SELECT 1 FROM noctyrax.playbook_runs
                WHERE tenant_id=:tenant AND incident_id=:id AND state='pending')
                OR EXISTS (SELECT 1 FROM noctyrax.case_tasks
                WHERE tenant_id=:tenant AND incident_id=:id AND state IN ('open','claimed'))
        """), {"tenant": tenant_id, "id": body.id})
        if pending:
            raise conflict()
        db.execute(text("""
            UPDATE noctyrax.incidents SET state='closed',closed_at=now()
            WHERE tenant_id=:tenant AND id=:id
        """), {"tenant": tenant_id, "id": body.id})
        audit(db, ctx, request, "incident.closed")
        return {"id": body.id, "state": "closed"}

    @router.get("/soc/{tenant_id}/graph")
    def graph(tenant_id: UUID, request: Request, db: TransactionSession, id: UUID):
        context(db, request, tenant_id,
                ("incidents.read", "alerts.read", "events.read", "correlation.read"))
        row = db.execute(text(GRAPH), {"tenant": tenant_id, "id": id}).mappings().one_or_none()
        if row is None:
            raise missing()
        return dict(row)

    @router.get("/soc/{tenant_id}/evidence")
    def evidence(tenant_id: UUID, request: Request, db: TransactionSession,
                 limit: int = Query(50, ge=1, le=100), offset: int = Query(0, ge=0, le=10000)):
        context(db, request, tenant_id, ("evidence.read",))
        return page(db, tenant_id, "evidence", limit, offset)

    @router.post("/soc/{tenant_id}/evidence-capture", status_code=201)
    def capture(tenant_id: UUID, body: Target, request: Request, db: TransactionSession):
        ctx = context(db, request, tenant_id,
                      ("evidence.upload", "incidents.read", "alerts.read", "events.read"),
                      action="soc_evidence_capture")
        row = db.execute(text(GRAPH), {"tenant": tenant_id, "id": body.id}).mappings().one_or_none()
        if row is None:
            raise missing()
        snapshot, digest = canonical_snapshot(row)
        target = db.execute(text("""
            INSERT INTO noctyrax.evidence_snapshots
                (tenant_id,incident_id,created_by,snapshot,sha256)
            VALUES (:tenant,:id,:member,:snapshot,:digest)
            ON CONFLICT (tenant_id,incident_id) DO NOTHING RETURNING id
        """), {"tenant": tenant_id, "id": body.id, "member": ctx.membership_id,
               "snapshot": snapshot, "digest": digest}).scalar_one_or_none()
        if target is None:
            raise conflict()
        audit(db, ctx, request, "evidence.snapshot_captured")
        return {"id": target, "sha256": digest}

    @router.get("/soc/{tenant_id}/responses")
    def responses(tenant_id: UUID, request: Request, db: TransactionSession,
                  limit: int = Query(50, ge=1, le=100), offset: int = Query(0, ge=0, le=10000)):
        ctx = context(db, request, tenant_id, ("incidents.read",),
                      any_of=("automation.read", "automation.create", "automation.approve"))
        return {**page(db, tenant_id, "responses", limit, offset),
                "membership_id": ctx.membership_id}

    @router.post("/soc/{tenant_id}/response-request", status_code=201)
    def request_response(tenant_id: UUID, body: ResponseInput, request: Request,
                         db: TransactionSession):
        ctx = context(db, request, tenant_id, ("incidents.read", "automation.create"),
                      action="soc_response_request")
        locked_incident(db, tenant_id, body.id)
        target = db.execute(text("""
            INSERT INTO noctyrax.response_requests(tenant_id,incident_id,requested_by,kind)
            VALUES (:tenant,:id,:member,:kind)
            ON CONFLICT (tenant_id,incident_id,kind) DO NOTHING RETURNING id
        """), {"tenant": tenant_id, "id": body.id, "member": ctx.membership_id,
               "kind": body.kind}).scalar_one_or_none()
        if target is None:
            raise conflict()
        audit(db, ctx, request, "response.requested")
        return {"id": target, "state": "pending"}

    @router.post("/soc/{tenant_id}/response-decide")
    def decide_response(tenant_id: UUID, body: DecisionInput, request: Request,
                        db: TransactionSession):
        ctx = context(db, request, tenant_id, ("incidents.read", "automation.approve"),
                      action="soc_response_decide")
        incident = db.scalar(text("""
            SELECT incident_id FROM noctyrax.response_requests
            WHERE tenant_id=:tenant AND id=:id
        """), {"tenant": tenant_id, "id": body.id})
        if incident is None:
            raise missing()
        locked_incident(db, tenant_id, incident)
        target = db.execute(text("""
            UPDATE noctyrax.response_requests
            SET state=:state,decided_by=:member,decided_at=now()
            WHERE tenant_id=:tenant AND id=:id AND state='pending'
              AND requested_by<>:member RETURNING id
        """), {"tenant": tenant_id, "id": body.id, "member": ctx.membership_id,
               "state": body.decision}).scalar_one_or_none()
        if target is None:
            raise conflict()
        audit(db, ctx, request, f"response.{body.decision}")
        return {"id": target, "state": body.decision, "executed": False}

    @router.get("/soc/{tenant_id}/reports")
    def reports(tenant_id: UUID, request: Request, db: TransactionSession,
                limit: int = Query(50, ge=1, le=100), offset: int = Query(0, ge=0, le=10000)):
        context(db, request, tenant_id, ("reports.read",))
        return page(db, tenant_id, "reports", limit, offset)

    @router.post("/soc/{tenant_id}/report-generate", status_code=201)
    def generate_report(tenant_id: UUID, request: Request, db: TransactionSession):
        ctx = context(db, request, tenant_id, ("reports.generate",), action="soc_report_generate")
        # Single statement: one database snapshot, aggregate-only report permission.
        target = db.execute(text("""
            INSERT INTO noctyrax.soc_reports(tenant_id,created_by,counts)
            SELECT :tenant,:member,jsonb_build_object(
                'alerts_total',(SELECT count(*) FROM noctyrax.alerts WHERE tenant_id=:tenant),
                'alerts_open',(SELECT count(*) FROM noctyrax.alerts
                    WHERE tenant_id=:tenant AND state IN ('open','in_review')),
                'incidents_total',(SELECT count(*) FROM noctyrax.incidents WHERE tenant_id=:tenant),
                'incidents_open',(SELECT count(*) FROM noctyrax.incidents
                    WHERE tenant_id=:tenant AND state='open'),
                'evidence_snapshots',(SELECT count(*) FROM noctyrax.evidence_snapshots
                    WHERE tenant_id=:tenant),
                'responses_pending',(SELECT count(*) FROM noctyrax.response_requests
                    WHERE tenant_id=:tenant AND state='pending')
            ) RETURNING id
        """), {"tenant": tenant_id, "member": ctx.membership_id}).scalar_one()
        audit(db, ctx, request, "report.generated")
        return {"id": target}

    @router.get("/soc/{tenant_id}/audit")
    def audit_log(tenant_id: UUID, request: Request, db: TransactionSession,
                  limit: int = Query(50, ge=1, le=100), offset: int = Query(0, ge=0, le=10000)):
        context(db, request, tenant_id, ("audit.read",))
        return page(db, tenant_id, "audit", limit, offset)
