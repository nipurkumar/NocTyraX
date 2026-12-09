"""Organization-scoped invitations for verified recipients."""

import os

from alembic import op
from sqlalchemy.engine import make_url

revision = "0011_organization_invitations"
down_revision = "0010_management_security"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        CREATE TABLE noctyrax.organization_invitations (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            tenant_id uuid NOT NULL
                REFERENCES noctyrax.organizations(id),
            email varchar(320) NOT NULL,
            role_id uuid NOT NULL,
            invited_by uuid NOT NULL,
            token_digest char(64) NOT NULL UNIQUE,
            created_at timestamptz NOT NULL DEFAULT now(),
            expires_at timestamptz NOT NULL,
            accepted_at timestamptz,
            revoked_at timestamptz,
            accepted_by uuid,

            UNIQUE (tenant_id, id),

            FOREIGN KEY (tenant_id, role_id)
                REFERENCES noctyrax.roles(tenant_id, id),

            FOREIGN KEY (tenant_id, invited_by)
                REFERENCES noctyrax.memberships(tenant_id, id),

            FOREIGN KEY (tenant_id, accepted_by)
                REFERENCES noctyrax.memberships(tenant_id, id),

            CHECK (
                email = lower(btrim(email))
                AND length(email) > 0
            ),

            CHECK (token_digest ~ '^[a-f0-9]{64}$'),

            CHECK (expires_at > created_at),

            CHECK (
                (accepted_at IS NULL)
                = (accepted_by IS NULL)
            ),

            CHECK (
                accepted_at IS NULL
                OR revoked_at IS NULL
            )
        );

        CREATE UNIQUE INDEX ix_pending_org_invitation
        ON noctyrax.organization_invitations(
            tenant_id, email
        )
        WHERE accepted_at IS NULL
            AND revoked_at IS NULL;

        CREATE INDEX ix_org_invitation_expiry
        ON noctyrax.organization_invitations(
            tenant_id, expires_at
        );

        ALTER TABLE noctyrax.organization_invitations
        ENABLE ROW LEVEL SECURITY;

        ALTER TABLE noctyrax.organization_invitations
        FORCE ROW LEVEL SECURITY;

        CREATE POLICY tenant_scope
        ON noctyrax.organization_invitations
        TO noctyrax_owner, noctyrax_runtime
        USING (
            tenant_id = NULLIF(
                current_setting('noctyrax.tenant_id', true),
                ''
            )::uuid
        )
        WITH CHECK (
            tenant_id = NULLIF(
                current_setting('noctyrax.tenant_id', true),
                ''
            )::uuid
        );

        REVOKE ALL ON noctyrax.organization_invitations
        FROM PUBLIC, noctyrax_runtime;
    """)

    # Private lookup directory for invitation acceptance.
    op.execute("""
        CREATE TABLE noctyrax.invitation_directory (
            token_digest char(64) PRIMARY KEY,
            tenant_id uuid NOT NULL,
            invitation_id uuid NOT NULL,

            FOREIGN KEY (tenant_id, invitation_id)
                REFERENCES noctyrax.organization_invitations(
                    tenant_id, id
                )
                ON DELETE CASCADE
        );

        REVOKE ALL ON noctyrax.invitation_directory
        FROM PUBLIC, noctyrax_runtime;
    """)


def downgrade():
    if (
        os.environ.get("NOCTYRAX_ALLOW_FOUNDATION_DOWNGRADE") != "disposable"
        or make_url(os.environ["NOCTYRAX_MIGRATION_URL"]).database != "noctyrax_test"
    ):
        raise RuntimeError("Rollback is restricted to the disposable database")

    op.execute("""
        DROP TABLE noctyrax.invitation_directory;
        DROP TABLE noctyrax.organization_invitations;
    """)
