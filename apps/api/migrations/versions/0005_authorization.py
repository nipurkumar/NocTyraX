import os

from alembic import op
from sqlalchemy.engine import make_url

revision = "0005_authorization"
down_revision = "0004_passkeys"
branch_labels = None
depends_on = None

TENANT_TABLES = (
    "teams",
    "team_memberships",
    "roles",
    "role_permissions",
    "member_roles",
)


def upgrade():
    op.execute("""
    CREATE TABLE noctyrax.permissions (
        code varchar(80) PRIMARY KEY,
        scope varchar(16) NOT NULL,
        description varchar(240) NOT NULL,
        UNIQUE (code, scope),
        CHECK (scope IN ('organization', 'platform', 'synthetic'))
    );

    CREATE TABLE noctyrax.teams (
        id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
        tenant_id uuid NOT NULL REFERENCES noctyrax.organizations(id),
        name varchar(80) NOT NULL,
        created_at timestamptz NOT NULL DEFAULT now(),
        UNIQUE (tenant_id, id),
        UNIQUE (tenant_id, name),
        CHECK (length(btrim(name)) > 0)
    );

    CREATE TABLE noctyrax.roles (
        id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
        tenant_id uuid NOT NULL REFERENCES noctyrax.organizations(id),
        name varchar(80) NOT NULL,
        created_at timestamptz NOT NULL DEFAULT now(),
        UNIQUE (tenant_id, id),
        UNIQUE (tenant_id, name),
        CHECK (length(btrim(name)) > 0)
    );

    CREATE TABLE noctyrax.team_memberships (
        id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
        tenant_id uuid NOT NULL REFERENCES noctyrax.organizations(id),
        team_id uuid NOT NULL,
        membership_id uuid NOT NULL,
        created_at timestamptz NOT NULL DEFAULT now(),
        UNIQUE (tenant_id, id),
        UNIQUE (tenant_id, team_id, membership_id),
        FOREIGN KEY (tenant_id, team_id)
            REFERENCES noctyrax.teams(tenant_id, id),
        FOREIGN KEY (tenant_id, membership_id)
            REFERENCES noctyrax.memberships(tenant_id, id)
    );

    CREATE TABLE noctyrax.role_permissions (
        id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
        tenant_id uuid NOT NULL REFERENCES noctyrax.organizations(id),
        role_id uuid NOT NULL,
        permission_code varchar(80) NOT NULL,
        permission_scope varchar(16) NOT NULL DEFAULT 'organization',
        created_at timestamptz NOT NULL DEFAULT now(),
        UNIQUE (tenant_id, id),
        UNIQUE (tenant_id, role_id, permission_code),
        CHECK (permission_scope = 'organization'),
        FOREIGN KEY (tenant_id, role_id)
            REFERENCES noctyrax.roles(tenant_id, id),
        FOREIGN KEY (permission_code, permission_scope)
            REFERENCES noctyrax.permissions(code, scope)
    );

    CREATE TABLE noctyrax.member_roles (
        id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
        tenant_id uuid NOT NULL REFERENCES noctyrax.organizations(id),
        membership_id uuid NOT NULL,
        role_id uuid NOT NULL,
        created_at timestamptz NOT NULL DEFAULT now(),
        UNIQUE (tenant_id, id),
        UNIQUE (tenant_id, membership_id, role_id),
        FOREIGN KEY (tenant_id, membership_id)
            REFERENCES noctyrax.memberships(tenant_id, id),
        FOREIGN KEY (tenant_id, role_id)
            REFERENCES noctyrax.roles(tenant_id, id)
    );

    CREATE INDEX ix_team_memberships_member
        ON noctyrax.team_memberships(tenant_id, membership_id);

    CREATE INDEX ix_member_roles_role
        ON noctyrax.member_roles(tenant_id, role_id);

    GRANT SELECT ON noctyrax.permissions TO noctyrax_runtime;
    """)

    permission_groups = {
        "organization": """
            ai.request
            alerts.assign alerts.escalate alerts.read alerts.triage
            assets.manage assets.read
            attack.read audit.read
            automation.approve automation.create
            automation.execute automation.read
            correlation.read
            detection.create detection.publish
            detection.read detection.test
            events.read
            evidence.exchange evidence.export
            evidence.read evidence.upload
            hunting.execute
            incidents.assign incidents.close incidents.create
            incidents.investigate incidents.read
            integrations.manage
            intelligence.manage intelligence.read
            organization.manage
            reports.generate reports.read
            roles.manage teams.manage users.manage
        """,
        "platform": """
            platform.audit platform.health platform.manage
        """,
        "synthetic": """
            demo.read training.read training.run training.score.read
        """,
    }

    for scope, permissions in permission_groups.items():
        for code in permissions.split():
            description = code.replace(".", " ").capitalize()
            op.execute(f"""
                INSERT INTO noctyrax.permissions
                    (code, scope, description)
                VALUES ('{code}', '{scope}', '{description}')
            """)

    for table in TENANT_TABLES:
        op.execute(f"ALTER TABLE noctyrax.{table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE noctyrax.{table} FORCE ROW LEVEL SECURITY")
        op.execute(f"""
            CREATE POLICY tenant_scope ON noctyrax.{table}
            TO noctyrax_runtime, noctyrax_owner
            USING (
                tenant_id = NULLIF(
                    current_setting('noctyrax.tenant_id', true), ''
                )::uuid
            )
            WITH CHECK (
                tenant_id = NULLIF(
                    current_setting('noctyrax.tenant_id', true), ''
                )::uuid
            )
        """)
        op.execute(f"GRANT SELECT ON noctyrax.{table} TO noctyrax_runtime")


def downgrade():
    if (
        os.environ.get("NOCTYRAX_ALLOW_FOUNDATION_DOWNGRADE") != "disposable"
        or make_url(os.environ["NOCTYRAX_MIGRATION_URL"]).database != "noctyrax_test"
    ):
        raise RuntimeError("Authorization rollback is restricted to the disposable database")

    for table in (
        "member_roles",
        "role_permissions",
        "team_memberships",
        "roles",
        "teams",
        "permissions",
    ):
        op.drop_table(table, schema="noctyrax")
