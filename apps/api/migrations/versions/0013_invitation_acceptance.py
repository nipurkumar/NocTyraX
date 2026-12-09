"""Atomic organization invitation acceptance."""

import os

from alembic import op
from sqlalchemy.engine import make_url

revision = "0013_invitation_acceptance"
down_revision = "0012_invitation_operations"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        CREATE FUNCTION noctyrax.accept_organization_invitation(
            p_session_token text,
            p_invitation_token text,
            p_request_id uuid
        )
        RETURNS uuid
        LANGUAGE plpgsql
        SECURITY DEFINER
        SET search_path = pg_catalog, pg_temp
        AS $function$
        DECLARE
            v_user uuid;
            v_email text;
            v_tenant uuid;
            v_invitation_id uuid;
            v_invitation record;
            v_member uuid := gen_random_uuid();
            v_digest char(64);
            v_privileged boolean;
            v_previous_scope text;
        BEGIN
            v_previous_scope := COALESCE(
                current_setting('noctyrax.tenant_id', true),
                ''
            );

            IF v_previous_scope <> ''
                OR p_request_id IS NULL
                OR p_invitation_token IS NULL
                OR length(p_invitation_token) <> 43
                OR p_invitation_token !~ '^[A-Za-z0-9_-]+$'
            THEN
                RAISE EXCEPTION 'Invitation unavailable'
                    USING ERRCODE = '42501';
            END IF;

            v_user := noctyrax.verified_session_user(
                p_session_token,
                false
            );

            SELECT email INTO v_email
            FROM noctyrax.users
            WHERE id = v_user
                AND status = 'active';

            v_digest := encode(
                sha256(convert_to(p_invitation_token, 'UTF8')),
                'hex'
            )::char(64);

            SELECT tenant_id, invitation_id
            INTO v_tenant, v_invitation_id
            FROM noctyrax.invitation_directory
            WHERE token_digest = v_digest;

            IF NOT FOUND THEN
                RAISE EXCEPTION 'Invitation unavailable'
                    USING ERRCODE = '42501';
            END IF;

            PERFORM set_config(
                'noctyrax.tenant_id',
                v_tenant::text,
                true
            );

            -- Serialize membership mutations within the organization.
            PERFORM 1
            FROM noctyrax.organizations
            WHERE id = v_tenant
                AND status = 'active'
            FOR UPDATE;

            IF NOT FOUND THEN
                RAISE EXCEPTION 'Invitation unavailable'
                    USING ERRCODE = '42501';
            END IF;

            SELECT *
            INTO v_invitation
            FROM noctyrax.organization_invitations
            WHERE id = v_invitation_id
                AND tenant_id = v_tenant
                AND token_digest = v_digest
                AND email = v_email
                AND accepted_at IS NULL
                AND revoked_at IS NULL
                AND expires_at > clock_timestamp()
            FOR UPDATE;

            IF NOT FOUND THEN
                RAISE EXCEPTION 'Invitation unavailable'
                    USING ERRCODE = '42501';
            END IF;

            -- Revalidate the issuer's current authority.
            IF NOT EXISTS (
                SELECT 1
                FROM noctyrax.memberships AS m
                JOIN noctyrax.users AS u
                    ON u.id = m.user_id
                WHERE m.tenant_id = v_tenant
                    AND m.id = v_invitation.invited_by
                    AND m.status = 'active'
                    AND u.status = 'active'
                    AND EXISTS (
                        SELECT 1
                        FROM noctyrax.mfa_totp AS f
                        WHERE f.user_id = u.id
                            AND f.enabled
                    )
                    AND (
                        SELECT count(DISTINCT rp.permission_code)
                        FROM noctyrax.member_roles AS mr
                        JOIN noctyrax.role_permissions AS rp
                            ON rp.tenant_id = mr.tenant_id
                            AND rp.role_id = mr.role_id
                        WHERE mr.tenant_id = v_tenant
                            AND mr.membership_id = m.id
                            AND rp.permission_scope = 'organization'
                            AND rp.permission_code IN (
                                'users.manage',
                                'roles.manage'
                            )
                    ) = 2
            ) THEN
                RAISE EXCEPTION 'Invitation unavailable'
                    USING ERRCODE = '42501';
            END IF;

            -- Reject existing memberships, including suspended ones.
            IF EXISTS (
                SELECT 1
                FROM noctyrax.memberships
                WHERE tenant_id = v_tenant
                    AND user_id = v_user
            ) THEN
                RAISE EXCEPTION 'Invitation unavailable'
                    USING ERRCODE = '42501';
            END IF;

            -- Revalidate the role against the permitted templates.
            IF NOT EXISTS (
                SELECT 1
                FROM noctyrax.roles
                WHERE tenant_id = v_tenant
                    AND id = v_invitation.role_id
                    AND name IN (
                        'SOC Manager',
                        'SOC L1 Analyst',
                        'SOC L2 Analyst',
                        'SOC L3 Analyst',
                        'Threat Hunter',
                        'Incident Commander',
                        'Security Auditor'
                    )
            ) THEN
                RAISE EXCEPTION 'Role assignment denied'
                    USING ERRCODE = '42501';
            END IF;

            -- Prevent administrative permissions through invitations.
            IF EXISTS (
                SELECT 1
                FROM noctyrax.role_permissions
                WHERE tenant_id = v_tenant
                    AND role_id = v_invitation.role_id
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

            -- Evaluate the actual permissions, not just the role name.
            SELECT EXISTS (
                SELECT 1
                FROM noctyrax.role_permissions
                WHERE tenant_id = v_tenant
                    AND role_id = v_invitation.role_id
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
                -- Requires enrolled MFA and an MFA-authenticated session.
                PERFORM noctyrax.verified_session_user(
                    p_session_token,
                    true
                );

                UPDATE noctyrax.users
                SET mfa_required = true
                WHERE id = v_user;
            END IF;

            INSERT INTO noctyrax.memberships (
                id,
                tenant_id,
                user_id,
                status
            )
            VALUES (
                v_member,
                v_tenant,
                v_user,
                'active'
            );

            INSERT INTO noctyrax.member_roles (
                tenant_id,
                membership_id,
                role_id
            )
            VALUES (
                v_tenant,
                v_member,
                v_invitation.role_id
            );

            UPDATE noctyrax.organization_invitations
            SET accepted_at = clock_timestamp(),
                accepted_by = v_member
            WHERE tenant_id = v_tenant
                AND id = v_invitation_id;

            DELETE FROM noctyrax.invitation_directory
            WHERE token_digest = v_digest;

            UPDATE noctyrax.organizations
            SET policy_version = policy_version + 1
            WHERE id = v_tenant;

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
                v_tenant,
                v_member,
                'invitation.accepted',
                'allowed',
                p_request_id
            );

            PERFORM set_config(
                'noctyrax.tenant_id',
                v_previous_scope,
                true
            );

            RETURN v_tenant;
        END;
        $function$;

        ALTER FUNCTION noctyrax.accept_organization_invitation(
            text, text, uuid
        ) OWNER TO noctyrax_owner;

        REVOKE ALL ON FUNCTION
            noctyrax.accept_organization_invitation(
                text, text, uuid
            )
        FROM PUBLIC;

        GRANT EXECUTE ON FUNCTION
            noctyrax.accept_organization_invitation(
                text, text, uuid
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
        DROP FUNCTION noctyrax.accept_organization_invitation(
            text, text, uuid
        )
    """)
