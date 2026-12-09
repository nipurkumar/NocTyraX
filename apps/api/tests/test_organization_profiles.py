"""Integration coverage for organization profiles and scoped summaries."""

import base64
import time
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from test_auth import HEADERS, PASSWORD, account, latest_token, post
from test_auth import auth_stack as auth_stack  # noqa: PLC0414

from noctyrax import mfa
from noctyrax.main import create_app


@pytest.mark.integration
def test_organization_profile_and_summary(auth_stack, monkeypatch):
    client, owner, config = auth_stack
    clock = [int(time.time() // 30) * 30]
    monkeypatch.setattr(mfa, "time", SimpleNamespace(time=lambda: clock[0]))

    def verified(browser):
        email = account(browser)
        response = post(
            browser,
            "verify-email",
            {
                "token": latest_token(owner, config, email, "verify"),
                "password": PASSWORD,
            },
        )
        assert response.status_code == 200, response.text
        response = post(browser, "login", {"email": email, "password": PASSWORD})
        assert response.status_code == 200, response.text
        return email, response.json()["csrf_token"]

    email, csrf = verified(client)
    start = post(client, "mfa-start", {"password": PASSWORD}, csrf)
    assert start.status_code == 200, start.text
    seed = base64.b32decode(start.json()["secret"])
    response = post(
        client,
        "mfa-confirm",
        {
            "password": PASSWORD,
            "code": mfa.hotp(seed, clock[0] // 30),
        },
        csrf,
    )
    assert response.status_code == 200, response.text
    clock[0] += 30
    response = post(
        client,
        "login",
        {
            "email": email,
            "password": PASSWORD,
            "second_factor": mfa.hotp(seed, clock[0] // 30),
        },
    )
    assert response.status_code == 200, response.text
    csrf = response.json()["csrf_token"]
    headers = {**HEADERS, "x-csrf-token": csrf}
    profile = {
        "display_name": "Synthetic Defense Lab",
        "industry": "Security",
        "country": "India",
        "timezone": "Asia/Kolkata",
        "website": "https://example.invalid",
        "description": "Synthetic integration fixture",
        "size": "1-10",
    }
    payload = {**profile, "slug": f"profile-{uuid4().hex}"}
    created = post(client, "organizations", payload, csrf)
    assert created.status_code == 201, created.text
    tenant = created.json()["id"]
    url = f"/api/v1/auth/organizations/{tenant}"
    assert post(client, "organizations", payload, csrf).status_code == 409
    access = client.get(f"{url}/access")
    assert access.status_code == 200, access.text
    for key, value in profile.items():
        assert access.json()["organization"][key] == value
    updated = {**profile, "display_name": "Updated Defense Lab"}
    response = client.patch(f"{url}/profile", json=updated, headers=headers)
    assert response.status_code == 200, response.text
    assert (
        client.get(f"{url}/access").json()["organization"]["display_name"]
        == updated["display_name"]
    )
    assert client.patch(f"{url}/profile", json=updated, headers=HEADERS).status_code == 403
    response = client.post(f"{url}/teams", json={"name": "Synthetic Team"}, headers=headers)
    assert response.status_code == 201, response.text
    with owner.begin() as db:
        db.execute(
            text("SELECT set_config('noctyrax.tenant_id', :tenant, true)"), {"tenant": tenant}
        )
        db.execute(
            text("""INSERT INTO noctyrax.audit_events
            (id,tenant_id,actor_id,action,outcome,request_id)
            VALUES (:id,:tenant,:actor,'evidence.export','allowed',:request)"""),
            {
                "id": uuid4(),
                "tenant": tenant,
                "actor": access.json()["membership_id"],
                "request": uuid4(),
            },
        )
    with TestClient(
        create_app(config), base_url="http://localhost", client=(str(uuid4()), 50000)
    ) as other:
        other_email, other_csrf = verified(other)
        other_headers = {**HEADERS, "x-csrf-token": other_csrf}
        assert other.get(f"{url}/access").status_code == 403
        assert other.get(f"{url}/summary").status_code == 403
        assert other.patch(f"{url}/profile", json=profile, headers=other_headers).status_code == 403
        response = client.post(
            f"{url}/invitations",
            json={"email": other_email, "role_name": "SOC L1 Analyst"},
            headers=headers,
        )
        assert response.status_code == 201, response.text
        summary = client.get(f"{url}/summary")
        assert summary.status_code == 200, summary.text
        data = summary.json()
        assert (data["members"], data["teams"], data["invitations"]) == (1, 1, 1)
        actions = {item["action"] for item in data["activity"]}
        assert {"organization.profile_updated", "team.created", "invitation.created"} <= actions
        assert "evidence.export" not in actions
        response = post(
            other,
            "organizations/invitations/accept",
            {"token": latest_token(owner, config, other_email, "organization_invite")},
            other_csrf,
        )
        assert response.status_code == 200, response.text
        assert other.get(f"{url}/access").status_code == 200
        assert other.get(f"{url}/summary").status_code == 403
        assert other.patch(f"{url}/profile", json=profile, headers=other_headers).status_code == 403
        data = client.get(f"{url}/summary").json()
        assert (data["members"], data["teams"], data["invitations"]) == (2, 1, 0)
