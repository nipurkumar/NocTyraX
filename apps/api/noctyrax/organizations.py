"""Authenticated organization access and provisioning endpoints."""

import json
from uuid import UUID

from fastapi import Request
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from noctyrax.access import organization_context
from noctyrax.auth import AuthError, mfa_enabled
from noctyrax.db import AccessDenied
from noctyrax.directory import list_organizations
from noctyrax.organization_branding import attach_organization_branding
from noctyrax.provisioning import create_organization
from noctyrax.roles import PRIVILEGED_PERMISSIONS


class OrganizationProfile(BaseModel):
    display_name: str = Field(default="", max_length=120)
    industry: str = Field(default="", max_length=100)
    country: str = Field(default="", max_length=100)
    timezone: str = Field(default="", max_length=80)
    website: str = Field(default="", max_length=300)
    description: str = Field(default="", max_length=2000)
    size: str = Field(default="", max_length=80)


class OrganizationCreate(OrganizationProfile):
    slug: str = Field(
        min_length=3,
        max_length=63,
        pattern=r"^[a-z0-9]+(-[a-z0-9]+)*$",
    )


def attach_organizations(
    router,
    TransactionSession,
    principal,
    guard,
    cookie,
):

    attach_organization_branding(
        router,
        TransactionSession,
        principal,
        guard,
        cookie,
    )

    def save_profile(db, request, tenant_id, body):
        profile = {
            key: value.strip()
            for key, value in body.model_dump(include=set(OrganizationProfile.model_fields)).items()
        }
        if not profile["display_name"]:
            raise AuthError(422, "invalid_profile", "Organization name required")
        try:
            db.execute(
                text(
                    "SELECT noctyrax.update_org_profile(:token,:tenant,CAST(:profile AS jsonb),:request)"
                ),
                {
                    "token": request.cookies[cookie],
                    "tenant": tenant_id,
                    "profile": json.dumps(profile),
                    "request": request.state.request_id,
                },
            )
        except DBAPIError as exc:
            if getattr(exc.orig, "sqlstate", None) == "42501":
                raise AuthError(
                    403, "organization_access_denied", "Organization access denied"
                ) from None
            raise

    @router.patch("/organizations/{tenant_id}/profile")
    def update_profile(
        tenant_id: UUID, body: OrganizationProfile, request: Request, db: TransactionSession
    ):
        current = principal(request, db, csrf=True)
        guard(request, "organization_profile", current.email)
        save_profile(db, request, tenant_id, body)
        return {"updated": True}

    @router.get("/organizations/{tenant_id}/summary")
    def summary(tenant_id: UUID, request: Request, db: TransactionSession):
        principal(request, db)
        try:
            return db.scalar(
                text("SELECT noctyrax.organization_summary(:token,:tenant)"),
                {"token": request.cookies[cookie], "tenant": tenant_id},
            )
        except DBAPIError as exc:
            if getattr(exc.orig, "sqlstate", None) == "42501":
                raise AuthError(
                    403, "organization_access_denied", "Organization access denied"
                ) from None
            raise

    @router.get("/organizations")
    def discover_organizations(
        request: Request,
        db: TransactionSession,
    ):
        principal(request, db)

        try:
            organizations = list_organizations(
                db,
                session_token=request.cookies[cookie],
            )
        except DBAPIError as exc:
            if getattr(exc.orig, "sqlstate", None) == "42501":
                raise AuthError(
                    403,
                    "organization_access_denied",
                    "Organization access denied",
                ) from None

            raise

        return {"organizations": organizations}

    @router.post("/organizations", status_code=201)
    def provision_organization(
        body: OrganizationCreate,
        request: Request,
        db: TransactionSession,
    ):
        current = principal(request, db, csrf=True)

        guard(
            request,
            "organization_create",
            current.email,
        )

        if current.factor_level != "mfa" or not mfa_enabled(db, current.id):
            raise AuthError(
                403,
                "mfa_required",
                "Multi-factor authentication required",
            )

        try:
            tenant_id = create_organization(
                db,
                session_token=request.cookies[cookie],
                slug=body.slug,
            )
        except DBAPIError as exc:
            state = getattr(exc.orig, "sqlstate", None)

            if state == "23505":
                raise AuthError(
                    409,
                    "organization_unavailable",
                    "Organization could not be created",
                ) from None

            if state == "42501":
                raise AuthError(
                    403,
                    "organization_access_denied",
                    "Organization creation denied",
                ) from None

            raise

        if body.display_name.strip():
            save_profile(db, request, tenant_id, body)

        return {
            "id": tenant_id,
            "slug": body.slug,
            "status": "active",
        }

    @router.get("/organizations/{tenant_id}/roles")
    def organization_roles(tenant_id: UUID, request: Request, db: TransactionSession):
        current = principal(request, db)
        try:
            context = organization_context(
                db, user_id=current.id, tenant_id=tenant_id, factor_level=current.factor_level
            )
        except AccessDenied:
            raise AuthError(
                403, "organization_access_denied", "Organization access denied"
            ) from None
        if (
            "roles.manage" not in context.grants
            or not context.mfa_enrolled
            or context.factor_level != "mfa"
        ):
            raise AuthError(403, "role_access_denied", "Role access denied")
        rows = (
            db.execute(
                text("""
            SELECT r.name, ARRAY(SELECT rp.permission_code FROM noctyrax.role_permissions rp
              WHERE rp.tenant_id=r.tenant_id AND rp.role_id=r.id ORDER BY rp.permission_code) AS grants,
              (SELECT count(*) FROM noctyrax.member_roles mr JOIN noctyrax.memberships m
               ON m.tenant_id=mr.tenant_id AND m.id=mr.membership_id
               WHERE mr.tenant_id=r.tenant_id AND mr.role_id=r.id AND m.status='active') AS member_count
            FROM noctyrax.roles r WHERE r.tenant_id=:tenant ORDER BY r.name
        """),
                {"tenant": tenant_id},
            )
            .mappings()
            .all()
        )
        permissions = (
            db.execute(
                text(
                    "SELECT code, description FROM noctyrax.permissions WHERE scope='organization' ORDER BY code"
                )
            )
            .mappings()
            .all()
        )
        return {
            "roles": [dict(row) for row in rows],
            "permissions": [dict(row) for row in permissions],
            "privileged": sorted(PRIVILEGED_PERMISSIONS),
        }

    @router.get("/organizations/{tenant_id}/access")
    def organization_access(
        tenant_id: UUID,
        request: Request,
        db: TransactionSession,
    ):
        current = principal(request, db)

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

        privileged = bool(context.grants & PRIVILEGED_PERMISSIONS)

        if privileged and (not context.mfa_enrolled or context.factor_level != "mfa"):
            raise AuthError(
                403,
                "mfa_required",
                "Multi-factor authentication required",
            )

        organization = (
            db.execute(
                text("""
                SELECT id, slug, policy_version, display_name, industry, country, timezone, website, description, size
                FROM noctyrax.organizations
                WHERE id = :tenant
                    AND status = 'active'
            """),
                {"tenant": tenant_id},
            )
            .mappings()
            .one_or_none()
        )

        if organization is None:
            raise AuthError(
                403,
                "organization_access_denied",
                "Organization access denied",
            )

        return {
            "organization": dict(organization),
            "membership_id": context.membership_id,
            "permissions": sorted(context.grants),
            "factor_level": context.factor_level,
            "mfa_enrolled": context.mfa_enrolled,
            "privileged": privileged,
        }
