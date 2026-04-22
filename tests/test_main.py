"""Tests for ultra_todo.main."""
from __future__ import annotations

from typing import TYPE_CHECKING
from unittest.mock import AsyncMock

from ultra_todo.main import main
import pytest

if TYPE_CHECKING:
    from collections.abc import AsyncIterator
    from pathlib import Path

    from click.testing import CliRunner
    from pytest_mock import MockerFixture
    from ultra_todo.dataclasses import Project


class _EmptyUltraTodo:
    def __init__(self, *_args: object, **_kwargs: object) -> None:
        pass

    async def __aiter__(self) -> AsyncIterator[Project]:
        empty: tuple[Project, ...] = ()
        for item in empty:
            yield item


def _setup_mocks(
        mocker: MockerFixture,
        tmp_path: Path,
        *,
        gh_token: str | None = 'gh-token',  # noqa: S107
        rtd_token: str | None = 'rtd-token') -> Path:  # noqa: S107
    config_dir = tmp_path / 'config'
    config_dir.mkdir()
    config_file = config_dir / 'config.toml'
    config_file.write_text(
        '[tool.ultra-todo]\n'
        'github_username = "Tatsh"\n'
        'coverage_exceptions = []\n'
        'docs_exceptions = []\n'
        'exclusions = []\n'
        'fork_exceptions = []\n'
        'man_exceptions = []\n'
        'npm_publish_exceptions = []\n'
        'python_exceptions = []\n'
        'tags_exceptions = []\n'
        'tests_exceptions = []\n'
        '\n'
        '[tool.ultra-todo.rtd_mapping]\n',
        encoding='utf-8',
    )
    mocker.patch('ultra_todo.main.setup_logging')
    mocker.patch('ultra_todo.main.platformdirs.user_config_path', return_value=config_dir)
    mocker.patch('ultra_todo.main.keyring.get_password',
                 side_effect=lambda service, _: {
                     'tmu-github-api': gh_token,
                     'readthedocs': rtd_token,
                 }.get(service))
    mocker.patch('ultra_todo.main.shutil.which', return_value='/usr/bin/yarn')
    mocker.patch('ultra_todo.main.run_process', new_callable=AsyncMock)
    return config_file


def test_main_basic_invocation(mocker: MockerFixture, runner: CliRunner, tmp_path: Path) -> None:
    _setup_mocks(mocker, tmp_path)
    mocker.patch('ultra_todo.main.UltraTodo', _EmptyUltraTodo)
    mocker.patch('ultra_todo.main.generate_markdown_table', return_value='| table |')
    output_file = tmp_path / 'TABLE.md'
    result = runner.invoke(main, [str(output_file)])
    assert result.exit_code == 0
    assert output_file.exists()
    content = output_file.read_text()
    assert '| table |' in content
    assert '<!-- markdownlint-disable-file MD013 MD033 -->' in content


@pytest.mark.parametrize('args', [['-d'], ['--debug']])
def test_main_debug_flag(args: list[str], mocker: MockerFixture, runner: CliRunner,
                         tmp_path: Path) -> None:
    _setup_mocks(mocker, tmp_path)
    mock_setup_logging = mocker.patch('ultra_todo.main.setup_logging')
    mocker.patch('ultra_todo.main.UltraTodo', _EmptyUltraTodo)
    mocker.patch('ultra_todo.main.generate_markdown_table', return_value='| table |')
    output_file = tmp_path / 'TABLE.md'
    result = runner.invoke(main, [*args, str(output_file)])
    assert result.exit_code == 0
    mock_setup_logging.assert_called_once_with(debug=True,
                                               loggers={
                                                   'ultra_todo': {},
                                                   'urllib3': {}
                                               })


def test_main_no_github_token(mocker: MockerFixture, runner: CliRunner, tmp_path: Path) -> None:
    _setup_mocks(mocker, tmp_path, gh_token=None)
    output_file = tmp_path / 'TABLE.md'
    result = runner.invoke(main, [str(output_file)])
    assert result.exit_code != 0


def test_main_no_rtd_token(mocker: MockerFixture, runner: CliRunner, tmp_path: Path) -> None:
    _setup_mocks(mocker, tmp_path, rtd_token=None)
    output_file = tmp_path / 'TABLE.md'
    result = runner.invoke(main, [str(output_file)])
    assert result.exit_code != 0


def test_main_creates_default_config(mocker: MockerFixture, runner: CliRunner,
                                     tmp_path: Path) -> None:
    config_dir = tmp_path / 'config'
    config_dir.mkdir()
    mocker.patch('ultra_todo.main.setup_logging')
    mocker.patch('ultra_todo.main.platformdirs.user_config_path', return_value=config_dir)
    mocker.patch('ultra_todo.main.keyring.get_password',
                 side_effect=lambda service, _: {
                     'tmu-github-api': 'gh-token',
                     'readthedocs': 'rtd-token',
                 }.get(service))
    mocker.patch('ultra_todo.main.run_process', new_callable=AsyncMock)
    mocker.patch('ultra_todo.main.UltraTodo', _EmptyUltraTodo)
    mocker.patch('ultra_todo.main.generate_markdown_table', return_value='| table |')
    output_file = tmp_path / 'TABLE.md'
    config_file = config_dir / 'config.toml'
    assert not config_file.exists()
    result = runner.invoke(main, [str(output_file)])
    assert result.exit_code == 0
    assert config_file.exists()


def test_main_runs_formatters(mocker: MockerFixture, runner: CliRunner, tmp_path: Path) -> None:
    _setup_mocks(mocker, tmp_path)
    mocker.patch('ultra_todo.main.UltraTodo', _EmptyUltraTodo)
    mocker.patch('ultra_todo.main.generate_markdown_table', return_value='| table |')
    mock_which = mocker.patch('ultra_todo.main.shutil.which', return_value='/usr/bin/yarn')
    mock_run = mocker.patch('ultra_todo.main.run_process', new_callable=AsyncMock)
    output_file = tmp_path / 'TABLE.md'
    result = runner.invoke(main, [str(output_file)])
    assert result.exit_code == 0
    mock_which.assert_called_once_with('yarn')
    assert mock_run.call_count == 2
    calls = [c[0][0] for c in mock_run.call_args_list]
    assert calls[0][0] == '/usr/bin/yarn'
    assert 'markdownlint-cli2' in calls[0]
    assert calls[1][0] == '/usr/bin/yarn'
    assert 'prettier' in calls[1]


def test_main_skips_formatters_when_yarn_missing(mocker: MockerFixture, runner: CliRunner,
                                                 tmp_path: Path) -> None:
    _setup_mocks(mocker, tmp_path)
    mocker.patch('ultra_todo.main.UltraTodo', _EmptyUltraTodo)
    mocker.patch('ultra_todo.main.generate_markdown_table', return_value='| table |')
    mocker.patch('ultra_todo.main.shutil.which', return_value=None)
    mock_run = mocker.patch('ultra_todo.main.run_process', new_callable=AsyncMock)
    output_file = tmp_path / 'TABLE.md'
    result = runner.invoke(main, [str(output_file)])
    assert result.exit_code == 0
    mock_run.assert_not_called()


def _setup_provider_config(tmp_path: Path,
                           *,
                           provider_type: str = 'github',
                           token_service: str = 'gh-svc') -> Path:  # noqa: S107
    config_dir = tmp_path / 'config'
    config_dir.mkdir()
    config_file = config_dir / 'config.toml'
    config_file.write_text(
        '[tool.ultra-todo]\n'
        'coverage_exceptions = []\n'
        'docs_exceptions = []\n'
        'exclusions = []\n'
        'fork_exceptions = []\n'
        'man_exceptions = []\n'
        'npm_publish_exceptions = []\n'
        'python_exceptions = []\n'
        'tags_exceptions = []\n'
        'tests_exceptions = []\n'
        '\n'
        '[tool.ultra-todo.rtd_mapping]\n'
        '\n'
        '[[tool.ultra-todo.providers]]\n'
        f'type = "{provider_type}"\n'
        'username = "Tatsh"\n'
        f'token_service = "{token_service}"\n',
        encoding='utf-8',
    )
    return config_dir


def test_main_provider_missing_token(mocker: MockerFixture, runner: CliRunner,
                                     tmp_path: Path) -> None:
    config_dir = _setup_provider_config(tmp_path)
    mocker.patch('ultra_todo.main.setup_logging')
    mocker.patch('ultra_todo.main.platformdirs.user_config_path', return_value=config_dir)
    mocker.patch('ultra_todo.main.keyring.get_password', return_value=None)
    mocker.patch('ultra_todo.main.run_process', new_callable=AsyncMock)
    output_file = tmp_path / 'TABLE.md'
    result = runner.invoke(main, [str(output_file)])
    assert result.exit_code != 0


def test_main_provider_unknown_type(mocker: MockerFixture, runner: CliRunner,
                                    tmp_path: Path) -> None:
    config_dir = _setup_provider_config(tmp_path, provider_type='bitbucket')
    mocker.patch('ultra_todo.main.setup_logging')
    mocker.patch('ultra_todo.main.platformdirs.user_config_path', return_value=config_dir)
    mocker.patch('ultra_todo.main.keyring.get_password', return_value='tok')
    mocker.patch('ultra_todo.main.run_process', new_callable=AsyncMock)
    output_file = tmp_path / 'TABLE.md'
    result = runner.invoke(main, [str(output_file)])
    assert result.exit_code != 0


class TestMainWithProviders:
    @staticmethod
    def test_with_providers_skips_gh_token(mocker: MockerFixture, runner: CliRunner,
                                           tmp_path: Path) -> None:
        config_dir = tmp_path / 'config'
        config_dir.mkdir()
        config_file = config_dir / 'config.toml'
        config_file.write_text(
            '[tool.ultra-todo]\n'
            'github_username = "Tatsh"\n'
            'coverage_exceptions = []\n'
            'docs_exceptions = []\n'
            'exclusions = []\n'
            'fork_exceptions = []\n'
            'man_exceptions = []\n'
            'npm_publish_exceptions = []\n'
            'python_exceptions = []\n'
            'tags_exceptions = []\n'
            'tests_exceptions = []\n'
            '\n'
            '[tool.ultra-todo.rtd_mapping]\n'
            '\n'
            '[[tool.ultra-todo.providers]]\n'
            'type = "github"\n'
            'username = "Tatsh"\n'
            'token_service = "gh-svc"\n',
            encoding='utf-8',
        )
        mocker.patch('ultra_todo.main.setup_logging')
        mocker.patch('ultra_todo.main.platformdirs.user_config_path', return_value=config_dir)
        mocker.patch('ultra_todo.main.keyring.get_password',
                     side_effect=lambda service, _: {
                         'gh-svc': 'gh-token',
                         'readthedocs': 'rtd-token',
                     }.get(service))
        mocker.patch('ultra_todo.main.run_process', new_callable=AsyncMock)
        mocker.patch('ultra_todo.main.UltraTodo', _EmptyUltraTodo)
        mocker.patch('ultra_todo.main.generate_markdown_table', return_value='| table |')
        output_file = tmp_path / 'TABLE.md'
        result = runner.invoke(main, [str(output_file)])
        assert result.exit_code == 0

    @staticmethod
    def test_no_github_username_no_token(mocker: MockerFixture, runner: CliRunner,
                                         tmp_path: Path) -> None:
        config_dir = tmp_path / 'config'
        config_dir.mkdir()
        config_file = config_dir / 'config.toml'
        config_file.write_text(
            '[tool.ultra-todo]\n'
            'github_username = ""\n'
            'coverage_exceptions = []\n'
            'docs_exceptions = []\n'
            'exclusions = []\n'
            'fork_exceptions = []\n'
            'man_exceptions = []\n'
            'npm_publish_exceptions = []\n'
            'python_exceptions = []\n'
            'tags_exceptions = []\n'
            'tests_exceptions = []\n'
            '\n'
            '[tool.ultra-todo.rtd_mapping]\n',
            encoding='utf-8',
        )
        mocker.patch('ultra_todo.main.setup_logging')
        mocker.patch('ultra_todo.main.platformdirs.user_config_path', return_value=config_dir)
        mocker.patch('ultra_todo.main.keyring.get_password', return_value=None)
        mocker.patch('ultra_todo.main.run_process', new_callable=AsyncMock)
        output_file = tmp_path / 'TABLE.md'
        result = runner.invoke(main, [str(output_file)])
        assert result.exit_code != 0
