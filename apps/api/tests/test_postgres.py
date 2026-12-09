import os
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import IntegrityError, ProgrammingError
from sqlalchemy.orm import Session

from noctyrax.audit import record_audit
from noctyrax.authorization import candidate_permissions
from noctyrax.config import Settings
from noctyrax.db import (
    AccessDenied,
    RuntimeIsolationError,
    VerifiedIdentity,
    assert_runtime,
    runtime_engine,
    tenant_transaction,
)
from noctyrax.main import create_app
from noctyrax.models import AuditEvent, Membership, Organization, User
from noctyrax.outbox import enqueue

pytestmark = pytest.mark.integration
SCOPE = text("SELECT set_config('noctyrax.tenant_id', :tenant, true)")


@pytest.fixture
def live():
    if os.environ.get("NOCTYRAX_RUN_DB_TESTS") != "yes":
        pytest.skip("Requires explicitly enabled disposable NocTyraX infrastructure")
    config = Settings()
    owner_url = make_url(os.environ["NOCTYRAX_MIGRATION_URL"])
    runtime_url = make_url(config.database_url.get_secret_value())
    assert owner_url.database == runtime_url.database == "noctyrax_test"
    assert owner_url.host == runtime_url.host
    assert owner_url.username == "noctyrax_owner"
    owner = create_engine(owner_url, hide_parameters=True)
    engine = runtime_engine(config.database_url.get_secret_value(), pool_size=1, max_overflow=0)
    cases = [(uuid4(), uuid4(), uuid4()) for _ in range(2)]
    try:
        with Session(owner) as session, session.begin():
            for tenant, user, member in cases:
                session.execute(SCOPE, {"tenant": str(tenant)})
                session.add_all(
                    [
                        Organization(id=tenant, slug=f"synthetic-{tenant}"),
                        User(id=user, email=f"{user}@example.invalid"),
                    ]
                )
                session.flush()
                session.add(Membership(id=member, tenant_id=tenant, user_id=user))
                session.flush()
        yield config, owner, engine, cases
    finally:
        try:
            with owner.begin() as connection:
                for tenant, user, member in cases:
                    connection.execute(SCOPE, {"tenant": str(tenant)})
                    connection.execute(
                        text("DELETE FROM noctyrax.audit_events WHERE tenant_id = :id"),
                        {"id": tenant},
                    )
                    connection.execute(
                        text("DELETE FROM noctyrax.outbox WHERE tenant_id = :id"), {"id": tenant}
                    )
                    connection.execute(
                        text("DELETE FROM noctyrax.memberships WHERE id = :id"), {"id": member}
                    )
                    connection.execute(
                        text("DELETE FROM noctyrax.organizations WHERE id = :id"), {"id": tenant}
                    )
                    connection.execute(
                        text("DELETE FROM noctyrax.users WHERE id = :id"), {"id": user}
                    )
        finally:
            engine.dispose()
            owner.dispose()


def test_real_readiness_and_privileged_role_rejection(live):
    config, owner, _, _ = live
    with TestClient(create_app(config), base_url="http://localhost") as client:
        assert client.get("/api/v1/health/ready").json() == {"status": "ok"}
    with Session(owner) as admin, pytest.raises(RuntimeIsolationError, match="isolation"):
        assert_runtime(admin)


def test_default_deny_and_cross_tenant(live):
    _, _, engine, cases = live
    tenant, user, member = cases[0]
    other_tenant, _, _ = cases[1]
    with pytest.raises(AccessDenied), tenant_transaction(engine, None, tenant):
        pytest.fail("anonymous tenant context")
    with (
        pytest.raises(AccessDenied),
        tenant_transaction(engine, VerifiedIdentity(user), other_tenant),
    ):
        pytest.fail("cross-tenant authorization")
    with tenant_transaction(engine, VerifiedIdentity(user), tenant) as (session, actor):
        assert actor == member
        assert session.scalar(text("SELECT current_user")) == "noctyrax_runtime"
        backend_pid = session.scalar(text("SELECT pg_backend_pid()"))
        assert list(session.scalars(select(Membership.id))) == [member]
    with Session(engine) as pooled:
        assert pooled.scalar(text("SELECT pg_backend_pid()")) == backend_pid
        assert (
            pooled.scalar(text("SELECT NULLIF(current_setting('noctyrax.tenant_id', true), '')"))
            is None
        )
        assert list(pooled.scalars(select(Membership.id))) == []


def test_rls_constraints_and_rollback(live):
    _, owner, engine, cases = live
    tenant, user, member = cases[0]
    other_tenant, _, other_member = cases[1]

    def audit(session, target, actor, outcome="allowed"):
        record_audit(
            session,
            tenant_id=target,
            actor_id=actor,
            action="synthetic-test",
            outcome=outcome,
            request_id=uuid4(),
        )
        session.flush()

    with (
        pytest.raises(ProgrammingError),
        tenant_transaction(engine, VerifiedIdentity(user), tenant) as (session, _),
    ):
        audit(session, other_tenant, other_member)
    with (
        pytest.raises(IntegrityError),
        tenant_transaction(engine, VerifiedIdentity(user), tenant) as (session, _),
    ):
        audit(session, tenant, other_member)
    with (
        pytest.raises(IntegrityError),
        tenant_transaction(engine, VerifiedIdentity(user), tenant) as (session, _),
    ):
        audit(session, tenant, member, "invalid")
    with (
        pytest.raises(RuntimeError, match="rollback"),
        tenant_transaction(engine, VerifiedIdentity(user), tenant) as (session, _),
    ):
        audit(session, tenant, member)
        enqueue(
            session,
            tenant_id=tenant,
            event_key=str(uuid4()),
            event_type="synthetic.v1",
            payload={"synthetic": True},
        )
        raise RuntimeError("rollback")
    with owner.begin() as connection:
        connection.execute(SCOPE, {"tenant": str(tenant)})
        assert connection.scalar(text("SELECT count(*) FROM noctyrax.outbox")) == 0
    with tenant_transaction(engine, VerifiedIdentity(user), tenant) as (session, _):
        assert list(session.scalars(select(AuditEvent.id))) == []
        audit(session, tenant, member)
        event_key = str(uuid4())
        enqueue(
            session,
            tenant_id=tenant,
            event_key=event_key,
            event_type="synthetic.v1",
            payload={"synthetic": True},
        )
    with tenant_transaction(engine, VerifiedIdentity(user), tenant) as (session, _):
        assert session.scalar(select(AuditEvent.action)) == "synthetic-test"
    with owner.begin() as connection:
        connection.execute(SCOPE, {"tenant": str(tenant)})
        assert connection.scalar(text("SELECT event_key FROM noctyrax.outbox")) == event_key
    with (
        pytest.raises(ProgrammingError),
        tenant_transaction(engine, VerifiedIdentity(user), tenant) as (session, _),
    ):
        session.execute(text("DELETE FROM noctyrax.audit_events"))


def test_authorization_isolation(live):
    _, owner, engine, cases = live
    tenant, user, member = cases[0]
    other_tenant, _, other_member = cases[1]

    role = uuid4()
    other_role = uuid4()
    team = uuid4()
    other_team = uuid4()

    tables = (
        "member_roles",
        "role_permissions",
        "team_memberships",
        "roles",
        "teams",
    )

    try:
        with owner.begin() as connection:
            records = (
                (tenant, member, role, team, "alerts.read"),
                (
                    other_tenant,
                    other_member,
                    other_role,
                    other_team,
                    "evidence.read",
                ),
            )

            for scope, actor, role_id, team_id, permission in records:
                connection.execute(SCOPE, {"tenant": str(scope)})

                connection.execute(
                    text("""
                    INSERT INTO noctyrax.roles(id, tenant_id, name)
                    VALUES (:role, :tenant, 'Synthetic analyst')
                """),
                    {"role": role_id, "tenant": scope},
                )

                connection.execute(
                    text("""
                    INSERT INTO noctyrax.teams(id, tenant_id, name)
                    VALUES (:team, :tenant, 'Synthetic SOC')
                """),
                    {"team": team_id, "tenant": scope},
                )

                connection.execute(
                    text("""
                    INSERT INTO noctyrax.team_memberships
                        (tenant_id, team_id, membership_id)
                    VALUES (:tenant, :team, :member)
                """),
                    {
                        "tenant": scope,
                        "team": team_id,
                        "member": actor,
                    },
                )

                connection.execute(
                    text("""
                    INSERT INTO noctyrax.role_permissions
                        (tenant_id, role_id, permission_code)
                    VALUES (:tenant, :role, :permission)
                """),
                    {
                        "tenant": scope,
                        "role": role_id,
                        "permission": permission,
                    },
                )

                connection.execute(
                    text("""
                    INSERT INTO noctyrax.member_roles
                        (tenant_id, membership_id, role_id)
                    VALUES (:tenant, :member, :role)
                """),
                    {
                        "tenant": scope,
                        "member": actor,
                        "role": role_id,
                    },
                )

        # No tenant context: no tenant-owned authorization records.
        with Session(engine) as db:
            for table in tables:
                assert db.scalar(text(f"SELECT count(*) FROM noctyrax.{table}")) == 0

        # Tenant A cannot read tenant B's assignments.
        with tenant_transaction(engine, VerifiedIdentity(user), tenant) as (db, actor):
            assert actor == member

            for table in tables:
                assert db.scalar(text(f"SELECT count(*) FROM noctyrax.{table}")) == 1

            assert candidate_permissions(db, tenant, member) == frozenset({"alerts.read"})

            assert candidate_permissions(db, other_tenant, other_member) == frozenset()

            assert (
                db.scalar(
                    text("""
                SELECT count(*) FROM noctyrax.permissions
            """)
                )
                == 45
            )

        # Pooled connections must not retain tenant context.
        with Session(engine) as db:
            assert (
                db.scalar(
                    text("""
                SELECT count(*) FROM noctyrax.member_roles
            """)
                )
                == 0
            )

        # Cross-tenant role assignment must fail.
        with pytest.raises(IntegrityError), owner.begin() as connection:
            connection.execute(SCOPE, {"tenant": str(tenant)})
            connection.execute(
                text("""
                INSERT INTO noctyrax.member_roles
                    (tenant_id, membership_id, role_id)
                VALUES (:tenant, :member, :role)
            """),
                {
                    "tenant": tenant,
                    "member": member,
                    "role": other_role,
                },
            )

        # Cross-tenant team membership must fail.
        with pytest.raises(IntegrityError), owner.begin() as connection:
            connection.execute(SCOPE, {"tenant": str(tenant)})
            connection.execute(
                text("""
                INSERT INTO noctyrax.team_memberships
                    (tenant_id, team_id, membership_id)
                VALUES (:tenant, :team, :member)
            """),
                {
                    "tenant": tenant,
                    "team": team,
                    "member": other_member,
                },
            )

        # Organization roles cannot receive platform permissions.
        with pytest.raises(IntegrityError), owner.begin() as connection:
            connection.execute(SCOPE, {"tenant": str(tenant)})
            connection.execute(
                text("""
                INSERT INTO noctyrax.role_permissions
                    (tenant_id, role_id, permission_code, permission_scope)
                VALUES (:tenant, :role, 'platform.manage', 'platform')
            """),
                {"tenant": tenant, "role": role},
            )

        # Runtime role cannot modify authorization assignments.
        with (
            pytest.raises(ProgrammingError),
            tenant_transaction(engine, VerifiedIdentity(user), tenant) as (db, _),
        ):
            db.execute(text("DELETE FROM noctyrax.member_roles"))

        # Suspended memberships lose access.
        with owner.begin() as connection:
            connection.execute(SCOPE, {"tenant": str(tenant)})
            connection.execute(
                text("""
                UPDATE noctyrax.memberships
                SET status = 'suspended'
                WHERE id = :member
            """),
                {"member": member},
            )

        with (
            pytest.raises(AccessDenied),
            tenant_transaction(engine, VerifiedIdentity(user), tenant),
        ):
            pytest.fail("Suspended membership was granted access")

    finally:
        with owner.begin() as connection:
            for scope in (tenant, other_tenant):
                connection.execute(SCOPE, {"tenant": str(scope)})
                for table in tables:
                    connection.execute(
                        text(f"""
                            DELETE FROM noctyrax.{table}
                            WHERE tenant_id = :tenant
                        """),
                        {"tenant": scope},
                    )
