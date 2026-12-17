import { act, render, within } from '@testing-library/react';
import { describe, expect, it } from 'vitest';

import { DEFAULT_HIDDEN_COLUMNS, useUIStore } from '@/lib/store';
import { lastGridProps } from '@/test/data-grid';
import { makeProject } from '@/test/utils';

import ProjectsTable, { COLUMNS } from './ProjectsTable';

const projects = [
  makeProject({
    failing_workflows: [
      { name: 'QA', url: 'https://ci/qa' },
      { name: 'Tests', url: 'https://ci/tests' },
    ],
    full_name: 'o/full',
    name: 'full',
  }),
  makeProject({
    commits_since: 3,
    coverage: 70,
    docs_url: '',
    full_name: 'o/untagged',
    has_qa: false,
    has_tests: false,
    html_url: 'https://github.com/o/untagged',
    last_run_at: null,
    latest_tag: '',
    name: 'untagged',
    open_issues: 0,
    pushed_at: null,
    topics: ['a', 'b'],
  }),
  makeProject({
    commits_since: null,
    coverage: 40,
    full_name: 'o/tree',
    html_url: 'https://github.com/o/tree',
    latest_release_has_release: false,
    latest_tag: 'v2',
    name: 'tree',
  }),
  makeProject({ coverage: null, full_name: 'o/none', name: 'none' }),
];

const renderTable = () => {
  const view = render(<ProjectsTable loading={false} projects={projects} />);
  const cell = (id: string, field: string) =>
    view.container.querySelector<HTMLElement>(`tr[data-id="${id}"] td[data-field="${field}"]`)!;
  return { cell, ...view };
};

describe('ProjectsTable', () => {
  it('uses the project name as the row ID and passes the store settings', () => {
    const { container } = renderTable();
    expect(
      Array.from(container.querySelectorAll('tbody tr'), (row) => row.getAttribute('data-id')),
    ).toEqual(['o/full', 'o/untagged', 'o/tree', 'o/none']);
    expect(lastGridProps()).toMatchObject({
      columnVisibilityModel: DEFAULT_HIDDEN_COLUMNS,
      density: 'standard',
      loading: false,
      sortModel: [{ field: 'score', sort: 'desc' }],
    });
  });

  it('writes grid changes to the store', () => {
    renderTable();
    const props = lastGridProps();
    act(() => {
      props.onColumnVisibilityModelChange!({ name: false }, {} as never);
      props.onDensityChange!('compact');
      props.onSortModelChange!([{ field: 'name', sort: 'asc' }], {} as never);
    });
    expect(useUIStore.getState()).toMatchObject({
      columnVisibility: { name: false },
      density: 'compact',
      sortModel: [{ field: 'name', sort: 'asc' }],
    });
    expect(lastGridProps()).toMatchObject({ density: 'compact' });
  });

  it('links the project name', () => {
    const { cell } = renderTable();
    expect(within(cell('o/full', 'name')).getByRole('link', { name: 'full' })).toHaveAttribute(
      'href',
      '/project/?repo=o%2Ffull',
    );
  });

  it('lists failing workflows or shows the health', () => {
    const { cell } = renderTable();
    const failing = within(cell('o/full', 'ci'));
    expect(failing.getByRole('link', { name: 'QA' })).toHaveAttribute('href', 'https://ci/qa');
    expect(failing.getByRole('link', { name: 'Tests' })).toHaveAttribute(
      'href',
      'https://ci/tests',
    );
    expect(failing.getByTestId('CancelIcon')).toBeInTheDocument();
    expect(within(cell('o/tree', 'ci')).getByTestId('CheckCircleIcon')).toBeInTheDocument();
  });

  it('sorts workflows by failure count', () => {
    const column = COLUMNS.find((c) => c.field === 'ci')!;
    expect(column.sortComparator!(1, 3, {} as never, {} as never)).toBeLessThan(0);
  });

  it('shows QA and test conclusions only for projects with those workflows', () => {
    const { cell } = renderTable();
    expect(within(cell('o/full', 'qa_conclusion')).getByLabelText('success')).toBeInTheDocument();
    expect(
      within(cell('o/full', 'tests_conclusion')).getByLabelText('failure'),
    ).toBeInTheDocument();
    expect(cell('o/untagged', 'qa_conclusion')).toHaveTextContent('n/a');
    expect(cell('o/untagged', 'tests_conclusion')).toHaveTextContent('n/a');
  });

  it('formats the success rate and colours coverage by threshold', () => {
    const { cell } = renderTable();
    expect(cell('o/full', 'success_rate_30d')).toHaveTextContent('90.0%');
    expect(cell('o/full', 'coverage')).toHaveTextContent('95.4%');
    expect(
      cell('o/full', 'coverage').querySelector('.MuiLinearProgress-colorSuccess'),
    ).not.toBeNull();
    expect(
      cell('o/untagged', 'coverage').querySelector('.MuiLinearProgress-colorWarning'),
    ).not.toBeNull();
    expect(
      cell('o/tree', 'coverage').querySelector('.MuiLinearProgress-colorError'),
    ).not.toBeNull();
    expect(cell('o/none', 'coverage')).toHaveTextContent('n/a');
  });

  it('links releases, tags, and unreleased commits', () => {
    const { cell } = renderTable();
    expect(within(cell('o/full', 'latest_tag')).getByRole('link')).toHaveAttribute(
      'href',
      'https://github.com/owner/demo/releases/tag/v1.0.0',
    );
    expect(within(cell('o/tree', 'latest_tag')).getByRole('link')).toHaveAttribute(
      'href',
      'https://github.com/o/tree/tree/v2',
    );
    expect(cell('o/untagged', 'latest_tag')).toHaveTextContent('n/a');
    expect(
      within(cell('o/full', 'commits_since')).getByRole('link', { name: '2' }),
    ).toHaveAttribute('href', 'https://github.com/owner/demo/compare/v1.0.0...HEAD');
    expect(cell('o/untagged', 'commits_since')).toHaveTextContent('3');
    expect(within(cell('o/untagged', 'commits_since')).queryByRole('link')).toBeNull();
    expect(cell('o/tree', 'commits_since')).toHaveTextContent('n/a');
  });

  it('links documentation when present', () => {
    const { cell } = renderTable();
    expect(within(cell('o/full', 'docs_url')).getByRole('link', { name: 'docs' })).toHaveAttribute(
      'href',
      'https://docs.example.com',
    );
    expect(cell('o/untagged', 'docs_url')).toHaveTextContent('n/a');
  });

  it('links non-zero counts to their GitHub pages', () => {
    const { cell } = renderTable();
    expect(within(cell('o/full', 'open_issues')).getByRole('link', { name: '4' })).toHaveAttribute(
      'href',
      'https://github.com/owner/demo/issues',
    );
    expect(cell('o/untagged', 'open_issues')).toHaveTextContent('0');
    expect(within(cell('o/untagged', 'open_issues')).queryByRole('link')).toBeNull();
    expect(cell('o/full', 'size')).toHaveTextContent('120');
    expect(within(cell('o/full', 'size')).queryByRole('link')).toBeNull();
  });

  it('shows dates relative to now with the exact time as a label', () => {
    const { cell } = renderTable();
    expect(
      within(cell('o/full', 'pushed_at')).getByLabelText(
        new Date('2026-11-02T00:00:00Z').toLocaleString(),
      ),
    ).toHaveTextContent(/ago|yesterday|in /);
    expect(cell('o/untagged', 'pushed_at')).toHaveTextContent('never');
  });

  it('places the release date after the latest release', () => {
    const fields = COLUMNS.map((c) => c.field);
    expect(fields.indexOf('latest_release_date')).toBe(fields.indexOf('latest_tag') + 1);
    const { cell } = renderTable();
    expect(
      within(cell('o/full', 'latest_release_date')).getByLabelText(
        new Date('2026-10-01T00:00:00Z').toLocaleString(),
      ),
    ).toHaveTextContent(/ago|yesterday|in /);
  });

  it('joins topics', () => {
    const { cell } = renderTable();
    expect(cell('o/untagged', 'topics')).toHaveTextContent('a, b');
  });
});
