import { fireEvent, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it } from 'vitest';

import { DEFAULT_HIDDEN_COLUMNS, useUIStore } from '@/lib/store';
import { lastGridProps } from '@/test/data-grid';
import { json, makeProject, mockFetch, renderWithClient, type Route } from '@/test/utils';

import ProjectsPage from './page';

const projects = [
  makeProject({ full_name: 'o/alpha', name: 'alpha', topics: ['cli'] }),
  makeProject({
    commits_since: null,
    description: 'C library',
    failing_workflows: [{ name: 'QA', url: '' }],
    full_name: 'o/beta',
    name: 'beta',
    open_issues: 6,
    open_pull_requests: 2,
    project_type: 'c',
    topics: [],
  }),
];

const setup = (route: Route = json(projects)) => {
  mockFetch({ 'GET /api/projects': route });
  return renderWithClient(<ProjectsPage />);
};

const tile = (label: string) => screen.getByText(label).parentElement!;
const shown = () => screen.getByText(/ shown$/);
const rowIds = () =>
  Array.from(document.querySelectorAll('tbody tr'), (row) => row.getAttribute('data-id'));

describe('ProjectsPage', () => {
  it('summarises the projects in tiles', async () => {
    setup();
    await waitFor(() => expect(tile('Projects')).toHaveTextContent('Projects2'));
    expect(tile('Failing CI')).toHaveTextContent('Failing CI1');
    expect(tile('Open issues')).toHaveTextContent('Open issues10');
    expect(tile('Open pull requests')).toHaveTextContent('Open pull requests3');
    expect(tile('Unreleased commits')).toHaveTextContent('Unreleased commits2');
    expect(shown()).toHaveTextContent('2 shown');
    expect(rowIds()).toEqual(['o/alpha', 'o/beta']);
  });

  it('shows a loading table and placeholder tiles', () => {
    setup(() => new Promise<Response>(() => undefined));
    expect(lastGridProps().loading).toBe(true);
    expect(document.querySelectorAll('.MuiSkeleton-root')).toHaveLength(5);
  });

  it('shows a skeleton in grid view while loading', () => {
    useUIStore.getState().setViewMode('grid');
    setup(() => new Promise<Response>(() => undefined));
    expect(document.querySelectorAll('.MuiSkeleton-rounded')).toHaveLength(1);
    expect(screen.queryByRole('button', { name: 'Reset columns' })).toBeNull();
  });

  it('reports a load failure', async () => {
    setup(json({ detail: 'Database locked' }, 500));
    expect(await screen.findByText('Could not load projects: Database locked')).toBeInTheDocument();
  });

  it('explains an empty project list', async () => {
    setup(json([]));
    expect(await screen.findByText(/No projects yet/)).toBeInTheDocument();
  });

  it('filters by search text', async () => {
    setup();
    await waitFor(() => expect(rowIds()).toHaveLength(2));
    await userEvent.type(
      screen.getByPlaceholderText('Search name, description, or topic'),
      'library',
    );
    expect(rowIds()).toEqual(['o/beta']);
    expect(shown()).toHaveTextContent('1 shown');
  });

  it('filters by project type', async () => {
    setup();
    await waitFor(() => expect(rowIds()).toHaveLength(2));
    fireEvent.mouseDown(screen.getByRole('combobox'));
    const listbox = within(screen.getByRole('listbox'));
    expect(listbox.getAllByRole('option').map((o) => o.textContent)).toEqual(['c', 'python']);
    await userEvent.click(listbox.getByRole('option', { name: 'python' }));
    expect(useUIStore.getState().typeFilter).toEqual(['python']);
    expect(rowIds()).toEqual(['o/alpha']);
  });

  it('accepts a single autofilled project type', async () => {
    setup();
    await waitFor(() => expect(rowIds()).toHaveLength(2));
    fireEvent.change(document.querySelector('.MuiSelect-nativeInput')!, { target: { value: 'c' } });
    expect(useUIStore.getState().typeFilter).toEqual(['c']);
    expect(rowIds()).toEqual(['o/beta']);
  });

  it('filters by CI status and keeps the selection when clicked again', async () => {
    setup();
    await waitFor(() => expect(rowIds()).toHaveLength(2));
    await userEvent.click(screen.getByRole('button', { name: 'Failing' }));
    expect(rowIds()).toEqual(['o/beta']);
    await userEvent.click(screen.getByRole('button', { name: 'Failing' }));
    expect(useUIStore.getState().ciFilter).toBe('failing');
    await userEvent.click(screen.getByRole('button', { name: 'Passing' }));
    expect(rowIds()).toEqual(['o/alpha']);
  });

  it('resets the table columns', async () => {
    useUIStore.getState().setColumnVisibility({ name: false });
    setup();
    await userEvent.click(screen.getByRole('button', { name: 'Reset columns' }));
    expect(useUIStore.getState().columnVisibility).toBe(DEFAULT_HIDDEN_COLUMNS);
  });

  it('switches between table and grid views', async () => {
    setup();
    await waitFor(() => expect(rowIds()).toHaveLength(2));
    await userEvent.click(screen.getByRole('button', { name: 'Grid view' }));
    expect(useUIStore.getState().viewMode).toBe('grid');
    expect(document.querySelector('table')).toBeNull();
    expect(document.querySelectorAll('a[href^="/project/"]')).toHaveLength(2);
    await userEvent.click(screen.getByRole('button', { name: 'Grid view' }));
    expect(useUIStore.getState().viewMode).toBe('grid');
    await userEvent.click(screen.getByRole('button', { name: 'Table view' }));
    expect(rowIds()).toHaveLength(2);
  });
});
