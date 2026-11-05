"""Web server entry point."""
from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING
import os

from bascom import setup_logging
import click
import uvicorn

from .app import create_app

if TYPE_CHECKING:
    from fastapi import FastAPI

__all__ = ('create_worker_app', 'main')


def _setup_logging(*, debug: bool) -> None:
    setup_logging(debug=debug,
                  loggers={
                      'alembic': {},
                      'sqlalchemy.engine': {
                          'level': 'INFO'
                      },
                      'ultra_todo': {},
                      'uvicorn': {}
                  } if debug else {
                      'ultra_todo': {},
                      'uvicorn': {}
                  })


def create_worker_app() -> FastAPI:
    """
    Create the application in a server process.

    With ``--reload``, the application runs in a separate process that does not inherit the logging
    configuration set up by :py:func:`main`. Logging is set up again from ``ULTRA_TODO_DEBUG``.

    Returns
    -------
    FastAPI
        The application.
    """
    _setup_logging(debug=os.environ.get('ULTRA_TODO_DEBUG') == '1')
    return create_app()


@click.command(context_settings={'help_option_names': ('-h', '--help')})
@click.option('-H', '--host', default='127.0.0.1', help='Address to bind to.')
@click.option('-p', '--port', default=8000, type=int, help='Port to bind to.')
@click.option('-r', '--reload', is_flag=True, help='Restart when Python files change.')
@click.option('-s',
              '--static-dir',
              envvar='ULTRA_TODO_STATIC_DIR',
              help='Directory with the exported frontend to serve at /.',
              type=click.Path(exists=True, file_okay=False, path_type=Path))
@click.option('-d',
              '--debug',
              envvar='ULTRA_TODO_DEBUG',
              is_flag=True,
              help='Log debug messages, SQL statements, migrations, and GitHub requests.')
def main(host: str,
         port: int,
         static_dir: Path | None,
         *,
         debug: bool = False,
         reload: bool = False) -> None:
    """Serve the live project status web application."""
    _setup_logging(debug=debug)
    # The application factory reads the debug flag and static directory from the environment.
    os.environ['ULTRA_TODO_DEBUG'] = '1' if debug else '0'
    if static_dir:
        os.environ['ULTRA_TODO_STATIC_DIR'] = str(static_dir)
    # On SIGINT or SIGTERM, open connections get timeout_graceful_shutdown seconds to finish before
    # they are closed. Application shutdown runs afterwards in both cases and closes the database.
    uvicorn.run('ultra_todo.web.main:create_worker_app',
                factory=True,
                host=host,
                log_config=None,
                port=port,
                reload=reload,
                timeout_graceful_shutdown=10)
