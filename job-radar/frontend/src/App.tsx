import { useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef } from "react";
import { AlertsPanel } from "./components/AlertsPanel";
import { Header } from "./components/Header";
import { JobFeed } from "./components/JobFeed";
import { KeywordPanel } from "./components/KeywordPanel";
import { RunsPanel } from "./components/RunsPanel";
import { StatStrip } from "./components/StatStrip";
import { useToast } from "./components/Toast";
import { useScan, useStats } from "./hooks";

export default function App() {
  const qc = useQueryClient();
  const toast = useToast();
  const stats = useStats();
  const scan = useScan();

  // The id of the newest run when the person pressed "Scan now". A scan is
  // finished once a newer run exists and is no longer running.
  const awaiting = useRef<{ baseline: number } | null>(null);

  const lastRun = stats.data?.last_run;
  useEffect(() => {
    if (!awaiting.current || !lastRun) return;
    if (lastRun.id <= awaiting.current.baseline || lastRun.status === "running") return;
    awaiting.current = null;
    qc.invalidateQueries({ queryKey: ["jobs"] });
    qc.invalidateQueries({ queryKey: ["runs"] });
    if (lastRun.status === "failed") {
      toast("The scan failed. Open Recent scans to see why.", "bad");
    } else {
      const n = lastRun.new;
      toast(n === 0 ? "Scan finished. Nothing new this time." : `Scan finished. ${n} new ${n === 1 ? "listing" : "listings"}.`, "ok");
    }
  }, [lastRun, qc, toast]);

  // Scheduled scans also change the feed; refresh it quietly when one completes.
  const seenRunId = useRef<number | null>(null);
  useEffect(() => {
    if (!lastRun || lastRun.status === "running") return;
    if (seenRunId.current !== null && lastRun.id !== seenRunId.current) {
      qc.invalidateQueries({ queryKey: ["jobs"] });
      qc.invalidateQueries({ queryKey: ["runs"] });
    }
    seenRunId.current = lastRun.id;
  }, [lastRun, qc]);

  const startScan = () => {
    awaiting.current = { baseline: lastRun?.id ?? 0 };
    scan.mutate(undefined, {
      onSuccess: () => {
        qc.invalidateQueries({ queryKey: ["stats"] });
        toast("Scan started. New listings appear as they're found.", "info");
      },
      onError: (e) => {
        awaiting.current = null;
        toast(e.message, "bad");
      },
    });
  };

  const scanning = !!stats.data?.running || scan.isPending;

  return (
    <div className="mx-auto max-w-7xl px-4 py-8 sm:px-8 sm:py-12">
      <Header stats={stats.data} scanning={scanning} onScan={startScan} />
      {stats.isError && (
        <p role="alert" className="mb-6 rounded-lg border border-bad/50 p-4 text-sm">
          {stats.error.message}
        </p>
      )}
      <StatStrip stats={stats.data} />

      <main className="mt-10 grid gap-12 lg:grid-cols-[minmax(0,1fr)_21rem]">
        <JobFeed onScan={startScan} scanning={scanning} />
        <aside className="space-y-8 lg:border-l lg:border-line lg:pl-8">
          <KeywordPanel />
          <div className="border-t border-line pt-8">
            <AlertsPanel />
          </div>
          <div className="border-t border-line pt-8">
            <RunsPanel />
          </div>
        </aside>
      </main>
    </div>
  );
}
