"""Authenticated organization member management."""

from typing import Literal
from uuid import UUID

from fastapi import Query, Request
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from noctyrax.auth import AuthError


class MemberStatusUpdate(BaseModel):
    status: Literal["active", "suspended"]


class MemberRoleUpdate(BaseModel):
    role_name: str = Field(min_length=1, max_length=80)
    assign: bool


def member_error(exc):
    state = getattr(exc.orig, "sqlstate", None)

    if state == "42501":
        return AuthError(
            403,
            "member_access_denied",
            "Membership operation denied",
        )

    if state == "22023":
        return AuthError(
            422,
            "invalid_member_operation",
            "Invalid membership operation",
        )
    if state in {"55P03", "40001", "40P01"}:
        return AuthError(
            409,
            "management_conflict",
            "Concurrent management operation. Retry the request.",
        )
    return None


def attach_members(
    router,
    TransactionSession,
    principal,
    guard,
    cookie,
):
    @router.get("/organizations/{tenant_id}/members")
    def list_members(
        tenant_id: UUID,
        request: Request,
        db: TransactionSession,
        limit: int = Query(default=50, ge=1, le=100),
        offset: int = Query(default=0, ge=0, le=100000),
    ):
        principal(request, db)

        try:
            members = (
                db.execute(
                    text("""
                        SELECT *
                        FROM noctyrax.list_member_profiles(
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
            error = member_error(exc)

            if error is not None:
                raise error from None

            raise

        return {
            "members": [dict(member) for member in members],
            "limit": limit,
            "offset": offset,
        }

    @router.patch("/organizations/{tenant_id}/members/{membership_id}/status")
    def update_member_status(
        tenant_id: UUID,
        membership_id: UUID,
        body: MemberStatusUpdate,
        request: Request,
        db: TransactionSession,
    ):
        current = principal(request, db, csrf=True)

        guard(
            request,
            "member_status",
            current.email,
        )

        try:
            changed = db.scalar(
                text("""
                    SELECT noctyrax.set_member_status(
                        :session_token,
                        :tenant,
                        :member,
                        :status,
                        :request_id
                    )
                """),
                {
                    "session_token": request.cookies[cookie],
                    "tenant": tenant_id,
                    "member": membership_id,
                    "status": body.status,
                    "request_id": request.state.request_id,
                },
            )

        except DBAPIError as exc:
            error = member_error(exc)

            if error is not None:
                raise error from None

            raise

        return {
            "membership_id": membership_id,
            "status": body.status,
            "changed": changed,
        }

    @router.patch("/organizations/{tenant_id}/members/{membership_id}/roles")
    def update_member_role(
        tenant_id: UUID,
        membership_id: UUID,
        body: MemberRoleUpdate,
        request: Request,
        db: TransactionSession,
    ):
        current = principal(request, db, csrf=True)

        guard(
            request,
            "member_role",
            current.email,
        )

        try:
            changed = db.scalar(
                text("""
                    SELECT noctyrax.change_member_role(
                        :session_token,
                        :tenant,
                        :member,
                        :role_name,
                        :assign,
                        :request_id
                    )
                """),
                {
                    "session_token": request.cookies[cookie],
                    "tenant": tenant_id,
                    "member": membership_id,
                    "role_name": body.role_name,
                    "assign": body.assign,
                    "request_id": request.state.request_id,
                },
            )

        except DBAPIError as exc:
            error = member_error(exc)

            if error is not None:
                raise error from None

            raise

        return {
            "membership_id": membership_id,
            "role_name": body.role_name,
            "assigned": body.assign,
            "changed": changed,
        }

    @router.delete("/organizations/{tenant_id}/members/{membership_id}")
    def remove_member(
        tenant_id: UUID,
        membership_id: UUID,
        request: Request,
        db: TransactionSession,
    ):
        current = principal(request, db, csrf=True)

        guard(
            request,
            "member_remove",
            current.email,
        )

        try:
            changed = db.scalar(
                text("""
                    SELECT noctyrax.remove_organization_member(
                        :session_token,
                        :tenant,
                        :member,
                        :request_id
                    )
                """),
                {
                    "session_token": request.cookies[cookie],
                    "tenant": tenant_id,
                    "member": membership_id,
                    "request_id": request.state.request_id,
                },
            )

        except DBAPIError as exc:
            error = member_error(exc)

            if error is not None:
                raise error from exc

            raise

        return {
            "membership_id": membership_id,
            "status": "removed",
            "changed": changed,
        }
