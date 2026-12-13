import { shortDay } from "../time";
import type { Stats } from "../types";

function Figure({ value, label }: { value?: number; label: string }) {
  return (
    <div className="min-w-0 py-1 pr-6">
      <div className="num text-4xl font-bold leading-none sm:text-5xl">{value ?? "–"}</div>
      <div className="mt-2 text-sm text-muted">{label}</div>
    </div>
  );
}

function DayBars({ data }: { data: Stats["per_day"] }) {
  const max = Math.max(1, ...data.map((d) => d.count));
  const total = data.reduce((n, d) => n + d.count, 0);
  const first = data[0];
  return (
    <figure className="w-full min-w-0 lg:w-80">
      <div
        role="img"
        aria-label={`New listings per day over the last ${data.length} days: ${total} in total, up to ${max} in a day.`}
        className="flex h-16 items-end gap-1"
      >
        {data.map((d, i) => {
          const today = i === data.length - 1;
          const height = d.count === 0 ? 2 : Math.max(10, (d.count / max) * 100);
          return (
            <div
              key={d.day}
              title={`${shortDay(d.day)}: ${d.count} new`}
              style={{ height: `${height}%` }}
              className={`flex-1 rounded-[2px] ${d.count === 0 ? "bg-line" : today ? "bg-signal" : "bg-muted/55"}`}
            />
          );
        })}
      </div>
      <figcaption className="mt-2 flex justify-between text-xs text-muted">
        <span>{first ? shortDay(first.day) : ""}</span>
        <span>New listings per day</span>
        <span>Today</span>
      </figcaption>
    </figure>
  );
}

export function StatStrip({ stats }: { stats?: Stats }) {
  return (
    <section
      aria-label="Summary"
      className="flex flex-wrap items-end justify-between gap-x-12 gap-y-6 border-y border-line py-6"
    >
      <div className="grid grid-cols-2 gap-x-2 gap-y-6 sm:grid-cols-4">
        <Figure value={stats?.total_jobs} label="Listings tracked" />
        <Figure value={stats?.new_24h} label="New in 24 hours" />
        <Figure value={stats?.new_7d} label="New this week" />
        <Figure value={stats?.saved} label="Saved" />
      </div>
      {stats && <DayBars data={stats.per_day} />}
    </section>
  );
}
