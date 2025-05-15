#!/usr/bin/env python
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from http import HTTPStatus
from pathlib import Path
import getpass
import logging
import re
import subprocess as sp

import click
import keyring
import requests

from .utils import setup_logging

log = logging.getLogger(__name__)
DOCS_EXCEPTIONS = {'Tatsh', 'ports', 'tatsh.github.io'}
"""Projects not required to have documentation."""
HAS_DOCS_EXCEPTIONS = {'bincookie', 'winprefs'}
"""Projects that have documentation but not on readthedocs.io."""
FORK_EXCEPTIONS = {'phantomjs'}
"""Forks to still include in the table."""
MAN_EXCEPTIONS = {
    'Tatsh', 'minchoc', 'ports', 'vscode-pkgcheck', 'jxa-lib', 'kate-wakatime',
    'torbrowser-launcher-mac', 'mpv-netrc', 'tatsh.github.io', 'hello-world-efi', 'yt-dlp-utils'
}
"""Projects not required to have a man page."""
OTHER_EXCEPTIONS = {'unattended'}
"""Projects to exclude from the table."""
TAGS_EXCEPTIONS = {'Tatsh', 'ports'}
"""Projects not required to have tags."""
PYTHON_EXCEPTIONS = {'tatsh-overlay', 'hello-world-efi', 'ports', 'tgr-decomp'}
"""Projects that may look like Python projects but are not."""
TESTS_EXCEPTIONS = {'Tatsh', 'ports', 'tgr-decomp', 'tatsh.github.io'}
"""Projects not required to have tests."""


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
    gh_session = requests.Session()
    gh_session.headers.update({
        'Accept': 'application/vnd.github+json',
        'Authorization': f'token {token}',
        'X-GitHub-Api-Version': '2022-11-28'
    })
    rtd_session = requests.Session()
    rtd_session.headers.update(
        {'Authorization': f'token {keyring.get_password("readthedocs", getpass.getuser())}'})
    rtd_repositories = []
    rtd_uri: str | None = 'https://readthedocs.org/api/v3/projects/'
    while rtd_uri:
        r = rtd_session.get(rtd_uri)
        r.raise_for_status()
        rtd_data = r.json()
        rtd_repositories += [x['repository']['url'].rstrip('.git') for x in rtd_data['results']]
        rtd_uri = rtd_data.get('next', None)
    has_next_page = True
    page_number = 1
    repos_uri = 'https://api.github.com/user/repos'
    python_data = [('Project', 'Modernised', 'QA status', 'Has tags', 'Tests status', 'Coverage',
                    'Has man page', 'Published docs', 'License', 'Default branch', 'Open issues',
                    'Last updated', 'Size (KiB)', 'Stars', 'Forks', 'Watchers')]
    non_python_data = [('Project', 'QA status', 'Has tags', 'Tests status', 'Coverage',
                        'Has man page', 'Published docs', 'License', 'Default branch',
                        'Open issues', 'Last updated', 'Size (KiB)', 'Stars', 'Forks', 'Watchers')]
    while has_next_page:
        r = gh_session.get(repos_uri,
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
            if (repo['owner']['login'] != 'Tatsh' or repo['archived']
                    or (repo['fork'] and repo['name'] not in FORK_EXCEPTIONS)
                    or repo['name'] in OTHER_EXCEPTIONS):
                log.info('Skipping %s.', repo['name'])
                continue
            log.info('Processing %s.', repo['name'])
            contents_url = repo['contents_url'].replace('/{+path}', '')
            is_python = (repo['name'] not in PYTHON_EXCEPTIONS
                         and (gh_session.get(f'{contents_url}/pyproject.toml',
                                             headers={
                                                 'Accept': 'application/vnd.github.object+json'
                                             },
                                             timeout=10).status_code != HTTPStatus.NOT_FOUND
                              or gh_session.get(f'{contents_url}/setup.py',
                                                headers={
                                                    'Accept': 'application/vnd.github.object+json'
                                                },
                                                timeout=10).status_code != HTTPStatus.NOT_FOUND))
            modernized = (is_python
                          and gh_session.get(f'{contents_url}/.wiswa.jsonnet',
                                             headers={
                                                 'Accept': 'application/vnd.github.object+json'
                                             },
                                             timeout=10).status_code != HTTPStatus.NOT_FOUND)
            has_man = (repo['name'] not in MAN_EXCEPTIONS
                       and gh_session.get(f'{contents_url}/man',
                                          headers={
                                              'Accept': 'application/vnd.github.object+json'
                                          },
                                          timeout=10).status_code != HTTPStatus.NOT_FOUND)
            tests_run_in_ci = (repo['name'] not in TESTS_EXCEPTIONS
                               and gh_session.get(f'{contents_url}/.github/workflows/tests.yml',
                                                  headers={
                                                      'Accept': 'application/vnd.github.object+json'
                                                  },
                                                  timeout=10).status_code != HTTPStatus.NOT_FOUND)
            r = gh_session.get(f'https://coveralls.io/github/Tatsh/{repo["name"]}.json', timeout=10)
            has_any_coverage = r.status_code == HTTPStatus.OK
            r = gh_session.get(repo['tags_url'], timeout=10)
            try:
                r.raise_for_status()
            except requests.HTTPError as e:
                if e.response.status_code == HTTPStatus.UNAVAILABLE_FOR_LEGAL_REASONS:
                    continue
                raise
            has_tags = (repo['name'] not in TAGS_EXCEPTIONS
                        and any(re.match(r'^v[0-9]', x['name']) for x in r.json()))
            coverage_badge = ('[![Coverage Status](https://coveralls.io/repos/github/Tatsh/'
                              f'{repo["name"]}/badge.svg?branch=master)](https://coveralls.io/'
                              f'github/Tatsh/{repo["name"]}?branch={repo["default_branch"]})')
            stubs_only = repo['name'].endswith('-types') or repo['name'].endswith('-stubs')
            qa_badge_uri = (f'https://github.com/Tatsh/{repo["name"]}/actions/workflows/qa.yml/'
                            'badge.svg')
            tests_badge_uri = f'https://github.com/Tatsh/{repo["name"]}/actions/workflows/tests.yml/badge.svg'
            try:
                gh_session.get(qa_badge_uri, timeout=10).raise_for_status()
            except requests.HTTPError:
                qa_badge_uri = ''
            if repo['name'] not in TESTS_EXCEPTIONS:
                try:
                    gh_session.get(tests_badge_uri, timeout=10).raise_for_status()
                except requests.HTTPError:
                    tests_badge_uri = ''
            else:
                tests_badge_uri = ''
            if is_python:
                python_data.append((
                    f"[{repo['name']}]({repo['html_url']})",
                    ':white_check_mark:' if modernized else ':x:',
                    (f'[![QA]({qa_badge_uri})](https://github.com/Tatsh/{repo["name"]}/'
                     f'actions/workflows/qa.yml)' if qa_badge_uri else ':x:'),
                    ':white_check_mark:'
                    if has_tags else 'n/a' if repo['name'] in TAGS_EXCEPTIONS else ':x:',
                    f'[![Tests]({tests_badge_uri})](https://github.com/Tatsh/{repo["name"]}/'
                    f'actions/workflows/tests.yml)' if tests_run_in_ci else
                    'n/a' if stubs_only or repo['name'] in TESTS_EXCEPTIONS else ':x:',
                    ('n/a' if stubs_only or repo['name'] in TESTS_EXCEPTIONS else
                     coverage_badge if has_any_coverage else ':x:'),
                    (':white_check_mark:' if has_man else
                     'n/a' if stubs_only or repo['name'] in MAN_EXCEPTIONS else ':x:'),
                    (f'[![Documentation Status](https://readthedocs.org/projects/{repo["name"]}/bad'
                     f'ge/?version=latest)](https://{repo["name"]}.readthedocs.org/?badge=latest)'
                     if repo['html_url'] in rtd_repositories and not stubs_only else
                     'n/a' if stubs_only or repo['name'] in DOCS_EXCEPTIONS else ':x:'),
                    (repo['license'] or {}).get('spdx_id', 'unknown'),
                    repo['default_branch'],
                    str(repo['open_issues_count']) if repo['has_issues'] else 'n/a',
                    repo['pushed_at'],
                    str(repo['size']),  # KiB
                    str(repo['stargazers_count']),
                    str(repo['forks_count']),
                    str(repo['watchers_count']),
                ))
            else:
                non_python_data.append((
                    f"[{repo['name']}]({repo['html_url']})",
                    (f'[![QA]({qa_badge_uri})](https://github.com/Tatsh/{repo["name"]}/'
                     f'actions/workflows/qa.yml)' if qa_badge_uri else ':x:'),
                    ':white_check_mark:'
                    if has_tags else 'n/a' if repo['name'] in TAGS_EXCEPTIONS else ':x:',
                    f'[![Tests]({tests_badge_uri})](https://github.com/Tatsh/{repo["name"]}/'
                    f'actions/workflows/tests.yml)'
                    if tests_run_in_ci else 'n/a' if repo['name'] in TESTS_EXCEPTIONS else ':x:',
                    ('n/a' if repo['name'] in TESTS_EXCEPTIONS else
                     coverage_badge if has_any_coverage else ':x:'),
                    (':white_check_mark:'
                     if has_man else 'n/a' if repo['name'] in MAN_EXCEPTIONS else ':x:'),
                    (':white_check_mark:' if repo['html_url'] in rtd_repositories
                     or repo['name'] in HAS_DOCS_EXCEPTIONS else
                     ('n/a' if repo['name'] in DOCS_EXCEPTIONS else ':x:')),
                    (repo['license'] or {}).get('spdx_id', 'unknown'),
                    repo['default_branch'],
                    str(repo['open_issues_count']) if repo['has_issues'] else 'n/a',
                    repo['pushed_at'],
                    str(repo['size']),  # KiB
                    str(repo['stargazers_count']),
                    str(repo['forks_count']),
                    str(repo['watchers_count'])))
    rows = [f'|{"|".join(python_data[0])}|', '|' + '|'.join('---' for _ in python_data[0]) + '|']
    rows.extend(f'|{"|".join(x)}|' for x in python_data[1:])
    non_python_rows = [
        f'|{"|".join(non_python_data[0])}|', '|' + '|'.join('---' for _ in non_python_data[0]) + '|'
    ]
    non_python_rows.extend(f'|{"|".join(x)}|' for x in non_python_data[1:])
    offset = -5
    tz = timezone(timedelta(hours=offset))
    now = datetime.now(tz)
    if (datetime(1, 3, 8, 2, tzinfo=tz) < now < datetime(1, 11, 1, 2, tzinfo=tz)):
        now - timedelta(hours=-1)
    output_file.write_text(
        '<!-- markdownlint-disable-file MD013 -->\n\n# Project statuses\n\n## Python projects\n' +
        '\n'.join(rows) + '\n' + '## Non-Python projects\n' + '\n'.join(non_python_rows) + '\n',
        encoding='utf-8')
    sp.run(('yarn', 'markdownlint-cli2', '--fix', str(output_file)), check=False)
    sp.run(('yarn', 'prettier', '-w', str(output_file)), check=False)
