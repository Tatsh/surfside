"""Entry point."""
from __future__ import annotations

from pathlib import Path

__all__ = ('main',)
from typing import Any
import dataclasses
import getpass
import logging
import subprocess as sp

from bascom import setup_logging
import click
import keyring
import platformdirs
import tomlkit

from .dataclasses import UltraTodoConfig
from .markdown import generate_markdown_table
from .utils import UltraTodo, common_to_cells

log = logging.getLogger(__name__)


@click.command(context_settings={'help_option_names': ('-h', '--help')})
@click.argument('output_file',
                type=click.Path(exists=False, dir_okay=False, writable=True, path_type=Path),
                default=str(Path(__file__).parent.parent / 'TABLE.md'))
@click.option('-d', '--debug', is_flag=True, help='Enable debug logging.')
def main(output_file: Path, *, debug: bool = False) -> None:
    """Generate the table."""  # noqa: DOC501
    setup_logging(debug=debug, loggers={'ultra_todo': {}, 'urllib3': {}})
    config_file = (
        platformdirs.user_config_path(appauthor='', appname='ultra-todo', ensure_exists=True) /
        'config.toml')
    if not config_file.exists():
        default_config: dict[str, Any] = {
            'tool': {
                'ultra-todo': {
                    k: ([] if field.type.startswith('set[') else '' if field.type == 'str' else {})
                    for k, field in UltraTodoConfig.__dataclass_fields__.items()
                    if field.default == dataclasses.MISSING
                }
            }
        }
        with config_file.open('w+') as f:
            tomlkit.dump(default_config, f, sort_keys=True)
    with config_file.open() as f:
        config = UltraTodoConfig(
            **{  # type: ignore[arg-type]
                k: set(v) if UltraTodoConfig.__dataclass_fields__[k].type.startswith('set[') else v
                for k, v in tomlkit.load(f).unwrap()['tool']['ultra-todo'].items()
                if k in UltraTodoConfig.__dataclass_fields__
            })
    if not (gh_token := keyring.get_password('tmu-github-api', getpass.getuser())):
        log.error('No GitHub token.')
        raise click.Abort
    if not (rtd_token := keyring.get_password('readthedocs', getpass.getuser())):
        log.error('No ReadTheDocs token.')
        raise click.Abort
    table = generate_markdown_table(
        (('Project', 'QA status', 'Has tags', 'Tests status', 'Coverage', 'Has man page',
          'Published docs', 'Type', 'License', 'Open issues', 'Last updated', 'Forks',
          'Stars/Watchers', 'Score'), *(common_to_cells(project)
                                        for project in UltraTodo(gh_token, rtd_token, config))))
    output_file.write_text(f"""<!-- markdownlint-disable-file MD013 -->

# Project statuses

{table}
""",
                           encoding='utf-8')
    sp.run(('yarn', 'markdownlint-cli2', '--fix', str(output_file)), check=False)
    sp.run(('yarn', 'prettier', '-w', str(output_file)), check=False)
