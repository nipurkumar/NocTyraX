"""Tenant-scoped team management."""

import os

from alembic import op
from sqlalchemy.engine import make_url

revision = "0017_team_management"
down_revision = "0016_membership_removal"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        CREATE FUNCTION noctyrax.list_organization_teams(
            p_session_token text,
            p_tenant uuid,
            p_limit integer,
            p_offset integer
        )
        RETURNS TABLE (
            team_id uuid,
            name varchar,
            created_at timestamptz,
            member_count bigint,
            membership_ids uuid[]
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
                'teams.manage'
            );

            RETURN QUERY
            SELECT
                t.id,
                t.name,
                t.created_at,
                (
                    SELECT count(*)
                    FROM noctyrax.team_memberships AS tm
                    WHERE tm.tenant_id = p_tenant
                        AND tm.team_id = t.id
                ),
                ARRAY(
                    SELECT tm.membership_id
                    FROM noctyrax.team_memberships AS tm
                    WHERE tm.tenant_id = p_tenant
                        AND tm.team_id = t.id
                    ORDER BY tm.membership_id
                )
            FROM noctyrax.teams AS t
            WHERE t.tenant_id = p_tenant
            ORDER BY t.name, t.id
            LIMIT p_limit
            OFFSET p_offset;

            PERFORM set_config(
                'noctyrax.tenant_id',
                v_previous_scope,
                true
            );
        END;
        $function$;

        ALTER FUNCTION noctyrax.list_organization_teams(
            text, uuid, integer, integer
        ) OWNER TO noctyrax_owner;

        REVOKE ALL ON FUNCTION
            noctyrax.list_organization_teams(
                text, uuid, integer, integer
            )
        FROM PUBLIC;

        GRANT EXECUTE ON FUNCTION
            noctyrax.list_organization_teams(
                text, uuid, integer, integer
            )
        TO noctyrax_runtime;
    """)

    op.execute("""
        CREATE FUNCTION noctyrax.manage_organization_team(
            p_session_token text,
            p_tenant uuid,
            p_operation text,
            p_team uuid,
            p_name text,
            p_member uuid,
            p_request_id uuid
        )
        RETURNS TABLE (
            team_id uuid,
            changed boolean
        )
        LANGUAGE plpgsql
        SECURITY DEFINER
        SET search_path = pg_catalog, pg_temp
        AS $function$
        DECLARE
            v_actor uuid;
            v_team uuid;
            v_previous_scope text;
            v_changed integer := 0;
            v_action text;
            v_name text;
        BEGIN
            v_previous_scope := COALESCE(
                current_setting('noctyrax.tenant_id', true),
                ''
            );

            IF p_operation IS NULL
                OR p_request_id IS NULL
                OR p_operation NOT IN (
                    'create',
                    'rename',
                    'delete',
                    'add_member',
                    'remove_member'
                )
            THEN
                RAISE EXCEPTION 'Invalid team operation'
                    USING ERRCODE = '22023';
            END IF;

            IF p_operation IN ('create', 'rename') THEN
                v_name := btrim(p_name);

                IF v_name IS NULL
                    OR length(v_name) NOT BETWEEN 1 AND 80
                    OR v_name ~ '[[:cntrl:]]'
                THEN
                    RAISE EXCEPTION 'Invalid team name'
                        USING ERRCODE = '22023';
                END IF;
            END IF;

            v_actor := noctyrax.require_management_access(
                p_session_token,
                p_tenant,
                'teams.manage'
            );

            IF p_operation = 'create' THEN
                INSERT INTO noctyrax.teams (
                    tenant_id,
                    name
                )
                VALUES (
                    p_tenant,
                    v_name
                )
                RETURNING id INTO v_team;

                v_changed := 1;
                v_action := 'team.created';

            ELSE
                IF p_team IS NULL THEN
                    RAISE EXCEPTION 'Team required'
                        USING ERRCODE = '22023';
                END IF;

                SELECT t.id
                INTO v_team
                FROM noctyrax.teams AS t
                WHERE t.tenant_id = p_tenant
                    AND t.id = p_team
                FOR UPDATE;

                IF NOT FOUND THEN
                    RAISE EXCEPTION 'Team unavailable'
                        USING ERRCODE = '42501';
                END IF;

                CASE p_operation
                    WHEN 'rename' THEN
                        UPDATE noctyrax.teams
                        SET name = v_name
                        WHERE tenant_id = p_tenant
                            AND id = v_team
                            AND name IS DISTINCT FROM v_name;

                        GET DIAGNOSTICS
                            v_changed = ROW_COUNT;

                        v_action := 'team.renamed';

                    WHEN 'delete' THEN
                        DELETE FROM noctyrax.team_memberships AS tm
                        WHERE tm.tenant_id = p_tenant
                            AND tm.team_id = v_team;

                        DELETE FROM noctyrax.teams
                        WHERE tenant_id = p_tenant
                            AND id = v_team;

                        GET DIAGNOSTICS
                            v_changed = ROW_COUNT;

                        v_action := 'team.deleted';

                    WHEN 'add_member' THEN
                        IF p_member IS NULL THEN
                            RAISE EXCEPTION 'Member required'
                                USING ERRCODE = '22023';
                        END IF;

                        PERFORM 1
                        FROM noctyrax.memberships AS m
                        JOIN noctyrax.users AS u
                            ON u.id = m.user_id
                        WHERE m.tenant_id = p_tenant
                            AND m.id = p_member
                            AND m.status = 'active'
                            AND u.status = 'active'
                        FOR UPDATE OF u NOWAIT;

                        IF NOT FOUND THEN
                            RAISE EXCEPTION 'Member unavailable'
                                USING ERRCODE = '42501';
                        END IF;

                        INSERT INTO noctyrax.team_memberships (
                            tenant_id,
                            team_id,
                            membership_id
                        )
                        VALUES (
                            p_tenant,
                            v_team,
                            p_member
                        )
                        ON CONFLICT ON CONSTRAINT
                            team_memberships_tenant_id_team_id_membership_id_key
                        DO NOTHING;

                        GET DIAGNOSTICS
                            v_changed = ROW_COUNT;

                        v_action := 'team.member_added';

                    WHEN 'remove_member' THEN
                        IF p_member IS NULL THEN
                            RAISE EXCEPTION 'Member required'
                                USING ERRCODE = '22023';
                        END IF;

                        PERFORM 1
                        FROM noctyrax.memberships AS m
                        WHERE m.tenant_id = p_tenant
                            AND m.id = p_member;

                        IF NOT FOUND THEN
                            RAISE EXCEPTION 'Member unavailable'
                                USING ERRCODE = '42501';
                        END IF;

                        DELETE FROM noctyrax.team_memberships AS tm
                        WHERE tm.tenant_id = p_tenant
                            AND tm.team_id = v_team
                            AND tm.membership_id = p_member;

                        GET DIAGNOSTICS
                            v_changed = ROW_COUNT;

                        v_action := 'team.member_removed';
                END CASE;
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

            RETURN QUERY
            SELECT v_team, v_changed > 0;
        END;
        $function$;

        ALTER FUNCTION noctyrax.manage_organization_team(
            text, uuid, text, uuid, text, uuid, uuid
        ) OWNER TO noctyrax_owner;

        REVOKE ALL ON FUNCTION
            noctyrax.manage_organization_team(
                text, uuid, text, uuid, text, uuid, uuid
            )
        FROM PUBLIC;

        GRANT EXECUTE ON FUNCTION
            noctyrax.manage_organization_team(
                text, uuid, text, uuid, text, uuid, uuid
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
        DROP FUNCTION noctyrax.manage_organization_team(
            text, uuid, text, uuid, text, uuid, uuid
        );

        DROP FUNCTION noctyrax.list_organization_teams(
            text, uuid, integer, integer
        );
    """)
