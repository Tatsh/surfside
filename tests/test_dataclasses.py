"""Tests for ultra_todo.dataclasses."""
from __future__ import annotations

from typing import TYPE_CHECKING

from conftest import make_repo
from ultra_todo.dataclasses import Project, UltraTodoConfig

if TYPE_CHECKING:
    from ultra_todo.typing import Repo


class TestProjectProperties:
    def test_last_updated(self, project: Project) -> None:
        assert project.last_updated == '2025-01-01T00:00:00Z'

    def test_default_branch(self, project: Project) -> None:
        assert project.default_branch == 'master'

    def test_open_issues_with_issues_enabled(self, project: Project) -> None:
        assert project.open_issues == 3

    def test_open_issues_with_issues_disabled(self, config: UltraTodoConfig) -> None:
        repo = make_repo(has_issues=False)
        project = Project(config=config, name='test-repo', repo=repo)
        assert project.open_issues == 0

    def test_has_pages(self, project: Project) -> None:
        assert project.has_pages is False

    def test_has_issues(self, project: Project) -> None:
        assert project.has_issues is True

    def test_size(self, project: Project) -> None:
        assert project.size == 1024

    def test_stars(self, project: Project) -> None:
        assert project.stars == 10

    def test_forks(self, project: Project) -> None:
        assert project.forks == 2

    def test_watchers(self, project: Project) -> None:
        assert project.watchers == 10

    def test_license(self, project: Project) -> None:
        assert project.license == 'MIT'

    def test_license_none(self, config: UltraTodoConfig) -> None:
        repo = make_repo(license=None)
        project = Project(config=config, name='test-repo', repo=repo)
        assert project.license == 'unknown'

    def test_tags_url(self, project: Project) -> None:
        assert 'tags' in project.tags_url

    def test_contents_url(self, project: Project) -> None:
        assert '{+path}' not in project.contents_url

    def test_html_url(self, project: Project) -> None:
        assert project.html_url == 'https://github.com/Tatsh/test-repo'

    def test_owner_login(self, project: Project) -> None:
        assert project.owner_login == 'Tatsh'

    def test_type(self, project: Project) -> None:
        assert project.type == 'python'

    def test_provider_type(self, project: Project) -> None:
        assert project.provider_type == 'github'

    def test_provider_type_gitlab(self, config: UltraTodoConfig) -> None:
        repo = make_repo(provider_type='gitlab')
        project = Project(config=config, name='test-repo', repo=repo)
        assert project.provider_type == 'gitlab'

    def test_hash(self, project: Project) -> None:
        assert hash(project) == hash('https://github.com/Tatsh/test-repo')


class TestCoveredPercent:
    def test_with_coveralls_data(self, config: UltraTodoConfig, repo: Repo) -> None:
        project = Project(config=config,
                          name='test-repo',
                          repo=repo,
                          coveralls={'covered_percent': 85})
        assert project.covered_percent == 85

    def test_without_coveralls_data(self, project: Project) -> None:
        assert project.covered_percent is None

    def test_coveralls_missing_key(self, config: UltraTodoConfig, repo: Repo) -> None:
        project = Project(config=config, name='test-repo', repo=repo, coveralls={})
        assert project.covered_percent is None


class TestQaBadge:
    def test_no_qa_yml(self, project: Project) -> None:
        assert project.qa_badge_uri == ''
        assert project.qa_badge_markdown == ''

    def test_with_qa_yml(self, config: UltraTodoConfig, repo: Repo) -> None:
        project = Project(config=config, name='test-repo', repo=repo, has_qa_yml=True)
        assert 'qa.yml/badge.svg' in project.qa_badge_uri
        assert '[![QA]' in project.qa_badge_markdown


class TestTestsBadge:
    def test_no_tests_in_ci(self, project: Project) -> None:
        assert project.tests_badge_markdown == ''

    def test_with_tests_in_ci(self, config: UltraTodoConfig, repo: Repo) -> None:
        project = Project(config=config, name='test-repo', repo=repo, tests_in_ci=True)
        assert '[![Tests]' in project.tests_badge_markdown

    def test_tests_exception(self, config: UltraTodoConfig, repo: Repo) -> None:
        config.tests_exceptions = {'test-repo'}
        project = Project(config=config, name='test-repo', repo=repo, tests_in_ci=True)
        assert project.tests_badge_markdown == 'n/a'

    def test_stubs_only(self, config: UltraTodoConfig) -> None:
        repo = make_repo(name='my-stubs', project_type='python')
        project = Project(config=config, name='my-stubs', repo=repo, tests_in_ci=True)
        assert project.tests_badge_markdown == 'n/a'

    def test_tests_badge_uri_exception(self, config: UltraTodoConfig, repo: Repo) -> None:
        config.tests_exceptions = {'test-repo'}
        project = Project(config=config, name='test-repo', repo=repo)
        assert project.tests_badge_uri == ''

    def test_tests_badge_uri_stubs(self, config: UltraTodoConfig) -> None:
        repo = make_repo(name='my-stubs', project_type='python')
        project = Project(config=config, name='my-stubs', repo=repo)
        assert project.tests_badge_uri == ''


class TestScore:
    def test_minimal_score(self, project: Project) -> None:
        assert project.score == 4 + 1  # covered_percent default 0 + 4, license known

    def test_full_score(self, config: UltraTodoConfig, repo: Repo) -> None:
        project = Project(config=config,
                          name='test-repo',
                          repo=repo,
                          has_qa_yml=True,
                          has_tags=True,
                          tests_in_ci=True,
                          coveralls={'covered_percent': 90},
                          has_man_page=True,
                          is_python=True,
                          rtd={'last_build': {}})
        assert project.score == 7 + 6 + 5 + (4 + 90) + 3 + 2 + 1


class TestCoverageBadge:
    def test_no_coveralls(self, project: Project) -> None:
        assert project.coverage_badge_markdown == ''

    def test_with_coveralls(self, config: UltraTodoConfig, repo: Repo) -> None:
        project = Project(config=config,
                          name='test-repo',
                          repo=repo,
                          coveralls={'covered_percent': 80})
        assert '[![Coverage Status]' in project.coverage_badge_markdown

    def test_tests_exception(self, config: UltraTodoConfig, repo: Repo) -> None:
        config.tests_exceptions = {'test-repo'}
        project = Project(config=config,
                          name='test-repo',
                          repo=repo,
                          coveralls={'covered_percent': 80})
        assert project.coverage_badge_markdown == 'n/a'

    def test_coverage_exception(self, config: UltraTodoConfig, repo: Repo) -> None:
        config.coverage_exceptions = {'test-repo'}
        project = Project(config=config,
                          name='test-repo',
                          repo=repo,
                          coveralls={'covered_percent': 80})
        assert project.coverage_badge_markdown == 'n/a'

    def test_stubs_only(self, config: UltraTodoConfig) -> None:
        repo = make_repo(name='my-stubs', project_type='python')
        project = Project(config=config,
                          name='my-stubs',
                          repo=repo,
                          coveralls={'covered_percent': 80})
        assert project.coverage_badge_markdown == 'n/a'


class TestRtdBadge:
    def test_python_project(self, config: UltraTodoConfig, repo: Repo) -> None:
        project = Project(config=config, name='test-repo', repo=repo, is_python=True)
        assert 'readthedocs.org' in project.rtd_badge_markdown

    def test_python_with_rtd_mapping(self, config: UltraTodoConfig, repo: Repo) -> None:
        config.rtd_mapping = {'test-repo': 'custom-name'}
        project = Project(config=config, name='test-repo', repo=repo, is_python=True)
        assert 'custom-name' in project.rtd_badge_markdown

    def test_non_python_project(self, config: UltraTodoConfig) -> None:
        repo = make_repo(project_type='typescript')
        project = Project(config=config, name='test-repo', repo=repo, is_python=False)
        assert 'pages-build-deployment' in project.rtd_badge_markdown

    def test_stubs_project(self, config: UltraTodoConfig) -> None:
        repo = make_repo(name='my-stubs', project_type='python')
        project = Project(config=config, name='my-stubs', repo=repo, is_python=True)
        assert 'pages-build-deployment' in project.rtd_badge_markdown
