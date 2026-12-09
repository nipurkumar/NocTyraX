"""Tenant-scoped organization member management."""

import os

from alembic import op
from sqlalchemy.engine import make_url

revision = "0014_member_management"
down_revision = "0013_invitation_acceptance"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        CREATE FUNCTION noctyrax.list_organization_members(
            p_session_token text,
            p_tenant uuid,
            p_limit integer,
            p_offset integer
        )
        RETURNS TABLE (
            membership_id uuid,
            user_id uuid,
            email varchar,
            membership_status varchar,
            account_status varchar,
            joined_at timestamptz,
            roles text[],
            mfa_enrolled boolean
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
                OR p_limit < 1
                OR p_limit > 100
                OR p_offset IS NULL
                OR p_offset < 0
                OR p_offset > 100000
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
                m.id,
                u.id,
                u.email::varchar,
                m.status::varchar,
                u.status::varchar,
                m.created_at,
                ARRAY(
                    SELECT r.name::text
                    FROM noctyrax.member_roles AS mr
                    JOIN noctyrax.roles AS r
                        ON r.tenant_id = mr.tenant_id
                        AND r.id = mr.role_id
                    WHERE mr.tenant_id = p_tenant
                        AND mr.membership_id = m.id
                    ORDER BY r.name
                ),
                EXISTS (
                    SELECT 1
                    FROM noctyrax.mfa_totp AS f
                    WHERE f.user_id = u.id
                        AND f.enabled
                )
            FROM noctyrax.memberships AS m
            JOIN noctyrax.users AS u
                ON u.id = m.user_id
            WHERE m.tenant_id = p_tenant
            ORDER BY m.created_at, m.id
            LIMIT p_limit
            OFFSET p_offset;

            PERFORM set_config(
                'noctyrax.tenant_id',
                v_previous_scope,
                true
            );
        END;
        $function$;

        ALTER FUNCTION noctyrax.list_organization_members(
            text, uuid, integer, integer
        ) OWNER TO noctyrax_owner;

        REVOKE ALL ON FUNCTION
            noctyrax.list_organization_members(
                text, uuid, integer, integer
            )
        FROM PUBLIC;

        GRANT EXECUTE ON FUNCTION
            noctyrax.list_organization_members(
                text, uuid, integer, integer
            )
        TO noctyrax_runtime;
    """)

    op.execute("""
        CREATE FUNCTION noctyrax.set_member_status(
            p_session_token text,
            p_tenant uuid,
            p_member uuid,
            p_status text,
            p_request_id uuid
        )
        RETURNS boolean
        LANGUAGE plpgsql
        SECURITY DEFINER
        SET search_path = pg_catalog, pg_temp
        AS $function$
        DECLARE
            v_actor uuid;
            v_target record;
            v_previous_scope text;
            v_action text;
            v_is_admin boolean;
            v_privileged boolean;
        BEGIN
            v_previous_scope := COALESCE(
                current_setting('noctyrax.tenant_id', true),
                ''
            );

            IF p_member IS NULL
                OR p_request_id IS NULL
                OR p_status IS NULL
                OR p_status NOT IN ('active', 'suspended')
            THEN
                RAISE EXCEPTION 'Invalid membership operation'
                    USING ERRCODE = '22023';
            END IF;

            v_actor := noctyrax.require_management_access(
                p_session_token,
                p_tenant,
                'users.manage'
            );

            IF v_actor = p_member THEN
                RAISE EXCEPTION 'Self modification denied'
                    USING ERRCODE = '42501';
            END IF;

            SELECT m.id, m.user_id, m.status,
                u.status AS account_status,
                u.mfa_required
            INTO v_target
            FROM noctyrax.memberships AS m
            JOIN noctyrax.users AS u
                ON u.id = m.user_id
            WHERE m.tenant_id = p_tenant
                AND m.id = p_member
            FOR UPDATE OF m;

            IF NOT FOUND THEN
                RAISE EXCEPTION 'Membership unavailable'
                    USING ERRCODE = '42501';
            END IF;

            SELECT EXISTS (
                SELECT 1
                FROM noctyrax.member_roles AS mr
                JOIN noctyrax.roles AS r
                    ON r.tenant_id = mr.tenant_id
                    AND r.id = mr.role_id
                WHERE mr.tenant_id = p_tenant
                    AND mr.membership_id = p_member
                    AND r.name = 'Organization Administrator'
            ) INTO v_is_admin;

            -- Administrator lifecycle requires a separate
            -- protected ownership-transfer workflow.
            IF v_is_admin THEN
                RAISE EXCEPTION 'Administrator modification denied'
                    USING ERRCODE = '42501';
            END IF;

            IF v_target.status = p_status THEN
                PERFORM set_config(
                    'noctyrax.tenant_id',
                    v_previous_scope,
                    true
                );

                RETURN false;
            END IF;

            IF p_status = 'active' THEN
                IF v_target.account_status <> 'active' THEN
                    RAISE EXCEPTION 'Account unavailable'
                        USING ERRCODE = '42501';
                END IF;

                SELECT EXISTS (
                    SELECT 1
                    FROM noctyrax.member_roles AS mr
                    JOIN noctyrax.role_permissions AS rp
                        ON rp.tenant_id = mr.tenant_id
                        AND rp.role_id = mr.role_id
                    WHERE mr.tenant_id = p_tenant
                        AND mr.membership_id = p_member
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

                IF v_privileged OR v_target.mfa_required THEN
                    IF NOT v_target.mfa_required
                        OR NOT EXISTS (
                            SELECT 1
                            FROM noctyrax.mfa_totp AS f
                            WHERE f.user_id = v_target.user_id
                                AND f.enabled
                        )
                    THEN
                        RAISE EXCEPTION 'Target MFA required'
                            USING ERRCODE = '42501';
                    END IF;
                END IF;

                v_action := 'membership.reactivated';
            ELSE
                v_action := 'membership.suspended';
            END IF;

            UPDATE noctyrax.memberships
            SET status = p_status
            WHERE tenant_id = p_tenant
                AND id = p_member;

            UPDATE noctyrax.organizations
            SET policy_version = policy_version + 1
            WHERE id = p_tenant;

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
                v_action,
                'allowed',
                p_request_id
            );

            PERFORM set_config(
                'noctyrax.tenant_id',
                v_previous_scope,
                true
            );

            RETURN true;
        END;
        $function$;

        ALTER FUNCTION noctyrax.set_member_status(
            text, uuid, uuid, text, uuid
        ) OWNER TO noctyrax_owner;

        REVOKE ALL ON FUNCTION
            noctyrax.set_member_status(
                text, uuid, uuid, text, uuid
            )
        FROM PUBLIC;

        GRANT EXECUTE ON FUNCTION
            noctyrax.set_member_status(
                text, uuid, uuid, text, uuid
            )
        TO noctyrax_runtime;
    """)


def downgrade():
    if (
        os.environ.get("NOCTYRAX_ALLOW_FOUNDATION_DOWNGRADE") != "disposable"
        or make_url(os.environ["NOCTYRAX_MIGRATION_URL"]).database != "noctyrax_test"
    ):
        raise RuntimeError("Rollback is restricted to the disposable database")

    op.execute("""
        DROP FUNCTION noctyrax.set_member_status(
            text, uuid, uuid, text, uuid
        );

        DROP FUNCTION noctyrax.list_organization_members(
            text, uuid, integer, integer
        );
    """)
