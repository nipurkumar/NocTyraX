"""Authenticated organization invitation management."""

from uuid import UUID

from fastapi import Query, Request
from pydantic import Field
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from noctyrax.auth import AuthError, Email, Link, token
from noctyrax.mail import enqueue_mail
from noctyrax.roles import ROLE_TEMPLATES


class InvitationCreate(Email):
    role_name: str = Field(min_length=1, max_length=80)


def invitation_error(exc):
    state = getattr(exc.orig, "sqlstate", None)

    if state == "42501":
        return AuthError(
            403,
            "invitation_access_denied",
            "Invitation operation denied",
        )

    if state == "23505":
        return AuthError(
            409,
            "invitation_unavailable",
            "Invitation could not be created",
        )

    if state == "22023":
        return AuthError(
            422,
            "invalid_invitation",
            "Invalid invitation request",
        )
    if state in {"55P03", "40001", "40P01"}:
        return AuthError(
            409,
            "management_conflict",
            "Concurrent management operation. Retry the request.",
        )
    return None


def attach_invitations(
    router,
    TransactionSession,
    principal,
    guard,
    cookie,
    settings,
    mail_required,
):
    @router.post(
        "/organizations/{tenant_id}/invitations",
        status_code=201,
    )
    def create_invitation(
        tenant_id: UUID,
        body: InvitationCreate,
        request: Request,
        db: TransactionSession,
    ):
        current = principal(request, db, csrf=True)
        guard(request, "organization_invite", current.email)
        mail_required()

        if (
            body.role_name not in ROLE_TEMPLATES
            or body.role_name == "Organization Administrator"
            or body.email == current.email
        ):
            raise AuthError(
                403,
                "invitation_access_denied",
                "Invitation operation denied",
            )

        raw = token()

        try:
            invitation_id = db.execute(
                text("""
                    SELECT noctyrax.issue_organization_invitation(
                        :session_token,
                        :tenant,
                        :email,
                        :role_name,
                        :invitation_token,
                        :request_id
                    )
                """),
                {
                    "session_token": request.cookies[cookie],
                    "tenant": tenant_id,
                    "email": body.email,
                    "role_name": body.role_name,
                    "invitation_token": raw,
                    "request_id": request.state.request_id,
                },
            ).scalar_one()
        except DBAPIError as exc:
            error = invitation_error(exc)
            if error is not None:
                raise error from None
            raise

        enqueue_mail(
            db,
            settings,
            body.email,
            "organization_invite",
            raw,
        )

        return {
            "id": invitation_id,
            "status": "pending",
            "role_name": body.role_name,
        }

    @router.delete("/organizations/{tenant_id}/invitations/{invitation_id}")
    def revoke_invitation(
        tenant_id: UUID,
        invitation_id: UUID,
        request: Request,
        db: TransactionSession,
    ):
        current = principal(request, db, csrf=True)
        guard(request, "invitation_revoke", current.email)

        try:
            db.execute(
                text("""
                    SELECT noctyrax.revoke_organization_invitation(
                        :session_token,
                        :tenant,
                        :invitation,
                        :request_id
                    )
                """),
                {
                    "session_token": request.cookies[cookie],
                    "tenant": tenant_id,
                    "invitation": invitation_id,
                    "request_id": request.state.request_id,
                },
            ).scalar_one()
        except DBAPIError as exc:
            error = invitation_error(exc)
            if error is not None:
                raise error from None
            raise

        return {"revoked": True}

    @router.post("/organizations/invitations/accept")
    def accept_invitation(
        body: Link,
        request: Request,
        db: TransactionSession,
    ):
        current = principal(request, db, csrf=True)

        guard(
            request,
            "invitation_accept",
            current.email,
        )

        try:
            tenant_id = db.execute(
                text("""
                    SELECT noctyrax.accept_organization_invitation(
                        :session_token,
                        :invitation_token,
                        :request_id
                    )
                """),
                {
                    "session_token": request.cookies[cookie],
                    "invitation_token": body.token,
                    "request_id": request.state.request_id,
                },
            ).scalar_one()
        except DBAPIError as exc:
            error = invitation_error(exc)
            if error is not None:
                raise error from None
            raise

        return {
            "accepted": True,
            "organization_id": tenant_id,
        }

    @router.get("/organizations/{tenant_id}/invitations")
    def list_invitations(
        tenant_id: UUID,
        request: Request,
        db: TransactionSession,
        limit: int = Query(default=50, ge=1, le=100),
        offset: int = Query(default=0, ge=0, le=100000),
    ):
        principal(request, db)

        try:
            invitations = (
                db.execute(
                    text("""
                        SELECT *
                        FROM noctyrax.list_organization_invitations(
                            :session_token,
                            :tenant,
                            :limit,
                            :offset
                        )
                    """),
                    {
                        "session_token": request.cookies[cookie],
                        "tenant": tenant_id,
                        "limit": limit,
                        "offset": offset,
                    },
                )
                .mappings()
                .all()
            )

        except DBAPIError as exc:
            error = invitation_error(exc)

            if error is not None:
                raise error from None

            raise

        return {
            "invitations": [dict(invitation) for invitation in invitations],
            "limit": limit,
            "offset": offset,
        }
