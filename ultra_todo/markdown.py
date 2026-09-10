"""Markdown generation utilities for Ultra Todo."""
from __future__ import annotations

from typing import TYPE_CHECKING, Any

__all__ = ('check_or_x', 'generate_markdown_table', 'github_pages_status_markdown', 'markdown_or_x')

if TYPE_CHECKING:
    from collections.abc import Container, Iterable, Sequence

    from .dataclasses import Project


def check_or_x(
        value: bool,  # ruff: ignore[boolean-type-hint-positional-argument]
        repo_name: str = '',
        na_exceptions: Container[str] | None = None) -> str:
    """
    Return a check, n/a, or x mark based on the value.

    Parameters
    ----------
    value : bool
        The boolean value to convert to a mark.
    repo_name : str
        Repository name to check against exceptions.
    na_exceptions : Container[str] | None
        Set of repository names that should display ``n/a``.

    Returns
    -------
    str
        A Markdown emoji string: ``:white_check_mark:``, ``:x:``, or ``n/a``.
    """
    if na_exceptions and repo_name and repo_name in na_exceptions:
        return 'n/a'
    return ':white_check_mark:' if value else ':x:'


def markdown_or_x(x: str, v: Any) -> str:
    """
    Return a Markdown string or x mark based on the value.

    Parameters
    ----------
    x : str
        The Markdown string to return if ``v`` is truthy.
    v : Any
        The value to check for truthiness.

    Returns
    -------
    str
        ``x`` if ``v`` is truthy, otherwise ``:x:``.
    """
    return x if v else ':x:'


def generate_markdown_table(rows: Sequence[Iterable[str]]) -> str:
    """
    Generate a Markdown table from a list of rows.

    Parameters
    ----------
    rows : Sequence[Iterable[str]]
        Rows of the table. The first row is used as the header.

    Returns
    -------
    str
        A Markdown-formatted table string.
    """
    return '\n'.join((f'|{"|".join(rows[0])}|', '|' + '|'.join('---' for _ in rows[0]) + '|',
                      *(f'|{"|".join(x)}|' for x in rows[1:])))


def github_pages_status_markdown(project: Project) -> str:
    """
    Generate a Markdown badge for deployed documentation.

    Parameters
    ----------
    project : Project
        The project to generate a badge for.

    Returns
    -------
    str
        A Markdown badge string, or ``:x:`` if no pages are configured.
    """
    u = project.owner_login
    if project.repo['provider_type'] == 'gitlab':
        if project.pages_in_ci or project.has_pages:
            return (f'[![GitLab Pages]({project.html_url}/badges/{project.default_branch}/'
                    f'pipeline.svg)]({project.html_url}/-/pages)')
        return ':x:'
    if project.legacy_pages:
        return project.config.github_pages_badge_template % {
            'github_username': u,
            'lower_github_username': u.lower(),
            'project_name': project.name
        }
    if project.pages_in_ci:
        return (f'[![GitHub Pages]({project.html_url}/actions/workflows/'
                f'pages.yml/badge.svg)](https://{u.lower()}.github.io/{project.name}/)')
    return ':x:'
