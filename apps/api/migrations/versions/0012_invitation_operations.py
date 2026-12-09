"""Controlled organization invitation issuance and revocation."""

import os

from alembic import op
from sqlalchemy.engine import make_url

revision = "0012_invitation_operations"
down_revision = "0011_organization_invitations"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        CREATE FUNCTION noctyrax.issue_organization_invitation(
            p_session_token text,
            p_tenant uuid,
            p_email text,
            p_role_name text,
            p_invitation_token text,
            p_request_id uuid
        )
        RETURNS uuid
        LANGUAGE plpgsql
        SECURITY DEFINER
        SET search_path = pg_catalog, pg_temp
        AS $function$
        DECLARE
            v_actor uuid;
            v_role uuid;
            v_invitation uuid := gen_random_uuid();
            v_digest char(64);
            v_previous_scope text;
        BEGIN
            v_previous_scope := COALESCE(
                current_setting('noctyrax.tenant_id', true),
                ''
            );

            IF p_email IS NULL
                OR length(p_email) > 254
                OR p_email <> lower(btrim(p_email))
                OR p_email !~ '^[^[:space:]@]+@[^[:space:]@]+$'
                OR p_request_id IS NULL
                OR p_invitation_token IS NULL
                OR length(p_invitation_token) <> 43
                OR p_invitation_token !~ '^[A-Za-z0-9_-]+$'
            THEN
                RAISE EXCEPTION 'Invalid invitation'
                    USING ERRCODE = '22023';
            END IF;

            v_actor := noctyrax.require_management_access(
                p_session_token,
                p_tenant,
                'users.manage'
            );

            PERFORM noctyrax.require_management_access(
                p_session_token,
                p_tenant,
                'roles.manage'
            );

            -- Administrator assignment requires a separate workflow.
            IF p_role_name IS NULL OR p_role_name NOT IN (
                'SOC Manager',
                'SOC L1 Analyst',
                'SOC L2 Analyst',
                'SOC L3 Analyst',
                'Threat Hunter',
                'Incident Commander',
                'Security Auditor'
            ) THEN
                RAISE EXCEPTION 'Role assignment denied'
                    USING ERRCODE = '42501';
            END IF;

            SELECT id INTO v_role
            FROM noctyrax.roles
            WHERE tenant_id = p_tenant
                AND name = p_role_name;

            IF v_role IS NULL THEN
                RAISE EXCEPTION 'Role unavailable'
                    USING ERRCODE = '42501';
            END IF;

            -- Existing memberships cannot be modified through invitations.
            IF EXISTS (
                SELECT 1
                FROM noctyrax.memberships AS m
                JOIN noctyrax.users AS u
                    ON u.id = m.user_id
                WHERE m.tenant_id = p_tenant
                    AND u.email = p_email
            ) THEN
                RAISE EXCEPTION 'Invitation unavailable'
                    USING ERRCODE = '23505';
            END IF;

            -- Expired invitations must not block future invitations.
            UPDATE noctyrax.organization_invitations
            SET revoked_at = clock_timestamp()
            WHERE tenant_id = p_tenant
                AND email = p_email
                AND accepted_at IS NULL
                AND revoked_at IS NULL
                AND expires_at <= clock_timestamp();
                        DELETE FROM noctyrax.invitation_directory AS d
            USING noctyrax.organization_invitations AS i
            WHERE d.tenant_id = p_tenant
                AND i.tenant_id = d.tenant_id
                AND i.id = d.invitation_id
                AND i.email = p_email
                AND i.revoked_at IS NOT NULL;

            v_digest := encode(
                sha256(convert_to(p_invitation_token, 'UTF8')),
                'hex'
            )::char(64);

            INSERT INTO noctyrax.organization_invitations (
                id,
                tenant_id,
                email,
                role_id,
                invited_by,
                token_digest,
                expires_at
            )
            VALUES (
                v_invitation,
                p_tenant,
                p_email,
                v_role,
                v_actor,
                v_digest,
                clock_timestamp() + interval '24 hours'
            );

            INSERT INTO noctyrax.invitation_directory (
                token_digest,
                tenant_id,
                invitation_id
            )
            VALUES (
                v_digest,
                p_tenant,
                v_invitation
            );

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
                'invitation.created',
                'allowed',
                p_request_id
            );

            PERFORM set_config(
                'noctyrax.tenant_id',
                v_previous_scope,
                true
            );

            RETURN v_invitation;
        END;
        $function$;

        ALTER FUNCTION noctyrax.issue_organization_invitation(
            text, uuid, text, text, text, uuid
        ) OWNER TO noctyrax_owner;

        REVOKE ALL ON FUNCTION
            noctyrax.issue_organization_invitation(
                text, uuid, text, text, text, uuid
            )
        FROM PUBLIC;

        GRANT EXECUTE ON FUNCTION
            noctyrax.issue_organization_invitation(
                text, uuid, text, text, text, uuid
            )
        TO noctyrax_runtime;
    """)

    op.execute("""
        CREATE FUNCTION noctyrax.revoke_organization_invitation(
            p_session_token text,
            p_tenant uuid,
            p_invitation uuid,
            p_request_id uuid
        )
        RETURNS boolean
        LANGUAGE plpgsql
        SECURITY DEFINER
        SET search_path = pg_catalog, pg_temp
        AS $function$
        DECLARE
            v_actor uuid;
            v_previous_scope text;
        BEGIN
            v_previous_scope := COALESCE(
                current_setting('noctyrax.tenant_id', true),
                ''
            );

            v_actor := noctyrax.require_management_access(
                p_session_token,
                p_tenant,
                'users.manage'
            );

            UPDATE noctyrax.organization_invitations
            SET revoked_at = clock_timestamp()
            WHERE id = p_invitation
                AND tenant_id = p_tenant
                AND accepted_at IS NULL
                AND revoked_at IS NULL;

            IF NOT FOUND THEN
                RAISE EXCEPTION 'Invitation unavailable'
                    USING ERRCODE = '42501';
            END IF;

            DELETE FROM noctyrax.invitation_directory
            WHERE tenant_id = p_tenant
                AND invitation_id = p_invitation;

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
                'invitation.revoked',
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

        ALTER FUNCTION noctyrax.revoke_organization_invitation(
            text, uuid, uuid, uuid
        ) OWNER TO noctyrax_owner;

        REVOKE ALL ON FUNCTION
            noctyrax.revoke_organization_invitation(
                text, uuid, uuid, uuid
            )
        FROM PUBLIC;

        GRANT EXECUTE ON FUNCTION
            noctyrax.revoke_organization_invitation(
                text, uuid, uuid, uuid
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
        DROP FUNCTION noctyrax.revoke_organization_invitation(
            text, uuid, uuid, uuid
        );

        DROP FUNCTION noctyrax.issue_organization_invitation(
            text, uuid, text, text, text, uuid
        );
    """)
