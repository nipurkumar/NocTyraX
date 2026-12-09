"""Protected organization role assignment and removal."""

import os

from alembic import op
from sqlalchemy.engine import make_url

revision = "0015_role_management"
down_revision = "0014_member_management"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        CREATE FUNCTION noctyrax.change_member_role(
            p_session_token text,
            p_tenant uuid,
            p_member uuid,
            p_role_name text,
            p_assign boolean,
            p_request_id uuid
        )
        RETURNS boolean
        LANGUAGE plpgsql
        SECURITY DEFINER
        SET search_path = pg_catalog, pg_temp
        AS $function$
        DECLARE
            v_actor uuid;
            v_target_user uuid;
            v_role uuid;
            v_previous_scope text;
            v_privileged boolean;
            v_changed integer;
            v_action text;
        BEGIN
            v_previous_scope := COALESCE(
                current_setting('noctyrax.tenant_id', true),
                ''
            );

            IF p_member IS NULL
                OR p_role_name IS NULL
                OR p_assign IS NULL
                OR p_request_id IS NULL
                OR p_role_name NOT IN (
                    'SOC Manager',
                    'SOC L1 Analyst',
                    'SOC L2 Analyst',
                    'SOC L3 Analyst',
                    'Threat Hunter',
                    'Incident Commander',
                    'Security Auditor'
                )
            THEN
                RAISE EXCEPTION 'Role operation denied'
                    USING ERRCODE = '42501';
            END IF;

            v_actor := noctyrax.require_management_access(
                p_session_token,
                p_tenant,
                'roles.manage'
            );

            IF v_actor = p_member THEN
                RAISE EXCEPTION 'Self modification denied'
                    USING ERRCODE = '42501';
            END IF;

            SELECT m.user_id
            INTO v_target_user
            FROM noctyrax.memberships AS m
            WHERE m.tenant_id = p_tenant
                AND m.id = p_member
                AND (
                    NOT p_assign
                    OR m.status = 'active'
                );

            IF NOT FOUND THEN
                RAISE EXCEPTION 'Membership unavailable'
                    USING ERRCODE = '42501';
            END IF;

            -- Do not wait on a target account while holding
            -- the organization management lock.
            PERFORM 1
            FROM noctyrax.users
            WHERE id = v_target_user
                AND (
                    NOT p_assign
                    OR status = 'active'
                )
            FOR UPDATE NOWAIT;

            IF NOT FOUND THEN
                RAISE EXCEPTION 'Account unavailable'
                    USING ERRCODE = '42501';
            END IF;

            -- Administrator modifications require a dedicated
            -- ownership-transfer workflow.
            IF EXISTS (
                SELECT 1
                FROM noctyrax.member_roles AS mr
                JOIN noctyrax.roles AS r
                    ON r.tenant_id = mr.tenant_id
                    AND r.id = mr.role_id
                WHERE mr.tenant_id = p_tenant
                    AND mr.membership_id = p_member
                    AND r.name = 'Organization Administrator'
            ) THEN
                RAISE EXCEPTION 'Administrator modification denied'
                    USING ERRCODE = '42501';
            END IF;

            SELECT id INTO v_role
            FROM noctyrax.roles
            WHERE tenant_id = p_tenant
                AND name = p_role_name;

            IF NOT FOUND THEN
                RAISE EXCEPTION 'Role unavailable'
                    USING ERRCODE = '42501';
            END IF;

            IF p_assign THEN
                -- Reject administrative grants through
                -- non-administrator role names.
                IF EXISTS (
                    SELECT 1
                    FROM noctyrax.role_permissions
                    WHERE tenant_id = p_tenant
                        AND role_id = v_role
                        AND (
                            permission_scope <> 'organization'
                            OR permission_code IN (
                                'organization.manage',
                                'users.manage',
                                'roles.manage',
                                'teams.manage',
                                'integrations.manage'
                            )
                        )
                ) THEN
                    RAISE EXCEPTION 'Role assignment denied'
                        USING ERRCODE = '42501';
                END IF;

                SELECT EXISTS (
                    SELECT 1
                    FROM noctyrax.role_permissions
                    WHERE tenant_id = p_tenant
                        AND role_id = v_role
                        AND permission_code IN (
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

                IF v_privileged THEN
                    IF NOT EXISTS (
                        SELECT 1
                        FROM noctyrax.mfa_totp
                        WHERE user_id = v_target_user
                            AND enabled
                    ) THEN
                        RAISE EXCEPTION 'Target MFA required'
                            USING ERRCODE = '42501';
                    END IF;
                END IF;

                INSERT INTO noctyrax.member_roles (
                    tenant_id,
                    membership_id,
                    role_id
                )
                VALUES (
                    p_tenant,
                    p_member,
                    v_role
                )
                ON CONFLICT (
                    tenant_id,
                    membership_id,
                    role_id
                )
                DO NOTHING;

                GET DIAGNOSTICS v_changed = ROW_COUNT;

                IF v_changed > 0 AND v_privileged THEN
                    UPDATE noctyrax.users
                    SET mfa_required = true
                    WHERE id = v_target_user;

                    UPDATE noctyrax.sessions
                    SET revoked_at = now()
                    WHERE user_id = v_target_user
                        AND revoked_at IS NULL;
                END IF;

                v_action := 'membership.role_assigned';
            ELSE
                DELETE FROM noctyrax.member_roles
                WHERE tenant_id = p_tenant
                    AND membership_id = p_member
                    AND role_id = v_role;

                GET DIAGNOSTICS v_changed = ROW_COUNT;

                v_action := 'membership.role_removed';
            END IF;

            IF v_changed > 0 THEN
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
            END IF;

            PERFORM set_config(
                'noctyrax.tenant_id',
                v_previous_scope,
                true
            );

            RETURN v_changed > 0;
        END;
        $function$;

        ALTER FUNCTION noctyrax.change_member_role(
            text, uuid, uuid, text, boolean, uuid
        ) OWNER TO noctyrax_owner;

        REVOKE ALL ON FUNCTION
            noctyrax.change_member_role(
                text, uuid, uuid, text, boolean, uuid
            )
        FROM PUBLIC;

        GRANT EXECUTE ON FUNCTION
            noctyrax.change_member_role(
                text, uuid, uuid, text, boolean, uuid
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
        DROP FUNCTION noctyrax.change_member_role(
            text, uuid, uuid, text, boolean, uuid
        )
    """)
