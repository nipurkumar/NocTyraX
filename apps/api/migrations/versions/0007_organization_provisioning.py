"""Controlled organization provisioning with verified MFA sessions."""

import os

from alembic import op
from sqlalchemy.engine import make_url

revision = "0007_organization_provisioning"
down_revision = "0006_organization_access"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        CREATE FUNCTION noctyrax.create_organization(
            p_session_token text,
            p_slug text
        )
        RETURNS uuid
        LANGUAGE plpgsql
        SECURITY DEFINER
        SET search_path = pg_catalog, pg_temp
        AS $function$
        DECLARE
            v_user uuid;
            v_session_digest text;
            v_tenant uuid := gen_random_uuid();
            v_member uuid := gen_random_uuid();
            v_role uuid;
            v_template record;
            v_inserted integer;
        BEGIN
            -- Validate the original session credential.
            IF p_session_token IS NULL
                OR char_length(p_session_token) <> 43
                OR p_session_token !~ '^[A-Za-z0-9_-]+$'
            THEN
                RAISE EXCEPTION 'Organization creation denied'
                    USING ERRCODE = '42501';
            END IF;

            -- Validate the organization slug.
            IF p_slug IS NULL
                OR char_length(p_slug) < 3
                OR char_length(p_slug) > 63
                OR p_slug !~ '^[a-z0-9]+(-[a-z0-9]+)*$'
            THEN
                RAISE EXCEPTION 'Invalid organization slug'
                    USING ERRCODE = '22023';
            END IF;

            -- Reject transactions with an existing tenant context.
            IF NULLIF(
                current_setting('noctyrax.tenant_id', true),
                ''
            ) IS NOT NULL THEN
                RAISE EXCEPTION 'Tenant context already established'
                    USING ERRCODE = '42501';
            END IF;

            -- Derive the stored SHA-256 session digest.
            v_session_digest := encode(
                sha256(convert_to(p_session_token, 'UTF8')),
                'hex'
            );

            -- Lock the account before checking authentication state.
            SELECT u.id
            INTO v_user
            FROM noctyrax.sessions AS s
            JOIN noctyrax.users AS u
                ON u.id = s.user_id
            WHERE s.digest = v_session_digest::char(64)
                AND u.status = 'active'
            FOR UPDATE OF u;

            IF v_user IS NULL THEN
                RAISE EXCEPTION 'Organization creation denied'
                    USING ERRCODE = '42501';
            END IF;

            -- Recheck session validity after acquiring the account lock.
            IF NOT EXISTS (
                SELECT 1
                FROM noctyrax.sessions AS s
                JOIN noctyrax.users AS u
                    ON u.id = s.user_id
                WHERE s.digest = v_session_digest::char(64)
                    AND s.user_id = v_user
                    AND u.status = 'active'
                    AND s.revoked_at IS NULL
                    AND s.expires_at > clock_timestamp()
                    AND s.idle_until > clock_timestamp()
                    AND s.factor_level = 'mfa'
                    AND EXISTS (
                        SELECT 1
                        FROM noctyrax.mfa_totp AS f
                        WHERE f.user_id = v_user
                            AND f.enabled
                    )
            ) THEN
                RAISE EXCEPTION 'Organization creation denied'
                    USING ERRCODE = '42501';
            END IF;

            -- Establish transaction-local tenant isolation.
            PERFORM set_config(
                'noctyrax.tenant_id',
                v_tenant::text,
                true
            );

            -- Create the organization.
            INSERT INTO noctyrax.organizations (
                id,
                slug,
                status,
                policy_version
            )
            VALUES (
                v_tenant,
                p_slug,
                'active',
                1
            );

            -- Create the initial active membership.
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

            -- Initialize all eight organization role templates.
            FOR v_template IN
                SELECT *
                FROM (
                    VALUES
                    (
                        'Organization Administrator',
                        'organization.manage users.manage '
                        'roles.manage teams.manage '
                        'integrations.manage assets.read'
                    ),
                    (
                        'SOC Manager',
                        'alerts.read alerts.triage alerts.assign '
                        'alerts.escalate incidents.read '
                        'incidents.create incidents.assign '
                        'reports.read reports.generate '
                        'automation.approve'
                    ),
                    (
                        'SOC L1 Analyst',
                        'alerts.read alerts.triage '
                        'alerts.escalate incidents.read'
                    ),
                    (
                        'SOC L2 Analyst',
                        'alerts.read alerts.triage alerts.escalate '
                        'incidents.read incidents.create '
                        'incidents.investigate evidence.read '
                        'evidence.upload events.read correlation.read'
                    ),
                    (
                        'SOC L3 Analyst',
                        'alerts.read alerts.triage alerts.assign '
                        'alerts.escalate incidents.read '
                        'incidents.investigate evidence.read '
                        'evidence.upload events.read correlation.read '
                        'intelligence.read detection.read '
                        'detection.create detection.test '
                        'automation.read automation.create '
                        'automation.execute'
                    ),
                    (
                        'Threat Hunter',
                        'events.read hunting.execute '
                        'intelligence.read intelligence.manage '
                        'attack.read detection.read '
                        'detection.create detection.test '
                        'correlation.read'
                    ),
                    (
                        'Incident Commander',
                        'alerts.read alerts.escalate '
                        'incidents.read incidents.create '
                        'incidents.assign incidents.investigate '
                        'incidents.close evidence.read '
                        'evidence.upload evidence.export '
                        'reports.read reports.generate '
                        'automation.read automation.approve'
                    ),
                    (
                        'Security Auditor',
                        'audit.read reports.read detection.read'
                    )
                ) AS templates(role_name, grants)
            LOOP
                v_role := gen_random_uuid();

                INSERT INTO noctyrax.roles (
                    id,
                    tenant_id,
                    name
                )
                VALUES (
                    v_role,
                    v_tenant,
                    v_template.role_name
                );

                -- Only organization-scoped permissions are permitted.
                INSERT INTO noctyrax.role_permissions (
                    tenant_id,
                    role_id,
                    permission_code,
                    permission_scope
                )
                SELECT
                    v_tenant,
                    v_role,
                    code,
                    'organization'
                FROM noctyrax.permissions
                WHERE scope = 'organization'
                    AND code = ANY(
                        string_to_array(
                            v_template.grants,
                            ' '
                        )
                    );

                GET DIAGNOSTICS v_inserted = ROW_COUNT;

                -- Reject incomplete permission initialization.
                IF v_inserted <> cardinality(
                    string_to_array(
                        v_template.grants,
                        ' '
                    )
                ) THEN
                    RAISE EXCEPTION
                        'Role permission catalog incomplete';
                END IF;

                -- Assign only the administrator role to the creator.
                IF v_template.role_name =
                    'Organization Administrator'
                THEN
                    INSERT INTO noctyrax.member_roles (
                        tenant_id,
                        membership_id,
                        role_id
                    )
                    VALUES (
                        v_tenant,
                        v_member,
                        v_role
                    );
                END IF;
            END LOOP;

            -- Require MFA for the privileged organization creator.
            UPDATE noctyrax.users
            SET mfa_required = true
            WHERE id = v_user;

            -- Record organization creation atomically.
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
                'organization.created',
                'allowed',
                gen_random_uuid()
            );

            -- Restore the initially empty tenant context.
            PERFORM set_config(
                'noctyrax.tenant_id',
                '',
                true
            );

            RETURN v_tenant;
        END;
        $function$;
    """)

    op.execute("""
        ALTER FUNCTION noctyrax.create_organization(text, text)
        OWNER TO noctyrax_owner
    """)

    op.execute("""
        REVOKE ALL
        ON FUNCTION noctyrax.create_organization(text, text)
        FROM PUBLIC
    """)

    op.execute("""
        GRANT EXECUTE
        ON FUNCTION noctyrax.create_organization(text, text)
        TO noctyrax_runtime
    """)


def downgrade():
    if (
        os.environ.get("NOCTYRAX_ALLOW_FOUNDATION_DOWNGRADE") != "disposable"
        or make_url(os.environ["NOCTYRAX_MIGRATION_URL"]).database != "noctyrax_test"
    ):
        raise RuntimeError("Rollback is restricted to the disposable database")

    op.execute("""
        DROP FUNCTION noctyrax.create_organization(text, text)
    """)
