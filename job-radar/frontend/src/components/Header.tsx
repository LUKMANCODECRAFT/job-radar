import { RefreshCw } from "lucide-react";
import { timeAgo, timeUntil } from "../time";
import type { Stats } from "../types";

interface Props {
  stats?: Stats;
  scanning: boolean;
  onScan: () => void;
}

function statusLine(stats?: Stats, scanning?: boolean): string {
  if (scanning) return "Searching your keywords on every source…";
  if (!stats) return "Loading…";
  const run = stats.last_run;
  if (!run) return "No scan yet. Run one to fill the feed.";
  const when = timeAgo(run.finished_at ?? run.started_at);
  const found =
    run.status === "failed"
      ? "failed"
      : `found ${run.new} new ${run.new === 1 ? "listing" : "listings"}`;
  const next = stats.next_run ? ` Next scan in ${timeUntil(stats.next_run)}.` : "";
  return `Last scan ${when} ${found}.${next}`;
}

export function Header({ stats, scanning, onScan }: Props) {
  return (
    <header className="flex flex-wrap items-end justify-between gap-x-8 gap-y-4 pb-8">
      <div className="min-w-0">
        <h1 className="font-display text-4xl font-extrabold tracking-tight sm:text-5xl">Job Radar</h1>
        <p className="mt-2 max-w-xl text-muted">{statusLine(stats, scanning)}</p>
      </div>
      <button
        type="button"
        onClick={onScan}
        disabled={scanning}
        className="inline-flex items-center gap-2 rounded-lg bg-link px-5 py-2.5 font-semibold text-ink transition hover:brightness-110 disabled:opacity-60"
      >
        <RefreshCw size={17} aria-hidden className={scanning ? "animate-spin motion-reduce:animate-none" : ""} />
        {scanning ? "Scanning…" : "Scan now"}
      </button>
    </header>
  );
}
