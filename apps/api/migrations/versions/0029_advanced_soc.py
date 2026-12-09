"""Additive, tenant-scoped analysis definitions, response runs and training attempts."""

import os

from alembic import op
from sqlalchemy.engine import make_url

revision = "0029_advanced_soc"
down_revision = "0028_intelligence"
branch_labels = None
depends_on = None

TABLES = ("advanced_definitions", "playbook_runs", "training_attempts")


def upgrade():
    op.execute("""
        CREATE TABLE noctyrax.advanced_definitions (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            tenant_id uuid NOT NULL REFERENCES noctyrax.organizations(id),
            created_by uuid NOT NULL,
            kind varchar(16) NOT NULL CHECK (kind IN ('hunt','sigma','playbook','asset','integration')),
            name varchar(80) NOT NULL CHECK (length(btrim(name))>0),
            definition jsonb NOT NULL CHECK (jsonb_typeof(definition)='object'
                AND octet_length(definition::text)<=4096),
            created_at timestamptz NOT NULL DEFAULT now(),
            UNIQUE (tenant_id,id,kind),
            UNIQUE (tenant_id,kind,name),
            FOREIGN KEY (tenant_id,created_by) REFERENCES noctyrax.memberships(tenant_id,id)
        );
        CREATE TABLE noctyrax.playbook_runs (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            tenant_id uuid NOT NULL REFERENCES noctyrax.organizations(id),
            playbook_id uuid NOT NULL,
            playbook_kind varchar(16) NOT NULL DEFAULT 'playbook' CHECK (playbook_kind='playbook'),
            incident_id uuid NOT NULL,
            requested_by uuid NOT NULL,
            state varchar(12) NOT NULL DEFAULT 'pending'
                CHECK (state IN ('pending','approved','rejected','executed')),
            decided_by uuid,
            decided_at timestamptz,
            executed_at timestamptz,
            recommendation varchar(240),
            created_at timestamptz NOT NULL DEFAULT now(),
            UNIQUE (tenant_id,playbook_id,incident_id),
            FOREIGN KEY (tenant_id,playbook_id,playbook_kind)
                REFERENCES noctyrax.advanced_definitions(tenant_id,id,kind),
            FOREIGN KEY (tenant_id,incident_id) REFERENCES noctyrax.incidents(tenant_id,id),
            FOREIGN KEY (tenant_id,requested_by) REFERENCES noctyrax.memberships(tenant_id,id),
            FOREIGN KEY (tenant_id,decided_by) REFERENCES noctyrax.memberships(tenant_id,id),
            CHECK (decided_by IS NULL OR decided_by<>requested_by),
            CHECK ((state='pending')=(decided_by IS NULL)),
            CHECK ((decided_by IS NULL)=(decided_at IS NULL)),
            CHECK ((state='executed')=(executed_at IS NOT NULL)),
            CHECK ((state='executed')=(recommendation IS NOT NULL))
        );
        CREATE TABLE noctyrax.training_attempts (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            tenant_id uuid NOT NULL REFERENCES noctyrax.organizations(id),
            member_id uuid NOT NULL,
            scenario varchar(32) NOT NULL,
            score smallint NOT NULL CHECK (score BETWEEN 0 AND 100),
            created_at timestamptz NOT NULL DEFAULT now(),
            FOREIGN KEY (tenant_id,member_id) REFERENCES noctyrax.memberships(tenant_id,id)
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
        GRANT UPDATE (state,decided_by,decided_at,executed_at,recommendation)
            ON noctyrax.playbook_runs TO noctyrax_runtime;
    """)


def downgrade():
    if (
        os.environ.get("NOCTYRAX_ALLOW_FOUNDATION_DOWNGRADE") != "disposable"
        or make_url(os.environ["NOCTYRAX_MIGRATION_URL"]).database != "noctyrax_test"
    ):
        raise RuntimeError("Advanced SOC rollback is restricted to disposable databases")
    for table in reversed(TABLES):
        op.execute(f"DROP TABLE noctyrax.{table}")
