from __future__ import annotations

from dataclasses import replace
from datetime import timedelta
from typing import TYPE_CHECKING, Any, cast
from urllib.parse import parse_qs, urlparse
import logging

from cryptography.fernet import Fernet
from sqlmodel import select
from webauthn.helpers import bytes_to_base64url
from webauthn.helpers.exceptions import InvalidAuthenticationResponse, InvalidRegistrationResponse
import pytest

from conftest import add_session, add_user, db_call
from ultra_todo.web.auth import decrypt_token, encrypt_token
from ultra_todo.web.deps import SESSION_COOKIE, hash_token
from ultra_todo.web.models import AuthChallenge, AuthSession, Credential, User, utc_now

if TYPE_CHECKING:
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from pytest_mock import MockerFixture
    from sqlmodel.ext.asyncio.session import AsyncSession

    from ultra_todo.web import Settings

CREDENTIAL_ID = bytes_to_base64url(b'cred-1')
PUBLIC_KEY = bytes_to_base64url(b'public-key')


def state(client: TestClient) -> Any:
    return cast('FastAPI', client.app).state


def get_user(client: TestClient, name: str) -> User | None:
    async def query(session: AsyncSession) -> User | None:
        return (await session.exec(select(User).where(User.name == name))).first()

    return db_call(client, query)


def count_rows(client: TestClient, model: type[Any]) -> int:
    async def query(session: AsyncSession) -> int:
        return len((await session.exec(select(model))).all())

    return db_call(client, query)


def add_credential(client: TestClient, user_id: int, id_: str = CREDENTIAL_ID) -> None:
    async def insert(session: AsyncSession) -> None:
        session.add(Credential(id=id_, public_key=PUBLIC_KEY, sign_count=1, user_id=user_id))
        await session.commit()

    db_call(client, insert)


def add_challenge(client: TestClient, id_: str, kind: str, minutes: int) -> None:
    async def insert(session: AsyncSession) -> None:
        session.add(
            AuthChallenge(challenge=bytes_to_base64url(b'challenge'),
                          expires_at=utc_now() + timedelta(minutes=minutes),
                          id=id_,
                          kind=kind))
        await session.commit()

    db_call(client, insert)


def mock_registration(mocker: MockerFixture) -> Any:
    return mocker.patch('ultra_todo.web.auth.verify_registration_response',
                        return_value=mocker.Mock(credential_backed_up=True,
                                                 credential_id=b'cred-1',
                                                 credential_public_key=b'public-key',
                                                 sign_count=0))


def register(client: TestClient, **body: Any) -> Any:
    return client.post('/api/auth/register/options', json=body)


def verify_registration(client: TestClient, challenge_id: str) -> Any:
    return client.post('/api/auth/register/verify',
                       json={
                           'challenge_id': challenge_id,
                           'credential': {
                               'id': CREDENTIAL_ID,
                               'response': {
                                   'transports': ['internal']
                               }
                           }
                       })


def test_auth_state_without_users(web_client: TestClient) -> None:
    assert web_client.get('/api/auth/state').json() == {
        'first_user': True,
        'github_oauth': False,
        'registration_open': True,
        'user': None
    }


def test_auth_state_signed_in(signed_in_client: TestClient) -> None:
    user = signed_in_client.get('/api/auth/state').json()
    assert user['first_user'] is False
    assert user['registration_open'] is False
    assert user['user'] == {'display_name': 'tatsh', 'github_login': None, 'id': 1, 'name': 'tatsh'}


def test_registration_token_opens_registration(web_client: TestClient) -> None:
    add_user(web_client, 'alice')
    state(web_client).settings = replace(state(web_client).settings, registration_token='tok')
    assert web_client.get('/api/auth/state').json()['registration_open'] is True
    assert register(web_client, name='bob', registration_token='wrong').status_code == 403
    response = register(web_client, name='bob', registration_token='tok')
    assert response.status_code == 200
    assert response.json()['options']['user']['name'] == 'bob'


def test_register_first_user(web_client: TestClient, mocker: MockerFixture) -> None:
    verify = mock_registration(mocker)
    options = register(web_client, display_name=' Alice ', name=' alice ').json()
    assert options['options']['user']['displayName'] == 'Alice'
    assert options['options']['rp'] == {'id': 'localhost', 'name': 'ultra-todo'}
    response = verify_registration(web_client, options['challenge_id'])
    assert response.status_code == 200
    assert response.json()['user']['name'] == 'alice'
    assert response.json()['user']['display_name'] == 'Alice'
    assert SESSION_COOKIE in response.cookies
    assert verify.call_args.kwargs['expected_origin'] == [
        'http://localhost:3000', 'http://localhost:8000'
    ]
    assert verify.call_args.kwargs['expected_rp_id'] == 'localhost'
    assert web_client.get('/api/auth/state').json()['user']['name'] == 'alice'
    credentials = web_client.get('/api/auth/credentials').json()
    assert len(credentials) == 1
    assert credentials[0]['id'] == CREDENTIAL_ID
    assert credentials[0]['backed_up'] is True
    assert credentials[0]['transports'] == ['internal']
    assert 'public_key' not in credentials[0]
    assert 'user_id' not in credentials[0]
    again = verify_registration(web_client, options['challenge_id'])
    assert again.status_code == 400
    assert again.json() == {'detail': 'Unknown or expired challenge.'}


def test_register_display_name_defaults_to_name(web_client: TestClient) -> None:
    options = register(web_client, name='alice').json()
    assert options['options']['user']['displayName'] == 'alice'


def test_register_closed_once_a_user_exists(web_client: TestClient) -> None:
    add_user(web_client, 'alice')
    response = register(web_client, name='bob')
    assert response.status_code == 403
    assert response.json() == {'detail': 'Registration is closed.'}


def test_register_requires_name(web_client: TestClient) -> None:
    response = register(web_client, name='   ')
    assert response.status_code == 422
    assert response.json() == {'detail': 'A user name is required.'}


def test_register_name_taken(web_client: TestClient) -> None:
    add_user(web_client, 'alice')
    state(web_client).settings = replace(state(web_client).settings, registration_token='tok')
    response = register(web_client, name='alice', registration_token='tok')
    assert response.status_code == 409
    assert response.json() == {'detail': 'The user name is taken.'}


def test_register_name_taken_before_verification(web_client: TestClient,
                                                 mocker: MockerFixture) -> None:
    mock_registration(mocker)
    challenge_id = register(web_client, name='bob').json()['challenge_id']
    add_user(web_client, 'bob')
    response = verify_registration(web_client, challenge_id)
    assert response.status_code == 409
    assert response.json() == {'detail': 'The user name is taken.'}
    assert count_rows(web_client, Credential) == 0


def test_register_invalid_passkey(web_client: TestClient, mocker: MockerFixture) -> None:
    mocker.patch('ultra_todo.web.auth.verify_registration_response',
                 side_effect=InvalidRegistrationResponse('bad attestation'))
    challenge_id = register(web_client, name='alice').json()['challenge_id']
    response = verify_registration(web_client, challenge_id)
    assert response.status_code == 400
    assert response.json() == {'detail': 'Invalid passkey: bad attestation'}
    assert get_user(web_client, 'alice') is None


def test_signed_in_user_adds_passkey(signed_in_client: TestClient, mocker: MockerFixture) -> None:
    mock_registration(mocker)
    add_credential(signed_in_client, 1, id_=bytes_to_base64url(b'old'))
    options = register(signed_in_client, name='ignored').json()
    assert options['options']['user']['name'] == 'tatsh'
    assert options['options']['excludeCredentials'] == [{
        'id': bytes_to_base64url(b'old'),
        'type': 'public-key'
    }]
    response = verify_registration(signed_in_client, options['challenge_id'])
    assert response.status_code == 200
    assert response.json()['user']['name'] == 'tatsh'
    assert SESSION_COOKIE not in response.cookies
    assert count_rows(signed_in_client, Credential) == 2
    assert count_rows(signed_in_client, User) == 1


def test_registration_challenge_of_another_user(signed_in_client: TestClient,
                                                mocker: MockerFixture) -> None:
    mock_registration(mocker)
    challenge_id = register(signed_in_client).json()['challenge_id']
    signed_in_client.cookies.clear()
    response = verify_registration(signed_in_client, challenge_id)
    assert response.status_code == 400
    assert response.json() == {'detail': 'The challenge belongs to another user.'}


@pytest.mark.parametrize(('kind', 'minutes'), [('authentication', 5), ('registration', -1)])
def test_registration_rejects_wrong_or_expired_challenge(web_client: TestClient, kind: str,
                                                         minutes: int) -> None:
    add_challenge(web_client, 'c1', kind, minutes)
    response = verify_registration(web_client, 'c1')
    assert response.status_code == 400
    assert response.json() == {'detail': 'Unknown or expired challenge.'}


def test_options_delete_expired_challenges(web_client: TestClient) -> None:
    add_challenge(web_client, 'old', 'authentication', -1)
    response = web_client.post('/api/auth/login/options')
    assert response.status_code == 200
    assert response.json()['options']['rpId'] == 'localhost'

    async def ids(session: AsyncSession) -> list[str]:
        return [c.id for c in (await session.exec(select(AuthChallenge))).all()]

    assert db_call(web_client, ids) == [response.json()['challenge_id']]


def login(client: TestClient, credential_id: str = CREDENTIAL_ID) -> Any:
    challenge_id = client.post('/api/auth/login/options').json()['challenge_id']
    return client.post('/api/auth/login/verify',
                       json={
                           'challenge_id': challenge_id,
                           'credential': {
                               'id': credential_id
                           }
                       })


def test_login(web_client: TestClient, mocker: MockerFixture) -> None:
    verify = mocker.patch('ultra_todo.web.auth.verify_authentication_response',
                          return_value=mocker.Mock(credential_backed_up=True, new_sign_count=7))
    add_credential(web_client, add_user(web_client, 'alice'))
    response = login(web_client)
    assert response.status_code == 200
    assert response.json()['user']['name'] == 'alice'
    assert SESSION_COOKIE in response.cookies
    assert verify.call_args.kwargs['credential_current_sign_count'] == 1
    assert verify.call_args.kwargs['credential_public_key'] == b'public-key'
    assert verify.call_args.kwargs['expected_challenge'] != b''

    async def credential(session: AsyncSession) -> Credential | None:
        return await session.get(Credential, CREDENTIAL_ID)

    stored = db_call(web_client, credential)
    assert stored is not None
    assert stored.sign_count == 7
    assert stored.backed_up is True
    assert stored.last_used_at is not None
    assert web_client.get('/api/auth/state').json()['user']['name'] == 'alice'


def test_login_unknown_passkey(web_client: TestClient) -> None:
    response = login(web_client, 'missing')
    assert response.status_code == 401
    assert response.json() == {'detail': 'Unknown passkey.'}


def test_login_invalid_passkey(web_client: TestClient, mocker: MockerFixture) -> None:
    mocker.patch('ultra_todo.web.auth.verify_authentication_response',
                 side_effect=InvalidAuthenticationResponse('bad signature'))
    add_credential(web_client, add_user(web_client, 'alice'))
    response = login(web_client)
    assert response.status_code == 401
    assert response.json() == {'detail': 'Invalid passkey: bad signature'}
    assert SESSION_COOKIE not in response.cookies


def test_login_credential_without_user(web_client: TestClient, mocker: MockerFixture) -> None:
    mocker.patch('ultra_todo.web.auth.verify_authentication_response',
                 return_value=mocker.Mock(credential_backed_up=False, new_sign_count=2))
    add_credential(web_client, 99)
    response = login(web_client)
    assert response.status_code == 401
    assert response.json() == {'detail': 'Unknown user.'}


def test_login_rejects_registration_challenge(web_client: TestClient) -> None:
    challenge_id = register(web_client, name='alice').json()['challenge_id']
    response = web_client.post('/api/auth/login/verify',
                               json={
                                   'challenge_id': challenge_id,
                                   'credential': {}
                               })
    assert response.status_code == 400


def test_logout(signed_in_client: TestClient) -> None:
    response = signed_in_client.post('/api/auth/logout')
    assert response.status_code == 204
    assert count_rows(signed_in_client, AuthSession) == 0
    assert signed_in_client.get('/api/projects').status_code == 401


@pytest.mark.parametrize('token', [None, 'unknown'])
def test_logout_without_session(signed_in_client: TestClient, token: str | None) -> None:
    signed_in_client.cookies.clear()
    if token:
        signed_in_client.cookies.set(SESSION_COOKIE, token)
    assert signed_in_client.post('/api/auth/logout').status_code == 204
    assert count_rows(signed_in_client, AuthSession) == 1


def test_expired_session_is_deleted(web_client: TestClient) -> None:
    add_session(web_client, add_user(web_client, 'alice'), 'expired', days=-1)
    web_client.cookies.set(SESSION_COOKIE, 'expired')
    assert web_client.get('/api/auth/state').json()['user'] is None
    assert web_client.get('/api/projects').status_code == 401

    async def session_row(session: AsyncSession) -> AuthSession | None:
        return await session.get(AuthSession, hash_token('expired'))

    assert db_call(web_client, session_row) is None


def test_delete_credential(signed_in_client: TestClient) -> None:
    add_credential(signed_in_client, 1)
    add_credential(signed_in_client, 1, id_='second')
    add_credential(signed_in_client, add_user(signed_in_client, 'alice'), id_='other')
    assert signed_in_client.delete('/api/auth/credentials/missing').status_code == 404
    other = signed_in_client.delete('/api/auth/credentials/other')
    assert other.status_code == 404
    assert other.json() == {'detail': 'Passkey not found.'}
    assert signed_in_client.delete('/api/auth/credentials/second').status_code == 204
    last = signed_in_client.delete(f'/api/auth/credentials/{CREDENTIAL_ID}')
    assert last.status_code == 409
    assert last.json() == {'detail': 'The last passkey cannot be removed.'}
    assert [c['id']
            for c in signed_in_client.get('/api/auth/credentials').json()] == [CREDENTIAL_ID]
    assert count_rows(signed_in_client, Credential) == 2


def test_encrypt_and_decrypt_token(web_settings: Settings,
                                   caplog: pytest.LogCaptureFixture) -> None:
    settings = replace(web_settings, secret_key=Fernet.generate_key().decode())
    encrypted = encrypt_token(settings, 'gho_secret')
    assert encrypted != 'gho_secret'
    assert decrypt_token(settings, encrypted) == 'gho_secret'
    assert decrypt_token(settings, '') is None
    assert decrypt_token(web_settings, encrypted) is None
    other = replace(web_settings, secret_key=Fernet.generate_key().decode())
    with caplog.at_level(logging.WARNING):
        assert decrypt_token(other, encrypted) is None
    assert caplog.messages == [
        'A stored GitHub token cannot be decrypted with the current secret key.'
    ]


def enable_oauth(client: TestClient) -> Settings:
    settings: Settings = replace(state(client).settings,
                                 github_client_id='client-id',
                                 github_client_secret='client-secret',
                                 secret_key=Fernet.generate_key().decode())
    state(client).settings = settings
    return settings


def mock_github(client: TestClient, mocker: MockerFixture, login_: str | None = 'Tatsh') -> Any:
    api = state(client).refresher.api
    mocker.patch.object(api, 'exchange_oauth_code', return_value=('gho_token', 'repo,read:user'))
    mocker.patch.object(api, 'oauth_login', return_value=login_)
    return mocker.patch.object(api, 'use_token')


def start_oauth(client: TestClient) -> str:
    response = client.get('/api/auth/github/login', follow_redirects=False)
    assert response.status_code == 307
    return parse_qs(urlparse(response.headers['location']).query)['state'][0]


def callback(client: TestClient, state_: str) -> Any:
    return client.get('/api/auth/github/callback',
                      params={
                          'code': 'code',
                          'state': state_
                      },
                      follow_redirects=False)


def auth_error(response: Any) -> str | None:
    assert response.status_code == 307
    errors = parse_qs(urlparse(response.headers['location']).query).get('auth_error')
    return errors[0] if errors else None


def test_github_login_not_configured(web_client: TestClient) -> None:
    response = web_client.get('/api/auth/github/login', follow_redirects=False)
    assert response.status_code == 404
    assert response.json() == {'detail': 'Signing in with GitHub is not configured.'}


def test_github_login_redirects(web_client: TestClient) -> None:
    enable_oauth(web_client)
    assert web_client.get('/api/auth/state').json()['github_oauth'] is True
    response = web_client.get('/api/auth/github/login', follow_redirects=False)
    location = urlparse(response.headers['location'])
    query = parse_qs(location.query)
    assert f'{location.scheme}://{location.netloc}{location.path}' == (
        'https://github.com/login/oauth/authorize')
    assert query['client_id'] == ['client-id']
    assert query['redirect_uri'] == ['http://localhost:3000/api/auth/github/callback']
    assert query['scope'] == ['admin:repo_hook public_repo read:user']
    assert response.cookies['ultra_todo_oauth_state'] == query['state'][0]

    async def challenge(session: AsyncSession) -> AuthChallenge | None:
        return await session.get(AuthChallenge, query['state'][0])

    stored = db_call(web_client, challenge)
    assert stored is not None
    assert stored.kind == 'oauth'
    assert stored.user_id is None


def test_github_callback_not_configured(web_client: TestClient) -> None:
    assert auth_error(callback(web_client, 'state')) == 'Signing in with GitHub is not configured.'


@pytest.mark.parametrize('state_', ['', 'other'])
def test_github_callback_state_mismatch(web_client: TestClient, state_: str) -> None:
    enable_oauth(web_client)
    start_oauth(web_client)
    assert auth_error(callback(
        web_client, state_)) == 'The GitHub sign-in request did not start in this browser.'


def test_github_callback_unknown_challenge(web_client: TestClient) -> None:
    enable_oauth(web_client)
    web_client.cookies.set('ultra_todo_oauth_state', 'unknown')
    assert auth_error(callback(web_client,
                               'unknown')) == 'The GitHub sign-in request expired. Try again.'


def test_github_callback_code_rejected(web_client: TestClient, mocker: MockerFixture) -> None:
    settings = enable_oauth(web_client)
    mock_github(web_client, mocker)
    exchange = mocker.patch.object(state(web_client).refresher.api,
                                   'exchange_oauth_code',
                                   return_value=None)
    assert auth_error(callback(web_client,
                               start_oauth(web_client))) == 'GitHub did not accept the sign-in.'
    exchange.assert_awaited_once_with(client_id='client-id',
                                      client_secret='client-secret',
                                      code='code',
                                      redirect_uri=settings.github_redirect_url)


def test_github_callback_login_lookup_fails(web_client: TestClient, mocker: MockerFixture) -> None:
    enable_oauth(web_client)
    mock_github(web_client, mocker, None)
    assert auth_error(callback(web_client,
                               start_oauth(web_client))) == 'GitHub did not return the account.'


def test_github_callback_creates_first_user(web_client: TestClient, mocker: MockerFixture) -> None:
    settings = enable_oauth(web_client)
    use_token = mock_github(web_client, mocker)
    response = callback(web_client, start_oauth(web_client))
    assert response.headers['location'] == '/'
    assert SESSION_COOKIE in response.cookies
    use_token.assert_called_once_with('gho_token')
    user = get_user(web_client, 'Tatsh')
    assert user is not None
    assert user.github_login == 'Tatsh'
    assert user.github_scopes == 'repo,read:user'
    assert decrypt_token(settings, user.github_token) == 'gho_token'
    assert web_client.get('/api/auth/state').json()['user']['github_login'] == 'Tatsh'


def test_github_callback_signs_in_linked_user(web_client: TestClient,
                                              mocker: MockerFixture) -> None:
    enable_oauth(web_client)
    use_token = mock_github(web_client, mocker, 'someone')
    add_user(web_client, 'alice', github_login='someone')
    response = callback(web_client, start_oauth(web_client))
    assert auth_error(response) is None
    assert SESSION_COOKIE in response.cookies
    use_token.assert_not_called()
    assert web_client.get('/api/auth/state').json()['user']['name'] == 'alice'


def test_github_callback_not_linked(web_client: TestClient, mocker: MockerFixture) -> None:
    enable_oauth(web_client)
    mock_github(web_client, mocker)
    add_user(web_client, 'alice')
    assert auth_error(callback(web_client, start_oauth(web_client))) == (
        'GitHub account Tatsh is not linked to a user. Sign in with a passkey and connect GitHub '
        'from the account menu.')
    assert count_rows(web_client, AuthSession) == 0


def test_github_callback_links_signed_in_user(signed_in_client: TestClient,
                                              mocker: MockerFixture) -> None:
    enable_oauth(signed_in_client)
    use_token = mock_github(signed_in_client, mocker)
    response = callback(signed_in_client, start_oauth(signed_in_client))
    assert auth_error(response) is None
    assert SESSION_COOKIE not in response.cookies
    use_token.assert_called_once_with('gho_token')
    user = get_user(signed_in_client, 'tatsh')
    assert user is not None
    assert user.github_login == 'Tatsh'
    assert count_rows(signed_in_client, AuthSession) == 1


def test_github_callback_linked_to_another_user(signed_in_client: TestClient,
                                                mocker: MockerFixture) -> None:
    enable_oauth(signed_in_client)
    mock_github(signed_in_client, mocker)
    add_user(signed_in_client, 'alice', github_login='Tatsh')
    assert auth_error(callback(
        signed_in_client,
        start_oauth(signed_in_client))) == 'GitHub account Tatsh is linked to another user.'


def test_github_callback_linking_user_deleted(signed_in_client: TestClient,
                                              mocker: MockerFixture) -> None:
    enable_oauth(signed_in_client)
    mock_github(signed_in_client, mocker)
    state_ = start_oauth(signed_in_client)

    async def delete_user(session: AsyncSession) -> None:
        await session.delete(await session.get(User, 1))
        await session.commit()

    db_call(signed_in_client, delete_user)
    assert auth_error(callback(signed_in_client,
                               state_)) == 'The user linking GitHub no longer exists.'


@pytest.mark.parametrize(('github_login', 'github_token', 'restored'), [
    ('Tatsh', 'token', True),
    ('Tatsh', '', False),
    ('someone', 'token', False),
])
def test_github_unlink(
        signed_in_client: TestClient, mocker: MockerFixture, github_login: str, github_token: str,
        restored: bool) -> None:  # ruff: ignore[boolean-annotated-positional-parameter]
    state(signed_in_client).settings = replace(state(signed_in_client).settings,
                                               github_token=github_token)
    use_token = mocker.patch.object(state(signed_in_client).refresher.api, 'use_token')

    async def link(session: AsyncSession) -> None:
        user = await session.get(User, 1)
        assert user is not None
        user.github_login = github_login
        user.github_scopes = 'repo'
        user.github_token = 'encrypted'
        session.add(user)
        await session.commit()

    db_call(signed_in_client, link)
    assert signed_in_client.delete('/api/auth/github').status_code == 204
    assert use_token.called is restored
    if restored:
        use_token.assert_called_once_with('token')
    user = get_user(signed_in_client, 'tatsh')
    assert user is not None
    assert (user.github_login, user.github_scopes, user.github_token) == (None, '', '')
