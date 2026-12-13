export interface Job {
  id: number;
  source: string;
  title: string;
  company: string;
  location: string;
  url: string;
  snippet: string;
  posted_text: string;
  matched_keyword: string;
  first_seen: string;
  saved: boolean;
  notified: boolean;
}

export interface JobPage {
  items: Job[];
  total: number;
  page: number;
  page_size: number;
}

export interface Keyword {
  id: number;
  term: string;
  active: boolean;
}

export type RunStatus = "running" | "ok" | "partial" | "failed";

export interface Run {
  id: number;
  trigger: string;
  started_at: string;
  finished_at: string | null;
  status: RunStatus;
  found: number;
  new: number;
  alerts_sent: number;
  errors: string;
}

export interface Stats {
  total_jobs: number;
  new_24h: number;
  new_7d: number;
  saved: number;
  active_keywords: number;
  by_source: Record<string, number>;
  per_day: { day: string; count: number }[];
  last_run: Run | null;
  next_run: string | null;
  running: boolean;
}

export interface AppSettings {
  telegram_enabled: boolean;
  email_enabled: boolean;
  sources: string[];
  interval_minutes: number;
  exclude_terms: string[];
}

export interface JobFilters {
  q: string;
  source: string;
  keyword: string;
  days: string;
  saved: boolean;
  page: number;
}
