from uuid import UUID

from sqlalchemy.orm import Session

from noctyrax.models import AuditEvent


def record_audit(
    session: Session,
    *,
    tenant_id: UUID,
    actor_id: UUID,
    action: str,
    outcome: str,
    request_id: UUID,
) -> None:
    """Append a metadata-only event in the caller's domain transaction."""
    session.add(
        AuditEvent(
            tenant_id=tenant_id,
            actor_id=actor_id,
            action=action,
            outcome=outcome,
            request_id=request_id,
        )
    )
