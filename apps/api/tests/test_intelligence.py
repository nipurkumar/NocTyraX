"""Disposable-stack acceptance for Phase 16–17."""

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
def test_intelligence_lifecycle_and_isolation(auth_stack, monkeypatch):
    admin, owner, config = auth_stack
    clock = [int(time.time() // 30) * 30]
    monkeypatch.setattr(mfa, "time", SimpleNamespace(time=lambda: clock[0]))
    _, admin_csrf = register_mfa(admin, owner, config, clock)
    tenant = success(post(admin, "organizations", {"slug": f"intel-{uuid4().hex}"}, admin_csrf), 201)["id"]
    other = success(post(admin, "organizations", {"slug": f"intel-{uuid4().hex}"}, admin_csrf), 201)["id"]

    def get(client, action, scope=tenant, query=""):
        return client.get(f"/api/v1/auth/soc/{scope}/{action}{query}")

    def mutate(client, csrf, action, payload, scope=tenant):
        return post(client, f"soc/{scope}/{action}", payload, csrf)

    def event(scope):
        return success(mutate(admin, admin_csrf, "events", {
            "event_key": str(uuid4()), "source": "lab.sensor", "category": "network",
            "severity": "low", "occurred_at": datetime.now(UTC).isoformat(),
        }, scope), 201)["id"]

    event_id, foreign_event = event(tenant), event(other)
    data = {
        "kind": "domain", "value": "EXAMPLE.INVALID.", "provenance": "Synthetic lab",
        "confidence": "low", "note": "Analyst-supplied reference",
    }
    assert get(admin, "indicators").status_code == 403
    assert get(admin, "attack-catalog").status_code == 403
    assert mutate(admin, admin_csrf, "indicator-create", data).status_code == 403

    with ExitStack() as stack:
        def member(role, scopes):
            client = stack.enter_context(TestClient(
                create_app(config, test_diagnostics=True), base_url="http://localhost",
                client=(str(uuid4()), 50000),
            ))
            email, csrf = register_mfa(client, owner, config, clock)
            for scope in scopes:
                success(post(admin, f"organizations/{scope}/invitations", {
                    "email": email, "role_name": role,
                }, admin_csrf), 201)
                success(post(client, "organizations/invitations/accept", {
                    "token": latest_token(owner, config, email, "organization_invite"),
                }, csrf))
            return client, csrf

        hunter, csrf = member("Threat Hunter", (tenant, other))
        reader, reader_csrf = member("SOC L3 Analyst", (tenant,))
        assert success(get(hunter, "indicators"))["items"] == []
        assert get(reader, "attack-catalog").status_code == 403
        assert mutate(reader, reader_csrf, "indicator-create", data).status_code == 403
        assert get(reader, "indicators", other).status_code == 403
        assert get(hunter, "indicators", query="?limit=101").status_code == 422
        assert mutate(hunter, None, "indicator-create", data).status_code == 403
        assert mutate(hunter, csrf, "indicator-create", {**data, "value": "https://example.invalid"}).status_code == 422
        indicator = success(mutate(hunter, csrf, "indicator-create", data), 201)["id"]
        assert mutate(hunter, csrf, "indicator-create", {**data, "value": "example.invalid"}).status_code == 409
        rows = success(get(reader, "indicators"))["items"]
        assert len(rows) == 1 and rows[0]["value"] == "example.invalid"
        assert success(get(hunter, "indicators", other))["items"] == []

        link = {"indicator_id": indicator, "event_id": event_id, "rationale": "Synthetic analyst association"}
        assert mutate(hunter, csrf, "indicator-link", {**link, "event_id": foreign_event}).status_code == 404
        assert mutate(hunter, csrf, "indicator-link", {**link, "event_id": foreign_event}, other).status_code == 404
        success(mutate(hunter, csrf, "indicator-link", link), 201)
        assert mutate(hunter, csrf, "indicator-link", link).status_code == 409
        assert len(success(get(reader, "indicator-observations"))["items"]) == 1
        assert success(get(hunter, "indicator-observations", other))["items"] == []
        success(mutate(hunter, csrf, "indicator-retire", {"id": indicator}))
        assert success(get(hunter, "indicators"))["items"][0]["status"] == "retired"
        assert mutate(hunter, csrf, "indicator-link", link).status_code == 409
        assert len(success(get(hunter, "indicator-observations"))["items"]) == 1

        assert len(success(get(hunter, "attack-catalog"))["techniques"]) == 6
        assessment = {"event_id": event_id, "technique_id": "T1046", "confidence": "low",
                      "rationale": "Synthetic hypothesis, not confirmed attribution"}
        assert mutate(hunter, csrf, "attack-assess", {**assessment, "technique_id": "T9999"}).status_code == 422
        assert mutate(hunter, csrf, "attack-assess", {**assessment, "event_id": foreign_event}).status_code == 404
        success(mutate(hunter, csrf, "attack-assess", assessment), 201)
        assert mutate(hunter, csrf, "attack-assess", assessment).status_code == 409
        assert len(success(get(hunter, "attack-assessments"))["items"]) == 1
        assert success(get(hunter, "attack-assessments", other))["items"] == []
        assert get(reader, "attack-assessments").status_code == 403

    with owner.begin() as db:
        db.execute(text("SELECT set_config('noctyrax.tenant_id',:tenant,true)"), {"tenant": tenant})
        actions = set(db.scalars(text("SELECT action FROM noctyrax.audit_events")))
        assert {"intelligence.indicator_created", "intelligence.event_linked",
                "intelligence.indicator_retired", "attack.assessment_created"} <= actions
    with owner.begin() as db:
        db.execute(text("SELECT set_config('noctyrax.tenant_id',:tenant,true)"), {"tenant": other})
        member_id = db.scalar(text("SELECT id FROM noctyrax.memberships LIMIT 1"))
    runtime = create_engine(config.database_url.get_secret_value(), hide_parameters=True)
    try:
        with runtime.begin() as db:
            for table in ("indicators", "indicator_observations", "technique_assessments"):
                assert db.scalar(text(f"SELECT count(*) FROM noctyrax.{table}")) == 0
            db.execute(text("SELECT set_config('noctyrax.tenant_id',:tenant,true)"), {"tenant": other})
            for table in ("indicators", "indicator_observations", "technique_assessments"):
                assert db.scalar(text(f"SELECT count(*) FROM noctyrax.{table}")) == 0
        with pytest.raises(DBAPIError) as denied, runtime.begin() as db:
            db.execute(text("SELECT set_config('noctyrax.tenant_id',:tenant,true)"), {"tenant": tenant})
            db.execute(text("UPDATE noctyrax.indicators SET value='changed.invalid'"))
        assert denied.value.orig.sqlstate == "42501"
        with pytest.raises(DBAPIError) as denied, runtime.begin() as db:
            db.execute(text("SELECT set_config('noctyrax.tenant_id',:tenant,true)"), {"tenant": tenant})
            db.execute(text("DELETE FROM noctyrax.technique_assessments"))
        assert denied.value.orig.sqlstate == "42501"
        with pytest.raises(DBAPIError) as denied, runtime.begin() as db:
            db.execute(text("SELECT set_config('noctyrax.tenant_id',:tenant,true)"), {"tenant": other})
            db.execute(text("""
                INSERT INTO noctyrax.technique_assessments
                    (tenant_id,created_by,event_id,technique_id,confidence,rationale)
                VALUES (:tenant,:member,:event,'T1046','low','synthetic')
            """), {"tenant": other, "member": member_id, "event": event_id})
        assert denied.value.orig.sqlstate == "23503"
    finally:
        runtime.dispose()
