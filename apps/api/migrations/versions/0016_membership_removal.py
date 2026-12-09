"""Permanent membership removal and identity protection."""

import os

from alembic import op
from sqlalchemy.engine import make_url

revision = "0016_membership_removal"
down_revision = "0015_role_management"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        ALTER TABLE noctyrax.memberships
        DROP CONSTRAINT ck_membership_status;

        ALTER TABLE noctyrax.memberships
        ADD CONSTRAINT ck_membership_status
        CHECK (
            status IN ('active', 'suspended', 'removed')
        );
    """)

    op.execute("""
        CREATE FUNCTION noctyrax.protect_membership_identity()
        RETURNS trigger
        LANGUAGE plpgsql
        SET search_path = pg_catalog, pg_temp
        AS $function$
        BEGIN
            IF NEW.id IS DISTINCT FROM OLD.id
                OR NEW.tenant_id IS DISTINCT FROM OLD.tenant_id
                OR NEW.user_id IS DISTINCT FROM OLD.user_id
                OR NEW.created_at IS DISTINCT FROM OLD.created_at
            THEN
                RAISE EXCEPTION 'Membership identity is immutable'
                    USING ERRCODE = '42501';
            END IF;

            IF OLD.status = 'removed'
                AND NEW.status <> 'removed'
            THEN
                RAISE EXCEPTION 'Removed membership is permanent'
                    USING ERRCODE = '42501';
            END IF;

            RETURN NEW;
        END;
        $function$;

        ALTER FUNCTION noctyrax.protect_membership_identity()
        OWNER TO noctyrax_owner;

        REVOKE ALL ON FUNCTION
            noctyrax.protect_membership_identity()
        FROM PUBLIC;

        CREATE TRIGGER protect_membership_identity
        BEFORE UPDATE ON noctyrax.memberships
        FOR EACH ROW
        EXECUTE FUNCTION
            noctyrax.protect_membership_identity();
    """)

    op.execute("""
        CREATE FUNCTION noctyrax.remove_organization_member(
            p_session_token text,
            p_tenant uuid,
            p_member uuid,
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
            v_status text;
            v_previous_scope text;
        BEGIN
            v_previous_scope := COALESCE(
                current_setting('noctyrax.tenant_id', true),
                ''
            );

            IF p_member IS NULL
                OR p_request_id IS NULL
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
                RAISE EXCEPTION 'Self removal denied'
                    USING ERRCODE = '42501';
            END IF;

            SELECT m.user_id, m.status
            INTO v_target_user, v_status
            FROM noctyrax.memberships AS m
            WHERE m.tenant_id = p_tenant
                AND m.id = p_member
            FOR UPDATE OF m;

            IF NOT FOUND THEN
                RAISE EXCEPTION 'Membership unavailable'
                    USING ERRCODE = '42501';
            END IF;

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
                RAISE EXCEPTION 'Administrator removal denied'
                    USING ERRCODE = '42501';
            END IF;

            IF v_status = 'removed' THEN
                PERFORM set_config(
                    'noctyrax.tenant_id',
                    v_previous_scope,
                    true
                );

                RETURN false;
            END IF;

            PERFORM 1
            FROM noctyrax.users
            WHERE id = v_target_user
            FOR UPDATE NOWAIT;

            IF NOT FOUND THEN
                RAISE EXCEPTION 'Account unavailable'
                    USING ERRCODE = '42501';
            END IF;

            DELETE FROM noctyrax.team_memberships
            WHERE tenant_id = p_tenant
                AND membership_id = p_member;

            DELETE FROM noctyrax.member_roles
            WHERE tenant_id = p_tenant
                AND membership_id = p_member;

            UPDATE noctyrax.memberships
            SET status = 'removed'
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
                'membership.removed',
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

        ALTER FUNCTION noctyrax.remove_organization_member(
            text, uuid, uuid, uuid
        ) OWNER TO noctyrax_owner;

        REVOKE ALL ON FUNCTION
            noctyrax.remove_organization_member(
                text, uuid, uuid, uuid
            )
        FROM PUBLIC;

        GRANT EXECUTE ON FUNCTION
            noctyrax.remove_organization_member(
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
        DROP FUNCTION noctyrax.remove_organization_member(
            text, uuid, uuid, uuid
        );

        DROP TRIGGER protect_membership_identity
        ON noctyrax.memberships;

        DROP FUNCTION noctyrax.protect_membership_identity();

        CREATE POLICY removal_downgrade
        ON noctyrax.memberships
        TO noctyrax_owner
        USING (true)
        WITH CHECK (true);

        UPDATE noctyrax.memberships
        SET status = 'suspended'
        WHERE status = 'removed';

        DROP POLICY removal_downgrade
        ON noctyrax.memberships;

        ALTER TABLE noctyrax.memberships
        DROP CONSTRAINT ck_membership_status;

        ALTER TABLE noctyrax.memberships
        ADD CONSTRAINT ck_membership_status
        CHECK (status IN ('active', 'suspended'));
    """)
