import { useRuns } from "../hooks";
import { timeAgo } from "../time";
import type { RunStatus } from "../types";

const STATUS: Record<RunStatus, { label: string; dot: string }> = {
  running: { label: "Running", dot: "bg-link" },
  ok: { label: "Done", dot: "bg-ok" },
  partial: { label: "Done with errors", dot: "bg-signal" },
  failed: { label: "Failed", dot: "bg-bad" },
};

export function RunsPanel() {
  const { data, isPending, isError } = useRuns();

  return (
    <section aria-labelledby="runs-title">
      <h2 id="runs-title" className="font-display text-lg font-bold">
        Recent scans
      </h2>

      {isError && <p role="alert" className="mt-3 text-sm text-bad">Scan history didn't load.</p>}
      {isPending && <p className="mt-3 text-sm text-muted">Loading…</p>}
      {data?.length === 0 && <p className="mt-3 text-sm text-muted">Scans you run will be listed here.</p>}

      <ul className="mt-3 divide-y divide-line/70">
        {data?.map((r) => {
          const s = STATUS[r.status];
          return (
            <li key={r.id} className="py-3 text-sm">
              <div className="flex items-center justify-between gap-3">
                <span className="inline-flex items-center gap-2">
                  <span aria-hidden className={`size-2 rounded-full ${s.dot}`} />
                  {s.label}
                </span>
                <span className="text-muted">{timeAgo(r.started_at)}</span>
              </div>
              {r.status !== "running" && (
                <p className="mt-1 text-muted">
                  {r.new} new of {r.found} found
                  {r.alerts_sent > 0 && `, ${r.alerts_sent} alerted`}
                </p>
              )}
              {r.errors && (
                <details className="mt-1">
                  <summary className="cursor-pointer text-link hover:underline">See what went wrong</summary>
                  <pre className="mt-2 max-h-40 overflow-auto whitespace-pre-wrap break-words rounded-md bg-slate p-3 text-xs text-muted">
                    {r.errors}
                  </pre>
                </details>
              )}
            </li>
          );
        })}
      </ul>
    </section>
  );
}
