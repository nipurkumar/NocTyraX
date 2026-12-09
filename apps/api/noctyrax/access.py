"""Construct organization access contexts from verified server identities."""

from uuid import UUID

from sqlalchemy import text
from sqlalchemy.orm import Session

from noctyrax.authorization import candidate_permissions
from noctyrax.db import (
    VerifiedIdentity,
    assert_runtime,
    establish_tenant_context,
)
from noctyrax.policy import AccessContext


def organization_context(
    db: Session,
    *,
    user_id: UUID,
    tenant_id: UUID,
    factor_level: str,
) -> AccessContext:
    """Build a trusted context within the authenticated transaction."""

    assert_runtime(db)

    membership_id = establish_tenant_context(
        db,
        VerifiedIdentity(user_id),
        tenant_id,
    )

    grants = candidate_permissions(
        db,
        tenant_id,
        membership_id,
    )

    enrolled = db.scalar(
        text("""
            SELECT EXISTS (
                SELECT 1
                FROM noctyrax.mfa_totp
                WHERE user_id = :user
                AND enabled
            )
        """),
        {"user": user_id},
    )

    return AccessContext(
        user_id=user_id,
        tenant_id=tenant_id,
        membership_id=membership_id,
        grants=grants,
        factor_level=factor_level,
        mfa_enrolled=bool(enrolled),
    )
