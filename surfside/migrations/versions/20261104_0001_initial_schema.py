"""Initial schema.

Revision ID: 0001
Revises:
Create Date: 2026-11-04 07:06:56.002596
"""
from __future__ import annotations

from typing import Any

from alembic import op
from sqlalchemy.dialects import mysql
import sqlalchemy as sa

revision = '0001'
down_revision = None
branch_labels = None
depends_on = None

# MySQL and MariaDB require a length for VARCHAR, limit the size of an index, discard fractional
# seconds by default, and store FLOAT in single precision.
_CREDENTIAL_ID = sa.String().with_variant(
    mysql.VARCHAR(1364, charset='ascii', collation='ascii_bin'), 'mysql', 'mariadb')
_DATE_TIME = sa.DateTime(timezone=True).with_variant(mysql.DATETIME(fsp=6), 'mysql', 'mariadb')
_DOUBLE = sa.Float().with_variant(mysql.DOUBLE(), 'mysql', 'mariadb')
_KEY = sa.String().with_variant(sa.String(255), 'mysql', 'mariadb')
_TEXT = sa.String().with_variant(mysql.MEDIUMTEXT(), 'mysql', 'mariadb')
# The default collations of MySQL and MariaDB compare strings without regard to case.
_TABLE_OPTIONS: dict[str, Any] = {
    f'{dialect}_{option}': value
    for dialect in ('mysql', 'mariadb')
    for option, value in (('charset', 'utf8mb4'), ('collate', 'utf8mb4_bin'))
}


def upgrade() -> None:
    op.create_table('authchallenge', sa.Column('challenge', _TEXT, nullable=False),
                    sa.Column('expires_at', _DATE_TIME, nullable=False),
                    sa.Column('id', _KEY, nullable=False), sa.Column('kind', _TEXT, nullable=False),
                    sa.Column('user_display_name', _TEXT, nullable=False),
                    sa.Column('user_handle', _TEXT, nullable=False),
                    sa.Column('user_id', sa.Integer(), nullable=True),
                    sa.Column('user_name', _TEXT, nullable=False), sa.PrimaryKeyConstraint('id'),
                    **_TABLE_OPTIONS)
    op.create_table('event', sa.Column('actor', _TEXT, nullable=False),
                    sa.Column('created_at', _DATE_TIME, nullable=False),
                    sa.Column('id', _KEY, nullable=False),
                    sa.Column('repo_full_name', _KEY, nullable=False),
                    sa.Column('source', _TEXT, nullable=False),
                    sa.Column('summary', _TEXT, nullable=False),
                    sa.Column('type', _TEXT, nullable=False), sa.Column('url',
                                                                        _TEXT,
                                                                        nullable=False),
                    sa.PrimaryKeyConstraint('id'), **_TABLE_OPTIONS)
    with op.batch_alter_table('event', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_event_created_at'), ['created_at'], unique=False)
        batch_op.create_index(batch_op.f('ix_event_repo_full_name'), ['repo_full_name'],
                              unique=False)

    op.create_table('project', sa.Column('archived', sa.Boolean(), nullable=False),
                    sa.Column('avatar_url', _TEXT, nullable=False),
                    sa.Column('commits_since', sa.Integer(), nullable=True),
                    sa.Column('coverage', _DOUBLE, nullable=True),
                    sa.Column('created_at', _DATE_TIME, nullable=True),
                    sa.Column('default_branch', _TEXT, nullable=False),
                    sa.Column('description', _TEXT, nullable=False),
                    sa.Column('docs_url', _TEXT, nullable=False),
                    sa.Column('failing_workflows', sa.JSON(), nullable=False),
                    sa.Column('forks', sa.Integer(), nullable=False),
                    sa.Column('full_name', _KEY, nullable=False),
                    sa.Column('gathered_at', _DATE_TIME, nullable=True),
                    sa.Column('has_man_page', sa.Boolean(), nullable=False),
                    sa.Column('has_pages', sa.Boolean(), nullable=False),
                    sa.Column('has_qa', sa.Boolean(), nullable=False),
                    sa.Column('has_tags', sa.Boolean(), nullable=False),
                    sa.Column('has_tests', sa.Boolean(), nullable=False),
                    sa.Column('homepage', _TEXT, nullable=False),
                    sa.Column('html_url', _TEXT, nullable=False),
                    sa.Column('id', sa.Integer(), nullable=False),
                    sa.Column('is_python', sa.Boolean(), nullable=False),
                    sa.Column('language', _TEXT, nullable=False),
                    sa.Column('last_run_at', _DATE_TIME, nullable=True),
                    sa.Column('latest_release_date', _DATE_TIME, nullable=True),
                    sa.Column('latest_release_has_release', sa.Boolean(), nullable=False),
                    sa.Column('latest_tag', _TEXT, nullable=False),
                    sa.Column('license', _TEXT, nullable=False),
                    sa.Column('name', _KEY, nullable=False),
                    sa.Column('open_issues', sa.Integer(), nullable=False),
                    sa.Column('open_pull_requests', sa.Integer(), nullable=False),
                    sa.Column('owner', _TEXT, nullable=False),
                    sa.Column('pages_in_ci', sa.Boolean(), nullable=False),
                    sa.Column('project_type', _TEXT, nullable=False),
                    sa.Column('provider_type', _TEXT, nullable=False),
                    sa.Column('pushed_at', _DATE_TIME, nullable=True),
                    sa.Column('qa_conclusion', _TEXT, nullable=False),
                    sa.Column('refreshed_at', _DATE_TIME, nullable=False),
                    sa.Column('score', sa.Integer(), nullable=False),
                    sa.Column('size', sa.Integer(), nullable=False),
                    sa.Column('stars', sa.Integer(), nullable=False),
                    sa.Column('stubs_only', sa.Boolean(), nullable=False),
                    sa.Column('success_rate_30d', _DOUBLE, nullable=True),
                    sa.Column('tests_conclusion', _TEXT, nullable=False),
                    sa.Column('topics', sa.JSON(), nullable=False),
                    sa.Column('watchers', sa.Integer(), nullable=False),
                    sa.Column('wiswa', sa.JSON(), nullable=False),
                    sa.Column('wiswa_raw', _TEXT, nullable=False), sa.PrimaryKeyConstraint('id'),
                    **_TABLE_OPTIONS)
    with op.batch_alter_table('project', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_project_full_name'), ['full_name'], unique=True)
        batch_op.create_index(batch_op.f('ix_project_name'), ['name'], unique=False)
        batch_op.create_index(batch_op.f('ix_project_pushed_at'), ['pushed_at'], unique=False)

    op.create_table('user', sa.Column('created_at', _DATE_TIME, nullable=False),
                    sa.Column('display_name', _TEXT, nullable=False),
                    sa.Column('github_login', _KEY, nullable=True),
                    sa.Column('github_scopes', _TEXT, nullable=False),
                    sa.Column('github_token', _TEXT, nullable=False),
                    sa.Column('handle', _KEY, nullable=False),
                    sa.Column('id', sa.Integer(), nullable=False),
                    sa.Column('name', _KEY, nullable=False), sa.PrimaryKeyConstraint('id'),
                    **_TABLE_OPTIONS)
    with op.batch_alter_table('user', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_user_github_login'), ['github_login'], unique=True)
        batch_op.create_index(batch_op.f('ix_user_handle'), ['handle'], unique=True)
        batch_op.create_index(batch_op.f('ix_user_name'), ['name'], unique=True)

    op.create_table('authsession', sa.Column('created_at', _DATE_TIME, nullable=False),
                    sa.Column('expires_at', _DATE_TIME, nullable=False),
                    sa.Column('token_hash', _KEY, nullable=False),
                    sa.Column('user_id', sa.Integer(), nullable=False),
                    sa.ForeignKeyConstraint(
                        ['user_id'],
                        ['user.id'],
                    ), sa.PrimaryKeyConstraint('token_hash'), **_TABLE_OPTIONS)
    with op.batch_alter_table('authsession', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_authsession_expires_at'), ['expires_at'], unique=False)
        batch_op.create_index(batch_op.f('ix_authsession_user_id'), ['user_id'], unique=False)

    op.create_table('credential', sa.Column('backed_up', sa.Boolean(), nullable=False),
                    sa.Column('created_at', _DATE_TIME, nullable=False),
                    sa.Column('id', _CREDENTIAL_ID, nullable=False),
                    sa.Column('last_used_at', _DATE_TIME, nullable=True),
                    sa.Column('public_key', _TEXT, nullable=False),
                    sa.Column('sign_count', sa.BigInteger(), nullable=False),
                    sa.Column('transports', sa.JSON(), nullable=False),
                    sa.Column('user_id', sa.Integer(), nullable=False),
                    sa.ForeignKeyConstraint(
                        ['user_id'],
                        ['user.id'],
                    ), sa.PrimaryKeyConstraint('id'), **_TABLE_OPTIONS)
    with op.batch_alter_table('credential', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_credential_user_id'), ['user_id'], unique=False)

    op.create_table('projectsnapshot', sa.Column('captured_at', _DATE_TIME, nullable=False),
                    sa.Column('commits_since', sa.Integer(), nullable=True),
                    sa.Column('coverage', _DOUBLE, nullable=True),
                    sa.Column('forks', sa.Integer(), nullable=False),
                    sa.Column('id', sa.Integer(), nullable=False),
                    sa.Column('open_issues', sa.Integer(), nullable=False),
                    sa.Column('open_pull_requests', sa.Integer(), nullable=False),
                    sa.Column('project_id', sa.Integer(), nullable=False),
                    sa.Column('score', sa.Integer(), nullable=False),
                    sa.Column('stars', sa.Integer(), nullable=False),
                    sa.Column('watchers', sa.Integer(), nullable=False),
                    sa.ForeignKeyConstraint(
                        ['project_id'],
                        ['project.id'],
                    ), sa.PrimaryKeyConstraint('id'), **_TABLE_OPTIONS)
    with op.batch_alter_table('projectsnapshot', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_projectsnapshot_captured_at'), ['captured_at'],
                              unique=False)
        batch_op.create_index(batch_op.f('ix_projectsnapshot_project_id'), ['project_id'],
                              unique=False)

    op.create_table('workflow', sa.Column('html_url', _TEXT, nullable=False),
                    sa.Column('id', sa.BigInteger(), nullable=False),
                    sa.Column('name', _TEXT, nullable=False),
                    sa.Column('path', _TEXT, nullable=False),
                    sa.Column('project_id', sa.Integer(), nullable=False),
                    sa.Column('state', _TEXT, nullable=False),
                    sa.ForeignKeyConstraint(
                        ['project_id'],
                        ['project.id'],
                    ), sa.PrimaryKeyConstraint('id'), **_TABLE_OPTIONS)
    with op.batch_alter_table('workflow', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_workflow_project_id'), ['project_id'], unique=False)

    op.create_table('workflowrun', sa.Column('actor', _TEXT, nullable=False),
                    sa.Column('branch', _TEXT, nullable=False),
                    sa.Column('commit_message', _TEXT, nullable=False),
                    sa.Column('conclusion', _TEXT, nullable=False),
                    sa.Column('created_at', _DATE_TIME, nullable=False),
                    sa.Column('event', _TEXT, nullable=False),
                    sa.Column('head_sha', _TEXT, nullable=False),
                    sa.Column('html_url', _TEXT, nullable=False),
                    sa.Column('id', sa.BigInteger(), nullable=False),
                    sa.Column('name', _TEXT, nullable=False),
                    sa.Column('project_id', sa.Integer(), nullable=False),
                    sa.Column('run_attempt', sa.Integer(), nullable=False),
                    sa.Column('run_number', sa.Integer(), nullable=False),
                    sa.Column('run_started_at', _DATE_TIME, nullable=True),
                    sa.Column('status', _TEXT, nullable=False),
                    sa.Column('updated_at', _DATE_TIME, nullable=True),
                    sa.Column('workflow_id', sa.BigInteger(), nullable=False),
                    sa.ForeignKeyConstraint(
                        ['project_id'],
                        ['project.id'],
                    ), sa.PrimaryKeyConstraint('id'), **_TABLE_OPTIONS)
    with op.batch_alter_table('workflowrun', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_workflowrun_created_at'), ['created_at'], unique=False)
        batch_op.create_index(batch_op.f('ix_workflowrun_project_id'), ['project_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_workflowrun_workflow_id'), ['workflow_id'],
                              unique=False)


def downgrade() -> None:
    op.drop_table('workflowrun')
    op.drop_table('workflow')
    op.drop_table('projectsnapshot')
    op.drop_table('credential')
    op.drop_table('authsession')
    op.drop_table('user')
    op.drop_table('project')
    op.drop_table('event')
    op.drop_table('authchallenge')
