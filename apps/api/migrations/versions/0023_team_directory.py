"""Bounded, minimal team assignment directory."""

import os

from alembic import op
from sqlalchemy.engine import make_url

revision = "0023_team_directory"
down_revision = "0022_team_details"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        CREATE FUNCTION noctyrax.team_assignment_candidates(
            p_token text, p_tenant uuid, p_search text, p_limit integer, p_offset integer
        ) RETURNS TABLE (membership_id uuid, display_name varchar, email text)
        LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
        DECLARE v_scope text := coalesce(current_setting('noctyrax.tenant_id',true),'');
        BEGIN
            IF p_search IS NULL OR length(p_search)>100 OR p_limit IS NULL
                OR p_limit NOT BETWEEN 1 AND 100 OR p_offset IS NULL
                OR p_offset NOT BETWEEN 0 AND 100000 THEN
                RAISE EXCEPTION 'Invalid pagination or search' USING ERRCODE='22023';
            END IF;
            PERFORM noctyrax.require_management_access(p_token,p_tenant,'teams.manage');
            RETURN QUERY
                SELECT m.id,u.display_name,u.email::text
                FROM noctyrax.memberships m JOIN noctyrax.users u ON u.id=m.user_id
                WHERE m.tenant_id=p_tenant AND m.status='active' AND u.status='active'
                    AND (strpos(lower(u.display_name),lower(p_search))>0
                         OR strpos(lower(u.email::text),lower(p_search))>0
                         OR p_search='')
                ORDER BY lower(u.display_name),lower(u.email::text),m.id
                LIMIT p_limit OFFSET p_offset;
            PERFORM set_config('noctyrax.tenant_id',v_scope,true);
        END; $$;
        ALTER FUNCTION noctyrax.team_assignment_candidates(text,uuid,text,integer,integer)
            OWNER TO noctyrax_owner;
        REVOKE ALL ON FUNCTION noctyrax.team_assignment_candidates(text,uuid,text,integer,integer)
            FROM PUBLIC;
        GRANT EXECUTE ON FUNCTION noctyrax.team_assignment_candidates(text,uuid,text,integer,integer)
            TO noctyrax_runtime;
    """)


def downgrade():
    if (
        os.environ.get("NOCTYRAX_ALLOW_FOUNDATION_DOWNGRADE") != "disposable"
        or make_url(os.environ["NOCTYRAX_MIGRATION_URL"]).database != "noctyrax_test"
    ):
        raise RuntimeError("Rollback is restricted to the disposable database")
    op.execute("DROP FUNCTION noctyrax.team_assignment_candidates(text,uuid,text,integer,integer)")
