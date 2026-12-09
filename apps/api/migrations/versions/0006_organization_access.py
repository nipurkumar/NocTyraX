import os

from alembic import op
from sqlalchemy.engine import make_url

revision = "0006_organization_access"
down_revision = "0005_authorization"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        GRANT SELECT (slug, policy_version)
        ON noctyrax.organizations
        TO noctyrax_runtime
    """)


def downgrade():
    if (
        os.environ.get("NOCTYRAX_ALLOW_FOUNDATION_DOWNGRADE") != "disposable"
        or make_url(os.environ["NOCTYRAX_MIGRATION_URL"]).database != "noctyrax_test"
    ):
        raise RuntimeError("Rollback is restricted to the disposable database")

    op.execute("""
        REVOKE SELECT (slug, policy_version)
        ON noctyrax.organizations
        FROM noctyrax_runtime
    """)
