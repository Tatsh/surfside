import { fireEvent, render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it } from 'vitest';

import { makeProject } from '@/test/utils';

import ProjectsGrid from './ProjectsGrid';

const full = makeProject({
  failing_workflows: [{ name: 'QA', url: 'https://ci/qa' }],
  full_name: 'o/full',
  name: 'full',
  topics: Array.from({ length: 10 }, (_v, i) => `topic${i}`),
});
const bare = makeProject({
  commits_since: 0,
  coverage: null,
  description: '',
  full_name: 'o/bare',
  has_qa: false,
  has_tests: false,
  language: '',
  last_run_at: null,
  latest_tag: '',
  name: 'bare',
  project_type: 'c',
  topics: [],
});

const card = (name: string) =>
  screen
    .getAllByRole('link')
    .find((link) => link.getAttribute('href') === `/project/?repo=o%2F${name}`)!;

const hover = async (name: string) => {
  await userEvent.hover(card(name));
  return within(await screen.findByRole('tooltip', {}, { timeout: 2000 }));
};

describe('ProjectsGrid', () => {
  it('links each card to the project page', () => {
    render(<ProjectsGrid projects={[full, bare]} />);
    expect(card('full')).toHaveTextContent(/^1 failingv1\.0\.095\.4%Ffull/);
    expect(card('bare')).toHaveTextContent(/^CIBbare/);
  });

  it('shows badges, description, and stats on the card', () => {
    render(<ProjectsGrid projects={[full, bare]} />);
    const fullCard = within(card('full'));
    expect(fullCard.getByText('1 failing')).toBeInTheDocument();
    expect(fullCard.getByText('v1.0.0')).toBeInTheDocument();
    expect(fullCard.getByText('95.4%')).toBeInTheDocument();
    expect(fullCard.getByText('A demo project')).toBeInTheDocument();
    expect(fullCard.getByLabelText('Stars')).toHaveTextContent('7');
    expect(fullCard.getByLabelText('Open issues')).toHaveTextContent('4');
    expect(fullCard.getByLabelText('Open pull requests')).toHaveTextContent('1');
    expect(fullCard.getByLabelText('Last push')).toHaveTextContent(/ago/);
    const bareCard = within(card('bare'));
    expect(bareCard.getByText('CI')).toBeInTheDocument();
    expect(bareCard.getByTestId('HelpOutlineOutlinedIcon')).toBeInTheDocument();
    expect(bareCard.queryByText('%', { exact: false })).toBeNull();
    expect(bareCard.getByText('c')).toBeInTheDocument();
  });

  it('loads the preview image and drops it when it fails', () => {
    const { container } = render(<ProjectsGrid projects={[full]} />);
    const image = container.querySelector('img')!;
    expect(image).toHaveAttribute(
      'src',
      '/api/projects/o/full/preview.png?v=2026-11-03T00%3A00%3A00Z',
    );
    fireEvent.error(image);
    expect(container.querySelector('img')).toBeNull();
  });

  it('shows full details on hover', async () => {
    render(<ProjectsGrid projects={[full]} />);
    const details = await hover('full');
    expect(details.getByText('o/full')).toBeInTheDocument();
    expect(details.getByText('A demo project')).toBeInTheDocument();
    expect(details.getByLabelText('success')).toBeInTheDocument();
    expect(details.getByLabelText('failure')).toBeInTheDocument();
    expect(details.getByText('Failing: QA')).toBeInTheDocument();
    expect(details.getByText('CI success (30 d): 90.0%')).toBeInTheDocument();
    expect(details.getByText('python · Python · MIT')).toBeInTheDocument();
    expect(details.getByText('Release v1.0.0 (+2 commits)')).toBeInTheDocument();
    expect(details.getByText(/^Last push /)).toBeInTheDocument();
    expect(details.getByText('topic7')).toBeInTheDocument();
    expect(details.queryByText('topic8')).toBeNull();
  });

  it('shows placeholders in the details of a sparse project', async () => {
    render(<ProjectsGrid projects={[bare]} />);
    const details = await hover('bare');
    expect(details.getAllByText('n/a')).toHaveLength(2);
    expect(details.queryByText(/^Failing/)).toBeNull();
    expect(details.getByText('c · unknown language · MIT')).toBeInTheDocument();
    expect(details.getByText('Release n/a')).toBeInTheDocument();
    expect(details.queryByText('A demo project')).toBeNull();
  });
});
