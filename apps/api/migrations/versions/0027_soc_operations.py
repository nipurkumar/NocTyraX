"""Tenant-scoped operational SOC baseline, append-only evidence and reports."""
import os

from alembic import op
from sqlalchemy.engine import make_url

revision = "0027_soc_operations"
down_revision = "0026_telemetry_foundation"
branch_labels = None
depends_on = None

TABLES = ("alerts", "incidents", "evidence_snapshots", "response_requests", "soc_reports")


def upgrade():
    op.execute("""
        ALTER TABLE noctyrax.telemetry_events
            ADD CONSTRAINT telemetry_tenant_id_unique UNIQUE (tenant_id, id);

        CREATE TABLE noctyrax.alerts (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            tenant_id uuid NOT NULL REFERENCES noctyrax.organizations(id),
            event_id uuid NOT NULL,
            rule_code varchar(40) NOT NULL CHECK (rule_code IN
                ('reported-high-v1','reported-critical-v1')),
            severity varchar(12) NOT NULL CHECK (severity IN ('high','critical')),
            risk_score integer NOT NULL CHECK (risk_score IN (70,90)),
            state varchar(20) NOT NULL DEFAULT 'open' CHECK (state IN
                ('open','in_review','false_positive','escalated')),
            assigned_to uuid,
            created_at timestamptz NOT NULL DEFAULT now(),
            updated_at timestamptz NOT NULL DEFAULT now(),
            UNIQUE (tenant_id,id),
            UNIQUE (tenant_id,event_id,rule_code),
            FOREIGN KEY (tenant_id,event_id)
                REFERENCES noctyrax.telemetry_events(tenant_id,id),
            FOREIGN KEY (tenant_id,assigned_to)
                REFERENCES noctyrax.memberships(tenant_id,id),
            CHECK ((rule_code='reported-high-v1' AND severity='high' AND risk_score=70)
                OR (rule_code='reported-critical-v1' AND severity='critical' AND risk_score=90))
        );

        CREATE TABLE noctyrax.incidents (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            tenant_id uuid NOT NULL REFERENCES noctyrax.organizations(id),
            alert_id uuid NOT NULL,
            created_by uuid NOT NULL,
            state varchar(12) NOT NULL DEFAULT 'open' CHECK (state IN ('open','closed')),
            created_at timestamptz NOT NULL DEFAULT now(),
            closed_at timestamptz,
            UNIQUE (tenant_id,id),
            UNIQUE (tenant_id,alert_id),
            FOREIGN KEY (tenant_id,alert_id) REFERENCES noctyrax.alerts(tenant_id,id),
            FOREIGN KEY (tenant_id,created_by) REFERENCES noctyrax.memberships(tenant_id,id),
            CHECK ((state='closed') = (closed_at IS NOT NULL))
        );

        CREATE TABLE noctyrax.evidence_snapshots (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            tenant_id uuid NOT NULL REFERENCES noctyrax.organizations(id),
            incident_id uuid NOT NULL,
            created_by uuid NOT NULL,
            snapshot text NOT NULL CHECK (octet_length(snapshot) BETWEEN 1 AND 8192),
            sha256 char(64) NOT NULL CHECK (sha256 ~ '^[0-9a-f]{64}$'),
            created_at timestamptz NOT NULL DEFAULT now(),
            UNIQUE (tenant_id,incident_id),
            FOREIGN KEY (tenant_id,incident_id) REFERENCES noctyrax.incidents(tenant_id,id),
            FOREIGN KEY (tenant_id,created_by) REFERENCES noctyrax.memberships(tenant_id,id)
        );

        CREATE TABLE noctyrax.response_requests (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            tenant_id uuid NOT NULL REFERENCES noctyrax.organizations(id),
            incident_id uuid NOT NULL,
            requested_by uuid NOT NULL,
            kind varchar(32) NOT NULL CHECK (kind IN
                ('review_endpoint','review_network','review_account')),
            state varchar(12) NOT NULL DEFAULT 'pending' CHECK (state IN
                ('pending','approved','rejected')),
            decided_by uuid,
            decided_at timestamptz,
            created_at timestamptz NOT NULL DEFAULT now(),
            UNIQUE (tenant_id,incident_id,kind),
            FOREIGN KEY (tenant_id,incident_id) REFERENCES noctyrax.incidents(tenant_id,id),
            FOREIGN KEY (tenant_id,requested_by) REFERENCES noctyrax.memberships(tenant_id,id),
            FOREIGN KEY (tenant_id,decided_by) REFERENCES noctyrax.memberships(tenant_id,id),
            CHECK (decided_by IS NULL OR decided_by <> requested_by),
            CHECK ((state='pending' AND decided_by IS NULL AND decided_at IS NULL)
                OR (state IN ('approved','rejected')
                    AND decided_by IS NOT NULL AND decided_at IS NOT NULL))
        );

        CREATE TABLE noctyrax.soc_reports (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            tenant_id uuid NOT NULL REFERENCES noctyrax.organizations(id),
            created_by uuid NOT NULL,
            counts jsonb NOT NULL CHECK (jsonb_typeof(counts)='object'),
            created_at timestamptz NOT NULL DEFAULT now(),
            FOREIGN KEY (tenant_id,created_by) REFERENCES noctyrax.memberships(tenant_id,id)
        );
    """)
    for table in TABLES:
        op.execute(f"""
            ALTER TABLE noctyrax.{table} OWNER TO noctyrax_owner;
            ALTER TABLE noctyrax.{table} ENABLE ROW LEVEL SECURITY;
            ALTER TABLE noctyrax.{table} FORCE ROW LEVEL SECURITY;
            CREATE POLICY tenant_scope ON noctyrax.{table}
                TO noctyrax_runtime, noctyrax_owner
                USING (tenant_id = NULLIF(current_setting('noctyrax.tenant_id', true), '')::uuid)
                WITH CHECK (tenant_id = NULLIF(current_setting('noctyrax.tenant_id', true), '')::uuid);
            CREATE INDEX {table}_tenant_created_idx
                ON noctyrax.{table}(tenant_id,created_at DESC,id DESC);
            REVOKE ALL ON noctyrax.{table} FROM PUBLIC;
            GRANT SELECT, INSERT ON noctyrax.{table} TO noctyrax_runtime;
        """)
    op.execute("""
        CREATE INDEX alerts_tenant_priority_idx
            ON noctyrax.alerts(tenant_id,risk_score DESC,created_at DESC,id DESC);
        GRANT UPDATE (state,assigned_to,updated_at) ON noctyrax.alerts TO noctyrax_runtime;
        GRANT UPDATE (state,closed_at) ON noctyrax.incidents TO noctyrax_runtime;
        GRANT UPDATE (state,decided_by,decided_at)
            ON noctyrax.response_requests TO noctyrax_runtime;
    """)


def downgrade():
    if (
        os.environ.get("NOCTYRAX_ALLOW_FOUNDATION_DOWNGRADE") != "disposable"
        or make_url(os.environ["NOCTYRAX_MIGRATION_URL"]).database != "noctyrax_test"
    ):
        raise RuntimeError("SOC rollback is restricted to disposable databases")
    for table in reversed(TABLES):
        op.execute(f"DROP TABLE noctyrax.{table}")
    op.execute("""
        ALTER TABLE noctyrax.telemetry_events DROP CONSTRAINT telemetry_tenant_id_unique
    """)
