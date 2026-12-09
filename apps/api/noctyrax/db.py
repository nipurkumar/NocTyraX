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
              AND (
                  r.rolsuper
                  OR r.rolbypassrls
                  OR r.rolcreaterole
                  OR r.rolcreatedb
                  OR r.rolreplication
                  OR r.rolname = 'noctyrax_owner'
              )
        )

        AND (
            SELECT count(*) = 26
            FROM pg_class AS c
            JOIN pg_namespace AS n
                ON n.oid = c.relnamespace
            WHERE n.nspname = 'noctyrax'
              AND c.relname IN (
                  'organizations',
                  'memberships',
                  'audit_events',
                  'outbox',
                  'teams',
                  'team_memberships',
                  'roles',
                  'role_permissions',
                  'member_roles',
                  'organization_invitations', 'telemetry_events', 'alerts', 'incidents',
                  'evidence_snapshots', 'response_requests', 'soc_reports',
                  'indicators', 'indicator_observations', 'technique_assessments',
                  'advanced_definitions', 'playbook_runs', 'training_attempts',
                  'report_snapshots', 'case_notes', 'case_tasks', 'evidence_files'
              )
              AND c.relrowsecurity
              AND c.relforcerowsecurity
              AND NOT pg_has_role(
                  current_user, c.relowner, 'MEMBER'
              )
        )

        AND (
            SELECT count(*) = 26
            FROM pg_policies
            WHERE schemaname = 'noctyrax'
              AND policyname = 'tenant_scope'
              AND tablename IN (
                  'organizations',
                  'memberships',
                  'audit_events',
                  'outbox',
                  'teams',
                  'team_memberships',
                  'roles',
                  'role_permissions',
                  'member_roles',
                  'organization_invitations', 'telemetry_events', 'alerts', 'incidents',
                  'evidence_snapshots', 'response_requests', 'soc_reports',
                  'indicators', 'indicator_observations', 'technique_assessments',
                  'advanced_definitions', 'playbook_runs', 'training_attempts',
                  'report_snapshots', 'case_notes', 'case_tasks', 'evidence_files'
              )
        )

        -- Operational tables must not gain a second policy or destructive grants.
        AND NOT EXISTS (
            SELECT FROM pg_policies
            WHERE schemaname = 'noctyrax'
              AND tablename IN (
                  'telemetry_events', 'alerts', 'incidents', 'evidence_snapshots',
                  'response_requests', 'soc_reports', 'indicators',
                  'indicator_observations', 'technique_assessments',
                  'advanced_definitions', 'playbook_runs', 'training_attempts',
                  'report_snapshots', 'case_notes', 'case_tasks', 'evidence_files'
              )
              AND policyname <> 'tenant_scope'
        )

        AND NOT EXISTS (
            SELECT FROM pg_class AS c
            JOIN pg_namespace AS n ON n.oid = c.relnamespace
            WHERE n.nspname = 'noctyrax'
              AND c.relname IN (
                  'telemetry_events', 'alerts', 'incidents', 'evidence_snapshots',
                  'response_requests', 'soc_reports', 'indicators',
                  'indicator_observations', 'technique_assessments',
                  'advanced_definitions', 'playbook_runs', 'training_attempts',
                  'report_snapshots', 'case_notes', 'case_tasks', 'evidence_files'
              )
              AND (
                  has_table_privilege(current_user, c.oid, 'DELETE, TRUNCATE, TRIGGER')
                  OR (
                      c.relname = 'case_tasks' AND EXISTS (
                          SELECT FROM pg_attribute a
                          WHERE a.attrelid=c.oid AND a.attnum>0 AND NOT a.attisdropped
                            AND a.attname NOT IN ('state','claimed_by','completed_at')
                            AND has_column_privilege(current_user,c.oid,a.attnum,'UPDATE')
                      )
                  )
                  OR (
                      c.relname = 'playbook_runs' AND EXISTS (
                          SELECT FROM pg_attribute a
                          WHERE a.attrelid=c.oid AND a.attnum>0 AND NOT a.attisdropped
                            AND a.attname NOT IN ('state','decided_by','decided_at','executed_at','recommendation')
                            AND has_column_privilege(current_user,c.oid,a.attnum,'UPDATE')
                      )
                  )
                  OR (
                      c.relname = 'indicators' AND EXISTS (
                          SELECT FROM pg_attribute a
                          WHERE a.attrelid=c.oid AND a.attnum>0 AND NOT a.attisdropped
                            AND a.attname NOT IN ('status','retired_at')
                            AND has_column_privilege(current_user,c.oid,a.attnum,'UPDATE')
                      )
                  )
                  OR (
                      c.relname IN ('telemetry_events', 'evidence_snapshots', 'soc_reports',
                                    'indicator_observations', 'technique_assessments',
                                    'advanced_definitions', 'training_attempts', 'report_snapshots',
                                    'case_notes', 'evidence_files')
                      AND (
                          has_table_privilege(current_user, c.oid, 'UPDATE')
                          OR has_any_column_privilege(current_user, c.oid, 'UPDATE')
                      )
                  )
              )
        )

        AND (
            SELECT count(*) = 2
            FROM pg_class AS c
            JOIN pg_namespace AS n
                ON n.oid = c.relnamespace
            WHERE n.nspname = 'noctyrax'
              AND c.relname IN (
                  'membership_directory',
                  'invitation_directory'
              )
              AND c.relkind = 'r'
              AND NOT pg_has_role(
                  current_user, c.relowner, 'MEMBER'
              )
              AND NOT has_table_privilege(
                  current_user,
                  c.oid,
                  'SELECT, INSERT, UPDATE, DELETE,
                   TRUNCATE, REFERENCES, TRIGGER'
              )
              AND NOT has_any_column_privilege(
                  current_user,
                  c.oid,
                  'SELECT, INSERT, UPDATE, REFERENCES'
              )
        )

        AND (
            SELECT count(*) = 2
            FROM pg_proc AS p
            JOIN pg_namespace AS n
                ON n.oid = p.pronamespace
            WHERE n.nspname = 'noctyrax'
              AND p.proname IN (
                  'verified_session_user',
                  'require_management_access'
              )
              AND p.prosecdef
              AND NOT has_function_privilege(
                  current_user,
                  p.oid,
                  'EXECUTE'
              )
              AND NOT pg_has_role(
                  current_user, p.proowner, 'MEMBER'
              )
        )
""")


def runtime_engine(url: str, *, pool_size: int = 4, max_overflow: int = 4):
    return create_engine(
        url,
        pool_size=pool_size,
        max_overflow=max_overflow,
        pool_timeout=2,
        pool_pre_ping=True,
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


def establish_tenant_context(
    session: Session,
    identity: VerifiedIdentity,
    tenant_id: UUID,
) -> UUID:
    """Establish tenant scope inside an existing verified transaction."""

    if not isinstance(identity, VerifiedIdentity):
        raise AccessDenied

    if not session.in_transaction():
        raise RuntimeIsolationError("Tenant scope requires a transaction")

    current_scope = session.scalar(text("SELECT current_setting('noctyrax.tenant_id', true)"))

    if current_scope and current_scope != str(tenant_id):
        raise AccessDenied

    session.execute(
        text("SELECT set_config('noctyrax.tenant_id', :scope, true)"),
        {"scope": str(tenant_id)},
    )

    member = session.scalar(
        select(Membership.id)
        .join(Organization, Organization.id == Membership.tenant_id)
        .where(
            Membership.tenant_id == tenant_id,
            Membership.user_id == identity.user_id,
            Membership.status == "active",
            Organization.status == "active",
        )
    )

    if member is None:
        session.execute(
            text("""
                SELECT set_config(
                    'noctyrax.tenant_id',
                    '',
                    true
                )
            """)
        )
        raise AccessDenied()

    return member


@contextmanager
def tenant_transaction(
    engine,
    identity: VerifiedIdentity | None,
    tenant_id: UUID,
):
    if not isinstance(identity, VerifiedIdentity):
        raise AccessDenied

    with Session(engine) as session, session.begin():
        assert_runtime(session)

        member = establish_tenant_context(
            session,
            identity,
            tenant_id,
        )

        yield session, member
