"""Database engine, session helpers, and migrations."""
from __future__ import annotations

from typing import TYPE_CHECKING, Any

from alembic import command
from alembic.config import Config
from sqlalchemy import event, func, insert, select
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker, create_async_engine
from sqlmodel.ext.asyncio.session import AsyncSession

from .models import Project

if TYPE_CHECKING:
    from sqlalchemy.engine import Connection

__all__ = ('COPY_BATCH_SIZE', 'SQLITE_BUSY_TIMEOUT_MS', 'Database', 'alembic_config',
           'copy_database')

COPY_BATCH_SIZE = 500
"""Number of rows that :py:func:`copy_database` writes at a time.

:meta hide-value:
"""

SQLITE_BUSY_TIMEOUT_MS = 30_000
"""Milliseconds a SQLite connection waits for a writer before failing with ``database is locked``.

:meta hide-value:
"""


def _configure_sqlite(dbapi_connection: Any, _: Any) -> None:
    # WAL lets readers and the writer proceed at the same time.
    cursor = dbapi_connection.cursor()
    cursor.execute('PRAGMA journal_mode=WAL')
    cursor.execute(f'PRAGMA busy_timeout={SQLITE_BUSY_TIMEOUT_MS}')
    cursor.close()


def alembic_config(url: str) -> Config:
    """
    Build the Alembic configuration for the bundled migrations.

    Parameters
    ----------
    url : str
        SQLAlchemy database URL.

    Returns
    -------
    Config
        Alembic configuration.
    """
    config = Config()
    config.set_main_option('script_location', 'surfside:migrations')
    config.set_main_option('sqlalchemy.url', url.replace('%', '%%'))
    return config


class Database:
    """Owner of the async engine and session factory."""
    def __init__(self, url: str) -> None:
        """
        Create the engine and session factory.

        Parameters
        ----------
        url : str
            SQLAlchemy async database URL.
        """
        self.engine: AsyncEngine = create_async_engine(url, pool_pre_ping=True)
        """Async SQLAlchemy engine."""
        if self.engine.dialect.name == 'sqlite':
            event.listen(self.engine.sync_engine, 'connect', _configure_sqlite)
        self.sessionmaker = async_sessionmaker(self.engine,
                                               class_=AsyncSession,
                                               expire_on_commit=False)
        """Factory of async database sessions."""
        self.url = url
        """SQLAlchemy async database URL."""

    async def upgrade(self, revision: str = 'head') -> None:
        """
        Apply migrations up to *revision*.

        Parameters
        ----------
        revision : str
            Target revision.
        """
        def run(connection: Connection) -> None:
            config = alembic_config(self.url)
            config.attributes['connection'] = connection
            command.upgrade(config, revision)

        async with self.engine.begin() as conn:
            await conn.run_sync(run)

    async def dispose(self) -> None:
        """Close every pooled connection."""
        await self.engine.dispose()


async def copy_database(source: Database, target: Database) -> int:
    """
    Copy every row of *source* to *target* in one transaction.

    Migrations are applied to both databases first.

    Parameters
    ----------
    source : Database
        Database to read.
    target : Database
        Database to write. Its tables must not have any rows.

    Returns
    -------
    int
        Number of rows copied.

    Raises
    ------
    ValueError
        When *target* has rows.
    """
    await source.upgrade()
    await target.upgrade()
    count = 0
    async with source.engine.connect() as reader, target.engine.begin() as writer:
        tables = Project.metadata.sorted_tables
        for table in tables:
            if await writer.scalar(select(func.count()).select_from(table)):
                msg = f'Table `{table.name}` of the target database is not empty.'
                raise ValueError(msg)
        for table in tables:
            async with reader.stream(select(table)) as result:
                async for rows in result.mappings().partitions(COPY_BATCH_SIZE):
                    await writer.execute(insert(table), [dict(row) for row in rows])
                    count += len(rows)
            if (target.engine.dialect.name == 'postgresql'
                    and (column := table.autoincrement_column) is not None):
                # Rows inserted with an explicit ID do not advance the sequence.
                await writer.execute(
                    select(
                        func.setval(
                            func.pg_get_serial_sequence(
                                target.engine.dialect.identifier_preparer.format_table(table),
                                column.name),
                            select(func.max(column)).scalar_subquery())))
    return count
