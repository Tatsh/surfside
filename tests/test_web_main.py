from __future__ import annotations

from typing import TYPE_CHECKING
import os

from ultra_todo.web.main import main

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
    run.assert_called_once_with('ultra_todo.web.app:create_app',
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
    setup_logging.assert_called_once_with(debug=True, loggers={'ultra_todo': {}, 'uvicorn': {}})
    run.assert_called_once_with('ultra_todo.web.app:create_app',
                                factory=True,
                                host='192.0.2.1',
                                log_config=None,
                                port=9000,
                                reload=True,
                                timeout_graceful_shutdown=10)
    assert os.environ['ULTRA_TODO_STATIC_DIR'] == str(tmp_path)


def test_main_rejects_missing_static_dir(runner: CliRunner, mocker: MockerFixture,
                                         tmp_path: Path) -> None:
    run = mocker.patch('ultra_todo.web.main.uvicorn.run')
    result = runner.invoke(main, ['--static-dir', str(tmp_path / 'missing')])
    assert result.exit_code == 2
    assert 'does not exist' in result.output
    run.assert_not_called()
