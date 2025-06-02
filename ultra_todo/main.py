"""Entry point."""
from __future__ import annotations

from pathlib import Path
import getpass
import logging
import subprocess as sp

import click
import keyring

from .utils import UltraTodo, check_or_x, common_to_cells, generate_markdown_table, setup_logging

log = logging.getLogger(__name__)


@click.command(context_settings={'help_option_names': ('-h', '--help')})
@click.argument('output_file',
                type=click.Path(exists=False, dir_okay=False, writable=True, path_type=Path),
                default=str(Path(__file__).parent.parent / 'TABLE.md'))
@click.option('-d', '--debug', is_flag=True, help='Enable debug logging.')
def main(output_file: Path, *, debug: bool = False) -> None:
    """Generate the table."""  # noqa: DOC501
    setup_logging(debug=debug)
    if not (gh_token := keyring.get_password('gh-update-table-md', getpass.getuser())):
        log.error('No Github token.')
        raise click.Abort
    if not (rtd_token := keyring.get_password('readthedocs', getpass.getuser())):
        log.error('No ReadTheDocs token.')
        raise click.Abort
    python_header = ('Project', 'Modernised', 'QA status', 'Has tags', 'Tests status', 'Coverage',
                     'Has man page', 'Published docs', 'License', 'Default branch', 'Open issues',
                     'Last updated', 'Size (KiB)', 'Stars', 'Forks', 'Watchers')
    non_python_header = ('Project', 'QA status', 'Has tags', 'Tests status', 'Coverage',
                         'Has man page', 'Published docs', 'License', 'Default branch',
                         'Open issues', 'Last updated', 'Size (KiB)', 'Stars', 'Forks', 'Watchers')
    all_ut_data = list(UltraTodo(gh_token, rtd_token))
    python_data = ((
        f'[{project.name}]({project.html_url})',
        check_or_x(project.modernized),
        *common_to_cells(project),
    ) for project in all_ut_data if project.is_python)
    non_python_data = ((f'[{project.name}]({project.html_url})', *common_to_cells(project))
                       for project in all_ut_data if not project.is_python)
    output_file.write_text(f"""<!-- markdownlint-disable-file MD013 -->

# Project statuses

## Python projects

{generate_markdown_table((python_header, *python_data))}

## Non-Python projects

{generate_markdown_table((non_python_header, *non_python_data))}
""",
                           encoding='utf-8')
    sp.run(('yarn', 'markdownlint-cli2', '--fix', str(output_file)), check=False)
    sp.run(('yarn', 'prettier', '-w', str(output_file)), check=False)
