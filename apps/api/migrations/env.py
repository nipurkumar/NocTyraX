import os

from alembic import context
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.pool import NullPool

from noctyrax.models import Base


def run():
    url = make_url(os.environ["NOCTYRAX_MIGRATION_URL"])
    if (
        url.drivername != "postgresql+psycopg"
        or url.username != "noctyrax_owner"
        or not url.password
        or not url.host
        or not url.database
        or url.query
    ):
        raise RuntimeError("Expected a separate PostgreSQL migration role")
    if context.is_offline_mode():
        context.configure(
            url=url, target_metadata=Base.metadata, literal_binds=True, include_schemas=True
        )
        with context.begin_transaction():
            context.run_migrations()
        return

    engine = create_engine(
        url,
        poolclass=NullPool,
        hide_parameters=True,
        connect_args={"options": "-c timezone=UTC", "connect_timeout": 5},
    )
    try:
        with engine.begin() as connection:
            if connection.scalar(text("SELECT current_user")) != "noctyrax_owner":
                raise RuntimeError("Unexpected migration role")
            connection.execute(text("SET LOCAL lock_timeout = '5s'"))
            connection.execute(text("SELECT pg_advisory_xact_lock(388906301)"))
            context.configure(
                connection=connection,
                target_metadata=Base.metadata,
                include_schemas=True,
                transactional_ddl=True,
            )
            with context.begin_transaction():
                context.run_migrations()
    finally:
        engine.dispose()


run()
