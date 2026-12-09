import json
import logging
import os
import smtplib
import socket
import ssl
import time
from email.message import EmailMessage
from email.utils import formataddr
from html import escape
from pathlib import Path
from uuid import uuid4

from cryptography.fernet import Fernet, InvalidToken
from sqlalchemy import text
from sqlalchemy.orm import Session

from noctyrax.config import Settings
from noctyrax.db import assert_runtime, runtime_engine

logger = logging.getLogger(__name__)

ROUTES = {
    "verify": "verify-email",
    "reset": "reset-password",
    "invite": "accept-invitation",
    "organization_invite": "accept-organization-invitation",
}


class IPv4SMTP_SSL(smtplib.SMTP_SSL):
    """Use IPv4 for local SMTP without changing DNS behavior elsewhere."""

    def _get_socket(self, host, port, timeout):
        addresses = socket.getaddrinfo(
            host, port, socket.AF_INET, socket.SOCK_STREAM
        )
        deadline = time.monotonic() + timeout
        last_error = None
        for family, socktype, proto, _, address in addresses:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError("SMTP IPv4 connection timed out")
            sock = socket.socket(family, socktype, proto)
            try:
                sock.settimeout(remaining)
                sock.connect(address)
            except OSError as exc:
                sock.close()
                last_error = exc
                continue
            wrapped = None
            try:
                sock.settimeout(timeout)
                wrapped = self.context.wrap_socket(sock, server_hostname=host)
                return wrapped
            finally:
                if wrapped is None:
                    sock.close()
        if last_error is not None:
            raise last_error
        raise OSError("SMTP host has no usable IPv4 addresses")


def cipher(settings):
    if settings.auth_mail_key is None:
        raise RuntimeError("Authentication email key is required")
    return Fernet(settings.auth_mail_key.get_secret_value().encode())


def enqueue_mail(db, settings, recipient, kind, token=None):
    message = {"recipient": recipient, "kind": kind, "token": token}
    db.execute(
        text("""
        INSERT INTO noctyrax.auth_mail(id, ciphertext) VALUES (:id,:message)
    """),
        {"id": uuid4(), "message": cipher(settings).encrypt(json.dumps(message).encode())},
    )


def deliver(settings, message_id, data):
    kind = data["kind"]
    body = "The password on your NocTyraX account changed."

    if kind == "mfa_security":
        body = "The multi-factor authentication settings on your NocTyraX account changed."

    if kind in ROUTES:
        body = f"Continue at {settings.auth_origin}/{ROUTES[kind]}#token={data['token']}"

    if kind == "organization_invite":
        body = (
            "You have been invited to join a NocTyraX organization.\n\n"
            "Sign in or register using this email address to continue.\n"
            "This invitation expires after 24 hours.\n\n"
            f"{settings.auth_origin}/{ROUTES[kind]}#token={data['token']}"
        )

    if kind == "playbook_decision":
        body = (
            "A response approval decision is available in your NocTyraX workspace. "
            "Sign in to review the authorized record. No incident details are included in email."
        )

    if kind == "smtp_test":
        body = "NocTyraX SMTP transport test. No account action is required."

    message = EmailMessage()
    message["From"] = formataddr(("NocTyraX Security", settings.auth_smtp_sender))
    message["To"] = data["recipient"]
    message["Subject"] = {
        "verify": "Verify your NocTyraX account",
        "reset": "Reset your NocTyraX password",
        "invite": "NocTyraX invitation",
        "security": "NocTyraX security notice",
        "mfa_security": "NocTyraX MFA security notice",
        "organization_invite": "Invitation to join a NocTyraX organization",
        "smtp_test": "NocTyraX SMTP transport test",
        "playbook_decision": "NocTyraX response decision available",
    }[kind]
    message["Message-ID"] = f"<{message_id}@noctyrax.invalid>"
    message.set_content(body)
    paragraphs = "".join(
        f"<p style='line-height:1.6;overflow-wrap:anywhere'>{escape(part)}</p>"
        for part in body.split("\n\n")
    )
    action = ""
    if kind in ROUTES:
        url = f"{settings.auth_origin}/{ROUTES[kind]}#token={data['token']}"
        action = (
            f'<p><a href="{escape(url, quote=True)}" '
            'style="display:inline-block;background:#d7f467;color:#141907;'
            'padding:14px 22px;text-decoration:none;font-weight:bold;border-radius:6px">'
            'Continue securely</a></p>'
        )
    message.add_alternative(
        '<!doctype html><html lang="en"><body style="margin:0;background:#101110;'
        'font-family:Arial,sans-serif;color:#f2f3eb">'
        '<div style="max-width:560px;margin:24px auto;padding:28px;background:#171916;'
        'border:1px solid #353a31;border-radius:12px">'
        '<p style="color:#d7f467;font-size:12px;letter-spacing:2px">NOCTYRAX / SECURITY</p>'
        f'<h1 style="font-size:24px">{escape(str(message["Subject"]))}</h1>'
        f'{paragraphs}{action}'
        '<p style="font-size:12px;color:#b3b8aa">Do not forward authentication links. '
        'If you did not request this action, contact your security administrator.</p>'
        '</div></body></html>',
        subtype="html",
    )
    if settings.auth_mail_directory:
        directory = Path(settings.auth_mail_directory)
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        destination = directory / f"{message_id}.eml"
        temporary = directory / f"{message_id}.tmp"
        fd = os.open(temporary, os.O_CREAT | os.O_TRUNC | os.O_WRONLY, 0o600)
        with os.fdopen(fd, "wb") as stream:
            stream.write(message.as_bytes())
        temporary.replace(destination)
        return
    transport = IPv4SMTP_SSL if settings.auth_local_dev else smtplib.SMTP_SSL
    with transport(
        settings.auth_smtp_host,
        settings.auth_smtp_port,
        timeout=25,
        context=ssl.create_default_context(),
    ) as smtp:
        if settings.auth_smtp_user and settings.auth_smtp_password:
            smtp.login(settings.auth_smtp_user, settings.auth_smtp_password.get_secret_value())
        smtp.send_message(message)


def process_one(db, settings, *, only_id=None):
    row = db.execute(
        text("""
        SELECT id,ciphertext,attempts FROM noctyrax.auth_mail
        WHERE state='queued' AND next_at <= now()
          AND (CAST(:only_id AS uuid) IS NULL OR id = :only_id)
        ORDER BY next_at,id LIMIT 1 FOR UPDATE SKIP LOCKED
    """),
        {"only_id": only_id},
    ).one_or_none()
    if row is None:
        return False
    attempts = row.attempts + 1
    encrypted = bytes(row.ciphertext)
    fernet = cipher(settings)
    try:
        plaintext = fernet.decrypt(encrypted)
    except InvalidToken:
        # A mismatched key must not turn a deployment mistake into data loss.
        raise RuntimeError(
            "Queued email cannot be authenticated; check the mail encryption key"
        ) from None
    try:
        data = json.loads(plaintext)
        fernet.decrypt(encrypted, ttl=1800 if data["kind"] == "reset" else 86400)
        deliver(settings, row.id, data)
        state = "sent"
        logger.info("Mail accepted by configured transport; attempt=%d", attempts)
    except (InvalidToken, ValueError, KeyError) as exc:
        state = "failed"
        logger.warning("Mail rejected or expired; type=%s", type(exc).__name__)
    except (OSError, smtplib.SMTPException) as exc:
        state = "failed" if attempts >= 5 else "queued"
        logger.warning(
            "Mail transport failure; type=%s smtp_code=%s attempt=%d state=%s",
            type(exc).__name__, getattr(exc, "smtp_code", None), attempts, state,
        )
    db.execute(
        text("""
        UPDATE noctyrax.auth_mail SET state=:state,attempts=:attempts,
            ciphertext=CASE WHEN :state='queued' THEN ciphertext ELSE NULL END,
            next_at=now() + make_interval(secs => :delay)
        WHERE id=:id
    """),
        {"state": state, "attempts": attempts, "delay": 15 * 2**attempts, "id": row.id},
    )
    return True


def main():
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    settings = Settings()
    cipher(settings)
    if not (settings.auth_mail_directory or settings.auth_smtp_host):
        raise SystemExit("Configure a permitted mail transport")
    engine = runtime_engine(settings.database_url.get_secret_value(), pool_size=1, max_overflow=0)
    logger.info(
        "Mail worker started; transport=%s",
        "local-spool" if settings.auth_mail_directory else "smtp",
    )
    try:
        while True:
            with Session(engine) as db, db.begin():
                assert_runtime(db)
                handled = process_one(db, settings)
            if not handled:
                time.sleep(2)
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
