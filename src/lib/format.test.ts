import { describe, expect, it, vi } from 'vitest';

import {
  conclusionHealth,
  filterProjects,
  formatDuration,
  formatPercent,
  nameHue,
  projectHealth,
  relativeTime,
} from './format';
import type { Project } from './types';

const project = (overrides: Partial<Project>) =>
  ({
    description: '',
    failing_workflows: [],
    last_run_at: '2026-11-04T00:00:00Z',
    name: 'demo',
    project_type: 'python',
    topics: [],
    ...overrides,
  }) as Project;

describe('format', () => {
  it('formats durations', () => {
    expect(formatDuration(null)).toBe('n/a');
    expect(formatDuration(42)).toBe('42s');
    expect(formatDuration(125)).toBe('2m 5s');
    expect(formatDuration(3720)).toBe('1h 2m');
  });

  it('formats percentages', () => {
    expect(formatPercent(null)).toBe('n/a');
    expect(formatPercent(0.956, 1)).toBe('95.6%');
  });

  it('formats relative times', () => {
    const now = Date.parse('2026-11-04T12:00:00Z');
    expect(relativeTime(null, now)).toBe('never');
    expect(relativeTime('2026-11-04T11:59:50Z', now)).toBe('just now');
    expect(relativeTime('2026-11-04T09:00:00Z', now)).toBe('3 hours ago');
  });

  it('maps conclusions to health', () => {
    expect(conclusionHealth('success')).toBe('success');
    expect(conclusionHealth('cancelled')).toBe('success');
    expect(conclusionHealth('timed_out')).toBe('failure');
    expect(conclusionHealth('')).toBe('none');
    expect(conclusionHealth('', 'in_progress')).toBe('running');
  });

  it('filters projects', () => {
    const projects = [
      project({ name: 'alpha', topics: ['cli'] }),
      project({ failing_workflows: [{ name: 'QA', url: '' }], name: 'beta', project_type: 'c' }),
    ];
    const all = { ciFilter: 'all' as const, search: '', typeFilter: [] };
    expect(filterProjects(projects, { ...all, search: 'CLI' }).map((p) => p.name)).toEqual([
      'alpha',
    ]);
    expect(filterProjects(projects, { ...all, ciFilter: 'failing' }).map((p) => p.name)).toEqual([
      'beta',
    ]);
    expect(filterProjects(projects, { ...all, ciFilter: 'passing' }).map((p) => p.name)).toEqual([
      'alpha',
    ]);
    expect(filterProjects(projects, { ...all, typeFilter: ['c'] }).map((p) => p.name)).toEqual([
      'beta',
    ]);
    expect(
      filterProjects([project({ description: 'Disc tools', name: 'x' })], {
        ...all,
        search: ' disc ',
      }),
    ).toHaveLength(1);
    expect(filterProjects(projects, { ...all, search: 'zzz' })).toEqual([]);
  });

  it('handles missing values and defaults', () => {
    vi.useFakeTimers({ now: Date.parse('2026-11-04T12:00:00Z') });
    expect(relativeTime('2026-11-03T12:00:00Z')).toBe('yesterday');
    expect(relativeTime(undefined)).toBe('never');
    expect(formatDuration(undefined)).toBe('n/a');
    expect(formatPercent(undefined)).toBe('n/a');
    expect(formatPercent(0.956)).toBe('96%');
    expect(conclusionHealth('skipped')).toBe('success');
    expect(conclusionHealth('neutral')).toBe('success');
    expect(conclusionHealth('failure', '')).toBe('failure');
  });

  it('maps projects to health', () => {
    expect(projectHealth(project({ failing_workflows: [{ name: 'QA', url: '' }] }))).toBe(
      'failure',
    );
    expect(projectHealth(project({}))).toBe('success');
    expect(projectHealth(project({ last_run_at: null }))).toBe('none');
  });

  it('derives a stable hue from a name', () => {
    expect(nameHue('')).toBe(7);
    expect(nameHue('ab')).toBe(nameHue('ab'));
    expect(nameHue('ab')).toBe(((7 * 31 + 97) * 31 + 98) % 360);
  });
});
