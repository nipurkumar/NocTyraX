"""Database privilege regression checks for branding."""

import pytest
from sqlalchemy import text
from test_auth import auth_stack as auth_stack  # noqa: PLC0414


@pytest.mark.integration
def test_branding_database_privileges(auth_stack):
    _, owner, _ = auth_stack

    with owner.begin() as db:
        row = (
            db.execute(
                text("""
                SELECT
                    p.prosecdef AS security_definer,
                    pg_get_userbyid(p.proowner) AS owner,
                    p.proconfig AS configuration
                FROM pg_proc p
                JOIN pg_namespace n
                    ON n.oid = p.pronamespace
                WHERE n.nspname = 'noctyrax'
                AND p.proname = 'update_organization_logo'
            """)
            )
            .mappings()
            .one()
        )

        assert row["security_definer"] is True
        assert row["owner"] == "noctyrax_owner"

        assert any(
            item.startswith("search_path=") and "pg_catalog" in item and "pg_temp" in item
            for item in row["configuration"]
        )

        runtime_execute = db.scalar(
            text("""
                SELECT has_function_privilege(
                    'noctyrax_runtime',
                    'noctyrax.update_organization_logo(text,uuid,bytea,uuid)',
                    'EXECUTE'
                )
            """)
        )

        assert runtime_execute is True

        public_execute = db.scalar(
            text("""
                SELECT EXISTS (
                    SELECT 1
                    FROM pg_proc p
                    JOIN pg_namespace n
                        ON n.oid = p.pronamespace
                    CROSS JOIN LATERAL aclexplode(
                        coalesce(
                            p.proacl,
                            acldefault('f', p.proowner)
                        )
                    ) acl
                    WHERE n.nspname = 'noctyrax'
                    AND p.proname = 'update_organization_logo'
                    AND acl.grantee = 0
                    AND acl.privilege_type = 'EXECUTE'
                )
            """)
        )

        assert public_execute is False

        direct_logo_update = db.scalar(
            text("""
                SELECT has_column_privilege(
                    'noctyrax_runtime',
                    'noctyrax.organizations',
                    'logo_png',
                    'UPDATE'
                )
            """)
        )

        assert direct_logo_update is False

        rls = (
            db.execute(
                text("""
                SELECT
                    c.relrowsecurity,
                    c.relforcerowsecurity
                FROM pg_class c
                JOIN pg_namespace n
                    ON n.oid = c.relnamespace
                WHERE n.nspname = 'noctyrax'
                AND c.relname = 'organizations'
            """)
            )
            .mappings()
            .one()
        )

        assert rls["relrowsecurity"] is True
        assert rls["relforcerowsecurity"] is True
