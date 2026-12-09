"""Restrict administrative activity to organization management events."""

import os

from alembic import op
from sqlalchemy.engine import make_url

revision = "0020_summary_scope"
down_revision = "0019_organization_profiles"
branch_labels = None
depends_on = None


def upgrade():
    op.execute(
        "CREATE OR REPLACE FUNCTION noctyrax.organization_summary(p_token text,p_tenant uuid) RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$\nDECLARE v_scope text := coalesce(current_setting('noctyrax.tenant_id',true),''); v_result jsonb;\nBEGIN\nPERFORM noctyrax.require_management_access(p_token,p_tenant,'organization.manage');\nSELECT jsonb_build_object('members',(SELECT count(*) FROM noctyrax.memberships WHERE tenant_id=p_tenant AND status='active'),'teams',(SELECT count(*) FROM noctyrax.teams WHERE tenant_id=p_tenant),'invitations',(SELECT count(*) FROM noctyrax.organization_invitations WHERE tenant_id=p_tenant AND accepted_at IS NULL AND revoked_at IS NULL AND expires_at>now()),'activity',(SELECT coalesce(jsonb_agg(to_jsonb(a) ORDER BY a.created_at DESC),'[]'::jsonb) FROM (SELECT action,created_at,outcome FROM noctyrax.audit_events WHERE tenant_id=p_tenant AND action IN ('organization.created','organization.profile_updated','invitation.created','invitation.revoked','invitation.accepted','membership.reactivated','membership.suspended','membership.role_assigned','membership.role_removed','membership.removed','team.created','team.renamed','team.deleted','team.member_added','team.member_removed') ORDER BY created_at DESC,id DESC LIMIT 10) a)) INTO v_result;\nPERFORM set_config('noctyrax.tenant_id',v_scope,true); RETURN v_result;\nEND; $$;\n"
    )


def downgrade():
    if (
        os.environ.get("NOCTYRAX_ALLOW_FOUNDATION_DOWNGRADE") != "disposable"
        or make_url(os.environ["NOCTYRAX_MIGRATION_URL"]).database != "noctyrax_test"
    ):
        raise RuntimeError("Rollback is restricted to the disposable database")
    op.execute(
        "CREATE OR REPLACE FUNCTION noctyrax.organization_summary(p_token text,p_tenant uuid) RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$\nDECLARE v_scope text := coalesce(current_setting('noctyrax.tenant_id',true),''); v_result jsonb;\nBEGIN\nPERFORM noctyrax.require_management_access(p_token,p_tenant,'organization.manage');\nSELECT jsonb_build_object('members',(SELECT count(*) FROM noctyrax.memberships WHERE tenant_id=p_tenant AND status='active'),'teams',(SELECT count(*) FROM noctyrax.teams WHERE tenant_id=p_tenant),'invitations',(SELECT count(*) FROM noctyrax.organization_invitations WHERE tenant_id=p_tenant AND accepted_at IS NULL AND revoked_at IS NULL AND expires_at>now()),'activity',(SELECT coalesce(jsonb_agg(to_jsonb(a) ORDER BY a.created_at DESC),'[]'::jsonb) FROM (SELECT action,created_at,outcome FROM noctyrax.audit_events WHERE tenant_id=p_tenant ORDER BY created_at DESC,id DESC LIMIT 10) a)) INTO v_result;\nPERFORM set_config('noctyrax.tenant_id',v_scope,true); RETURN v_result;\nEND; $$;\n"
    )
