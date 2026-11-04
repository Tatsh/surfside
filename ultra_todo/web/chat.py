"""Chat with Claude about the tracked projects."""
from __future__ import annotations

from typing import TYPE_CHECKING, Any, Literal
import json
import logging

from pydantic import BaseModel, Field
import anthropic

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Iterable

    from anthropic.types.beta import BetaAssistantMessageParam, BetaUserMessageParam

    from ultra_todo.typing import ChatEffort

    from .models import Project

__all__ = ('ChatMessage', 'ChatRequest', 'build_system_prompt', 'stream_reply')

log = logging.getLogger(__name__)

_PROJECT_FIELDS = ('commits_since', 'coverage', 'description', 'failing_workflows', 'forks',
                   'language', 'latest_tag', 'license', 'name', 'open_issues', 'open_pull_requests',
                   'project_type', 'pushed_at', 'qa_conclusion', 'score', 'stars',
                   'success_rate_30d', 'tests_conclusion', 'topics')
_INSTRUCTIONS = """You are the assistant inside ultra-todo, a dashboard of the status of a \
developer's open source projects. Respond to questions about the projects using the JSON data \
below. The data is a snapshot taken when the conversation started. When the data does not resolve \
a question, report that it does not. Make responses short and use Markdown lists or tables where \
they help.

The project data follows.
"""


class ChatMessage(BaseModel):
    """A message in a chat conversation."""

    content: str = Field(max_length=20_000, min_length=1)
    """Message text."""
    role: Literal['assistant', 'user']
    """Author of the message."""


class ChatRequest(BaseModel):
    """Body of ``POST /api/chat``."""

    messages: list[ChatMessage] = Field(max_length=100, min_length=1)
    """Conversation so far, oldest first, ending with a user message."""


def build_system_prompt(projects: Iterable[Project]) -> str:
    """
    Build the system prompt with a compact snapshot of every project.

    The JSON is sorted. Identical data then produces an identical prompt, and the prompt cache is
    reused.

    Parameters
    ----------
    projects : Iterable[Project]
        Projects.

    Returns
    -------
    str
        System prompt.
    """
    rows = sorted(({
        k: v
        for k, v in p.model_dump(mode='json', include=set(_PROJECT_FIELDS)).items()
        if v not in (None, '', 0, [])
    } for p in projects),
                  key=lambda r: str(r['name']))
    return _INSTRUCTIONS + json.dumps(rows, separators=(',', ':'), sort_keys=True)


def _to_param(message: ChatMessage) -> BetaUserMessageParam | BetaAssistantMessageParam:
    if message.role == 'user':
        return {'content': message.content, 'role': 'user'}
    return {'content': message.content, 'role': 'assistant'}


async def stream_reply(client: anthropic.AsyncAnthropic, *, effort: ChatEffort,
                       messages: list[ChatMessage], model: str,
                       system: str) -> AsyncIterator[tuple[str, dict[str, Any]]]:
    """
    Stream a reply from Claude.

    Parameters
    ----------
    client : anthropic.AsyncAnthropic
        Anthropic client.
    effort : ChatEffort
        Effort level.
    messages : list[ChatMessage]
        Conversation.
    model : str
        Model ID.
    system : str
        System prompt.

    Yields
    ------
    tuple[str, dict[str, Any]]
        ``('delta', {'text': ...})`` for each piece of text, then
        ``('done', {'model': ..., 'stop_reason': ...})``, or ``('error', {'message': ...})`` when
        the request fails or is refused.
    """
    try:
        async with client.beta.messages.stream(betas=['server-side-fallback-2026-07-01'],
                                               fallbacks='default',
                                               max_tokens=16000,
                                               messages=[_to_param(m) for m in messages],
                                               model=model,
                                               output_config={'effort': effort},
                                               system=[{
                                                   'cache_control': {
                                                       'type': 'ephemeral'
                                                   },
                                                   'text': system,
                                                   'type': 'text'
                                               }]) as stream:
            async for text in stream.text_stream:
                yield 'delta', {  # ruff: ignore[yield-in-context-manager-in-async-generator]
                    'text': text
                }
            final = await stream.get_final_message()
    except anthropic.APIStatusError as e:
        log.warning('Chat request failed with status %d.', e.status_code)
        yield 'error', {'message': f'The AI service returned an error ({e.status_code}).'}
        return
    except anthropic.APIConnectionError:
        log.warning('Chat request could not connect.')
        yield 'error', {'message': 'The AI service could not be contacted.'}
        return
    if final.stop_reason == 'refusal':
        yield 'error', {'message': 'The AI service declined to respond to the request.'}
        return
    yield 'done', {'model': final.model, 'stop_reason': final.stop_reason}
