from __future__ import annotations

from typing import Any, TypedDict


class RepoOwner(TypedDict):
    login: str


class Repo(TypedDict):
    archived: bool
    contents_url: str
    default_branch: str
    fork: bool
    forks_count: int
    has_issues: bool
    html_url: str
    license: dict[str, str] | None
    name: str
    open_issues_count: int
    owner: RepoOwner
    pushed_at: str
    size: int
    stargazers_count: int
    tags_url: str
    watchers_count: int


class ReadTheDocsInfo(TypedDict):
    last_build: dict[str, Any]
