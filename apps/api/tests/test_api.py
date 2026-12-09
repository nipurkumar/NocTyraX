from types import SimpleNamespace
from unittest.mock import MagicMock
from uuid import UUID, uuid4

import pytest
from fastapi import Body
from fastapi.testclient import TestClient
from pydantic import ValidationError
from redis.exceptions import RedisError
from sqlalchemy.exc import SQLAlchemyError

from noctyrax import auth, main
from noctyrax.config import Settings
from noctyrax.db import RuntimeIsolationError


def test_login_commit_failure_does_not_send_cookie(client, monkeypatch):
    test, _, redis = client
    redis.eval.return_value = 0
    session = MagicMock()
    session.__enter__.return_value = session
    session.begin.return_value.__exit__.side_effect = SQLAlchemyError("private transaction detail")
    monkeypatch.setattr(auth, "Session", lambda _: session)
    monkeypatch.setattr(auth, "assert_runtime", lambda _: None)
    monkeypatch.setattr(
        auth,
        "locked_user",
        lambda *_: SimpleNamespace(
            id=uuid4(),
            email="synthetic@example.invalid",
            status="active",
            password_hash=auth.DUMMY_HASH,
        ),
    )
    monkeypatch.setattr(auth, "verify_password", lambda *_: True)
    response = test.post(
        "/api/v1/auth/login",
        json={"email": "synthetic@example.invalid", "password": "synthetic password"},
        headers={"origin": "https://localhost", "x-noctyrax-request": "1"},
    )
    session.begin.return_value.__exit__.assert_called_once_with(None, None, None)
    assert response.status_code == 500
    assert "set-cookie" not in response.headers
    assert "private transaction detail" not in response.text


@pytest.fixture
def settings():
    return {
        "database_url": "postgresql+psycopg://noctyrax_runtime:synthetic@localhost/noctyrax",
        "redis_url": "redis://:synthetic@localhost:6379/0",
        "trusted_hosts": ["testserver"],
        "cors_origins": ["http://localhost:8731"],
        "max_request_bytes": 1024,
    }


@pytest.fixture
def client(settings, monkeypatch):
    engine = MagicMock()
    redis = MagicMock()
    redis.__enter__.return_value = redis
    monkeypatch.setattr(main, "runtime_engine", lambda _: engine)
    monkeypatch.setattr(main.Redis, "from_url", lambda *a, **k: redis)
    monter = MagicMock()
    monkeypatch.setattr(main, "assert_runtime", monter)
    app = main.create_app(Settings(**settings))

    @app.post("/test-only")
    def validation(value: int = Body(embed=True)):
        return {"value": value}

    @app.get("/test-only/failure")
    def failure():
        raise RuntimeError("synthetic-private-value")

    with TestClient(app) as test:
        yield test, monter, redis
    engine.dispose.assert_called_once()
    redis.__exit__.assert_called_once()


@pytest.mark.parametrize(
    "field,value",
    [
        ("database_url", "postgresql+psycopg://postgres:synthetic@localhost/noctyrax"),
        ("database_url", "postgresql+psycopg://noctyrax_runtime:synthetic@localhost/db?user=admin"),
        ("redis_url", "redis://localhost:6379/0"),
        ("trusted_hosts", ["*"]),
        ("cors_origins", ["http://example.test"]),
        ("cors_origins", ["https://example.test/"]),
        ("max_request_bytes", 1),
    ],
)
def test_unsafe_settings_rejected(settings, field, value):
    with pytest.raises(ValidationError):
        Settings(**{**settings, field: value})


def test_health_contract_and_correlation(client):
    test, _, _ = client
    for route in ("/api/v1/health/live", "/api/v1/health/ready"):
        response = test.get(route, headers={"X-Request-ID": "untrusted"})
        assert response.json() == {"status": "ok"}
        UUID(response.headers["x-request-id"])
        assert response.headers["cache-control"] == "no-store"
    schema = test.get("/openapi.json").json()
    assert "/api/v1/health/ready" in schema["paths"]
    assert schema["components"]["schemas"]["Health"]["properties"]["status"]["const"] == "ok"


@pytest.mark.parametrize(
    ("dependency", "error"),
    [
        ("db", SQLAlchemyError),
        ("db", RuntimeIsolationError),
        ("redis", RedisError),
    ],
)
def test_unready_is_sanitized(client, dependency, error):
    test, check, redis = client
    (check if dependency == "db" else redis.ping).side_effect = error("synthetic-secret")
    response = test.get("/api/v1/health/ready")
    assert response.status_code == 503
    assert response.json()["requestId"] == response.headers["x-request-id"]
    assert "synthetic-secret" not in response.text


def test_false_redis_ping_is_unready(client):
    test, _, redis = client
    redis.ping.return_value = False
    response = test.get("/api/v1/health/ready")
    assert response.status_code == 503
    assert response.json()["code"] == "not_ready"


def test_untrusted_host_and_cors(client):
    test, _, _ = client
    url = "/api/v1/health/live"
    assert test.get(url, headers={"host": "untrusted.test"}).status_code == 400
    allowed = test.get(url, headers={"origin": "http://localhost:8731"})
    assert allowed.headers["access-control-allow-origin"] == "http://localhost:8731"
    assert (
        "access-control-allow-origin"
        not in test.get(url, headers={"origin": "https://untrusted.test"}).headers
    )


def test_bad_requests_and_server_error(client):
    test, _, _ = client
    assert test.post("/test-only", content=b"x" * 1025).status_code == 413
    invalid = test.post("/test-only", json={"value": "private-test-value"})
    assert invalid.status_code == 422
    assert "private-test-value" not in invalid.text
    failure = test.get("/test-only/failure")
    assert failure.status_code == 500
    assert "synthetic-private-value" not in failure.text


def test_chunked_limit(client):
    test, _, _ = client

    def chunks():
        yield b"a" * 600
        yield b"b" * 600

    assert test.post("/test-only", content=chunks()).status_code == 413
