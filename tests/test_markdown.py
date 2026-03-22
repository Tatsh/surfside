"""Tests for ultra_todo.markdown."""
from __future__ import annotations

from conftest import make_repo
from ultra_todo.dataclasses import Project, UltraTodoConfig
from ultra_todo.markdown import (
    check_or_x,
    generate_markdown_table,
    github_pages_status_markdown,
    markdown_or_x,
)
import pytest


class TestCheckOrX:
    @staticmethod
    @pytest.mark.parametrize(
        ('value', 'expected'),
        [
            (True, ':white_check_mark:'),
            (False, ':x:'),
        ],
    )
    def test_basic(value: bool, expected: str) -> None:  # noqa: FBT001
        assert check_or_x(value) == expected

    @staticmethod
    def test_na_exceptions() -> None:
        assert check_or_x(True, 'my-repo', {'my-repo'}) == 'n/a'  # noqa: FBT003

    @staticmethod
    def test_na_exceptions_not_in_set() -> None:
        assert check_or_x(True, 'other-repo', {'my-repo'}) == ':white_check_mark:'  # noqa: FBT003

    @staticmethod
    def test_no_repo_name_ignores_exceptions() -> None:
        assert check_or_x(False, na_exceptions={'my-repo'}) == ':x:'  # noqa: FBT003


class TestMarkdownOrX:
    @staticmethod
    def test_truthy_returns_string() -> None:
        assert markdown_or_x('badge-text', True) == 'badge-text'  # noqa: FBT003

    @staticmethod
    def test_falsy_returns_x() -> None:
        assert markdown_or_x('badge-text', False) == ':x:'  # noqa: FBT003

    @staticmethod
    def test_empty_string_returns_x() -> None:
        assert markdown_or_x('badge-text', '') == ':x:'


class TestGenerateMarkdownTable:
    @staticmethod
    def test_simple_table() -> None:
        rows = [('A', 'B'), ('1', '2'), ('3', '4')]
        result = generate_markdown_table(rows)
        lines = result.split('\n')
        assert lines[0] == '|A|B|'
        assert lines[1] == '|---|---|'
        assert lines[2] == '|1|2|'
        assert lines[3] == '|3|4|'

    @staticmethod
    def test_single_row() -> None:
        rows = [('Header',)]
        result = generate_markdown_table(rows)
        assert '|Header|' in result
        assert '|---|' in result


class TestGithubPagesStatusMarkdown:
    @staticmethod
    def test_legacy_pages(config: UltraTodoConfig) -> None:
        repo = make_repo(name='my-proj')
        project = Project(config=config, name='my-proj', repo=repo, legacy_pages=True)
        result = github_pages_status_markdown(project)
        assert 'my-proj' in result
        assert 'pages-build-deployment' in result

    @staticmethod
    def test_pages_in_ci(config: UltraTodoConfig) -> None:
        repo = make_repo(name='my-proj')
        project = Project(config=config, name='my-proj', repo=repo, pages_in_ci=True)
        result = github_pages_status_markdown(project)
        assert 'pages.yml' in result
        assert 'my-proj' in result

    @staticmethod
    def test_no_pages(config: UltraTodoConfig) -> None:
        repo = make_repo(name='my-proj')
        project = Project(config=config, name='my-proj', repo=repo)
        assert github_pages_status_markdown(project) == ':x:'

    @staticmethod
    def test_gitlab_with_pages_in_ci(config: UltraTodoConfig) -> None:
        repo = make_repo(name='my-proj',
                         provider_type='gitlab',
                         html_url='https://gitlab.com/user/my-proj',
                         default_branch='main')
        project = Project(config=config, name='my-proj', repo=repo, pages_in_ci=True)
        result = github_pages_status_markdown(project)
        assert 'pipeline.svg' in result
        assert '/-/pages' in result

    @staticmethod
    def test_gitlab_with_has_pages(config: UltraTodoConfig) -> None:
        repo = make_repo(name='my-proj',
                         provider_type='gitlab',
                         html_url='https://gitlab.com/user/my-proj',
                         default_branch='main',
                         has_pages=True)
        project = Project(config=config, name='my-proj', repo=repo)
        result = github_pages_status_markdown(project)
        assert 'pipeline.svg' in result
        assert '/-/pages' in result

    @staticmethod
    def test_gitlab_no_pages(config: UltraTodoConfig) -> None:
        repo = make_repo(name='my-proj',
                         provider_type='gitlab',
                         html_url='https://gitlab.com/user/my-proj',
                         default_branch='main')
        project = Project(config=config, name='my-proj', repo=repo)
        assert github_pages_status_markdown(project) == ':x:'
