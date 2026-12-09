"""Discover organizations belonging to a verified session."""

from sqlalchemy import text
from sqlalchemy.orm import Session


def list_organizations(
    db: Session,
    *,
    session_token: str,
) -> list[dict]:
    rows = db.execute(
        text("""
            SELECT *
            FROM noctyrax.list_my_organizations(
                :session_token
            )
            ORDER BY slug, organization_id
        """),
        {"session_token": session_token},
    ).mappings()

    return [dict(row) for row in rows]
