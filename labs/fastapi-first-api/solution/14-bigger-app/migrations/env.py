"""Alembic runs this file for every command. It says where the database is, and which classes are ours."""
from logging.config import fileConfig

from alembic import context
from sqlalchemy import engine_from_config, pool
from sqlmodel import SQLModel

import app.models  # noqa: F401  (loads our classes: from here on, SQLModel.metadata knows their tables)

config = context.config
fileConfig(config.config_file_name, disable_existing_loggers=False)

engine = engine_from_config(config.get_section(config.config_ini_section), prefix="sqlalchemy.", poolclass=pool.NullPool)
with engine.connect() as connection:
    context.configure(connection=connection, target_metadata=SQLModel.metadata)
    with context.begin_transaction():
        context.run_migrations()
