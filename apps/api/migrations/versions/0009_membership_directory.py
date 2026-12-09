"""Restricted organization membership discovery."""

import os

from alembic import op
from sqlalchemy.engine import make_url

revision = "0009_membership_directory"
down_revision = "0008_privileged_mfa"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        CREATE TABLE noctyrax.membership_directory (
            user_id uuid NOT NULL
                REFERENCES noctyrax.users(id),
            tenant_id uuid NOT NULL
                REFERENCES noctyrax.organizations(id),
            membership_id uuid NOT NULL,
            PRIMARY KEY (user_id, tenant_id),
            FOREIGN KEY (tenant_id, membership_id)
                REFERENCES noctyrax.memberships(tenant_id, id)
                ON DELETE CASCADE
        );

        REVOKE ALL ON noctyrax.membership_directory
        FROM PUBLIC, noctyrax_runtime;
    """)

    # Temporary owner-only visibility for migration backfill.
    op.execute("""
        CREATE POLICY directory_backfill
        ON noctyrax.memberships
        FOR SELECT TO noctyrax_owner
        USING (true);

        INSERT INTO noctyrax.membership_directory (
            user_id,
            tenant_id,
            membership_id
        )
        SELECT user_id, tenant_id, id
        FROM noctyrax.memberships;

        DROP POLICY directory_backfill
        ON noctyrax.memberships;
    """)

    op.execute("""
        CREATE FUNCTION noctyrax.sync_membership_directory()
        RETURNS trigger
        LANGUAGE plpgsql
        SECURITY DEFINER
        SET search_path = pg_catalog, pg_temp
        AS $function$
        BEGIN
            IF TG_OP = 'UPDATE' THEN
                DELETE FROM noctyrax.membership_directory
                WHERE user_id = OLD.user_id
                    AND tenant_id = OLD.tenant_id;
            END IF;

            INSERT INTO noctyrax.membership_directory (
                user_id,
                tenant_id,
                membership_id
            )
            VALUES (
                NEW.user_id,
                NEW.tenant_id,
                NEW.id
            )
            ON CONFLICT (user_id, tenant_id)
            DO UPDATE SET
                membership_id = EXCLUDED.membership_id;

            RETURN NEW;
        END;
        $function$;

        ALTER FUNCTION noctyrax.sync_membership_directory()
        OWNER TO noctyrax_owner;

        REVOKE ALL
        ON FUNCTION noctyrax.sync_membership_directory()
        FROM PUBLIC;

        CREATE TRIGGER sync_membership_directory
        AFTER INSERT OR UPDATE OF user_id
        ON noctyrax.memberships
        FOR EACH ROW
        EXECUTE FUNCTION noctyrax.sync_membership_directory();
    """)

    op.execute("""
        CREATE FUNCTION noctyrax.list_my_organizations(
            p_session_token text
        )
        RETURNS TABLE (
            organization_id uuid,
            slug varchar,
            membership_id uuid,
            policy_version integer
        )
        LANGUAGE plpgsql
        SECURITY DEFINER
        SET search_path = pg_catalog, pg_temp
        AS $function$
        DECLARE
            v_user uuid;
            v_entry record;
        BEGIN
            IF p_session_token IS NULL
                OR char_length(p_session_token) <> 43
                OR p_session_token !~ '^[A-Za-z0-9_-]+$'
            THEN
                RAISE EXCEPTION 'Access denied'
                    USING ERRCODE = '42501';
            END IF;

            IF NULLIF(
                current_setting('noctyrax.tenant_id', true),
                ''
            ) IS NOT NULL THEN
                RAISE EXCEPTION 'Tenant scope already established'
                    USING ERRCODE = '42501';
            END IF;

            SELECT u.id INTO v_user
            FROM noctyrax.users AS u
            JOIN noctyrax.sessions AS s
                ON s.user_id = u.id
            WHERE s.digest = encode(
                sha256(convert_to(p_session_token, 'UTF8')),
                'hex'
            )::char(64)
                AND u.status = 'active'
                AND s.revoked_at IS NULL
                AND s.expires_at > clock_timestamp()
                AND s.idle_until > clock_timestamp()
                AND (
                    s.factor_level = 'mfa'
                    OR NOT EXISTS (
                        SELECT 1
                        FROM noctyrax.mfa_totp AS f
                        WHERE f.user_id = u.id
                            AND f.enabled
                    )
                )
                AND (
                    NOT u.mfa_required
                    OR s.factor_level = 'mfa'
                )
            FOR UPDATE OF u;

            IF v_user IS NULL THEN
                RAISE EXCEPTION 'Access denied'
                    USING ERRCODE = '42501';
            END IF;

            FOR v_entry IN
                SELECT d.tenant_id
                FROM noctyrax.membership_directory AS d
                WHERE d.user_id = v_user
                ORDER BY d.tenant_id
            LOOP
                PERFORM set_config(
                    'noctyrax.tenant_id',
                    v_entry.tenant_id::text,
                    true
                );

                RETURN QUERY
                SELECT
                    o.id,
                    o.slug,
                    m.id,
                    o.policy_version
                FROM noctyrax.organizations AS o
                JOIN noctyrax.memberships AS m
                    ON m.tenant_id = o.id
                WHERE o.id = v_entry.tenant_id
                    AND m.user_id = v_user
                    AND m.status = 'active'
                    AND o.status = 'active';
            END LOOP;

            PERFORM set_config(
                'noctyrax.tenant_id',
                '',
                true
            );
        END;
        $function$;

        ALTER FUNCTION noctyrax.list_my_organizations(text)
        OWNER TO noctyrax_owner;

        REVOKE ALL
        ON FUNCTION noctyrax.list_my_organizations(text)
        FROM PUBLIC;

        GRANT EXECUTE
        ON FUNCTION noctyrax.list_my_organizations(text)
        TO noctyrax_runtime;
    """)


def downgrade():
    if (
        os.environ.get("NOCTYRAX_ALLOW_FOUNDATION_DOWNGRADE") != "disposable"
        or make_url(os.environ["NOCTYRAX_MIGRATION_URL"]).database != "noctyrax_test"
    ):
        raise RuntimeError("Rollback is restricted to the disposable database")

    op.execute("""
        DROP FUNCTION noctyrax.list_my_organizations(text);

        DROP TRIGGER sync_membership_directory
        ON noctyrax.memberships;

        DROP FUNCTION noctyrax.sync_membership_directory();

        DROP TABLE noctyrax.membership_directory;
    """)
