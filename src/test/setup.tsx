import '@testing-library/jest-dom/vitest';

import { cleanup } from '@testing-library/react';
import type { AnchorHTMLAttributes, Ref } from 'react';
import { afterEach, beforeEach, vi } from 'vitest';

import { useUIStore } from '@/lib/store';

import { FakeEventSource, media } from './utils';

vi.mock('next/navigation', () => ({
  usePathname: vi.fn(),
  useSearchParams: vi.fn(),
}));

vi.mock('next/link', () => ({
  default: ({
    href,
    ref,
    ...props
  }: AnchorHTMLAttributes<HTMLAnchorElement> & { ref?: Ref<HTMLAnchorElement> }) => (
    <a href={href} ref={ref} {...props} />
  ),
}));

vi.mock('@simplewebauthn/browser', () => ({
  browserSupportsWebAuthn: vi.fn(),
  startAuthentication: vi.fn(),
  startRegistration: vi.fn(),
}));

vi.mock('@mui/x-data-grid', async (importOriginal) => ({
  ...(await importOriginal<object>()),
  DataGrid: (await import('./data-grid')).FakeDataGrid,
}));

class FakeResizeObserver {
  disconnect = vi.fn();
  observe = vi.fn();
  unobserve = vi.fn();
}

// MUI still subscribes to colour scheme changes with the legacy listener methods.
const legacyListeners = { addListener: vi.fn(), removeListener: vi.fn() };

window.matchMedia = (query: string) =>
  ({
    ...legacyListeners,
    addEventListener: vi.fn(),
    dispatchEvent: vi.fn(),
    matches: query.includes('dark') && media.prefersDark,
    media: query,
    onchange: null,
    removeEventListener: vi.fn(),
  }) as MediaQueryList;
globalThis.ResizeObserver = FakeResizeObserver;
globalThis.EventSource = FakeEventSource as unknown as typeof EventSource;
Element.prototype.scrollIntoView = vi.fn();

const initialUIState = useUIStore.getInitialState();

beforeEach(async () => {
  const navigation = await import('next/navigation');
  const webauthn = await import('@simplewebauthn/browser');
  vi.mocked(navigation.usePathname).mockReturnValue('/');
  vi.mocked(navigation.useSearchParams).mockReturnValue(
    new URLSearchParams() as unknown as ReturnType<typeof navigation.useSearchParams>,
  );
  vi.mocked(webauthn.browserSupportsWebAuthn).mockReturnValue(true);
});

afterEach(() => {
  cleanup();
  vi.useRealTimers();
  vi.resetAllMocks();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
  FakeEventSource.instances = [];
  media.prefersDark = false;
  localStorage.clear();
  window.history.replaceState(null, '', '/');
  useUIStore.setState(initialUIState, true);
});
