import { describe, expect, it, vi } from 'vitest';

import { json, mockFetch, requestBody, streamResponse } from '@/test/utils';

import { parseSSE, streamChat } from './chat';

describe('parseSSE', () => {
  it('splits complete messages from the unfinished remainder', () => {
    expect(parseSSE('event: delta\ndata: {"a":1}\n\ndata: x')).toEqual({
      messages: [{ data: '{"a":1}', event: 'delta' }],
      rest: 'data: x',
    });
  });

  it('normalises CRLF, joins data lines, and defaults the event name', () => {
    expect(parseSSE('data:one\r\ndata:  two\r\n\r\n').messages).toEqual([
      { data: 'one\n two', event: 'message' },
    ]);
  });

  it('drops blocks without data and ignores other fields', () => {
    expect(parseSSE(': comment\nid: 4\n\nevent: ping\n\n')).toEqual({ messages: [], rest: '' });
  });
});

describe('streamChat', () => {
  const turns = [{ content: 'Hi', role: 'user' as const }];

  it('posts the conversation and reports deltas across chunk boundaries', async () => {
    const spy = mockFetch({
      'POST /api/chat': streamResponse([
        'event: delta\ndata: {"text":"Hel"}\n',
        '\nevent: delta\ndata: {"text":"lo"}\n\nevent: delta\ndata: {}\n\n',
        'event: done\ndata: {}\n\n',
      ]),
    });
    const onDelta = vi.fn();
    const onError = vi.fn();
    const controller = new AbortController();
    await streamChat(turns, { onDelta, onError }, controller.signal);
    expect(requestBody(spy, 'POST /api/chat')).toEqual({ messages: turns });
    expect(spy.mock.calls[0]![1]).toMatchObject({
      headers: { 'Content-Type': 'application/json' },
      signal: controller.signal,
    });
    expect(onDelta.mock.calls).toEqual([['Hel'], ['lo'], ['']]);
    expect(onError).not.toHaveBeenCalled();
  });

  it('reports error events with and without a message', async () => {
    mockFetch({
      'POST /api/chat': streamResponse([
        'event: error\ndata: {"message":"Rate limited."}\n\nevent: error\ndata: {}\n\n',
      ]),
    });
    const onError = vi.fn();
    await streamChat(turns, { onDelta: vi.fn(), onError });
    expect(onError.mock.calls).toEqual([['Rate limited.'], ['The chat request failed.']]);
  });

  it('reports a failed response', async () => {
    mockFetch({ 'POST /api/chat': json({}, 503) });
    const onError = vi.fn();
    await streamChat(turns, { onDelta: vi.fn(), onError });
    expect(onError).toHaveBeenCalledWith('The chat request failed (503).');
  });

  it('reports a response without a body', async () => {
    mockFetch({ 'POST /api/chat': new Response(null, { status: 200 }) });
    const onError = vi.fn();
    await streamChat(turns, { onDelta: vi.fn(), onError });
    expect(onError).toHaveBeenCalledWith('The chat request failed (200).');
  });
});
