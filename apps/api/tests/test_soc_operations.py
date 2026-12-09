"""Real disposable-stack acceptance: ingest -> alert -> case -> evidence -> approval."""
import base64
import hashlib
import time
from contextlib import ExitStack
from datetime import UTC, datetime
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.exc import DBAPIError
from test_auth import PASSWORD, account, latest_token, post
from test_auth import auth_stack as auth_stack  # noqa: PLC0414

from noctyrax import mfa
from noctyrax.main import create_app


def success(response, status=200):
    assert response.status_code == status, response.text
    return response.json()


def register_mfa(client, owner, config, clock):
    email = account(client)
    credentials = {"email": email, "password": PASSWORD}
    success(post(client, "verify-email", {
        "token": latest_token(owner, config, email, "verify"), "password": PASSWORD,
    }))
    csrf = success(post(client, "login", credentials))["csrf_token"]
    seed = base64.b32decode(success(post(client, "mfa-start", {"password": PASSWORD}, csrf))["secret"])
    success(post(client, "mfa-confirm", {
        "password": PASSWORD, "code": mfa.hotp(seed, clock[0] // 30),
    }, csrf))
    clock[0] += 30
    csrf = success(post(client, "login", {
        **credentials, "second_factor": mfa.hotp(seed, clock[0] // 30),
    }))["csrf_token"]
    return email, csrf


@pytest.mark.integration
def test_full_soc_workflow_and_isolation(auth_stack, monkeypatch):
    admin, owner, config = auth_stack
    clock = [int(time.time() // 30) * 30]
    monkeypatch.setattr(mfa, "time", SimpleNamespace(time=lambda: clock[0]))
    _, admin_csrf = register_mfa(admin, owner, config, clock)
    tenant = success(post(admin, "organizations", {"slug": f"soc-{uuid4().hex}"}, admin_csrf), 201)["id"]
    other = success(post(admin, "organizations", {"slug": f"soc-{uuid4().hex}"}, admin_csrf), 201)["id"]

    def route(action, scope=tenant):
        return f"soc/{scope}/{action}"

    def get(client, action, scope=tenant, query=""):
        return client.get(f"/api/v1/auth/{route(action, scope)}{query}")

    def mutate(client, csrf, action, payload=None, scope=tenant):
        return post(client, route(action, scope), payload, csrf)

    def event(severity):
        return {
            "event_key": str(uuid4()), "source": "lab.sensor", "category": "network",
            "severity": severity, "occurred_at": datetime.now(UTC).isoformat(),
        }

    # Intake and detection are atomic. Admin does not receive operational read grants.
    low = success(mutate(admin, admin_csrf, "events", event("low")), 201)
    assert low["accepted"]
    payload = event("critical")
    accepted = success(mutate(admin, admin_csrf, "events", payload), 201)
    assert success(mutate(admin, admin_csrf, "events", payload))["duplicate"]
    assert get(admin, "alerts").status_code == 403
    assert get(admin, "operations-summary").status_code == 403
    assert get(admin, "audit").status_code == 403
    assert len(success(get(admin, "detection"))["rules"]) == 2

    # Insert one historical event through the disposable owner, simulating pre-0027 data.
    with owner.begin() as db:
        db.execute(text("SELECT set_config('noctyrax.tenant_id',:tenant,true)"), {"tenant": tenant})
        db.execute(text("""
            INSERT INTO noctyrax.telemetry_events
                (tenant_id,actor_id,event_key,source,category,severity,occurred_at)
            SELECT tenant_id,actor_id,:key,'lab.history','system','high',now()
            FROM noctyrax.telemetry_events WHERE tenant_id=:tenant AND id=:event
        """), {"tenant": tenant, "event": accepted["id"], "key": uuid4()})
    assert mutate(admin, admin_csrf, "backfill").status_code == 403

    with ExitStack() as stack:
        def member(role):
            client = stack.enter_context(TestClient(
                create_app(config, test_diagnostics=True), base_url="http://localhost",
                client=(str(uuid4()), 50000),
            ))
            email, csrf = register_mfa(client, owner, config, clock)
            success(post(admin, f"organizations/{tenant}/invitations", {
                "email": email, "role_name": role,
            }, admin_csrf), 201)
            success(post(client, "organizations/invitations/accept", {
                "token": latest_token(owner, config, email, "organization_invite"),
            }, csrf))
            return client, csrf

        analyst, analyst_csrf = member("SOC L2 Analyst")
        responder, responder_csrf = member("SOC L3 Analyst")
        commander, commander_csrf = member("Incident Commander")
        auditor, _ = member("Security Auditor")
        assert success(mutate(responder, responder_csrf, "backfill"))["generated"] == 1
        assert success(mutate(responder, responder_csrf, "backfill"))["generated"] == 0
        rows = success(get(analyst, "alerts"))["items"]
        assert len(rows) == 2
        assert success(get(analyst, "operations-summary")) == {"alerts":{"total":2,"open":2},"incidents":{"total":0,"open":0}}
        for action in ("alerts", "incidents", "evidence", "responses", "reports", "audit",
                       "events", "summary", "operations-summary", "detection"):
            assert get(analyst, action, other).status_code == 403
        assert get(analyst, "alerts", query="?limit=101").status_code == 422
        assert get(analyst, "alerts", query="?offset=-1").status_code == 422
        alert = next(row for row in rows if row["severity"] == "critical")
        assert alert["risk_score"] == 90 and alert["source"] == "lab.sensor"
        assert "source" not in success(get(commander, "alerts"))["items"][0]
        assert post(analyst, route("triage"), {"id": alert["id"], "state": "in_review"}).status_code == 403
        assert mutate(analyst, analyst_csrf, "triage", {
            "id": alert["id"], "state": "in_review", "tenant_id": other,
        }).status_code == 422
        assert mutate(analyst, analyst_csrf, "triage", {
            "id": alert["id"], "state": "in_review",
        }, other).status_code == 403
        assert mutate(analyst, analyst_csrf, "incident-create", {"id": alert["id"]}).status_code == 409
        assert mutate(analyst, analyst_csrf, "assign", {"id": alert["id"]}).status_code == 403
        success(mutate(responder, responder_csrf, "assign", {"id": alert["id"]}))
        success(mutate(analyst, analyst_csrf, "triage", {"id": alert["id"], "state": "in_review"}))
        success(mutate(analyst, analyst_csrf, "triage", {"id": alert["id"], "state": "escalated"}))
        assert mutate(analyst, analyst_csrf, "triage", {"id": alert["id"], "state": "false_positive"}).status_code == 409
        case = success(mutate(analyst, analyst_csrf, "incident-create", {"id": alert["id"]}), 201)["id"]
        assert mutate(analyst, analyst_csrf, "incident-create", {"id": alert["id"]}).status_code == 409
        graph = success(get(analyst, "graph", query=f"?id={case}"))
        assert graph["alert_id"] == alert["id"] and graph["event_id"] == accepted["id"]
        assert graph["source"] == "lab.sensor"
        assert get(analyst, "graph", other, query=f"?id={case}").status_code == 403
        assert get(analyst, "graph", query=f"?id={uuid4()}").status_code == 404
        assert get(commander, "graph", query=f"?id={case}").status_code == 403
        evidence = success(mutate(analyst, analyst_csrf, "evidence-capture", {"id": case}), 201)
        assert mutate(analyst, analyst_csrf, "evidence-capture", {"id": case}).status_code == 409
        snapshot = success(get(analyst, "evidence"))["items"][0]
        assert snapshot["id"] == evidence["id"] and snapshot["integrity_valid"]
        assert hashlib.sha256(snapshot["snapshot"].encode()).hexdigest() == evidence["sha256"]
        assert get(admin, "evidence").status_code == 403
        assert get(auditor, "evidence").status_code == 403

        request = success(mutate(responder, responder_csrf, "response-request", {
            "id": case, "kind": "review_network",
        }), 201)["id"]
        assert mutate(responder, responder_csrf, "response-decide", {
            "id": request, "decision": "approved",
        }).status_code == 403
        assert mutate(commander, commander_csrf, "incident-close", {"id": case}).status_code == 409
        decision = success(mutate(commander, commander_csrf, "response-decide", {
            "id": request, "decision": "approved",
        }))
        assert decision["executed"] is False
        assert mutate(commander, commander_csrf, "response-decide", {
            "id": request, "decision": "rejected",
        }).status_code == 409
        success(mutate(commander, commander_csrf, "incident-close", {"id": case}))
        assert mutate(responder, responder_csrf, "response-request", {
            "id": case, "kind": "review_endpoint",
        }).status_code == 409
        report = success(mutate(commander, commander_csrf, "report-generate"), 201)["id"]
        counts = success(get(auditor, "reports"))["items"][0]
        assert counts["id"] == report
        assert counts["counts"] == {
            "alerts_total": 2, "alerts_open": 1, "incidents_total": 1,
            "incidents_open": 0, "evidence_snapshots": 1, "responses_pending": 0,
        }
        assert get(analyst, "reports").status_code == 403
        audit = success(get(auditor, "audit"))["items"]
        assert {"alert.generated", "detection.backfill", "incident.created",
                "evidence.snapshot_captured", "response.approved", "incident.closed",
                "report.generated"} <= {row["action"] for row in audit}

    runtime = create_engine(config.database_url.get_secret_value(), hide_parameters=True)
    try:
        # No tenant scope and unrelated scope both hide existing operational rows.
        with runtime.begin() as db:
            for table in ("telemetry_events", "alerts", "incidents", "evidence_snapshots",
                          "response_requests", "soc_reports"):
                assert db.scalar(text(f"SELECT count(*) FROM noctyrax.{table}")) == 0
            db.execute(text("SELECT set_config('noctyrax.tenant_id',:tenant,true)"), {"tenant": other})
            for table in ("telemetry_events", "alerts", "incidents", "evidence_snapshots",
                          "response_requests", "soc_reports"):
                assert db.scalar(text(f"SELECT count(*) FROM noctyrax.{table}")) == 0
        with pytest.raises(DBAPIError) as denied, runtime.begin() as db:
            db.execute(text("SELECT set_config('noctyrax.tenant_id',:tenant,true)"), {"tenant": tenant})
            db.execute(text("UPDATE noctyrax.evidence_snapshots SET snapshot='changed'"))
        assert denied.value.orig.sqlstate == "42501"
        with pytest.raises(DBAPIError) as denied, runtime.begin() as db:
            db.execute(text("SELECT set_config('noctyrax.tenant_id',:tenant,true)"), {"tenant": other})
            db.execute(text("""
                INSERT INTO noctyrax.alerts(tenant_id,event_id,rule_code,severity,risk_score)
                VALUES (:tenant,:event,'reported-critical-v1','critical',90)
            """), {"tenant": other, "event": accepted["id"]})
        assert denied.value.orig.sqlstate == "23503"
        # Even a direct runtime write cannot record self-approval.
        with pytest.raises(DBAPIError) as denied, runtime.begin() as db:
            db.execute(text("SELECT set_config('noctyrax.tenant_id',:tenant,true)"), {"tenant": tenant})
            db.execute(text("""
                UPDATE noctyrax.response_requests SET decided_by=requested_by
                WHERE tenant_id=:tenant AND id=:id
            """), {"tenant": tenant, "id": request})
        assert denied.value.orig.sqlstate == "23514"
    finally:
        runtime.dispose()
