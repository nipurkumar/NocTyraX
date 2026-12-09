import base64
import json
import os
import secrets
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock
from uuid import uuid4

import pytest
from cryptography.fernet import Fernet, InvalidToken
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from noctyrax import mfa
from noctyrax.auth import digest, password_hash, verify_password
from noctyrax.config import Settings
from noctyrax.mail import cipher, process_one
from noctyrax.main import create_app
from noctyrax.roles import ROLE_TEMPLATES

ORIGIN = "http://127.0.0.1:8731"
HEADERS = {"origin": ORIGIN, "x-noctyrax-request": "1"}
PASSWORD = "synthetic test password 123"
NEW_PASSWORD = "different synthetic password 456"


def test_existing_fernet_key_and_ciphertext_format():
    # Public synthetic fixture using a fixed key, IV and timestamp.
    key = "AA*****YXGBkaGxwdHh8="
    ciphertext = (
        b"gAAAAABlU_EABwcHBwcHBwcHBwcHBwcHB2cbilIMCbcZatwaN0AajI3fQ0_he0HpZcmbkdMJA6yce"
        b"1DmbBC8uU-FLCEa6P1HSKM55Iz3rv7jN_nhh_zIa1E="
    )
    assert Fernet(key.encode()).decrypt(ciphertext) == b"synthetic legacy outbox"


def test_outbox_does_not_clear_ciphertext_when_key_is_wrong():
    db = Mock()
    payload = Fernet(Fernet.generate_key()).encrypt(b"synthetic outbox")
    db.execute.return_value.one_or_none.return_value = SimpleNamespace(
        id=uuid4(),
        ciphertext=payload,
        attempts=0,
    )
    settings = SimpleNamespace(
        auth_mail_key=SimpleNamespace(get_secret_value=lambda: Fernet.generate_key().decode()),
    )
    with pytest.raises(RuntimeError, match="check the mail encryption key"):
        process_one(db, settings)
    db.execute.assert_called_once()


@pytest.fixture
def auth_stack(tmp_path):
    if os.environ.get("NOCTYRAX_RUN_DB_TESTS") != "yes":
        pytest.skip("Requires the disposable NocTyraX test stack")
    config = Settings(
        auth_local_dev=True,
        auth_origin=ORIGIN,
        auth_mail_key=Fernet.generate_key().decode(),
        auth_mail_directory=str(tmp_path),
        auth_mfa_key=Fernet.generate_key().decode(),
    )
    owner_url = make_url(os.environ["NOCTYRAX_MIGRATION_URL"])
    runtime_url = make_url(config.database_url.get_secret_value())
    assert owner_url.database == runtime_url.database == "noctyrax_test"
    assert owner_url.host == runtime_url.host
    owner = create_engine(owner_url, hide_parameters=True)
    try:
        with TestClient(
            create_app(config, test_diagnostics=True),
            base_url="http://localhost",
            client=(str(uuid4()), 50000),
        ) as client:
            yield client, owner, config
    finally:
        owner.dispose()


def post(client, action, payload=None, csrf=None):
    headers = dict(HEADERS)
    if csrf:
        headers["x-csrf-token"] = csrf
    return client.post("/api/v1/auth/" + action, json=payload or {}, headers=headers)


def latest_token(owner, config, email, kind):
    with owner.connect() as connection:
        checks = connection.scalars(
            text("""
            SELECT ciphertext FROM noctyrax.auth_mail
            WHERE state='queued' ORDER BY next_at DESC
        """)
        )
        for encrypted in checks:
            try:
                message = json.loads(cipher(config).decrypt(bytes(encrypted)))
            except InvalidToken:
                continue
            if message["recipient"] == email and message["kind"] == kind:
                return message["token"]
    raise AssertionError("Expected queued message")


def account(client):
    email = f"{uuid4()}@example.invalid"
    assert post(client, "register", {"email": email, "password": PASSWORD}).status_code == 202
    return email


@pytest.mark.integration
def test_account_lifecycle(auth_stack):
    client, owner, config = auth_stack
    email = account(client)
    payload = {"email": email.upper(), "password": PASSWORD}
    assert post(client, "register", payload).json() == {"accepted": True}
    assert post(client, "login", payload).status_code == 401
    verify = latest_token(owner, config, email, "verify")
    assert post(client, "verify-email", {"token": verify, "password": "wrong"}).status_code == 400

    with owner.begin() as db:
        password_hash = db.scalar(
            text("""
            SELECT c.password_hash FROM noctyrax.credentials c
            JOIN noctyrax.users u ON u.id=c.user_id WHERE u.email=:email
        """),
            {"email": email},
        )
        assert password_hash.startswith("$argon2id$")
        assert PASSWORD not in password_hash

    with ThreadPoolExecutor(max_workers=2) as pool:
        codes = list(
            pool.map(
                lambda _: (
                    post(
                        client, "verify-email", {"token": verify, "password": PASSWORD}
                    ).status_code
                ),
                range(2),
            )
        )
    assert sorted(codes) == [200, 400]
    assert client.get("/api/v1/auth/me").status_code == 401
    login = post(client, "login", payload)
    assert login.status_code == 200
    assert "httponly" in login.headers["set-cookie"].lower()
    assert "samesite=lax" in login.headers["set-cookie"].lower()
    assert client.get("/api/v1/auth/me").json()["email"] == email
    assert post(client, "logout").status_code == 403
    assert client.post("/api/v1/auth/logout").status_code == 403
    assert (
        post(client, "forgot-password", {"email": email}).json()
        == post(client, "forgot-password", {"email": f"{uuid4()}@example.invalid"}).json()
    )
    reset = latest_token(owner, config, email, "reset")
    assert (
        post(client, "reset-password", {"token": reset, "password": NEW_PASSWORD}).status_code
        == 200
    )
    assert (
        post(client, "reset-password", {"token": reset, "password": NEW_PASSWORD}).status_code
        == 400
    )
    assert client.get("/api/v1/auth/me").status_code == 401
    login = post(client, "login", {"email": email, "password": NEW_PASSWORD})
    assert login.status_code == 200
    csrf = login.json()["csrf_token"]
    assert (
        post(
            client,
            "change-password",
            {
                "current_password": NEW_PASSWORD,
                "password": PASSWORD,
            },
            csrf,
        ).status_code
        == 200
    )
    assert client.get("/api/v1/auth/me").status_code == 401
    login = post(client, "login", payload)
    assert login.status_code == 200
    assert post(client, "logout", csrf=login.json()["csrf_token"]).status_code == 200
    assert client.get("/api/v1/auth/me").status_code == 401

    with owner.begin() as db:
        db.execute(
            text("UPDATE noctyrax.users SET status='disabled' WHERE email=:email"), {"email": email}
        )
    assert post(client, "login", payload).status_code == 401


@pytest.mark.integration
def test_expired_link_rate_limit_and_outbox(auth_stack):
    client, owner, config = auth_stack
    email = account(client)
    verify = latest_token(owner, config, email, "verify")
    with owner.begin() as db:
        db.execute(
            text("""
            UPDATE noctyrax.account_tokens SET expires_at=now()-interval '1 minute'
            WHERE user_id=(SELECT id FROM noctyrax.users WHERE email=:email)
        """),
            {"email": email},
        )
    assert post(client, "verify-email", {"token": verify, "password": PASSWORD}).status_code == 400
    assert post(client, "resend-verification", {"email": email}).status_code == 202
    assert latest_token(owner, config, email, "verify") != verify

    # Scope the worker to a fresh message by using its id and isolate prior test messages.
    target = None
    with owner.connect() as db:
        rows = db.execute(
            text("""
            SELECT id,ciphertext FROM noctyrax.auth_mail WHERE state='queued' ORDER BY next_at DESC
        """)
        )
        for row in rows:
            try:
                cipher(config).decrypt(bytes(row.ciphertext))
                target = row.id
                break
            except InvalidToken:
                continue
    assert target is not None
    with Session(client.app.state.engine) as db, db.begin():
        assert process_one(db, config, only_id=target)
    inbox = list(Path(config.auth_mail_directory).glob("*.eml"))
    assert len(inbox) == 1
    assert "/verify-email#token=" in inbox[0].read_text()
    for _ in range(5):
        assert post(client, "login", {"email": email, "password": "wrong"}).status_code == 401
    assert post(client, "login", {"email": email, "password": "wrong"}).status_code == 429


def test_argon2id_password_verification():
    encoded = password_hash(PASSWORD)
    assert encoded.startswith("$argon2id$")
    assert verify_password(encoded, PASSWORD)
    assert not verify_password(encoded, "wrong")


@pytest.mark.integration
def test_secure_cookie_and_invitation_remains_unprivileged(auth_stack):
    client, owner, config = auth_stack
    email = account(client)
    verify = latest_token(owner, config, email, "verify")
    assert post(client, "verify-email", {"token": verify, "password": PASSWORD}).status_code == 200
    invite = secrets.token_urlsafe(32)
    organization = uuid4()
    with owner.begin() as db:
        db.execute(
            text("SELECT set_config('noctyrax.tenant_id', :id, true)"), {"id": str(organization)}
        )
        db.execute(
            text("INSERT INTO noctyrax.organizations(id,slug) VALUES (:id,:slug)"),
            {"id": organization, "slug": f"auth-{organization}"},
        )
        user_id = db.scalar(
            text("SELECT id FROM noctyrax.users WHERE email=:email"), {"email": email}
        )
        db.execute(
            text("""
            INSERT INTO noctyrax.account_tokens(digest,user_id,purpose,organization_id,expires_at)
            VALUES (:digest,:user,'invite',:org,now()+interval '1 hour')
        """),
            {"digest": digest(invite), "user": user_id, "org": organization},
        )
    secure = config.model_copy(
        update={
            "auth_local_dev": False,
            "auth_origin": "https://localhost",
            "auth_mail_directory": None,
        }
    )
    with TestClient(
        create_app(secure, test_diagnostics=True), base_url="https://localhost"
    ) as browser:
        headers = {"origin": "https://localhost", "x-noctyrax-request": "1"}
        response = browser.post(
            "/api/v1/auth/login", headers=headers, json={"email": email, "password": PASSWORD}
        )
        assert response.status_code == 200
        cookie = response.headers["set-cookie"].lower()
        assert cookie.startswith("__host-noctyrax=")
        assert "; secure" in cookie and "; httponly" in cookie and "domain=" not in cookie
        headers["x-csrf-token"] = response.json()["csrf_token"]
        path = "/api/v1/auth/accept-invitation"
        assert browser.post(path, headers=headers, json={"token": invite}).status_code == 200
        assert browser.post(path, headers=headers, json={"token": invite}).status_code == 400
    with owner.begin() as db:
        db.execute(
            text("SELECT set_config('noctyrax.tenant_id', :id, true)"), {"id": str(organization)}
        )
        assert db.scalar(text("SELECT count(*) FROM noctyrax.memberships")) == 0


@pytest.mark.integration
def test_mfa_enrollment_replay_and_recovery(auth_stack, monkeypatch):
    client, owner, config = auth_stack
    email = account(client)
    payload = {"email": email, "password": PASSWORD}
    verify = latest_token(owner, config, email, "verify")
    assert post(client, "verify-email", {"token": verify, "password": PASSWORD}).status_code == 200
    login = post(client, "login", payload)
    csrf = login.json()["csrf_token"]
    assert post(client, "mfa-start", {"password": PASSWORD}).status_code == 403
    start = post(client, "mfa-start", {"password": PASSWORD}, csrf)
    assert start.status_code == 200
    seed = base64.b32decode(start.json()["secret"])
    fixed = int(time.time() // 30) * 30
    monkeypatch.setattr(mfa, "time", SimpleNamespace(time=lambda: fixed))
    code = mfa.hotp(seed, fixed // 30)
    confirmed = post(client, "mfa-confirm", {"password": PASSWORD, "code": code}, csrf)
    assert confirmed.status_code == 200
    codes = confirmed.json()["recovery_codes"]
    assert len(set(codes)) == 10
    assert client.get("/api/v1/auth/me").status_code == 401
    with owner.begin() as db:
        encrypted = db.scalar(
            text("""
            SELECT seed_ciphertext FROM noctyrax.mfa_totp f JOIN noctyrax.users u ON u.id=f.user_id
            WHERE u.email=:email
        """),
            {"email": email},
        )
        assert bytes(encrypted) != seed
        assert (
            mfa.seed_cipher(config.auth_mfa_key.get_secret_value()).decrypt(bytes(encrypted))
            == seed
        )
        stored = db.scalars(
            text("""
            SELECT digest FROM noctyrax.mfa_recovery r JOIN noctyrax.users u ON u.id=r.user_id
            WHERE u.email=:email
        """),
            {"email": email},
        ).all()
        assert set(stored) == {mfa.recovery_digest(value) for value in codes}
    pending = post(client, "login", payload)
    assert pending.json() == {"mfa_required": True}
    assert "set-cookie" not in pending.headers
    assert client.get("/api/v1/auth/me").status_code == 401
    assert post(client, "login", {**payload, "second_factor": code}).status_code == 401
    recovered = post(client, "login", {**payload, "second_factor": codes[0]})
    assert recovered.status_code == 200
    assert client.get("/api/v1/auth/security").json()["sessions"][0]["factor_level"] == "mfa"
    assert post(client, "logout", csrf=recovered.json()["csrf_token"]).status_code == 200
    assert post(client, "login", {**payload, "second_factor": codes[0]}).status_code == 401


@pytest.mark.integration
def test_session_listing_and_revocation(auth_stack):
    client, owner, config = auth_stack
    email = account(client)
    verify = latest_token(owner, config, email, "verify")
    assert post(client, "verify-email", {"token": verify, "password": PASSWORD}).status_code == 200
    payload = {"email": email, "password": PASSWORD}
    first = post(client, "login", payload)
    assert first.status_code == 200
    first_id = client.get("/api/v1/auth/security").json()["sessions"][0]["id"]
    with TestClient(
        create_app(config), base_url="http://localhost", client=(str(uuid4()), 50000)
    ) as other:
        second = post(other, "login", payload)
        assert second.status_code == 200
        csrf = second.json()["csrf_token"]
        listing = other.get("/api/v1/auth/security").json()
        assert len(listing["sessions"]) == 2
        assert sum(item["current"] for item in listing["sessions"]) == 1
        assert all("digest" not in item for item in listing["sessions"])
        assert post(other, "revoke-session", {"id": first_id}).status_code == 403
        assert post(other, "revoke-session", {"id": str(uuid4())}, csrf).status_code == 404
        assert post(other, "revoke-session", {"id": first_id}, csrf).json() == {"current": False}
        assert client.get("/api/v1/auth/me").status_code == 401
        assert other.get("/api/v1/auth/me").status_code == 200


@pytest.mark.integration
def test_totp_login_and_factor_changes(auth_stack, monkeypatch):
    client, owner, config = auth_stack
    email = account(client)
    payload = {"email": email, "password": PASSWORD}
    verify = latest_token(owner, config, email, "verify")
    assert post(client, "verify-email", {"token": verify, "password": PASSWORD}).status_code == 200
    login = post(client, "login", payload)
    csrf = login.json()["csrf_token"]
    start = post(client, "mfa-start", {"password": PASSWORD}, csrf)
    assert start.status_code == 200
    seed = base64.b32decode(start.json()["secret"])
    clock = [int(time.time() // 30) * 30]
    monkeypatch.setattr(mfa, "time", SimpleNamespace(time=lambda: clock[0]))
    code = mfa.hotp(seed, clock[0] // 30)
    confirmed = post(client, "mfa-confirm", {"password": PASSWORD, "code": code}, csrf)
    assert confirmed.status_code == 200
    old_codes = confirmed.json()["recovery_codes"]
    clock[0] += 30
    code = mfa.hotp(seed, clock[0] // 30)
    login = post(client, "login", {**payload, "second_factor": code})
    assert login.status_code == 200
    csrf = login.json()["csrf_token"]
    assert (
        post(client, "mfa-disable", {"password": PASSWORD, "code": code}, csrf).status_code == 401
    )
    regenerated = post(client, "mfa-recovery", {"password": PASSWORD, "code": old_codes[0]}, csrf)
    assert regenerated.status_code == 200
    new_codes = regenerated.json()["recovery_codes"]
    assert not set(old_codes).intersection(new_codes)
    assert client.get("/api/v1/auth/me").status_code == 401
    assert post(client, "login", {**payload, "second_factor": old_codes[1]}).status_code == 401
    login = post(client, "login", {**payload, "second_factor": new_codes[0]})
    assert login.status_code == 200
    disabled = post(
        client,
        "mfa-disable",
        {"password": PASSWORD, "code": new_codes[1]},
        login.json()["csrf_token"],
    )
    assert disabled.status_code == 200
    assert client.get("/api/v1/auth/me").status_code == 401
    assert post(client, "login", payload).status_code == 200
    assert client.get("/api/v1/auth/security").json()["mfa_enabled"] is False


@pytest.mark.integration
def test_passkey_lifecycle(auth_stack, monkeypatch):
    import hashlib

    import cbor2
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.asymmetric import ec

    client, owner, config = auth_stack

    email = account(client)
    payload = {"email": email, "password": PASSWORD}
    verify = latest_token(owner, config, email, "verify")

    assert (
        post(
            client,
            "verify-email",
            {
                "token": verify,
                "password": PASSWORD,
            },
        ).status_code
        == 200
    )

    login = post(client, "login", payload)
    csrf = login.json()["csrf_token"]

    start = post(
        client,
        "mfa-start",
        {
            "password": PASSWORD,
        },
        csrf,
    )

    assert start.status_code == 200

    seed = base64.b32decode(start.json()["secret"])
    clock = [int(time.time() // 30) * 30]

    monkeypatch.setattr(mfa, "time", SimpleNamespace(time=lambda: clock[0]))

    confirmed = post(
        client,
        "mfa-confirm",
        {
            "password": PASSWORD,
            "code": mfa.hotp(seed, clock[0] // 30),
        },
        csrf,
    )

    assert confirmed.status_code == 200

    origin = "http://localhost:8731"
    config = config.model_copy(update={"auth_origin": origin})

    def encode(value):
        return base64.urlsafe_b64encode(value).rstrip(b"=").decode()

    def client_data(kind, challenge):
        return json.dumps(
            {
                "type": kind,
                "challenge": challenge,
                "origin": origin,
                "crossOrigin": False,
            }
        ).encode()

    private_key = ec.generate_private_key(ec.SECP256R1())
    numbers = private_key.public_key().public_numbers()

    cose_key = cbor2.dumps(
        {
            1: 2,
            3: -7,
            -1: 1,
            -2: numbers.x.to_bytes(32, "big"),
            -3: numbers.y.to_bytes(32, "big"),
        }
    )

    credential_id = secrets.token_bytes(32)
    rp_hash = hashlib.sha256(b"localhost").digest()

    with TestClient(
        create_app(config),
        base_url="http://localhost",
        client=(str(uuid4()), 50000),
    ) as browser:

        def send(action, body=None, csrf=None):
            headers = {
                "origin": origin,
                "x-noctyrax-request": "1",
            }
            if csrf:
                headers["x-csrf-token"] = csrf

            return browser.post(
                "/api/v1/auth/" + action,
                json=body or {},
                headers=headers,
            )

        clock[0] += 30

        login = send(
            "login",
            {
                **payload,
                "second_factor": mfa.hotp(seed, clock[0] // 30),
            },
        )

        assert login.status_code == 200
        csrf = login.json()["csrf_token"]

        clock[0] += 30

        registration = {
            "name": "Synthetic test authenticator",
            "password": PASSWORD,
            "code": mfa.hotp(seed, clock[0] // 30),
        }

        # Registration must require CSRF protection.
        assert send("passkey-register-start", registration).status_code == 403

        start = send("passkey-register-start", registration, csrf)

        assert start.status_code == 200, start.text

        pending = start.json()
        options = pending["options"]

        assert options["rp"]["id"] == "localhost"
        assert options["authenticatorSelection"]["userVerification"] == "required"

        user_handle = options["user"]["id"]

        auth_data = (
            rp_hash
            + b"\x45"
            + bytes(4)
            + bytes(16)
            + len(credential_id).to_bytes(2, "big")
            + credential_id
            + cose_key
        )

        attestation = cbor2.dumps(
            {
                "fmt": "none",
                "attStmt": {},
                "authData": auth_data,
            }
        )

        registered = send(
            "passkey-register-finish",
            {
                "flow": pending["flow"],
                "credential": {
                    "id": encode(credential_id),
                    "rawId": encode(credential_id),
                    "type": "public-key",
                    "response": {
                        "clientDataJSON": encode(
                            client_data("webauthn.create", options["challenge"])
                        ),
                        "attestationObject": encode(attestation),
                    },
                },
            },
            csrf,
        )

        assert registered.status_code == 200, registered.text

        # Registration must revoke the previous session.
        assert browser.get("/api/v1/auth/me").status_code == 401

        def assertion(counter, verified=True, valid=True):
            started = send("passkey-login-start")
            assert started.status_code == 200

            pending = started.json()
            raw = client_data("webauthn.get", pending["options"]["challenge"])

            data = rp_hash + (b"\x05" if verified else b"\x01") + counter.to_bytes(4, "big")

            signer = private_key if valid else ec.generate_private_key(ec.SECP256R1())

            signature = signer.sign(
                data + hashlib.sha256(raw).digest(),
                ec.ECDSA(hashes.SHA256()),
            )

            return {
                "flow": pending["flow"],
                "credential": {
                    "id": encode(credential_id),
                    "rawId": encode(credential_id),
                    "type": "public-key",
                    "response": {
                        "clientDataJSON": encode(raw),
                        "authenticatorData": encode(data),
                        "signature": encode(signature),
                        "userHandle": user_handle,
                    },
                },
            }

        # Reject an invalid signature.
        assert send("passkey-login-finish", assertion(1, valid=False)).status_code == 401

        # Reject authentication without user verification.
        assert send("passkey-login-finish", assertion(1, verified=False)).status_code == 401

        # Accept a correctly signed assertion.
        proof = assertion(1)
        signed_in = send("passkey-login-finish", proof)

        assert signed_in.status_code == 200, signed_in.text
        csrf = signed_in.json()["csrf_token"]

        # Reject challenge replay.
        assert send("passkey-login-finish", proof).status_code == 400

        security = browser.get("/api/v1/auth/security").json()
        assert security["sessions"][0]["factor_level"] == "mfa"

        keys = browser.get("/api/v1/auth/passkeys").json()
        assert len(keys["passkeys"]) == 1

        clock[0] += 30

        removed = send(
            "passkey-remove",
            {
                "id": keys["passkeys"][0]["id"],
                "password": PASSWORD,
                "code": mfa.hotp(seed, clock[0] // 30),
            },
            csrf,
        )

        assert removed.status_code == 200
        assert browser.get("/api/v1/auth/me").status_code == 401

        # Removed credentials must no longer authenticate.
        assert send("passkey-login-finish", assertion(2)).status_code == 401


@pytest.mark.integration
def test_organization_provisioning_and_mfa_policy(auth_stack, monkeypatch):
    client, owner, config = auth_stack

    slug = f"test-{uuid4().hex}"
    endpoint = "/api/v1/auth/organizations"

    # Anonymous organization creation must fail.
    assert post(client, "organizations", {"slug": slug}).status_code == 401

    # Create and verify a synthetic account.
    email = account(client)
    payload = {"email": email, "password": PASSWORD}

    verify = latest_token(owner, config, email, "verify")

    assert (
        post(
            client,
            "verify-email",
            {"token": verify, "password": PASSWORD},
        ).status_code
        == 200
    )

    login = post(client, "login", payload)
    assert login.status_code == 200

    csrf = login.json()["csrf_token"]

    # Password-only sessions cannot provision organizations.
    assert post(client, "organizations", {"slug": slug}, csrf).status_code == 403

    # Enroll MFA using the existing authentication flow.
    start = post(
        client,
        "mfa-start",
        {"password": PASSWORD},
        csrf,
    )

    assert start.status_code == 200

    seed = base64.b32decode(start.json()["secret"])
    clock = [int(time.time() // 30) * 30]

    monkeypatch.setattr(
        mfa,
        "time",
        SimpleNamespace(time=lambda: clock[0]),
    )

    confirmed = post(
        client,
        "mfa-confirm",
        {
            "password": PASSWORD,
            "code": mfa.hotp(seed, clock[0] // 30),
        },
        csrf,
    )

    assert confirmed.status_code == 200

    clock[0] += 30

    login = post(
        client,
        "login",
        {
            **payload,
            "second_factor": mfa.hotp(seed, clock[0] // 30),
        },
    )

    assert login.status_code == 200

    csrf = login.json()["csrf_token"]

    # CSRF protection remains mandatory.
    assert post(client, "organizations", {"slug": slug}).status_code == 403

    # Invalid organization identifiers must be rejected.
    assert (
        post(
            client,
            "organizations",
            {"slug": "../invalid"},
            csrf,
        ).status_code
        == 422
    )

    # Provision an organization with verified MFA.
    created = post(client, "organizations", {"slug": slug}, csrf)

    assert created.status_code == 201, created.text

    tenant_id = created.json()["id"]
    listing = client.get(endpoint)

    assert listing.status_code == 200

    organizations = listing.json()["organizations"]

    assert len(organizations) == 1
    assert organizations[0]["organization_id"] == tenant_id
    assert organizations[0]["slug"] == slug

    # Duplicate identifiers must not create another organization.
    assert post(client, "organizations", {"slug": slug}, csrf).status_code == 409

    # Verify server-derived organization permissions.
    access = client.get(f"{endpoint}/{tenant_id}/access")

    assert access.status_code == 200, access.text

    result = access.json()

    assert result["organization"]["slug"] == slug
    assert result["factor_level"] == "mfa"
    assert result["mfa_enrolled"] is True
    assert result["privileged"] is True

    assert set(result["permissions"]) == set(ROLE_TEMPLATES["Organization Administrator"])

    # Unknown organizations must not disclose information.
    assert client.get(f"{endpoint}/{uuid4()}/access").status_code == 403

    # Verify persisted provisioning results.
    with owner.begin() as db:
        db.execute(
            text("""
                SELECT set_config(
                    'noctyrax.tenant_id',
                    :tenant,
                    true
                )
            """),
            {"tenant": tenant_id},
        )

        user_id = db.scalar(
            text("""
                SELECT id
                FROM noctyrax.users
                WHERE email = :email
            """),
            {"email": email},
        )

        assert user_id is not None

        assert (
            db.scalar(
                text("""
                SELECT mfa_required
                FROM noctyrax.users
                WHERE id = :user
            """),
                {"user": user_id},
            )
            is True
        )

        rows = db.execute(
            text("""
                SELECT r.name, rp.permission_code
                FROM noctyrax.roles AS r
                JOIN noctyrax.role_permissions AS rp
                    ON rp.role_id = r.id
                    AND rp.tenant_id = r.tenant_id
                WHERE r.tenant_id = :tenant
            """),
            {"tenant": tenant_id},
        ).all()

        actual = {}

        for name, permission in rows:
            actual.setdefault(name, set()).add(permission)

        assert actual == {name: set(grants) for name, grants in ROLE_TEMPLATES.items()}

        assigned = db.scalars(
            text("""
                SELECT r.name
                FROM noctyrax.member_roles AS mr
                JOIN noctyrax.roles AS r
                    ON r.id = mr.role_id
                    AND r.tenant_id = mr.tenant_id
                JOIN noctyrax.memberships AS m
                    ON m.id = mr.membership_id
                    AND m.tenant_id = mr.tenant_id
                WHERE m.user_id = :user
                    AND m.tenant_id = :tenant
            """),
            {
                "user": user_id,
                "tenant": tenant_id,
            },
        ).all()

        assert assigned == ["Organization Administrator"]

        assert (
            db.scalar(
                text("""
                SELECT count(*)
                FROM noctyrax.audit_events
                WHERE tenant_id = :tenant
                    AND action = 'organization.created'
                    AND outcome = 'allowed'
            """),
                {"tenant": tenant_id},
            )
            == 1
        )

    # Privileged users cannot disable MFA through the API.
    clock[0] += 30

    disabled = post(
        client,
        "mfa-disable",
        {
            "password": PASSWORD,
            "code": mfa.hotp(seed, clock[0] // 30),
        },
        csrf,
    )

    assert disabled.status_code == 403

    assert client.get("/api/v1/auth/security").json()["mfa_enabled"] is True

    # Verify database-level protection using the runtime role.
    runtime = create_engine(
        config.database_url.get_secret_value(),
        hide_parameters=True,
    )

    try:
        statements = (
            """
            DELETE FROM noctyrax.mfa_totp
            WHERE user_id = :user
            """,
            """
            UPDATE noctyrax.mfa_totp
            SET enabled = false
            WHERE user_id = :user
            """,
        )

        for statement in statements:
            with pytest.raises(DBAPIError) as error, runtime.begin() as db:
                db.execute(
                    text(statement),
                    {"user": user_id},
                )

            assert error.value.orig.sqlstate == "42501"

        # The runtime role must not clear the requirement.
        with pytest.raises(DBAPIError) as error, runtime.begin() as db:
            db.execute(
                text("""
                        UPDATE noctyrax.users
                        SET mfa_required = false
                        WHERE id = :user
                    """),
                {"user": user_id},
            )

        assert error.value.orig.sqlstate == "42501"

    finally:
        runtime.dispose()

    # A separate verified account cannot access this tenant.

    with TestClient(
        create_app(config),
        base_url="http://localhost",
        client=(str(uuid4()), 50000),
    ) as outsider:
        outsider_email = account(outsider)

        token = latest_token(owner, config, outsider_email, "verify")

        assert (
            post(
                outsider,
                "verify-email",
                {"token": token, "password": PASSWORD},
            ).status_code
            == 200
        )

        assert (
            post(
                outsider,
                "login",
                {
                    "email": outsider_email,
                    "password": PASSWORD,
                },
            ).status_code
            == 200
        )

        assert outsider.get(f"{endpoint}/{tenant_id}/access").status_code == 403

        listing = outsider.get(endpoint)

        assert listing.status_code == 200
        assert listing.json() == {"organizations": []}


def test_organization_invitation_lifecycle(auth_stack, monkeypatch):
    client, owner, config = auth_stack

    endpoint = "/api/v1/auth/organizations"
    admin_email = account(client)

    verification = latest_token(owner, config, admin_email, "verify")

    assert (
        post(
            client,
            "verify-email",
            {"token": verification, "password": PASSWORD},
        ).status_code
        == 200
    )

    login = post(
        client,
        "login",
        {"email": admin_email, "password": PASSWORD},
    )
    assert login.status_code == 200
    csrf = login.json()["csrf_token"]

    # Establish MFA using the existing tested enrollment workflow.

    # Establish MFA using the existing tested enrollment workflow.
    start = post(
        client,
        "mfa-start",
        {"password": PASSWORD},
        csrf,
    )

    assert start.status_code == 200, start.text

    seed = base64.b32decode(start.json()["secret"])
    clock = [int(time.time() // 30) * 30]

    monkeypatch.setattr(
        mfa,
        "time",
        SimpleNamespace(time=lambda: clock[0]),
    )

    confirmed = post(
        client,
        "mfa-confirm",
        {
            "password": PASSWORD,
            "code": mfa.hotp(seed, clock[0] // 30),
        },
        csrf,
    )

    assert confirmed.status_code == 200, confirmed.text

    clock[0] += 30

    login = post(
        client,
        "login",
        {
            "email": admin_email,
            "password": PASSWORD,
            "second_factor": mfa.hotp(seed, clock[0] // 30),
        },
    )

    assert login.status_code == 200, login.text

    csrf = login.json()["csrf_token"]

    headers = {
        **HEADERS,
        "x-csrf-token": csrf,
    }

    created = client.post(
        endpoint,
        json={"slug": f"invite-{uuid4().hex}"},
        headers=headers,
    )
    assert created.status_code == 201

    tenant = created.json()["id"]
    invitations = f"{endpoint}/{tenant}/invitations"
    acceptance = f"{endpoint}/invitations/accept"

    with TestClient(
        create_app(config),
        base_url="http://localhost",
        client=(str(uuid4()), 50000),
    ) as recipient:
        email = account(recipient)

        verification = latest_token(owner, config, email, "verify")

        assert (
            post(
                recipient,
                "verify-email",
                {
                    "token": verification,
                    "password": PASSWORD,
                },
            ).status_code
            == 200
        )

        recipient_login = post(
            recipient,
            "login",
            {"email": email, "password": PASSWORD},
        )
        assert recipient_login.status_code == 200

        recipient_headers = {
            **HEADERS,
            "x-csrf-token": recipient_login.json()["csrf_token"],
        }

        payload = {
            "email": email,
            "role_name": "SOC L1 Analyst",
        }

        # Outsiders cannot issue organization invitations.
        assert (
            recipient.post(
                invitations,
                json={
                    "email": f"{uuid4()}@example.invalid",
                    "role_name": "SOC L1 Analyst",
                },
                headers=recipient_headers,
            ).status_code
            == 403
        )

        # Administrator roles cannot be assigned through invitations.
        assert (
            client.post(
                invitations,
                json={
                    "email": email,
                    "role_name": "Organization Administrator",
                },
                headers=headers,
            ).status_code
            == 403
        )

        # Invitation creation requires CSRF protection.
        assert (
            client.post(
                invitations,
                json=payload,
                headers=HEADERS,
            ).status_code
            == 403
        )

        invitation = client.post(
            invitations,
            json=payload,
            headers=headers,
        )
        assert invitation.status_code == 201
        invitation_id = invitation.json()["id"]

        # A pending invitation cannot be duplicated.
        duplicate = client.post(
            invitations,
            json=payload,
            headers=headers,
        )
        assert duplicate.status_code == 409, duplicate.text

        # An unrelated tenant cannot be used to revoke an invitation.
        foreign_tenant = uuid4()

        cross_tenant = client.delete(
            f"{endpoint}/{foreign_tenant}/invitations/{invitation_id}",
            headers=headers,
        )
        assert cross_tenant.status_code == 403

        # Outsiders cannot invite another user into an organization.
        assert (
            recipient.post(
                invitations,
                json={
                    "email": f"{uuid4()}@example.invalid",
                    "role_name": "SOC L1 Analyst",
                },
                headers=recipient_headers,
            ).status_code
            == 403
        )

        assert "token" not in invitation.json()

        raw = latest_token(owner, config, email, "organization_invite")

        # The administrator cannot accept another recipient's token.
        assert (
            client.post(
                acceptance,
                json={"token": raw},
                headers=headers,
            ).status_code
            == 403
        )

        # No membership exists before acceptance.
        assert recipient.get(f"{endpoint}/{tenant}/access").status_code == 403

        # Verify revocation.
        assert (
            client.delete(
                f"{invitations}/{invitation_id}",
                headers=headers,
            ).status_code
            == 200
        )

        assert (
            recipient.post(
                acceptance,
                json={"token": raw},
                headers=recipient_headers,
            ).status_code
            == 403
        )

        # Create an invitation that will be expired by the test.
        expiring = client.post(
            invitations,
            json=payload,
            headers=headers,
        )
        assert expiring.status_code == 201, expiring.text

        expired_id = expiring.json()["id"]

        expired_token = latest_token(owner, config, email, "organization_invite")

        with owner.begin() as db:
            db.execute(
                text("""
                    SELECT set_config(
                        'noctyrax.tenant_id', :tenant, true
                    )
                """),
                {"tenant": tenant},
            )

            db.execute(
                text("""
                    UPDATE noctyrax.organization_invitations
                    SET created_at = now() - interval '25 hours',
                        expires_at = now() - interval '1 hour'
                    WHERE tenant_id = :tenant
                        AND id = :invitation
                """),
                {
                    "tenant": tenant,
                    "invitation": expired_id,
                },
            )

        # Expired tokens cannot activate membership.
        expired = recipient.post(
            acceptance,
            json={"token": expired_token},
            headers=recipient_headers,
        )

        assert expired.status_code == 403

        # Reissue after revocation.
        invitation = client.post(
            invitations,
            json=payload,
            headers=headers,
        )
        assert invitation.status_code == 201

        raw = latest_token(owner, config, email, "organization_invite")

        accepted = recipient.post(
            acceptance,
            json={"token": raw},
            headers=recipient_headers,
        )
        assert accepted.status_code == 200
        assert accepted.json()["organization_id"] == tenant

        # Replay must fail.
        assert (
            recipient.post(
                acceptance,
                json={"token": raw},
                headers=recipient_headers,
            ).status_code
            == 403
        )

        access = recipient.get(f"{endpoint}/{tenant}/access")
        assert access.status_code == 200

        assert set(access.json()["permissions"]) == set(ROLE_TEMPLATES["SOC L1 Analyst"])

        assert access.json()["privileged"] is False

        listing = recipient.get(endpoint)
        assert listing.status_code == 200

        assert any(
            organization["organization_id"] == tenant
            for organization in listing.json()["organizations"]
        )

    # Verify persisted database state independently of API responses.
    with owner.begin() as db:
        db.execute(
            text("""
                SELECT set_config(
                    'noctyrax.tenant_id',
                    :tenant,
                    true
                )
            """),
            {"tenant": tenant},
        )

        membership_count = db.scalar(
            text("""
                SELECT count(*)
                FROM noctyrax.memberships AS m
                JOIN noctyrax.users AS u
                    ON u.id = m.user_id
                WHERE m.tenant_id = :tenant
                    AND u.email = :email
                    AND m.status = 'active'
            """),
            {"tenant": tenant, "email": email},
        )

        assert membership_count == 1

        assigned_roles = db.scalars(
            text("""
                SELECT r.name
                FROM noctyrax.member_roles AS mr
                JOIN noctyrax.memberships AS m
                    ON m.tenant_id = mr.tenant_id
                    AND m.id = mr.membership_id
                JOIN noctyrax.roles AS r
                    ON r.tenant_id = mr.tenant_id
                    AND r.id = mr.role_id
                JOIN noctyrax.users AS u
                    ON u.id = m.user_id
                WHERE mr.tenant_id = :tenant
                    AND u.email = :email
            """),
            {"tenant": tenant, "email": email},
        ).all()

        assert assigned_roles == ["SOC L1 Analyst"]

        accepted_count = db.scalar(
            text("""
                SELECT count(*)
                FROM noctyrax.organization_invitations
                WHERE tenant_id = :tenant
                    AND email = :email
                    AND accepted_at IS NOT NULL
                    AND accepted_by IS NOT NULL
            """),
            {"tenant": tenant, "email": email},
        )

        assert accepted_count == 1

        directory_count = db.scalar(
            text("""
                SELECT count(*)
                FROM noctyrax.invitation_directory
                WHERE tenant_id = :tenant
            """),
            {"tenant": tenant},
        )

        assert directory_count == 0

        policy_version = db.scalar(
            text("""
                SELECT policy_version
                FROM noctyrax.organizations
                WHERE id = :tenant
            """),
            {"tenant": tenant},
        )

        assert policy_version == 2

        actions = db.scalars(
            text("""
                SELECT action
                FROM noctyrax.audit_events
                WHERE tenant_id = :tenant
                    AND outcome = 'allowed'
            """),
            {"tenant": tenant},
        ).all()

        assert actions.count("organization.created") == 1
        assert actions.count("invitation.created") == 3
        assert actions.count("invitation.revoked") == 1
        assert actions.count("invitation.accepted") == 1


@pytest.mark.integration
def test_invitation_runtime_privilege_boundary(auth_stack):
    _, _, config = auth_stack

    engine = create_engine(
        config.database_url.get_secret_value(),
        hide_parameters=True,
    )

    statements = [
        "SELECT * FROM noctyrax.organization_invitations",
        "SELECT * FROM noctyrax.invitation_directory",
        "SELECT * FROM noctyrax.membership_directory",
        "DELETE FROM noctyrax.organization_invitations",
        "DELETE FROM noctyrax.invitation_directory",
        "DELETE FROM noctyrax.membership_directory",
        """
        SELECT noctyrax.verified_session_user(
            repeat('a', 43),
            false
        )
        """,
        """
        SELECT noctyrax.require_management_access(
            repeat('a', 43),
            gen_random_uuid(),
            'users.manage'
        )
        """,
    ]

    try:
        for statement in statements:
            with pytest.raises(DBAPIError) as exc, engine.begin() as db:
                db.execute(text(statement))

            assert (
                getattr(
                    exc.value.orig,
                    "sqlstate",
                    None,
                )
                == "42501"
            )

    finally:
        engine.dispose()


@pytest.mark.integration
def test_privileged_invitation_requires_mfa(auth_stack, monkeypatch):
    client, owner, config = auth_stack

    endpoint = "/api/v1/auth/organizations"
    clock = [int(time.time() // 30) * 30]

    monkeypatch.setattr(
        mfa,
        "time",
        SimpleNamespace(time=lambda: clock[0]),
    )

    def verified_account(browser):
        email = account(browser)

        verification = latest_token(owner, config, email, "verify")

        verified = post(
            browser,
            "verify-email",
            {"token": verification, "password": PASSWORD},
        )
        assert verified.status_code == 200

        login = post(
            browser,
            "login",
            {"email": email, "password": PASSWORD},
        )
        assert login.status_code == 200

        return email, login.json()["csrf_token"]

    def enroll_mfa(browser, email, csrf):
        start = post(
            browser,
            "mfa-start",
            {"password": PASSWORD},
            csrf,
        )
        assert start.status_code == 200

        seed = base64.b32decode(start.json()["secret"])

        confirmed = post(
            browser,
            "mfa-confirm",
            {
                "password": PASSWORD,
                "code": mfa.hotp(seed, clock[0] // 30),
            },
            csrf,
        )
        assert confirmed.status_code == 200

        clock[0] += 30

        login = post(
            browser,
            "login",
            {
                "email": email,
                "password": PASSWORD,
                "second_factor": mfa.hotp(seed, clock[0] // 30),
            },
        )
        assert login.status_code == 200

        return login.json()["csrf_token"], seed

    admin_email, csrf = verified_account(client)
    csrf, _ = enroll_mfa(client, admin_email, csrf)

    created = post(
        client,
        "organizations",
        {"slug": f"privileged-{uuid4().hex}"},
        csrf,
    )
    assert created.status_code == 201

    tenant = created.json()["id"]
    invitations = f"{endpoint}/{tenant}/invitations"
    acceptance = f"{endpoint}/invitations/accept"

    with TestClient(
        create_app(config),
        base_url="http://localhost",
        client=(str(uuid4()), 50000),
    ) as recipient:
        email, recipient_csrf = verified_account(recipient)

        role = "SOC Manager"

        invitation = client.post(
            invitations,
            json={
                "email": email,
                "role_name": role,
            },
            headers={
                **HEADERS,
                "x-csrf-token": csrf,
            },
        )
        assert invitation.status_code == 201

        raw = latest_token(owner, config, email, "organization_invite")

        # Password-only acceptance must fail.
        denied = recipient.post(
            acceptance,
            json={"token": raw},
            headers={
                **HEADERS,
                "x-csrf-token": recipient_csrf,
            },
        )
        assert denied.status_code == 403

        assert recipient.get(f"{endpoint}/{tenant}/access").status_code == 403

        # Complete MFA and retry the same invitation.
        recipient_csrf, seed = enroll_mfa(recipient, email, recipient_csrf)

        accepted = recipient.post(
            acceptance,
            json={"token": raw},
            headers={
                **HEADERS,
                "x-csrf-token": recipient_csrf,
            },
        )
        assert accepted.status_code == 200
        assert accepted.json()["organization_id"] == tenant

        access = recipient.get(f"{endpoint}/{tenant}/access")

        assert access.status_code == 200

        permissions = access.json()

        assert permissions["privileged"] is True
        assert permissions["mfa_enrolled"] is True
        assert permissions["factor_level"] == "mfa"

        assert set(permissions["permissions"]) == set(ROLE_TEMPLATES[role])

        # Verify persistent mandatory MFA policy.
        with owner.begin() as db:
            required = db.scalar(
                text("""
                    SELECT mfa_required
                    FROM noctyrax.users
                    WHERE email = :email
                """),
                {"email": email},
            )

            assert required is True

        # Mandatory MFA cannot be disabled.
        clock[0] += 30

        disabled = post(
            recipient,
            "mfa-disable",
            {
                "password": PASSWORD,
                "code": mfa.hotp(seed, clock[0] // 30),
            },
            recipient_csrf,
        )

        assert disabled.status_code == 403

        # Privileged access remains intact.
        access = recipient.get(f"{endpoint}/{tenant}/access")

        assert access.status_code == 200
        assert access.json()["mfa_enrolled"] is True


@pytest.mark.integration
def test_invitation_transaction_security(auth_stack, monkeypatch):
    client, owner, config = auth_stack

    endpoint = "/api/v1/auth/organizations"
    clock = [int(time.time() // 30) * 30]

    monkeypatch.setattr(
        mfa,
        "time",
        SimpleNamespace(time=lambda: clock[0]),
    )

    def verified_account(browser):
        email = account(browser)

        verification = latest_token(owner, config, email, "verify")

        assert (
            post(
                browser,
                "verify-email",
                {"token": verification, "password": PASSWORD},
            ).status_code
            == 200
        )

        login = post(
            browser,
            "login",
            {"email": email, "password": PASSWORD},
        )
        assert login.status_code == 200

        return email, login.json()["csrf_token"]

    admin_email, csrf = verified_account(client)

    start = post(
        client,
        "mfa-start",
        {"password": PASSWORD},
        csrf,
    )
    assert start.status_code == 200

    seed = base64.b32decode(start.json()["secret"])

    assert (
        post(
            client,
            "mfa-confirm",
            {
                "password": PASSWORD,
                "code": mfa.hotp(seed, clock[0] // 30),
            },
            csrf,
        ).status_code
        == 200
    )

    clock[0] += 30

    login = post(
        client,
        "login",
        {
            "email": admin_email,
            "password": PASSWORD,
            "second_factor": mfa.hotp(seed, clock[0] // 30),
        },
    )
    assert login.status_code == 200

    csrf = login.json()["csrf_token"]

    created = post(
        client,
        "organizations",
        {"slug": f"transaction-{uuid4().hex}"},
        csrf,
    )
    assert created.status_code == 201

    tenant = created.json()["id"]
    invitations = f"{endpoint}/{tenant}/invitations"
    acceptance = f"{endpoint}/invitations/accept"

    def scope(db):
        db.execute(
            text("""
                SELECT set_config(
                    'noctyrax.tenant_id', :tenant, true
                )
            """),
            {"tenant": tenant},
        )

    with TestClient(
        create_app(config),
        base_url="http://localhost",
        client=(str(uuid4()), 50000),
    ) as recipient:
        email, recipient_csrf = verified_account(recipient)

        invitation = client.post(
            invitations,
            json={
                "email": email,
                "role_name": "SOC L1 Analyst",
            },
            headers={
                **HEADERS,
                "x-csrf-token": csrf,
            },
        )
        assert invitation.status_code == 201

        invitation_id = invitation.json()["id"]

        raw = latest_token(owner, config, email, "organization_invite")

        recipient_headers = {
            **HEADERS,
            "x-csrf-token": recipient_csrf,
        }

        def assert_pending():
            with owner.begin() as db:
                scope(db)

                pending = db.scalar(
                    text("""
                        SELECT accepted_at IS NULL
                            AND revoked_at IS NULL
                        FROM noctyrax.organization_invitations
                        WHERE tenant_id = :tenant
                            AND id = :invitation
                    """),
                    {
                        "tenant": tenant,
                        "invitation": invitation_id,
                    },
                )
                assert pending is True

                members = db.scalar(
                    text("""
                        SELECT count(*)
                        FROM noctyrax.memberships AS m
                        JOIN noctyrax.users AS u
                            ON u.id = m.user_id
                        WHERE m.tenant_id = :tenant
                            AND u.email = :email
                    """),
                    {"tenant": tenant, "email": email},
                )
                assert members == 0

                directory = db.scalar(
                    text("""
                        SELECT count(*)
                        FROM noctyrax.invitation_directory
                        WHERE tenant_id = :tenant
                            AND invitation_id = :invitation
                    """),
                    {
                        "tenant": tenant,
                        "invitation": invitation_id,
                    },
                )
                assert directory == 1

                version = db.scalar(
                    text("""
                        SELECT policy_version
                        FROM noctyrax.organizations
                        WHERE id = :tenant
                    """),
                    {"tenant": tenant},
                )
                assert version == 1

                accepted_events = db.scalar(
                    text("""
                        SELECT count(*)
                        FROM noctyrax.audit_events
                        WHERE tenant_id = :tenant
                            AND action = 'invitation.accepted'
                    """),
                    {"tenant": tenant},
                )
                assert accepted_events == 0

        # Remove the issuer's active membership.
        with owner.begin() as db:
            scope(db)

            issuer = db.scalar(
                text("""
                    SELECT invited_by
                    FROM noctyrax.organization_invitations
                    WHERE tenant_id = :tenant
                        AND id = :invitation
                """),
                {
                    "tenant": tenant,
                    "invitation": invitation_id,
                },
            )

            db.execute(
                text("""
                    UPDATE noctyrax.memberships
                    SET status = 'suspended'
                    WHERE tenant_id = :tenant
                        AND id = :issuer
                """),
                {"tenant": tenant, "issuer": issuer},
            )

        denied = recipient.post(
            acceptance,
            json={"token": raw},
            headers=recipient_headers,
        )
        assert denied.status_code == 403

        assert_pending()

        # Restore issuer authority in the disposable database.
        with owner.begin() as db:
            scope(db)

            db.execute(
                text("""
                    UPDATE noctyrax.memberships
                    SET status = 'active'
                    WHERE tenant_id = :tenant
                        AND id = :issuer
                """),
                {"tenant": tenant, "issuer": issuer},
            )

        # Execute successful acceptance inside a transaction,
        # then explicitly roll back every resulting mutation.
        engine = create_engine(
            config.database_url.get_secret_value(),
            hide_parameters=True,
        )

        try:
            session_token = recipient.cookies.get("noctyrax_local")
            assert session_token is not None

            with engine.connect() as db:
                transaction = db.begin()

                try:
                    result = db.scalar(
                        text("""
                            SELECT noctyrax
                            .accept_organization_invitation(
                                :session_token,
                                :invitation_token,
                                :request_id
                            )
                        """),
                        {
                            "session_token": session_token,
                            "invitation_token": raw,
                            "request_id": uuid4(),
                        },
                    )

                    assert str(result) == tenant

                finally:
                    transaction.rollback()

        finally:
            engine.dispose()

        assert_pending()

        # Two independent clients submit the same invitation.
        with TestClient(
            create_app(config),
            base_url="http://localhost",
            client=(str(uuid4()), 50000),
        ) as second:
            second_login = post(
                second,
                "login",
                {"email": email, "password": PASSWORD},
            )
            assert second_login.status_code == 200

            second_headers = {
                **HEADERS,
                "x-csrf-token": (second_login.json()["csrf_token"]),
            }

            def accept(browser, headers):
                return browser.post(
                    acceptance,
                    json={"token": raw},
                    headers=headers,
                ).status_code

            with ThreadPoolExecutor(max_workers=2) as pool:
                first = pool.submit(accept, recipient, recipient_headers)
                other = pool.submit(accept, second, second_headers)

                statuses = sorted([first.result(), other.result()])

            assert statuses == [200, 403]

        # Verify exactly one committed membership and audit event.
        with owner.begin() as db:
            scope(db)

            members = db.scalar(
                text("""
                    SELECT count(*)
                    FROM noctyrax.memberships AS m
                    JOIN noctyrax.users AS u
                        ON u.id = m.user_id
                    WHERE m.tenant_id = :tenant
                        AND u.email = :email
                        AND m.status = 'active'
                """),
                {"tenant": tenant, "email": email},
            )
            assert members == 1

            accepted = db.scalar(
                text("""
                    SELECT accepted_at IS NOT NULL
                        AND accepted_by IS NOT NULL
                    FROM noctyrax.organization_invitations
                    WHERE tenant_id = :tenant
                        AND id = :invitation
                """),
                {
                    "tenant": tenant,
                    "invitation": invitation_id,
                },
            )
            assert accepted is True

            directory = db.scalar(
                text("""
                    SELECT count(*)
                    FROM noctyrax.invitation_directory
                    WHERE tenant_id = :tenant
                        AND invitation_id = :invitation
                """),
                {
                    "tenant": tenant,
                    "invitation": invitation_id,
                },
            )
            assert directory == 0

            events = db.scalar(
                text("""
                    SELECT count(*)
                    FROM noctyrax.audit_events
                    WHERE tenant_id = :tenant
                        AND action = 'invitation.accepted'
                        AND outcome = 'allowed'
                """),
                {"tenant": tenant},
            )
            assert events == 1

            version = db.scalar(
                text("""
                    SELECT policy_version
                    FROM noctyrax.organizations
                    WHERE id = :tenant
                """),
                {"tenant": tenant},
            )
            assert version == 2


def test_organization_member_management(auth_stack, monkeypatch):
    client, owner, config = auth_stack
    endpoint = "/api/v1/auth/organizations"

    def verified_account(browser):
        email = account(browser)
        verification = latest_token(owner, config, email, "verify")

        response = post(
            browser,
            "verify-email",
            {"token": verification, "password": PASSWORD},
        )
        assert response.status_code == 200, response.text

        response = post(
            browser,
            "login",
            {"email": email, "password": PASSWORD},
        )
        assert response.status_code == 200, response.text

        return email, response.json()["csrf_token"]

    admin_email, csrf = verified_account(client)

    start = post(
        client,
        "mfa-start",
        {"password": PASSWORD},
        csrf,
    )
    assert start.status_code == 200, start.text

    seed = base64.b32decode(start.json()["secret"])
    clock = [int(time.time() // 30) * 30]

    monkeypatch.setattr(
        mfa,
        "time",
        SimpleNamespace(time=lambda: clock[0]),
    )

    confirmed = post(
        client,
        "mfa-confirm",
        {
            "password": PASSWORD,
            "code": mfa.hotp(seed, clock[0] // 30),
        },
        csrf,
    )
    assert confirmed.status_code == 200, confirmed.text

    clock[0] += 30

    login = post(
        client,
        "login",
        {
            "email": admin_email,
            "password": PASSWORD,
            "second_factor": mfa.hotp(seed, clock[0] // 30),
        },
    )
    assert login.status_code == 200, login.text

    headers = {
        **HEADERS,
        "x-csrf-token": login.json()["csrf_token"],
    }

    created = client.post(
        endpoint,
        json={"slug": f"members-{uuid4().hex}"},
        headers=headers,
    )
    assert created.status_code == 201, created.text

    tenant = created.json()["id"]
    members_url = f"{endpoint}/{tenant}/members"
    access_url = f"{endpoint}/{tenant}/access"

    initial = client.get(members_url)
    assert initial.status_code == 200, initial.text
    assert len(initial.json()["members"]) == 1

    administrator = initial.json()["members"][0]

    assert administrator["email"] == admin_email
    assert administrator["roles"] == ["Organization Administrator"]
    assert administrator["mfa_enrolled"] is True

    admin_id = administrator["membership_id"]

    with TestClient(
        create_app(config),
        base_url="http://localhost",
        client=(str(uuid4()), 50000),
    ) as recipient:
        email, recipient_csrf = verified_account(recipient)

        recipient_headers = {
            **HEADERS,
            "x-csrf-token": recipient_csrf,
        }

        # Outsiders cannot inspect the member directory.
        assert recipient.get(members_url).status_code == 403

        invitation = client.post(
            f"{endpoint}/{tenant}/invitations",
            json={
                "email": email,
                "role_name": "SOC L1 Analyst",
            },
            headers=headers,
        )
        assert invitation.status_code == 201, invitation.text

        raw = latest_token(owner, config, email, "organization_invite")

        accepted = recipient.post(
            f"{endpoint}/invitations/accept",
            json={"token": raw},
            headers=recipient_headers,
        )
        assert accepted.status_code == 200, accepted.text

        listing = client.get(members_url)
        assert listing.status_code == 200, listing.text

        members = listing.json()["members"]
        assert len(members) == 2

        target = next(member for member in members if member["email"] == email)

        member_id = target["membership_id"]

        assert target["membership_status"] == "active"
        assert target["roles"] == ["SOC L1 Analyst"]
        assert target["mfa_enrolled"] is False

        status_url = f"{members_url}/{member_id}/status"
        role_url = f"{members_url}/{member_id}/roles"

        # Pagination validation.
        assert (
            len(
                client.get(
                    members_url,
                    params={"limit": 1},
                ).json()["members"]
            )
            == 1
        )

        assert (
            client.get(
                members_url,
                params={"limit": 101},
            ).status_code
            == 422
        )

        # Ordinary analysts cannot list members.
        assert recipient.get(members_url).status_code == 403

        # Unrelated organizations cannot be inspected.
        assert client.get(f"{endpoint}/{uuid4()}/members").status_code == 403

        # Mutations require CSRF.
        assert (
            client.patch(
                status_url,
                json={"status": "suspended"},
                headers=HEADERS,
            ).status_code
            == 403
        )

        # Ordinary members cannot change their own roles.
        assert (
            recipient.patch(
                role_url,
                json={
                    "role_name": "SOC L2 Analyst",
                    "assign": True,
                },
                headers=recipient_headers,
            ).status_code
            == 403
        )

        # Administrators cannot suspend themselves.
        assert (
            client.patch(
                f"{members_url}/{admin_id}/status",
                json={"status": "suspended"},
                headers=headers,
            ).status_code
            == 403
        )

        # Suspend the analyst.
        suspended = client.patch(
            status_url,
            json={"status": "suspended"},
            headers=headers,
        )
        assert suspended.status_code == 200, suspended.text
        assert suspended.json()["changed"] is True

        # Existing sessions must lose organization access.
        assert recipient.get(access_url).status_code == 403

        directory = recipient.get(endpoint)
        assert directory.status_code == 200
        assert not any(
            item["organization_id"] == tenant for item in directory.json()["organizations"]
        )

        # Reactivate without recreating the membership.
        reactivated = client.patch(
            status_url,
            json={"status": "active"},
            headers=headers,
        )
        assert reactivated.status_code == 200, reactivated.text
        assert reactivated.json()["changed"] is True

        assert recipient.get(access_url).status_code == 200

        # Repeated status changes are idempotent.
        repeated = client.patch(
            status_url,
            json={"status": "active"},
            headers=headers,
        )
        assert repeated.status_code == 200, repeated.text
        assert repeated.json()["changed"] is False

        # Administrator roles cannot be delegated.
        denied = client.patch(
            role_url,
            json={
                "role_name": "Organization Administrator",
                "assign": True,
            },
            headers=headers,
        )
        assert denied.status_code == 403

        # Privileged roles require target MFA enrollment.
        denied = client.patch(
            role_url,
            json={
                "role_name": "SOC Manager",
                "assign": True,
            },
            headers=headers,
        )
        assert denied.status_code == 403

        # Assign an additional nonprivileged role.
        assigned = client.patch(
            role_url,
            json={
                "role_name": "SOC L2 Analyst",
                "assign": True,
            },
            headers=headers,
        )
        assert assigned.status_code == 200, assigned.text
        assert assigned.json()["changed"] is True

        access = recipient.get(access_url)
        assert access.status_code == 200, access.text

        expected = ROLE_TEMPLATES["SOC L1 Analyst"] | ROLE_TEMPLATES["SOC L2 Analyst"]

        assert set(access.json()["permissions"]) == expected

        # Repeated assignment must not create duplicate grants.
        duplicate = client.patch(
            role_url,
            json={
                "role_name": "SOC L2 Analyst",
                "assign": True,
            },
            headers=headers,
        )
        assert duplicate.status_code == 200, duplicate.text
        assert duplicate.json()["changed"] is False

        # Remove the original L1 role.
        removed = client.patch(
            role_url,
            json={
                "role_name": "SOC L1 Analyst",
                "assign": False,
            },
            headers=headers,
        )
        assert removed.status_code == 200, removed.text
        assert removed.json()["changed"] is True

        access = recipient.get(access_url)
        assert access.status_code == 200, access.text

        assert set(access.json()["permissions"]) == set(ROLE_TEMPLATES["SOC L2 Analyst"])

    # Independently verify persisted database state.
    with owner.begin() as db:
        db.execute(
            text("""
                SELECT set_config(
                    'noctyrax.tenant_id', :tenant, true
                )
            """),
            {"tenant": tenant},
        )

        status = db.scalar(
            text("""
                SELECT status
                FROM noctyrax.memberships
                WHERE tenant_id = :tenant
                    AND id = :member
            """),
            {"tenant": tenant, "member": member_id},
        )

        assert status == "active"

        roles = db.scalars(
            text("""
                SELECT r.name
                FROM noctyrax.member_roles AS mr
                JOIN noctyrax.roles AS r
                    ON r.tenant_id = mr.tenant_id
                    AND r.id = mr.role_id
                WHERE mr.tenant_id = :tenant
                    AND mr.membership_id = :member
            """),
            {"tenant": tenant, "member": member_id},
        ).all()

        assert roles == ["SOC L2 Analyst"]

        policy_version = db.scalar(
            text("""
                SELECT policy_version
                FROM noctyrax.organizations
                WHERE id = :tenant
            """),
            {"tenant": tenant},
        )

        assert policy_version == 6

        actions = db.scalars(
            text("""
                SELECT action
                FROM noctyrax.audit_events
                WHERE tenant_id = :tenant
                    AND outcome = 'allowed'
            """),
            {"tenant": tenant},
        ).all()

        assert actions.count("membership.suspended") == 1
        assert actions.count("membership.reactivated") == 1
        assert actions.count("membership.role_assigned") == 1
        assert actions.count("membership.role_removed") == 1


def test_privileged_role_management_security(auth_stack, monkeypatch):
    client, owner, config = auth_stack
    endpoint = "/api/v1/auth/organizations"
    clock = [int(time.time() // 30) * 30]

    monkeypatch.setattr(
        mfa,
        "time",
        SimpleNamespace(time=lambda: clock[0]),
    )

    def verified_account(browser):
        email = account(browser)
        verification = latest_token(owner, config, email, "verify")

        verified = post(
            browser,
            "verify-email",
            {"token": verification, "password": PASSWORD},
        )
        assert verified.status_code == 200, verified.text

        login = post(
            browser,
            "login",
            {"email": email, "password": PASSWORD},
        )
        assert login.status_code == 200, login.text

        return email, login.json()["csrf_token"]

    def enroll_mfa(browser, email, csrf):
        start = post(
            browser,
            "mfa-start",
            {"password": PASSWORD},
            csrf,
        )
        assert start.status_code == 200, start.text

        seed = base64.b32decode(start.json()["secret"])

        confirmed = post(
            browser,
            "mfa-confirm",
            {
                "password": PASSWORD,
                "code": mfa.hotp(seed, clock[0] // 30),
            },
            csrf,
        )
        assert confirmed.status_code == 200, confirmed.text

        clock[0] += 30

        login = post(
            browser,
            "login",
            {
                "email": email,
                "password": PASSWORD,
                "second_factor": mfa.hotp(seed, clock[0] // 30),
            },
        )
        assert login.status_code == 200, login.text

        return login.json()["csrf_token"], seed

    admin_email, csrf = verified_account(client)
    csrf, _ = enroll_mfa(client, admin_email, csrf)

    headers = {
        **HEADERS,
        "x-csrf-token": csrf,
    }

    created = post(
        client,
        "organizations",
        {"slug": f"role-security-{uuid4().hex}"},
        csrf,
    )
    assert created.status_code == 201, created.text

    tenant = created.json()["id"]
    members_url = f"{endpoint}/{tenant}/members"
    access_url = f"{endpoint}/{tenant}/access"

    with TestClient(
        create_app(config),
        base_url="http://localhost",
        client=(str(uuid4()), 50000),
    ) as recipient:
        email, recipient_csrf = verified_account(recipient)

        invitation = client.post(
            f"{endpoint}/{tenant}/invitations",
            json={
                "email": email,
                "role_name": "SOC L1 Analyst",
            },
            headers=headers,
        )
        assert invitation.status_code == 201, invitation.text

        raw = latest_token(owner, config, email, "organization_invite")

        accepted = recipient.post(
            f"{endpoint}/invitations/accept",
            json={"token": raw},
            headers={
                **HEADERS,
                "x-csrf-token": recipient_csrf,
            },
        )
        assert accepted.status_code == 200, accepted.text

        recipient_csrf, seed = enroll_mfa(recipient, email, recipient_csrf)

        listing = client.get(members_url)
        assert listing.status_code == 200, listing.text

        target = next(member for member in listing.json()["members"] if member["email"] == email)

        member_id = target["membership_id"]
        user_id = target["user_id"]

        role_url = f"{members_url}/{member_id}/roles"

        payload = {
            "role_name": "SOC Manager",
            "assign": True,
        }

        def scope(db):
            db.execute(
                text("""
                    SELECT set_config(
                        'noctyrax.tenant_id', :tenant, true
                    )
                """),
                {"tenant": tenant},
            )

        def assert_original_state():
            with owner.begin() as db:
                scope(db)

                roles = db.scalars(
                    text("""
                        SELECT r.name
                        FROM noctyrax.member_roles AS mr
                        JOIN noctyrax.roles AS r
                            ON r.tenant_id = mr.tenant_id
                            AND r.id = mr.role_id
                        WHERE mr.tenant_id = :tenant
                            AND mr.membership_id = :member
                    """),
                    {
                        "tenant": tenant,
                        "member": member_id,
                    },
                ).all()

                assert roles == ["SOC L1 Analyst"]

                required = db.scalar(
                    text("""
                        SELECT mfa_required
                        FROM noctyrax.users
                        WHERE id = :user
                    """),
                    {"user": user_id},
                )
                assert required is False

                version = db.scalar(
                    text("""
                        SELECT policy_version
                        FROM noctyrax.organizations
                        WHERE id = :tenant
                    """),
                    {"tenant": tenant},
                )
                assert version == 2

                audit_count = db.scalar(
                    text("""
                        SELECT count(*)
                        FROM noctyrax.audit_events
                        WHERE tenant_id = :tenant
                            AND action = 'membership.role_assigned'
                    """),
                    {"tenant": tenant},
                )
                assert audit_count == 0

        assert_original_state()

        # Reject role mutations against an unrelated tenant.
        cross_tenant = client.patch(
            f"{endpoint}/{uuid4()}/members/{member_id}/roles",
            json=payload,
            headers=headers,
        )
        assert cross_tenant.status_code == 403

        # Reject role mutations against an unrelated member.
        foreign_member = client.patch(
            f"{members_url}/{uuid4()}/roles",
            json=payload,
            headers=headers,
        )
        assert foreign_member.status_code == 403

        # A concurrent target-account lock must produce
        # a retryable conflict rather than a partial update.
        with owner.begin() as db:
            db.execute(
                text("""
                    SELECT id
                    FROM noctyrax.users
                    WHERE id = :user
                    FOR UPDATE
                """),
                {"user": user_id},
            )

            conflict = client.patch(
                role_url,
                json=payload,
                headers=headers,
            )

            assert conflict.status_code == 409, conflict.text

        assert_original_state()

        runtime = create_engine(
            config.database_url.get_secret_value(),
            hide_parameters=True,
        )

        try:
            # Runtime cannot directly insert role grants.
            with pytest.raises(DBAPIError) as denied, runtime.begin() as db:
                scope(db)

                db.execute(
                    text("""
                            INSERT INTO noctyrax.member_roles (
                                tenant_id,
                                membership_id,
                                role_id
                            )
                            SELECT
                                :tenant,
                                :member,
                                id
                            FROM noctyrax.roles
                            WHERE tenant_id = :tenant
                                AND name = 'SOC Manager'
                        """),
                    {
                        "tenant": tenant,
                        "member": member_id,
                    },
                )

            assert denied.value.orig.sqlstate == "42501"

            # A successful function call followed by rollback
            # must leave all related state unchanged.
            session_token = client.cookies.get("noctyrax_local")
            assert session_token is not None

            with runtime.connect() as db:
                transaction = db.begin()

                try:
                    changed = db.scalar(
                        text("""
                            SELECT noctyrax.change_member_role(
                                :session_token,
                                :tenant,
                                :member,
                                :role,
                                true,
                                :request_id
                            )
                        """),
                        {
                            "session_token": session_token,
                            "tenant": tenant,
                            "member": member_id,
                            "role": "SOC Manager",
                            "request_id": uuid4(),
                        },
                    )

                    assert changed is True

                finally:
                    transaction.rollback()

        finally:
            runtime.dispose()

        assert_original_state()

        # The rolled-back operation must not revoke sessions.
        access = recipient.get(access_url)
        assert access.status_code == 200, access.text
        assert access.json()["privileged"] is False

        # Perform the actual privileged role assignment.
        assigned = client.patch(
            role_url,
            json=payload,
            headers=headers,
        )

        assert assigned.status_code == 200, assigned.text
        assert assigned.json()["changed"] is True

        # Existing sessions must be revoked.
        assert recipient.get(access_url).status_code == 401

        with owner.begin() as db:
            required = db.scalar(
                text("""
                    SELECT mfa_required
                    FROM noctyrax.users
                    WHERE id = :user
                """),
                {"user": user_id},
            )

            assert required is True

            active_sessions = db.scalar(
                text("""
                    SELECT count(*)
                    FROM noctyrax.sessions
                    WHERE user_id = :user
                        AND revoked_at IS NULL
                """),
                {"user": user_id},
            )

            assert active_sessions == 0

        # Reauthenticate with MFA.
        clock[0] += 30

        login = post(
            recipient,
            "login",
            {
                "email": email,
                "password": PASSWORD,
                "second_factor": mfa.hotp(seed, clock[0] // 30),
            },
        )

        assert login.status_code == 200, login.text
        recipient_csrf = login.json()["csrf_token"]

        access = recipient.get(access_url)
        assert access.status_code == 200, access.text

        expected = ROLE_TEMPLATES["SOC L1 Analyst"] | ROLE_TEMPLATES["SOC Manager"]

        assert set(access.json()["permissions"]) == expected
        assert access.json()["privileged"] is True
        assert access.json()["factor_level"] == "mfa"
        assert access.json()["mfa_enrolled"] is True

        # Required MFA cannot be disabled.
        clock[0] += 30

        disabled = post(
            recipient,
            "mfa-disable",
            {
                "password": PASSWORD,
                "code": mfa.hotp(seed, clock[0] // 30),
            },
            recipient_csrf,
        )

        assert disabled.status_code == 403

        # Remove the privileged role.
        removed = client.patch(
            role_url,
            json={
                "role_name": "SOC Manager",
                "assign": False,
            },
            headers=headers,
        )

        assert removed.status_code == 200, removed.text
        assert removed.json()["changed"] is True

        access = recipient.get(access_url)
        assert access.status_code == 200, access.text

        assert access.json()["privileged"] is False
        assert set(access.json()["permissions"]) == set(ROLE_TEMPLATES["SOC L1 Analyst"])

    # Verify final persistent security state.
    with owner.begin() as db:
        scope(db)

        required = db.scalar(
            text("""
                SELECT mfa_required
                FROM noctyrax.users
                WHERE id = :user
            """),
            {"user": user_id},
        )

        assert required is True

        version = db.scalar(
            text("""
                SELECT policy_version
                FROM noctyrax.organizations
                WHERE id = :tenant
            """),
            {"tenant": tenant},
        )

        assert version == 4

        actions = db.scalars(
            text("""
                SELECT action
                FROM noctyrax.audit_events
                WHERE tenant_id = :tenant
                    AND outcome = 'allowed'
            """),
            {"tenant": tenant},
        ).all()

        assert actions.count("membership.role_assigned") == 1
        assert actions.count("membership.role_removed") == 1


def test_organization_management_completion(auth_stack, monkeypatch):
    client, owner, config = auth_stack
    endpoint = "/api/v1/auth/organizations"
    clock = [int(time.time() // 30) * 30]

    monkeypatch.setattr(
        mfa,
        "time",
        SimpleNamespace(time=lambda: clock[0]),
    )

    def verified_account(browser):
        email = account(browser)

        verified = post(
            browser,
            "verify-email",
            {
                "token": latest_token(owner, config, email, "verify"),
                "password": PASSWORD,
            },
        )
        assert verified.status_code == 200, verified.text

        login = post(
            browser,
            "login",
            {"email": email, "password": PASSWORD},
        )
        assert login.status_code == 200, login.text

        return email, login.json()["csrf_token"]

    admin_email, csrf = verified_account(client)

    start = post(
        client,
        "mfa-start",
        {"password": PASSWORD},
        csrf,
    )
    assert start.status_code == 200, start.text

    seed = base64.b32decode(start.json()["secret"])

    confirmed = post(
        client,
        "mfa-confirm",
        {
            "password": PASSWORD,
            "code": mfa.hotp(seed, clock[0] // 30),
        },
        csrf,
    )
    assert confirmed.status_code == 200, confirmed.text

    clock[0] += 30

    login = post(
        client,
        "login",
        {
            "email": admin_email,
            "password": PASSWORD,
            "second_factor": mfa.hotp(seed, clock[0] // 30),
        },
    )
    assert login.status_code == 200, login.text

    csrf = login.json()["csrf_token"]

    headers = {
        **HEADERS,
        "x-csrf-token": csrf,
    }

    created = post(
        client,
        "organizations",
        {"slug": f"management-{uuid4().hex}"},
        csrf,
    )
    assert created.status_code == 201, created.text

    tenant = created.json()["id"]

    members_url = f"{endpoint}/{tenant}/members"
    teams_url = f"{endpoint}/{tenant}/teams"
    invitations_url = f"{endpoint}/{tenant}/invitations"
    access_url = f"{endpoint}/{tenant}/access"

    initial = client.get(members_url)
    assert initial.status_code == 200, initial.text

    admin_id = initial.json()["members"][0]["membership_id"]

    assert client.get(teams_url).json()["teams"] == []
    assert client.get(invitations_url).json()["invitations"] == []

    with TestClient(
        create_app(config),
        base_url="http://localhost",
        client=(str(uuid4()), 50000),
    ) as recipient:
        email, recipient_csrf = verified_account(recipient)

        recipient_headers = {
            **HEADERS,
            "x-csrf-token": recipient_csrf,
        }

        assert recipient.get(teams_url).status_code == 403
        assert recipient.get(invitations_url).status_code == 403

        invitation = client.post(
            invitations_url,
            json={
                "email": email,
                "role_name": "SOC L1 Analyst",
            },
            headers=headers,
        )
        assert invitation.status_code == 201, invitation.text

        invitation_id = invitation.json()["id"]

        listing = client.get(invitations_url)
        assert listing.status_code == 200, listing.text

        item = listing.json()["invitations"][0]

        assert item["invitation_id"] == invitation_id
        assert item["email"] == email
        assert item["status"] == "pending"
        assert item["role_name"] == "SOC L1 Analyst"
        assert "token" not in item
        assert "token_digest" not in item

        raw = latest_token(owner, config, email, "organization_invite")

        accepted = recipient.post(
            f"{endpoint}/invitations/accept",
            json={"token": raw},
            headers=recipient_headers,
        )
        assert accepted.status_code == 200, accepted.text

        listing = client.get(invitations_url)
        assert listing.status_code == 200, listing.text
        assert listing.json()["invitations"][0]["status"] == "accepted"

        members = client.get(members_url).json()["members"]

        member = next(item for item in members if item["email"] == email)

        member_id = member["membership_id"]
        member_url = f"{members_url}/{member_id}"
        status_url = f"{member_url}/status"

        # Create a team.
        team = client.post(
            teams_url,
            json={"name": "SOC Operations"},
            headers=headers,
        )
        assert team.status_code == 201, team.text

        team_id = team.json()["team_id"]
        team_url = f"{teams_url}/{team_id}"
        assignment_url = f"{team_url}/members/{member_id}"

        # Reject duplicate names.
        duplicate = client.post(
            teams_url,
            json={"name": "SOC Operations"},
            headers=headers,
        )
        assert duplicate.status_code == 409

        # Rename the team.
        renamed = client.patch(
            team_url,
            json={"name": "Incident Operations"},
            headers=headers,
        )
        assert renamed.status_code == 200, renamed.text
        assert renamed.json()["changed"] is True

        # Ordinary members cannot manage teams.
        assert (
            recipient.put(
                assignment_url,
                headers=recipient_headers,
            ).status_code
            == 403
        )

        # Team membership mutations require CSRF.
        assert (
            client.put(
                assignment_url,
                headers=HEADERS,
            ).status_code
            == 403
        )

        # Add a member.
        added = client.put(
            assignment_url,
            headers=headers,
        )
        assert added.status_code == 200, added.text
        assert added.json()["changed"] is True

        repeated = client.put(
            assignment_url,
            headers=headers,
        )
        assert repeated.status_code == 200, repeated.text
        assert repeated.json()["changed"] is False

        listing = client.get(teams_url)
        assert listing.status_code == 200, listing.text

        item = listing.json()["teams"][0]

        assert item["name"] == "Incident Operations"
        assert item["member_count"] == 1
        assert item["membership_ids"] == [member_id]

        details_url = f"{team_url}/details"
        details = {"description": "Synthetic incident operations", "lead_id": member_id}
        assert client.patch(details_url, json=details, headers=HEADERS).status_code == 403
        assert (
            recipient.patch(details_url, json=details, headers=recipient_headers).status_code == 403
        )
        assert (
            client.patch(
                details_url, json={**details, "lead_id": str(uuid4())}, headers=headers
            ).status_code
            == 403
        )
        result = client.patch(details_url, json=details, headers=headers)
        assert result.status_code == 200, result.text
        assert result.json()["changed"] is True
        assert client.patch(details_url, json=details, headers=headers).json()["changed"] is False
        item = client.get(teams_url).json()["teams"][0]
        assert item["description"] == details["description"]
        assert item["lead_id"] == member_id
        candidate_url = f"{endpoint}/{tenant}/team-candidates"
        candidates = client.get(candidate_url, params={"limit": 1})
        assert candidates.status_code == 200, candidates.text
        assert len(candidates.json()["candidates"]) == 1
        assert set(candidates.json()["candidates"][0]) == {"membership_id", "display_name", "email"}
        assert recipient.get(candidate_url).status_code == 403
        assert client.get(candidate_url, params={"limit": 101}).status_code == 422

        # Teams must not grant additional permissions.
        access = recipient.get(access_url)
        assert access.status_code == 200, access.text

        assert set(access.json()["permissions"]) == set(ROLE_TEMPLATES["SOC L1 Analyst"])

        # Remove the team association.
        detached = client.delete(
            assignment_url,
            headers=headers,
        )
        assert detached.status_code == 200, detached.text
        assert detached.json()["changed"] is True

        assert client.get(teams_url).json()["teams"][0]["lead_id"] is None
        assert client.patch(details_url, json=details, headers=headers).status_code == 403

        # Suspended members cannot be added.
        suspended = client.patch(
            status_url,
            json={"status": "suspended"},
            headers=headers,
        )
        assert suspended.status_code == 200, suspended.text

        denied = client.put(
            assignment_url,
            headers=headers,
        )
        assert denied.status_code == 403

        # Reactivation must fail safely during account lock contention.
        with owner.begin() as db:
            db.execute(
                text("""
                    SELECT id
                    FROM noctyrax.users
                    WHERE id = :user
                    FOR UPDATE
                """),
                {"user": member["user_id"]},
            )

            conflict = client.patch(
                status_url,
                json={"status": "active"},
                headers=headers,
            )
            assert conflict.status_code == 409, conflict.text

        reactivated = client.patch(
            status_url,
            json={"status": "active"},
            headers=headers,
        )
        assert reactivated.status_code == 200, reactivated.text

        added = client.put(
            assignment_url,
            headers=headers,
        )
        assert added.status_code == 200, added.text

        # Administrators cannot remove themselves.
        assert (
            client.delete(
                f"{members_url}/{admin_id}",
                headers=headers,
            ).status_code
            == 403
        )

        # Ordinary members cannot remove memberships.
        assert (
            recipient.delete(
                member_url,
                headers=recipient_headers,
            ).status_code
            == 403
        )

        # Permanently remove the member.
        removed = client.delete(
            member_url,
            headers=headers,
        )
        assert removed.status_code == 200, removed.text
        assert removed.json()["changed"] is True
        assert removed.json()["status"] == "removed"

        assert recipient.get(access_url).status_code == 403

        directory = recipient.get(endpoint)
        assert directory.status_code == 200

        assert not any(
            item["organization_id"] == tenant for item in directory.json()["organizations"]
        )

        repeated = client.delete(
            member_url,
            headers=headers,
        )
        assert repeated.status_code == 200, repeated.text
        assert repeated.json()["changed"] is False

        # Removed membership cannot be reactivated.
        denied = client.patch(
            status_url,
            json={"status": "active"},
            headers=headers,
        )
        assert denied.status_code == 403

        # Removal clears team associations.
        listing = client.get(teams_url)
        assert listing.status_code == 200, listing.text
        assert listing.json()["teams"][0]["member_count"] == 0

        # Delete the empty team.
        deleted = client.delete(
            team_url,
            headers=headers,
        )
        assert deleted.status_code == 200, deleted.text

        assert client.get(teams_url).json()["teams"] == []

        # Verify historical membership and invitation records.
        listing = client.get(members_url)
        assert listing.status_code == 200, listing.text

        tombstone = next(
            item for item in listing.json()["members"] if item["membership_id"] == member_id
        )

        assert tombstone["membership_status"] == "removed"
        assert tombstone["roles"] == []

        listing = client.get(invitations_url)
        assert listing.status_code == 200, listing.text
        assert listing.json()["invitations"][0]["status"] == "accepted"

    with owner.begin() as db:
        db.execute(
            text("""
                SELECT set_config(
                    'noctyrax.tenant_id', :tenant, true
                )
            """),
            {"tenant": tenant},
        )

        params = {
            "tenant": tenant,
            "member": member_id,
        }

        assert (
            db.scalar(
                text("""
                SELECT status
                FROM noctyrax.memberships
                WHERE tenant_id = :tenant
                    AND id = :member
            """),
                params,
            )
            == "removed"
        )

        assert (
            db.scalar(
                text("""
                SELECT count(*)
                FROM noctyrax.member_roles
                WHERE tenant_id = :tenant
                    AND membership_id = :member
            """),
                params,
            )
            == 0
        )

        assert (
            db.scalar(
                text("""
                SELECT count(*)
                FROM noctyrax.team_memberships
                WHERE tenant_id = :tenant
                    AND membership_id = :member
            """),
                params,
            )
            == 0
        )

        assert (
            db.scalar(
                text("""
                SELECT count(*)
                FROM noctyrax.organization_invitations
                WHERE tenant_id = :tenant
                    AND accepted_by = :member
            """),
                params,
            )
            == 1
        )

        actions = db.scalars(
            text("""
                SELECT action
                FROM noctyrax.audit_events
                WHERE tenant_id = :tenant
                    AND outcome = 'allowed'
            """),
            {"tenant": tenant},
        ).all()

        assert actions.count("membership.removed") == 1
        assert actions.count("team.created") == 1
        assert actions.count("team.renamed") == 1
        assert actions.count("team.member_added") == 2
        assert actions.count("team.member_removed") == 1
        assert actions.count("team.deleted") == 1
