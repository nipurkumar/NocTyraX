import json
import os
import secrets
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
from sqlalchemy.orm import Session

from noctyrax.auth import digest, password_hash, verify_password
from noctyrax.config import Settings
from noctyrax.mail import cipher, process_one
from noctyrax.main import create_app

ORIGIN = "http://127.0.0.1:8731"
HEADERS = {"origin": ORIGIN, "x-noctyrax-request": "1"}
PASSWORD = "synthetic test password 123"
NEW_PASSWORD = "different synthetic password 456"


def test_existing_fernet_key_and_ciphertext_format():
    # Public synthetic fixture using a fixed key, IV and timestamp.
    key = "AAECAwQFBgcICQoLDA0ODxAREhMUFRYXGBkaGxwdHh8="
    ciphertext = (
        b"gAAAAABlU_EABwcHBwcHBwcHBwcHBwcHB2cbilIMCbcZatwaN0AajI3fQ0_he0HpZcmbkdMJA6yce"
        b"1DmbBC8uU-FLCEa6P1HSKM55Iz3rv7jN_nhh_zIa1E="
    )
    assert Fernet(key.encode()).decrypt(ciphertext) == b"synthetic legacy outbox"


def test_outbox_does_not_clear_ciphertext_when_key_is_wrong():
    db = Mock()
    payload = Fernet(Fernet.generate_key()).encrypt(b"synthetic outbox")
    db.execute.return_value.one_or_none.return_value = SimpleNamespace(
        id=uuid4(), ciphertext=payload, attempts=0,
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
        auth_local_dev=True, auth_origin=ORIGIN,
        auth_mail_key=Fernet.generate_key().decode(), auth_mail_directory=str(tmp_path),
    )
    owner_url = make_url(os.environ["NOCTYRAX_MIGRATION_URL"])
    runtime_url = make_url(config.database_url.get_secret_value())
    assert owner_url.database == runtime_url.database == "noctyrax_test"
    assert owner_url.host == runtime_url.host
    owner = create_engine(owner_url, hide_parameters=True)
    try:
        with TestClient(create_app(config, test_diagnostics=True), base_url="http://localhost") as client:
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
        checks = connection.scalars(text("""
            SELECT ciphertext FROM noctyrax.auth_mail
            WHERE state='queued' ORDER BY next_at DESC
        """))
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
        password_hash = db.scalar(text("""
            SELECT c.password_hash FROM noctyrax.credentials c
            JOIN noctyrax.users u ON u.id=c.user_id WHERE u.email=:email
        """), {"email": email})
        assert password_hash.startswith("$argon2id$")
        assert PASSWORD not in password_hash

    with ThreadPoolExecutor(max_workers=2) as pool:
        codes = list(pool.map(
            lambda _: post(client, "verify-email", {"token": verify, "password": PASSWORD}).status_code,
            range(2),
        ))
    assert sorted(codes) == [200, 400]
    assert client.get("/api/v1/auth/me").status_code == 401
    login = post(client, "login", payload)
    assert login.status_code == 200
    assert "httponly" in login.headers["set-cookie"].lower()
    assert "samesite=lax" in login.headers["set-cookie"].lower()
    assert client.get("/api/v1/auth/me").json()["email"] == email
    assert post(client, "logout").status_code == 403
    assert client.post("/api/v1/auth/logout").status_code == 403
    assert post(client, "forgot-password", {"email": email}).json() == post(
        client, "forgot-password", {"email": f"{uuid4()}@example.invalid"}
    ).json()
    reset = latest_token(owner, config, email, "reset")
    assert post(client, "reset-password", {"token": reset, "password": NEW_PASSWORD}).status_code == 200
    assert post(client, "reset-password", {"token": reset, "password": NEW_PASSWORD}).status_code == 400
    assert client.get("/api/v1/auth/me").status_code == 401
    login = post(client, "login", {"email": email, "password": NEW_PASSWORD})
    assert login.status_code == 200
    csrf = login.json()["csrf_token"]
    assert post(client, "change-password", {
        "current_password": NEW_PASSWORD, "password": PASSWORD,
    }, csrf).status_code == 200
    assert client.get("/api/v1/auth/me").status_code == 401
    login = post(client, "login", payload)
    assert login.status_code == 200
    assert post(client, "logout", csrf=login.json()["csrf_token"]).status_code == 200
    assert client.get("/api/v1/auth/me").status_code == 401

    with owner.begin() as db:
        db.execute(text("UPDATE noctyrax.users SET status='disabled' WHERE email=:email"),
                   {"email": email})
    assert post(client, "login", payload).status_code == 401


@pytest.mark.integration
def test_expired_link_rate_limit_and_outbox(auth_stack):
    client, owner, config = auth_stack
    email = account(client)
    verify = latest_token(owner, config, email, "verify")
    with owner.begin() as db:
        db.execute(text("""
            UPDATE noctyrax.account_tokens SET expires_at=now()-interval '1 minute'
            WHERE user_id=(SELECT id FROM noctyrax.users WHERE email=:email)
        """), {"email": email})
    assert post(client, "verify-email", {"token": verify, "password": PASSWORD}).status_code == 400
    assert post(client, "resend-verification", {"email": email}).status_code == 202
    assert latest_token(owner, config, email, "verify") != verify

    # Scope the worker to a fresh message by using its id and isolate prior test messages.
    target = None
    with owner.connect() as db:
        rows = db.execute(text("""
            SELECT id,ciphertext FROM noctyrax.auth_mail WHERE state='queued' ORDER BY next_at DESC
        """))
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
        db.execute(text("SELECT set_config('noctyrax.tenant_id', :id, true)"),
                   {"id": str(organization)})
        db.execute(text("INSERT INTO noctyrax.organizations(id,slug) VALUES (:id,:slug)"),
                   {"id": organization, "slug": f"auth-{organization}"})
        user_id = db.scalar(text("SELECT id FROM noctyrax.users WHERE email=:email"),
                            {"email": email})
        db.execute(text("""
            INSERT INTO noctyrax.account_tokens(digest,user_id,purpose,organization_id,expires_at)
            VALUES (:digest,:user,'invite',:org,now()+interval '1 hour')
        """), {"digest": digest(invite), "user": user_id, "org": organization})
    secure = config.model_copy(update={
        "auth_local_dev": False, "auth_origin": "https://localhost", "auth_mail_directory": None,
    })
    with TestClient(create_app(secure, test_diagnostics=True), base_url="https://localhost") as browser:
        headers = {"origin": "https://localhost", "x-noctyrax-request": "1"}
        response = browser.post("/api/v1/auth/login", headers=headers,
                                json={"email": email, "password": PASSWORD})
        assert response.status_code == 200
        cookie = response.headers["set-cookie"].lower()
        assert cookie.startswith("__host-noctyrax=")
        assert "; secure" in cookie and "; httponly" in cookie and "domain=" not in cookie
        headers["x-csrf-token"] = response.json()["csrf_token"]
        path = "/api/v1/auth/accept-invitation"
        assert browser.post(path, headers=headers, json={"token": invite}).status_code == 200
        assert browser.post(path, headers=headers, json={"token": invite}).status_code == 400
    with owner.begin() as db:
        db.execute(text("SELECT set_config('noctyrax.tenant_id', :id, true)"),
                   {"id": str(organization)})
        assert db.scalar(text("SELECT count(*) FROM noctyrax.memberships")) == 0
