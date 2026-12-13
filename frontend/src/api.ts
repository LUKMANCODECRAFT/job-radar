import type { AppSettings, Job, JobFilters, JobPage, Keyword, Run, Stats } from "./types";

// Empty in development (Vite proxies /api). Set VITE_API_URL when the API lives elsewhere.
const BASE = import.meta.env.VITE_API_URL ?? "";
export const PAGE_SIZE = 20;

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response;
  try {
    res = await fetch(BASE + path, {
      ...init,
      headers: { "Content-Type": "application/json", ...init?.headers },
    });
  } catch {
    throw new ApiError(0, "Can't reach the server. Check that the backend is running on port 8000.");
  }
  if (!res.ok) {
    const body = await res.json().catch(() => null);
    const detail = body?.detail;
    const message =
      typeof detail === "string"
        ? detail
        : Array.isArray(detail)
          ? (detail[0]?.msg ?? res.statusText)
          : res.statusText;
    throw new ApiError(res.status, message);
  }
  return res.status === 204 ? (undefined as T) : ((await res.json()) as T);
}

export const api = {
  stats: () => request<Stats>("/api/stats"),
  settings: () => request<AppSettings>("/api/settings"),
  runs: (limit = 6) => request<Run[]>(`/api/runs?limit=${limit}`),

  jobs: (f: JobFilters) => {
    const p = new URLSearchParams({ page: String(f.page), page_size: String(PAGE_SIZE) });
    if (f.q.trim()) p.set("q", f.q.trim());
    if (f.source) p.set("source", f.source);
    if (f.keyword) p.set("keyword", f.keyword);
    if (f.days) p.set("days", f.days);
    if (f.saved) p.set("saved", "true");
    return request<JobPage>(`/api/jobs?${p}`);
  },
  saveJob: (id: number, saved: boolean) =>
    request<Job>(`/api/jobs/${id}`, { method: "PATCH", body: JSON.stringify({ saved }) }),

  keywords: () => request<Keyword[]>("/api/keywords"),
  addKeyword: (term: string) =>
    request<Keyword>("/api/keywords", { method: "POST", body: JSON.stringify({ term }) }),
  toggleKeyword: (id: number, active: boolean) =>
    request<Keyword>(`/api/keywords/${id}`, { method: "PATCH", body: JSON.stringify({ active }) }),
  deleteKeyword: (id: number) => request<void>(`/api/keywords/${id}`, { method: "DELETE" }),

  scan: () => request<{ status: string }>("/api/scrape", { method: "POST" }),
  testAlert: () =>
    request<{ results: Record<string, boolean> }>("/api/notifications/test", { method: "POST" }),
};
