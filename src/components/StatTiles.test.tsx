import { render, screen } from '@testing-library/react';
import { expect, it } from 'vitest';

import StatTiles from './StatTiles';

it('shows values, hints, tones, and placeholders', () => {
  const { container } = render(
    <StatTiles
      tiles={[
        { hint: '3 forks', label: 'Stars', value: 7 },
        { label: 'Failing', tone: 'error', value: 2 },
        { label: 'Passing', tone: 'success', value: 0 },
        { label: 'Loading', value: undefined },
      ]}
    />,
  );
  expect(screen.getByText('Stars')).toBeInTheDocument();
  expect(screen.getByText('3 forks')).toBeInTheDocument();
  expect(screen.getByText('7')).toBeInTheDocument();
  expect(getComputedStyle(screen.getByText('2')).color).toBe('rgb(211, 47, 47)');
  expect(getComputedStyle(screen.getByText('0')).color).toBe(
    getComputedStyle(screen.getByText('7')).color,
  );
  expect(getComputedStyle(screen.getByText('0')).color).not.toBe('rgb(211, 47, 47)');
  expect(container.querySelectorAll('.MuiSkeleton-root')).toHaveLength(1);
  expect(container.querySelectorAll('.MuiTypography-caption')).toHaveLength(1);
});
