from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    String,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

SCHEMA = "noctyrax"


class Base(DeclarativeBase):
    pass


class Record:
    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class User(Record, Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("email = lower(btrim(email))", name="ck_user_email_normalized"),
        CheckConstraint("status IN ('pending', 'active', 'disabled')", name="ck_user_status"),
        {"schema": SCHEMA},
    )
    display_name: Mapped[str] = mapped_column(String(100), server_default="")
    email: Mapped[str] = mapped_column(String(320), unique=True)
    status: Mapped[str] = mapped_column(String(16), server_default="pending")


class Organization(Record, Base):
    __tablename__ = "organizations"
    __table_args__ = (
        CheckConstraint("status IN ('active', 'suspended')", name="ck_org_status"),
        CheckConstraint("policy_version >= 1", name="ck_org_policy_version"),
        {"schema": SCHEMA},
    )
    slug: Mapped[str] = mapped_column(String(63), unique=True)
    display_name: Mapped[str] = mapped_column(String(120), server_default="")
    industry: Mapped[str] = mapped_column(String(100), server_default="")
    country: Mapped[str] = mapped_column(String(100), server_default="")
    timezone: Mapped[str] = mapped_column(String(80), server_default="")
    website: Mapped[str] = mapped_column(String(300), server_default="")
    description: Mapped[str] = mapped_column(String(2000), server_default="")
    size: Mapped[str] = mapped_column(String(80), server_default="")
    status: Mapped[str] = mapped_column(String(16), server_default="active")
    policy_version: Mapped[int] = mapped_column(server_default="1")


class Membership(Record, Base):
    __tablename__ = "memberships"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id", name="uq_membership_tenant_id"),
        UniqueConstraint("tenant_id", "user_id", name="uq_membership_tenant_user"),
        CheckConstraint("status IN ('active', 'suspended','removed')", name="ck_membership_status"),
        Index("ix_membership_user", "user_id"),
        {"schema": SCHEMA},
    )
    tenant_id: Mapped[UUID] = mapped_column(ForeignKey(f"{SCHEMA}.organizations.id"))
    user_id: Mapped[UUID] = mapped_column(ForeignKey(f"{SCHEMA}.users.id"))
    status: Mapped[str] = mapped_column(String(16), server_default="active")


class AuditEvent(Record, Base):
    __tablename__ = "audit_events"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id", name="uq_audit_tenant_id"),
        ForeignKeyConstraint(
            ["tenant_id", "actor_id"],
            [f"{SCHEMA}.memberships.tenant_id", f"{SCHEMA}.memberships.id"],
        ),
        CheckConstraint("outcome IN ('allowed', 'denied', 'failed')", name="ck_audit_outcome"),
        Index("ix_audit_tenant_created", "tenant_id", "created_at", "id"),
        {"schema": SCHEMA},
    )
    tenant_id: Mapped[UUID] = mapped_column(ForeignKey(f"{SCHEMA}.organizations.id"))
    actor_id: Mapped[UUID] = mapped_column(Uuid)
    action: Mapped[str] = mapped_column(String(64))
    outcome: Mapped[str] = mapped_column(String(16))
    request_id: Mapped[UUID] = mapped_column(Uuid)


class OutboxEvent(Record, Base):
    __tablename__ = "outbox"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id", name="uq_outbox_tenant_id"),
        UniqueConstraint("tenant_id", "event_key", name="uq_outbox_event_key"),
        Index("ix_outbox_due", "tenant_id", "next_attempt_at", "id"),
        {"schema": SCHEMA},
    )
    tenant_id: Mapped[UUID] = mapped_column(ForeignKey(f"{SCHEMA}.organizations.id"))
    event_key: Mapped[str] = mapped_column(String(160))
    type: Mapped[str] = mapped_column(String(80))
    payload: Mapped[dict] = mapped_column(JSONB)
    next_attempt_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
    )
    lease_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
