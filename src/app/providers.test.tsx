import { useTheme } from '@mui/material/styles';
import { useQueryClient } from '@tanstack/react-query';
import { render, screen } from '@testing-library/react';
import { expect, it } from 'vitest';

import Providers from './providers';

const Probe = () => {
  const client = useQueryClient();
  const theme = useTheme();
  return (
    <span>
      {String(client.getDefaultOptions().queries?.staleTime)} {theme.shape.borderRadius}
    </span>
  );
};

it('provides the app query client and theme', () => {
  render(
    <Providers>
      <Probe />
    </Providers>,
  );
  expect(screen.getByText('60000 10')).toBeInTheDocument();
});

it('keeps the same query client across renders', () => {
  const clients: unknown[] = [];
  const Capture = () => {
    clients.push(useQueryClient());
    return null;
  };
  const { rerender } = render(
    <Providers>
      <Capture />
    </Providers>,
  );
  rerender(
    <Providers>
      <Capture />
    </Providers>,
  );
  expect(clients).toHaveLength(2);
  expect(clients[0]).toBe(clients[1]);
});
