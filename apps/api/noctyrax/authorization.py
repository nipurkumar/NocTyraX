"""Resolve candidate role grants within an authorized tenant transaction."""

from uuid import UUID

from sqlalchemy import text
from sqlalchemy.orm import Session


def candidate_permissions(
    db: Session,
    tenant_id: UUID,
    membership_id: UUID,
) -> frozenset[str]:
    """Return assigned organization grants, not final resource authorization."""

    result = db.scalars(
        text("""
            SELECT DISTINCT p.code
            FROM noctyrax.memberships AS m
            JOIN noctyrax.organizations AS o
                ON o.id = m.tenant_id
            JOIN noctyrax.member_roles AS mr
                ON mr.tenant_id = m.tenant_id
                AND mr.membership_id = m.id
            JOIN noctyrax.roles AS r
                ON r.tenant_id = mr.tenant_id
                AND r.id = mr.role_id
            JOIN noctyrax.role_permissions AS rp
                ON rp.tenant_id = r.tenant_id
                AND rp.role_id = r.id
            JOIN noctyrax.permissions AS p
                ON p.code = rp.permission_code
                AND p.scope = rp.permission_scope
            WHERE m.tenant_id = :tenant
                AND m.id = :member
                AND m.status = 'active'
                AND o.status = 'active'
                AND p.scope = 'organization'
        """),
        {
            "tenant": tenant_id,
            "member": membership_id,
        },
    )

    return frozenset(result)
