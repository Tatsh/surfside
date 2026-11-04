import { render, screen } from '@testing-library/react';
import { expect, it } from 'vitest';

import { makeProject } from '@/test/utils';

import ProjectAvatar from './ProjectAvatar';

it.each([
  ['ultra-todo', 'UT'],
  ['py_ytdl.extra-bits', 'PY'],
  ['demo', 'D'],
])('shows the initials of %s', (name, initials) => {
  render(<ProjectAvatar project={makeProject({ name })} />);
  expect(screen.getByText(initials)).toBeInTheDocument();
});

it('sizes the avatar', () => {
  render(<ProjectAvatar project={makeProject()} size={56} />);
  expect(getComputedStyle(screen.getByText('D')).width).toBe('56px');
});

it('defaults to 32 pixels', () => {
  render(<ProjectAvatar project={makeProject()} />);
  expect(getComputedStyle(screen.getByText('D')).width).toBe('32px');
});
