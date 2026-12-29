# Job Radar: automated job scraper with Telegram and email alerts

A Python service that searches Nigerian job boards for your keywords on a schedule,
removes duplicates, stores everything in a database, and alerts you on Telegram and
email the moment something new appears. A React dashboard shows the feed, lets you
manage keywords, and shows how each scan went.

```
Scheduler (APScheduler, every 6 h)
   └─ for each source × each active keyword
        fetch (httpx, retries, polite delay) → parse (BeautifulSoup)
        → filter (exclude "senior", "lead"…) → dedupe → SQLite
   └─ new listings → Telegram (one message each) + email (one digest)

FastAPI  ──  /api/jobs  /api/keywords  /api/stats  /api/scrape  /api/runs
React dashboard (Vite + Tailwind + Framer Motion + TanStack Query)
```

## Run it

You need Python 3.11+ and Node 20+.

**Backend**

```bash
cd backend
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env               # then edit it (all values are optional)
python -m uvicorn app.main:app --reload --port 8000
```

On first start it creates `jobs.db`, adds your default keywords, starts the scheduler
and runs one scan straight away. API docs are at http://localhost:8000/docs.

**Dashboard**

```bash
cd frontend
npm install
npm run dev                        # http://localhost:5173
```

Vite forwards `/api` to port 8000, so there is nothing to configure in development.

**Want to see it populated first?** `python seed_demo.py` adds ten clearly fake listings
(`python seed_demo.py --remove` deletes them again). Good for screenshots.

## Set up alerts

**Telegram**

1. In Telegram, message **@BotFather**, send `/newbot`, and copy the token it gives you.
2. Send any message to your new bot.
3. Open `https://api.telegram.org/bot<YOUR_TOKEN>/getUpdates` and copy the number after `"chat":{"id":`.
4. Put both in `backend/.env` as `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID`, then restart.

**Email (Gmail example)**

1. Turn on 2-step verification for your Google account, then create an **App password**.
2. In `.env`: `SMTP_USER` = your address, `SMTP_PASSWORD` = the app password, `EMAIL_TO` = where to send alerts.

Press **Send test alert** in the dashboard to confirm each channel works.

## How it behaves

- **Duplicates.** A listing is identified by its normalised title plus company, so the same
  role is stored once even if it appears under several keywords or on both boards.
  The database enforces it with a unique constraint.
- **First run.** The first scan can find a lot. Telegram sends at most `MAX_ALERTS_PER_RUN`
  individual messages and then one line saying how many more there were. Email is one digest.
- **Failed alerts retry.** If a configured channel reports a failure, listings stay
  "not notified" and are retried on a later scan. A partially delivered Telegram batch can
  repeat messages that already succeeded; retries favor delivery over avoiding duplicates.
  If no channel is configured, listings are marked as notified so adding one later does not
  flood you with old results.
- **Partial failures.** If one board is down, the other still runs. The scan is recorded as
  "Done with errors" and the dashboard shows what went wrong.
- **One scan at a time.** A scheduled scan and a manual one never overlap.
- **Interrupted scans.** If the server stops mid-scan, that run is closed out as failed on the next start.

## Before you rely on it: check the scrapers against the real sites

**The two scrapers were written and tested against sample pages that mirror the expected
markup, not against the live sites** (they could not be reached from where this was built).
Job sites change their HTML, so run this once on your own machine:

```bash
cd backend
python check_source.py jobberman "junior react developer"
python check_source.py myjobmag  "react developer" --save tests/fixtures/myjobmag_real.html
```

It prints what was parsed: title, company, location, link. Then:

- Listings with empty company/location mean a selector needs adjusting.
- **0 jobs** usually means the markup changed, the site blocked the request, or the page is
  built by JavaScript. For the last case, swap `httpx` for Playwright inside `fetch_html`.
- To fix a selector, open the saved HTML, find a listing card, and edit the selector lists
  at the top of `app/scrapers/jobberman.py` or `myjobmag.py`. If nothing matches, a
  fallback parser still extracts title and link, so alerts keep working while you fix it.
- Save the real page into `tests/fixtures/` and add a test so it stays fixed.

Please also read each site's terms of use and `robots.txt`, keep the request delay
polite (`REQUEST_DELAY_SECONDS`), and don't scrape more often than you need to.

## Add another source (for example a tender portal)

1. Create `app/scrapers/yoursite.py` with a class that extends `BaseScraper`, sets `name` and
   `base_url`, and implements `search_url(keyword)` and `parse(html)` (see `myjobmag.py`).
2. Register it in `app/scrapers/__init__.py`.
3. Add its name to `ENABLED_SOURCES` in `.env`.

Government procurement portals fit the same shape: a search URL, a results page to parse,
and the title, issuer and link as the fields.

## Tests

```bash
cd backend && python -m pytest
```

45 tests cover duplicate detection, both parsers (including the changed-markup fallback),
the scan pipeline (dedupe across keywords and boards, exclusions, partial and total failure,
alert retry, concurrent runs), both notifiers, and the API.

## Project layout

```
backend/
  app/
    main.py          FastAPI routes + startup/scheduler wiring
    service.py       the scan pipeline
    scheduler.py     APScheduler setup
    dedupe.py        fingerprints and URL cleanup
    models.py        Job, Keyword, ScrapeRun
    scrapers/        base class + one file per site
    notifiers/       telegram.py, email.py
  tests/             pytest suite + HTML fixtures
  check_source.py    try a scraper against a live page
  seed_demo.py       demo data for screenshots
frontend/
  src/components/    feed, stats, keywords, alerts, scan history
  src/hooks.ts       TanStack Query hooks
  src/api.ts         typed API client
```

## Ideas to take it further

- Docker Compose with the API, the built dashboard and a volume for `jobs.db`.
- Move from SQLite to PostgreSQL (change `DATABASE_URL`).
- A password on the dashboard before you put it on the public internet. It has no login.
- Per-keyword alert rules, or a daily digest instead of instant messages.
