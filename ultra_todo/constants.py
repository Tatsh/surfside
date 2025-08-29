"""Constants."""
from __future__ import annotations

REQUESTS_TIMEOUT = 10
"""Timeout for requests in seconds."""
DOCS_EXCEPTIONS: set[str] = set()
"""Projects not required to have documentation."""
FORK_EXCEPTIONS: set[str] = set()
"""Forks to still include in the table."""
MAN_EXCEPTIONS = {
    'Tatsh', 'minchoc', 'ports', 'vscode-pkgcheck', 'jxa-lib', 'kate-wakatime',
    'torbrowser-launcher-mac', 'tatsh.github.io', 'hello-world-efi', 'yt-dlp-utils',
    'tatsh-overlay', 'tgr-decomp', 'jxa-types', 'cz-path', 'bascom'
}
"""Projects not required to have a man page."""
OTHER_EXCEPTIONS = {'freeband', 'tgr-decomp', 'unattended'}
"""Projects to exclude from the table."""
TAGS_EXCEPTIONS = {'Tatsh', 'ports', 'tatsh-overlay', 'tatsh.github.io'}
"""Projects not required to have tags."""
PYTHON_EXCEPTIONS = {'tatsh-overlay', 'hello-world-efi', 'ports', 'tgr-decomp'}
"""Projects that may look like Python projects but are not."""
TESTS_EXCEPTIONS = {'Tatsh', 'jxa-types', 'ports', 'tgr-decomp', 'tatsh.github.io', 'tatsh-overlay'}
"""Projects not required to have tests."""
RTD_MAPPING = {'pychoco': 'chocolatey-choco'}
"""Mapping of project names to their readthedocs.io names."""
COVERAGE_EXCEPTIONS = {'Tatsh', 'ports', 'tatsh-overlay'}
"""Projects not required to have coverage."""
BADGE_EXCEPTIONS = {'Tatsh'}
"""Projects not required to have correct README.md badges."""
NPM_PUBLISH_EXCEPTIONS = {'jxa-lib-examples'}
"""Packages not published on NPM."""
GITHUB_PAGES_BADGE_TEMPLATE = (
    '[![pages-build-deployment](https://github.com/%(github_username)s/%(project_name)s/actions/'
    'workflows/pages/pages-build-deployment/badge.svg)](https://%(lower_github_username)s.github.io/'
    '/%(project_name)s/)')
"""Markdown badge template for GitHub pages deployment."""
