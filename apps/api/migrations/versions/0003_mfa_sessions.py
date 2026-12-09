"""Add encrypted TOTP enrollment, recovery codes and public session identifiers."""

import os

from alembic import op
from sqlalchemy.engine import make_url

revision = "0003_mfa_sessions"
down_revision = "0002_accounts"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
    CREATE TABLE noctyrax.mfa_totp (
        user_id uuid PRIMARY KEY REFERENCES noctyrax.users(id),
        seed_ciphertext bytea NOT NULL,
        enabled boolean NOT NULL DEFAULT false,
        pending_until timestamptz,
        last_counter bigint NOT NULL DEFAULT -1,
        CHECK (last_counter >= -1),
        CHECK (enabled = (pending_until IS NULL))
    );
    CREATE TABLE noctyrax.mfa_recovery (
        digest char(64) PRIMARY KEY,
        user_id uuid NOT NULL REFERENCES noctyrax.users(id),
        consumed_at timestamptz
    );
    CREATE INDEX mfa_recovery_user ON noctyrax.mfa_recovery(user_id);
    ALTER TABLE noctyrax.sessions ADD COLUMN public_id uuid NOT NULL DEFAULT gen_random_uuid();
    ALTER TABLE noctyrax.sessions ADD CONSTRAINT sessions_public_id_key UNIQUE(public_id);
    ALTER TABLE noctyrax.sessions ADD COLUMN factor_level text NOT NULL DEFAULT 'password'
        CHECK (factor_level IN ('password','mfa'));
    GRANT SELECT, INSERT, DELETE ON noctyrax.mfa_totp, noctyrax.mfa_recovery TO noctyrax_runtime;
    GRANT UPDATE (seed_ciphertext, enabled, pending_until, last_counter)
        ON noctyrax.mfa_totp TO noctyrax_runtime;
    GRANT UPDATE (consumed_at) ON noctyrax.mfa_recovery TO noctyrax_runtime;
    GRANT SELECT (user_id, kind, created_at) ON noctyrax.auth_events TO noctyrax_runtime;
    """)


def downgrade():
    if (
        os.environ.get("NOCTYRAX_ALLOW_FOUNDATION_DOWNGRADE") != "disposable"
        or make_url(os.environ["NOCTYRAX_MIGRATION_URL"]).database != "noctyrax_test"
    ):
        raise RuntimeError("MFA rollback is restricted to the disposable database")
    op.execute("""
    REVOKE SELECT (user_id, kind, created_at) ON noctyrax.auth_events FROM noctyrax_runtime;
    ALTER TABLE noctyrax.sessions DROP COLUMN factor_level, DROP COLUMN public_id;
    DROP TABLE noctyrax.mfa_recovery;
    DROP TABLE noctyrax.mfa_totp;
    """)
