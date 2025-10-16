"""Project-related utilities for Ultra Todo."""
from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .typing import Repo


def project_is_stubs_only(repo: Repo, name: str) -> bool:
    """Check if a repository is stubs only."""
    return repo['project_type'] == 'python' and name.endswith(('-types', '-stubs'))
