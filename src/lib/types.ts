export interface FailingWorkflow {
  name: string;
  url: string;
}

export interface Project {
  archived: boolean;
  avatar_url: string;
  commits_since: number | null;
  coverage: number | null;
  created_at: string | null;
  default_branch: string;
  description: string;
  docs_url: string;
  failing_workflows: FailingWorkflow[];
  forks: number;
  full_name: string;
  gathered_at: string | null;
  has_man_page: boolean;
  has_pages: boolean;
  has_qa: boolean;
  has_tags: boolean;
  has_tests: boolean;
  homepage: string;
  html_url: string;
  id: number;
  is_python: boolean;
  language: string;
  last_run_at: string | null;
  latest_release_date: string | null;
  latest_release_has_release: boolean;
  latest_tag: string;
  license: string;
  name: string;
  open_issues: number;
  open_pull_requests: number;
  owner: string;
  pages_in_ci: boolean;
  project_type: string;
  provider_type: string;
  pushed_at: string | null;
  qa_conclusion: string;
  refreshed_at: string;
  score: number;
  size: number;
  stars: number;
  stubs_only: boolean;
  success_rate_30d: number | null;
  tests_conclusion: string;
  topics: string[];
  watchers: number;
  wiswa: Record<string, unknown>;
  wiswa_raw?: string;
}

export interface WorkflowRun {
  actor: string;
  branch: string;
  commit_message: string;
  conclusion: string;
  created_at: string;
  event: string;
  head_sha: string;
  html_url: string;
  id: number;
  name: string;
  project_id: number;
  run_attempt: number;
  run_number: number;
  run_started_at: string | null;
  status: string;
  updated_at: string | null;
  workflow_id: number;
}

export interface Workflow {
  html_url: string;
  id: number;
  in_table: boolean;
  latest_run: WorkflowRun | null;
  name: string;
  path: string;
  project_id: number;
  state: string;
}

export interface ActivityEvent {
  actor: string;
  created_at: string;
  id: string;
  repo_full_name: string;
  source: string;
  summary: string;
  type: string;
  url: string;
}

export interface ProjectDetail {
  events: ActivityEvent[];
  project: Project;
  recent_runs: WorkflowRun[];
  workflows: Workflow[];
}

export interface DailyCI {
  date: string;
  failure: number;
  other: number;
  rate: number | null;
  success: number;
}

export interface WorkflowSummary {
  average_seconds: number | null;
  failure: number;
  name: string;
  path: string;
  rate: number | null;
  success: number;
  total: number;
  workflow_id: number;
}

export interface Snapshot {
  captured_at: string;
  commits_since: number | null;
  coverage: number | null;
  forks: number;
  open_issues: number;
  open_pull_requests: number;
  score: number;
  stars: number;
  watchers: number;
}

export interface RunDuration {
  conclusion: string;
  created_at: string;
  name: string;
  seconds: number;
}

export interface ProjectStats {
  conclusions: Record<string, number>;
  daily: DailyCI[];
  durations: RunDuration[];
  snapshots: Snapshot[];
  workflows: WorkflowSummary[];
}

export interface HistogramBucket {
  count: number;
  start: number;
}

export interface ProjectRate {
  failures: number;
  full_name: string;
  rate: number;
  runs: number;
}

export interface GlobalStats {
  conclusions: Record<string, number>;
  coverage_histogram: HistogramBucket[];
  daily: DailyCI[];
  events_daily: ({ date: string } & Record<string, number | string>)[];
  languages: Record<string, number>;
  licenses: Record<string, number>;
  project_rates: ProjectRate[];
  project_types: Record<string, number>;
  score_histogram: HistogramBucket[];
  totals: {
    failing_projects: number;
    open_issues: number;
    open_pull_requests: number;
    projects: number;
    runs: number;
    stars: number;
  };
}

export interface User {
  display_name: string;
  github_login: string | null;
  id: number;
  name: string;
}

export interface AuthState {
  first_user: boolean;
  github_oauth: boolean;
  registration_open: boolean;
  user: User | null;
}

export interface Passkey {
  backed_up: boolean;
  created_at: string;
  id: string;
  last_used_at: string | null;
  sign_count: number;
  transports: string[];
}

export interface ChatTurn {
  content: string;
  role: 'assistant' | 'user';
}

export interface RefreshStatus {
  chat_enabled?: boolean;
  manage_webhooks?: boolean;
  webhooks?: Record<string, number>;
  events_last_polled_at: string | null;
  last_error: string;
  last_finished_at: string | null;
  last_started_at: string | null;
  projects_refreshed: number;
  rate_limit_remaining: number | null;
  running: boolean;
  subscribers?: number;
  username?: string;
  webhooks_enabled?: boolean;
}
