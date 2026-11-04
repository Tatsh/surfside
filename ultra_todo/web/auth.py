"""Sign-in with passkeys (WebAuthn) and GitHub OAuth."""
from __future__ import annotations

from datetime import timedelta
from typing import TYPE_CHECKING, Annotated, Any, Literal, TypeAlias, cast
from urllib.parse import urlencode
import hmac
import logging
import secrets

from cryptography.fernet import Fernet, InvalidToken
from fastapi import APIRouter, Cookie, HTTPException, Response
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, Field
from sqlmodel import col, delete, func, select
from webauthn import (
    generate_authentication_options,
    generate_registration_options,
    verify_authentication_response,
    verify_registration_response,
)
from webauthn.helpers import (
    base64url_to_bytes,
    bytes_to_base64url,
    generate_user_handle,
    options_to_json_dict,
)
from webauthn.helpers.exceptions import (
    InvalidAuthenticationResponse,
    InvalidJSONStructure,
    InvalidRegistrationResponse,
)
from webauthn.helpers.structs import (
    AuthenticatorSelectionCriteria,
    PublicKeyCredentialDescriptor,
    ResidentKeyRequirement,
    UserVerificationRequirement,
)

from .deps import (
    SESSION_COOKIE,
    CurrentUserDep,
    RefresherDep,
    SessionDep,
    SettingsDep,
    UserDep,
    hash_token,
)
from .models import AuthChallenge, AuthSession, Credential, User, utc_now

if TYPE_CHECKING:
    from sqlmodel.ext.asyncio.session import AsyncSession

    from .settings import Settings

__all__ = ('GITHUB_SCOPES', 'CeremonyRequest', 'RegistrationRequest', 'decrypt_token',
           'encrypt_token', 'load_github_token', 'router')

log = logging.getLogger(__name__)

GITHUB_SCOPES = ('admin:repo_hook', 'public_repo', 'read:user')
"""Scopes requested when signing in with GitHub (webhooks, public repositories, and the profile).

:meta hide-value:
"""

_CHALLENGE_TTL = timedelta(minutes=5)
_OAUTH_COOKIE = 'ultra_todo_oauth_state'
_ChallengeKind: TypeAlias = Literal['authentication', 'oauth', 'registration']

router = APIRouter(prefix='/api/auth')
"""Sign-in routes.

:meta hide-value:
"""


class RegistrationRequest(BaseModel):
    """Body of ``POST /api/auth/register/options``."""

    display_name: str = Field(default='', max_length=100)
    """Name shown in the interface. Defaults to the user name."""
    name: str = Field(default='', max_length=64)
    """User name for a new account. Ignored when signed in."""
    registration_token: str = ''
    """Token required to create an account once a user exists."""


class CeremonyRequest(BaseModel):
    """Body of the ``verify`` endpoints."""

    challenge_id: str
    """Identifier returned by the matching ``options`` endpoint."""
    credential: dict[str, Any]
    """Credential produced by ``navigator.credentials``, in JSON form."""


def _user_json(user: User | None) -> dict[str, Any] | None:
    return None if user is None else {
        'display_name': user.display_name,
        'github_login': user.github_login,
        'id': user.id,
        'name': user.name
    }


def encrypt_token(settings: Settings, token: str) -> str:
    """
    Encrypt a GitHub token for storage.

    Parameters
    ----------
    settings : Settings
        Settings with the secret key.
    token : str
        Token.

    Returns
    -------
    str
        Encrypted token.
    """
    return Fernet(settings.secret_key.encode()).encrypt(token.encode()).decode()


def decrypt_token(settings: Settings, encrypted: str) -> str | None:
    """
    Decrypt a stored GitHub token.

    Parameters
    ----------
    settings : Settings
        Settings with the secret key.
    encrypted : str
        Encrypted token.

    Returns
    -------
    str | None
        The token, or ``None`` when there is no key, no token, or the key changed.
    """
    if not (settings.secret_key and encrypted):
        return None
    try:
        return Fernet(settings.secret_key.encode()).decrypt(encrypted.encode()).decode()
    except InvalidToken:
        log.warning('A stored GitHub token cannot be decrypted with the current secret key.')
        return None


async def load_github_token(session: AsyncSession, settings: Settings) -> str | None:
    """
    Get the OAuth token of the user linked to the tracked GitHub account.

    Parameters
    ----------
    session : AsyncSession
        Database session.
    settings : Settings
        Settings.

    Returns
    -------
    str | None
        The token, or ``None`` when no user has linked the tracked account.
    """
    user = (await session.exec(
        select(User).where(User.github_login == settings.github_username))).first()
    return decrypt_token(settings, user.github_token) if user else None


async def _user_count(session: AsyncSession) -> int:
    return (await session.exec(select(func.count()).select_from(User))).one()


async def _store_challenge(session: SessionDep, challenge: bytes, kind: _ChallengeKind,
                           **fields: Any) -> str:
    now = utc_now()
    await session.exec(delete(AuthChallenge).where(col(AuthChallenge.expires_at) <= now))
    challenge_id = secrets.token_urlsafe(24)
    session.add(
        AuthChallenge(challenge=bytes_to_base64url(challenge),
                      expires_at=now + _CHALLENGE_TTL,
                      id=challenge_id,
                      kind=kind,
                      **fields))
    await session.commit()
    return challenge_id


async def _take_challenge(session: SessionDep, challenge_id: str,
                          kind: _ChallengeKind) -> AuthChallenge:
    challenge = await session.get(AuthChallenge, challenge_id)
    if challenge is None or challenge.kind != kind or challenge.expires_at <= utc_now():
        raise HTTPException(status_code=400, detail='Unknown or expired challenge.')
    await session.delete(challenge)
    await session.commit()
    return challenge


async def _start_session(session: SessionDep, settings: SettingsDep, response: Response,
                         user: User) -> None:
    token = secrets.token_urlsafe(32)
    session.add(
        AuthSession(expires_at=utc_now() + timedelta(days=settings.session_days),
                    token_hash=hash_token(token),
                    user_id=cast('int', user.id)))
    await session.commit()
    response.set_cookie(SESSION_COOKIE,
                        token,
                        httponly=True,
                        max_age=settings.session_days * 86400,
                        samesite='lax',
                        secure=settings.secure_cookies)


@router.get('/state')
async def auth_state(session: SessionDep, settings: SettingsDep,
                     user: CurrentUserDep) -> dict[str, Any]:
    """
    Get the signed-in user and whether registration is open.

    Parameters
    ----------
    session : AsyncSession
        Database session.
    settings : Settings
        Settings.
    user : User | None
        Signed-in user.

    Returns
    -------
    dict[str, Any]
        ``user`` (or ``None``), ``github_oauth``, ``registration_open``, and ``first_user`` (no
        account exists).
    """
    users = await _user_count(session)
    return {
        'first_user': users == 0,
        'github_oauth': settings.github_oauth,
        'registration_open': users == 0 or bool(settings.registration_token),
        'user': _user_json(user),
    }


@router.get('/github/login')
async def github_login(session: SessionDep, settings: SettingsDep,
                       user: CurrentUserDep) -> RedirectResponse:
    """
    Redirect to GitHub to sign in, or to link GitHub to the signed-in user.

    Parameters
    ----------
    session : AsyncSession
        Database session.
    settings : Settings
        Settings.
    user : User | None
        Signed-in user.

    Returns
    -------
    RedirectResponse
        Redirect to the GitHub authorization page.

    Raises
    ------
    HTTPException
        When signing in with GitHub is not configured.
    """
    if not settings.github_oauth:
        raise HTTPException(status_code=404, detail='Signing in with GitHub is not configured.')
    state = await _store_challenge(session,
                                   secrets.token_bytes(16),
                                   'oauth',
                                   user_id=user.id if user else None)
    query = urlencode({
        'client_id': settings.github_client_id,
        'redirect_uri': settings.github_redirect_url,
        'scope': ' '.join(GITHUB_SCOPES),
        'state': state
    })
    response = RedirectResponse(f'https://github.com/login/oauth/authorize?{query}')
    response.set_cookie(_OAUTH_COOKIE,
                        state,
                        httponly=True,
                        max_age=int(_CHALLENGE_TTL.total_seconds()),
                        samesite='lax',
                        secure=settings.secure_cookies)
    return response


@router.get('/github/callback')
async def github_callback(
        refresher: RefresherDep,
        session: SessionDep,
        settings: SettingsDep,
        code: str = '',
        state: str = '',
        cookie_state: Annotated[str, Cookie(alias=_OAUTH_COOKIE)] = '') -> RedirectResponse:
    """
    Finish signing in with GitHub, then redirect to the application.

    A GitHub account already linked to a user signs the linked user in. When no account exists, the
    first account is created from the GitHub login. Errors are reported to the application in the
    ``auth_error`` query parameter.

    Parameters
    ----------
    refresher : Refresher
        Refresher. It switches to the new token when the token belongs to the tracked account.
    session : AsyncSession
        Database session.
    settings : Settings
        Settings.
    code : str
        Authorization code.
    state : str
        State from the authorization request.
    cookie_state : str
        State stored in the browser by :py:func:`github_login`.

    Returns
    -------
    RedirectResponse
        Redirect to ``/``.
    """
    def fail(message: str) -> RedirectResponse:
        response = RedirectResponse(f'/?{urlencode({"auth_error": message})}')
        response.delete_cookie(_OAUTH_COOKIE)
        return response

    if not settings.github_oauth:
        return fail('Signing in with GitHub is not configured.')
    if not state or not hmac.compare_digest(state, cookie_state):
        return fail('The GitHub sign-in request did not start in this browser.')
    try:
        challenge = await _take_challenge(session, state, 'oauth')
    except HTTPException:
        return fail('The GitHub sign-in request expired. Try again.')
    if (granted := await
            refresher.api.exchange_oauth_code(client_id=settings.github_client_id,
                                              client_secret=settings.github_client_secret,
                                              code=code,
                                              redirect_uri=settings.github_redirect_url)) is None:
        return fail('GitHub did not accept the sign-in.')
    token, scopes = granted
    if (login := await refresher.api.oauth_login(token)) is None:
        return fail('GitHub did not return the account.')
    linked = (await session.exec(select(User).where(User.github_login == login))).first()
    response = RedirectResponse('/')
    response.delete_cookie(_OAUTH_COOKIE)
    if challenge.user_id is not None:
        if linked is not None and linked.id != challenge.user_id:
            return fail(f'GitHub account {login} is linked to another user.')
        user = await session.get(User, challenge.user_id)
        if user is None:
            return fail('The user linking GitHub no longer exists.')
    elif linked is not None:
        user = linked
        await _start_session(session, settings, response, user)
    elif await _user_count(session) == 0:
        user = User(display_name=login,
                    handle=bytes_to_base64url(generate_user_handle()),
                    name=login)
        session.add(user)
        await session.commit()
        await session.refresh(user)
        await _start_session(session, settings, response, user)
    else:
        return fail(f'GitHub account {login} is not linked to a user. Sign in with a passkey and '
                    'connect GitHub from the account menu.')
    user.github_login = login
    user.github_scopes = scopes
    user.github_token = encrypt_token(settings, token)
    session.add(user)
    await session.commit()
    if login == settings.github_username:
        refresher.api.use_token(token)
    return response


@router.delete('/github', status_code=204)
async def github_unlink(refresher: RefresherDep, session: SessionDep, settings: SettingsDep,
                        user: UserDep) -> None:
    """
    Disconnect GitHub from the signed-in user.

    The server returns to the configured token when the user was linked to the tracked account.

    Parameters
    ----------
    refresher : Refresher
        Refresher.
    session : AsyncSession
        Database session.
    settings : Settings
        Settings.
    user : User
        Signed-in user.
    """
    if user.github_login == settings.github_username and settings.github_token:
        refresher.api.use_token(settings.github_token)
    user.github_login = None
    user.github_scopes = ''
    user.github_token = ''
    session.add(user)
    await session.commit()


@router.post('/register/options')
async def registration_options(body: RegistrationRequest, session: SessionDep,
                               settings: SettingsDep, user: CurrentUserDep) -> dict[str, Any]:
    """
    Start registering a passkey for a new account or for the signed-in user.

    Parameters
    ----------
    body : RegistrationRequest
        Request body.
    session : AsyncSession
        Database session.
    settings : Settings
        Settings.
    user : User | None
        Signed-in user.

    Returns
    -------
    dict[str, Any]
        ``challenge_id`` and the ``options`` for ``navigator.credentials.create``.

    Raises
    ------
    HTTPException
        When registration is closed, the token is wrong, or the user name is taken or empty.
    """
    exclude: list[PublicKeyCredentialDescriptor] = []
    if user is not None:
        name, display_name, handle = user.name, user.display_name, user.handle
        exclude = [
            PublicKeyCredentialDescriptor(id=base64url_to_bytes(c.id))
            for c in await session.exec(select(Credential).where(Credential.user_id == user.id))
        ]
    else:
        users = await _user_count(session)
        if users and not (settings.registration_token and hmac.compare_digest(
                body.registration_token, settings.registration_token)):
            raise HTTPException(status_code=403, detail='Registration is closed.')
        if not (name := body.name.strip()):
            raise HTTPException(status_code=422, detail='A user name is required.')
        if (await session.exec(select(User).where(User.name == name))).first():
            raise HTTPException(status_code=409, detail='The user name is taken.')
        display_name = body.display_name.strip() or name
        handle = bytes_to_base64url(generate_user_handle())
    options = generate_registration_options(authenticator_selection=AuthenticatorSelectionCriteria(
        resident_key=ResidentKeyRequirement.REQUIRED,
        user_verification=UserVerificationRequirement.PREFERRED),
                                            exclude_credentials=exclude,
                                            rp_id=settings.rp_id,
                                            rp_name='ultra-todo',
                                            user_display_name=display_name,
                                            user_id=base64url_to_bytes(handle),
                                            user_name=name)
    challenge_id = await _store_challenge(session,
                                          options.challenge,
                                          'registration',
                                          user_display_name=display_name,
                                          user_handle=handle,
                                          user_id=user.id if user else None,
                                          user_name=name)
    return {'challenge_id': challenge_id, 'options': options_to_json_dict(options)}


@router.post('/register/verify')
async def registration_verify(body: CeremonyRequest, response: Response, session: SessionDep,
                              settings: SettingsDep, user: CurrentUserDep) -> dict[str, Any]:
    """
    Finish registering a passkey and sign in.

    Parameters
    ----------
    body : CeremonyRequest
        Request body.
    response : Response
        Response, used to set the session cookie.
    session : AsyncSession
        Database session.
    settings : Settings
        Settings.
    user : User | None
        Signed-in user.

    Returns
    -------
    dict[str, Any]
        The signed-in ``user``.

    Raises
    ------
    HTTPException
        When the challenge or the credential is invalid, or the user name was taken meanwhile.
    """
    challenge = await _take_challenge(session, body.challenge_id, 'registration')
    try:
        verified = verify_registration_response(credential=body.credential,
                                                expected_challenge=base64url_to_bytes(
                                                    challenge.challenge),
                                                expected_origin=list(settings.origins),
                                                expected_rp_id=settings.rp_id)
    except (InvalidJSONStructure, InvalidRegistrationResponse) as e:
        raise HTTPException(status_code=400, detail=f'Invalid passkey: {e}') from e
    if challenge.user_id is not None:
        if user is None or user.id != challenge.user_id:
            raise HTTPException(status_code=400, detail='The challenge belongs to another user.')
        owner = user
    else:
        if (await session.exec(select(User).where(User.name == challenge.user_name))).first():
            raise HTTPException(status_code=409, detail='The user name is taken.')
        owner = User(display_name=challenge.user_display_name,
                     handle=challenge.user_handle,
                     name=challenge.user_name)
        session.add(owner)
        await session.commit()
        await session.refresh(owner)
    session.add(
        Credential(backed_up=verified.credential_backed_up,
                   id=bytes_to_base64url(verified.credential_id),
                   public_key=bytes_to_base64url(verified.credential_public_key),
                   sign_count=verified.sign_count,
                   transports=list((body.credential.get('response') or {}).get('transports') or []),
                   user_id=cast('int', owner.id)))
    await session.commit()
    if user is None:
        await _start_session(session, settings, response, owner)
    return {'user': _user_json(owner)}


@router.post('/login/options')
async def login_options(session: SessionDep, settings: SettingsDep) -> dict[str, Any]:
    """
    Start signing in with a discoverable passkey.

    Parameters
    ----------
    session : AsyncSession
        Database session.
    settings : Settings
        Settings.

    Returns
    -------
    dict[str, Any]
        ``challenge_id`` and the ``options`` for ``navigator.credentials.get``.
    """
    options = generate_authentication_options(
        rp_id=settings.rp_id, user_verification=UserVerificationRequirement.PREFERRED)
    challenge_id = await _store_challenge(session, options.challenge, 'authentication')
    return {'challenge_id': challenge_id, 'options': options_to_json_dict(options)}


@router.post('/login/verify')
async def login_verify(body: CeremonyRequest, response: Response, session: SessionDep,
                       settings: SettingsDep) -> dict[str, Any]:
    """
    Finish signing in.

    Parameters
    ----------
    body : CeremonyRequest
        Request body.
    response : Response
        Response, used to set the session cookie.
    session : AsyncSession
        Database session.
    settings : Settings
        Settings.

    Returns
    -------
    dict[str, Any]
        The signed-in ``user``.

    Raises
    ------
    HTTPException
        When the challenge, the credential, or the signature is invalid.
    """
    challenge = await _take_challenge(session, body.challenge_id, 'authentication')
    credential = await session.get(Credential, str(body.credential.get('id', '')))
    if credential is None:
        raise HTTPException(status_code=401, detail='Unknown passkey.')
    try:
        verified = verify_authentication_response(
            credential=body.credential,
            credential_current_sign_count=credential.sign_count,
            credential_public_key=base64url_to_bytes(credential.public_key),
            expected_challenge=base64url_to_bytes(challenge.challenge),
            expected_origin=list(settings.origins),
            expected_rp_id=settings.rp_id)
    except (InvalidAuthenticationResponse, InvalidJSONStructure) as e:
        raise HTTPException(status_code=401, detail=f'Invalid passkey: {e}') from e
    credential.backed_up = verified.credential_backed_up
    credential.last_used_at = utc_now()
    credential.sign_count = verified.new_sign_count
    session.add(credential)
    await session.commit()
    if (user := await session.get(User, credential.user_id)) is None:
        raise HTTPException(status_code=401, detail='Unknown user.')
    await _start_session(session, settings, response, user)
    return {'user': _user_json(user)}


@router.post('/logout', status_code=204)
async def logout(response: Response,
                 session: SessionDep,
                 token: Annotated[str | None, Cookie(alias=SESSION_COOKIE)] = None) -> None:
    """
    Sign out by deleting the current session.

    Parameters
    ----------
    response : Response
        Response, used to clear the session cookie.
    session : AsyncSession
        Database session.
    token : str | None
        Session cookie value.
    """
    if token and (auth := await session.get(AuthSession, hash_token(token))) is not None:
        await session.delete(auth)
        await session.commit()
    response.delete_cookie(SESSION_COOKIE)


@router.get('/credentials')
async def list_credentials(session: SessionDep, user: UserDep) -> list[dict[str, Any]]:
    """
    List the passkeys of the signed-in user.

    Parameters
    ----------
    session : AsyncSession
        Database session.
    user : User
        Signed-in user.

    Returns
    -------
    list[dict[str, Any]]
        Passkeys without their public keys.
    """
    credentials = await session.exec(
        select(Credential).where(Credential.user_id == user.id).order_by(col(
            Credential.created_at)))
    return [c.model_dump(mode='json', exclude={'public_key', 'user_id'}) for c in credentials]


@router.delete('/credentials/{credential_id}', status_code=204)
async def delete_credential(credential_id: str, session: SessionDep, user: UserDep) -> None:
    """
    Remove a passkey of the signed-in user. The last passkey cannot be removed.

    Parameters
    ----------
    credential_id : str
        Credential ID.
    session : AsyncSession
        Database session.
    user : User
        Signed-in user.

    Raises
    ------
    HTTPException
        When the passkey does not exist or is the last one.
    """
    credential = await session.get(Credential, credential_id)
    if credential is None or credential.user_id != user.id:
        raise HTTPException(status_code=404, detail='Passkey not found.')
    count = (await session.exec(
        select(func.count()).select_from(Credential).where(Credential.user_id == user.id))).one()
    if count <= 1:
        raise HTTPException(status_code=409, detail='The last passkey cannot be removed.')
    await session.delete(credential)
    await session.commit()
