"""Organization profile and administrative summary."""

import os

from alembic import op
from sqlalchemy.engine import make_url

revision = "0019_organization_profiles"
down_revision = "0018_management_hardening"
branch_labels = None
depends_on = None


def upgrade():
    op.execute(
        "ALTER TABLE noctyrax.organizations ADD COLUMN display_name varchar(120) NOT NULL DEFAULT '';\nALTER TABLE noctyrax.organizations ADD COLUMN industry varchar(100) NOT NULL DEFAULT '';\nALTER TABLE noctyrax.organizations ADD COLUMN country varchar(100) NOT NULL DEFAULT '';\nALTER TABLE noctyrax.organizations ADD COLUMN timezone varchar(80) NOT NULL DEFAULT '';\nALTER TABLE noctyrax.organizations ADD COLUMN website varchar(300) NOT NULL DEFAULT '';\nALTER TABLE noctyrax.organizations ADD COLUMN description varchar(2000) NOT NULL DEFAULT '';\nALTER TABLE noctyrax.organizations ADD COLUMN size varchar(80) NOT NULL DEFAULT '';\nGRANT SELECT (display_name, industry, country, timezone, website, description, size) ON noctyrax.organizations TO noctyrax_runtime;\nCREATE FUNCTION noctyrax.update_org_profile(p_token text,p_tenant uuid,p_profile jsonb,p_request uuid) RETURNS void LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$\nDECLARE v_actor uuid; v_scope text := coalesce(current_setting('noctyrax.tenant_id',true),'');\nBEGIN\nv_actor := noctyrax.require_management_access(p_token,p_tenant,'organization.manage');\nIF p_request IS NULL OR length(btrim(p_profile->>'display_name')) NOT BETWEEN 1 AND 120 THEN RAISE EXCEPTION 'Invalid profile' USING ERRCODE='22023'; END IF;\nUPDATE noctyrax.organizations SET display_name=p_profile->>'display_name', industry=p_profile->>'industry', country=p_profile->>'country', timezone=p_profile->>'timezone', website=p_profile->>'website', description=p_profile->>'description', size=p_profile->>'size', policy_version=policy_version+1 WHERE id=p_tenant;\nINSERT INTO noctyrax.audit_events(id,tenant_id,actor_id,action,outcome,request_id) VALUES(gen_random_uuid(),p_tenant,v_actor,'organization.profile_updated','allowed',p_request);\nPERFORM set_config('noctyrax.tenant_id',v_scope,true);\nEND; $$;\nALTER FUNCTION noctyrax.update_org_profile(text,uuid,jsonb,uuid) OWNER TO noctyrax_owner;\nREVOKE ALL ON FUNCTION noctyrax.update_org_profile(text,uuid,jsonb,uuid) FROM PUBLIC;\nGRANT EXECUTE ON FUNCTION noctyrax.update_org_profile(text,uuid,jsonb,uuid) TO noctyrax_runtime;\nCREATE FUNCTION noctyrax.organization_summary(p_token text,p_tenant uuid) RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$\nDECLARE v_scope text := coalesce(current_setting('noctyrax.tenant_id',true),''); v_result jsonb;\nBEGIN\nPERFORM noctyrax.require_management_access(p_token,p_tenant,'organization.manage');\nSELECT jsonb_build_object('members',(SELECT count(*) FROM noctyrax.memberships WHERE tenant_id=p_tenant AND status='active'),'teams',(SELECT count(*) FROM noctyrax.teams WHERE tenant_id=p_tenant),'invitations',(SELECT count(*) FROM noctyrax.organization_invitations WHERE tenant_id=p_tenant AND accepted_at IS NULL AND revoked_at IS NULL AND expires_at>now()),'activity',(SELECT coalesce(jsonb_agg(to_jsonb(a) ORDER BY a.created_at DESC),'[]'::jsonb) FROM (SELECT action,created_at,outcome FROM noctyrax.audit_events WHERE tenant_id=p_tenant ORDER BY created_at DESC,id DESC LIMIT 10) a)) INTO v_result;\nPERFORM set_config('noctyrax.tenant_id',v_scope,true); RETURN v_result;\nEND; $$;\nALTER FUNCTION noctyrax.organization_summary(text,uuid) OWNER TO noctyrax_owner;\nREVOKE ALL ON FUNCTION noctyrax.organization_summary(text,uuid) FROM PUBLIC;\nGRANT EXECUTE ON FUNCTION noctyrax.organization_summary(text,uuid) TO noctyrax_runtime;\n"
    )


def downgrade():
    if (
        os.environ.get("NOCTYRAX_ALLOW_FOUNDATION_DOWNGRADE") != "disposable"
        or make_url(os.environ["NOCTYRAX_MIGRATION_URL"]).database != "noctyrax_test"
    ):
        raise RuntimeError("Rollback is restricted to the disposable database")
    op.execute(
        "DROP FUNCTION noctyrax.organization_summary(text,uuid); DROP FUNCTION noctyrax.update_org_profile(text,uuid,jsonb,uuid); ALTER TABLE noctyrax.organizations DROP COLUMN display_name; ALTER TABLE noctyrax.organizations DROP COLUMN industry; ALTER TABLE noctyrax.organizations DROP COLUMN country; ALTER TABLE noctyrax.organizations DROP COLUMN timezone; ALTER TABLE noctyrax.organizations DROP COLUMN website; ALTER TABLE noctyrax.organizations DROP COLUMN description; ALTER TABLE noctyrax.organizations DROP COLUMN size;"
    )
