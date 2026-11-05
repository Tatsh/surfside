import { render, screen } from '@testing-library/react';
import { expect, it } from 'vitest';

import { makeEvent } from '@/test/utils';

import EventList from './EventList';

it('reports an empty list', () => {
  render(<EventList events={[]} />);
  expect(screen.getByText('No activity recorded yet.')).toBeInTheDocument();
});

it('lists events with links, repositories, and actors', () => {
  render(
    <EventList
      events={[
        makeEvent({ id: 'a' }),
        makeEvent({ actor: '', id: 'b', repo_full_name: '', summary: 'Starred', url: '' }),
      ]}
      showRepo
    />,
  );
  expect(screen.getAllByText('Push')).toHaveLength(2);
  expect(screen.getByRole('link', { name: 'demo' })).toHaveAttribute(
    'href',
    '/project/?repo=owner%2Fdemo',
  );
  expect(screen.getByRole('link', { name: 'Pushed 2 commits' })).toHaveAttribute(
    'href',
    'https://github.com/owner/demo/commit/abc',
  );
  expect(screen.getByText('Starred').tagName).toBe('SPAN');
  expect(screen.getByText(/^octocat · .* · poll$/)).toBeInTheDocument();
  expect(screen.getByText(/^unknown · /)).toBeInTheDocument();
});

it('links repositories that are not tracked to GitHub', () => {
  render(
    <EventList
      events={[makeEvent({ id: 'a' }), makeEvent({ id: 'b', repo_full_name: 'other/lib' })]}
      showRepo
      tracked={new Set(['owner/demo'])}
    />,
  );
  expect(screen.getByRole('link', { name: 'demo' })).toHaveAttribute(
    'href',
    '/project/?repo=owner%2Fdemo',
  );
  expect(screen.getByRole('link', { name: 'other/lib' })).toHaveAttribute(
    'href',
    'https://github.com/other/lib',
  );
});

it('hides repositories by default', () => {
  render(<EventList events={[makeEvent()]} />);
  expect(screen.queryByRole('link', { name: 'demo' })).not.toBeInTheDocument();
});
