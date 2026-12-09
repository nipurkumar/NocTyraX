"""Owner-side lifecycle commands. These operations are deliberately not HTTP routes."""

import argparse
from uuid import UUID, uuid4

from sqlalchemy.orm import Session

from noctyrax.auth import issue_link, locked_user, query, revoke
from noctyrax.config import Settings
from noctyrax.db import assert_runtime, runtime_engine


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["deactivate", "reactivate", "invite"])
    parser.add_argument("email")
    parser.add_argument("--organization", type=UUID)
    args = parser.parse_args()
    if (args.action == "invite") != (args.organization is not None):
        parser.error("Only invite requires --organization")
    settings = Settings()
    engine = runtime_engine(settings.database_url.get_secret_value())
    try:
        with Session(engine) as db, db.begin():
            assert_runtime(db)
            row = locked_user(db, args.email.strip().lower())
            if not row:
                raise SystemExit("Account unavailable")
            if args.action == "invite":
                if row.status != "active":
                    raise SystemExit("Invitation requires a verified active account")
                query(
                    db,
                    "SELECT set_config('noctyrax.tenant_id', :id, true)",
                    id=str(args.organization),
                )
                active = query(
                    db,
                    """
                    SELECT id FROM noctyrax.organizations WHERE id=:id AND status='active'
                """,
                    id=args.organization,
                ).scalar_one_or_none()
                if not active:
                    raise SystemExit("Organization unavailable")
                issue_link(
                    db, settings, row.id, args.email.strip().lower(), "invite", args.organization
                )
            else:
                if args.action == "deactivate" and row.status != "active":
                    raise SystemExit("Only verified active accounts can be deactivated")
                if args.action == "reactivate" and row.status != "disabled":
                    raise SystemExit("Only disabled accounts can be reactivated")
                query(
                    db,
                    "UPDATE noctyrax.users SET status=:status WHERE id=:id",
                    id=row.id,
                    status="disabled" if args.action == "deactivate" else "active",
                )
                query(
                    db,
                    """
                    UPDATE noctyrax.account_tokens SET consumed_at=now()
                    WHERE user_id=:id AND consumed_at IS NULL
                """,
                    id=row.id,
                )
                revoke(db, row.id)
            query(
                db,
                """
                INSERT INTO noctyrax.auth_events(user_id,kind,request_id)
                VALUES (:user,:kind,:id)
            """,
                user=row.id,
                kind=f"operator_{args.action}",
                id=uuid4(),
            )
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
