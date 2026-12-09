import os

from alembic import op
from sqlalchemy.engine import make_url

revision = "0008_privileged_mfa"
down_revision = "0007_organization_provisioning"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("""
        ALTER TABLE noctyrax.users
        ADD COLUMN mfa_required boolean
        NOT NULL DEFAULT false
    """)

    op.execute("""
        CREATE FUNCTION noctyrax.protect_required_mfa()
        RETURNS trigger
        LANGUAGE plpgsql
        SECURITY DEFINER
        SET search_path = pg_catalog, pg_temp
        AS $function$
        DECLARE
            v_required boolean;
        BEGIN
            SELECT mfa_required
            INTO v_required
            FROM noctyrax.users
            WHERE id = OLD.user_id
            FOR UPDATE;

            IF v_required THEN
                IF TG_OP = 'DELETE' THEN
                    RAISE EXCEPTION
                        'Required MFA cannot be removed'
                        USING ERRCODE = '42501';
                END IF;

                IF NOT NEW.enabled THEN
                    RAISE EXCEPTION
                        'Required MFA cannot be disabled'
                        USING ERRCODE = '42501';
                END IF;
            END IF;

            IF TG_OP = 'DELETE' THEN
                RETURN OLD;
            END IF;

            RETURN NEW;
        END;
        $function$;
    """)

    op.execute("""
        ALTER FUNCTION noctyrax.protect_required_mfa()
        OWNER TO noctyrax_owner
    """)

    op.execute("""
        REVOKE ALL
        ON FUNCTION noctyrax.protect_required_mfa()
        FROM PUBLIC
    """)

    op.execute("""
        CREATE TRIGGER protect_required_mfa
        BEFORE DELETE OR UPDATE OF enabled
        ON noctyrax.mfa_totp
        FOR EACH ROW
        EXECUTE FUNCTION noctyrax.protect_required_mfa()
    """)


def downgrade():
    if (
        os.environ.get("NOCTYRAX_ALLOW_FOUNDATION_DOWNGRADE") != "disposable"
        or make_url(os.environ["NOCTYRAX_MIGRATION_URL"]).database != "noctyrax_test"
    ):
        raise RuntimeError("Rollback is restricted to the disposable database")

    op.execute("""
        DROP TRIGGER protect_required_mfa
        ON noctyrax.mfa_totp
    """)

    op.execute("""
        DROP FUNCTION noctyrax.protect_required_mfa()
    """)

    op.execute("""
        ALTER TABLE noctyrax.users
        DROP COLUMN mfa_required
    """)
