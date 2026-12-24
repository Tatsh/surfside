"""Web server entry point."""
from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Any
import json
import os

from bascom import setup_logging
import click
import uvicorn

from .app import create_app
from .settings import Settings

if TYPE_CHECKING:
    from fastapi import FastAPI

__all__ = ('create_worker_app', 'main')

_WORKER_OPTIONS = '_SURFSIDE_WORKER_OPTIONS'


def _setup_logging(*, debug: bool) -> None:
    setup_logging(debug=debug,
                  loggers={
                      'alembic': {},
                      'sqlalchemy.engine': {
                          'level': 'INFO'
                      },
                      'surfside': {},
                      'uvicorn': {}
                  } if debug else {
                      'surfside': {},
                      'uvicorn': {}
                  })


def _load_settings(config_file: Path | None, overrides: dict[str, Any]) -> Settings:
    try:
        settings = Settings.load(config_file, **overrides)
    except (OSError, ValueError) as e:
        raise click.ClickException(str(e)) from e
    _setup_logging(debug=settings.debug)
    return settings


def create_worker_app() -> FastAPI:
    """
    Create the application in the server process started by ``--reload``.

    The server process does not inherit the command-line options or the logging configuration of
    :py:func:`main`. :py:func:`main` passes the options as JSON in the
    ``_SURFSIDE_WORKER_OPTIONS`` environment variable.

    Returns
    -------
    FastAPI
        The application.
    """
    options = json.loads(os.environ.get(_WORKER_OPTIONS, '{}'))
    return create_app(
        _load_settings(Path(p) if (p := options.pop('config_file', None)) else None, options))


@click.command(context_settings={'help_option_names': ('-h', '--help')})
@click.option('-H', '--host', default='127.0.0.1', help='Address to bind to.')
@click.option('-c',
              '--config',
              'config_file',
              help='Configuration file. Defaults to config.toml in the user configuration '
              'directory.',
              type=click.Path(dir_okay=False, path_type=Path))
@click.option('-p', '--port', default=8000, type=int, help='Port to bind to.')
@click.option('-r', '--reload', is_flag=True, help='Restart when Python files change.')
@click.option('-s',
              '--static-dir',
              help='Directory with the exported frontend to serve at /.',
              type=click.Path(exists=True, file_okay=False, path_type=Path))
@click.option('-d',
              '--debug',
              is_flag=True,
              help='Log debug messages, SQL statements, migrations, and GitHub requests.')
def main(host: str,
         port: int,
         config_file: Path | None,
         static_dir: Path | None,
         *,
         debug: bool = False,
         reload: bool = False) -> None:
    """Serve the live project status web application."""
    overrides: dict[str, Any] = {}
    if debug:
        overrides['debug'] = True
    if static_dir:
        overrides['static_dir'] = str(static_dir)
    settings = _load_settings(config_file, overrides)
    if reload:
        os.environ[_WORKER_OPTIONS] = json.dumps({
            'config_file': str(settings.config_file),
            **overrides
        })
    # On SIGINT or SIGTERM, open connections get timeout_graceful_shutdown seconds to finish before
    # they are closed. Application shutdown runs afterwards in both cases and closes the database.
    uvicorn.run('surfside.web.main:create_worker_app' if reload else create_app(settings),
                factory=reload,
                host=host,
                log_config=None,
                port=port,
                reload=reload,
                timeout_graceful_shutdown=10)
