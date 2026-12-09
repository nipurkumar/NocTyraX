import json
import re
from urllib.parse import urlsplit

from fastapi import Request, Response
from pydantic import BaseModel, Field
from redis.exceptions import RedisError
from webauthn import (
    generate_authentication_options,
    generate_registration_options,
    options_to_json,
    verify_authentication_response,
    verify_registration_response,
)
from webauthn.helpers import (
    base64url_to_bytes,
    parse_authentication_credential_json,
    parse_registration_credential_json,
)
from webauthn.helpers.exceptions import WebAuthnException
from webauthn.helpers.structs import (
    AttestationConveyancePreference,
    AuthenticatorSelectionCriteria,
    PublicKeyCredentialDescriptor,
    ResidentKeyRequirement,
    UserVerificationRequirement,
)

from noctyrax.auth import (
    AuthError,
    FactorProof,
    SessionTarget,
    audit,
    denied,
    digest,
    mfa_enabled,
    query,
    token,
)

CHALLENGE_TTL = 180
MAX_PASSKEYS = 10


class RegistrationStart(FactorProof):
    name: str = Field(min_length=1, max_length=80)


class PasskeyFinish(BaseModel):
    flow: str = Field(
        min_length=43,
        max_length=43,
        pattern=r"^[A-Za-z0-9_-]+$",
    )
    credential: dict = Field(max_length=12)


class PasskeyRemove(FactorProof, SessionTarget):
    pass


def rp_id(settings):
    host = urlsplit(settings.auth_origin).hostname
    if not host or host == "127.0.0.1":
        raise AuthError(
            503,
            "passkey_unavailable",
            "Passkeys require localhost or a configured HTTPS domain",
        )
    return host


def challenge_key(kind, flow):
    return f"ntx:passkey:{kind}:{digest(flow)}"


def save_challenge(request, kind, data):
    flow = token()
    try:
        saved = request.app.state.redis.set(
            challenge_key(kind, flow),
            json.dumps(data),
            ex=CHALLENGE_TTL,
            nx=True,
        )
    except RedisError:
        raise AuthError(503, "passkey_unavailable", "Try again shortly") from None
    if not saved:
        raise AuthError(503, "passkey_unavailable", "Try again shortly")
    return flow


def consume_challenge(request, kind, flow):
    try:
        raw = request.app.state.redis.getdel(challenge_key(kind, flow))
    except RedisError:
        raise AuthError(503, "passkey_unavailable", "Try again shortly") from None

    if raw is None:
        raise AuthError(
            400,
            "challenge_expired",
            "Passkey request expired. Start again.",
        )
    return json.loads(raw)


def require_totp(body):
    if not re.fullmatch(r"[0-9]{6}", body.code.get_secret_value()):
        raise denied()


def attach_passkeys(
    router,
    settings,
    TransactionSession,
    guard,
    principal,
    reauthenticate,
    mail_required,
    factor_changed,
    cookie,
):
    @router.get("/passkeys")
    def list_passkeys(request: Request, db: TransactionSession):
        row = principal(request, db)
        records = (
            query(
                db,
                """
            SELECT id, name, created_at, last_used_at
            FROM noctyrax.passkeys
            WHERE user_id=:user
            ORDER BY created_at DESC
            """,
                user=row.id,
            )
            .mappings()
            .all()
        )

        return {
            "available": (
                urlsplit(settings.auth_origin).hostname != "127.0.0.1"
                and settings.auth_mfa_key is not None
                and settings.auth_mail_key is not None
            ),
            "mfa_enabled": mfa_enabled(db, row.id),
            "passkeys": [dict(item) for item in records],
        }

    @router.post("/passkey-register-start")
    def register_start(
        body: RegistrationStart,
        request: Request,
        db: TransactionSession,
    ):
        require_totp(body)
        domain = rp_id(settings)
        mail_required()

        row = reauthenticate(
            body,
            request,
            db,
            "passkey_register_start",
            factor=True,
        )

        existing = query(
            db,
            """
            SELECT credential_id, rp_id
            FROM noctyrax.passkeys
            WHERE user_id=:user
            """,
            user=row.id,
        ).all()

        if len(existing) >= MAX_PASSKEYS:
            raise AuthError(409, "passkey_limit", "Passkey limit reached")

        name = body.name.strip()
        if not name:
            raise AuthError(422, "invalid_name", "Enter a passkey name")

        options = generate_registration_options(
            rp_id=domain,
            rp_name="NocTyraX",
            user_id=row.id.bytes,
            user_name=row.email,
            user_display_name=row.email,
            timeout=120000,
            attestation=AttestationConveyancePreference.NONE,
            authenticator_selection=AuthenticatorSelectionCriteria(
                resident_key=ResidentKeyRequirement.REQUIRED,
                require_resident_key=True,
                user_verification=UserVerificationRequirement.REQUIRED,
            ),
            exclude_credentials=[
                PublicKeyCredentialDescriptor(id=bytes(item.credential_id))
                for item in existing
                if item.rp_id == domain
            ],
        )

        public = json.loads(options_to_json(options))

        flow = save_challenge(
            request,
            "register",
            {
                "challenge": public["challenge"],
                "user": str(row.id),
                "session": digest(request.cookies[cookie]),
                "name": name,
                "rp": domain,
                "origin": settings.auth_origin,
            },
        )

        return {"flow": flow, "options": public}

    @router.post("/passkey-register-finish")
    def register_finish(
        body: PasskeyFinish,
        request: Request,
        response: Response,
        db: TransactionSession,
    ):
        row = principal(request, db, csrf=True)
        guard(request, "passkey_register_finish", row.email)
        mail_required()

        pending = consume_challenge(request, "register", body.flow)

        if (
            pending["user"] != str(row.id)
            or pending["session"] != digest(request.cookies[cookie])
            or pending["rp"] != rp_id(settings)
            or pending["origin"] != settings.auth_origin
            or not mfa_enabled(db, row.id)
        ):
            raise denied()

        count = query(
            db,
            """
            SELECT count(*) FROM noctyrax.passkeys
            WHERE user_id=:user
            """,
            user=row.id,
        ).scalar_one()

        if count >= MAX_PASSKEYS:
            raise AuthError(409, "passkey_limit", "Passkey limit reached")

        try:
            credential = parse_registration_credential_json(body.credential)

            verified = verify_registration_response(
                credential=credential,
                expected_challenge=base64url_to_bytes(pending["challenge"]),
                expected_rp_id=pending["rp"],
                expected_origin=pending["origin"],
                require_user_verification=True,
            )
        except (WebAuthnException, ValueError, TypeError, KeyError):
            raise denied() from None

        if (
            not 1 <= len(verified.credential_id) <= 1023
            or not 1 <= len(verified.credential_public_key) <= 8192
        ):
            raise denied()

        saved = query(
            db,
            """
            INSERT INTO noctyrax.passkeys(
                user_id, credential_id, public_key,
                rp_id, name, sign_count
            )
            VALUES (:user,:credential,:key,:rp,:name,:count)
            ON CONFLICT (credential_id) DO NOTHING
            RETURNING id
            """,
            user=row.id,
            credential=verified.credential_id,
            key=verified.credential_public_key,
            rp=pending["rp"],
            name=pending["name"],
            count=verified.sign_count,
        ).scalar_one_or_none()

        if saved is None:
            raise AuthError(409, "credential_exists", "Passkey already registered")

        factor_changed(db, response, row)
        audit(db, request, "passkey_registered", row.id)

        return {"accepted": True}

    @router.post("/passkey-login-start")
    def login_start(request: Request):
        guard(request, "passkey_login_start")
        domain = rp_id(settings)

        options = generate_authentication_options(
            rp_id=domain,
            timeout=120000,
            user_verification=UserVerificationRequirement.REQUIRED,
        )

        public = json.loads(options_to_json(options))

        flow = save_challenge(
            request,
            "login",
            {
                "challenge": public["challenge"],
                "rp": domain,
                "origin": settings.auth_origin,
            },
        )

        return {"flow": flow, "options": public}

    @router.post("/passkey-login-finish")
    def login_finish(
        body: PasskeyFinish,
        request: Request,
        response: Response,
        db: TransactionSession,
    ):
        guard(request, "passkey_login_finish")

        pending = consume_challenge(request, "login", body.flow)

        if pending["rp"] != rp_id(settings) or pending["origin"] != settings.auth_origin:
            raise denied()

        try:
            credential = parse_authentication_credential_json(body.credential)
        except (WebAuthnException, ValueError, TypeError, KeyError):
            raise denied() from None

        row = query(
            db,
            """
            SELECT u.id, u.email, u.status
            FROM noctyrax.users u
            JOIN noctyrax.passkeys p ON p.user_id=u.id
            WHERE p.credential_id=:credential AND p.rp_id=:rp
            FOR UPDATE OF u
            """,
            credential=credential.raw_id,
            rp=pending["rp"],
        ).one_or_none()

        if not row or row.status != "active":
            raise denied()

        guard(request, "passkey_login_account", row.email)

        if not mfa_enabled(db, row.id):
            raise denied()

        saved = query(
            db,
            """
            SELECT id, public_key, sign_count
            FROM noctyrax.passkeys
            WHERE user_id=:user AND credential_id=:credential
              AND rp_id=:rp
            """,
            user=row.id,
            credential=credential.raw_id,
            rp=pending["rp"],
        ).one_or_none()

        if not saved or credential.response.user_handle != row.id.bytes:
            raise denied()

        try:
            verified = verify_authentication_response(
                credential=credential,
                expected_challenge=base64url_to_bytes(pending["challenge"]),
                expected_rp_id=pending["rp"],
                expected_origin=pending["origin"],
                credential_public_key=bytes(saved.public_key),
                credential_current_sign_count=saved.sign_count,
                require_user_verification=True,
            )
        except (WebAuthnException, ValueError, TypeError, KeyError):
            raise denied() from None

        query(
            db,
            """
            UPDATE noctyrax.passkeys
            SET sign_count=:count, last_used_at=now()
            WHERE id=:id AND user_id=:user
            """,
            count=verified.new_sign_count,
            id=saved.id,
            user=row.id,
        )

        previous = request.cookies.get(cookie, "")
        if previous:
            query(
                db,
                """
                UPDATE noctyrax.sessions SET revoked_at=now()
                WHERE digest=:key AND user_id=:user
                  AND revoked_at IS NULL
                """,
                key=digest(previous),
                user=row.id,
            )

        raw, csrf = token(), token()

        query(
            db,
            """
            INSERT INTO noctyrax.sessions(
                digest,user_id,csrf_digest,
                idle_until,expires_at,factor_level
            )
            VALUES (
                :key,:user,:csrf,
                now()+interval '30 minutes',
                now()+interval '12 hours','mfa'
            )
            """,
            key=digest(raw),
            user=row.id,
            csrf=digest(csrf),
        )

        audit(db, request, "passkey_login_succeeded", row.id)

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

    @router.post("/passkey-remove")
    def remove(
        body: PasskeyRemove,
        request: Request,
        response: Response,
        db: TransactionSession,
    ):
        require_totp(body)
        mail_required()

        row = reauthenticate(
            body,
            request,
            db,
            "passkey_remove",
            factor=True,
        )

        removed = query(
            db,
            """
            DELETE FROM noctyrax.passkeys
            WHERE id=:id AND user_id=:user
            RETURNING id
            """,
            id=body.id,
            user=row.id,
        ).scalar_one_or_none()

        if removed is None:
            raise AuthError(404, "passkey_not_found", "Passkey not found")

        factor_changed(db, response, row)
        audit(db, request, "passkey_removed", row.id)

        return {"accepted": True}
