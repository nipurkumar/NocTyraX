import json
import os
import smtplib
import ssl
import time
from email.message import EmailMessage
from pathlib import Path
from uuid import uuid4

from cryptography.fernet import Fernet, InvalidToken
from sqlalchemy import text
from sqlalchemy.orm import Session

from noctyrax.config import Settings
from noctyrax.db import assert_runtime, runtime_engine

ROUTES = {"verify": "verify-email", "reset": "reset-password", "invite": "accept-invitation"}


def cipher(settings):
    if settings.auth_mail_key is None:
        raise RuntimeError("Authentication email key is required")
    return Fernet(settings.auth_mail_key.get_secret_value().encode())


def enqueue_mail(db, settings, recipient, kind, token=None):
    message = {"recipient": recipient, "kind": kind, "token": token}
    db.execute(text("""
        INSERT INTO noctyrax.auth_mail(id, ciphertext) VALUES (:id,:message)
    """), {"id": uuid4(), "message": cipher(settings).encrypt(json.dumps(message).encode())})


def deliver(settings, message_id, data):
    kind = data["kind"]
    body = "The password on your NocTyraX account changed."
    if kind in ROUTES:
        body = f"Continue at {settings.auth_origin}/{ROUTES[kind]}#token={data['token']}"
    message = EmailMessage()
    message["From"] = settings.auth_smtp_sender
    message["To"] = data["recipient"]
    message["Subject"] = {
        "verify": "Verify your NocTyraX account", "reset": "Reset your NocTyraX password",
        "invite": "NocTyraX invitation", "security": "NocTyraX security notice",
    }[kind]
    message["Message-ID"] = f"<{message_id}@noctyrax.invalid>"
    message.set_content(body)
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
    with smtplib.SMTP_SSL(
        settings.auth_smtp_host, settings.auth_smtp_port, timeout=5,
        context=ssl.create_default_context(),
    ) as smtp:
        if settings.auth_smtp_user and settings.auth_smtp_password:
            smtp.login(settings.auth_smtp_user, settings.auth_smtp_password.get_secret_value())
        smtp.send_message(message)


def process_one(db, settings, *, only_id=None):
    row = db.execute(text("""
        SELECT id,ciphertext,attempts FROM noctyrax.auth_mail
        WHERE state='queued' AND next_at <= now()
          AND (CAST(:only_id AS uuid) IS NULL OR id = :only_id)
        ORDER BY next_at,id LIMIT 1 FOR UPDATE SKIP LOCKED
    """), {"only_id": only_id}).one_or_none()
    if row is None:
        return False
    attempts = row.attempts + 1
    encrypted = bytes(row.ciphertext)
    fernet = cipher(settings)
    try:
        plaintext = fernet.decrypt(encrypted)
    except InvalidToken:
        # A mismatched key must not turn a deployment mistake into data loss.
        raise RuntimeError("Queued email cannot be authenticated; check the mail encryption key") from None
    try:
        data = json.loads(plaintext)
        fernet.decrypt(encrypted, ttl=1800 if data["kind"] == "reset" else 86400)
        deliver(settings, row.id, data)
        state = "sent"
    except (InvalidToken, ValueError, KeyError):
        state = "failed"
    except (OSError, smtplib.SMTPException):
        state = "failed" if attempts >= 5 else "queued"
    db.execute(text("""
        UPDATE noctyrax.auth_mail SET state=:state,attempts=:attempts,
            ciphertext=CASE WHEN :state='queued' THEN ciphertext ELSE NULL END,
            next_at=now() + make_interval(secs => :delay)
        WHERE id=:id
    """), {"state": state, "attempts": attempts, "delay": 15 * 2 ** attempts, "id": row.id})
    return True


def main():
    settings = Settings()
    cipher(settings)
    if not (settings.auth_mail_directory or settings.auth_smtp_host):
        raise SystemExit("Configure a permitted mail transport")
    engine = runtime_engine(settings.database_url.get_secret_value(), pool_size=1, max_overflow=0)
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
