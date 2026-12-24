from __future__ import annotations

from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any
import asyncio
import sqlite3

from keyring.errors import NoKeyringError
from sqlalchemy import event, text
from sqlalchemy.exc import IntegrityError
import pytest

from surfside.web.db import Database, copy_database
from surfside.web.db_main import main
from surfside.web.models import Event, Project, Workflow

if TYPE_CHECKING:
    from pathlib import Path

    from click.testing import CliRunner
    from pytest_mock import MockerFixture

NOW = datetime(2026, 1, 2, 3, 4, 5, 678901, tzinfo=UTC)


async def _seed(path: Path) -> None:
    db = Database(f'sqlite+aiosqlite:///{path}')
    await db.upgrade()
    async with db.sessionmaker() as session:
        session.add(Project(full_name='Tatsh/demo', id=7, name='demo', pushed_at=NOW))
        session.add(Workflow(id=8, name='QA', path='qa.yml', project_id=7))
        session.add(Event(created_at=NOW, id='e1', type='WatchEvent'))
        await session.commit()
    await db.dispose()


def _write_config(tmp_path: Path) -> list[str]:
    path = tmp_path / 'config.toml'
    path.write_text(
        f"[tool.surfside]\ndatabase-url = 'sqlite+aiosqlite:///{tmp_path}/new.sqlite'\n")
    (tmp_path / 'secrets.toml').write_text("[tool.surfside]\ngithub-token = 'token'\n")
    return ['-c', str(path)]


def _query(path: Path, sql: str) -> list[Any]:
    connection = sqlite3.connect(path)
    rows = connection.execute(sql).fetchall()
    connection.close()
    return rows


def test_upgrade(runner: CliRunner, tmp_path: Path) -> None:
    result = runner.invoke(main, [*_write_config(tmp_path), 'upgrade'])
    assert result.exit_code == 0
    assert result.output == 'The database is up to date.\n'
    assert _query(tmp_path / 'new.sqlite', 'SELECT * FROM alembic_version') == [('0001',)]


def test_upgrade_reports_database_errors(runner: CliRunner, tmp_path: Path) -> None:
    (tmp_path / 'new.sqlite').mkdir()
    result = runner.invoke(main, [*_write_config(tmp_path), 'upgrade'])
    assert result.exit_code == 1
    assert 'unable to open database file' in result.output


def test_invalid_config(runner: CliRunner, tmp_path: Path) -> None:
    config = tmp_path / 'config.toml'
    config.write_text("[tool.surfside]\ndatabase_url = ''\n")
    result = runner.invoke(main, ['-c', str(config), 'upgrade'])
    assert result.exit_code == 1
    assert 'must use dashes' in result.output


def test_upgrade_reads_database_url_from_secrets(runner: CliRunner, tmp_path: Path) -> None:
    config = tmp_path / 'config.toml'
    config.write_text("[tool.surfside]\ndatabase-url = 'invalid'\n")
    (tmp_path / 'secrets.toml'
     ).write_text(f"[tool.surfside]\ndatabase-url = 'sqlite+aiosqlite:///{tmp_path}/new.sqlite'\n")
    result = runner.invoke(main, ['-c', str(config), 'upgrade'])
    assert result.exit_code == 0
    assert (tmp_path / 'new.sqlite').is_file()


@pytest.mark.parametrize('name', ['copy', 'upgrade'])
def test_command_help_with_invalid_config(runner: CliRunner, tmp_path: Path, name: str) -> None:
    config = tmp_path / 'config.toml'
    config.write_text("[tool.surfside]\ndatabase_url = ''\n")
    result = runner.invoke(main, ['-c', str(config), name, '--help'])
    assert result.exit_code == 0


def test_upgrade_does_not_need_a_github_token(runner: CliRunner, monkeypatch: pytest.MonkeyPatch,
                                              mocker: MockerFixture, tmp_path: Path) -> None:
    monkeypatch.setenv('GH_CONFIG_DIR', str(tmp_path))
    mocker.patch('keyring.get_password', side_effect=NoKeyringError)
    config = tmp_path / 'config.toml'
    config.write_text(
        f"[tool.surfside]\ndatabase-url = 'sqlite+aiosqlite:///{tmp_path}/new.sqlite'\n")
    result = runner.invoke(main, ['-c', str(config), 'upgrade'])
    assert result.exit_code == 0


def test_upgrade_reports_unknown_revision(runner: CliRunner, tmp_path: Path) -> None:
    connection = sqlite3.connect(tmp_path / 'new.sqlite')
    connection.execute('CREATE TABLE alembic_version (version_num VARCHAR(32) NOT NULL)')
    connection.execute("INSERT INTO alembic_version VALUES ('9999')")
    connection.commit()
    connection.close()
    result = runner.invoke(main, [*_write_config(tmp_path), 'upgrade'])
    assert result.exit_code == 1
    assert "Can't locate revision identified by '9999'" in result.output


def test_copy_from_default_file(runner: CliRunner, monkeypatch: pytest.MonkeyPatch,
                                tmp_path: Path) -> None:
    monkeypatch.setenv('XDG_DATA_HOME', str(tmp_path))
    source = tmp_path / 'surfside' / 'web.sqlite'
    source.parent.mkdir()
    asyncio.run(_seed(source))
    args = [*_write_config(tmp_path), 'copy']
    result = runner.invoke(main, args)
    assert result.exit_code == 0
    assert result.output == 'Copied 3 rows.\n'
    for table in ('event', 'project', 'workflow'):
        sql = f'SELECT * FROM {table}'  # ruff: ignore[suspicious-sql-string-construction]
        assert _query(tmp_path / 'new.sqlite', sql) == _query(source, sql)
    result = runner.invoke(main, args)
    assert result.exit_code == 1
    assert 'of the target database is not empty.' in result.output


@pytest.mark.parametrize(('source', 'message'),
                         [('missing.sqlite', 'does not exist.'),
                          ('new.sqlite', 'The source is the configured database.')])
def test_copy_rejects_source(runner: CliRunner, tmp_path: Path, source: str, message: str) -> None:
    result = runner.invoke(
        main,
        [*_write_config(tmp_path), 'copy', '--from', f'sqlite+aiosqlite:///{tmp_path / source}'])
    assert result.exit_code == 1
    assert message in result.output
    assert not (tmp_path / source).exists()


def test_copy_rejects_invalid_url(runner: CliRunner, tmp_path: Path) -> None:
    result = runner.invoke(main, [*_write_config(tmp_path), 'copy', '--from', 'invalid'])
    assert result.exit_code == 1
    assert 'Could not parse SQLAlchemy URL' in result.output


async def test_copy_rolls_back_on_failure(tmp_path: Path) -> None:
    await _seed(tmp_path / 'old.sqlite')
    source = Database(f'sqlite+aiosqlite:///{tmp_path}/old.sqlite')
    target = Database(f'sqlite+aiosqlite:///{tmp_path}/new.sqlite')
    await target.upgrade()
    async with target.engine.begin() as connection:
        await connection.execute(
            text('CREATE TRIGGER fail BEFORE INSERT ON project '
                 "BEGIN SELECT RAISE(ABORT, 'failed'); END"))
    with pytest.raises(IntegrityError, match='failed'):
        await copy_database(source, target)
    await source.dispose()
    await target.dispose()
    assert _query(tmp_path / 'new.sqlite', 'SELECT * FROM event') == []


async def test_copy_advances_postgresql_sequences(tmp_path: Path, mocker: MockerFixture) -> None:
    await _seed(tmp_path / 'old.sqlite')
    source = Database(f'sqlite+aiosqlite:///{tmp_path}/old.sqlite')
    target = Database(f'sqlite+aiosqlite:///{tmp_path}/new.sqlite')
    await target.upgrade()
    await target.dispose()
    calls: list[tuple[str, int | None]] = []

    def add_functions(connection: Any, _: Any) -> None:
        connection.create_function('pg_get_serial_sequence', 2, '{}.{}'.format)
        connection.create_function('setval', 2, lambda *args: calls.append(args))

    event.listen(target.engine.sync_engine, 'connect', add_functions)
    mocker.patch.object(target.engine.dialect, 'name', 'postgresql')
    await copy_database(source, target)
    await source.dispose()
    await target.dispose()
    assert ('project.id', 7) in calls
    assert ('user.id', None) in calls


def test_upgrade_reports_unreadable_secrets(runner: CliRunner, mocker: MockerFixture,
                                            tmp_path: Path) -> None:
    (tmp_path / 'secrets.toml').touch()
    mocker.patch('pathlib.Path.read_text', side_effect=PermissionError('denied'))
    result = runner.invoke(main, ['-c', str(tmp_path / 'config.toml'), 'upgrade'])
    assert result.exit_code == 1
    assert result.output == 'Error: denied\n'
