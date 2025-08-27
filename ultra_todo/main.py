"""Entry point."""
from __future__ import annotations

from pathlib import Path
import getpass
import logging
import subprocess as sp

from bascom import setup_logging
import click
import keyring

from .utils import UltraTodo, common_to_cells, generate_markdown_table

log = logging.getLogger(__name__)


@click.command(context_settings={'help_option_names': ('-h', '--help')})
@click.argument('output_file',
                type=click.Path(exists=False, dir_okay=False, writable=True, path_type=Path),
                default=str(Path(__file__).parent.parent / 'TABLE.md'))
@click.option('-d', '--debug', is_flag=True, help='Enable debug logging.')
def main(output_file: Path, *, debug: bool = False) -> None:
    """Generate the table."""  # noqa: DOC501
    setup_logging(debug=debug,
                  loggers={
                      'urllib3': {
                          'level': 'DEBUG' if debug else 'INFO',
                          'handlers': ('console',),
                          'propagate': False
                      },
                      'ultra_todo': {
                          'level': 'DEBUG' if debug else 'INFO',
                          'handlers': ('console',),
                          'propagate': False,
                      },
                  })
    if not (gh_token := keyring.get_password('gh-update-table-md', getpass.getuser())):
        log.error('No Github token.')
        raise click.Abort
    if not (rtd_token := keyring.get_password('readthedocs', getpass.getuser())):
        log.error('No ReadTheDocs token.')
        raise click.Abort
    table = generate_markdown_table(
        (('Project', 'QA status', 'Has tags', 'Tests status', 'Coverage', 'Has man page',
          'Published docs', 'License', 'Open issues', 'Last updated', 'Forks', 'Stars/Watchers',
          'Score'), *(common_to_cells(project) for project in UltraTodo(gh_token, rtd_token))))
    output_file.write_text(f"""<!-- markdownlint-disable-file MD013 -->

# Project statuses

{table}
""",
                           encoding='utf-8')
    sp.run(('yarn', 'markdownlint-cli2', '--fix', str(output_file)), check=False)
    sp.run(('yarn', 'prettier', '-w', str(output_file)), check=False)
