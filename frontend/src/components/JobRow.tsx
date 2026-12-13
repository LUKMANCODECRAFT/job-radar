import { motion } from "framer-motion";
import { Bookmark } from "lucide-react";
import { isFresh, timeAgo } from "../time";
import type { Job } from "../types";

const SOURCE_COLOR: Record<string, string> = {
  jobberman: "#5eead4",
  myjobmag: "#c4b5fd",
};

// Listings that appear while the page is open slide in and fade from amber.
const OPENED_AT = Date.now();

interface Props {
  job: Job;
  onToggleSave: (job: Job) => void;
}

export function JobRow({ job, onToggleSave }: Props) {
  const fresh = isFresh(job.first_seen);
  const arrivedLive = new Date(job.first_seen).getTime() > OPENED_AT;

  return (
    <motion.li
      initial={arrivedLive ? { opacity: 0, y: -10, backgroundColor: "rgba(242,181,58,0.16)" } : false}
      animate={{ opacity: 1, y: 0, backgroundColor: "rgba(242,181,58,0)" }}
      transition={{ duration: 0.9, ease: "easeOut" }}
      className="relative flex gap-4 border-b border-line/70 py-4 pl-4 pr-1 last:border-b-0"
    >
      {fresh && <span aria-hidden className="absolute inset-y-4 left-0 w-[3px] rounded-full bg-signal" />}

      <div className="min-w-0 flex-1">
        <div className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
          <a
            href={job.url}
            target="_blank"
            rel="noopener noreferrer"
            className="text-[17px] font-semibold leading-snug text-link hover:underline"
          >
            {job.title}
          </a>
          {fresh && <span className="text-sm font-medium text-signal">New</span>}
        </div>

        <div className="mt-1 flex flex-wrap items-center gap-x-4 gap-y-1 text-sm text-muted">
          {job.company && <span className="text-text">{job.company}</span>}
          {job.location && <span>{job.location}</span>}
          <span className="inline-flex items-center gap-1.5">
            <span
              aria-hidden
              className="size-2 rounded-full"
              style={{ background: SOURCE_COLOR[job.source] ?? "#8fa0ba" }}
            />
            {job.source}
          </span>
          {job.posted_text && <span>{job.posted_text}</span>}
        </div>

        {job.snippet && <p className="clamp-2 mt-2 max-w-3xl text-sm text-muted">{job.snippet}</p>}
      </div>

      <div className="flex shrink-0 flex-col items-end gap-2">
        <time dateTime={job.first_seen} className="text-xs text-muted" title={new Date(job.first_seen).toLocaleString()}>
          {timeAgo(job.first_seen)}
        </time>
        <button
          type="button"
          onClick={() => onToggleSave(job)}
          aria-pressed={job.saved}
          aria-label={job.saved ? `Remove ${job.title} from saved` : `Save ${job.title}`}
          className={`rounded-md p-1.5 transition hover:bg-raise ${job.saved ? "text-signal" : "text-muted hover:text-text"}`}
        >
          <Bookmark size={18} aria-hidden fill={job.saved ? "currentColor" : "none"} />
        </button>
      </div>
    </motion.li>
  );
}
