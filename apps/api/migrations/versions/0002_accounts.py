"""Account credentials, one-time grants, sessions and authentication delivery."""

import os

from alembic import op
from sqlalchemy.engine import make_url

revision = "0002_accounts"
down_revision = "0001_foundation"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
    CREATE TABLE noctyrax.credentials (
        user_id uuid PRIMARY KEY REFERENCES noctyrax.users(id),
        password_hash text NOT NULL
    );
    CREATE TABLE noctyrax.account_tokens (
        digest char(64) PRIMARY KEY,
        user_id uuid NOT NULL REFERENCES noctyrax.users(id),
        purpose text NOT NULL CHECK (purpose IN ('verify','reset','invite')),
        organization_id uuid REFERENCES noctyrax.organizations(id),
        expires_at timestamptz NOT NULL,
        consumed_at timestamptz,
        CHECK ((purpose = 'invite') = (organization_id IS NOT NULL))
    );
    CREATE INDEX account_tokens_user ON noctyrax.account_tokens(user_id, purpose);
    CREATE TABLE noctyrax.sessions (
        digest char(64) PRIMARY KEY,
        user_id uuid NOT NULL REFERENCES noctyrax.users(id),
        csrf_digest char(64) NOT NULL,
        created_at timestamptz NOT NULL DEFAULT now(),
        idle_until timestamptz NOT NULL,
        expires_at timestamptz NOT NULL,
        revoked_at timestamptz
    );
    CREATE INDEX sessions_user ON noctyrax.sessions(user_id) WHERE revoked_at IS NULL;
    CREATE TABLE noctyrax.auth_events (
        id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
        user_id uuid REFERENCES noctyrax.users(id),
        kind varchar(64) NOT NULL,
        request_id uuid NOT NULL,
        created_at timestamptz NOT NULL DEFAULT now()
    );
    CREATE TABLE noctyrax.auth_mail (
        id uuid PRIMARY KEY,
        ciphertext bytea,
        state text NOT NULL DEFAULT 'queued' CHECK (state IN ('queued','sent','failed')),
        attempts integer NOT NULL DEFAULT 0,
        next_at timestamptz NOT NULL DEFAULT now(),
        CHECK ((state = 'queued') = (ciphertext IS NOT NULL))
    );
    CREATE INDEX auth_mail_due ON noctyrax.auth_mail(next_at) WHERE state = 'queued';
    GRANT SELECT, INSERT ON noctyrax.users TO noctyrax_runtime;
    GRANT UPDATE (status) ON noctyrax.users TO noctyrax_runtime;
    GRANT SELECT, INSERT ON noctyrax.credentials, noctyrax.account_tokens,
        noctyrax.sessions TO noctyrax_runtime;
    GRANT UPDATE (password_hash) ON noctyrax.credentials TO noctyrax_runtime;
    GRANT UPDATE (consumed_at) ON noctyrax.account_tokens TO noctyrax_runtime;
    GRANT UPDATE (idle_until, revoked_at, csrf_digest) ON noctyrax.sessions TO noctyrax_runtime;
    GRANT INSERT ON noctyrax.auth_events TO noctyrax_runtime;
    GRANT SELECT, INSERT ON noctyrax.auth_mail TO noctyrax_runtime;
    GRANT UPDATE (state, ciphertext, attempts, next_at) ON noctyrax.auth_mail TO noctyrax_runtime;
    """)


def downgrade():
    if (
        os.environ.get("NOCTYRAX_ALLOW_FOUNDATION_DOWNGRADE") != "disposable"
        or make_url(os.environ["NOCTYRAX_MIGRATION_URL"]).database != "noctyrax_test"
    ):
        raise RuntimeError("Account rollback is restricted to the disposable database")
    op.execute("REVOKE SELECT, INSERT, UPDATE (status) ON noctyrax.users FROM noctyrax_runtime")
    for table in ("auth_mail", "auth_events", "sessions", "account_tokens", "credentials"):
        op.drop_table(table, schema="noctyrax")
