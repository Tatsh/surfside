from __future__ import annotations

from typing import TYPE_CHECKING
import os

import pytest

from ultra_todo.web.main import create_worker_app, main

if TYPE_CHECKING:
    from pathlib import Path

    from click.testing import CliRunner
    from pytest_mock import MockerFixture


def test_main_defaults(runner: CliRunner, mocker: MockerFixture) -> None:
    mocker.patch.dict(os.environ, clear=False)
    os.environ.pop('ULTRA_TODO_STATIC_DIR', None)
    setup_logging = mocker.patch('ultra_todo.web.main.setup_logging')
    run = mocker.patch('ultra_todo.web.main.uvicorn.run')
    result = runner.invoke(main, [])
    assert result.exit_code == 0
    setup_logging.assert_called_once_with(debug=False, loggers={'ultra_todo': {}, 'uvicorn': {}})
    assert os.environ['ULTRA_TODO_DEBUG'] == '0'
    run.assert_called_once_with('ultra_todo.web.main:create_worker_app',
                                factory=True,
                                host='127.0.0.1',
                                log_config=None,
                                port=8000,
                                reload=False,
                                timeout_graceful_shutdown=10)
    assert 'ULTRA_TODO_STATIC_DIR' not in os.environ


def test_main_options(runner: CliRunner, mocker: MockerFixture, tmp_path: Path) -> None:
    mocker.patch.dict(os.environ, clear=False)
    os.environ.pop('ULTRA_TODO_STATIC_DIR', None)
    setup_logging = mocker.patch('ultra_todo.web.main.setup_logging')
    run = mocker.patch('ultra_todo.web.main.uvicorn.run')
    result = runner.invoke(
        main, ['-H', '192.0.2.1', '-p', '9000', '--reload', '--static-dir',
               str(tmp_path), '-d'])
    assert result.exit_code == 0
    setup_logging.assert_called_once_with(debug=True,
                                          loggers={
                                              'alembic': {},
                                              'sqlalchemy.engine': {
                                                  'level': 'INFO'
                                              },
                                              'ultra_todo': {},
                                              'uvicorn': {}
                                          })
    assert os.environ['ULTRA_TODO_DEBUG'] == '1'
    run.assert_called_once_with('ultra_todo.web.main:create_worker_app',
                                factory=True,
                                host='192.0.2.1',
                                log_config=None,
                                port=9000,
                                reload=True,
                                timeout_graceful_shutdown=10)
    assert os.environ['ULTRA_TODO_STATIC_DIR'] == str(tmp_path)


@pytest.mark.parametrize(('value', 'debug'), [('0', False), ('1', True)])
def test_create_worker_app_sets_up_logging(
        mocker: MockerFixture, value: str,
        debug: bool) -> None:  # ruff: ignore[boolean-type-hint-positional-argument]
    mocker.patch.dict(os.environ, {'ULTRA_TODO_DEBUG': value})
    setup_logging = mocker.patch('ultra_todo.web.main.setup_logging')
    create_app = mocker.patch('ultra_todo.web.main.create_app')
    assert create_worker_app() is create_app.return_value
    assert setup_logging.call_args.kwargs['debug'] is debug
    assert ('sqlalchemy.engine' in setup_logging.call_args.kwargs['loggers']) is debug


def test_main_rejects_missing_static_dir(runner: CliRunner, mocker: MockerFixture,
                                         tmp_path: Path) -> None:
    run = mocker.patch('ultra_todo.web.main.uvicorn.run')
    result = runner.invoke(main, ['--static-dir', str(tmp_path / 'missing')])
    assert result.exit_code == 2
    assert 'does not exist' in result.output
    run.assert_not_called()
