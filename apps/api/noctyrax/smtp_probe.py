"""Owner-invoked SMTP smoke test; no authentication tokens or database writes."""

import smtplib
from uuid import uuid4

from noctyrax.config import Settings
from noctyrax.mail import deliver


def main():
    settings = Settings()
    if (
        settings.auth_mail_directory
        or settings.auth_smtp_host != "smtp.gmail.com"
        or settings.auth_smtp_port != 465
        or settings.auth_smtp_user != settings.auth_smtp_sender
        or not settings.auth_smtp_password
    ):
        raise SystemExit("Expected exclusive authenticated Gmail SSL/TLS transport")
    try:
        deliver(settings, uuid4(), {
            "recipient": settings.auth_smtp_sender, "kind": "smtp_test", "token": None,
        })
    except (OSError, smtplib.SMTPException) as exc:
        raise SystemExit(
            f"SMTP probe failed: {type(exc).__name__}; "
            f"SMTP code={getattr(exc, 'smtp_code', None)}"
        ) from None
    print("SMTP server accepted the test message. Confirm arrival in your inbox.")


if __name__ == "__main__":
    main()
