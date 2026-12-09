"""Authenticated tenant-scoped organization branding endpoints."""

import base64
from uuid import UUID

from fastapi import Request, Response
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from noctyrax.access import organization_context
from noctyrax.auth import AuthError
from noctyrax.branding import MAX_ENCODED_BYTES, normalize_logo
from noctyrax.db import AccessDenied
from noctyrax.roles import PRIVILEGED_PERMISSIONS


class LogoUpload(BaseModel):
    image: str = Field(
        min_length=1,
        max_length=MAX_ENCODED_BYTES,
    )


def attach_organization_branding(
    router,
    TransactionSession,
    principal,
    guard,
    cookie,
):
    def get_context(db, request, tenant_id, csrf=False):
        current = principal(request, db, csrf=csrf)

        try:
            context = organization_context(
                db,
                user_id=current.id,
                tenant_id=tenant_id,
                factor_level=current.factor_level,
            )
        except AccessDenied:
            raise AuthError(
                403,
                "organization_access_denied",
                "Organization access denied",
            ) from None

        return current, context

    def require_manager(context):
        if "organization.manage" not in context.grants:
            raise AuthError(
                403,
                "branding_access_denied",
                "Branding access denied",
            )

        if not context.mfa_enrolled or context.factor_level != "mfa":
            raise AuthError(
                403,
                "mfa_required",
                "Multi-factor authentication required",
            )

    def save_logo(db, request, tenant_id, logo):
        try:
            db.execute(
                text("""
                    SELECT noctyrax.update_organization_logo(
                        :token,
                        :tenant,
                        :logo,
                        :request
                    )
                """),
                {
                    "token": request.cookies[cookie],
                    "tenant": tenant_id,
                    "logo": logo,
                    "request": request.state.request_id,
                },
            )
        except DBAPIError as exc:
            if getattr(exc.orig, "sqlstate", None) == "42501":
                raise AuthError(
                    403,
                    "branding_access_denied",
                    "Branding access denied",
                ) from None
            raise

    @router.get("/organizations/{tenant_id}/branding")
    def get_branding(
        tenant_id: UUID,
        request: Request,
        response: Response,
        db: TransactionSession,
    ):
        _, context = get_context(
            db,
            request,
            tenant_id,
        )

        privileged = bool(context.grants & PRIVILEGED_PERMISSIONS)

        if privileged and (not context.mfa_enrolled or context.factor_level != "mfa"):
            raise AuthError(
                403,
                "mfa_required",
                "Multi-factor authentication required",
            )

        row = (
            db.execute(
                text("""
                SELECT
                    display_name,
                    logo_png,
                    logo_updated_at
                FROM noctyrax.organizations
                WHERE id = :tenant
                    AND status = 'active'
            """),
                {"tenant": tenant_id},
            )
            .mappings()
            .one_or_none()
        )

        if row is None:
            raise AuthError(
                403,
                "organization_access_denied",
                "Organization access denied",
            )

        response.headers["Cache-Control"] = "no-store"

        return {
            "display_name": row["display_name"],
            "logo": (
                base64.b64encode(bytes(row["logo_png"])).decode("ascii")
                if row["logo_png"] is not None
                else None
            ),
            "updated_at": row["logo_updated_at"],
        }

    @router.put("/organizations/{tenant_id}/branding")
    def upload_logo(
        tenant_id: UUID,
        body: LogoUpload,
        request: Request,
        db: TransactionSession,
    ):
        current, context = get_context(
            db,
            request,
            tenant_id,
            csrf=True,
        )

        require_manager(context)

        guard(
            request,
            "organization_branding",
            current.email,
        )

        logo = normalize_logo(body.image)

        save_logo(
            db,
            request,
            tenant_id,
            logo,
        )

        return {"updated": True}

    @router.delete("/organizations/{tenant_id}/branding")
    def remove_logo(
        tenant_id: UUID,
        request: Request,
        db: TransactionSession,
    ):
        current, context = get_context(
            db,
            request,
            tenant_id,
            csrf=True,
        )

        require_manager(context)

        guard(
            request,
            "organization_branding",
            current.email,
        )

        save_logo(
            db,
            request,
            tenant_id,
            None,
        )

        return {"removed": True}
