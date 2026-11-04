import type { CIFilter } from './store';
import type { Project } from './types';

export type Health = 'failure' | 'none' | 'running' | 'success';

const relativeFormat = new Intl.RelativeTimeFormat('en', { numeric: 'auto' });
const RELATIVE_UNITS: [Intl.RelativeTimeFormatUnit, number][] = [
  ['year', 31_536_000],
  ['month', 2_592_000],
  ['week', 604_800],
  ['day', 86_400],
  ['hour', 3_600],
  ['minute', 60],
];

export const relativeTime = (iso: string | null | undefined, now = Date.now()): string => {
  if (!iso) {
    return 'never';
  }
  const seconds = (new Date(iso).getTime() - now) / 1000;
  for (const [unit, size] of RELATIVE_UNITS) {
    if (Math.abs(seconds) >= size) {
      return relativeFormat.format(Math.round(seconds / size), unit);
    }
  }
  return 'just now';
};

export const formatDuration = (seconds: number | null | undefined): string => {
  if (seconds === null || seconds === undefined) {
    return 'n/a';
  }
  const total = Math.round(seconds);
  const h = Math.floor(total / 3600);
  const m = Math.floor((total % 3600) / 60);
  const s = total % 60;
  return h ? `${h}h ${m}m` : m ? `${m}m ${s}s` : `${s}s`;
};

export const formatPercent = (fraction: number | null | undefined, digits = 0): string =>
  fraction === null || fraction === undefined ? 'n/a' : `${(fraction * 100).toFixed(digits)}%`;

export const conclusionHealth = (conclusion: string, status = 'completed'): Health => {
  if (status && status !== 'completed') {
    return 'running';
  }
  switch (conclusion) {
    case 'success':
    case 'skipped':
    case 'neutral':
    case 'cancelled':
      return 'success';
    case '':
      return 'none';
    default:
      return 'failure';
  }
};

export const projectHealth = (project: Project): Health =>
  project.failing_workflows.length ? 'failure' : project.last_run_at ? 'success' : 'none';

export const filterProjects = (
  projects: readonly Project[],
  { ciFilter, search, typeFilter }: { ciFilter: CIFilter; search: string; typeFilter: string[] },
): Project[] => {
  const needle = search.trim().toLowerCase();
  return projects.filter(
    (p) =>
      (!needle ||
        p.name.toLowerCase().includes(needle) ||
        p.description.toLowerCase().includes(needle) ||
        p.topics.some((t) => t.includes(needle))) &&
      (!typeFilter.length || typeFilter.includes(p.project_type)) &&
      (ciFilter === 'all' || (ciFilter === 'failing') === (projectHealth(p) === 'failure')),
  );
};

/** Stable hue for a project name, used for placeholder avatars. */
export const nameHue = (name: string): number =>
  Array.from(name).reduce((hash, c) => (hash * 31 + c.charCodeAt(0)) % 360, 7);
