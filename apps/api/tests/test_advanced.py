"""Disposable integration acceptance for the Phase 18–24 operational baseline."""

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


@pytest.mark.integration
def test_advanced_lifecycle(auth_stack, monkeypatch):
    admin, owner, config = auth_stack
    clock = [int(time.time() // 30) * 30]
    monkeypatch.setattr(mfa, "time", SimpleNamespace(time=lambda: clock[0]))
    _, admin_csrf = register_mfa(admin, owner, config, clock)
    tenant = success(post(admin, "organizations", {"slug": f"adv-{uuid4().hex}"}, admin_csrf), 201)["id"]
    other = success(post(admin, "organizations", {"slug": f"adv-{uuid4().hex}"}, admin_csrf), 201)["id"]

    def get(client, action, scope=tenant):
        return client.get(f"/api/v1/auth/soc/{scope}/{action}")

    def mutate(client, csrf, action, payload, scope=tenant):
        return post(client, f"soc/{scope}/{action}", payload, csrf)

    now = datetime.now(UTC)
    now = now.replace(minute=now.minute // 15 * 15, second=0, microsecond=0)
    for severity in ("low", "critical"):
        success(mutate(admin, admin_csrf, "events", {
            "event_key": str(uuid4()), "source": "lab.sensor", "category": "network",
            "severity": severity, "occurred_at": now.isoformat(),
        }), 201)
    assert get(admin, "correlation").status_code == 403
    assert get(admin, "hunt-saved").status_code == 403
    asset = {"name": "lab.sensor", "kind": "endpoint", "description": "Synthetic intake source"}
    success(mutate(admin, admin_csrf, "asset-register", asset), 201)
    assert mutate(admin, admin_csrf, "asset-register", asset).status_code == 409
    success(mutate(admin, admin_csrf, "integration-register", {
        "name": "lab-manual", "adapter": "manual_metadata", "description": "Local only",
    }), 201)
    assert len(success(get(admin, "assets"))["items"]) == 1
    assert success(get(admin, "assets", other))["items"] == []
    assert len(success(get(admin, "integrations"))["items"]) == 1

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

        hunter, hunter_csrf = member("Threat Hunter")
        analyst, analyst_csrf = member("SOC L2 Analyst")
        responder, responder_csrf = member("SOC L3 Analyst")
        approver, approver_csrf = member("Incident Commander")
        assert get(hunter, "assets").status_code == 403
        assert get(hunter, "hunt-saved", other).status_code == 403
        groups = success(get(analyst, "correlation"))["groups"]
        assert len(groups) == 1 and groups[0]["event_count"] == 2
        query = {"hours": 24, "source": "lab.sensor", "severity": "critical"}
        assert mutate(analyst, analyst_csrf, "hunt-query", query).status_code == 403
        assert mutate(hunter, None, "hunt-query", query).status_code == 403
        assert len(success(mutate(hunter, hunter_csrf, "hunt-query", query))["items"]) == 1
        saved = success(mutate(hunter, hunter_csrf, "hunt-save", {
            "name": "critical lab", "query": query,
        }), 201)["id"]
        assert len(success(mutate(hunter, hunter_csrf, "hunt-run", {"id": saved}))["items"]) == 1
        sigma = {"title": "lab critical", "detection": {
            "selection": {"category": "network", "severity": "critical"}, "condition": "selection",
        }}
        rule = success(mutate(hunter, hunter_csrf, "sigma-save", sigma), 201)["id"]
        assert success(mutate(hunter, hunter_csrf, "sigma-test", {"id": rule}))["matched"] == 1
        assert mutate(hunter, hunter_csrf, "sigma-test", {"id": saved}).status_code == 404

        alert = success(get(analyst, "alerts"))["items"][0]["id"]
        success(mutate(analyst, analyst_csrf, "triage", {"id": alert, "state": "escalated"}))
        case = success(mutate(analyst, analyst_csrf, "incident-create", {"id": alert}), 201)["id"]
        playbook = success(mutate(responder, responder_csrf, "playbook-save", {
            "name": "Review critical", "minimum_severity": "high", "action": "review_network",
        }), 201)["id"]
        run = success(mutate(responder, responder_csrf, "playbook-request", {
            "playbook_id": playbook, "incident_id": case,
        }), 201)["id"]
        assert mutate(responder, responder_csrf, "playbook-execute", {"id": run}).status_code == 409
        assert mutate(responder, responder_csrf, "playbook-decide", {
            "id": run, "decision": "approved",
        }).status_code == 403
        success(mutate(approver, approver_csrf, "playbook-decide", {"id": run, "decision": "approved"}))
        result = success(mutate(responder, responder_csrf, "playbook-execute", {"id": run}))
        assert result["state"] == "executed" and result["recommendation"]
        assert mutate(responder, responder_csrf, "playbook-execute", {"id": run}).status_code == 409
        assert success(get(approver, "playbook-runs"))["items"][0]["state"] == "executed"

        assert len(success(get(analyst, "training-catalog"))["scenarios"]) == 15
        assert success(mutate(analyst, analyst_csrf, "training-submit", {
            "scenario": "lab-auth", "answers": [0, 1, 2],
        }), 201)["score"] == 100
        assert len(success(get(analyst, "training-attempts"))["items"]) == 1
        assert success(get(hunter, "training-attempts"))["items"] == []
        indicator = success(mutate(hunter, hunter_csrf, "indicator-create", {
            "kind": "domain", "value": "lab.sensor", "provenance": "Synthetic lab",
            "confidence": "low",
        }), 201)["id"]
        event = success(mutate(admin, admin_csrf, "events", {
            "event_key": str(uuid4()), "source": "lab.sensor", "category": "network",
            "severity": "low", "occurred_at": now.isoformat(),
        }), 201)["id"]
        matches = success(get(hunter, "indicator-observations"))["items"]
        assert any(row["indicator_id"] == indicator and row["event_id"] == event for row in matches)
        success(mutate(admin, admin_csrf, "integration-register", {
            "name": "lab.sensor", "adapter": "manual_metadata", "description": "Synthetic lab",
        }), 201)
        profiles = success(get(admin, "integrations"))["items"]
        assert next(row for row in profiles if row["name"] == "lab.sensor")["health"]["received_24h"] == 3
        assert success(get(admin, "integrations", other))["items"] == []

    runtime = create_engine(config.database_url.get_secret_value(), hide_parameters=True)
    try:
        with runtime.begin() as db:
            for table in ("advanced_definitions", "playbook_runs", "training_attempts"):
                assert db.scalar(text(f"SELECT count(*) FROM noctyrax.{table}")) == 0
            db.execute(text("SELECT set_config('noctyrax.tenant_id',:tenant,true)"), {"tenant": other})
            for table in ("advanced_definitions", "playbook_runs", "training_attempts"):
                assert db.scalar(text(f"SELECT count(*) FROM noctyrax.{table}")) == 0
        with pytest.raises(DBAPIError) as denied, runtime.begin() as db:
            db.execute(text("SELECT set_config('noctyrax.tenant_id',:tenant,true)"), {"tenant": tenant})
            db.execute(text("UPDATE noctyrax.advanced_definitions SET name='changed'"))
        assert denied.value.orig.sqlstate == "42501"
        with pytest.raises(DBAPIError) as denied, runtime.begin() as db:
            db.execute(text("SELECT set_config('noctyrax.tenant_id',:tenant,true)"), {"tenant": tenant})
            db.execute(text("UPDATE noctyrax.playbook_runs SET decided_by=requested_by"))
        assert denied.value.orig.sqlstate == "23514"
    finally:
        runtime.dispose()
