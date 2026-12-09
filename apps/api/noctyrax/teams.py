"""Authenticated organization team management."""

from uuid import UUID

from fastapi import Query, Request
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from noctyrax.auth import AuthError


class TeamDetails(BaseModel):
    description: str = Field(max_length=1000)
    lead_id: UUID | None = None


class TeamName(BaseModel):
    name: str = Field(min_length=1, max_length=80)

    @field_validator("name")
    @classmethod
    def normalize_name(cls, value: str) -> str:
        value = value.strip()

        if not value or any(ord(character) < 32 or ord(character) == 127 for character in value):
            raise ValueError("Invalid team name")

        return value


def team_error(exc):
    state = getattr(exc.orig, "sqlstate", None)

    if state == "42501":
        return AuthError(
            403,
            "team_access_denied",
            "Team operation denied",
        )

    if state == "22023":
        return AuthError(
            422,
            "invalid_team_operation",
            "Invalid team operation",
        )

    if state == "23505":
        return AuthError(
            409,
            "team_name_unavailable",
            "Team name is unavailable",
        )

    if state in {"55P03", "40001", "40P01"}:
        return AuthError(
            409,
            "management_conflict",
            "Concurrent management operation. Retry the request.",
        )

    return None


def attach_teams(
    router,
    TransactionSession,
    principal,
    guard,
    cookie,
):
    def manage(
        request,
        db,
        tenant_id,
        operation,
        *,
        team_id=None,
        name=None,
        member_id=None,
    ):
        current = principal(request, db, csrf=True)

        guard(
            request,
            f"team_{operation}",
            current.email,
        )

        try:
            result = (
                db.execute(
                    text("""
                        SELECT *
                        FROM noctyrax.manage_organization_team(
                            :session_token,
                            :tenant,
                            :operation,
                            :team,
                            :name,
                            :member,
                            :request_id
                        )
                    """),
                    {
                        "session_token": request.cookies[cookie],
                        "tenant": tenant_id,
                        "operation": operation,
                        "team": team_id,
                        "name": name,
                        "member": member_id,
                        "request_id": request.state.request_id,
                    },
                )
                .mappings()
                .one()
            )

        except DBAPIError as exc:
            error = team_error(exc)

            if error is not None:
                raise error from None

            raise

        return {
            "team_id": result["team_id"],
            "changed": result["changed"],
        }

    @router.get("/organizations/{tenant_id}/team-candidates")
    def candidates(
        tenant_id: UUID,
        request: Request,
        db: TransactionSession,
        search: str = Query(default="", max_length=100),
        limit: int = Query(default=50, ge=1, le=100),
        offset: int = Query(default=0, ge=0, le=100000),
    ):
        principal(request, db)
        try:
            rows = db.execute(
                text("""
                    SELECT * FROM noctyrax.team_assignment_candidates(
                        :token,:tenant,:search,:limit,:offset
                    )
                """),
                {"token": request.cookies[cookie], "tenant": tenant_id,
                 "search": search.strip(), "limit": limit, "offset": offset},
            ).mappings().all()
        except DBAPIError as exc:
            error = team_error(exc)
            if error is not None:
                raise error from None
            raise
        return {"candidates": [dict(row) for row in rows], "limit": limit, "offset": offset}

    @router.get("/organizations/{tenant_id}/teams")
    def list_teams(
        tenant_id: UUID,
        request: Request,
        db: TransactionSession,
        limit: int = Query(default=50, ge=1, le=100),
        offset: int = Query(default=0, ge=0, le=100000),
    ):
        principal(request, db)

        try:
            teams = (
                db.execute(
                    text("""
                        SELECT *
                        FROM noctyrax.list_team_details(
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
            error = team_error(exc)

            if error is not None:
                raise error from None

            raise

        return {
            "teams": [dict(team) for team in teams],
            "limit": limit,
            "offset": offset,
        }

    @router.post(
        "/organizations/{tenant_id}/teams",
        status_code=201,
    )
    def create_team(
        tenant_id: UUID,
        body: TeamName,
        request: Request,
        db: TransactionSession,
    ):
        return manage(
            request,
            db,
            tenant_id,
            "create",
            name=body.name,
        )

    @router.patch("/organizations/{tenant_id}/teams/{team_id}")
    def rename_team(
        tenant_id: UUID,
        team_id: UUID,
        body: TeamName,
        request: Request,
        db: TransactionSession,
    ):
        return manage(
            request,
            db,
            tenant_id,
            "rename",
            team_id=team_id,
            name=body.name,
        )

    @router.patch("/organizations/{tenant_id}/teams/{team_id}/details")
    def update_details(tenant_id: UUID, team_id: UUID, body: TeamDetails,
                       request: Request, db: TransactionSession):
        current = principal(request, db, csrf=True)
        guard(request, "team_details", current.email)
        try:
            changed = db.scalar(text("""
                SELECT noctyrax.update_team_details(:token,:tenant,:team,:description,:lead,:request_id)
            """), {"token": request.cookies[cookie], "tenant": tenant_id,
                   "team": team_id, "description": body.description.strip(),
                   "lead": body.lead_id, "request_id": request.state.request_id})
        except DBAPIError as exc:
            error = team_error(exc)
            if error is not None:
                raise error from None
            raise
        return {"team_id": team_id, "changed": changed}

    @router.delete("/organizations/{tenant_id}/teams/{team_id}")
    def delete_team(
        tenant_id: UUID,
        team_id: UUID,
        request: Request,
        db: TransactionSession,
    ):
        return manage(
            request,
            db,
            tenant_id,
            "delete",
            team_id=team_id,
        )

    @router.put("/organizations/{tenant_id}/teams/{team_id}/members/{membership_id}")
    def add_team_member(
        tenant_id: UUID,
        team_id: UUID,
        membership_id: UUID,
        request: Request,
        db: TransactionSession,
    ):
        return manage(
            request,
            db,
            tenant_id,
            "add_member",
            team_id=team_id,
            member_id=membership_id,
        )

    @router.delete("/organizations/{tenant_id}/teams/{team_id}/members/{membership_id}")
    def remove_team_member(
        tenant_id: UUID,
        team_id: UUID,
        membership_id: UUID,
        request: Request,
        db: TransactionSession,
    ):
        return manage(
            request,
            db,
            tenant_id,
            "remove_member",
            team_id=team_id,
            member_id=membership_id,
        )
