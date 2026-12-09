"""Self-managed account display names and scoped member directory."""

import os

from alembic import op
from sqlalchemy.engine import make_url

revision = "0021_member_profiles"
down_revision = "0020_summary_scope"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        ALTER TABLE noctyrax.users ADD COLUMN display_name varchar(100) NOT NULL DEFAULT '';
        ALTER TABLE noctyrax.users ADD CONSTRAINT ck_user_display_name CHECK (
            display_name = btrim(display_name) AND display_name !~ '[[:cntrl:]]'
        );
        CREATE FUNCTION noctyrax.update_my_display_name(p_token text, p_name text)
        RETURNS text LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
        DECLARE v_user uuid;
        BEGIN
            v_user := noctyrax.verified_session_user(p_token,false);
            IF p_name IS NULL OR length(p_name)>100 OR p_name<>btrim(p_name) OR p_name ~ '[[:cntrl:]]' THEN
                RAISE EXCEPTION 'Invalid display name' USING ERRCODE='22023';
            END IF;
            UPDATE noctyrax.users SET display_name=p_name WHERE id=v_user;
            RETURN p_name;
        END; $$;
        ALTER FUNCTION noctyrax.update_my_display_name(text,text) OWNER TO noctyrax_owner;
        REVOKE ALL ON FUNCTION noctyrax.update_my_display_name(text,text) FROM PUBLIC;
        GRANT EXECUTE ON FUNCTION noctyrax.update_my_display_name(text,text) TO noctyrax_runtime;
        CREATE FUNCTION noctyrax.list_member_profiles(p_token text,p_tenant uuid,p_limit integer,p_offset integer)
        RETURNS TABLE(membership_id uuid,user_id uuid,email varchar,membership_status varchar,account_status varchar,joined_at timestamptz,roles text[],mfa_enrolled boolean,display_name varchar)
        LANGUAGE sql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
            SELECT m.*,u.display_name FROM noctyrax.list_organization_members(p_token,p_tenant,p_limit,p_offset) m
            JOIN noctyrax.users u ON u.id=m.user_id;
        $$;
        ALTER FUNCTION noctyrax.list_member_profiles(text,uuid,integer,integer) OWNER TO noctyrax_owner;
        REVOKE ALL ON FUNCTION noctyrax.list_member_profiles(text,uuid,integer,integer) FROM PUBLIC;
        GRANT EXECUTE ON FUNCTION noctyrax.list_member_profiles(text,uuid,integer,integer) TO noctyrax_runtime;
        GRANT SELECT(display_name) ON noctyrax.users TO noctyrax_runtime;
    """)


def downgrade():
    if (
        os.environ.get("NOCTYRAX_ALLOW_FOUNDATION_DOWNGRADE") != "disposable"
        or make_url(os.environ["NOCTYRAX_MIGRATION_URL"]).database != "noctyrax_test"
    ):
        raise RuntimeError("Rollback is restricted to the disposable database")
    op.execute("""
        DROP FUNCTION noctyrax.list_member_profiles(text,uuid,integer,integer);
        DROP FUNCTION noctyrax.update_my_display_name(text,text);
        ALTER TABLE noctyrax.users DROP COLUMN display_name;
    """)
