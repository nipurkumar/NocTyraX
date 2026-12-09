"""Tenant-local indicator catalog and analyst-authored event assessments."""

import os

from alembic import op
from sqlalchemy.engine import make_url

revision = "0028_intelligence"
down_revision = "0027_soc_operations"
branch_labels = None
depends_on = None

TABLES = ("indicators", "indicator_observations", "technique_assessments")


def upgrade():
    op.execute("""
        CREATE TABLE noctyrax.indicators (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            tenant_id uuid NOT NULL REFERENCES noctyrax.organizations(id),
            created_by uuid NOT NULL,
            kind varchar(12) NOT NULL CHECK (kind IN ('ip','domain','sha256')),
            value varchar(253) NOT NULL CHECK (length(value)>0),
            provenance varchar(160) NOT NULL CHECK (length(btrim(provenance))>0),
            confidence varchar(12) NOT NULL CHECK (confidence IN ('low','medium','high')),
            note varchar(500) NOT NULL,
            status varchar(12) NOT NULL DEFAULT 'active' CHECK (status IN ('active','retired')),
            retired_at timestamptz,
            created_at timestamptz NOT NULL DEFAULT now(),
            UNIQUE (tenant_id,id),
            UNIQUE (tenant_id,kind,value),
            FOREIGN KEY (tenant_id,created_by) REFERENCES noctyrax.memberships(tenant_id,id),
            CHECK ((status='retired') = (retired_at IS NOT NULL))
        );
        CREATE TABLE noctyrax.indicator_observations (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            tenant_id uuid NOT NULL REFERENCES noctyrax.organizations(id),
            created_by uuid NOT NULL,
            indicator_id uuid NOT NULL,
            event_id uuid NOT NULL,
            rationale varchar(500) NOT NULL CHECK (length(btrim(rationale))>0),
            created_at timestamptz NOT NULL DEFAULT now(),
            UNIQUE (tenant_id,indicator_id,event_id),
            FOREIGN KEY (tenant_id,created_by) REFERENCES noctyrax.memberships(tenant_id,id),
            FOREIGN KEY (tenant_id,indicator_id) REFERENCES noctyrax.indicators(tenant_id,id),
            FOREIGN KEY (tenant_id,event_id) REFERENCES noctyrax.telemetry_events(tenant_id,id)
        );
        CREATE TABLE noctyrax.technique_assessments (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            tenant_id uuid NOT NULL REFERENCES noctyrax.organizations(id),
            created_by uuid NOT NULL,
            event_id uuid NOT NULL,
            technique_id varchar(12) NOT NULL CHECK (technique_id IN
                ('T1110','T1078','T1059','T1046','T1071','T1562')),
            confidence varchar(12) NOT NULL CHECK (confidence IN ('low','medium','high')),
            rationale varchar(500) NOT NULL CHECK (length(btrim(rationale))>0),
            created_at timestamptz NOT NULL DEFAULT now(),
            UNIQUE (tenant_id,event_id,technique_id),
            FOREIGN KEY (tenant_id,created_by) REFERENCES noctyrax.memberships(tenant_id,id),
            FOREIGN KEY (tenant_id,event_id) REFERENCES noctyrax.telemetry_events(tenant_id,id)
        );
    """)
    for table in TABLES:
        op.execute(f"""
            ALTER TABLE noctyrax.{table} OWNER TO noctyrax_owner;
            ALTER TABLE noctyrax.{table} ENABLE ROW LEVEL SECURITY;
            ALTER TABLE noctyrax.{table} FORCE ROW LEVEL SECURITY;
            CREATE POLICY tenant_scope ON noctyrax.{table}
                TO noctyrax_runtime,noctyrax_owner
                USING (tenant_id=NULLIF(current_setting('noctyrax.tenant_id',true),'')::uuid)
                WITH CHECK (tenant_id=NULLIF(current_setting('noctyrax.tenant_id',true),'')::uuid);
            CREATE INDEX {table}_tenant_created_idx
                ON noctyrax.{table}(tenant_id,created_at DESC,id DESC);
            REVOKE ALL ON noctyrax.{table} FROM PUBLIC;
            GRANT SELECT,INSERT ON noctyrax.{table} TO noctyrax_runtime;
        """)
    op.execute("""
        GRANT UPDATE (status,retired_at) ON noctyrax.indicators TO noctyrax_runtime;
    """)


def downgrade():
    if (
        os.environ.get("NOCTYRAX_ALLOW_FOUNDATION_DOWNGRADE") != "disposable"
        or make_url(os.environ["NOCTYRAX_MIGRATION_URL"]).database != "noctyrax_test"
    ):
        raise RuntimeError("Intelligence rollback is restricted to disposable databases")
    for table in reversed(TABLES):
        op.execute(f"DROP TABLE noctyrax.{table}")
