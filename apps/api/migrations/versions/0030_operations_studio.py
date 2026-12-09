"""Persistent reporting, case collaboration and bounded immutable evidence bytes."""

import os

from alembic import op
from sqlalchemy.engine import make_url

revision = "0030_operations_studio"
down_revision = "0029_advanced_soc"
branch_labels = None
depends_on = None

TABLES = ("report_snapshots", "case_notes", "case_tasks", "evidence_files")


def upgrade():
    op.execute("""
        CREATE TABLE noctyrax.report_snapshots (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            tenant_id uuid NOT NULL REFERENCES noctyrax.organizations(id),
            created_by uuid NOT NULL,
            kind varchar(24) NOT NULL CHECK (kind IN ('operations','executive','incident',
                'intelligence','detection','analyst','assets','audit')),
            snapshot jsonb NOT NULL CHECK (jsonb_typeof(snapshot)='object'
                AND octet_length(snapshot::text)<=65536),
            sha256 char(64) NOT NULL CHECK (sha256 ~ '^[0-9a-f]{64}$'),
            created_at timestamptz NOT NULL DEFAULT now(),
            FOREIGN KEY (tenant_id,created_by) REFERENCES noctyrax.memberships(tenant_id,id)
        );
        CREATE TABLE noctyrax.case_notes (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            tenant_id uuid NOT NULL REFERENCES noctyrax.organizations(id),
            incident_id uuid NOT NULL,
            created_by uuid NOT NULL,
            kind varchar(16) NOT NULL CHECK (kind IN ('observation','handover','decision')),
            body varchar(1600) NOT NULL CHECK (length(btrim(body))>0),
            created_at timestamptz NOT NULL DEFAULT now(),
            FOREIGN KEY (tenant_id,incident_id) REFERENCES noctyrax.incidents(tenant_id,id),
            FOREIGN KEY (tenant_id,created_by) REFERENCES noctyrax.memberships(tenant_id,id)
        );
        CREATE TABLE noctyrax.case_tasks (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            tenant_id uuid NOT NULL REFERENCES noctyrax.organizations(id),
            incident_id uuid NOT NULL,
            created_by uuid NOT NULL,
            title varchar(160) NOT NULL CHECK (length(btrim(title))>0),
            due_at timestamptz NOT NULL,
            state varchar(12) NOT NULL DEFAULT 'open' CHECK (state IN ('open','claimed','done','cancelled')),
            claimed_by uuid,
            completed_at timestamptz,
            created_at timestamptz NOT NULL DEFAULT now(),
            FOREIGN KEY (tenant_id,incident_id) REFERENCES noctyrax.incidents(tenant_id,id),
            FOREIGN KEY (tenant_id,created_by) REFERENCES noctyrax.memberships(tenant_id,id),
            FOREIGN KEY (tenant_id,claimed_by) REFERENCES noctyrax.memberships(tenant_id,id),
            CHECK (state='cancelled' OR (state='open')=(claimed_by IS NULL)),
            CHECK ((state IN ('done','cancelled'))=(completed_at IS NOT NULL))
        );
        CREATE TABLE noctyrax.evidence_files (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            tenant_id uuid NOT NULL REFERENCES noctyrax.organizations(id),
            incident_id uuid NOT NULL,
            created_by uuid NOT NULL,
            filename varchar(120) NOT NULL CHECK (filename ~ '^[A-Za-z0-9][A-Za-z0-9_. -]{0,119}$'),
            provenance varchar(240) NOT NULL CHECK (length(btrim(provenance))>0),
            content bytea NOT NULL CHECK (octet_length(content) BETWEEN 1 AND 262144),
            sha256 char(64) NOT NULL CHECK (sha256=encode(sha256(content),'hex')),
            created_at timestamptz NOT NULL DEFAULT now(),
            UNIQUE (tenant_id,incident_id,sha256),
            FOREIGN KEY (tenant_id,incident_id) REFERENCES noctyrax.incidents(tenant_id,id),
            FOREIGN KEY (tenant_id,created_by) REFERENCES noctyrax.memberships(tenant_id,id)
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
        GRANT UPDATE (state,claimed_by,completed_at) ON noctyrax.case_tasks TO noctyrax_runtime;
        CREATE INDEX case_notes_incident_idx ON noctyrax.case_notes(tenant_id,incident_id,created_at DESC);
        CREATE INDEX case_tasks_incident_idx ON noctyrax.case_tasks(tenant_id,incident_id,created_at DESC);
        CREATE INDEX evidence_files_incident_idx ON noctyrax.evidence_files(tenant_id,incident_id,created_at DESC);
    """)


def downgrade():
    if (
        os.environ.get("NOCTYRAX_ALLOW_FOUNDATION_DOWNGRADE") != "disposable"
        or make_url(os.environ["NOCTYRAX_MIGRATION_URL"]).database != "noctyrax_test"
    ):
        raise RuntimeError("Operations studio rollback is restricted to disposable databases")
    for table in reversed(TABLES):
        op.execute(f"DROP TABLE noctyrax.{table}")
