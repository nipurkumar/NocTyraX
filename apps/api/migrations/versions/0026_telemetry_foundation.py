"""Tenant-scoped bounded telemetry metadata; no raw payloads."""
import os

from alembic import op
from sqlalchemy.engine import make_url

revision = "0026_telemetry_foundation"
down_revision = "0025_branding_activity"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        CREATE TABLE noctyrax.telemetry_events (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            tenant_id uuid NOT NULL REFERENCES noctyrax.organizations(id),
            actor_id uuid NOT NULL REFERENCES noctyrax.users(id),
            event_key uuid NOT NULL,
            source varchar(80) NOT NULL CHECK (source ~ '^[A-Za-z0-9_.-]{1,80}$'),
            category varchar(24) NOT NULL CHECK (category IN
                ('authentication','network','endpoint','application','system')),
            severity varchar(12) NOT NULL CHECK (severity IN
                ('info','low','medium','high','critical')),
            occurred_at timestamptz NOT NULL,
            received_at timestamptz NOT NULL DEFAULT now(),
            UNIQUE (tenant_id, event_key)
        );
        ALTER TABLE noctyrax.telemetry_events OWNER TO noctyrax_owner;
        ALTER TABLE noctyrax.telemetry_events ENABLE ROW LEVEL SECURITY;
        ALTER TABLE noctyrax.telemetry_events FORCE ROW LEVEL SECURITY;
        CREATE POLICY tenant_scope ON noctyrax.telemetry_events
            TO noctyrax_runtime, noctyrax_owner
            USING (tenant_id = NULLIF(current_setting('noctyrax.tenant_id', true), '')::uuid)
            WITH CHECK (tenant_id = NULLIF(current_setting('noctyrax.tenant_id', true), '')::uuid);
        CREATE INDEX telemetry_tenant_received_idx
            ON noctyrax.telemetry_events (tenant_id, received_at DESC, id DESC);
        REVOKE ALL ON noctyrax.telemetry_events FROM PUBLIC;
        GRANT SELECT, INSERT ON noctyrax.telemetry_events TO noctyrax_runtime;
    """)


def downgrade():
    if (
        os.environ.get("NOCTYRAX_ALLOW_FOUNDATION_DOWNGRADE") != "disposable"
        or make_url(os.environ["NOCTYRAX_MIGRATION_URL"]).database != "noctyrax_test"
    ):
        raise RuntimeError("Telemetry rollback is restricted to disposable databases")
    op.execute("DROP TABLE noctyrax.telemetry_events")
