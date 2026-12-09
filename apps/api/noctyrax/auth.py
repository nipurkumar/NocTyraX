import hashlib
import re
import secrets
from collections.abc import Iterator
from dataclasses import dataclass
from threading import BoundedSemaphore
from typing import Annotated
from uuid import UUID, uuid4

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from cryptography.fernet import InvalidToken
from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, Field, SecretStr, field_validator
from redis.exceptions import RedisError
from sqlalchemy import text
from sqlalchemy.orm import Session

from noctyrax import mfa
from noctyrax.config import Settings
from noctyrax.db import assert_runtime
from noctyrax.mail import enqueue_mail

hasher = PasswordHasher(time_cost=3, memory_cost=65536, parallelism=1)
hash_slots = BoundedSemaphore(2)
DUMMY_HASH = hasher.hash(secrets.token_urlsafe(32))
RATE_SCRIPT = """
local denied = 0
for i, key in ipairs(KEYS) do
    local n = redis.call('INCR', key)
    if n == 1 then redis.call('EXPIRE', key, ARGV[1]) end
    if n > tonumber(ARGV[i + 1]) then denied = 1 end
end
return denied
"""


@dataclass
class AuthError(Exception):
    status: int
    code: str
    title: str


def denied():
    return AuthError(401, "authentication_failed", "Authentication failed")


def invalid_token():
    return AuthError(400, "invalid_token", "This link is invalid or expired")


def digest(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def token() -> str:
    return secrets.token_urlsafe(32)


def password_hash(password: str) -> str:
    if len(password) < 15:
        raise AuthError(422, "weak_password", "Use at least 15 characters")
    if not hash_slots.acquire(blocking=False):
        raise AuthError(503, "busy", "Try again shortly")
    try:
        return hasher.hash(password)
    finally:
        hash_slots.release()


def verify_password(encoded: str, password: str) -> bool:
    if not hash_slots.acquire(blocking=False):
        raise AuthError(503, "busy", "Try again shortly")
    try:
        return hasher.verify(encoded, password)
    except (InvalidHashError, VerificationError):
        return False
    finally:
        hash_slots.release()


class DisplayNameUpdate(BaseModel):
    display_name: str = Field(max_length=100)


class Email(BaseModel):
    email: str = Field(max_length=254)

    @field_validator("email")
    @classmethod
    def normalize(cls, value):
        value = value.strip().lower()
        if not re.fullmatch(
            r"[a-z0-9.!#$%&'*+/=?^_`{|}~-]{1,64}@[a-z0-9-]+(?:\.[a-z0-9-]+)+", value
        ):
            raise ValueError("Invalid email address")
        return value


class Login(Email):
    password: SecretStr = Field(max_length=128)
    second_factor: SecretStr | None = Field(default=None, max_length=32)


class Reauthenticate(BaseModel):
    password: SecretStr = Field(max_length=128)


class FactorProof(Reauthenticate):
    code: SecretStr = Field(min_length=6, max_length=32)


class SessionTarget(BaseModel):
    id: UUID


class Link(BaseModel):
    token: str = Field(min_length=43, max_length=43, pattern=r"^[A-Za-z0-9_-]+$")


class Reset(Link):
    password: SecretStr = Field(max_length=128)


class Change(BaseModel):
    current_password: SecretStr = Field(max_length=128)
    password: SecretStr = Field(max_length=128)


def query(db, sql, **params):
    return db.execute(text(sql), params)


def audit(db, request, kind, user=None):
    query(
        db,
        """
        INSERT INTO noctyrax.auth_events(user_id, kind, request_id)
        VALUES (:user, :kind, :request_id)
    """,
        user=user,
        kind=kind,
        request_id=request.state.request_id,
    )


def locked_user(db, email):
    return query(
        db,
        """
        SELECT u.id, u.email, u.status, c.password_hash FROM noctyrax.users u
        LEFT JOIN noctyrax.credentials c ON c.user_id = u.id
        WHERE u.email = :email FOR UPDATE OF u
    """,
        email=email,
    ).one_or_none()


def issue_link(db, settings, user, email, purpose, organization=None):
    raw = token()
    interval = {"verify": "24 hours", "reset": "30 minutes", "invite": "24 hours"}[purpose]
    query(
        db,
        """
        UPDATE noctyrax.account_tokens SET consumed_at = now()
        WHERE user_id = :user AND purpose = :purpose AND consumed_at IS NULL
          AND organization_id IS NOT DISTINCT FROM :organization
    """,
        user=user,
        purpose=purpose,
        organization=organization,
    )
    query(
        db,
        """
        INSERT INTO noctyrax.account_tokens(digest,user_id,purpose,expires_at,organization_id)
        VALUES (:digest,:user,:purpose,now() + CAST(:interval AS interval),:organization)
    """,
        digest=digest(raw),
        user=user,
        purpose=purpose,
        interval=interval,
        organization=organization,
    )
    enqueue_mail(db, settings, email, purpose, raw)


def consume(db, raw, purpose, *statuses):
    key = digest(raw)
    row = query(
        db,
        """
        SELECT u.id, u.email, u.status FROM noctyrax.account_tokens t
        JOIN noctyrax.users u ON u.id = t.user_id
        WHERE t.digest = :key AND t.purpose = :purpose FOR UPDATE OF u
    """,
        key=key,
        purpose=purpose,
    ).one_or_none()
    if not row or row.status not in statuses:
        raise invalid_token()
    result = query(
        db,
        """
        UPDATE noctyrax.account_tokens SET consumed_at = now()
        WHERE digest = :key AND purpose = :purpose AND consumed_at IS NULL
          AND expires_at > clock_timestamp() RETURNING user_id
    """,
        key=key,
        purpose=purpose,
    )
    if result.scalar_one_or_none() is None:
        raise invalid_token()
    return row


def revoke(db, user):
    query(
        db,
        """
        UPDATE noctyrax.sessions SET revoked_at = now()
        WHERE user_id = :user AND revoked_at IS NULL
    """,
        user=user,
    )


def mfa_enabled(db, user):
    return (
        query(
            db, "SELECT enabled FROM noctyrax.mfa_totp WHERE user_id=:user", user=user
        ).scalar_one_or_none()
        is True
    )


def mfa_cipher(settings):
    if settings.auth_mfa_key is None:
        raise AuthError(503, "mfa_unavailable", "Multi-factor authentication is unavailable")
    return mfa.seed_cipher(settings.auth_mfa_key.get_secret_value())


def consume_factor(db, settings, user, code):
    # All callers hold the user row lock, serializing factor use and account changes.
    factor = query(
        db,
        """
        SELECT seed_ciphertext,last_counter FROM noctyrax.mfa_totp
        WHERE user_id=:user AND enabled
    """,
        user=user,
    ).one_or_none()
    if not factor:
        return False
    if re.fullmatch(r"[0-9a-fA-F]{32}", code):
        return (
            query(
                db,
                """
            UPDATE noctyrax.mfa_recovery SET consumed_at=now()
            WHERE user_id=:user AND digest=:key AND consumed_at IS NULL RETURNING digest
        """,
                user=user,
                key=mfa.recovery_digest(code),
            ).scalar_one_or_none()
            is not None
        )
    try:
        seed = mfa_cipher(settings).decrypt(bytes(factor.seed_ciphertext))
    except InvalidToken:
        raise AuthError(
            503, "mfa_unavailable", "Multi-factor authentication is unavailable"
        ) from None
    counter = mfa.matching_counter(seed, code, factor.last_counter)
    if counter is None:
        return False
    return (
        query(
            db,
            """
        UPDATE noctyrax.mfa_totp SET last_counter=:counter
        WHERE user_id=:user AND enabled AND last_counter < :counter RETURNING user_id
    """,
            user=user,
            counter=counter,
        ).scalar_one_or_none()
        is not None
    )


def replace_recovery(db, user):
    codes = mfa.recovery_codes()
    query(db, "DELETE FROM noctyrax.mfa_recovery WHERE user_id=:user", user=user)
    for code in codes:
        query(
            db,
            "INSERT INTO noctyrax.mfa_recovery(digest,user_id) VALUES (:key,:user)",
            key=mfa.recovery_digest(code),
            user=user,
        )
    return codes


def create_auth_router(settings: Settings):
    router = APIRouter(prefix="/auth", tags=["authentication"])
    cookie = "__Host-noctyrax" if not settings.auth_local_dev else "noctyrax_local"

    def transaction(request: Request) -> Iterator[Session]:
        with Session(request.app.state.engine) as db, db.begin():
            assert_runtime(db)
            yield db

    # Evaluate this local alias eagerly so FastAPI sees the factory's dependency.
    TransactionSession = Annotated[Session, Depends(transaction, scope="function")]

    def guard(request: Request, action: str, email: str = ""):
        if (
            request.headers.get("origin") != settings.auth_origin
            or request.headers.get("x-noctyrax-request") != "1"
        ):
            raise AuthError(403, "invalid_origin", "Request rejected")
        peer = request.client.host if request.client else "unknown"
        keys = [f"ntx:auth:{action}:source:{digest(peer)}"]
        limits = [60]
        if email:
            keys.append(f"ntx:auth:{action}:account:{digest(email)}")
            limits.append(5)
        try:
            rejected = request.app.state.redis.eval(RATE_SCRIPT, len(keys), *keys, 900, *limits)
        except RedisError:
            raise AuthError(503, "rate_limit_unavailable", "Try again shortly") from None
        if rejected:
            raise AuthError(429, "rate_limited", "Try again shortly")

    def mail_required():
        if settings.auth_mail_key is None:
            raise AuthError(503, "delivery_not_configured", "Email delivery is unavailable")

    def principal(request, db, csrf=False):
        raw = request.cookies.get(cookie, "")
        if len(raw) != 43:
            raise denied()
        key = digest(raw)
        # User row first, consistent with reset/change/deactivation.
        row = query(
            db,
            """
            SELECT u.id, u.email, u.status, s.factor_level
            FROM noctyrax.sessions s
            JOIN noctyrax.users u ON u.id = s.user_id
            WHERE s.digest = :key FOR UPDATE OF u
        """,
            key=key,
        ).one_or_none()
        if not row or row.status != "active":
            raise denied()
        csrf_digest = query(
            db,
            """
            SELECT csrf_digest FROM noctyrax.sessions WHERE digest = :key
            AND revoked_at IS NULL AND expires_at > clock_timestamp()
            AND idle_until > clock_timestamp()
            AND (factor_level = 'mfa' OR NOT EXISTS (
                SELECT 1 FROM noctyrax.mfa_totp f WHERE f.user_id=sessions.user_id AND f.enabled
            ))
        """,
            key=key,
        ).scalar_one_or_none()
        if not csrf_digest:
            raise denied()
        if csrf and not secrets.compare_digest(
            csrf_digest, digest(request.headers.get("x-csrf-token", ""))
        ):
            raise AuthError(403, "invalid_csrf", "Request rejected")
        query(
            db,
            """
            UPDATE noctyrax.sessions SET idle_until =
            least(expires_at, now() + interval '30 minutes') WHERE digest = :key
        """,
            key=key,
        )
        return row

    @router.post("/register", status_code=202)
    def register(body: Login, request: Request, db: TransactionSession):
        guard(request, "register", body.email)
        mail_required()
        encoded = password_hash(body.password.get_secret_value())
        user = query(
            db,
            """
            INSERT INTO noctyrax.users(id,email,status) VALUES (:id,:email,'pending')
            ON CONFLICT (email) DO NOTHING RETURNING id
        """,
            id=uuid4(),
            email=body.email,
        ).scalar_one_or_none()
        if user:
            query(
                db,
                """
                INSERT INTO noctyrax.credentials(user_id,password_hash) VALUES (:user,:hash)
            """,
                user=user,
                hash=encoded,
            )
            issue_link(db, settings, user, body.email, "verify")
        audit(db, request, "registration_requested", user)
        return {"accepted": True}

    def request_link(body, request, db, purpose, *statuses):
        guard(request, purpose, body.email)
        mail_required()
        row = locked_user(db, body.email)
        if row and row.status in statuses:
            issue_link(db, settings, row.id, body.email, purpose)
        audit(db, request, f"{purpose}_requested")
        return {"accepted": True}

    @router.post("/resend-verification", status_code=202)
    def resend(body: Email, request: Request, db: TransactionSession):
        return request_link(body, request, db, "verify", "pending")

    @router.post("/forgot-password", status_code=202)
    def forgot(body: Email, request: Request, db: TransactionSession):
        return request_link(body, request, db, "reset", "active", "pending")

    @router.post("/verify-email")
    def verify(body: Reset, request: Request, db: TransactionSession):
        guard(request, "verify_link")
        row = consume(db, body.token, "verify", "pending")
        encoded = query(
            db,
            "SELECT password_hash FROM noctyrax.credentials WHERE user_id=:id",
            id=row.id,
        ).scalar_one()
        if not verify_password(encoded, body.password.get_secret_value()):
            raise invalid_token()
        query(db, "UPDATE noctyrax.users SET status = 'active' WHERE id = :id", id=row.id)
        audit(db, request, "email_verified", row.id)
        return {"accepted": True}

    @router.post("/login")
    def login(body: Login, request: Request, response: Response, db: TransactionSession):
        guard(request, "login", body.email)
        row = locked_user(db, body.email)
        encoded = (row.password_hash if row else None) or DUMMY_HASH
        valid = verify_password(encoded, body.password.get_secret_value())
        if not valid or not row or row.status != "active" or not row.password_hash:
            audit(db, request, "login_failed")
            db.commit()
            raise denied()
        factor_level = "password"
        if mfa_enabled(db, row.id):
            if body.second_factor is None or not body.second_factor.get_secret_value():
                # No cookie or authenticated grant until both factors are verified.
                return {"mfa_required": True}
            if not consume_factor(db, settings, row.id, body.second_factor.get_secret_value()):
                audit(db, request, "mfa_login_failed", row.id)
                db.commit()
                raise denied()
            factor_level = "mfa"
        if hasher.check_needs_rehash(encoded):
            query(
                db,
                "UPDATE noctyrax.credentials SET password_hash = :hash WHERE user_id = :id",
                id=row.id,
                hash=password_hash(body.password.get_secret_value()),
            )
        previous = request.cookies.get(cookie, "")
        if previous:
            query(
                db,
                """
                UPDATE noctyrax.sessions SET revoked_at = now()
                WHERE digest = :key AND user_id = :user AND revoked_at IS NULL
            """,
                key=digest(previous),
                user=row.id,
            )
        raw, csrf = token(), token()
        query(
            db,
            """
            INSERT INTO noctyrax.sessions(digest,user_id,csrf_digest,idle_until,expires_at,factor_level)
            VALUES (:key,:user,:csrf,now() + interval '30 minutes',now() + interval '12 hours',:level)
        """,
            key=digest(raw),
            user=row.id,
            csrf=digest(csrf),
            level=factor_level,
        )
        audit(db, request, "login_succeeded", row.id)
        response.set_cookie(
            cookie,
            raw,
            httponly=True,
            secure=not settings.auth_local_dev,
            samesite="lax",
            path="/",
            max_age=43200,
        )
        return {"email": row.email, "csrf_token": csrf}

    @router.post("/profile")
    def update_profile(body: DisplayNameUpdate, request: Request, db: TransactionSession):
        row = principal(request, db, csrf=True)
        guard(request, "profile_update", row.email)
        name = body.display_name.strip()
        if any(ord(c) < 32 or 127 <= ord(c) <= 159 for c in name):
            raise AuthError(422, "invalid_profile", "Invalid display name")
        result = db.execute(
            text("SELECT noctyrax.update_my_display_name(:token,:name)"),
            {"token": request.cookies[cookie], "name": name},
        ).scalar_one()
        audit(db, request, "profile_updated", row.id)
        return {"display_name": result}

    @router.get("/me")
    def me(request: Request, db: TransactionSession):
        row = principal(request, db)
        name = db.execute(
            text("SELECT display_name FROM noctyrax.users WHERE id=:id"), {"id": row.id}
        ).scalar_one()
        return {"email": row.email, "id": row.id, "display_name": name}

    @router.post("/csrf")
    def refresh_csrf(request: Request, db: TransactionSession):
        guard(request, "csrf")
        principal(request, db)
        csrf = token()
        query(
            db,
            "UPDATE noctyrax.sessions SET csrf_digest = :csrf WHERE digest = :key",
            csrf=digest(csrf),
            key=digest(request.cookies[cookie]),
        )
        return {"csrf_token": csrf}

    @router.post("/logout")
    def logout(request: Request, response: Response, db: TransactionSession):
        guard(request, "logout")
        row = principal(request, db, csrf=True)
        query(
            db,
            "UPDATE noctyrax.sessions SET revoked_at = now() WHERE digest = :key",
            key=digest(request.cookies[cookie]),
        )
        audit(db, request, "logout", row.id)
        response.delete_cookie(
            cookie,
            path="/",
            secure=not settings.auth_local_dev,
            httponly=True,
            samesite="lax",
        )
        return {"accepted": True}

    def replace_password(db, row, encoded):
        query(
            db,
            "UPDATE noctyrax.credentials SET password_hash = :hash WHERE user_id = :id",
            hash=encoded,
            id=row.id,
        )
        query(
            db,
            """
            UPDATE noctyrax.account_tokens SET consumed_at = now()
            WHERE user_id = :id AND purpose IN ('reset', 'verify') AND consumed_at IS NULL
        """,
            id=row.id,
        )
        revoke(db, row.id)
        enqueue_mail(db, settings, row.email, "security")

    @router.post("/reset-password")
    def reset(body: Reset, request: Request, db: TransactionSession):
        guard(request, "reset_link")
        mail_required()
        row = consume(db, body.token, "reset", "active", "pending")
        replace_password(db, row, password_hash(body.password.get_secret_value()))
        if row.status == "pending":
            query(
                db,
                "UPDATE noctyrax.users SET status = 'active' WHERE id = :id",
                id=row.id,
            )
        audit(db, request, "password_reset", row.id)
        return {"accepted": True}

    @router.post("/change-password")
    def change(body: Change, request: Request, response: Response, db: TransactionSession):
        guard(request, "change_password")
        mail_required()
        row = principal(request, db, csrf=True)
        saved = query(
            db,
            "SELECT password_hash FROM noctyrax.credentials WHERE user_id = :id",
            id=row.id,
        ).scalar_one()
        if not verify_password(saved, body.current_password.get_secret_value()):
            audit(db, request, "password_change_denied", row.id)
            db.commit()
            raise denied()
        replace_password(db, row, password_hash(body.password.get_secret_value()))
        audit(db, request, "password_changed", row.id)
        response.delete_cookie(
            cookie,
            path="/",
            secure=not settings.auth_local_dev,
            httponly=True,
            samesite="lax",
        )
        return {"accepted": True}

    @router.post("/accept-invitation")
    def accept(body: Link, request: Request, db: TransactionSession):
        guard(request, "invite_link")
        current = principal(request, db, csrf=True)
        target = query(
            db,
            """
            SELECT user_id FROM noctyrax.account_tokens WHERE digest = :key AND purpose = 'invite'
        """,
            key=digest(body.token),
        ).scalar_one_or_none()
        if target != current.id:
            raise invalid_token()
        row = consume(db, body.token, "invite", "active")
        audit(db, request, "invitation_accepted", row.id)
        return {"accepted": True}

    def reauthenticate(body, request, db, action, *, factor=False):
        row = principal(request, db, csrf=True)
        guard(request, action, row.email)
        saved = query(
            db,
            "SELECT password_hash FROM noctyrax.credentials WHERE user_id=:id",
            id=row.id,
        ).scalar_one()
        if not verify_password(saved, body.password.get_secret_value()):
            raise denied()
        if factor and not consume_factor(db, settings, row.id, body.code.get_secret_value()):
            raise denied()
        return row

    def factor_changed(db, response, row):
        revoke(db, row.id)
        enqueue_mail(db, settings, row.email, "mfa_security")
        response.delete_cookie(
            cookie,
            path="/",
            secure=not settings.auth_local_dev,
            httponly=True,
            samesite="lax",
        )

    @router.get("/security")
    def security(request: Request, db: TransactionSession):
        row = principal(request, db)
        sessions = (
            query(
                db,
                """
            SELECT public_id AS id, created_at, idle_until, expires_at, factor_level,
                   digest=:current AS "current"
            FROM noctyrax.sessions WHERE user_id=:user AND revoked_at IS NULL
            AND idle_until > clock_timestamp() AND expires_at > clock_timestamp()
            ORDER BY created_at DESC LIMIT 100
        """,
                current=digest(request.cookies[cookie]),
                user=row.id,
            )
            .mappings()
            .all()
        )
        events = (
            query(
                db,
                """
            SELECT kind, created_at FROM noctyrax.auth_events WHERE user_id=:user
            ORDER BY created_at DESC LIMIT 20
        """,
                user=row.id,
            )
            .mappings()
            .all()
        )
        return {
            "mfa_enabled": mfa_enabled(db, row.id),
            "mfa_available": (
                settings.auth_mfa_key is not None and settings.auth_mail_key is not None
            ),
            "sessions": [dict(item) for item in sessions],
            "events": [dict(item) for item in events],
        }

    @router.post("/mfa-start")
    def mfa_start(body: Reauthenticate, request: Request, db: TransactionSession):
        row = reauthenticate(body, request, db, "mfa_start")
        mail_required()
        if mfa_enabled(db, row.id):
            raise AuthError(409, "mfa_enabled", "Multi-factor authentication is already enabled")
        seed = mfa.new_seed()
        encrypted = mfa_cipher(settings).encrypt(seed)
        query(
            db,
            """
            INSERT INTO noctyrax.mfa_totp(user_id,seed_ciphertext,pending_until)
            VALUES (:user,:seed,now()+interval '10 minutes')
            ON CONFLICT(user_id) DO UPDATE SET seed_ciphertext=EXCLUDED.seed_ciphertext,
                pending_until=EXCLUDED.pending_until, last_counter=-1
            WHERE NOT noctyrax.mfa_totp.enabled
        """,
            user=row.id,
            seed=encrypted,
        )
        audit(db, request, "mfa_enrollment_started", row.id)
        return {
            "secret": mfa.display_seed(seed),
            "expires_in": 600,
            "algorithm": "SHA1",
            "digits": 6,
            "period": 30,
        }

    @router.post("/mfa-confirm")
    def mfa_confirm(
        body: FactorProof, request: Request, response: Response, db: TransactionSession
    ):
        row = reauthenticate(body, request, db, "mfa_confirm")
        mail_required()
        pending = query(
            db,
            """
            SELECT seed_ciphertext FROM noctyrax.mfa_totp WHERE user_id=:user
            AND NOT enabled AND pending_until > clock_timestamp()
        """,
            user=row.id,
        ).scalar_one_or_none()
        if pending is None:
            raise AuthError(400, "enrollment_expired", "Start a new enrollment")
        try:
            seed = mfa_cipher(settings).decrypt(bytes(pending))
        except InvalidToken:
            raise AuthError(
                503, "mfa_unavailable", "Multi-factor authentication is unavailable"
            ) from None
        counter = mfa.matching_counter(seed, body.code.get_secret_value(), -1)
        if counter is None:
            raise denied()
        query(
            db,
            """
            UPDATE noctyrax.mfa_totp SET enabled=true,pending_until=NULL,last_counter=:counter
            WHERE user_id=:user
        """,
            user=row.id,
            counter=counter,
        )
        codes = replace_recovery(db, row.id)
        factor_changed(db, response, row)
        audit(db, request, "mfa_enabled", row.id)
        return {"recovery_codes": codes}

    @router.post("/mfa-recovery")
    def mfa_recovery(
        body: FactorProof, request: Request, response: Response, db: TransactionSession
    ):
        row = reauthenticate(body, request, db, "mfa_recovery", factor=True)
        mail_required()
        codes = replace_recovery(db, row.id)
        factor_changed(db, response, row)
        audit(db, request, "mfa_recovery_regenerated", row.id)
        return {"recovery_codes": codes}

    @router.post("/mfa-disable")
    def mfa_disable(
        body: FactorProof, request: Request, response: Response, db: TransactionSession
    ):
        row = reauthenticate(body, request, db, "mfa_disable", factor=True)

        required = query(
            db,
            """
            SELECT mfa_required
            FROM noctyrax.users
            WHERE id = :user
            """,
            user=row.id,
        ).scalar_one()

        if required:
            raise AuthError(
                403,
                "mfa_required_by_policy",
                "Multi-factor authentication is required for this account",
            )

        mail_required()

        query(
            db,
            "DELETE FROM noctyrax.passkeys WHERE user_id=:user",
            user=row.id,
        )
        query(db, "DELETE FROM noctyrax.mfa_recovery WHERE user_id=:user", user=row.id)
        query(db, "DELETE FROM noctyrax.mfa_totp WHERE user_id=:user", user=row.id)

        factor_changed(db, response, row)
        audit(db, request, "mfa_disabled", row.id)
        return {"accepted": True}

    @router.post("/revoke-session")
    def revoke_session(
        body: SessionTarget,
        request: Request,
        response: Response,
        db: TransactionSession,
    ):
        row = principal(request, db, csrf=True)
        guard(request, "revoke_session", row.email)
        target = query(
            db,
            """
            UPDATE noctyrax.sessions SET revoked_at=now()
            WHERE user_id=:user AND public_id=:id AND revoked_at IS NULL RETURNING digest
        """,
            user=row.id,
            id=body.id,
        ).scalar_one_or_none()
        if target is None:
            raise AuthError(404, "session_not_found", "Session not found")
        current = secrets.compare_digest(target, digest(request.cookies[cookie]))
        if current:
            response.delete_cookie(
                cookie,
                path="/",
                secure=not settings.auth_local_dev,
                httponly=True,
                samesite="lax",
            )
        audit(db, request, "session_revoked", row.id)
        return {"current": current}

    from noctyrax.passkeys import attach_passkeys

    attach_passkeys(
        router,
        settings,
        TransactionSession,
        guard,
        principal,
        reauthenticate,
        mail_required,
        factor_changed,
        cookie,
    )
    from noctyrax.organizations import attach_organizations

    attach_organizations(
        router,
        TransactionSession,
        principal,
        guard,
        cookie,
    )
    from noctyrax.invitations import attach_invitations
    from noctyrax.members import attach_members

    attach_invitations(
        router,
        TransactionSession,
        principal,
        guard,
        cookie,
        settings,
        mail_required,
    )
    attach_members(
        router,
        TransactionSession,
        principal,
        guard,
        cookie,
    )
    from noctyrax.teams import attach_teams

    attach_teams(
        router,
        TransactionSession,
        principal,
        guard,
        cookie,
    )
    from noctyrax.telemetry import attach_telemetry

    attach_telemetry(router, TransactionSession, principal, guard, settings)
    return router
