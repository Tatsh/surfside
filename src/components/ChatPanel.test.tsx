import { screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';

import { useUIStore } from '@/lib/store';
import {
  json,
  makeStatus,
  mockFetch,
  renderWithClient,
  requestBody,
  type Route,
  streamResponse,
} from '@/test/utils';

import ChatPanel from './ChatPanel';

const delta = (text: string) => `event: delta\ndata: ${JSON.stringify({ text })}\n\n`;

/** A chat response that stays open until the test pushes chunks into it and closes it. */
const controlledStream = () => {
  let controller!: ReadableStreamDefaultController<Uint8Array>;
  const encoder = new TextEncoder();
  const response = new Response(
    new ReadableStream<Uint8Array>({
      start(c) {
        controller = c;
      },
    }),
  );
  return {
    close: () => controller.close(),
    push: (text: string) => controller.enqueue(encoder.encode(text)),
    route: () => response,
  };
};

/** A chat request that only settles when aborted. */
const untilAborted: Route = (init) =>
  new Promise<Response>((_resolve, reject) => {
    init!.signal!.addEventListener('abort', () =>
      reject(new DOMException('The operation was aborted.', 'AbortError')),
    );
  });

const setup = (chat: Route | undefined, chatEnabled = true) => {
  const spy = mockFetch({
    'GET /api/status': json(makeStatus({ chat_enabled: chatEnabled })),
    ...(chat ? { 'POST /api/chat': chat } : {}),
  });
  renderWithClient(<ChatPanel />);
  return spy;
};

const open = async () => {
  await userEvent.click(await screen.findByRole('button', { name: 'Open chat' }));
  return screen.getByPlaceholderText('Message');
};

const send = async (text: string) => {
  const input = screen.getByPlaceholderText('Message');
  await userEvent.type(input, text);
  await userEvent.keyboard('{Enter}');
};

const placeholder = /Ask which projects have failing CI/;

describe('ChatPanel', () => {
  it('renders nothing when the chat is disabled', async () => {
    const spy = setup(undefined, false);
    await waitFor(() => expect(spy).toHaveBeenCalled());
    await new Promise((resolve) => setTimeout(resolve, 0));
    expect(screen.queryByRole('button', { name: 'Open chat' })).toBeNull();
  });

  it('renders nothing when the chat is hidden', async () => {
    useUIStore.getState().setChatHidden(true);
    const spy = setup(undefined);
    await waitFor(() => expect(spy).toHaveBeenCalled());
    await new Promise((resolve) => setTimeout(resolve, 0));
    expect(screen.queryByRole('button', { name: 'Open chat' })).toBeNull();
  });

  it('opens, closes, and hides the panel', async () => {
    setup(undefined);
    await open();
    expect(screen.getByText(placeholder)).toBeVisible();
    expect(screen.queryByRole('button', { name: 'Open chat' })).toBeNull();
    await userEvent.click(screen.getByRole('button', { name: 'Close chat' }));
    expect(useUIStore.getState().chatOpen).toBe(false);
    await open();
    await userEvent.click(screen.getByRole('button', { name: 'Hide chat' }));
    expect(useUIStore.getState()).toMatchObject({ chatHidden: true, chatOpen: false });
    expect(screen.queryByText(placeholder)).toBeNull();
  });

  it('streams a reply into the conversation and sends the history next time', async () => {
    const first = controlledStream();
    let calls = 0;
    const spy = setup(() => {
      calls += 1;
      return calls === 1 ? first.route() : streamResponse([delta('Sure.')]);
    });
    await open();
    expect(screen.getByRole('button', { name: 'Send' })).toBeDisabled();
    await send('Which **fail**?');
    expect(screen.getByText('Which **fail**?')).toBeInTheDocument();
    expect(await screen.findByText('…')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Clear conversation' })).toBeDisabled();
    first.push(delta('Two '));
    first.push(delta('**projects**.'));
    expect(await screen.findByText('projects')).toHaveProperty('tagName', 'STRONG');
    first.close();
    expect(await screen.findByRole('button', { name: 'Send' })).toBeInTheDocument();
    expect(Element.prototype.scrollIntoView).toHaveBeenCalledWith({ block: 'end' });
    await send('Thanks');
    expect(await screen.findByText('Sure.')).toBeInTheDocument();
    expect(requestBody(spy, 'POST /api/chat', 1)).toEqual({
      messages: [
        { content: 'Which **fail**?', role: 'user' },
        { content: 'Two **projects**.', role: 'assistant' },
        { content: 'Thanks', role: 'user' },
      ],
    });
  });

  it('inserts a newline on Shift+Enter and ignores empty messages', async () => {
    const spy = setup(streamResponse([]));
    const input = await open();
    await userEvent.keyboard('{Enter}');
    await userEvent.type(input, '   ');
    await userEvent.keyboard('{Enter}');
    await userEvent.clear(input);
    await userEvent.type(input, 'line one{Shift>}{Enter}{/Shift}line two');
    expect(input).toHaveValue('line one\nline two');
    expect(spy).not.toHaveBeenCalledWith('/api/chat', expect.anything());
  });

  it('ignores new messages while a reply streams, and stops the reply on request', async () => {
    const spy = setup(untilAborted);
    await open();
    await send('First');
    expect(await screen.findByText('…')).toBeInTheDocument();
    await send('Second');
    expect(screen.queryByText('Second', { selector: 'p' })).toBeNull();
    expect(spy.mock.calls.filter(([url]) => url === '/api/chat')).toHaveLength(1);
    await userEvent.click(screen.getByRole('button', { name: 'Stop' }));
    await waitFor(() => expect(screen.queryByText('…')).toBeNull());
    expect(screen.queryByRole('alert')).toBeNull();
    expect(screen.getByText('First')).toBeInTheDocument();
  });

  it('reports a stream error and drops the empty reply', async () => {
    setup(streamResponse(['event: error\ndata: {"message":"Model unavailable."}\n\n']));
    await open();
    await send('Hello');
    expect(await screen.findByRole('alert')).toHaveTextContent('Model unavailable.');
    expect(screen.queryByText('…')).toBeNull();
  });

  it('reports a failed response', async () => {
    setup(json({}, 500));
    await open();
    await send('Hello');
    expect(await screen.findByRole('alert')).toHaveTextContent('The chat request failed (500).');
  });

  it.each([
    [new TypeError('Network down'), 'Network down'],
    [new DOMException('Offline', 'NetworkError'), 'Offline'],
    ['boom', 'boom'],
  ])('reports a request that throws %s', async (failure, message) => {
    setup(vi.fn<() => Promise<Response>>().mockRejectedValue(failure));
    await open();
    await send('Hello');
    expect(await screen.findByRole('alert')).toHaveTextContent(message);
  });

  it('clears the conversation and the error on the next message', async () => {
    let calls = 0;
    setup(() => {
      calls += 1;
      return calls === 1 ? json({}, 500) : streamResponse([delta('Fine.')]);
    });
    await open();
    await send('Hello');
    expect(await screen.findByRole('alert')).toBeInTheDocument();
    await send('Again');
    expect(await screen.findByText('Fine.')).toBeInTheDocument();
    expect(screen.queryByRole('alert')).toBeNull();
    await userEvent.click(screen.getByRole('button', { name: 'Clear conversation' }));
    expect(screen.getByText(placeholder)).toBeInTheDocument();
    expect(screen.queryByText('Fine.')).toBeNull();
  });
});
