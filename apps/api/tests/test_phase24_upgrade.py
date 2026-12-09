from datetime import UTC, datetime
from email import policy
from email.parser import BytesParser
from types import SimpleNamespace
from unittest.mock import MagicMock
from uuid import uuid4

from noctyrax.advanced_domain import correlate
from noctyrax.ioc_matching import link_source_indicators, source_candidates
from noctyrax.mail import deliver


def test_source_candidates_are_exact():
    assert source_candidates("192.0.2.10") == [("ip", "192.0.2.10")]
    assert source_candidates("EXAMPLE.INVALID") == [("domain", "example.invalid")]
    assert source_candidates("local-sensor") == []
    assert source_candidates("a" * 64) == [("sha256", "a" * 64)]
    assert source_candidates("https://example.invalid") == []


def test_source_match_is_tenant_scoped_and_idempotent():
    db = MagicMock()
    db.execute.return_value.all.return_value = [uuid4()]
    tenant, member, event = uuid4(), uuid4(), uuid4()
    assert link_source_indicators(db, tenant, member, event, "example.invalid") == 1
    statement, params = db.execute.call_args.args
    assert "tenant_id=:tenant" in str(statement)
    assert "status='active'" in str(statement)
    assert "ON CONFLICT" in str(statement)
    assert params["tenant"] == tenant and params["member"] == member


def test_correlation_timeline_contains_only_recorded_events():
    start = datetime(2026, 12, 1, tzinfo=UTC)
    rows = [
        {"id": uuid4(), "source": "sensor", "category": "network",
         "severity": "high", "occurred_at": start.replace(minute=2)},
        {"id": uuid4(), "source": "sensor", "category": "system",
         "severity": "low", "occurred_at": start},
    ]
    timeline = correlate(rows)[0]["timeline"]
    assert [row["id"] for row in timeline] == [str(rows[1]["id"]), str(rows[0]["id"])]


def test_branded_email_preserves_fragment_token(tmp_path):
    settings = SimpleNamespace(
        auth_origin="http://localhost:8731",
        auth_smtp_sender="sender@example.invalid",
        auth_mail_directory=str(tmp_path),
    )
    message_id = uuid4()
    token = "A" * 43
    deliver(settings, message_id, {
        "recipient": "recipient@example.invalid", "kind": "verify", "token": token,
    })
    message = BytesParser(policy=policy.default).parsebytes(
        (tmp_path / f"{message_id}.eml").read_bytes()
    )
    url = f"http://localhost:8731/verify-email#token={token}"
    assert url in message.get_body(preferencelist=("plain",)).get_content()
    html = message.get_body(preferencelist=("html",)).get_content()
    assert url in html and "Continue securely" in html
    assert message["From"].addresses[0].display_name == "NocTyraX Security"
    assert "<img" not in html


def test_smtp_delivery_uses_authenticated_ssl(monkeypatch):
    from noctyrax import mail

    smtp = MagicMock()
    connection = MagicMock()
    connection.__enter__.return_value = smtp
    factory = MagicMock(return_value=connection)
    production_factory = MagicMock(return_value=connection)
    monkeypatch.setattr(mail, "IPv4SMTP_SSL", factory)
    monkeypatch.setattr(mail.smtplib, "SMTP_SSL", production_factory)
    settings = SimpleNamespace(
        auth_origin="http://localhost:8731",
        auth_smtp_sender="sender@example.invalid",
        auth_mail_directory=None,
        auth_local_dev=True,
        auth_smtp_host="smtp.gmail.com",
        auth_smtp_port=465,
        auth_smtp_user="sender@example.invalid",
        auth_smtp_password=SimpleNamespace(get_secret_value=lambda: "synthetic-secret"),
    )
    deliver(settings, uuid4(), {
        "recipient": "recipient@example.invalid", "kind": "smtp_test", "token": None,
    })
    assert factory.call_args.args == ("smtp.gmail.com", 465)
    assert factory.call_args.kwargs["context"].check_hostname
    assert factory.call_args.kwargs["context"].verify_mode == mail.ssl.CERT_REQUIRED
    assert factory.call_args.kwargs["timeout"] == 25
    assert "source_address" not in factory.call_args.kwargs
    production_factory.assert_not_called()
    smtp.login.assert_called_once_with("sender@example.invalid", "synthetic-secret")
    message = smtp.send_message.call_args.args[0]
    assert message["Subject"] == "NocTyraX SMTP transport test"
    assert "#token=" not in message.get_body(preferencelist=("plain",)).get_content()

    settings.auth_local_dev = False
    deliver(settings, uuid4(), {
        "recipient": "recipient@example.invalid", "kind": "smtp_test", "token": None,
    })
    production_factory.assert_called_once()
    assert "source_address" not in production_factory.call_args.kwargs

def test_ipv4_transport_resolves_ipv4_and_verifies_original_hostname(monkeypatch):
    from noctyrax import mail

    first = MagicMock()
    first.connect.side_effect = OSError("synthetic unavailable address")
    second = MagicMock()
    resolver = MagicMock(return_value=[
        (mail.socket.AF_INET, mail.socket.SOCK_STREAM, 6, "", ("192.0.2.1", 465)),
        (mail.socket.AF_INET, mail.socket.SOCK_STREAM, 6, "", ("192.0.2.2", 465)),
    ])
    monkeypatch.setattr(mail.socket, "getaddrinfo", resolver)
    monkeypatch.setattr(mail.socket, "socket", MagicMock(side_effect=[first, second]))
    transport = object.__new__(mail.IPv4SMTP_SSL)
    transport.context = MagicMock()
    result = transport._get_socket("smtp.gmail.com", 465, 25)
    resolver.assert_called_once_with(
        "smtp.gmail.com", 465, mail.socket.AF_INET, mail.socket.SOCK_STREAM
    )
    first.close.assert_called_once()
    second.connect.assert_called_once_with(("192.0.2.2", 465))
    transport.context.wrap_socket.assert_called_once_with(
        second, server_hostname="smtp.gmail.com"
    )
    assert result is transport.context.wrap_socket.return_value
