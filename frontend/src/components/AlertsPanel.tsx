import { useSettings, useTestAlert } from "../hooks";
import { useToast } from "./Toast";

function Channel({ name, on }: { name: string; on: boolean }) {
  return (
    <div className="flex items-center justify-between py-2 text-sm">
      <span>{name}</span>
      <span className={`inline-flex items-center gap-2 ${on ? "text-ok" : "text-muted"}`}>
        <span aria-hidden className={`size-2 rounded-full ${on ? "bg-ok" : "bg-line"}`} />
        {on ? "On" : "Not set up"}
      </span>
    </div>
  );
}

export function AlertsPanel() {
  const { data, isError } = useSettings();
  const test = useTestAlert();
  const toast = useToast();

  const anyOn = !!data && (data.telegram_enabled || data.email_enabled);

  const sendTest = () =>
    test.mutate(undefined, {
      onSuccess: ({ results }) => {
        const failed = Object.entries(results)
          .filter(([, ok]) => !ok)
          .map(([name]) => name);
        if (failed.length === 0) toast("Test alert sent. Check your phone or inbox.", "ok");
        else toast(`Couldn't send through ${failed.join(" and ")}. Check the details in backend/.env.`, "bad");
      },
      onError: (e) => toast(e.message, "bad"),
    });

  return (
    <section aria-labelledby="alerts-title">
      <h2 id="alerts-title" className="font-display text-lg font-bold">
        Alerts
      </h2>

      {isError && <p role="alert" className="mt-3 text-sm text-bad">Settings didn't load.</p>}

      {data && (
        <>
          <div className="mt-2 divide-y divide-line/70">
            <Channel name="Telegram" on={data.telegram_enabled} />
            <Channel name="Email" on={data.email_enabled} />
          </div>

          {!anyOn && (
            <p className="mt-2 text-sm text-muted">
              Add your Telegram bot token and chat ID, or your SMTP details, to <code>backend/.env</code>, then restart
              the server.
            </p>
          )}

          <button
            type="button"
            onClick={sendTest}
            disabled={!anyOn || test.isPending}
            className="mt-3 rounded-lg border border-line px-4 py-2 text-sm font-medium text-link hover:bg-raise disabled:opacity-40"
          >
            {test.isPending ? "Sending…" : "Send test alert"}
          </button>

          <dl className="mt-5 space-y-3 text-sm">
            <div>
              <dt className="text-muted">Sources</dt>
              <dd>{data.sources.join(", ")}</dd>
            </div>
            <div>
              <dt className="text-muted">Scans every</dt>
              <dd>
                {data.interval_minutes >= 60 && data.interval_minutes % 60 === 0
                  ? `${data.interval_minutes / 60} hours`
                  : `${data.interval_minutes} minutes`}
              </dd>
            </div>
            <div>
              <dt className="text-muted">Skips titles containing</dt>
              <dd>{data.exclude_terms.length ? data.exclude_terms.join(", ") : "Nothing"}</dd>
            </div>
          </dl>
        </>
      )}
    </section>
  );
}
