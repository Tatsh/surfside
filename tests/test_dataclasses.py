"""Tests for ultra_todo.dataclasses."""

from __future__ import annotations

from typing import TYPE_CHECKING

from conftest import make_repo
from ultra_todo.dataclasses import Project, UltraTodoConfig

if TYPE_CHECKING:
    from ultra_todo.typing import Repo


class TestProjectProperties:
    @staticmethod
    def test_last_updated(project: Project) -> None:
        assert project.last_updated == '2025-01-01T00:00:00Z'

    @staticmethod
    def test_default_branch(project: Project) -> None:
        assert project.default_branch == 'master'

    @staticmethod
    def test_open_issues_with_issues_enabled(project: Project) -> None:
        assert project.open_issues == 3

    @staticmethod
    def test_open_issues_with_issues_disabled(config: UltraTodoConfig) -> None:
        repo = make_repo(has_issues=False)
        project = Project(config=config, name='test-repo', repo=repo)
        assert project.open_issues == 0

    @staticmethod
    def test_open_issues_subtracts_prs_for_github(config: UltraTodoConfig) -> None:
        repo = make_repo(open_issues_count=5)
        project = Project(config=config, name='test-repo', repo=repo, open_pull_requests_count=2)
        assert project.open_issues == 3

    @staticmethod
    def test_open_issues_subtracts_prs_clamped(config: UltraTodoConfig) -> None:
        repo = make_repo(open_issues_count=1)
        project = Project(config=config, name='test-repo', repo=repo, open_pull_requests_count=5)
        assert project.open_issues == 0

    @staticmethod
    def test_open_issues_gitlab_no_subtract(config: UltraTodoConfig) -> None:
        repo = make_repo(open_issues_count=7, provider_type='gitlab')
        project = Project(config=config, name='test-repo', repo=repo, open_pull_requests_count=4)
        assert project.open_issues == 7

    @staticmethod
    def test_has_pages(project: Project) -> None:
        assert project.has_pages is False

    @staticmethod
    def test_has_issues(project: Project) -> None:
        assert project.has_issues is True

    @staticmethod
    def test_size(project: Project) -> None:
        assert project.size == 1024

    @staticmethod
    def test_stars(project: Project) -> None:
        assert project.stars == 10

    @staticmethod
    def test_forks(project: Project) -> None:
        assert project.forks == 2

    @staticmethod
    def test_watchers(project: Project) -> None:
        assert project.watchers == 10

    @staticmethod
    def test_license(project: Project) -> None:
        assert project.license == 'MIT'

    @staticmethod
    def test_license_none(config: UltraTodoConfig) -> None:
        repo = make_repo(license=None)
        project = Project(config=config, name='test-repo', repo=repo)
        assert project.license == 'unknown'

    @staticmethod
    def test_tags_url(project: Project) -> None:
        assert 'tags' in project.tags_url

    @staticmethod
    def test_contents_url(project: Project) -> None:
        assert '{+path}' not in project.contents_url

    @staticmethod
    def test_html_url(project: Project) -> None:
        assert project.html_url == 'https://github.com/Tatsh/test-repo'

    @staticmethod
    def test_owner_login(project: Project) -> None:
        assert project.owner_login == 'Tatsh'

    @staticmethod
    def test_type(project: Project) -> None:
        assert project.type == 'python'

    @staticmethod
    def test_provider_type(project: Project) -> None:
        assert project.provider_type == 'github'

    @staticmethod
    def test_provider_type_gitlab(config: UltraTodoConfig) -> None:
        repo = make_repo(provider_type='gitlab')
        project = Project(config=config, name='test-repo', repo=repo)
        assert project.provider_type == 'gitlab'

    @staticmethod
    def test_hash(project: Project) -> None:
        assert hash(project) == hash('https://github.com/Tatsh/test-repo')


class TestCoveredPercent:
    @staticmethod
    def test_with_coveralls_data(config: UltraTodoConfig, repo: Repo) -> None:
        project = Project(config=config,
                          name='test-repo',
                          repo=repo,
                          coveralls={'covered_percent': 85})
        assert project.covered_percent == 85

    @staticmethod
    def test_without_coveralls_data(project: Project) -> None:
        assert project.covered_percent is None

    @staticmethod
    def test_coveralls_missing_key(config: UltraTodoConfig, repo: Repo) -> None:
        project = Project(config=config, name='test-repo', repo=repo, coveralls={})
        assert project.covered_percent is None


class TestLatestReleaseTag:
    @staticmethod
    def test_no_tags(project: Project) -> None:
        assert project.latest_release_tag is None

    @staticmethod
    def test_picks_first_version_tag(config: UltraTodoConfig, repo: Repo) -> None:
        project = Project(
            config=config,
            name='test-repo',
            repo=repo,
            tags=[{
                'name': 'v2.0.0'
            }, {
                'name': 'v1.9.0'
            }],
        )
        assert project.latest_release_tag == 'v2.0.0'

    @staticmethod
    def test_skips_non_version_tags(config: UltraTodoConfig, repo: Repo) -> None:
        project = Project(
            config=config,
            name='test-repo',
            repo=repo,
            tags=[{
                'name': 'snapshot'
            }, {
                'name': 'v0.1.0'
            }],
        )
        assert project.latest_release_tag == 'v0.1.0'


class TestOpenPullRequestsCount:
    @staticmethod
    def test_zero_count(project: Project) -> None:
        assert project.open_pull_requests_count == 0


class TestScore:
    @staticmethod
    def test_minimal_score(project: Project) -> None:
        assert project.score == 4 + 1  # covered_percent default 0 + 4, license known

    @staticmethod
    def test_full_score(config: UltraTodoConfig, repo: Repo) -> None:
        project = Project(
            config=config,
            name='test-repo',
            repo=repo,
            has_qa_yml=True,
            has_tags=True,
            tests_in_ci=True,
            coveralls={'covered_percent': 90},
            has_man_page=True,
            is_python=True,
            rtd={'last_build': {}},
        )
        assert project.score == 7 + 6 + 5 + (4 + 90) + 3 + 2 + 1

    @staticmethod
    def test_score_is_an_integer_with_fractional_coverage(config: UltraTodoConfig,
                                                          repo: Repo) -> None:
        project = Project(config=config,
                          coveralls={'covered_percent': 92.73214285714286},
                          name='test-repo',
                          repo=repo)
        assert project.score == 98
        assert isinstance(project.score, int)
