import type { ChatTurn } from './types';

export interface SSEMessage {
  data: string;
  event: string;
}

/** Splits a server-sent event buffer into complete messages and the unfinished remainder. */
export const parseSSE = (buffer: string): { messages: SSEMessage[]; rest: string } => {
  const blocks = buffer.replace(/\r\n/g, '\n').split('\n\n');
  const rest = blocks.splice(-1).join('');
  const messages = blocks.flatMap((block) => {
    let event = 'message';
    const data: string[] = [];
    for (const line of block.split('\n')) {
      if (line.startsWith('event:')) {
        event = line.slice(6).trim();
      } else if (line.startsWith('data:')) {
        data.push(line.slice(5).replace(/^ /, ''));
      }
    }
    return data.length ? [{ data: data.join('\n'), event }] : [];
  });
  return { messages, rest };
};

export interface ChatHandlers {
  onDelta: (text: string) => void;
  onError: (message: string) => void;
}

/** Streams a reply for `messages`. Resolves when the stream ends. */
export const streamChat = async (
  messages: ChatTurn[],
  { onDelta, onError }: ChatHandlers,
  signal?: AbortSignal,
): Promise<void> => {
  const response = await fetch('/api/chat', {
    body: JSON.stringify({ messages }),
    headers: { 'Content-Type': 'application/json' },
    method: 'POST',
    signal,
  });
  if (!response.ok || !response.body) {
    onError(`The chat request failed (${response.status}).`);
    return;
  }
  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
  let buffer = '';
  for (;;) {
    const { done, value } = await reader.read();
    if (done) {
      return;
    }
    const parsed = parseSSE(buffer + value);
    buffer = parsed.rest;
    for (const { data, event } of parsed.messages) {
      const payload = JSON.parse(data) as { message?: string; text?: string };
      if (event === 'delta') {
        onDelta(payload.text ?? '');
      } else if (event === 'error') {
        onError(payload.message ?? 'The chat request failed.');
      }
    }
  }
};
