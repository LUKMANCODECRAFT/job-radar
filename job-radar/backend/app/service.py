"""The scrape pipeline: fetch -> filter -> dedupe -> store -> alert."""

import logging
import threading
import time
from collections.abc import Callable

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from .config import Settings, get_settings
from .database import SessionLocal, utcnow
from .dedupe import canonical_url, fingerprint, normalise
from .models import Job, Keyword, ScrapeRun
from .notifiers import dispatch
from .scrapers import BaseScraper, JobData, get_scrapers

log = logging.getLogger(__name__)

# One run at a time, whether it was started by the scheduler or the dashboard.
_run_lock = threading.Lock()


def is_running() -> bool:
    return _run_lock.locked()


def seed_keywords(db: Session, settings: Settings) -> None:
    if db.scalar(select(Keyword.id).limit(1)) is not None:
        return
    for term in settings.default_keywords:
        db.add(Keyword(term=term))
    db.commit()


def recover_interrupted_runs(db: Session) -> int:
    """A crash or restart mid-scrape leaves a run stuck on "running". Close those out."""
    stale = list(db.scalars(select(ScrapeRun).where(ScrapeRun.status == "running")))
    for run in stale:
        run.status = "failed"
        run.finished_at = utcnow()
        run.errors = (run.errors + "\n" if run.errors else "") + "interrupted: the app stopped during this run"
    if stale:
        db.commit()
    return len(stale)


def is_excluded(title: str, exclude_terms: list[str]) -> bool:
    """Whole-word match on the title, ignoring punctuation and case.

    "Senior, React Dev" is excluded by "senior"; "Seniority Analyst" is not.
    """
    t = f" {normalise(title)} "
    return any(f" {normalise(term)} " in t for term in exclude_terms if normalise(term))


def _build_job(item: JobData, fp: str, keyword: str) -> Job:
    return Job(
        fingerprint=fp,
        source=item.source,
        title=item.title[:300],
        company=item.company[:200],
        location=item.location[:200],
        url=canonical_url(item.url)[:1000] if item.url else "",
        snippet=item.snippet,
        posted_text=item.posted_text[:100],
        matched_keyword=keyword[:200],
    )


def run_scrape(
    trigger: str = "manual",
    *,
    session_factory: sessionmaker = SessionLocal,
    settings: Settings | None = None,
    scrapers: list[BaseScraper] | None = None,
    client: httpx.Client | None = None,
    notify_fn: Callable[[Settings, list[Job]], dict[str, bool]] = dispatch,
    sleep: Callable[[float], None] = time.sleep,
) -> int | None:
    """Run one full scrape. Returns the ScrapeRun id, or None if a run is already active."""
    if not _run_lock.acquire(blocking=False):
        log.info("Scrape already running; skipping %s trigger", trigger)
        return None

    settings = settings or get_settings()
    scrapers = scrapers if scrapers is not None else get_scrapers(settings.enabled_sources)
    owns_client = client is None
    client = client or httpx.Client(
        headers={"User-Agent": settings.user_agent, "Accept-Language": "en-NG,en;q=0.9"},
        timeout=settings.request_timeout_seconds,
        follow_redirects=True,
    )

    db = session_factory()
    run = ScrapeRun(trigger=trigger)
    db.add(run)
    db.commit()

    found = 0
    errors: list[str] = []
    attempted = 0
    failed = 0
    seen_this_run: set[str] = set()

    try:
        keywords = [k.term for k in db.scalars(select(Keyword).where(Keyword.active.is_(True)))]
        first_request = True

        for scraper in scrapers:
            for term in keywords:
                if not first_request:
                    sleep(settings.request_delay_seconds)
                first_request = False
                attempted += 1

                try:
                    items = scraper.search(client, term)
                except Exception as exc:
                    failed += 1
                    msg = f"{scraper.name} / '{term}': {exc}"
                    log.error(msg)
                    errors.append(msg)
                    continue

                for item in items:
                    found += 1
                    if is_excluded(item.title, settings.exclude_terms):
                        continue
                    fp = fingerprint(item.title, item.company)
                    if fp in seen_this_run:
                        continue
                    seen_this_run.add(fp)
                    if db.scalar(select(Job.id).where(Job.fingerprint == fp)) is not None:
                        continue
                    db.add(_build_job(item, fp, term))
                db.commit()

        # Alerts: everything not yet notified (includes earlier runs whose alert failed).
        pending = list(
            db.scalars(select(Job).where(Job.notified.is_(False)).order_by(Job.first_seen.desc()).limit(200))
        )
        new_count = len([j for j in pending if j.fingerprint in seen_this_run])
        alerts = 0
        if pending:
            results = notify_fn(settings, pending)
            if not results:
                # No channel configured: nothing to send, and don't flood the moment one is added.
                delivered = True
            else:
                delivered = any(results.values())
                failed_channels = [c for c, ok in results.items() if not ok]
                if failed_channels:
                    errors.append(f"alert channel(s) failed: {', '.join(failed_channels)}")
            if delivered:
                now = utcnow()
                for job in pending:
                    job.notified = True
                    job.notified_at = now
                alerts = len(pending) if results else 0
            db.commit()

        run.found = found
        run.new = new_count
        run.alerts_sent = alerts
        if attempted and failed == attempted:
            run.status = "failed"
        elif errors:
            run.status = "partial"
        else:
            run.status = "ok"
    except Exception as exc:  # defensive: never leave a run stuck in "running"
        log.exception("Scrape run crashed")
        errors.append(f"crashed: {exc}")
        run.status = "failed"
        db.rollback()
    finally:
        run.finished_at = utcnow()
        run.errors = "\n".join(errors)[:4000]
        db.merge(run)
        db.commit()
        run_id = run.id
        db.close()
        if owns_client:
            client.close()
        _run_lock.release()

    log.info("Run %s finished: status=%s found=%s new=%s", run_id, run.status, run.found, run.new)
    return run_id
