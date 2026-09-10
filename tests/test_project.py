"""Tests for ultra_todo.project."""
from __future__ import annotations

import pytest

from conftest import make_repo
from ultra_todo.dataclasses import project_is_stubs_only


@pytest.mark.parametrize(('name', 'project_type', 'expected'), [('my-types', 'python', True),
                                                                ('my-stubs', 'python', True),
                                                                ('my-lib', 'python', False),
                                                                ('my-types', 'typescript', False),
                                                                ('my-stubs', 'other', False)])
def test_project_is_stubs_only(
        name: str, project_type: str,
        expected: bool) -> None:  # ruff: ignore[boolean-type-hint-positional-argument]
    repo = make_repo(name=name, project_type=project_type)
    assert project_is_stubs_only(repo, name) is expected
