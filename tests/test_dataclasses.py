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


class TestQaBadge:
    @staticmethod
    def test_no_qa_yml(project: Project) -> None:
        assert not project.qa_badge_uri
        assert not project.qa_badge_markdown

    @staticmethod
    def test_with_qa_yml(config: UltraTodoConfig, repo: Repo) -> None:
        project = Project(config=config, name='test-repo', repo=repo, has_qa_yml=True)
        assert 'qa.yml/badge.svg' in project.qa_badge_uri
        assert '[![QA]' in project.qa_badge_markdown


class TestTestsBadge:
    @staticmethod
    def test_no_tests_in_ci(project: Project) -> None:
        assert not project.tests_badge_markdown

    @staticmethod
    def test_with_tests_in_ci(config: UltraTodoConfig, repo: Repo) -> None:
        project = Project(config=config, name='test-repo', repo=repo, tests_in_ci=True)
        assert '[![Tests]' in project.tests_badge_markdown

    @staticmethod
    def test_tests_exception(config: UltraTodoConfig, repo: Repo) -> None:
        config.tests_exceptions = {'test-repo'}
        project = Project(config=config, name='test-repo', repo=repo, tests_in_ci=True)
        assert project.tests_badge_markdown == 'n/a'

    @staticmethod
    def test_stubs_only(config: UltraTodoConfig) -> None:
        repo = make_repo(name='my-stubs', project_type='python')
        project = Project(config=config, name='my-stubs', repo=repo, tests_in_ci=True)
        assert project.tests_badge_markdown == 'n/a'

    @staticmethod
    def test_tests_badge_uri_exception(config: UltraTodoConfig, repo: Repo) -> None:
        config.tests_exceptions = {'test-repo'}
        project = Project(config=config, name='test-repo', repo=repo)
        assert not project.tests_badge_uri

    @staticmethod
    def test_tests_badge_uri_stubs(config: UltraTodoConfig) -> None:
        repo = make_repo(name='my-stubs', project_type='python')
        project = Project(config=config, name='my-stubs', repo=repo)
        assert not project.tests_badge_uri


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


class TestLatestReleaseDisplay:
    @staticmethod
    def test_no_tags(project: Project) -> None:
        assert project.latest_release_display == 'n/a'

    @staticmethod
    def test_with_version_tag_no_release(config: UltraTodoConfig, repo: Repo) -> None:
        project = Project(config=config, name='test-repo', repo=repo, tags=[{'name': 'v1.0.0'}])
        assert project.latest_release_display == (
            '[v1.0.0](https://github.com/Tatsh/test-repo/tree/v1.0.0)')

    @staticmethod
    def test_with_version_tag_with_release(config: UltraTodoConfig, repo: Repo) -> None:
        project = Project(config=config,
                          name='test-repo',
                          repo=repo,
                          tags=[{
                              'name': 'v1.0.0'
                          }],
                          latest_release_has_release=True)
        assert project.latest_release_display == (
            '[v1.0.0](https://github.com/Tatsh/test-repo/releases/tag/v1.0.0)')

    @staticmethod
    def test_with_version_tag_gitlab_release(config: UltraTodoConfig, repo: Repo) -> None:
        repo['provider_type'] = 'gitlab'
        repo['html_url'] = 'https://gitlab.com/Tatsh/test-repo'
        project = Project(config=config,
                          name='test-repo',
                          repo=repo,
                          tags=[{
                              'name': 'v1.0.0'
                          }],
                          latest_release_has_release=True)
        assert project.latest_release_display == (
            '[v1.0.0](https://gitlab.com/Tatsh/test-repo/-/releases/v1.0.0)')

    @staticmethod
    def test_with_version_tag_gitlab_no_release(config: UltraTodoConfig, repo: Repo) -> None:
        repo['provider_type'] = 'gitlab'
        repo['html_url'] = 'https://gitlab.com/Tatsh/test-repo'
        project = Project(config=config, name='test-repo', repo=repo, tags=[{'name': 'v1.0.0'}])
        assert project.latest_release_display == (
            '[v1.0.0](https://gitlab.com/Tatsh/test-repo/-/tags/v1.0.0)')

    @staticmethod
    def test_tags_exception(config: UltraTodoConfig, repo: Repo) -> None:
        config.tags_exceptions = {'test-repo'}
        project = Project(config=config, name='test-repo', repo=repo, tags=[{'name': 'v1.0.0'}])
        assert project.latest_release_display == 'n/a'


class TestCommitsSinceDisplay:
    @staticmethod
    def test_no_tags(project: Project) -> None:
        assert project.commits_since_display == 'n/a'

    @staticmethod
    def test_with_count(config: UltraTodoConfig, repo: Repo) -> None:
        project = Project(config=config,
                          name='test-repo',
                          repo=repo,
                          tags=[{
                              'name': 'v1.0.0'
                          }],
                          commits_since_count=7)
        assert project.commits_since_display == (
            '[7](https://github.com/Tatsh/test-repo/compare/v1.0.0...HEAD)')

    @staticmethod
    def test_with_zero_count(config: UltraTodoConfig, repo: Repo) -> None:
        project = Project(config=config,
                          name='test-repo',
                          repo=repo,
                          tags=[{
                              'name': 'v1.0.0'
                          }],
                          commits_since_count=0)
        assert project.commits_since_display == '0'

    @staticmethod
    def test_gitlab_compare_url(config: UltraTodoConfig, repo: Repo) -> None:
        repo['provider_type'] = 'gitlab'
        repo['html_url'] = 'https://gitlab.com/Tatsh/test-repo'
        project = Project(config=config,
                          name='test-repo',
                          repo=repo,
                          tags=[{
                              'name': 'v1.0.0'
                          }],
                          commits_since_count=3)
        assert project.commits_since_display == (
            '[3](https://gitlab.com/Tatsh/test-repo/-/compare/v1.0.0...HEAD)')

    @staticmethod
    def test_count_unavailable(config: UltraTodoConfig, repo: Repo) -> None:
        project = Project(config=config, name='test-repo', repo=repo, tags=[{'name': 'v1.0.0'}])
        assert project.commits_since_display == 'n/a'

    @staticmethod
    def test_tags_exception(config: UltraTodoConfig, repo: Repo) -> None:
        config.tags_exceptions = {'test-repo'}
        project = Project(config=config,
                          name='test-repo',
                          repo=repo,
                          tags=[{
                              'name': 'v1.0.0'
                          }],
                          commits_since_count=5)
        assert project.commits_since_display == 'n/a'


class TestOpenIssuesDisplay:
    @staticmethod
    def test_positive_count_github(project: Project) -> None:
        assert project.open_issues_display == ('[3](https://github.com/Tatsh/test-repo/issues)')

    @staticmethod
    def test_zero_count(config: UltraTodoConfig) -> None:
        repo = make_repo(open_issues_count=0)
        project = Project(config=config, name='test-repo', repo=repo)
        assert project.open_issues_display == '0'

    @staticmethod
    def test_no_issues(config: UltraTodoConfig) -> None:
        repo = make_repo(has_issues=False)
        project = Project(config=config, name='test-repo', repo=repo)
        assert project.open_issues_display == 'n/a'

    @staticmethod
    def test_gitlab(config: UltraTodoConfig) -> None:
        repo = make_repo(html_url='https://gitlab.com/Tatsh/test-repo',
                         open_issues_count=7,
                         provider_type='gitlab')
        project = Project(config=config, name='test-repo', repo=repo)
        assert project.open_issues_display == ('[7](https://gitlab.com/Tatsh/test-repo/-/issues)')


class TestOpenPullRequestsDisplay:
    @staticmethod
    def test_zero_count(project: Project) -> None:
        assert project.open_pull_requests_display == '0'

    @staticmethod
    def test_positive_count_github(config: UltraTodoConfig, repo: Repo) -> None:
        project = Project(config=config, name='test-repo', repo=repo, open_pull_requests_count=4)
        assert project.open_pull_requests_display == (
            '[4](https://github.com/Tatsh/test-repo/pulls)')

    @staticmethod
    def test_positive_count_gitlab(config: UltraTodoConfig) -> None:
        repo = make_repo(html_url='https://gitlab.com/Tatsh/test-repo', provider_type='gitlab')
        project = Project(config=config, name='test-repo', repo=repo, open_pull_requests_count=2)
        assert project.open_pull_requests_display == (
            '[2](https://gitlab.com/Tatsh/test-repo/-/merge_requests)')


class TestForksDisplay:
    @staticmethod
    def test_positive_count_github(project: Project) -> None:
        assert project.forks_display == '[2](https://github.com/Tatsh/test-repo/forks)'

    @staticmethod
    def test_zero_count(config: UltraTodoConfig) -> None:
        repo = make_repo(forks_count=0)
        project = Project(config=config, name='test-repo', repo=repo)
        assert project.forks_display == '0'

    @staticmethod
    def test_gitlab(config: UltraTodoConfig) -> None:
        repo = make_repo(forks_count=4,
                         html_url='https://gitlab.com/Tatsh/test-repo',
                         provider_type='gitlab')
        project = Project(config=config, name='test-repo', repo=repo)
        assert project.forks_display == ('[4](https://gitlab.com/Tatsh/test-repo/-/forks)')


class TestStarsWatchersDisplay:
    @staticmethod
    def test_positive_count_github(project: Project) -> None:
        assert project.stars_watchers_display == (
            '[10](https://github.com/Tatsh/test-repo/stargazers)')

    @staticmethod
    def test_zero_count(config: UltraTodoConfig) -> None:
        repo = make_repo(watchers_count=0)
        project = Project(config=config, name='test-repo', repo=repo)
        assert project.stars_watchers_display == '0'

    @staticmethod
    def test_gitlab(config: UltraTodoConfig) -> None:
        repo = make_repo(html_url='https://gitlab.com/Tatsh/test-repo', provider_type='gitlab')
        project = Project(config=config, name='test-repo', repo=repo)
        assert project.stars_watchers_display == (
            '[10](https://gitlab.com/Tatsh/test-repo/-/starrers)')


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


class TestCoverageBadge:
    @staticmethod
    def test_no_coveralls(project: Project) -> None:
        assert not project.coverage_badge_markdown

    @staticmethod
    def test_with_coveralls(config: UltraTodoConfig, repo: Repo) -> None:
        project = Project(config=config,
                          name='test-repo',
                          repo=repo,
                          coveralls={'covered_percent': 80})
        assert '[![Coverage Status]' in project.coverage_badge_markdown

    @staticmethod
    def test_tests_exception(config: UltraTodoConfig, repo: Repo) -> None:
        config.tests_exceptions = {'test-repo'}
        project = Project(config=config,
                          name='test-repo',
                          repo=repo,
                          coveralls={'covered_percent': 80})
        assert project.coverage_badge_markdown == 'n/a'

    @staticmethod
    def test_coverage_exception(config: UltraTodoConfig, repo: Repo) -> None:
        config.coverage_exceptions = {'test-repo'}
        project = Project(config=config,
                          name='test-repo',
                          repo=repo,
                          coveralls={'covered_percent': 80})
        assert project.coverage_badge_markdown == 'n/a'

    @staticmethod
    def test_stubs_only(config: UltraTodoConfig) -> None:
        repo = make_repo(name='my-stubs', project_type='python')
        project = Project(config=config,
                          name='my-stubs',
                          repo=repo,
                          coveralls={'covered_percent': 80})
        assert project.coverage_badge_markdown == 'n/a'


class TestRtdBadge:
    @staticmethod
    def test_python_project(config: UltraTodoConfig, repo: Repo) -> None:
        project = Project(config=config, name='test-repo', repo=repo, is_python=True)
        assert 'readthedocs.org' in project.rtd_badge_markdown

    @staticmethod
    def test_python_with_rtd_mapping(config: UltraTodoConfig, repo: Repo) -> None:
        config.rtd_mapping = {'test-repo': 'custom-name'}
        project = Project(config=config, name='test-repo', repo=repo, is_python=True)
        assert 'custom-name' in project.rtd_badge_markdown

    @staticmethod
    def test_non_python_project(config: UltraTodoConfig) -> None:
        repo = make_repo(project_type='typescript')
        project = Project(config=config, name='test-repo', repo=repo, is_python=False)
        assert 'pages-build-deployment' in project.rtd_badge_markdown

    @staticmethod
    def test_stubs_project(config: UltraTodoConfig) -> None:
        repo = make_repo(name='my-stubs', project_type='python')
        project = Project(config=config, name='my-stubs', repo=repo, is_python=True)
        assert 'pages-build-deployment' in project.rtd_badge_markdown
