"""Database engine, session helpers, and migrations."""
from __future__ import annotations

from typing import TYPE_CHECKING

from alembic import command
from alembic.config import Config
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker, create_async_engine
from sqlmodel.ext.asyncio.session import AsyncSession

if TYPE_CHECKING:
    from sqlalchemy.engine import Connection

__all__ = ('Database', 'alembic_config')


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
    config.set_main_option('script_location', 'ultra_todo:migrations')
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
        self.engine: AsyncEngine = create_async_engine(url)
        """Async SQLAlchemy engine."""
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
