"""Constants."""
from __future__ import annotations

REQUESTS_TIMEOUT = 10
"""Timeout for requests in seconds."""
DOCS_EXCEPTIONS = {'Tatsh', 'ports', 'tatsh.github.io', 'tatsh-overlay'}
"""Projects not required to have documentation."""
HAS_DOCS_EXCEPTIONS = {
    'bincookie': 'https://tatsh.github.io/bincookie/',
    'hello-world-efi': 'https://tatsh.github.io/hello-world-efi/',
    'mpv-netrc': 'https://tatsh.github.io/mpv-netrc/',
    'winprefs': 'https://tatsh.github.io/winprefs/'
}
"""Projects that have documentation but not on readthedocs.io."""
FORK_EXCEPTIONS = {'phantomjs'}
"""Forks to still include in the table."""
MAN_EXCEPTIONS = {
    'Tatsh', 'minchoc', 'ports', 'vscode-pkgcheck', 'jxa-lib', 'kate-wakatime',
    'torbrowser-launcher-mac', 'tatsh.github.io', 'hello-world-efi', 'yt-dlp-utils',
    'tatsh-overlay', 'tgr-decomp'
}
"""Projects not required to have a man page."""
OTHER_EXCEPTIONS = {'unattended'}
"""Projects to exclude from the table."""
TAGS_EXCEPTIONS = {'Tatsh', 'ports', 'tatsh-overlay', 'tatsh.github.io'}
"""Projects not required to have tags."""
PYTHON_EXCEPTIONS = {'tatsh-overlay', 'hello-world-efi', 'ports', 'tgr-decomp'}
"""Projects that may look like Python projects but are not."""
TESTS_EXCEPTIONS = {'Tatsh', 'ports', 'tgr-decomp', 'tatsh.github.io', 'tatsh-overlay'}
"""Projects not required to have tests."""
RTD_MAPPING = {'pychoco': 'chocolatey-choco'}
"""Mapping of project names to their readthedocs.io names."""
COVERAGE_EXCEPTIONS = {'Tatsh', 'ports', 'tatsh-overlay'}
"""Projects not required to have coverage."""
