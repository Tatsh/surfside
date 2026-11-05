"""GitHub API calls used only by the web application."""
from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Any
import asyncio
import hashlib
import hmac
import logging

import niquests

from ultra_todo.utils.session import build_session

if TYPE_CHECKING:
    from collections.abc import Sequence

    from ultra_todo.providers import GitHubProvider
    from ultra_todo.typing import WebhookResult

__all__ = ('WEBHOOK_EVENTS', 'GitHubAPI', 'event_summary', 'event_url', 'parse_github_time',
           'run_fields', 'verify_signature')

WEBHOOK_EVENTS = ('create', 'delete', 'fork', 'issue_comment', 'issues', 'pull_request', 'push',
                  'release', 'star', 'workflow_run')
"""Events the installed webhooks subscribe to.

:meta hide-value:
"""

log = logging.getLogger(__name__)

_OPEN_GRAPH_QUERY = ('query($name: String!, $owner: String!) { '
                     'repository(name: $name, owner: $owner) { openGraphImageUrl } }')


def parse_github_time(value: str | None) -> datetime | None:
    """
    Parse an ISO 8601 time from the GitHub API.

    Parameters
    ----------
    value : str | None
        Time such as ``2026-11-04T05:47:00Z``.

    Returns
    -------
    datetime | None
        Time zone aware value, or ``None`` when *value* is empty.
    """
    return datetime.fromisoformat(value) if value else None


def run_fields(run: dict[str, Any]) -> dict[str, Any]:
    """
    Map a workflow run API object to :py:class:`~ultra_todo.web.models.WorkflowRun` fields.

    Parameters
    ----------
    run : dict[str, Any]
        Workflow run object.

    Returns
    -------
    dict[str, Any]
        Keyword arguments for the model, excluding ``project_id``.
    """
    return {
        'actor': (run.get('actor') or {}).get('login', ''),
        'branch':
            run.get('head_branch') or '',
        'commit_message': ((run.get('head_commit') or {}).get('message') or '').split('\n', 1)[0]
                          [:500],
        'conclusion':
            run.get('conclusion') or '',
        'created_at':
            parse_github_time(run['created_at']),
        'event':
            run.get('event', ''),
        'head_sha':
            run.get('head_sha', ''),
        'html_url':
            run.get('html_url', ''),
        'id':
            run['id'],
        'name':
            run.get('name') or '',
        'run_attempt':
            run.get('run_attempt', 1),
        'run_number':
            run.get('run_number', 0),
        'run_started_at':
            parse_github_time(run.get('run_started_at')),
        'status':
            run.get('status') or '',
        'updated_at':
            parse_github_time(run.get('updated_at')),
        'workflow_id':
            run['workflow_id'],
    }


def verify_signature(secret: str, body: bytes, signature: str) -> bool:
    """
    Verify a GitHub webhook ``X-Hub-Signature-256`` header.

    Parameters
    ----------
    secret : str
        Webhook secret.
    body : bytes
        Raw request body.
    signature : str
        Header value of the form ``sha256=<hex>``.

    Returns
    -------
    bool
        ``True`` when *secret* is not empty and the signature matches.
    """
    expected = 'sha256=' + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    return bool(secret) and hmac.compare_digest(expected, signature)


def event_summary(  # ruff: ignore[too-many-return-statements]
        type_: str, payload: dict[str, Any]) -> str:
    """
    Describe an event from the events API or a webhook in one line.

    Parameters
    ----------
    type_ : str
        Event type, such as ``PushEvent`` (events API) or ``push`` (webhook).
    payload : dict[str, Any]
        Event payload.

    Returns
    -------
    str
        Summary.
    """
    action = payload.get('action', '')
    match type_.removesuffix('Event').lower():
        case 'push':
            ref = str(payload.get('ref', '')).removeprefix('refs/heads/')
            if count := payload.get('size') or len(payload.get('commits') or ()):
                return f'Pushed {count} commit(s) to {ref}.'
            return f'Pushed to {ref}.'
        case 'issues':
            issue = payload.get('issue', {})
            return f'Issue #{issue.get("number")} {action}: {issue.get("title", "")}'
        case 'pullrequest' | 'pull_request':
            pr = payload.get('pull_request', {})
            return f'Pull request #{pr.get("number")} {action}: {pr.get("title", "")}'
        case 'issuecomment' | 'issue_comment':
            issue = payload.get('issue', {})
            if title := issue.get('title'):
                return f'Comment on #{issue.get("number")}: {title}'
            return f'Comment on #{issue.get("number")}.'
        case 'pullrequestreview' | 'pull_request_review':
            pr = payload.get('pull_request', {})
            state = payload.get('review', {}).get('state', 'submitted')
            return f'Review of #{pr.get("number")}: {state}.'
        case 'pullrequestreviewcomment' | 'pull_request_review_comment':
            return f'Review comment on #{payload.get("pull_request", {}).get("number")}.'
        case 'commitcomment' | 'commit_comment':
            return 'Comment on a commit.'
        case 'watch' | 'star':
            return 'Starred.'
        case 'fork':
            return 'Forked.'
        case 'release':
            return f'Release {payload.get("release", {}).get("tag_name", "")} {action}.'
        case 'create' | 'delete':
            verb = 'Created' if type_.lower().startswith('create') else 'Deleted'
            return f'{verb} {payload.get("ref_type", "")} {payload.get("ref") or ""}'.rstrip() + '.'
        case 'workflow_run' | 'workflowrun':
            run = payload.get('workflow_run', {})
            state = run.get('conclusion') or run.get('status') or action
            return f'{run.get("name", "Workflow")} #{run.get("run_number")}: {state}.'
    return f'{type_} {action}'.strip() + '.'


def event_url(repo: str, payload: dict[str, Any]) -> str:
    """
    Get the most specific page for an event from the events API.

    Parameters
    ----------
    repo : str
        ``owner/name`` of the repository, or an empty string.
    payload : dict[str, Any]
        Event payload.

    Returns
    -------
    str
        URL of the comment, review, issue, pull request, or release, otherwise of the repository.
        Empty when *payload* has no such URL and *repo* is empty.
    """
    for key in ('comment', 'review', 'issue', 'pull_request', 'release'):
        if url := (payload.get(key) or {}).get('html_url'):
            return str(url)
    if not repo:
        return ''
    # Pull request objects in the events API can omit html_url.
    if number := (payload.get('pull_request') or {}).get('number'):
        return f'https://github.com/{repo}/pull/{number}'
    return f'https://github.com/{repo}'


class GitHubAPI:
    """Extra GitHub endpoints, called through a provider's authenticated session."""
    def __init__(self, provider: GitHubProvider, timeout: int = 15) -> None:
        """
        Initialise the client.

        Parameters
        ----------
        provider : GitHubProvider
            Provider whose session and base URL are used.
        timeout : int
            Request timeout in seconds.
        """
        self._base = provider.api_base_url
        self._session = provider.session
        # Previews must not queue behind rate-limited API calls.
        self._public_session = build_session(asyncio.Semaphore(4))
        # OAuth requests use a session without the shared HTTP cache because the responses are
        # specific to one user.
        self._oauth_session = niquests.AsyncSession()
        self._timeout = timeout
        self.rate_limit_remaining: int | None = None
        """Value of ``x-ratelimit-remaining`` from the most recent response."""

    async def _get(self, path: str, params: dict[str, str] | None = None) -> Any:
        return await self._request('GET', path, params=params)

    async def _request(self,
                       method: str,
                       path: str,
                       *,
                       json: dict[str, Any] | None = None,
                       params: dict[str, str] | None = None) -> Any:
        r = await self._session.request(method,
                                        f'{self._base}{path}',
                                        json=json,
                                        params=params,
                                        timeout=self._timeout)
        if (remaining := r.headers.get('x-ratelimit-remaining')) is not None:
            self.rate_limit_remaining = int(str(remaining))
        if not r.ok:
            log.debug('%s %s failed with status %s.', method, path, r.status_code)
            return None
        return r.json()

    async def ensure_webhook(self, full_name: str, url: str, secret: str,
                             events: Sequence[str]) -> WebhookResult:
        """
        Create or update the repository webhook that delivers to *url*.

        Parameters
        ----------
        full_name : str
            ``owner/name``.
        url : str
            Payload URL.
        secret : str
            Secret used to sign deliveries.
        events : Sequence[str]
            Event names to subscribe to.

        Returns
        -------
        WebhookResult
            ``created``, ``updated``, or ``failed`` (the token lacks the ``admin:repo_hook``
            scope or the repository cannot be administered).
        """
        if (hooks := await self._get(f'/repos/{full_name}/hooks', {'per_page': '100'})) is None:
            return 'failed'
        config = {'content_type': 'json', 'insecure_ssl': '0', 'secret': secret, 'url': url}
        body = {'active': True, 'config': config, 'events': sorted(events)}
        for hook in hooks:
            if (hook.get('config') or {}).get('url') == url:
                # An existing hook is always rewritten because the API never returns the secret.
                updated = await self._request('PATCH',
                                              f'/repos/{full_name}/hooks/{hook["id"]}',
                                              json=body)
                return 'updated' if updated is not None else 'failed'
        created = await self._request('POST',
                                      f'/repos/{full_name}/hooks',
                                      json={
                                          **body, 'name': 'web'
                                      })
        return 'created' if created is not None else 'failed'

    async def repo(self, full_name: str) -> dict[str, Any] | None:
        """
        Get a repository object.

        Parameters
        ----------
        full_name : str
            ``owner/name``.

        Returns
        -------
        dict[str, Any] | None
            Repository object, or ``None`` on failure.
        """
        result: dict[str, Any] | None = await self._get(f'/repos/{full_name}')
        return result

    async def workflows(self, full_name: str) -> list[dict[str, Any]]:
        """
        List the workflows of a repository.

        Parameters
        ----------
        full_name : str
            ``owner/name``.

        Returns
        -------
        list[dict[str, Any]]
            Workflow objects.
        """
        data = await self._get(f'/repos/{full_name}/actions/workflows', {'per_page': '100'})
        return list((data or {}).get('workflows', []))

    async def runs(self, full_name: str, pages: int = 1) -> list[dict[str, Any]]:
        """
        List the most recent workflow runs of a repository.

        Parameters
        ----------
        full_name : str
            ``owner/name``.
        pages : int
            Number of pages of 100 runs to fetch.

        Returns
        -------
        list[dict[str, Any]]
            Run objects, newest first.
        """
        runs: list[dict[str, Any]] = []
        for page in range(1, pages + 1):
            data = await self._get(f'/repos/{full_name}/actions/runs', {
                'page': str(page),
                'per_page': '100'
            })
            batch = (data or {}).get('workflow_runs', [])
            runs.extend(batch)
            if len(batch) < 100:  # ruff: ignore[magic-value-comparison]
                break
        return runs

    async def user_events(self, username: str) -> list[dict[str, Any]]:
        """
        List recent events performed by a user.

        Parameters
        ----------
        username : str
            User login.

        Returns
        -------
        list[dict[str, Any]]
            Event objects, newest first.
        """
        return list(await self._get(f'/users/{username}/events', {'per_page': '100'}) or [])

    async def involved_issues(self, username: str) -> list[dict[str, Any]]:
        """
        List issues and pull requests involving a user in repositories of other owners.

        Parameters
        ----------
        username : str
            User login.

        Returns
        -------
        list[dict[str, Any]]
            At most 50 search results, most recently updated first. Empty if the request fails.
        """
        data = await self._get(
            '/search/issues', {
                'order': 'desc',
                'per_page': '50',
                'q': f'involves:{username} -user:{username}',
                'sort': 'updated'
            })
        return list((data or {}).get('items', []))

    async def issue_comments(self, full_name: str, number: int,
                             since: datetime) -> list[dict[str, Any]]:
        """
        List comments on an issue or pull request.

        Parameters
        ----------
        full_name : str
            ``owner/name``.
        number : int
            Issue or pull request number.
        since : datetime
            Only comments updated at or after this time are returned.

        Returns
        -------
        list[dict[str, Any]]
            At most 100 comment objects. Empty if the request fails.
        """
        return list(await self._get(f'/repos/{full_name}/issues/{number}/comments', {
            'per_page': '100',
            'since': since.isoformat()
        }) or [])

    async def aclose(self) -> None:
        """Close the HTTP sessions, including the session of the provider."""
        await self._session.close()
        await self._public_session.close()
        await self._oauth_session.close()

    def use_token(self, token: str) -> None:
        """
        Authenticate later requests of the provider session with *token*.

        Parameters
        ----------
        token : str
            GitHub token.
        """
        self._session.headers['Authorization'] = f'token {token}'

    async def exchange_oauth_code(self, *, client_id: str, client_secret: str, code: str,
                                  redirect_uri: str) -> tuple[str, str] | None:
        """
        Exchange an OAuth authorization code for an access token.

        Parameters
        ----------
        client_id : str
            OAuth app client ID.
        client_secret : str
            OAuth app client secret.
        code : str
            Authorization code from the callback.
        redirect_uri : str
            Redirect URI used in the authorization request.

        Returns
        -------
        tuple[str, str] | None
            The token and its granted scopes, or ``None`` when GitHub rejects the code.
        """
        r = await self._oauth_session.post('https://github.com/login/oauth/access_token',
                                           headers={'Accept': 'application/json'},
                                           json={
                                               'client_id': client_id,
                                               'client_secret': client_secret,
                                               'code': code,
                                               'redirect_uri': redirect_uri
                                           },
                                           timeout=self._timeout)
        data = r.json() if r.ok else {}
        if not (token := data.get('access_token')):
            log.warning('GitHub rejected the OAuth code with error `%s`.',
                        data.get('error', r.status_code))
            return None
        return str(token), str(data.get('scope', ''))

    async def oauth_login(self, token: str) -> str | None:
        """
        Get the login of the user an OAuth token belongs to.

        Parameters
        ----------
        token : str
            GitHub OAuth token.

        Returns
        -------
        str | None
            The login, or ``None`` when the token is invalid.
        """
        r = await self._oauth_session.get(f'{self._base}/user',
                                          headers={
                                              'Accept': 'application/vnd.github+json',
                                              'Authorization': f'Bearer {token}'
                                          },
                                          timeout=self._timeout)
        return str(r.json()['login']) if r.ok else None

    async def social_preview(self, full_name: str) -> bytes | None:
        """
        Get the Open Graph preview image of a repository.

        The custom social preview is used when the repository has one. Only the GraphQL API reports
        the URL of a custom image. The image generated by GitHub is used when the GraphQL request
        does not return a URL.

        Parameters
        ----------
        full_name : str
            ``owner/name``.

        Returns
        -------
        bytes | None
            Image data, or ``None`` on failure.
        """
        r = await self._public_session.get(await self._open_graph_url(full_name)
                                           or f'https://opengraph.githubassets.com/1/{full_name}',
                                           timeout=self._timeout)
        return r.content if r.ok and r.content else None

    async def _open_graph_url(self, full_name: str) -> str | None:
        owner, name = full_name.split('/', 1)
        try:
            r = await self._public_session.post(
                f'{self._base}/graphql',
                headers={'Authorization': str(self._session.headers['Authorization'])},
                json={
                    'query': _OPEN_GRAPH_QUERY,
                    'variables': {
                        'name': name,
                        'owner': owner
                    }
                },
                timeout=self._timeout)
            data = r.json() if r.ok else None
        except niquests.RequestException:
            log.debug('Requesting the preview URL of `%s` failed.', full_name, exc_info=True)
            return None
        repository = ((data or {}).get('data') or {}).get('repository') or {}
        url: str | None = repository.get('openGraphImageUrl')
        log.debug('Preview URL of `%s` is `%s`.', full_name, url)
        return url
