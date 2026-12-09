import re
from urllib.parse import urlsplit

from cryptography.fernet import Fernet
from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import make_url
from sqlalchemy.exc import ArgumentError


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="NOCTYRAX_", hide_input_in_errors=True)

    database_url: SecretStr
    redis_url: SecretStr
    trusted_hosts: list[str] = ["localhost", "127.0.0.1"]
    cors_origins: list[str] = []
    max_request_bytes: int = Field(default=1_048_576, ge=1024, le=8_388_608)
    auth_origin: str = "https://localhost"
    auth_local_dev: bool = False
    auth_mail_key: SecretStr | None = None
    auth_mfa_key: SecretStr | None = None
    auth_mail_directory: str | None = None
    auth_smtp_host: str | None = None
    auth_smtp_port: int = Field(default=465, ge=1, le=65535)
    auth_smtp_sender: str = "no-reply@noctyrax.invalid"
    auth_smtp_user: str | None = None
    auth_smtp_password: SecretStr | None = None

    @field_validator("auth_mail_key", "auth_mfa_key", mode="before")
    @classmethod
    def blank_key(cls, value):
        return value or None

    @model_validator(mode="after")
    def validate_auth(self):
        origins = self.validate_origins([self.auth_origin])
        if self.auth_local_dev and self.auth_origin not in {
            "http://127.0.0.1:8731",
            "http://localhost:8731",
        }:
            raise ValueError("Local authentication requires the loopback web origin")
        if not self.auth_local_dev and not origins[0].startswith("https://"):
            raise ValueError("Authentication requires HTTPS")
        if self.auth_mail_directory and (not self.auth_local_dev or self.auth_smtp_host):
            raise ValueError("Local email inspection requires exclusive local development mode")
        if self.auth_mail_key:
            try:
                Fernet(self.auth_mail_key.get_secret_value().encode())
            except ValueError:
                raise ValueError("Invalid authentication mail key") from None
        if self.auth_mfa_key:
            try:
                Fernet(self.auth_mfa_key.get_secret_value().encode())
            except ValueError:
                raise ValueError("Invalid MFA encryption key") from None
            if (
                self.auth_mail_key
                and self.auth_mfa_key.get_secret_value() == self.auth_mail_key.get_secret_value()
            ):
                raise ValueError("MFA and mail require separate encryption keys")
        return self

    @field_validator("database_url")
    @classmethod
    def validate_database(cls, value: SecretStr) -> SecretStr:
        try:
            url = make_url(value.get_secret_value())
            if (
                url.drivername == "postgresql+psycopg"
                and url.username == "noctyrax_runtime"
                and url.password
                and url.host
                and url.database
                and not url.query
            ):
                return value
        except (ValueError, TypeError, ArgumentError):
            pass
        raise ValueError("Expected a PostgreSQL DSN for noctyrax_runtime")

    @field_validator("redis_url")
    @classmethod
    def validate_redis(cls, value: SecretStr) -> SecretStr:
        try:
            url = urlsplit(value.get_secret_value())
            if (
                url.scheme in {"redis", "rediss"}
                and url.hostname
                and url.password
                and not url.query
                and not url.fragment
            ):
                _ = url.port
                if url.path and not url.path.lstrip("/").isdigit():
                    raise ValueError
                return value
        except ValueError:
            pass
        raise ValueError("Expected an authenticated Redis DSN")

    @field_validator("trusted_hosts")
    @classmethod
    def validate_hosts(cls, values: list[str]) -> list[str]:
        if not values or any(not re.fullmatch(r"[a-zA-Z0-9.-]+", host) for host in values):
            raise ValueError("Trusted hosts must be explicit hostnames")
        return values

    @field_validator("cors_origins")
    @classmethod
    def validate_origins(cls, values: list[str]) -> list[str]:
        for value in values:
            url = urlsplit(value)
            _ = url.port
            if (
                url.scheme not in {"https", "http"}
                or not url.hostname
                or any(c.isspace() for c in value)
                or "*" in value
                or url.username is not None
                or url.path
                or url.query
                or url.fragment
                or value != f"{url.scheme}://{url.netloc}"
                or (url.scheme == "http" and url.hostname not in {"localhost", "127.0.0.1"})
            ):
                raise ValueError("CORS origins must be explicit HTTPS or loopback HTTP origins")
        return values
