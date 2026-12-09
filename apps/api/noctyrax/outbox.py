from uuid import UUID

from sqlalchemy import insert
from sqlalchemy.orm import Session

from noctyrax.models import OutboxEvent


def enqueue(
    session: Session,
    *,
    tenant_id: UUID,
    event_key: str,
    event_type: str,
    payload: dict,
) -> None:
    """Write a versioned internal event within the caller's domain transaction."""
    session.execute(
        insert(OutboxEvent.__table__)
        .inline()
        .values(
            tenant_id=tenant_id,
            event_key=event_key,
            type=event_type,
            payload=payload,
        )
    )
