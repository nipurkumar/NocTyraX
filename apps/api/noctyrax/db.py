from contextlib import contextmanager
from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import create_engine, select, text
from sqlalchemy.orm import Session

from noctyrax.models import Membership, Organization

RUNTIME_CHECK = text("""
    SELECT current_user = 'noctyrax_runtime'
        AND session_user = current_user
        AND current_setting('row_security') = 'on'
        AND NOT EXISTS (
            SELECT FROM pg_roles AS r
            WHERE pg_has_role(current_user, r.oid, 'MEMBER')
              AND (r.rolsuper OR r.rolbypassrls OR r.rolcreaterole
                   OR r.rolcreatedb OR r.rolreplication OR r.rolname = 'noctyrax_owner')
        )
        AND (SELECT count(*) = 4
             FROM pg_class AS c JOIN pg_namespace AS n ON n.oid = c.relnamespace
             WHERE n.nspname = 'noctyrax'
               AND c.relname IN ('organizations', 'memberships', 'audit_events', 'outbox')
               AND c.relrowsecurity AND c.relforcerowsecurity
               AND NOT pg_has_role(current_user, c.relowner, 'MEMBER'))
        AND (SELECT count(*) = 4 FROM pg_policies
             WHERE schemaname = 'noctyrax' AND policyname = 'tenant_scope'
               AND tablename IN ('organizations', 'memberships', 'audit_events', 'outbox'))
""")


def runtime_engine(url: str, *, pool_size: int = 4, max_overflow: int = 4):
    return create_engine(
        url, pool_size=pool_size, max_overflow=max_overflow, pool_timeout=2, pool_pre_ping=True,
        hide_parameters=True,
        connect_args={
            "connect_timeout": 2,
            "options": "-c timezone=UTC -c statement_timeout=3000 -c row_security=on",
        },
    )


def assert_runtime(session: Session) -> None:
    if session.scalar(RUNTIME_CHECK) is not True:
        raise RuntimeIsolationError("Database runtime isolation check failed")


@dataclass(frozen=True)
class VerifiedIdentity:
    """Constructed only by future server authentication, never from request input."""

    user_id: UUID


class RuntimeIsolationError(RuntimeError):
    """The database role or policies failed the runtime isolation check."""


class AccessDenied(Exception):
    pass


@contextmanager
def tenant_transaction(engine, identity: VerifiedIdentity | None, tenant_id: UUID):
    if not isinstance(identity, VerifiedIdentity):
        raise AccessDenied
    with Session(engine) as session, session.begin():
        assert_runtime(session)
        session.execute(
            text("SELECT set_config('noctyrax.tenant_id', :scope, true)"),
            {"scope": str(tenant_id)},
        )
        member = session.scalar(
            select(Membership.id).join(Organization, Organization.id == Membership.tenant_id).where(
                Membership.tenant_id == tenant_id,
                Membership.user_id == identity.user_id,
                Membership.status == "active",
                Organization.status == "active",
            )
        )
        if member is None:
            raise AccessDenied
        yield session, member
