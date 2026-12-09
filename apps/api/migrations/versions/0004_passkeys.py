"""Store WebAuthn public credentials."""

import os

from alembic import op
from sqlalchemy.engine import make_url

revision = "0004_passkeys"
down_revision = "0003_mfa_sessions"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
    CREATE TABLE noctyrax.passkeys (
        id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
        user_id uuid NOT NULL REFERENCES noctyrax.users(id),
        credential_id bytea NOT NULL UNIQUE,
        public_key bytea NOT NULL,
        rp_id varchar(253) NOT NULL,
        name varchar(80) NOT NULL,
        sign_count bigint NOT NULL DEFAULT 0,
        created_at timestamptz NOT NULL DEFAULT now(),
        last_used_at timestamptz,
        CHECK (octet_length(credential_id) BETWEEN 1 AND 1023),
        CHECK (octet_length(public_key) BETWEEN 1 AND 8192),
        CHECK (sign_count BETWEEN 0 AND 4294967295)
    );

    CREATE INDEX passkeys_user
        ON noctyrax.passkeys(user_id);

    GRANT SELECT, INSERT, DELETE
        ON noctyrax.passkeys TO noctyrax_runtime;

    GRANT UPDATE (sign_count, last_used_at, name)
        ON noctyrax.passkeys TO noctyrax_runtime;
    """)


def downgrade():
    if (
        os.environ.get("NOCTYRAX_ALLOW_FOUNDATION_DOWNGRADE") != "disposable"
        or make_url(os.environ["NOCTYRAX_MIGRATION_URL"]).database != "noctyrax_test"
    ):
        raise RuntimeError("Passkey rollback is restricted to the disposable database")

    op.drop_table("passkeys", schema="noctyrax")
