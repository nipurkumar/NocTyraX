"""Bounded organization logo storage and authorized branding mutations."""

import os

from alembic import op
from sqlalchemy.engine import make_url

revision = "0024_organization_branding"
down_revision = "0023_team_directory"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        ALTER TABLE noctyrax.organizations
            ADD COLUMN logo_png bytea,
            ADD COLUMN logo_updated_at timestamptz,
            ADD CONSTRAINT organization_logo_size
                CHECK (
                    logo_png IS NULL
                    OR octet_length(logo_png) BETWEEN 8 AND 262144
                );

        GRANT SELECT (logo_png, logo_updated_at)
            ON noctyrax.organizations
            TO noctyrax_runtime;

        CREATE FUNCTION noctyrax.update_organization_logo(
            p_token text,
            p_tenant uuid,
            p_logo bytea,
            p_request uuid
        )
        RETURNS void
        LANGUAGE plpgsql
        SECURITY DEFINER
        SET search_path = pg_catalog, pg_temp
        AS $$
        DECLARE
            v_actor uuid;
            v_scope text :=
                coalesce(
                    current_setting('noctyrax.tenant_id', true),
                    ''
                );
        BEGIN
            v_actor := noctyrax.require_management_access(
                p_token,
                p_tenant,
                'organization.manage'
            );

            IF p_request IS NULL THEN
                RAISE EXCEPTION 'Invalid request'
                    USING ERRCODE = '22023';
            END IF;

            IF p_logo IS NOT NULL AND (
                octet_length(p_logo) NOT BETWEEN 8 AND 262144
                OR substring(p_logo FROM 1 FOR 8)
                    <> decode('89504e470d0a1a0a', 'hex')
            ) THEN
                RAISE EXCEPTION 'Invalid organization logo'
                    USING ERRCODE = '22023';
            END IF;

            UPDATE noctyrax.organizations
            SET
                logo_png = p_logo,
                logo_updated_at = now(),
                policy_version = policy_version + 1
            WHERE id = p_tenant
                AND status = 'active';

            IF NOT FOUND THEN
                RAISE EXCEPTION 'Organization unavailable'
                    USING ERRCODE = '42501';
            END IF;

            INSERT INTO noctyrax.audit_events (
                id,
                tenant_id,
                actor_id,
                action,
                outcome,
                request_id
            )
            VALUES (
                gen_random_uuid(),
                p_tenant,
                v_actor,
                CASE
                    WHEN p_logo IS NULL
                        THEN 'organization.logo_removed'
                    ELSE 'organization.logo_updated'
                END,
                'allowed',
                p_request
            );

            PERFORM set_config(
                'noctyrax.tenant_id',
                v_scope,
                true
            );
        END;
        $$;

        ALTER FUNCTION noctyrax.update_organization_logo(
            text, uuid, bytea, uuid
        ) OWNER TO noctyrax_owner;

        REVOKE ALL ON FUNCTION noctyrax.update_organization_logo(
            text, uuid, bytea, uuid
        ) FROM PUBLIC;

        GRANT EXECUTE ON FUNCTION noctyrax.update_organization_logo(
            text, uuid, bytea, uuid
        ) TO noctyrax_runtime;
    """)


def downgrade():
    if (
        os.environ.get("NOCTYRAX_ALLOW_FOUNDATION_DOWNGRADE") != "disposable"
        or make_url(os.environ["NOCTYRAX_MIGRATION_URL"]).database != "noctyrax_test"
    ):
        raise RuntimeError("Rollback is restricted to the disposable database")

    op.execute("""
        DROP FUNCTION noctyrax.update_organization_logo(
            text, uuid, bytea, uuid
        );

        ALTER TABLE noctyrax.organizations
            DROP CONSTRAINT organization_logo_size,
            DROP COLUMN logo_png,
            DROP COLUMN logo_updated_at;
    """)
