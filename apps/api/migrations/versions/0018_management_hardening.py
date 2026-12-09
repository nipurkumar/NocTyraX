"""Invitation listing and membership security hardening."""

import os

from alembic import op
from sqlalchemy.engine import make_url

revision = "0018_management_hardening"
down_revision = "0017_team_management"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        CREATE FUNCTION noctyrax.list_organization_invitations(
            p_session_token text,
            p_tenant uuid,
            p_limit integer,
            p_offset integer
        )
        RETURNS TABLE (
            invitation_id uuid,
            email varchar,
            role_name varchar,
            status text,
            invited_by uuid,
            created_at timestamptz,
            expires_at timestamptz,
            accepted_at timestamptz,
            revoked_at timestamptz
        )
        LANGUAGE plpgsql
        SECURITY DEFINER
        SET search_path = pg_catalog, pg_temp
        AS $function$
        DECLARE
            v_previous_scope text;
        BEGIN
            v_previous_scope := COALESCE(
                current_setting('noctyrax.tenant_id', true),
                ''
            );

            IF p_limit IS NULL
                OR p_limit NOT BETWEEN 1 AND 100
                OR p_offset IS NULL
                OR p_offset NOT BETWEEN 0 AND 100000
            THEN
                RAISE EXCEPTION 'Invalid pagination'
                    USING ERRCODE = '22023';
            END IF;

            PERFORM noctyrax.require_management_access(
                p_session_token,
                p_tenant,
                'users.manage'
            );

            RETURN QUERY
            SELECT
                i.id,
                i.email,
                r.name,
                CASE
                    WHEN i.accepted_at IS NOT NULL
                        THEN 'accepted'
                    WHEN i.revoked_at IS NOT NULL
                        THEN 'revoked'
                    WHEN i.expires_at <= clock_timestamp()
                        THEN 'expired'
                    ELSE 'pending'
                END,
                i.invited_by,
                i.created_at,
                i.expires_at,
                i.accepted_at,
                i.revoked_at
            FROM noctyrax.organization_invitations AS i
            JOIN noctyrax.roles AS r
                ON r.tenant_id = i.tenant_id
                AND r.id = i.role_id
            WHERE i.tenant_id = p_tenant
            ORDER BY i.created_at DESC, i.id
            LIMIT p_limit
            OFFSET p_offset;

            PERFORM set_config(
                'noctyrax.tenant_id',
                v_previous_scope,
                true
            );
        END;
        $function$;

        ALTER FUNCTION noctyrax.list_organization_invitations(
            text, uuid, integer, integer
        ) OWNER TO noctyrax_owner;

        REVOKE ALL ON FUNCTION
            noctyrax.list_organization_invitations(
                text, uuid, integer, integer
            )
        FROM PUBLIC;

        GRANT EXECUTE ON FUNCTION
            noctyrax.list_organization_invitations(
                text, uuid, integer, integer
            )
        TO noctyrax_runtime;
    """)

    op.execute("""
        CREATE FUNCTION noctyrax.validate_membership_reactivation()
        RETURNS trigger
        LANGUAGE plpgsql
        SECURITY DEFINER
        SET search_path = pg_catalog, pg_temp
        AS $function$
        DECLARE
            v_account_status text;
            v_required boolean;
            v_privileged boolean;
        BEGIN
            IF NEW.status <> 'active'
                OR OLD.status = 'active'
            THEN
                RETURN NEW;
            END IF;

            IF OLD.status = 'removed' THEN
                RAISE EXCEPTION 'Removed membership is permanent'
                    USING ERRCODE = '42501';
            END IF;

            SELECT u.status, u.mfa_required
            INTO v_account_status, v_required
            FROM noctyrax.users AS u
            WHERE u.id = NEW.user_id
            FOR UPDATE NOWAIT;

            IF NOT FOUND OR v_account_status <> 'active' THEN
                RAISE EXCEPTION 'Account unavailable'
                    USING ERRCODE = '42501';
            END IF;

            SELECT EXISTS (
                SELECT 1
                FROM noctyrax.member_roles AS mr
                JOIN noctyrax.role_permissions AS rp
                    ON rp.tenant_id = mr.tenant_id
                    AND rp.role_id = mr.role_id
                WHERE mr.tenant_id = NEW.tenant_id
                    AND mr.membership_id = NEW.id
                    AND rp.permission_code IN (
                        'organization.manage',
                        'users.manage',
                        'roles.manage',
                        'teams.manage',
                        'integrations.manage',
                        'assets.manage',
                        'intelligence.manage',
                        'automation.approve',
                        'automation.create',
                        'automation.execute',
                        'detection.create',
                        'detection.publish',
                        'evidence.exchange',
                        'evidence.export',
                        'incidents.assign',
                        'incidents.close',
                        'alerts.assign',
                        'audit.read',
                        'ai.request'
                    )
            ) INTO v_privileged;

            IF v_privileged OR v_required THEN
                IF NOT v_required
                    OR NOT EXISTS (
                        SELECT 1
                        FROM noctyrax.mfa_totp AS f
                        WHERE f.user_id = NEW.user_id
                            AND f.enabled
                    )
                THEN
                    RAISE EXCEPTION 'Target MFA required'
                        USING ERRCODE = '42501';
                END IF;
            END IF;

            RETURN NEW;
        END;
        $function$;

        ALTER FUNCTION noctyrax.validate_membership_reactivation()
        OWNER TO noctyrax_owner;

        REVOKE ALL ON FUNCTION
            noctyrax.validate_membership_reactivation()
        FROM PUBLIC;

        CREATE TRIGGER validate_membership_reactivation
        BEFORE UPDATE OF status ON noctyrax.memberships
        FOR EACH ROW
        EXECUTE FUNCTION
            noctyrax.validate_membership_reactivation();
    """)


def downgrade():
    if (
        os.environ.get("NOCTYRAX_ALLOW_FOUNDATION_DOWNGRADE") != "disposable"
        or make_url(os.environ["NOCTYRAX_MIGRATION_URL"]).database != "noctyrax_test"
    ):
        raise RuntimeError("Rollback is restricted to the disposable database")

    op.execute("""
        DROP TRIGGER validate_membership_reactivation
        ON noctyrax.memberships;

        DROP FUNCTION
            noctyrax.validate_membership_reactivation();

        DROP FUNCTION noctyrax.list_organization_invitations(
            text, uuid, integer, integer
        );
    """)
