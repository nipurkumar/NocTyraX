"""Owner-side acceptance: real disposable PostgreSQL/Redis, roles and custody."""

import base64
import time
from contextlib import ExitStack
from datetime import UTC, datetime
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.exc import DBAPIError
from test_auth import auth_stack as auth_stack  # noqa: PLC0414
from test_auth import latest_token, post
from test_soc_operations import register_mfa, success

from noctyrax import mfa
from noctyrax.main import create_app
from noctyrax.studio_domain import canonical, digest


@pytest.mark.integration
def test_studio_lifecycle(auth_stack, monkeypatch):
    admin, owner, config = auth_stack
    clock = [int(time.time() // 30) * 30]
    monkeypatch.setattr(mfa, "time", SimpleNamespace(time=lambda: clock[0]))
    _, admin_csrf = register_mfa(admin, owner, config, clock)
    tenant = success(post(admin, "organizations", {"slug": f"studio-{uuid4().hex}"}, admin_csrf), 201)["id"]
    other = success(post(admin, "organizations", {"slug": f"studio-{uuid4().hex}"}, admin_csrf), 201)["id"]

    def get(client, action, scope=tenant, query=""):
        return client.get(f"/api/v1/auth/soc/{scope}/{action}{query}")

    def mutate(client, csrf, action, payload, scope=tenant):
        return post(client, f"soc/{scope}/{action}", payload, csrf)

    assert success(get(admin, "studio-admin"))["database_runtime_check"] == "passed"
    assert get(admin, "studio-reports").status_code == 403
    assert get(admin, "evidence-files", query=f"?id={uuid4()}").status_code == 403
    success(mutate(admin, admin_csrf, "events", {
        "event_key": str(uuid4()), "source": "synthetic.studio", "category": "network",
        "severity": "critical", "occurred_at": datetime.now(UTC).isoformat(),
    }), 201)

    with ExitStack() as stack:
        def member(role):
            client = stack.enter_context(TestClient(create_app(config, test_diagnostics=True),
                base_url="http://localhost", client=(str(uuid4()), 50000)))
            email, csrf = register_mfa(client, owner, config, clock)
            success(post(admin, f"organizations/{tenant}/invitations", {
                "email": email, "role_name": role,
            }, admin_csrf), 201)
            success(post(client, "organizations/invitations/accept", {
                "token": latest_token(owner, config, email, "organization_invite"),
            }, csrf))
            return client, csrf

        analyst, a_csrf = member("SOC L2 Analyst")
        commander, c_csrf = member("Incident Commander")
        auditor, u_csrf = member("Security Auditor")
        alert = success(get(analyst, "alerts"))["items"][0]["id"]
        success(mutate(analyst, a_csrf, "triage", {"id": alert, "state": "escalated"}))
        case = success(mutate(analyst, a_csrf, "incident-create", {"id": alert}), 201)["id"]
        query = f"?id={case}"
        note = {"incident_id": case, "kind": "handover", "body": "Synthetic shift handover"}
        assert mutate(analyst, None, "case-note-add", note).status_code == 403
        assert mutate(analyst, a_csrf, "case-note-add", note, other).status_code == 403
        success(mutate(analyst, a_csrf, "case-note-add", note), 201)
        assert success(get(commander, "case-notes", query=query))["items"][0]["body"] == note["body"]
        assert get(auditor, "case-notes", query=query).status_code == 403
        task = success(mutate(analyst, a_csrf, "case-task-add", {
            "incident_id": case, "title": "Review synthetic logs", "due_hours": 2,
        }), 201)["id"]
        assert success(get(analyst, "case-inbox"))["items"][0]["id"] == task
        assert mutate(commander, c_csrf, "incident-close", {"id": case}).status_code == 409
        success(mutate(analyst, a_csrf, "case-task-change", {"id": task, "action": "claim"}))
        assert mutate(commander, c_csrf, "case-task-change", {"id": task, "action": "complete"}).status_code == 409
        success(mutate(analyst, a_csrf, "case-task-change", {"id": task, "action": "complete"}))
        assert success(get(analyst, "case-inbox"))["items"] == []
        second = success(mutate(analyst, a_csrf, "case-task-add", {
            "incident_id": case, "title": "Duplicate review", "due_hours": 1,
        }), 201)["id"]
        assert mutate(analyst, a_csrf, "case-task-change", {"id": second, "action": "cancel", "reason": "duplicate"}).status_code == 403
        success(mutate(commander, c_csrf, "case-task-change", {"id": second, "action": "cancel", "reason": "duplicate"}))
        assert any("cancelled" in row["body"] for row in success(get(analyst, "case-notes", query=query))["items"])

        raw = b"synthetic evidence\x00\xff"
        payload = {"incident_id": case, "filename": "synthetic.log", "provenance": "Disposable test fixture",
                   "content": base64.b64encode(raw).decode()}
        captured = success(mutate(analyst, a_csrf, "evidence-file-add", payload), 201)
        assert captured["sha256"] == digest(raw)
        assert mutate(analyst, a_csrf, "evidence-file-add", payload).status_code == 409
        assert mutate(analyst, a_csrf, "evidence-file-add", {**payload, "filename": "../secret"}).status_code == 422
        listed = success(get(analyst, "evidence-files", query=query))["items"][0]
        assert "content" not in listed and listed["size"] == len(raw)
        assert mutate(analyst, a_csrf, "evidence-file-export", {"id": captured["id"]}).status_code == 403
        manifest = success(mutate(commander, c_csrf, "evidence-file-export", {"id": captured["id"]}))
        assert manifest["content"] is None and manifest["manifest"]["sha256"] == digest(raw)
        exported = success(mutate(commander, c_csrf, "evidence-file-export", {"id": captured["id"], "include_content": True}))
        assert base64.b64decode(exported["content"]) == raw
        assert mutate(commander, c_csrf, "evidence-file-export", {"id": captured["id"]}, other).status_code == 403
        success(mutate(commander, c_csrf, "incident-close", {"id": case}))
        assert mutate(analyst, a_csrf, "case-note-add", note).status_code == 409

        assert "audit" not in success(get(commander, "studio-report-kinds"))["kinds"]
        assert "audit" in success(get(auditor, "studio-report-kinds"))["kinds"]
        assert mutate(auditor, u_csrf, "studio-report-generate", {"kind": "operations", "days": 7}).status_code == 403
        assert mutate(commander, c_csrf, "studio-report-generate", {"kind": "audit", "days": 7}).status_code == 403
        report = success(mutate(commander, c_csrf, "studio-report-generate", {"kind": "operations", "days": 7}), 201)
        assert report["snapshot"]["totals"]["alerts_created"] == 1
        assert report["snapshot"]["totals"]["incidents_closed"] == 1
        assert len(report["snapshot"]["series"]) == 7
        assert digest(canonical(report["snapshot"])) == report["sha256"]
        opened = success(mutate(auditor, u_csrf, "studio-report-open", {"id": report["id"]}))
        assert opened == report
        assert mutate(auditor, u_csrf, "studio-report-open", {"id": report["id"]}, other).status_code == 403
        assert get(analyst, "studio-reports").status_code == 403

    runtime = create_engine(config.database_url.get_secret_value(), hide_parameters=True)
    try:
        for scope in (None, other):
            with runtime.begin() as db:
                if scope:
                    db.execute(text("SELECT set_config('noctyrax.tenant_id',:tenant,true)"), {"tenant": scope})
                for table in ("report_snapshots", "case_notes", "case_tasks", "evidence_files"):
                    assert db.scalar(text(f"SELECT count(*) FROM noctyrax.{table}")) == 0
        with pytest.raises(DBAPIError), runtime.begin() as db:
            db.execute(text("SELECT set_config('noctyrax.tenant_id',:tenant,true)"), {"tenant": tenant})
            db.execute(text("UPDATE noctyrax.evidence_files SET content=decode('00','hex') WHERE id=:id"), {"id": captured["id"]})
    finally:
        runtime.dispose()
