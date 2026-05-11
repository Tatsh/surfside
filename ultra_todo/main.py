"""Entry point."""

from __future__ import annotations

from pathlib import Path

__all__ = ('main',)
from typing import TYPE_CHECKING, Any
import asyncio
import dataclasses
import getpass
import logging
import shutil

from anyio import open_file, run_process
from bascom import setup_logging
import click
import keyring
import platformdirs
import tomlkit

from .dataclasses import UltraTodoConfig
from .markdown import generate_markdown_table
from .providers import GitHubProvider, GitLabProvider, Provider, ProviderConfig
from .utils import UltraTodo, common_to_cells

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

log = logging.getLogger(__name__)

_PROVIDER_CLASSES: dict[str, type[Provider]] = {
    'github': GitHubProvider,
    'github-enterprise': GitHubProvider,
    'gitlab': GitLabProvider,
}


def _build_providers(raw_providers: Sequence[Mapping[str, Any]], timeout: int,
                     semaphore: asyncio.Semaphore) -> list[Provider]:
    providers: list[Provider] = []
    user = getpass.getuser()
    for entry in raw_providers:
        ptype = entry['type']
        token_service = entry.get('token_service', '')
        token_username = entry.get('token_username', user)
        token = keyring.get_password(token_service, token_username) if token_service else None
        if not token:
            log.error(
                'No token for provider %s (service=%s, user=%s).',
                ptype,
                token_service,
                token_username,
            )
            raise click.Abort
        cls = _PROVIDER_CLASSES.get(ptype)
        if cls is None:
            log.error('Unknown provider type: %s', ptype)
            raise click.Abort
        cfg = ProviderConfig(type=ptype,
                             username=entry['username'],
                             token=token,
                             base_url=entry.get('base_url', ''))
        providers.append(cls(cfg, timeout=timeout, semaphore=semaphore))
    return providers


async def _read_config(config_file: Path) -> dict[str, Any]:
    async with await open_file(config_file, encoding='utf-8') as f:
        text = await f.read()
    data: dict[str, Any] = tomlkit.loads(text).unwrap()['tool']['ultra-todo']
    return data


async def _write_default_config(config_file: Path) -> None:
    default_config: dict[str, Any] = {
        'tool': {
            'ultra-todo': {
                k: ([] if field.type.startswith('set[') else '' if field.type == 'str' else {})
                for k, field in UltraTodoConfig.__dataclass_fields__.items()
                if field.default == dataclasses.MISSING
            }
        }
    }
    async with await open_file(config_file, 'w', encoding='utf-8') as f:
        await f.write(tomlkit.dumps(default_config, sort_keys=True))


async def _write_output(output_file: Path, table: str) -> None:
    content = f"""<!-- markdownlint-disable-file MD013 MD033 -->

# Project statuses

{table}
"""
    async with await open_file(output_file, 'w', encoding='utf-8') as f:
        await f.write(content)


async def _run_formatters(output_file: Path) -> None:
    if not (yarn := shutil.which('yarn')):
        return
    await run_process((yarn, 'markdownlint-cli2', '--fix', str(output_file)), check=False)
    await run_process((yarn, 'prettier', '-w', str(output_file)), check=False)


async def _run(output_file: Path) -> None:
    config_file = (
        platformdirs.user_config_path(appauthor='', appname='ultra-todo', ensure_exists=True) /
        'config.toml')
    if not config_file.exists():
        await _write_default_config(config_file)
    raw = await _read_config(config_file)
    known_fields = set(UltraTodoConfig.__dataclass_fields__)
    config_kwargs: dict[str, Any] = {
        k: set(v) if UltraTodoConfig.__dataclass_fields__[k].type.startswith('set[') else v
        for k, v in raw.items() if k in known_fields and k != 'providers'
    }
    config = UltraTodoConfig(**config_kwargs)
    semaphore = asyncio.Semaphore(config.max_concurrent_requests)
    raw_providers: list[dict[str, Any]] = raw.get('providers', [])
    providers: list[Provider] | None = None
    if raw_providers:
        providers = _build_providers(raw_providers, config.requests_timeout, semaphore)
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
    ut = UltraTodo(gh_token, rtd_token, config, providers=providers, semaphore=semaphore)
    rows = [common_to_cells(project) async for project in ut]
    table = generate_markdown_table((
        (
            'Project',
            'Workflows',
            'QA status',
            'Has tags',
            'Tests status',
            'Coverage',
            'Has man page',
            'Published docs',
            'Latest release',
            'Commits since',
            'Type',
            'License',
            'Open issues',
            'Open PRs',
            'Last updated',
            'Forks',
            'Stars/Watchers',
            'Score',
        ),
        *rows,
    ))
    await _write_output(output_file, table)
    await _run_formatters(output_file)


@click.command(context_settings={'help_option_names': ('-h', '--help')})
@click.argument(
    'output_file',
    type=click.Path(exists=False, dir_okay=False, writable=True, path_type=Path),
    default=str(Path(__file__).parent.parent / 'TABLE.md'),
)
@click.option('-d', '--debug', is_flag=True, help='Enable debug logging.')
def main(output_file: Path, *, debug: bool = False) -> None:
    """Generate the table."""
    setup_logging(debug=debug, loggers={'ultra_todo': {}, 'urllib3': {}})
    asyncio.run(_run(output_file))
