import { Bookmark, ChevronLeft, ChevronRight, Search, SearchX } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { PAGE_SIZE } from "../api";
import { useJobs, useKeywords, useSaveJob, useSettings } from "../hooks";
import { dayLabel } from "../time";
import type { Job, JobFilters } from "../types";
import { JobRow } from "./JobRow";

const EMPTY: JobFilters = { q: "", source: "", keyword: "", days: "", saved: false, page: 1 };

const selectClass =
  "rounded-lg border border-line bg-slate px-3 py-2 text-sm text-text hover:border-muted/60";

function groupByDay(items: Job[]): { label: string; jobs: Job[] }[] {
  const groups: { label: string; jobs: Job[] }[] = [];
  for (const job of items) {
    const label = dayLabel(job.first_seen);
    const last = groups[groups.length - 1];
    if (last && last.label === label) last.jobs.push(job);
    else groups.push({ label, jobs: [job] });
  }
  return groups;
}

interface Props {
  onScan: () => void;
  scanning: boolean;
}

export function JobFeed({ onScan, scanning }: Props) {
  const [filters, setFilters] = useState<JobFilters>(EMPTY);
  const [search, setSearch] = useState("");
  const jobs = useJobs(filters);
  const keywords = useKeywords();
  const settings = useSettings();
  const save = useSaveJob();

  // Wait for a pause in typing before querying.
  useEffect(() => {
    const t = setTimeout(() => setFilters((f) => (f.q === search ? f : { ...f, q: search, page: 1 })), 300);
    return () => clearTimeout(t);
  }, [search]);

  const set = <K extends keyof JobFilters>(key: K, value: JobFilters[K]) =>
    setFilters((f) => ({ ...f, [key]: value, page: key === "page" ? (value as number) : 1 }));

  const filtered = filters.q || filters.source || filters.keyword || filters.days || filters.saved;
  const clear = () => {
    setSearch("");
    setFilters(EMPTY);
  };

  const data = jobs.data;
  const groups = useMemo(() => groupByDay(data?.items ?? []), [data]);
  const totalPages = data ? Math.max(1, Math.ceil(data.total / PAGE_SIZE)) : 1;
  const from = data && data.total ? (data.page - 1) * PAGE_SIZE + 1 : 0;
  const to = data ? Math.min(data.total, data.page * PAGE_SIZE) : 0;

  return (
    <section aria-label="Job listings" className="min-w-0">
      <div className="flex flex-wrap items-center gap-2">
        <label className="relative min-w-full flex-1 sm:min-w-52">
          <span className="sr-only">Search listings</span>
          <Search size={16} aria-hidden className="absolute left-3 top-1/2 -translate-y-1/2 text-muted" />
          <input
            type="search"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search listings"
            className="w-full rounded-lg border border-line bg-slate py-2 pl-9 pr-3 text-sm placeholder:text-muted/80 hover:border-muted/60"
          />
        </label>

        <select aria-label="Source" value={filters.source} onChange={(e) => set("source", e.target.value)} className={selectClass}>
          <option value="">All sources</option>
          {(settings.data?.sources ?? []).map((s) => (
            <option key={s} value={s}>
              {s}
            </option>
          ))}
        </select>

        <select aria-label="Keyword" value={filters.keyword} onChange={(e) => set("keyword", e.target.value)} className={selectClass}>
          <option value="">All keywords</option>
          {(keywords.data ?? []).map((k) => (
            <option key={k.id} value={k.term}>
              {k.term}
            </option>
          ))}
        </select>

        <select aria-label="Found within" value={filters.days} onChange={(e) => set("days", e.target.value)} className={selectClass}>
          <option value="">Any time</option>
          <option value="1">Last 24 hours</option>
          <option value="7">Last 7 days</option>
          <option value="30">Last 30 days</option>
        </select>

        <button
          type="button"
          aria-pressed={filters.saved}
          onClick={() => set("saved", !filters.saved)}
          className={`inline-flex items-center gap-2 rounded-lg border px-3 py-2 text-sm transition ${
            filters.saved ? "border-signal text-signal" : "border-line text-text hover:border-muted/60"
          }`}
        >
          <Bookmark size={15} aria-hidden fill={filters.saved ? "currentColor" : "none"} />
          Saved
        </button>
      </div>

      <div className="mt-6" aria-busy={jobs.isFetching}>
        {jobs.isError ? (
          <div role="alert" className="rounded-lg border border-bad/50 p-5">
            <p className="font-medium">The listings didn't load.</p>
            <p className="mt-1 text-sm text-muted">{jobs.error.message}</p>
            <button
              type="button"
              onClick={() => jobs.refetch()}
              className="mt-3 rounded-lg border border-line px-3 py-1.5 text-sm text-link hover:bg-raise"
            >
              Try again
            </button>
          </div>
        ) : jobs.isPending ? (
          <ul aria-label="Loading listings" className="space-y-1">
            {[0, 1, 2, 3].map((i) => (
              <li key={i} className="space-y-2 border-b border-line/70 py-5 pl-4">
                <div className="h-4 w-2/3 animate-pulse rounded bg-raise motion-reduce:animate-none" />
                <div className="h-3 w-1/3 animate-pulse rounded bg-raise motion-reduce:animate-none" />
              </li>
            ))}
          </ul>
        ) : data && data.total === 0 ? (
          <div className="flex flex-col items-start gap-3 rounded-lg border border-dashed border-line p-8">
            <SearchX size={26} aria-hidden className="text-muted" />
            {filtered ? (
              <>
                <p className="font-medium">No listings match these filters.</p>
                <button type="button" onClick={clear} className="text-link hover:underline">
                  Clear filters
                </button>
              </>
            ) : (
              <>
                <p className="font-medium">No listings yet.</p>
                <p className="max-w-md text-sm text-muted">
                  Run a scan to search your keywords on every source. New listings show up here and in your alerts.
                </p>
                <button
                  type="button"
                  onClick={onScan}
                  disabled={scanning}
                  className="rounded-lg bg-link px-4 py-2 text-sm font-semibold text-ink hover:brightness-110 disabled:opacity-60"
                >
                  {scanning ? "Scanning…" : "Scan now"}
                </button>
              </>
            )}
          </div>
        ) : (
          <div className={jobs.isPlaceholderData ? "opacity-60 transition-opacity" : "transition-opacity"}>
            {groups.map((g) => (
              <div key={g.label}>
                <h2 className="sticky top-0 z-10 bg-ink/95 py-2 text-sm font-semibold backdrop-blur">
                  {g.label}
                </h2>
                <ul>
                  {g.jobs.map((job) => (
                    <JobRow key={job.id} job={job} onToggleSave={(j) => save.mutate({ id: j.id, saved: !j.saved })} />
                  ))}
                </ul>
              </div>
            ))}
          </div>
        )}
      </div>

      {data && data.total > 0 && (
        <nav aria-label="Pages" className="mt-6 flex items-center justify-between gap-4 text-sm">
          <span className="text-muted">
            Showing {from}–{to} of {data.total}
          </span>
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => set("page", filters.page - 1)}
              disabled={filters.page <= 1}
              className="inline-flex items-center gap-1 rounded-lg border border-line px-3 py-1.5 hover:bg-raise disabled:opacity-40"
            >
              <ChevronLeft size={16} aria-hidden /> Previous
            </button>
            <button
              type="button"
              onClick={() => set("page", filters.page + 1)}
              disabled={filters.page >= totalPages}
              className="inline-flex items-center gap-1 rounded-lg border border-line px-3 py-1.5 hover:bg-raise disabled:opacity-40"
            >
              Next <ChevronRight size={16} aria-hidden />
            </button>
          </div>
        </nav>
      )}
    </section>
  );
}
