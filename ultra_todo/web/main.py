"""Web server entry point."""
from __future__ import annotations

from pathlib import Path
import os

from bascom import setup_logging
import click
import uvicorn

__all__ = ('main',)


@click.command(context_settings={'help_option_names': ('-h', '--help')})
@click.option('-H', '--host', default='127.0.0.1', help='Address to bind to.')
@click.option('-p', '--port', default=8000, type=int, help='Port to bind to.')
@click.option('-r', '--reload', is_flag=True, help='Restart when Python files change.')
@click.option('-s',
              '--static-dir',
              envvar='ULTRA_TODO_STATIC_DIR',
              help='Directory with the exported frontend to serve at /.',
              type=click.Path(exists=True, file_okay=False, path_type=Path))
@click.option('-d', '--debug', is_flag=True, help='Enable debug logging.')
def main(host: str,
         port: int,
         static_dir: Path | None,
         *,
         debug: bool = False,
         reload: bool = False) -> None:
    """Serve the live project status web application."""
    setup_logging(debug=debug, loggers={'ultra_todo': {}, 'uvicorn': {}})
    if static_dir:
        # The application factory reads its settings from the environment.
        os.environ['ULTRA_TODO_STATIC_DIR'] = str(static_dir)
    # On SIGINT or SIGTERM, open connections get timeout_graceful_shutdown seconds to finish before
    # they are closed. Application shutdown runs afterwards in both cases and closes the database.
    uvicorn.run('ultra_todo.web.app:create_app',
                factory=True,
                host=host,
                log_config=None,
                port=port,
                reload=reload,
                timeout_graceful_shutdown=10)
