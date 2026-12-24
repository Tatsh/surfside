from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, Any
import hashlib
import hmac

import pytest

from surfside.web.events import Broadcaster
from surfside.web.github import event_summary, run_fields, verify_signature
from surfside.web.models import Workflow, WorkflowRun
from surfside.web.settings import Settings, read_gh_hosts_token
from surfside.web.stats import daily_ci, durations, histogram, workflow_breakdown
from surfside.web.wiswa import parse_wiswa

if TYPE_CHECKING:
    from pathlib import Path

    from pytest_mock import MockerFixture

NOW = datetime(2026, 11, 4, 12, tzinfo=UTC)


def make_run(conclusion: str,
             *,
             days_ago: int = 0,
             status: str = 'completed',
             workflow_id: int = 1) -> WorkflowRun:
    created = NOW - timedelta(days=days_ago)
    return WorkflowRun(conclusion=conclusion,
                       created_at=created,
                       id=hash((conclusion, days_ago, status, workflow_id)),
                       name='QA',
                       project_id=1,
                       run_started_at=created,
                       status=status,
                       updated_at=created + timedelta(minutes=2),
                       workflow_id=workflow_id)


def test_parse_wiswa() -> None:
    text = """local utils = import 'utils.libjsonnet';

{
  project_type: 'python',
  want_codeql: false,  // until it is public
  homepage: 'https://example.com/',
  keywords: ['a', 'b'],
  line_width: 100,
  pyproject+: {
    project+: {},
  },
  version: utils.latest('x'),
}
"""
    assert parse_wiswa(text) == {
        '_overridden': ['pyproject', 'version'],
        'homepage': 'https://example.com/',
        'keywords': ['a', 'b'],
        'line_width': 100,
        'project_type': 'python',
        'want_codeql': False,
    }


def test_verify_signature() -> None:
    body = b'{"zen": "x"}'
    signature = 'sha256=' + hmac.new(b'secret', body, hashlib.sha256).hexdigest()
    assert verify_signature('secret', body, signature)
    assert not verify_signature('other', body, signature)
    assert not verify_signature('', body, signature)


@pytest.mark.parametrize(('type_', 'payload', 'expected'), [
    ('PushEvent', {
        'ref': 'refs/heads/master'
    }, 'Pushed to master.'),
    ('push', {
        'commits': [{}, {}],
        'ref': 'refs/heads/main'
    }, 'Pushed 2 commit(s) to main.'),
    ('IssuesEvent', {
        'action': 'opened',
        'issue': {
            'number': 3,
            'title': 'Bug'
        }
    }, 'Issue #3 opened: Bug'),
    ('WatchEvent', {}, 'Starred.'),
    ('CreateEvent', {
        'ref': 'v1',
        'ref_type': 'tag'
    }, 'Created tag v1.'),
    ('workflow_run', {
        'workflow_run': {
            'conclusion': 'failure',
            'name': 'QA',
            'run_number': 9
        }
    }, 'QA #9: failure.'),
    ('GollumEvent', {}, 'GollumEvent.'),
])
def test_event_summary(type_: str, payload: dict[str, object], expected: str) -> None:
    assert event_summary(type_, payload) == expected


def test_run_fields() -> None:
    fields = run_fields({
        'actor': {
            'login': 'Tatsh'
        },
        'conclusion': None,
        'created_at': '2026-11-04T05:00:00Z',
        'head_branch': 'master',
        'head_commit': {
            'message': 'First line\n\nBody'
        },
        'id': 5,
        'run_started_at': None,
        'status': 'in_progress',
        'workflow_id': 7,
    })
    assert fields['commit_message'] == 'First line'
    assert not fields['conclusion']
    assert fields['created_at'] == datetime(2026, 11, 4, 5, tzinfo=UTC)
    assert fields['run_started_at'] is None
    assert fields['workflow_id'] == 7


def test_daily_ci() -> None:
    runs = [
        make_run('success'),
        make_run('failure'),
        make_run('cancelled'),
        make_run('', status='in_progress'),
        make_run('success', days_ago=1)
    ]
    days = daily_ci(runs, NOW - timedelta(days=2), NOW)
    assert [d['date'] for d in days] == ['2026-11-02', '2026-11-03', '2026-11-04']
    assert days[0]['rate'] is None
    assert days[1] == {'date': '2026-11-03', 'failure': 0, 'other': 0, 'rate': 1.0, 'success': 1}
    assert days[2] == {'date': '2026-11-04', 'failure': 1, 'other': 1, 'rate': 0.5, 'success': 1}


def test_workflow_breakdown() -> None:
    workflows = {1: Workflow(id=1, name='QA', path='.github/workflows/qa.yml', project_id=1)}
    result = workflow_breakdown(
        [make_run('success'),
         make_run('failure', days_ago=1),
         make_run('skipped', workflow_id=2)], workflows)
    assert result[0]['name'] == 'QA'
    assert result[0]['rate'] == pytest.approx(0.5)
    assert result[0]['average_seconds'] == 120
    assert result[1]['rate'] is None


def test_histogram() -> None:
    assert histogram([], 10) == []
    assert histogram([5, 31, 35], 10) == [{
        'count': 1,
        'start': 0
    }, {
        'count': 0,
        'start': 10
    }, {
        'count': 0,
        'start': 20
    }, {
        'count': 2,
        'start': 30
    }]


def test_durations_skip_unfinished_runs() -> None:
    assert durations([make_run('', status='in_progress'),
                      make_run('success')]) == [{
                          'conclusion': 'success',
                          'created_at': NOW.isoformat(),
                          'name': 'QA',
                          'seconds': 120.0
                      }]


@pytest.mark.parametrize(('text', 'expected'), [
    ("  flag: true,\n  empty: null,\n  bad: 'unterminated,\n", {
        '_overridden': ['bad', 'empty'],
        'flag': True
    }),
    ('  obj: {\n  call: std.join(",", x),\n  list: [\n  self_ref: self.x,\n', {
        '_overridden': ['call', 'list', 'obj', 'self_ref']
    }),
    ("  'quoted-key': 'value',\n", {
        '_overridden': [],
        'quoted-key': 'value'
    }),
    ("  apostrophe: 'it\\'s',\n  quotes: 'say \"hi\"',\n  tab: 'a\\tb',\n  bad: 'x\\q',\n", {
        '_overridden': ['bad'],
        'apostrophe': "it's",
        'quotes': 'say "hi"',
        'tab': 'a\tb'
    }),
])
def test_parse_wiswa_literals(text: str, expected: dict[str, object]) -> None:
    assert parse_wiswa(text) == expected


def test_broadcaster_discards_when_queue_full(caplog: pytest.LogCaptureFixture) -> None:
    broadcaster = Broadcaster(max_queue_size=1)
    with broadcaster.subscribe() as queue:
        broadcaster.publish('status', 1)
        broadcaster.publish('project', 2)
        assert queue.get_nowait() == ('status', 1)
        assert queue.empty()
    assert broadcaster.subscriber_count == 0
    assert caplog.messages == ['Subscriber queue is full. Discarding `project`.']


@pytest.mark.parametrize(('fields', 'expected'), [
    ({}, (False, 'http://localhost:3000/api/auth/github/callback', False, False)),
    ({
        'github_client_id': 'id',
        'github_client_secret': 'secret',
        'origins': ('https://status.example.com',),
        'public_url': 'https://status.example.com',
        'secret_key': 'key',
        'webhook_secret': 'hook'
    }, (True, 'https://status.example.com/api/auth/github/callback', True, True)),
    ({
        'github_client_id': 'id',
        'github_client_secret': 'secret',
        'origins': ('https://status.example.com', 'http://localhost:3000'),
        'public_url': 'https://status.example.com'
    }, (False, 'https://status.example.com/api/auth/github/callback', False, False)),
])
def test_settings_properties(fields: dict[str, Any], expected: tuple[bool, str, bool,
                                                                     bool]) -> None:
    settings = Settings(database_url='sqlite+aiosqlite://',
                        github_token='',
                        github_username='',
                        **fields)
    assert (settings.github_oauth, settings.github_redirect_url, settings.manage_webhooks,
            settings.secure_cookies) == expected


def isolate_dirs(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv('GH_CONFIG_DIR', str(tmp_path / 'gh'))
    monkeypatch.setenv('XDG_CONFIG_HOME', str(tmp_path / 'config'))
    monkeypatch.setenv('XDG_DATA_HOME', str(tmp_path / 'data'))


def test_settings_load_defaults(monkeypatch: pytest.MonkeyPatch, tmp_path: Path,
                                mocker: MockerFixture) -> None:
    isolate_dirs(monkeypatch, tmp_path)
    get_password = mocker.patch('keyring.get_password', return_value='keyring-token')
    mocker.patch('getpass.getuser', return_value='me')
    settings = Settings.load()
    get_password.assert_called_once_with('tmu-github-api', 'me')
    assert settings.github_token == 'keyring-token'
    assert not settings.github_username
    assert settings.chat_effort == 'medium'
    assert settings.chat_enabled is True
    assert settings.debug is False
    assert settings.ignore_dependabot_failures is True
    assert settings.config_file == tmp_path / 'config' / 'surfside' / 'config.toml'
    assert settings.database_url == (
        f'sqlite+aiosqlite:///{tmp_path / "data" / "surfside" / "web.sqlite"}')
    assert (tmp_path / 'data' / 'surfside').is_dir()
    assert settings.origins == ('http://localhost:3000', 'http://localhost:8000')
    assert settings.static_dir is None
    assert settings.refresh_interval == 1800


def test_settings_load_gh_hosts(monkeypatch: pytest.MonkeyPatch, tmp_path: Path,
                                mocker: MockerFixture) -> None:
    isolate_dirs(monkeypatch, tmp_path)
    (tmp_path / 'gh').mkdir()
    (tmp_path / 'gh' / 'hosts.yml').write_text('github.com:\n  user: Tatsh\n  oauth_token: gh\n')
    get_password = mocker.patch('keyring.get_password')
    settings = Settings.load()
    get_password.assert_not_called()
    assert settings.github_token == 'gh'
    assert settings.github_username == 'Tatsh'


def test_settings_load_values(monkeypatch: pytest.MonkeyPatch, tmp_path: Path,
                              mocker: MockerFixture) -> None:
    isolate_dirs(monkeypatch, tmp_path)
    mocker.patch('keyring.get_password', return_value=None)
    config = tmp_path / 'c.toml'
    config.write_text(f"""[tool.surfside]
chat-effort = 'max'
chat-enabled = false
chat-model = 'claude-test'
config-file = 'ignored.toml'
coverage-exceptions = ['demo']
database-url = 'postgresql+asyncpg://db/x'
debug = false
events-interval = 90
github-client-id = 'id'
github-username = 'someone'
ignore-dependabot-failures = false
max-concurrent-requests = 9
origins = [' https://a.example.com/ ', ' ', 'https://b.example.com']
public-url = 'https://a.example.com/'
refresh-interval = 60
rp-id = 'a.example.com'
run-backfill-pages = 1
session-days = 7
static-dir = '{tmp_path}'
""")
    (tmp_path / 'secrets.toml').write_text("""[tool.surfside]
anthropic-api-key = 'anthropic'
database-url = 'postgresql+asyncpg://user:password@db/x'
github-client-secret = 'secret'
github-token = 'file-token'
registration-token = 'reg'
rtd-token = 'rtd'
secret-key = 'key'
webhook-secret = 'hook'
""")
    assert Settings.load(config, debug=True) == Settings(
        anthropic_api_key='anthropic',
        chat_effort='max',
        chat_enabled=False,
        chat_model='claude-test',
        config_file=config,
        database_url='postgresql+asyncpg://user:password@db/x',
        debug=True,
        events_interval=90,
        github_client_id='id',
        github_client_secret='secret',
        github_token='file-token',
        github_username='someone',
        ignore_dependabot_failures=False,
        max_concurrent_requests=9,
        origins=('https://a.example.com', 'https://b.example.com'),
        public_url='https://a.example.com',
        refresh_interval=60,
        registration_token='reg',
        rp_id='a.example.com',
        rtd_token='rtd',
        run_backfill_pages=1,
        secret_key='key',
        session_days=7,
        static_dir=tmp_path,
        webhook_secret='hook')


def test_settings_load_empty_values(monkeypatch: pytest.MonkeyPatch, tmp_path: Path,
                                    mocker: MockerFixture) -> None:
    isolate_dirs(monkeypatch, tmp_path)
    mocker.patch('keyring.get_password', return_value=None)
    config = tmp_path / 'c.toml'
    config.write_text("[tool.surfside]\norigins = []\nstatic-dir = ''\n")
    settings = Settings.load(config)
    assert settings.origins == ('http://localhost:3000', 'http://localhost:8000')
    assert settings.static_dir is None
    assert not settings.github_token


def test_settings_load_rejects_effort(monkeypatch: pytest.MonkeyPatch, tmp_path: Path,
                                      mocker: MockerFixture) -> None:
    isolate_dirs(monkeypatch, tmp_path)
    mocker.patch('keyring.get_password', return_value=None)
    config = tmp_path / 'c.toml'
    config.write_text("[tool.surfside]\nchat-effort = 'extreme'\n")
    with pytest.raises(ValueError, match=r'^Invalid chat effort `extreme`\.$'):
        Settings.load(config)


def test_settings_load_rejects_underscores(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    isolate_dirs(monkeypatch, tmp_path)
    config = tmp_path / 'c.toml'
    config.write_text("[tool.surfside]\nrtd_token = ''\ndatabase_url = ''\n"
                      "rtd-mapping = { my_project = 'my-project' }\n")
    with pytest.raises(ValueError, match=r'must use dashes .+: `database_url`, `rtd_token`\.$'):
        Settings.load(config)


def test_settings_load_rejects_secrets_in_config(monkeypatch: pytest.MonkeyPatch,
                                                 tmp_path: Path) -> None:
    isolate_dirs(monkeypatch, tmp_path)
    config = tmp_path / 'c.toml'
    config.write_text("[tool.surfside]\nsecret-key = 'hidden'\ngithub-token = 'hidden'\n")
    with pytest.raises(ValueError, match=r'secrets\.toml`: `github-token`, `secret-key`\.$'):
        Settings.load(config)


@pytest.mark.parametrize('key', [
    'anthropic-api-key', 'github-client-secret', 'github-token', 'registration-token', 'rtd-token',
    'secret-key', 'webhook-secret'
])
def test_settings_load_rejects_secret_in_config(tmp_path: Path, key: str) -> None:
    config = tmp_path / 'config.toml'
    config.write_text(f"[tool.surfside]\n{key} = 'hidden'\n")
    with pytest.raises(ValueError, match=rf'secrets\.toml`: `{key}`\.$'):
        Settings.load(config)


@pytest.mark.parametrize('content', ['github-token = abc', 'a = 1\na = 2'])
def test_settings_load_invalid_toml_identifies_file(tmp_path: Path, content: str) -> None:
    (tmp_path / 'secrets.toml').write_text(f'[tool.surfside]\n{content}\n')
    with pytest.raises(ValueError, match=r'secrets\.toml` is not valid TOML: '):
        Settings.load(tmp_path / 'config.toml')


def test_read_gh_hosts_token(tmp_path: Path) -> None:
    hosts = tmp_path / 'hosts.yml'
    assert read_gh_hosts_token(hosts) == ('', '')
    hosts.write_text('github.com:\n  user: Tatsh\n  users:\n    Tatsh:\n      oauth_token: abc\n')
    assert read_gh_hosts_token(hosts) == ('abc', 'Tatsh')
    hosts.write_text('github.com:\n  user: Tatsh\n  oauth_token: top\n')
    assert read_gh_hosts_token(hosts) == ('top', 'Tatsh')
