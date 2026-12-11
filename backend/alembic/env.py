import logging
from logging.config import fileConfig

from alembic import context
from sqlalchemy import text

from app.database import DATABASE_MODE, describe_url, engine

from app.db_base import Base

import app.models

# Alembic configuration
config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

logger = logging.getLogger("alembic.env")

# Sẽ sử dụng Base.metadata khi tạo SQLAlchemy Models
target_metadata = Base.metadata


def run_migrations_offline() -> None:
    """Chạy migration mà không kết nối trực tiếp DB."""
    context.configure(
        url=engine.url.render_as_string(
            hide_password=False
        ),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Chạy migration với PostgreSQL."""
    with engine.connect() as connection:
        # Confirm the server answered for the configured database before touching any schema.
        connected = connection.execute(text("SELECT current_database()")).scalar()
        # End the autobegun read transaction, so Alembic opens and commits its own migration transaction.
        connection.commit()
        if connected != engine.url.database:
            raise RuntimeError("Connected database does not match the configured target; no migration was run")
        logger.info("Target database: %s (%s mode)", describe_url(engine.url), DATABASE_MODE)
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True,
        )

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
