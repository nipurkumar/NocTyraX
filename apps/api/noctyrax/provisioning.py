"""Controlled organization provisioning service."""

from uuid import UUID

from sqlalchemy import text
from sqlalchemy.orm import Session


def create_organization(
    db: Session,
    *,
    session_token: str,
    slug: str,
) -> UUID:
    """Provision through the restricted database function."""

    return db.execute(
        text("""
            SELECT noctyrax.create_organization(
                :session_token,
                :slug
            )
        """),
        {
            "session_token": session_token,
            "slug": slug,
        },
    ).scalar_one()
