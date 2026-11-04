"""FastAPI dependencies."""
from __future__ import annotations

from collections.abc import AsyncIterator  # ruff: ignore[typing-only-standard-library-import]
from typing import Annotated
import hashlib

from fastapi import Cookie, Depends, HTTPException, Request
from sqlmodel.ext.asyncio.session import AsyncSession

from .models import AuthSession, User, utc_now
from .refresher import Refresher
from .settings import Settings

__all__ = ('SESSION_COOKIE', 'CurrentUserDep', 'RefresherDep', 'SessionDep', 'SettingsDep',
           'UserDep', 'get_current_user', 'get_refresher', 'get_session', 'get_settings',
           'hash_token', 'require_user')

SESSION_COOKIE = 'ultra_todo_session'
"""Name of the session cookie.

:meta hide-value:
"""


def hash_token(token: str) -> str:
    """
    Hash a session token for storage.

    Parameters
    ----------
    token : str
        Session token.

    Returns
    -------
    str
        SHA-256 hex digest.
    """
    return hashlib.sha256(token.encode()).hexdigest()


async def get_session(request: Request) -> AsyncIterator[AsyncSession]:
    """
    Yield a database session.

    Parameters
    ----------
    request : Request
        Request.

    Yields
    ------
    AsyncSession
        Database session.
    """
    async with request.app.state.db.sessionmaker() as session:
        yield session  # ruff: ignore[yield-in-context-manager-in-async-generator]


def get_refresher(request: Request) -> Refresher:
    """
    Get the refresher.

    Parameters
    ----------
    request : Request
        Request.

    Returns
    -------
    Refresher
        Refresher.
    """
    refresher: Refresher = request.app.state.refresher
    return refresher


def get_settings(request: Request) -> Settings:
    """
    Get the settings.

    Parameters
    ----------
    request : Request
        Request.

    Returns
    -------
    Settings
        Settings.
    """
    settings: Settings = request.app.state.settings
    return settings


SessionDep = Annotated[AsyncSession, Depends(get_session)]
"""Database session dependency.

:meta hide-value:
"""


async def get_current_user(
        session: SessionDep,
        token: Annotated[str | None, Cookie(alias=SESSION_COOKIE)] = None) -> User | None:
    """
    Get the signed-in user from the session cookie.

    Parameters
    ----------
    session : AsyncSession
        Database session.
    token : str | None
        Session cookie value.

    Returns
    -------
    User | None
        The user, or ``None`` when the cookie is missing, unknown, or expired.
    """
    if not token or (auth := await session.get(AuthSession, hash_token(token))) is None:
        return None
    if auth.expires_at <= utc_now():
        await session.delete(auth)
        await session.commit()
        return None
    return await session.get(User, auth.user_id)


CurrentUserDep = Annotated[User | None, Depends(get_current_user)]
"""Optional signed-in user dependency.

:meta hide-value:
"""


def require_user(user: CurrentUserDep) -> User:
    """
    Require a signed-in user.

    Parameters
    ----------
    user : User | None
        Signed-in user.

    Returns
    -------
    User
        The user.

    Raises
    ------
    HTTPException
        When no user is signed in.
    """
    if user is None:
        raise HTTPException(status_code=401, detail='Sign in required.')
    return user


RefresherDep = Annotated[Refresher, Depends(get_refresher)]
"""Refresher dependency.

:meta hide-value:
"""
SettingsDep = Annotated[Settings, Depends(get_settings)]
"""Settings dependency.

:meta hide-value:
"""
UserDep = Annotated[User, Depends(require_user)]
"""Required signed-in user dependency.

:meta hide-value:
"""
