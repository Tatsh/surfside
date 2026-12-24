"""Database command-line entry point."""
from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING
import asyncio

from alembic.util import CommandError
from bascom import setup_logging
from sqlalchemy.engine import make_url
from sqlalchemy.exc import SQLAlchemyError
import click

from .db import Database, copy_database
from .settings import default_config_file, default_database_url, read_settings_table

if TYPE_CHECKING:
    from collections.abc import Coroutine

__all__ = ('main',)


def _run(coroutine: Coroutine[None, None, int | None]) -> int | None:
    try:
        return asyncio.run(coroutine)
    except (CommandError, ImportError, OSError, SQLAlchemyError, ValueError) as e:
        raise click.ClickException(str(e)) from e


def _load_url(config_file: Path | None) -> str:
    try:
        table = read_settings_table(config_file or default_config_file())
    except (OSError, ValueError) as e:
        raise click.ClickException(str(e)) from e
    return table.get('database_url') or default_database_url()


def _check_source(source: str, target: str) -> None:
    try:
        source_url = make_url(source)
        same = source_url == make_url(target)
    except SQLAlchemyError as e:
        raise click.ClickException(str(e)) from e
    if same:
        msg = 'The source is the configured database. Set database-url to the new database first.'
        raise click.ClickException(msg)
    if source_url.get_backend_name() == 'sqlite' and not Path(source_url.database or '').is_file():
        msg = f'SQLite file `{source_url.database}` does not exist.'
        raise click.ClickException(msg)


async def _upgrade(url: str) -> None:
    db = Database(url)
    try:
        await db.upgrade()
    finally:
        await db.dispose()


async def _copy(source_url: str, target_url: str) -> int:
    source = Database(source_url)
    try:
        target = Database(target_url)
        try:
            return await copy_database(source, target)
        finally:
            await target.dispose()
    finally:
        await source.dispose()


@click.group(context_settings={'help_option_names': ('-h', '--help')})
@click.option('-c',
              '--config',
              'config_file',
              help='Configuration file. Defaults to config.toml in the user configuration '
              'directory.',
              type=click.Path(dir_okay=False, path_type=Path))
@click.option('-d', '--debug', is_flag=True, help='Enable debug logging.')
@click.pass_context
def main(ctx: click.Context, config_file: Path | None = None, *, debug: bool = False) -> None:
    """Manage the database set by database-url in the configuration file."""
    setup_logging(debug=debug,
                  loggers={
                      'alembic': {},
                      'surfside': {}
                  } if debug else {'surfside': {}})
    ctx.obj = config_file


@main.command()
@click.pass_obj
def upgrade(config_file: Path | None) -> None:
    """Create or update the tables. The server also creates and updates the tables at startup."""
    _run(_upgrade(_load_url(config_file)))
    click.echo('The database is up to date.')


@main.command()
@click.option('-f',
              '--from',
              'source',
              help='SQLAlchemy URL of the database to read. Defaults to the SQLite file in the '
              'user data directory.')
@click.pass_obj
def copy(config_file: Path | None, source: str | None = None) -> None:
    """
    Copy all data from another database.

    Stop the server first. The configured database must not have any data. The tables of both
    databases are updated before the copy.
    """
    url = _load_url(config_file)
    source = source or default_database_url()
    _check_source(source, url)
    click.echo(f'Copied {_run(_copy(source, url))} rows.')
