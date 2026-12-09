"""Tenant-scoped team descriptions and lead assignments."""
import os

from alembic import op
from sqlalchemy.engine import make_url

revision = "0022_team_details"
down_revision = "0021_member_profiles"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        ALTER TABLE noctyrax.teams ADD COLUMN description varchar(1000) NOT NULL DEFAULT '';
        ALTER TABLE noctyrax.teams ADD COLUMN lead_id uuid;
        ALTER TABLE noctyrax.teams ADD CONSTRAINT ck_team_description CHECK (description !~ '[[:cntrl:]]');
        ALTER TABLE noctyrax.teams ADD CONSTRAINT fk_team_lead_assignment
          FOREIGN KEY (tenant_id,id,lead_id)
          REFERENCES noctyrax.team_memberships(tenant_id,team_id,membership_id)
          ON DELETE SET NULL (lead_id);
        CREATE FUNCTION noctyrax.update_team_details(p_token text,p_tenant uuid,p_team uuid,p_description text,p_lead uuid,p_request uuid)
        RETURNS boolean LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
        DECLARE v_scope text := current_setting('noctyrax.tenant_id',true); v_actor uuid; v_changed boolean;
        BEGIN
          v_actor := noctyrax.require_management_access(p_token,p_tenant,'teams.manage');
          IF p_description IS NULL OR length(p_description)>1000 OR p_description ~ '[[:cntrl:]]' THEN
            RAISE EXCEPTION 'Invalid description' USING ERRCODE='22023';
          END IF;
          PERFORM 1 FROM noctyrax.teams WHERE tenant_id=p_tenant AND id=p_team FOR UPDATE;
          IF NOT FOUND THEN RAISE EXCEPTION 'Team unavailable' USING ERRCODE='42501'; END IF;
          IF p_lead IS NOT NULL AND NOT EXISTS (
            SELECT 1 FROM noctyrax.team_memberships tm JOIN noctyrax.memberships m ON m.tenant_id=tm.tenant_id AND m.id=tm.membership_id
            JOIN noctyrax.users u ON u.id=m.user_id WHERE tm.tenant_id=p_tenant AND tm.team_id=p_team AND tm.membership_id=p_lead AND m.status='active' AND u.status='active'
          ) THEN RAISE EXCEPTION 'Lead unavailable' USING ERRCODE='42501'; END IF;
          UPDATE noctyrax.teams SET description=p_description,lead_id=p_lead WHERE tenant_id=p_tenant AND id=p_team AND (description,lead_id) IS DISTINCT FROM (p_description,p_lead);
          v_changed := FOUND;
          IF v_changed THEN
            UPDATE noctyrax.organizations SET policy_version=policy_version+1 WHERE id=p_tenant;
            INSERT INTO noctyrax.audit_events(id,tenant_id,actor_id,action,outcome,request_id) VALUES(gen_random_uuid(),p_tenant,v_actor,'team.details_updated','allowed',p_request);
          END IF;
          PERFORM set_config('noctyrax.tenant_id',coalesce(v_scope,''),true);
          RETURN v_changed;
        END; $$;
        CREATE FUNCTION noctyrax.list_team_details(p_token text,p_tenant uuid,p_limit integer,p_offset integer)
        RETURNS TABLE(team_id uuid,name varchar,created_at timestamptz,member_count bigint,membership_ids uuid[],description varchar,lead_id uuid)
        LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
        DECLARE v_scope text := current_setting('noctyrax.tenant_id',true);
        BEGIN
          PERFORM noctyrax.require_management_access(p_token,p_tenant,'teams.manage');
          RETURN QUERY SELECT l.*,t.description,CASE WHEN EXISTS (SELECT 1 FROM noctyrax.memberships m JOIN noctyrax.users u ON u.id=m.user_id WHERE m.tenant_id=p_tenant AND m.id=t.lead_id AND m.status='active' AND u.status='active') THEN t.lead_id ELSE NULL END
          FROM noctyrax.list_organization_teams(p_token,p_tenant,p_limit,p_offset) l JOIN noctyrax.teams t ON t.tenant_id=p_tenant AND t.id=l.team_id ORDER BY l.name,l.team_id;
          PERFORM set_config('noctyrax.tenant_id',coalesce(v_scope,''),true);
        END; $$;
        ALTER FUNCTION noctyrax.update_team_details(text,uuid,uuid,text,uuid,uuid) OWNER TO noctyrax_owner;
        ALTER FUNCTION noctyrax.list_team_details(text,uuid,integer,integer) OWNER TO noctyrax_owner;
        REVOKE ALL ON FUNCTION noctyrax.update_team_details(text,uuid,uuid,text,uuid,uuid) FROM PUBLIC;
        REVOKE ALL ON FUNCTION noctyrax.list_team_details(text,uuid,integer,integer) FROM PUBLIC;
        GRANT EXECUTE ON FUNCTION noctyrax.update_team_details(text,uuid,uuid,text,uuid,uuid) TO noctyrax_runtime;
        GRANT EXECUTE ON FUNCTION noctyrax.list_team_details(text,uuid,integer,integer) TO noctyrax_runtime;
    """)


def downgrade():
    if os.environ.get("NOCTYRAX_ALLOW_FOUNDATION_DOWNGRADE") != "disposable" or make_url(os.environ["NOCTYRAX_MIGRATION_URL"]).database != "noctyrax_test":
        raise RuntimeError("Rollback is restricted to the disposable database")
    op.execute("""
        DROP FUNCTION noctyrax.list_team_details(text,uuid,integer,integer);
        DROP FUNCTION noctyrax.update_team_details(text,uuid,uuid,text,uuid,uuid);
        ALTER TABLE noctyrax.teams DROP CONSTRAINT fk_team_lead_assignment;
        ALTER TABLE noctyrax.teams DROP COLUMN lead_id, DROP COLUMN description;
    """)
