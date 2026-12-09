"""Operations studio: real reports, handovers, tasks, and small evidence files."""

import base64
from datetime import UTC, timedelta
from uuid import UUID

from fastapi import Query, Request
from sqlalchemy import text

from noctyrax.access import organization_context
from noctyrax.audit import record_audit
from noctyrax.auth import AuthError
from noctyrax.policy import authorize
from noctyrax.roles import PRIVILEGED_PERMISSIONS
from noctyrax.studio_domain import (
    REPORT_GRANTS,
    FileExport,
    FileInput,
    NoteInput,
    ReportInput,
    Target,
    TaskChange,
    TaskInput,
    canonical,
    decode_file,
    digest,
    report_series,
)

# Each entry is a fixed, reviewed aggregate; no request-provided SQL fragments.
METRICS = {
    "alerts_created": ("alerts", "created_at", "TRUE"),
    "critical_alerts": ("alerts", "created_at", "severity='critical'"),
    "incidents_created": ("incidents", "created_at", "TRUE"),
    "incidents_closed": ("incidents", "closed_at", "state='closed'"),
    "evidence_captures": ("evidence_snapshots", "created_at", "TRUE"),
    "evidence_files": ("evidence_files", "created_at", "TRUE"),
    "indicators_added": ("indicators", "created_at", "TRUE"),
    "indicator_matches": ("indicator_observations", "created_at", "TRUE"),
    "technique_assessments": ("technique_assessments", "created_at", "TRUE"),
    "sigma_rules_created": ("advanced_definitions", "created_at", "kind='sigma'"),
    "assets_registered": ("advanced_definitions", "created_at", "kind='asset'"),
    "case_notes_added": ("case_notes", "created_at", "TRUE"),
    "tasks_completed": ("case_tasks", "completed_at", "state='done'"),
    "audit_events": ("audit_events", "created_at", "TRUE"),
}
REPORT_METRICS = {
    "operations": ("alerts_created", "critical_alerts", "incidents_created", "incidents_closed"),
    "executive": ("alerts_created", "critical_alerts", "incidents_created", "incidents_closed"),
    "incident": ("incidents_created", "incidents_closed", "evidence_captures", "evidence_files"),
    "intelligence": ("indicators_added", "indicator_matches", "technique_assessments"),
    "detection": ("alerts_created", "critical_alerts", "sigma_rules_created"),
    "analyst": ("case_notes_added", "tasks_completed", "incidents_closed"),
    "assets": ("assets_registered",),
    "audit": ("audit_events",),
}


def attach_studio(router, TransactionSession, principal, guard):
    def permitted(ctx, *permissions):
        return all(authorize(ctx, p, resource_tenant_id=ctx.tenant_id,
                             resource_allowed=True).allowed for p in permissions)

    def access(db, request, tenant, *permissions, action=None):
        user = principal(request, db, csrf=action is not None)
        if action:
            guard(request, action, user.email)
        ctx = organization_context(db, user_id=user.id, tenant_id=tenant,
                                   factor_level=user.factor_level)
        if (ctx.grants & PRIVILEGED_PERMISSIONS and
                (not ctx.mfa_enrolled or ctx.factor_level != "mfa")):
            raise AuthError(403, "mfa_required", "MFA required")
        if not permitted(ctx, *permissions):
            raise AuthError(403, "studio_access_denied", "Operations studio access denied")
        return ctx

    def audit(db, ctx, request, action):
        record_audit(db, tenant_id=ctx.tenant_id, actor_id=ctx.membership_id,
                     action=action, outcome="allowed", request_id=request.state.request_id)

    def missing():
        return AuthError(404, "resource_not_found", "Resource not found")

    def conflict():
        return AuthError(409, "studio_conflict", "Operation conflicts with current state or quota")

    def page(db, sql, params, limit, offset):
        rows = db.execute(text(sql + " ORDER BY created_at DESC,id DESC LIMIT :limit OFFSET :offset"),
                          {**params, "limit": limit + 1, "offset": offset}).mappings().all()
        return {"items": [dict(row) for row in rows[:limit]], "has_more": len(rows) > limit}

    def incident(db, tenant, target, *, lock=False):
        state = db.scalar(text("SELECT state FROM noctyrax.incidents WHERE tenant_id=:tenant AND id=:id"
                               + (" FOR UPDATE" if lock else "")), {"tenant": tenant, "id": target})
        if state is None:
            raise missing()
        if lock and state != "open":
            raise conflict()

    def report_kinds(ctx):
        return [kind for kind, grants in REPORT_GRANTS.items() if permitted(ctx, *grants)]

    def build_report(db, tenant, body):
        now = db.scalar(text("SELECT now()")).astimezone(UTC)
        start = (now - timedelta(days=body.days - 1)).replace(hour=0, minute=0, second=0, microsecond=0)
        metrics = REPORT_METRICS[body.kind]
        parts = []
        for metric in metrics:
            table, stamp, predicate = METRICS[metric]
            parts.append(f"""SELECT CAST({stamp} AT TIME ZONE 'UTC' AS date) AS day,
                '{metric}' AS metric,count(*) AS count FROM noctyrax.{table}
                WHERE tenant_id=:tenant AND {stamp}>=:start AND {stamp}<=:end AND {predicate}
                GROUP BY 1""")
        rows = db.execute(text(" UNION ALL ".join(parts)),
                          {"tenant": tenant, "start": start, "end": now}).mappings().all()
        days = [(start + timedelta(days=i)).date().isoformat() for i in range(body.days)]
        series = report_series(rows, days)
        series = [{"day": row["day"], **{m: row.get(m, 0) for m in metrics}} for row in series]
        return {"schema": "noctyrax.report.v1", "kind": body.kind,
                "start": start.isoformat(), "end": now.isoformat(), "days": body.days,
                "metrics": list(metrics), "series": series,
                "totals": {m: sum(row[m] for row in series) for m in metrics},
                "methodology": "UTC calendar days including the partial current day. Counts use stored creation or completion timestamps. No inferred attack or analyst productivity scores."}

    @router.get("/soc/{tenant_id}/studio-report-kinds")
    def kinds(tenant_id: UUID, request: Request, db: TransactionSession):
        ctx = access(db, request, tenant_id, "reports.read")
        return {"kinds": report_kinds(ctx)}

    @router.get("/soc/{tenant_id}/studio-reports")
    def reports(tenant_id: UUID, request: Request, db: TransactionSession,
                limit: int = Query(50, ge=1, le=100), offset: int = Query(0, ge=0, le=10000)):
        ctx = access(db, request, tenant_id, "reports.read")
        return page(db, """SELECT id,kind,sha256,created_at FROM noctyrax.report_snapshots
                    WHERE tenant_id=:tenant AND kind=ANY(CAST(:kinds AS text[]))""",
                    {"tenant": tenant_id, "kinds": report_kinds(ctx)}, limit, offset)

    @router.post("/soc/{tenant_id}/studio-report-generate", status_code=201)
    def generate(tenant_id: UUID, body: ReportInput, request: Request, db: TransactionSession):
        ctx = access(db, request, tenant_id, "reports.read", "reports.generate",
                     *REPORT_GRANTS[body.kind], action="studio_report_generate")
        snapshot = build_report(db, tenant_id, body)
        raw = canonical(snapshot)
        target = db.scalar(text("""INSERT INTO noctyrax.report_snapshots
            (tenant_id,created_by,kind,snapshot,sha256)
            VALUES (:tenant,:member,:kind,CAST(:snapshot AS jsonb),:sha) RETURNING id"""),
            {"tenant": tenant_id, "member": ctx.membership_id, "kind": body.kind,
             "snapshot": raw.decode(), "sha": digest(raw)})
        audit(db, ctx, request, "studio.report_generated")
        return {"id": target, "snapshot": snapshot, "sha256": digest(raw)}

    @router.post("/soc/{tenant_id}/studio-report-open")
    def report_open(tenant_id: UUID, body: Target, request: Request, db: TransactionSession):
        ctx = access(db, request, tenant_id, "reports.read", action="studio_report_open")
        row = db.execute(text("""SELECT id,kind,snapshot,sha256 FROM noctyrax.report_snapshots
            WHERE tenant_id=:tenant AND id=:id AND kind=ANY(CAST(:kinds AS text[]))"""),
            {"tenant": tenant_id, "id": body.id, "kinds": report_kinds(ctx)}).mappings().one_or_none()
        if row is None:
            raise missing()
        if digest(canonical(row["snapshot"])) != row["sha256"]:
            raise conflict()
        audit(db, ctx, request, "studio.report_opened")
        return {"id": row["id"], "snapshot": row["snapshot"], "sha256": row["sha256"]}

    @router.get("/soc/{tenant_id}/case-notes")
    def notes(tenant_id: UUID, request: Request, db: TransactionSession, id: UUID,
              limit: int = Query(50, ge=1, le=100), offset: int = Query(0, ge=0, le=10000)):
        access(db, request, tenant_id, "incidents.read", "incidents.investigate")
        incident(db, tenant_id, id)
        return page(db, """SELECT id,incident_id,created_by,kind,body,created_at FROM noctyrax.case_notes
                    WHERE tenant_id=:tenant AND incident_id=:incident""",
                    {"tenant": tenant_id, "incident": id}, limit, offset)

    @router.post("/soc/{tenant_id}/case-note-add", status_code=201)
    def note_add(tenant_id: UUID, body: NoteInput, request: Request, db: TransactionSession):
        ctx = access(db, request, tenant_id, "incidents.read", "incidents.investigate", action="case_note_add")
        incident(db, tenant_id, body.incident_id, lock=True)
        target = db.scalar(text("""INSERT INTO noctyrax.case_notes
            (tenant_id,incident_id,created_by,kind,body) VALUES (:tenant,:incident,:member,:kind,:body)
            RETURNING id"""), {"tenant": tenant_id, "incident": body.incident_id,
            "member": ctx.membership_id, "kind": body.kind, "body": body.body})
        audit(db, ctx, request, "case.note_added")
        return {"id": target}

    @router.get("/soc/{tenant_id}/case-tasks")
    def tasks(tenant_id: UUID, request: Request, db: TransactionSession, id: UUID,
              limit: int = Query(50, ge=1, le=100), offset: int = Query(0, ge=0, le=10000)):
        access(db, request, tenant_id, "incidents.read", "incidents.investigate")
        incident(db, tenant_id, id)
        return page(db, """SELECT id,incident_id,created_by,title,due_at,state,claimed_by,completed_at,
                    created_at,(state IN ('open','claimed') AND due_at<now()) AS overdue FROM noctyrax.case_tasks
                    WHERE tenant_id=:tenant AND incident_id=:incident""",
                    {"tenant": tenant_id, "incident": id}, limit, offset)

    @router.post("/soc/{tenant_id}/case-task-add", status_code=201)
    def task_add(tenant_id: UUID, body: TaskInput, request: Request, db: TransactionSession):
        ctx = access(db, request, tenant_id, "incidents.read", "incidents.investigate", action="case_task_add")
        incident(db, tenant_id, body.incident_id, lock=True)
        target = db.scalar(text("""INSERT INTO noctyrax.case_tasks
            (tenant_id,incident_id,created_by,title,due_at)
            VALUES (:tenant,:incident,:member,:title,now()+make_interval(hours=>:hours)) RETURNING id"""),
            {"tenant": tenant_id, "incident": body.incident_id, "member": ctx.membership_id,
             "title": body.title, "hours": body.due_hours})
        audit(db, ctx, request, "case.task_created")
        return {"id": target}

    @router.post("/soc/{tenant_id}/case-task-change")
    def task_change(tenant_id: UUID, body: TaskChange, request: Request, db: TransactionSession):
        ctx = access(db, request, tenant_id, "incidents.read", "incidents.investigate", action="case_task_change")
        params = {"tenant": tenant_id, "id": body.id, "member": ctx.membership_id}
        case_id = db.scalar(text("SELECT incident_id FROM noctyrax.case_tasks WHERE tenant_id=:tenant AND id=:id"), params)
        if case_id is None:
            raise missing()
        incident(db, tenant_id, case_id, lock=True)
        if body.action == "claim":
            sql = "UPDATE noctyrax.case_tasks SET state='claimed',claimed_by=:member WHERE tenant_id=:tenant AND id=:id AND state='open' RETURNING id"
        elif body.action == "complete":
            sql = "UPDATE noctyrax.case_tasks SET state='done',completed_at=now() WHERE tenant_id=:tenant AND id=:id AND state='claimed' AND claimed_by=:member RETURNING id"
        elif body.action == "release":
            sql = "UPDATE noctyrax.case_tasks SET state='open',claimed_by=NULL WHERE tenant_id=:tenant AND id=:id AND state='claimed' AND claimed_by=:member RETURNING id"
        else:
            if not permitted(ctx, "incidents.close"):
                raise AuthError(403, "studio_access_denied", "Cancellation requires incident closure permission")
            sql = "UPDATE noctyrax.case_tasks SET state='cancelled',completed_at=now() WHERE tenant_id=:tenant AND id=:id AND state IN ('open','claimed') RETURNING id"
        if db.scalar(text(sql), params) is None:
            raise conflict()
        if body.action == "cancel":
            db.execute(text("""INSERT INTO noctyrax.case_notes(tenant_id,incident_id,created_by,kind,body)
                VALUES (:tenant,:incident,:member,'decision',:body)"""),
                {**params, "incident": case_id, "body": f"Task {body.id} cancelled: {body.reason}"})
        audit(db, ctx, request, f"case.task_{body.action}")
        return {"id": body.id, "state": {"claim": "claimed", "complete": "done", "release": "open", "cancel": "cancelled"}[body.action]}

    @router.get("/soc/{tenant_id}/case-inbox")
    def inbox(tenant_id: UUID, request: Request, db: TransactionSession,
              limit: int = Query(50, ge=1, le=100), offset: int = Query(0, ge=0, le=10000)):
        ctx = access(db, request, tenant_id, "incidents.read", "incidents.investigate")
        return page(db, """SELECT t.id,t.incident_id,t.title,t.state,t.due_at,t.created_at,
                    (t.due_at<now()) AS overdue FROM noctyrax.case_tasks t
                    JOIN noctyrax.incidents i ON i.tenant_id=t.tenant_id AND i.id=t.incident_id
                    WHERE t.tenant_id=:tenant AND i.state='open' AND
                    (t.state='open' OR (t.state='claimed' AND t.claimed_by=:member))""",
                    {"tenant": tenant_id, "member": ctx.membership_id}, limit, offset)

    @router.get("/soc/{tenant_id}/evidence-files")
    def files(tenant_id: UUID, request: Request, db: TransactionSession, id: UUID,
              limit: int = Query(50, ge=1, le=100), offset: int = Query(0, ge=0, le=10000)):
        access(db, request, tenant_id, "evidence.read", "incidents.read")
        incident(db, tenant_id, id)
        return page(db, """SELECT id,incident_id,filename,provenance,sha256,created_by,created_at,
                    octet_length(content) AS size FROM noctyrax.evidence_files
                    WHERE tenant_id=:tenant AND incident_id=:incident""",
                    {"tenant": tenant_id, "incident": id}, limit, offset)

    @router.post("/soc/{tenant_id}/evidence-file-add", status_code=201)
    def file_add(tenant_id: UUID, body: FileInput, request: Request, db: TransactionSession):
        ctx = access(db, request, tenant_id, "evidence.upload", "evidence.read", "incidents.read",
                     action="evidence_file_add")
        raw = decode_file(body.content)
        # Serialize quota checks per tenant, then lock the incident against closure.
        db.execute(text("SELECT pg_advisory_xact_lock(hashtextextended(CAST(:tenant AS text),3030))"),
                   {"tenant": tenant_id})
        incident(db, tenant_id, body.incident_id, lock=True)
        counts = db.execute(text("""SELECT count(*) AS total,count(*) FILTER (WHERE incident_id=:incident) AS local
            FROM noctyrax.evidence_files WHERE tenant_id=:tenant"""),
            {"tenant": tenant_id, "incident": body.incident_id}).one()
        if counts.total >= 512 or counts.local >= 32:
            raise conflict()
        sha = digest(raw)
        target = db.scalar(text("""INSERT INTO noctyrax.evidence_files
            (tenant_id,incident_id,created_by,filename,provenance,content,sha256)
            VALUES (:tenant,:incident,:member,:filename,:provenance,:content,:sha)
            ON CONFLICT (tenant_id,incident_id,sha256) DO NOTHING RETURNING id"""),
            {"tenant": tenant_id, "incident": body.incident_id, "member": ctx.membership_id,
             "filename": body.filename, "provenance": body.provenance, "content": raw, "sha": sha})
        if target is None:
            raise conflict()
        audit(db, ctx, request, "evidence.file_captured")
        return {"id": target, "sha256": sha, "size": len(raw)}

    @router.post("/soc/{tenant_id}/evidence-file-export")
    def file_export(tenant_id: UUID, body: FileExport, request: Request, db: TransactionSession):
        ctx = access(db, request, tenant_id, "evidence.read", "evidence.export", "incidents.read",
                     action="evidence_file_export")
        row = db.execute(text("""SELECT id,incident_id,filename,provenance,sha256,created_at,content
            FROM noctyrax.evidence_files WHERE tenant_id=:tenant AND id=:id"""),
            {"tenant": tenant_id, "id": body.id}).mappings().one_or_none()
        if row is None:
            raise missing()
        raw = bytes(row["content"])
        if digest(raw) != row["sha256"]:
            raise conflict()
        audit(db, ctx, request, "evidence.file_exported")
        return {"manifest": {"schema": "noctyrax.evidence.v1", "tenant_id": tenant_id,
                **{k: v for k, v in row.items() if k != "content"}, "size": len(raw)},
                "content": base64.b64encode(raw).decode("ascii") if body.include_content else None}

    @router.get("/soc/{tenant_id}/studio-admin")
    def admin(tenant_id: UUID, request: Request, db: TransactionSession):
        access(db, request, tenant_id, "organization.manage")
        # The access context already validated runtime isolation and current membership.
        return {"schema": "0030_operations_studio", "database_runtime_check": "passed",
                "tenant_boundary": "forced_rls", "external_ai": "not_configured",
                "evinexus": "manual_manifest_export_only", "retention": "manual_owner_policy",
                "evidence_max_bytes": 262144, "evidence_tenant_file_limit": 512,
                "response_execution": "internal_recommendation_only"}
