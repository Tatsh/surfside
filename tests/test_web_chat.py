from __future__ import annotations

from typing import TYPE_CHECKING, Any, cast
import logging

import anthropic
import httpx2

from ultra_todo.web.chat import ChatMessage, build_system_prompt, stream_reply
from ultra_todo.web.models import Project

if TYPE_CHECKING:
    from collections.abc import AsyncIterator

    import pytest

REQUEST = httpx2.Request('POST', 'https://api.anthropic.com/v1/messages')


class FakeStream:
    def __init__(self, texts: list[str], stop_reason: str) -> None:
        self._texts = texts
        self._stop_reason = stop_reason

    @property
    async def text_stream(self) -> AsyncIterator[str]:
        for text in self._texts:
            yield text

    async def get_final_message(self) -> Any:
        return type('Message', (), {'model': 'claude-opus-5-5', 'stop_reason': self._stop_reason})


class FakeStreamManager:
    def __init__(self, stream: FakeStream | None, error: Exception | None) -> None:
        self._error = error
        self._stream = stream

    async def __aenter__(self) -> FakeStream:
        if self._error is not None:
            raise self._error
        assert self._stream is not None
        return self._stream

    async def __aexit__(self, *_: object) -> None:
        return None


class FakeMessages:
    def __init__(self, stream: FakeStream | None = None, error: Exception | None = None) -> None:
        self.calls: list[dict[str, Any]] = []
        self._error = error
        self._stream = stream

    def stream(self, **kwargs: Any) -> FakeStreamManager:
        self.calls.append(kwargs)
        return FakeStreamManager(self._stream, self._error)


class FakeClient:
    def __init__(self, messages: FakeMessages) -> None:
        self.beta = type('Beta', (), {'messages': messages})


async def collect(messages: FakeMessages) -> list[tuple[str, dict[str, Any]]]:
    return [
        item async for item in stream_reply(cast('anthropic.AsyncAnthropic', FakeClient(messages)),
                                            effort='high',
                                            messages=[
                                                ChatMessage(content='Hi', role='user'),
                                                ChatMessage(content='Hello', role='assistant'),
                                                ChatMessage(content='Status?', role='user')
                                            ],
                                            model='claude-opus-5-5',
                                            system='System prompt')
    ]


def test_build_system_prompt_is_sorted_and_compact() -> None:
    projects = [
        Project(full_name='Tatsh/zeta',
                language='Python',
                name='zeta',
                stars=3,
                topics=['cli'],
                wiswa_raw='ignored'),
        Project(full_name='Tatsh/alpha', name='alpha', description=''),
    ]
    prompt = build_system_prompt(projects)
    assert prompt == build_system_prompt(reversed(projects))
    assert prompt.endswith('[{"name":"alpha","project_type":"other"},{"language":"Python",'
                           '"name":"zeta","project_type":"other","stars":3,"topics":["cli"]}]')
    assert prompt.startswith('You are the assistant inside ultra-todo')
    assert 'ignored' not in prompt


async def test_stream_reply_success() -> None:
    messages = FakeMessages(FakeStream(['Hel', 'lo'], 'end_turn'))
    assert await collect(messages) == [('delta', {
        'text': 'Hel'
    }), ('delta', {
        'text': 'lo'
    }), ('done', {
        'model': 'claude-opus-5-5',
        'stop_reason': 'end_turn'
    })]
    call = messages.calls[0]
    assert call['messages'] == [{
        'content': 'Hi',
        'role': 'user'
    }, {
        'content': 'Hello',
        'role': 'assistant'
    }, {
        'content': 'Status?',
        'role': 'user'
    }]
    assert call['model'] == 'claude-opus-5-5'
    assert call['output_config'] == {'effort': 'high'}
    assert call['system'] == [{
        'cache_control': {
            'type': 'ephemeral'
        },
        'text': 'System prompt',
        'type': 'text'
    }]


async def test_stream_reply_refusal() -> None:
    assert await collect(FakeMessages(FakeStream(['No'], 'refusal'))) == [('delta', {
        'text': 'No'
    }), ('error', {
        'message': 'The AI service declined to respond to the request.'
    })]


async def test_stream_reply_status_error(caplog: pytest.LogCaptureFixture) -> None:
    error = anthropic.APIStatusError('Overloaded',
                                     body=None,
                                     response=httpx2.Response(529, request=REQUEST))
    with caplog.at_level(logging.WARNING):
        assert await collect(FakeMessages(error=error)) == [('error', {
            'message': 'The AI service returned an error (529).'
        })]
    assert caplog.messages == ['Chat request failed with status 529.']


async def test_stream_reply_connection_error(caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level(logging.WARNING):
        assert await collect(
            FakeMessages(error=anthropic.APIConnectionError(request=REQUEST))) == [('error', {
                'message': 'The AI service could not be contacted.'
            })]
    assert caplog.messages == ['Chat request could not connect.']
