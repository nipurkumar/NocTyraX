"""Organization branding authorization integration tests."""

import base64
import time
from io import BytesIO
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from test_auth import (
    HEADERS,
    PASSWORD,
    account,
    latest_token,
    post,
)
from test_auth import auth_stack as auth_stack  # noqa: PLC0414

from noctyrax import mfa
from noctyrax.main import create_app


def logo_payload():
    output = BytesIO()

    with Image.new(
        "RGB",
        (64, 64),
        "#d7f467",
    ) as image:
        image.save(output, format="PNG")

    return {"image": base64.b64encode(output.getvalue()).decode()}


@pytest.mark.integration
def test_organization_branding_lifecycle(
    auth_stack,
    monkeypatch,
):
    client, owner, config = auth_stack

    clock = [int(time.time() // 30) * 30]

    monkeypatch.setattr(
        mfa,
        "time",
        SimpleNamespace(time=lambda: clock[0]),
    )

    def verified(browser):
        email = account(browser)

        response = post(
            browser,
            "verify-email",
            {
                "token": latest_token(
                    owner,
                    config,
                    email,
                    "verify",
                ),
                "password": PASSWORD,
            },
        )
        assert response.status_code == 200, response.text

        response = post(
            browser,
            "login",
            {
                "email": email,
                "password": PASSWORD,
            },
        )

        assert response.status_code == 200, response.text

        return email, response.json()["csrf_token"]

    email, csrf = verified(client)

    started = post(
        client,
        "mfa-start",
        {"password": PASSWORD},
        csrf,
    )

    assert started.status_code == 200, started.text

    seed = base64.b32decode(started.json()["secret"])

    confirmed = post(
        client,
        "mfa-confirm",
        {
            "password": PASSWORD,
            "code": mfa.hotp(
                seed,
                clock[0] // 30,
            ),
        },
        csrf,
    )

    assert confirmed.status_code == 200, confirmed.text

    clock[0] += 30

    logged_in = post(
        client,
        "login",
        {
            "email": email,
            "password": PASSWORD,
            "second_factor": mfa.hotp(
                seed,
                clock[0] // 30,
            ),
        },
    )

    assert logged_in.status_code == 200, logged_in.text

    csrf = logged_in.json()["csrf_token"]

    headers = {
        **HEADERS,
        "x-csrf-token": csrf,
    }

    created = post(
        client,
        "organizations",
        {
            "slug": f"branding-{uuid4().hex}",
            "display_name": "Synthetic Branding Lab",
        },
        csrf,
    )

    assert created.status_code == 201, created.text

    tenant = created.json()["id"]

    root = f"/api/v1/auth/organizations/{tenant}"
    branding = f"{root}/branding"

    # Initial fallback state.

    response = client.get(branding)

    assert response.status_code == 200, response.text
    assert response.json()["logo"] is None

    # CSRF must be enforced.

    response = client.put(
        branding,
        json=logo_payload(),
        headers=HEADERS,
    )

    assert response.status_code == 403

    # Invalid image content.

    response = client.put(
        branding,
        json={"image": "invalid-image"},
        headers=headers,
    )

    assert response.status_code == 422

    # Valid logo upload.

    response = client.put(
        branding,
        json=logo_payload(),
        headers=headers,
    )

    assert response.status_code == 200, response.text

    response = client.get(branding)

    assert response.status_code == 200, response.text

    stored = response.json()

    assert stored["logo"] is not None
    assert stored["updated_at"] is not None
    assert "no-store" in response.headers["cache-control"]

    with Image.open(BytesIO(base64.b64decode(stored["logo"]))) as image:
        assert image.format == "PNG"
        assert image.size == (64, 64)

    # Cross-tenant and lower-privilege checks.

    with TestClient(
        create_app(config),
        base_url="http://localhost",
        client=(str(uuid4()), 50000),
    ) as other:
        other_email, other_csrf = verified(other)

        other_headers = {
            **HEADERS,
            "x-csrf-token": other_csrf,
        }

        assert other.get(branding).status_code == 403

        assert (
            other.put(
                branding,
                json=logo_payload(),
                headers=other_headers,
            ).status_code
            == 403
        )

        assert (
            other.delete(
                branding,
                headers=other_headers,
            ).status_code
            == 403
        )

        invited = client.post(
            f"{root}/invitations",
            json={
                "email": other_email,
                "role_name": "SOC L1 Analyst",
            },
            headers=headers,
        )

        assert invited.status_code == 201, invited.text

        accepted = post(
            other,
            "organizations/invitations/accept",
            {
                "token": latest_token(
                    owner,
                    config,
                    other_email,
                    "organization_invite",
                ),
            },
            other_csrf,
        )

        assert accepted.status_code == 200, accepted.text

        assert other.get(branding).status_code == 200

        assert (
            other.put(
                branding,
                json=logo_payload(),
                headers=other_headers,
            ).status_code
            == 403
        )

        assert (
            other.delete(
                branding,
                headers=other_headers,
            ).status_code
            == 403
        )

    # Delete requires CSRF.

    assert (
        client.delete(
            branding,
            headers=HEADERS,
        ).status_code
        == 403
    )

    # Authorized logo removal.

    response = client.delete(
        branding,
        headers=headers,
    )

    assert response.status_code == 200, response.text
    assert client.get(branding).json()["logo"] is None

    # Management activity must contain branding events.

    summary = client.get(f"{root}/summary")

    assert summary.status_code == 200, summary.text

    actions = {item["action"] for item in summary.json()["activity"]}

    assert "organization.logo_updated" in actions
    assert "organization.logo_removed" in actions
