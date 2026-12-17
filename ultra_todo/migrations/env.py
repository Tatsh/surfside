"""Alembic environment."""
from __future__ import annotations

from typing import TYPE_CHECKING
import asyncio

from alembic import context
from sqlalchemy.ext.asyncio import create_async_engine
from sqlmodel import SQLModel

# Importing the models registers their tables on the metadata.
import ultra_todo.web.models  # ruff: ignore[unused-import]

if TYPE_CHECKING:
    from sqlalchemy.engine import Connection

config = context.config
target_metadata = SQLModel.metadata


def _url() -> str:
    return (config.get_main_option('sqlalchemy.url')
            or context.get_x_argument(as_dictionary=True).get('database_url')
            or 'sqlite+aiosqlite:///web.sqlite')


def _run(connection: Connection) -> None:
    context.configure(connection=connection, render_as_batch=True, target_metadata=target_metadata)
    with context.begin_transaction():
        context.run_migrations()


async def _run_async() -> None:
    engine = create_async_engine(_url())
    async with engine.connect() as connection:
        await connection.run_sync(_run)
    await engine.dispose()


if context.is_offline_mode():
    context.configure(literal_binds=True,
                      render_as_batch=True,
                      target_metadata=target_metadata,
                      url=_url())
    with context.begin_transaction():
        context.run_migrations()
elif (shared := config.attributes.get('connection')) is not None:
    _run(shared)
else:
    asyncio.run(_run_async())
