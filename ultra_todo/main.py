"""Entry point."""
from __future__ import annotations

from pathlib import Path

__all__ = ('main',)
from typing import Any
import dataclasses
import getpass
import logging
import shutil
import subprocess as sp

from bascom import setup_logging
import click
import keyring
import platformdirs
import tomlkit

from .dataclasses import UltraTodoConfig
from .markdown import generate_markdown_table
from .providers import GitHubProvider, GitLabProvider, Provider, ProviderConfig
from .utils import UltraTodo, common_to_cells

log = logging.getLogger(__name__)

_PROVIDER_CLASSES: dict[str, type[Provider]] = {
    'github': GitHubProvider,
    'github-enterprise': GitHubProvider,
    'gitlab': GitLabProvider,
}


def _build_providers(raw_providers: list[dict[str, Any]], timeout: int) -> list[Provider]:
    providers: list[Provider] = []
    user = getpass.getuser()
    for entry in raw_providers:
        ptype = entry['type']
        token_service = entry.get('token_service', '')
        token_username = entry.get('token_username', user)
        token = keyring.get_password(token_service, token_username) if token_service else None
        if not token:
            log.error('No token for provider %s (service=%s, user=%s).', ptype, token_service,
                      token_username)
            raise click.Abort
        cls = _PROVIDER_CLASSES.get(ptype)
        if cls is None:
            log.error('Unknown provider type: %s', ptype)
            raise click.Abort
        cfg = ProviderConfig(type=ptype,
                             username=entry['username'],
                             token=token,
                             base_url=entry.get('base_url', ''))
        providers.append(cls(cfg, timeout=timeout))
    return providers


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
        raw = tomlkit.load(f).unwrap()['tool']['ultra-todo']
    known_fields = set(UltraTodoConfig.__dataclass_fields__)
    config_kwargs: dict[str, Any] = {
        k: set(v) if UltraTodoConfig.__dataclass_fields__[k].type.startswith('set[') else v
        for k, v in raw.items() if k in known_fields and k != 'providers'
    }
    config = UltraTodoConfig(**config_kwargs)
    raw_providers: list[dict[str, Any]] = raw.get('providers', [])
    providers: list[Provider] | None = None
    if raw_providers:
        providers = _build_providers(raw_providers, config.requests_timeout)
    if providers is None:
        if not config.github_username:
            if not (gh_token := keyring.get_password('tmu-github-api', getpass.getuser())):
                log.error('No GitHub token.')
                raise click.Abort
        else:
            gh_token = keyring.get_password('tmu-github-api', getpass.getuser())
            if not gh_token:
                log.error('No GitHub token.')
                raise click.Abort
    else:
        gh_token = ''
    if not (rtd_token := keyring.get_password('readthedocs', getpass.getuser())):
        log.error('No ReadTheDocs token.')
        raise click.Abort
    table = generate_markdown_table(
        (('Project', 'Workflows', 'QA status', 'Has tags', 'Tests status', 'Coverage',
          'Has man page', 'Published docs', 'Type', 'License', 'Open issues', 'Last updated',
          'Forks', 'Stars/Watchers', 'Score'),
         *(common_to_cells(project)
           for project in UltraTodo(gh_token, rtd_token, config, providers=providers))))
    output_file.write_text(f"""<!-- markdownlint-disable-file MD013 -->

# Project statuses

{table}
""",
                           encoding='utf-8')
    if yarn := shutil.which('yarn'):
        sp.run((yarn, 'markdownlint-cli2', '--fix', str(output_file)), check=False)
        sp.run((yarn, 'prettier', '-w', str(output_file)), check=False)
