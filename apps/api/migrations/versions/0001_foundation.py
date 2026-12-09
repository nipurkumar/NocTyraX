"""Initialize organization ownership, identity and audit tables."""

import os

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.engine import make_url

revision = "0001_foundation"
down_revision = None
branch_labels = None
depends_on = None
SCHEMA = "noctyrax"


def record_columns():
    return (
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
    )


def tenant_column():
    return sa.Column(
        "tenant_id", sa.Uuid(), sa.ForeignKey("noctyrax.organizations.id"), nullable=False
    )


def upgrade():
    op.execute("CREATE SCHEMA noctyrax AUTHORIZATION noctyrax_owner")
    op.create_table(
        "users",
        *record_columns(),
        sa.Column("email", sa.String(320), unique=True, nullable=False),
        sa.Column("status", sa.String(16), server_default="pending", nullable=False),
        sa.CheckConstraint("email = lower(btrim(email))", name="ck_user_email_normalized"),
        sa.CheckConstraint("status IN ('pending', 'active', 'disabled')", name="ck_user_status"),
        schema=SCHEMA,
    )
    op.create_table(
        "organizations",
        *record_columns(),
        sa.Column("slug", sa.String(63), unique=True, nullable=False),
        sa.Column("status", sa.String(16), server_default="active", nullable=False),
        sa.Column("policy_version", sa.Integer(), server_default="1", nullable=False),
        sa.CheckConstraint("status IN ('active', 'suspended')", name="ck_org_status"),
        sa.CheckConstraint("policy_version >= 1", name="ck_org_policy_version"),
        schema=SCHEMA,
    )
    op.create_table(
        "memberships",
        *record_columns(),
        tenant_column(),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("noctyrax.users.id"), nullable=False),
        sa.Column("status", sa.String(16), server_default="active", nullable=False),
        sa.UniqueConstraint("tenant_id", "id", name="uq_membership_tenant_id"),
        sa.UniqueConstraint("tenant_id", "user_id", name="uq_membership_tenant_user"),
        sa.CheckConstraint("status IN ('active', 'suspended')", name="ck_membership_status"),
        schema=SCHEMA,
    )
    op.create_index("ix_membership_user", "memberships", ["user_id"], schema=SCHEMA)
    op.create_table(
        "audit_events",
        *record_columns(),
        tenant_column(),
        sa.Column("actor_id", sa.Uuid(), nullable=False),
        sa.Column("action", sa.String(64), nullable=False),
        sa.Column("outcome", sa.String(16), nullable=False),
        sa.Column("request_id", sa.Uuid(), nullable=False),
        sa.UniqueConstraint("tenant_id", "id", name="uq_audit_tenant_id"),
        sa.ForeignKeyConstraint(
            ["tenant_id", "actor_id"], ["noctyrax.memberships.tenant_id", "noctyrax.memberships.id"]
        ),
        sa.CheckConstraint("outcome IN ('allowed', 'denied', 'failed')", name="ck_audit_outcome"),
        schema=SCHEMA,
    )
    op.create_index(
        "ix_audit_tenant_created", "audit_events", ["tenant_id", "created_at", "id"], schema=SCHEMA
    )
    op.create_table(
        "outbox",
        *record_columns(),
        tenant_column(),
        sa.Column("event_key", sa.String(160), nullable=False),
        sa.Column("type", sa.String(80), nullable=False),
        sa.Column("payload", JSONB(), nullable=False),
        sa.Column(
            "next_attempt_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column("lease_until", sa.DateTime(timezone=True)),
        sa.UniqueConstraint("tenant_id", "id", name="uq_outbox_tenant_id"),
        sa.UniqueConstraint("tenant_id", "event_key", name="uq_outbox_event_key"),
        schema=SCHEMA,
    )
    op.create_index(
        "ix_outbox_due", "outbox", ["tenant_id", "next_attempt_at", "id"], schema=SCHEMA
    )
    for table in ("organizations", "memberships", "audit_events", "outbox"):
        key = "id" if table == "organizations" else "tenant_id"
        op.execute(f"ALTER TABLE noctyrax.{table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE noctyrax.{table} FORCE ROW LEVEL SECURITY")
        op.execute(f"""
            CREATE POLICY tenant_scope ON noctyrax.{table}
            TO noctyrax_runtime, noctyrax_owner
            USING ({key} = NULLIF(current_setting('noctyrax.tenant_id', true), '')::uuid)
            WITH CHECK ({key} = NULLIF(current_setting('noctyrax.tenant_id', true), '')::uuid)
        """)
    op.execute("GRANT USAGE ON SCHEMA noctyrax TO noctyrax_runtime")
    op.execute("GRANT SELECT (id, status) ON noctyrax.organizations TO noctyrax_runtime")
    op.execute("GRANT SELECT ON noctyrax.memberships TO noctyrax_runtime")
    op.execute("GRANT SELECT, INSERT ON noctyrax.audit_events TO noctyrax_runtime")
    op.execute("GRANT INSERT ON noctyrax.outbox TO noctyrax_runtime")


def downgrade():
    if (
        os.environ.get("NOCTYRAX_ALLOW_FOUNDATION_DOWNGRADE") != "disposable"
        or make_url(os.environ["NOCTYRAX_MIGRATION_URL"]).database != "noctyrax_test"
    ):
        raise RuntimeError("Foundation rollback removes data. Use a disposable database.")
    for table in ("outbox", "audit_events", "memberships", "organizations", "users"):
        op.drop_table(table, schema=SCHEMA)
    op.execute("DROP SCHEMA noctyrax")
