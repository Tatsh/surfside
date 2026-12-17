"""Initial schema.

Revision ID: 0001
Revises:
Create Date: 2026-11-04 07:06:56.002596
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa
import sqlmodel.sql.sqltypes

revision = '0001'
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        'authchallenge', sa.Column('challenge', sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('id', sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column('kind', sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column('user_display_name', sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column('user_handle', sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=True),
        sa.Column('user_name', sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.PrimaryKeyConstraint('id'))
    op.create_table('event', sa.Column('actor', sqlmodel.sql.sqltypes.AutoString(), nullable=False),
                    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
                    sa.Column('id', sqlmodel.sql.sqltypes.AutoString(), nullable=False),
                    sa.Column('repo_full_name', sqlmodel.sql.sqltypes.AutoString(), nullable=False),
                    sa.Column('source', sqlmodel.sql.sqltypes.AutoString(), nullable=False),
                    sa.Column('summary', sqlmodel.sql.sqltypes.AutoString(), nullable=False),
                    sa.Column('type', sqlmodel.sql.sqltypes.AutoString(), nullable=False),
                    sa.Column('url', sqlmodel.sql.sqltypes.AutoString(), nullable=False),
                    sa.PrimaryKeyConstraint('id'))
    with op.batch_alter_table('event', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_event_created_at'), ['created_at'], unique=False)
        batch_op.create_index(batch_op.f('ix_event_repo_full_name'), ['repo_full_name'],
                              unique=False)

    op.create_table(
        'project', sa.Column('archived', sa.Boolean(), nullable=False),
        sa.Column('avatar_url', sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column('commits_since', sa.Integer(), nullable=True),
        sa.Column('coverage', sa.Float(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('default_branch', sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column('description', sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column('docs_url', sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column('failing_workflows', sa.JSON(), nullable=False),
        sa.Column('forks', sa.Integer(), nullable=False),
        sa.Column('full_name', sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column('gathered_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('has_man_page', sa.Boolean(), nullable=False),
        sa.Column('has_pages', sa.Boolean(), nullable=False),
        sa.Column('has_qa', sa.Boolean(), nullable=False),
        sa.Column('has_tags', sa.Boolean(), nullable=False),
        sa.Column('has_tests', sa.Boolean(), nullable=False),
        sa.Column('homepage', sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column('html_url', sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('is_python', sa.Boolean(), nullable=False),
        sa.Column('language', sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column('last_run_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('latest_release_date', sa.DateTime(timezone=True), nullable=True),
        sa.Column('latest_release_has_release', sa.Boolean(), nullable=False),
        sa.Column('latest_tag', sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column('license', sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column('name', sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column('open_issues', sa.Integer(), nullable=False),
        sa.Column('open_pull_requests', sa.Integer(), nullable=False),
        sa.Column('owner', sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column('pages_in_ci', sa.Boolean(), nullable=False),
        sa.Column('project_type', sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column('provider_type', sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column('pushed_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('qa_conclusion', sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column('refreshed_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('score', sa.Integer(), nullable=False),
        sa.Column('size', sa.Integer(), nullable=False),
        sa.Column('stars', sa.Integer(), nullable=False),
        sa.Column('stubs_only', sa.Boolean(), nullable=False),
        sa.Column('success_rate_30d', sa.Float(), nullable=True),
        sa.Column('tests_conclusion', sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column('topics', sa.JSON(), nullable=False),
        sa.Column('watchers', sa.Integer(), nullable=False),
        sa.Column('wiswa', sa.JSON(), nullable=False),
        sa.Column('wiswa_raw', sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.PrimaryKeyConstraint('id'))
    with op.batch_alter_table('project', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_project_full_name'), ['full_name'], unique=True)
        batch_op.create_index(batch_op.f('ix_project_name'), ['name'], unique=False)
        batch_op.create_index(batch_op.f('ix_project_pushed_at'), ['pushed_at'], unique=False)

    op.create_table('user', sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
                    sa.Column('display_name', sqlmodel.sql.sqltypes.AutoString(), nullable=False),
                    sa.Column('github_login', sqlmodel.sql.sqltypes.AutoString(), nullable=True),
                    sa.Column('github_scopes', sqlmodel.sql.sqltypes.AutoString(), nullable=False),
                    sa.Column('github_token', sqlmodel.sql.sqltypes.AutoString(), nullable=False),
                    sa.Column('handle', sqlmodel.sql.sqltypes.AutoString(), nullable=False),
                    sa.Column('id', sa.Integer(), nullable=False),
                    sa.Column('name', sqlmodel.sql.sqltypes.AutoString(), nullable=False),
                    sa.PrimaryKeyConstraint('id'))
    with op.batch_alter_table('user', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_user_github_login'), ['github_login'], unique=True)
        batch_op.create_index(batch_op.f('ix_user_handle'), ['handle'], unique=True)
        batch_op.create_index(batch_op.f('ix_user_name'), ['name'], unique=True)

    op.create_table('authsession',
                    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
                    sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
                    sa.Column('token_hash', sqlmodel.sql.sqltypes.AutoString(), nullable=False),
                    sa.Column('user_id', sa.Integer(), nullable=False),
                    sa.ForeignKeyConstraint(
                        ['user_id'],
                        ['user.id'],
                    ), sa.PrimaryKeyConstraint('token_hash'))
    with op.batch_alter_table('authsession', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_authsession_expires_at'), ['expires_at'], unique=False)
        batch_op.create_index(batch_op.f('ix_authsession_user_id'), ['user_id'], unique=False)

    op.create_table('credential', sa.Column('backed_up', sa.Boolean(), nullable=False),
                    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
                    sa.Column('id', sqlmodel.sql.sqltypes.AutoString(), nullable=False),
                    sa.Column('last_used_at', sa.DateTime(timezone=True), nullable=True),
                    sa.Column('public_key', sqlmodel.sql.sqltypes.AutoString(), nullable=False),
                    sa.Column('sign_count', sa.BigInteger(), nullable=False),
                    sa.Column('transports', sa.JSON(), nullable=False),
                    sa.Column('user_id', sa.Integer(), nullable=False),
                    sa.ForeignKeyConstraint(
                        ['user_id'],
                        ['user.id'],
                    ), sa.PrimaryKeyConstraint('id'))
    with op.batch_alter_table('credential', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_credential_user_id'), ['user_id'], unique=False)

    op.create_table('projectsnapshot',
                    sa.Column('captured_at', sa.DateTime(timezone=True), nullable=False),
                    sa.Column('commits_since', sa.Integer(), nullable=True),
                    sa.Column('coverage', sa.Float(), nullable=True),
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
                    ), sa.PrimaryKeyConstraint('id'))
    with op.batch_alter_table('projectsnapshot', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_projectsnapshot_captured_at'), ['captured_at'],
                              unique=False)
        batch_op.create_index(batch_op.f('ix_projectsnapshot_project_id'), ['project_id'],
                              unique=False)

    op.create_table('workflow',
                    sa.Column('html_url', sqlmodel.sql.sqltypes.AutoString(), nullable=False),
                    sa.Column('id', sa.BigInteger(), nullable=False),
                    sa.Column('name', sqlmodel.sql.sqltypes.AutoString(), nullable=False),
                    sa.Column('path', sqlmodel.sql.sqltypes.AutoString(), nullable=False),
                    sa.Column('project_id', sa.Integer(), nullable=False),
                    sa.Column('state', sqlmodel.sql.sqltypes.AutoString(), nullable=False),
                    sa.ForeignKeyConstraint(
                        ['project_id'],
                        ['project.id'],
                    ), sa.PrimaryKeyConstraint('id'))
    with op.batch_alter_table('workflow', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_workflow_project_id'), ['project_id'], unique=False)

    op.create_table('workflowrun',
                    sa.Column('actor', sqlmodel.sql.sqltypes.AutoString(), nullable=False),
                    sa.Column('branch', sqlmodel.sql.sqltypes.AutoString(), nullable=False),
                    sa.Column('commit_message', sqlmodel.sql.sqltypes.AutoString(), nullable=False),
                    sa.Column('conclusion', sqlmodel.sql.sqltypes.AutoString(), nullable=False),
                    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
                    sa.Column('event', sqlmodel.sql.sqltypes.AutoString(), nullable=False),
                    sa.Column('head_sha', sqlmodel.sql.sqltypes.AutoString(), nullable=False),
                    sa.Column('html_url', sqlmodel.sql.sqltypes.AutoString(), nullable=False),
                    sa.Column('id', sa.BigInteger(), nullable=False),
                    sa.Column('name', sqlmodel.sql.sqltypes.AutoString(), nullable=False),
                    sa.Column('project_id', sa.Integer(), nullable=False),
                    sa.Column('run_attempt', sa.Integer(), nullable=False),
                    sa.Column('run_number', sa.Integer(), nullable=False),
                    sa.Column('run_started_at', sa.DateTime(timezone=True), nullable=True),
                    sa.Column('status', sqlmodel.sql.sqltypes.AutoString(), nullable=False),
                    sa.Column('updated_at', sa.DateTime(timezone=True), nullable=True),
                    sa.Column('workflow_id', sa.BigInteger(), nullable=False),
                    sa.ForeignKeyConstraint(
                        ['project_id'],
                        ['project.id'],
                    ), sa.PrimaryKeyConstraint('id'))
    with op.batch_alter_table('workflowrun', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_workflowrun_created_at'), ['created_at'], unique=False)
        batch_op.create_index(batch_op.f('ix_workflowrun_project_id'), ['project_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_workflowrun_workflow_id'), ['workflow_id'],
                              unique=False)


def downgrade() -> None:
    with op.batch_alter_table('workflowrun', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_workflowrun_workflow_id'))
        batch_op.drop_index(batch_op.f('ix_workflowrun_project_id'))
        batch_op.drop_index(batch_op.f('ix_workflowrun_created_at'))

    op.drop_table('workflowrun')
    with op.batch_alter_table('workflow', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_workflow_project_id'))

    op.drop_table('workflow')
    with op.batch_alter_table('projectsnapshot', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_projectsnapshot_project_id'))
        batch_op.drop_index(batch_op.f('ix_projectsnapshot_captured_at'))

    op.drop_table('projectsnapshot')
    with op.batch_alter_table('credential', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_credential_user_id'))

    op.drop_table('credential')
    with op.batch_alter_table('authsession', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_authsession_user_id'))
        batch_op.drop_index(batch_op.f('ix_authsession_expires_at'))

    op.drop_table('authsession')
    with op.batch_alter_table('user', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_user_name'))
        batch_op.drop_index(batch_op.f('ix_user_handle'))
        batch_op.drop_index(batch_op.f('ix_user_github_login'))

    op.drop_table('user')
    with op.batch_alter_table('project', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_project_pushed_at'))
        batch_op.drop_index(batch_op.f('ix_project_name'))
        batch_op.drop_index(batch_op.f('ix_project_full_name'))

    op.drop_table('project')
    with op.batch_alter_table('event', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_event_repo_full_name'))
        batch_op.drop_index(batch_op.f('ix_event_created_at'))

    op.drop_table('event')
    op.drop_table('authchallenge')
