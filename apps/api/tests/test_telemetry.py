"""Metadata intake validation; does not substitute for PostgreSQL integration tests."""
import base64
import time
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from uuid import UUID, uuid4

import pytest
from pydantic import ValidationError
from sqlalchemy import text
from test_auth import PASSWORD, account, latest_token, post
from test_auth import auth_stack as auth_stack  # noqa: PLC0414

from noctyrax import mfa
from noctyrax.telemetry import TelemetryInput


def valid_payload():
    return {
        "event_key": str(uuid4()), "source": "lab.sensor-1", "category": "system",
        "severity": "info", "occurred_at": datetime.now(UTC).isoformat(),
    }


def test_valid_event():
    assert TelemetryInput.model_validate(valid_payload()).source == "lab.sensor-1"


@pytest.mark.parametrize("patch", [
    {"source": "<script>"}, {"source": "x" * 81}, {"severity": "unknown"},
    {"category": "invalid"}, {"raw_log": "forbidden"}, {"tenant_id": str(uuid4())},
    {"occurred_at": "2026-01-01T00:00:00"}, {"event_key": "invalid"},
])
def test_invalid_event(patch):
    with pytest.raises(ValidationError):
        TelemetryInput.model_validate({**valid_payload(), **patch})


def test_future_event():
    with pytest.raises(ValidationError):
        TelemetryInput.model_validate({**valid_payload(), "occurred_at": datetime.now(UTC)+timedelta(hours=1)})


@pytest.mark.integration
def test_ingestion_audit_identity_and_idempotency(auth_stack, monkeypatch):
    """Exercise the real authentication, tenant, ingestion and audit transaction."""
    client, owner, config = auth_stack
    email = account(client)
    credentials = {"email": email, "password": PASSWORD}
    verified = post(client, "verify-email", {
        "token": latest_token(owner, config, email, "verify"),
        "password": PASSWORD,
    })
    assert verified.status_code == 200, verified.text
    login = post(client, "login", credentials)
    assert login.status_code == 200, login.text
    csrf = login.json()["csrf_token"]
    started = post(client, "mfa-start", {"password": PASSWORD}, csrf)
    assert started.status_code == 200, started.text
    seed = base64.b32decode(started.json()["secret"])
    clock = [int(time.time() // 30) * 30]
    monkeypatch.setattr(mfa, "time", SimpleNamespace(time=lambda: clock[0]))
    confirmed = post(client, "mfa-confirm", {
        "password": PASSWORD, "code": mfa.hotp(seed, clock[0] // 30),
    }, csrf)
    assert confirmed.status_code == 200, confirmed.text
    clock[0] += 30
    login = post(client, "login", {
        **credentials, "second_factor": mfa.hotp(seed, clock[0] // 30),
    })
    assert login.status_code == 200, login.text
    csrf = login.json()["csrf_token"]
    created = post(client, "organizations", {"slug": f"telemetry-{uuid4().hex}"}, csrf)
    assert created.status_code == 201, created.text
    tenant = created.json()["id"]
    action = f"soc/{tenant}/events"
    payload = valid_payload()
    assert post(client, action, payload).status_code == 403
    assert post(client, f"soc/{uuid4()}/events", payload, csrf).status_code == 403
    accepted = post(client, action, payload, csrf)
    assert accepted.status_code == 201, accepted.text
    assert accepted.json()["accepted"] is True
    duplicate = post(client, action, payload, csrf)
    assert duplicate.status_code == 200, duplicate.text
    assert duplicate.json() == {"accepted": False, "duplicate": True}

    # An intake administrator does not automatically gain read access.
    assert client.get(f"/api/v1/auth/{action}").status_code == 403
    assert client.get(f"/api/v1/auth/soc/{tenant}/summary").status_code == 403

    with owner.begin() as db:
        db.execute(
            text("SELECT set_config('noctyrax.tenant_id', :tenant, true)"),
            {"tenant": tenant},
        )
        rows = db.execute(text("""
            SELECT e.actor_id AS user_id, m.id AS membership_id
            FROM noctyrax.telemetry_events e
            JOIN noctyrax.memberships m
              ON m.tenant_id=e.tenant_id AND m.user_id=e.actor_id
            WHERE e.tenant_id=:tenant AND e.event_key=:key
        """), {"tenant": UUID(tenant), "key": UUID(payload["event_key"])}).all()
        assert len(rows) == 1
        user_id, membership_id = rows[0]
        assert user_id != membership_id
        audit = db.execute(text("""
            SELECT actor_id, outcome FROM noctyrax.audit_events
            WHERE tenant_id=:tenant AND action='telemetry.metadata_ingested'
        """), {"tenant": UUID(tenant)}).all()
        assert audit == [(membership_id, "allowed")]
