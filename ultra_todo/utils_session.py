"""Session utilities shared across modules."""
from __future__ import annotations

__all__ = ('mount_retry',)

from http import HTTPStatus
from typing import TYPE_CHECKING

from requests.adapters import HTTPAdapter
from urllib3 import Retry

if TYPE_CHECKING:
    import requests


def mount_retry(session: requests.Session) -> requests.Session:
    """
    Mount a retry adapter on a :py:class:`~requests.Session`.

    Parameters
    ----------
    session : requests.Session
        The session to mount the retry adapter on.

    Returns
    -------
    requests.Session
        The same session with the retry adapter mounted.
    """
    session.mount(
        'https://',
        HTTPAdapter(max_retries=Retry(backoff_factor=2.5,
                                      status_forcelist=(HTTPStatus.FORBIDDEN,
                                                        HTTPStatus.TOO_MANY_REQUESTS,
                                                        HTTPStatus.INTERNAL_SERVER_ERROR,
                                                        HTTPStatus.BAD_GATEWAY,
                                                        HTTPStatus.SERVICE_UNAVAILABLE,
                                                        HTTPStatus.GATEWAY_TIMEOUT))))
    return session
