from __future__ import annotations

from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path
from typing import TYPE_CHECKING
import argparse
import io
import sqlite3

from alembic import command
from alembic.script import ScriptDirectory
from sqlalchemy import BigInteger, text
from sqlmodel import SQLModel
import pytest

from surfside import migrations
from surfside.web.db import SQLITE_BUSY_TIMEOUT_MS, Database, alembic_config
from surfside.web.models import Event, Project, ProjectSnapshot

if TYPE_CHECKING:
    from pytest_mock import MockerFixture

TABLES = [
    'alembic_version', 'authchallenge', 'authsession', 'credential', 'event', 'project',
    'projectsnapshot', 'user', 'workflow', 'workflowrun'
]


def table_names(path: Path) -> list[str]:
    with sqlite3.connect(path) as connection:
        rows = connection.execute("SELECT name FROM sqlite_master WHERE type = 'table'").fetchall()
    connection.close()
    return sorted(name for (name,) in rows)


def test_alembic_config_points_at_bundled_migrations() -> None:
    config = alembic_config('postgresql+asyncpg://user:p%40ss@host/db')
    assert config.get_main_option('sqlalchemy.url') == 'postgresql+asyncpg://user:p%40ss@host/db'
    script = ScriptDirectory.from_config(config)
    assert Path(script.dir) == Path(migrations.__file__).parent
    assert script.get_current_head() == '0001'


async def test_database_upgrade_uses_shared_connection(tmp_path: Path) -> None:
    path = tmp_path / 'shared.sqlite'
    db = Database(f'sqlite+aiosqlite:///{path}')
    await db.upgrade()
    await db.dispose()
    assert table_names(path) == TABLES


def test_migrations_upgrade_and_downgrade(tmp_path: Path) -> None:
    path = tmp_path / 'standalone.sqlite'
    config = alembic_config(f'sqlite+aiosqlite:///{path}')
    command.upgrade(config, 'head')
    assert table_names(path) == TABLES
    command.downgrade(config, 'base')
    assert table_names(path) == ['alembic_version']


def test_migrations_use_x_argument_url(tmp_path: Path) -> None:
    path = tmp_path / 'x.sqlite'
    config = alembic_config('')
    config.cmd_opts = argparse.Namespace(x=[f'database_url=sqlite+aiosqlite:///{path}'])
    command.upgrade(config, 'head')
    assert table_names(path) == TABLES


@pytest.mark.parametrize('driver', ['mariadb+aiomysql', 'mysql+aiomysql', 'postgresql+asyncpg'])
def test_migrations_compile_for_server_databases(driver: str) -> None:
    config = alembic_config(f'{driver}://')
    config.output_buffer = io.StringIO()
    command.upgrade(config, 'head', sql=True)
    command.downgrade(config, '0001:base', sql=True)
    sql = config.output_buffer.getvalue()
    assert 'CREATE TABLE workflowrun' in sql
    assert 'DROP TABLE event' in sql
    if 'aiomysql' in driver:
        assert 'coverage DOUBLE' in sql
        assert 'created_at DATETIME(6)' in sql
        assert 'description MEDIUMTEXT' in sql
        assert sql.count('COLLATE utf8mb4_bin') == len(TABLES) - 1


def test_migrations_offline_sql(tmp_path: Path) -> None:
    config = alembic_config(f'sqlite+aiosqlite:///{tmp_path / "offline.sqlite"}')
    config.output_buffer = io.StringIO()
    command.upgrade(config, 'head', sql=True)
    sql = config.output_buffer.getvalue()
    assert 'CREATE TABLE project' in sql
    assert "INSERT INTO alembic_version (version_num) VALUES ('0001')" in sql
    assert not (tmp_path / 'offline.sqlite').exists()


async def test_utc_datetime_round_trip(tmp_path: Path) -> None:
    db = Database(f'sqlite+aiosqlite:///{tmp_path / "models.sqlite"}')
    await db.upgrade()
    naive_time = datetime(2026, 1, 1, 12)  # ruff: ignore[call-datetime-without-tzinfo]
    aware_time = datetime(2026, 1, 1, 14, tzinfo=timezone(timedelta(hours=2)))
    async with db.sessionmaker() as session:
        session.add_all(
            (Event(created_at=naive_time, id='naive'), Event(
                created_at=aware_time, id='aware'), Project(full_name='Tatsh/demo', name='demo')))
        await session.commit()
    async with db.engine.connect() as connection:
        rows = (await connection.execute(text('SELECT id, created_at FROM event'))).all()
    raw = {str(id_): str(created_at) for id_, created_at in rows}
    async with db.sessionmaker() as session:
        naive = await session.get(Event, 'naive')
        aware = await session.get(Event, 'aware')
        project = await session.get(Project, 1)
    await db.dispose()
    assert raw['naive'] == raw['aware']
    assert naive is not None
    assert aware is not None
    assert project is not None
    assert naive.created_at == datetime(2026, 1, 1, 12, tzinfo=UTC)
    assert naive.created_at.tzinfo is UTC
    assert aware.created_at == datetime(2026, 1, 1, 12, tzinfo=UTC)
    assert project.created_at is None


async def test_sqlite_connections_use_wal_and_busy_timeout(tmp_path: Path) -> None:
    db = Database(f'sqlite+aiosqlite:///{tmp_path / "wal.sqlite"}')
    async with db.engine.connect() as connection:
        journal_mode = (await connection.execute(text('PRAGMA journal_mode'))).scalar()
        busy_timeout = (await connection.execute(text('PRAGMA busy_timeout'))).scalar()
    await db.dispose()
    assert journal_mode == 'wal'
    assert busy_timeout == SQLITE_BUSY_TIMEOUT_MS


async def test_percentages_keep_their_fractions(tmp_path: Path) -> None:
    db = Database(f'sqlite+aiosqlite:///{tmp_path / "floats.sqlite"}')
    await db.upgrade()
    async with db.sessionmaker() as session:
        session.add(
            Project(coverage=92.73214285714286,
                    full_name='Tatsh/demo',
                    id=1,
                    name='demo',
                    success_rate_30d=0.875))
        session.add(ProjectSnapshot(coverage=92.73214285714286, project_id=1))
        await session.commit()
    async with db.engine.connect() as connection:
        project = (await connection.execute(
            text('SELECT coverage, success_rate_30d FROM project'))).one()
        snapshot = (await connection.execute(text('SELECT coverage FROM projectsnapshot'))).one()
    await db.dispose()
    assert tuple(project) == (92.73214285714286, 0.875)
    assert tuple(snapshot) == (92.73214285714286,)


@pytest.mark.parametrize(('table', 'column'), [('credential', 'sign_count'), ('workflow', 'id'),
                                               ('workflowrun', 'id'),
                                               ('workflowrun', 'workflow_id')])
def test_values_above_32_bits_use_big_integers(tmp_path: Path, table: str, column: str) -> None:
    path = tmp_path / 'types.sqlite'
    command.upgrade(alembic_config(f'sqlite+aiosqlite:///{path}'), 'head')
    with sqlite3.connect(path) as connection:
        types = {row[1]: row[2] for row in connection.execute(f'PRAGMA table_info({table})')}
    connection.close()
    assert types[column] == 'BIGINT'
    assert isinstance(SQLModel.metadata.tables[table].c[column].type, BigInteger)


def test_other_databases_are_not_configured_for_sqlite(mocker: MockerFixture) -> None:
    engine = mocker.patch('surfside.web.db.create_async_engine').return_value
    engine.dialect.name = 'postgresql'
    listen = mocker.patch('surfside.web.db.event.listen')
    Database('postgresql+asyncpg://localhost/db')
    listen.assert_not_called()
