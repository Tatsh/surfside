#!/usr/bin/env python
from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING
import getpass
import logging
import subprocess as sp

import click
import keyring

from .constants import (
    MAN_EXCEPTIONS,
    TAGS_EXCEPTIONS,
)
from .utils import (
    check_or_x,
    create_gh_session,
    generate_markdown_table,
    get_coverage_badge_markdown,
    get_coveralls_data,
    get_qa_badge_markdown,
    get_rtd_badge_markdown,
    get_rtd_urls,
    get_tests_badge_markdown,
    is_docs_passing,
    project_has_man_page,
    project_has_tags,
    project_is_modernized,
    project_is_primarily_python,
    setup_logging,
    should_skip_repo,
)

if TYPE_CHECKING:
    from collections.abc import Sequence

log = logging.getLogger(__name__)


@click.command(context_settings={'help_option_names': ('-h', '--help')})
@click.argument('output_file',
                type=click.Path(exists=False, dir_okay=False, writable=True, path_type=Path),
                default=str(Path(__file__).parent.parent / 'TABLE.md'))
@click.option('-d', '--debug', is_flag=True, help='Enable debug logging.')
def main(output_file: Path, *, debug: bool = False) -> None:
    setup_logging(debug=debug)
    if not (token := keyring.get_password('gh-update-table-md', getpass.getuser())):
        log.error('No Github token.')
        raise click.Abort
    gh_session = create_gh_session(token)
    has_next_page = True
    page_number = 1
    python_header = ('Project', 'Modernised', 'QA status', 'Has tags', 'Tests status', 'Coverage',
                     'Has man page', 'Published docs', 'License', 'Default branch', 'Open issues',
                     'Last updated', 'Size (KiB)', 'Stars', 'Forks', 'Watchers')
    python_data = []
    non_python_header = ('Project', 'QA status', 'Has tags', 'Tests status', 'Coverage',
                         'Has man page', 'Published docs', 'License', 'Default branch',
                         'Open issues', 'Last updated', 'Size (KiB)', 'Stars', 'Forks', 'Watchers')
    non_python_data = []
    rtd_urls = get_rtd_urls()
    while has_next_page:
        r = gh_session.get('https://api.github.com/user/repos',
                           params={
                               'direction': 'desc',
                               'page': str(page_number),
                               'per_page': '10',
                               'sort': 'pushed',
                               'type': 'public'
                           },
                           timeout=10)
        r.raise_for_status()
        has_next_page = 'link' in r.headers and 'rel="next"' in r.headers['link']
        page_number += 1
        for repo in r.json():
            if should_skip_repo(gh_session, repo):
                log.info('Skipping %s.', repo['name'])
                continue
            log.info('Processing %s.', repo['name'])
            if project_is_primarily_python(gh_session, repo['name'], repo['contents_url']):
                python_data.append((
                    f"[{repo['name']}]({repo['html_url']})",
                    check_or_x(project_is_modernized(gh_session, repo['name'],
                                                     repo['contents_url'])),
                    get_qa_badge_markdown(gh_session, repo['name']),
                    check_or_x(project_has_tags(gh_session, repo['tags_url'], repo['name']),
                               repo['name'], TAGS_EXCEPTIONS),
                    get_tests_badge_markdown(gh_session, repo['name'], repo['contents_url']),
                    get_coverage_badge_markdown(gh_session, repo['name'], repo['contents_url'],
                                                repo['default_branch']),
                    check_or_x(project_has_man_page(gh_session, repo['name'], repo['contents_url']),
                               repo['name'], MAN_EXCEPTIONS),
                    get_rtd_badge_markdown(gh_session, repo['name'], repo['contents_url'], rtd_urls,
                                           repo['html_url']),
                    (repo['license'] or {}).get('spdx_id', 'unknown'),
                    repo['default_branch'],
                    str(repo['open_issues_count']) if repo['has_issues'] else 'n/a',
                    repo['pushed_at'],
                    str(repo['size']),  # KiB
                    str(repo['stargazers_count']),
                    str(repo['forks_count']),
                    str(repo['watchers_count'])))
            else:
                non_python_data.append((
                    f"[{repo['name']}]({repo['html_url']})",
                    get_qa_badge_markdown(gh_session, repo['name']),
                    check_or_x(project_has_tags(gh_session, repo['tags_url'], repo['name']),
                               repo['name'], TAGS_EXCEPTIONS),
                    get_tests_badge_markdown(gh_session, repo['name'], repo['contents_url']),
                    get_coverage_badge_markdown(gh_session, repo['name'], repo['contents_url'],
                                                repo['default_branch']),
                    check_or_x(project_has_man_page(gh_session, repo['name'], repo['contents_url']),
                               repo['name'], MAN_EXCEPTIONS),
                    get_rtd_badge_markdown(gh_session, repo['name'], repo['contents_url'], rtd_urls,
                                           repo['html_url']),
                    (repo['license'] or {}).get('spdx_id', 'unknown'),
                    repo['default_branch'],
                    str(repo['open_issues_count']) if repo['has_issues'] else 'n/a',
                    repo['pushed_at'],
                    str(repo['size']),  # KiB
                    str(repo['stargazers_count']),
                    str(repo['forks_count']),
                    str(repo['watchers_count'])))

    def get_score_common(repo_name: str, a: Sequence[str]) -> int:
        qa_status, has_tags, tests_status, _, has_man_page, published_docs, *_ = a
        cov_data = get_coveralls_data(gh_session, repo_name)
        ret = 7 if qa_status.startswith('[![QA]') else -7
        ret += 6 if has_tags == ':white_check_mark:' else -6
        ret += 5 if tests_status.startswith('[!') else -5
        if cov_data:
            ret += 104 if cov_data.get('covered_percent', 0) == 100 else -4  # noqa: PLR2004
            ret += cov_data.get('covered_percent', 0)
        else:
            ret -= 4
        ret += 3 if has_man_page == ':white_check_mark:' else -3
        ret += 2 if not published_docs.startswith('[!') else -2
        ret += 1 if is_docs_passing(repo_name) else -1
        log.debug('%s: returning %d.', repo_name, ret)
        return ret

    def get_score(a: Sequence[str]) -> int:
        repo_name, modernized, *_ = a
        repo_name = repo_name.split(']')[0][1:]
        ret = 8 if modernized == ':white_check_mark:' else -8
        return ret + get_score_common(repo_name, a[2:])

    def get_score2(a: Sequence[str]) -> int:
        repo_name, *_ = a
        repo_name = repo_name.split(']')[0][1:]
        return get_score_common(repo_name, a[1:])

    python_data = sorted(python_data, key=get_score, reverse=True)
    non_python_data = sorted(non_python_data, key=get_score2, reverse=True)
    output_file.write_text(f"""<!-- markdownlint-disable-file MD013 -->

# Project statuses

## Python projects

{generate_markdown_table((python_header, *python_data))}

## Non-Python projects

{generate_markdown_table((non_python_header, *non_python_data))}
""",
                           encoding='utf-8')
    sp.run(('yarn', 'markdownlint-cli2', '--fix', str(output_file)), check=False)
    sp.run(('yarn', 'prettier', '-w', str(output_file)), check=False)
