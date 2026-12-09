"""Shared authorization boundary for organization management."""

import os

from alembic import op
from sqlalchemy.engine import make_url

revision = "0010_management_security"
down_revision = "0009_membership_directory"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        CREATE FUNCTION noctyrax.verified_session_user(
            p_session_token text,
            p_require_mfa boolean
        )
        RETURNS uuid
        LANGUAGE plpgsql
        SECURITY DEFINER
        SET search_path = pg_catalog, pg_temp
        AS $function$
        DECLARE
            v_user uuid;
            v_digest char(64);
        BEGIN
            IF p_session_token IS NULL
                OR char_length(p_session_token) <> 43
                OR p_session_token !~ '^[A-Za-z0-9_-]+$'
            THEN
                RAISE EXCEPTION 'Access denied'
                    USING ERRCODE = '42501';
            END IF;

            v_digest := encode(
                sha256(convert_to(p_session_token, 'UTF8')),
                'hex'
            )::char(64);

            SELECT u.id INTO v_user
            FROM noctyrax.users AS u
            JOIN noctyrax.sessions AS s
                ON s.user_id = u.id
            WHERE s.digest = v_digest
                AND u.status = 'active'
            FOR UPDATE OF u;

            IF v_user IS NULL THEN
                RAISE EXCEPTION 'Access denied'
                    USING ERRCODE = '42501';
            END IF;

            IF NOT EXISTS (
                SELECT 1
                FROM noctyrax.sessions AS s
                JOIN noctyrax.users AS u
                    ON u.id = s.user_id
                WHERE s.digest = v_digest
                    AND s.user_id = v_user
                    AND u.status = 'active'
                    AND s.revoked_at IS NULL
                    AND s.expires_at > clock_timestamp()
                    AND s.idle_until > clock_timestamp()
                    AND (
                        (
                            s.factor_level = 'mfa'
                            AND EXISTS (
                                SELECT 1
                                FROM noctyrax.mfa_totp AS f
                                WHERE f.user_id = v_user
                                    AND f.enabled
                            )
                        )
                        OR (
                            NOT p_require_mfa
                            AND NOT u.mfa_required
                            AND NOT EXISTS (
                                SELECT 1
                                FROM noctyrax.mfa_totp AS f
                                WHERE f.user_id = v_user
                                    AND f.enabled
                            )
                        )
                    )
            ) THEN
                RAISE EXCEPTION 'Access denied'
                    USING ERRCODE = '42501';
            END IF;

            RETURN v_user;
        END;
        $function$;

        ALTER FUNCTION noctyrax.verified_session_user(
            text, boolean
        ) OWNER TO noctyrax_owner;

        REVOKE ALL ON FUNCTION
            noctyrax.verified_session_user(text, boolean)
        FROM PUBLIC, noctyrax_runtime;
    """)

    op.execute("""
        CREATE FUNCTION noctyrax.require_management_access(
            p_session_token text,
            p_tenant uuid,
            p_permission text
        )
        RETURNS uuid
        LANGUAGE plpgsql
        SECURITY DEFINER
        SET search_path = pg_catalog, pg_temp
        AS $function$
        DECLARE
            v_user uuid;
            v_member uuid;
            v_scope text;
        BEGIN
            IF p_tenant IS NULL
                OR p_permission IS NULL
                OR p_permission NOT IN (
                    'organization.manage',
                    'users.manage',
                    'roles.manage',
                    'teams.manage',
                    'integrations.manage'
                )
            THEN
                RAISE EXCEPTION 'Access denied'
                    USING ERRCODE = '42501';
            END IF;

            v_user := noctyrax.verified_session_user(
                p_session_token,
                true
            );

            v_scope := NULLIF(
                current_setting('noctyrax.tenant_id', true),
                ''
            );

            IF v_scope IS NOT NULL
                AND v_scope <> p_tenant::text
            THEN
                RAISE EXCEPTION 'Tenant mismatch'
                    USING ERRCODE = '42501';
            END IF;

            PERFORM set_config(
                'noctyrax.tenant_id',
                p_tenant::text,
                true
            );

            -- Serialize organization management mutations.
            PERFORM 1
            FROM noctyrax.organizations
            WHERE id = p_tenant
                AND status = 'active'
            FOR UPDATE;

            IF NOT FOUND THEN
                RAISE EXCEPTION 'Access denied'
                    USING ERRCODE = '42501';
            END IF;

            SELECT m.id INTO v_member
            FROM noctyrax.memberships AS m
            WHERE m.tenant_id = p_tenant
                AND m.user_id = v_user
                AND m.status = 'active';

            IF v_member IS NULL THEN
                RAISE EXCEPTION 'Access denied'
                    USING ERRCODE = '42501';
            END IF;

            IF NOT EXISTS (
                SELECT 1
                FROM noctyrax.member_roles AS mr
                JOIN noctyrax.role_permissions AS rp
                    ON rp.tenant_id = mr.tenant_id
                    AND rp.role_id = mr.role_id
                WHERE mr.tenant_id = p_tenant
                    AND mr.membership_id = v_member
                    AND rp.permission_code = p_permission
                    AND rp.permission_scope = 'organization'
            ) THEN
                RAISE EXCEPTION 'Access denied'
                    USING ERRCODE = '42501';
            END IF;

            RETURN v_member;
        END;
        $function$;

        ALTER FUNCTION noctyrax.require_management_access(
            text, uuid, text
        ) OWNER TO noctyrax_owner;

        REVOKE ALL ON FUNCTION
            noctyrax.require_management_access(
                text, uuid, text
            )
        FROM PUBLIC, noctyrax_runtime;
    """)


def downgrade():
    if (
        os.environ.get("NOCTYRAX_ALLOW_FOUNDATION_DOWNGRADE") != "disposable"
        or make_url(os.environ["NOCTYRAX_MIGRATION_URL"]).database != "noctyrax_test"
    ):
        raise RuntimeError("Rollback is restricted to the disposable database")

    op.execute("""
        DROP FUNCTION noctyrax.require_management_access(
            text, uuid, text
        );

        DROP FUNCTION noctyrax.verified_session_user(
            text, boolean
        );
    """)
