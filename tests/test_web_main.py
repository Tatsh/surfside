from __future__ import annotations

from typing import TYPE_CHECKING
import json
import os

import pytest

from surfside.web.main import create_worker_app, main

if TYPE_CHECKING:
    from pathlib import Path

    from click.testing import CliRunner
    from pytest_mock import MockerFixture

DEBUG_LOGGERS = {
    'alembic': {},
    'sqlalchemy.engine': {
        'level': 'INFO'
    },
    'surfside': {},
    'uvicorn': {}
}


def test_main_defaults(runner: CliRunner, mocker: MockerFixture) -> None:
    mocker.patch.dict(os.environ, clear=False)
    os.environ.pop('_SURFSIDE_WORKER_OPTIONS', None)
    load = mocker.patch('surfside.web.main.Settings.load')
    load.return_value.debug = False
    create_app = mocker.patch('surfside.web.main.create_app')
    setup_logging = mocker.patch('surfside.web.main.setup_logging')
    run = mocker.patch('surfside.web.main.uvicorn.run')
    result = runner.invoke(main, [])
    assert result.exit_code == 0
    load.assert_called_once_with(None)
    create_app.assert_called_once_with(load.return_value)
    setup_logging.assert_called_once_with(debug=False, loggers={'surfside': {}, 'uvicorn': {}})
    run.assert_called_once_with(create_app.return_value,
                                factory=False,
                                host='127.0.0.1',
                                log_config=None,
                                port=8000,
                                reload=False,
                                timeout_graceful_shutdown=10)
    assert '_SURFSIDE_WORKER_OPTIONS' not in os.environ


def test_main_options(runner: CliRunner, mocker: MockerFixture, tmp_path: Path) -> None:
    mocker.patch.dict(os.environ, clear=False)
    config = tmp_path / 'config.toml'
    load = mocker.patch('surfside.web.main.Settings.load')
    load.return_value.config_file = config
    load.return_value.debug = True
    create_app = mocker.patch('surfside.web.main.create_app')
    setup_logging = mocker.patch('surfside.web.main.setup_logging')
    run = mocker.patch('surfside.web.main.uvicorn.run')
    result = runner.invoke(main, [
        '-H', '192.0.2.1', '-p', '9000', '--reload', '--static-dir',
        str(tmp_path), '-d', '-c',
        str(config)
    ])
    assert result.exit_code == 0
    load.assert_called_once_with(config, debug=True, static_dir=str(tmp_path))
    create_app.assert_not_called()
    setup_logging.assert_called_once_with(debug=True, loggers=DEBUG_LOGGERS)
    run.assert_called_once_with('surfside.web.main:create_worker_app',
                                factory=True,
                                host='192.0.2.1',
                                log_config=None,
                                port=9000,
                                reload=True,
                                timeout_graceful_shutdown=10)
    assert json.loads(os.environ['_SURFSIDE_WORKER_OPTIONS']) == {
        'config_file': str(config),
        'debug': True,
        'static_dir': str(tmp_path)
    }


@pytest.mark.parametrize('debug', [False, True])
def test_create_worker_app(
        mocker: MockerFixture, tmp_path: Path,
        debug: bool) -> None:  # ruff: ignore[boolean-annotated-positional-parameter]
    config = tmp_path / 'config.toml'
    mocker.patch.dict(
        os.environ,
        {'_SURFSIDE_WORKER_OPTIONS': json.dumps({
            'config_file': str(config),
            'static_dir': 'out'
        })})
    load = mocker.patch('surfside.web.main.Settings.load')
    load.return_value.debug = debug
    setup_logging = mocker.patch('surfside.web.main.setup_logging')
    create_app = mocker.patch('surfside.web.main.create_app')
    assert create_worker_app() is create_app.return_value
    load.assert_called_once_with(config, static_dir='out')
    create_app.assert_called_once_with(load.return_value)
    assert setup_logging.call_args.kwargs['debug'] is debug
    assert ('sqlalchemy.engine' in setup_logging.call_args.kwargs['loggers']) is debug


def test_create_worker_app_without_options(mocker: MockerFixture) -> None:
    mocker.patch.dict(os.environ, clear=False)
    os.environ.pop('_SURFSIDE_WORKER_OPTIONS', None)
    load = mocker.patch('surfside.web.main.Settings.load')
    load.return_value.debug = False
    mocker.patch('surfside.web.main.setup_logging')
    mocker.patch('surfside.web.main.create_app')
    create_worker_app()
    load.assert_called_once_with(None)


def test_main_rejects_missing_static_dir(runner: CliRunner, mocker: MockerFixture,
                                         tmp_path: Path) -> None:
    run = mocker.patch('surfside.web.main.uvicorn.run')
    result = runner.invoke(main, ['--static-dir', str(tmp_path / 'missing')])
    assert result.exit_code == 2
    assert 'does not exist' in result.output
    run.assert_not_called()


def test_main_reports_invalid_config(runner: CliRunner, mocker: MockerFixture,
                                     tmp_path: Path) -> None:
    run = mocker.patch('surfside.web.main.uvicorn.run')
    config = tmp_path / 'config.toml'
    config.write_text("[tool.surfside]\ndatabase_url = ''\n")
    result = runner.invoke(main, ['-c', str(config)])
    assert result.exit_code == 1
    assert 'must use dashes instead of underscores: `database_url`.' in result.output
    run.assert_not_called()


def test_main_reports_unreadable_secrets(runner: CliRunner, mocker: MockerFixture,
                                         tmp_path: Path) -> None:
    run = mocker.patch('surfside.web.main.uvicorn.run')
    (tmp_path / 'secrets.toml').touch()
    mocker.patch('pathlib.Path.read_text', side_effect=PermissionError('denied'))
    result = runner.invoke(main, ['-c', str(tmp_path / 'config.toml')])
    assert result.exit_code == 1
    assert result.output == 'Error: denied\n'
    run.assert_not_called()
