import logging
import threading
from contextlib import asynccontextmanager
from datetime import timedelta

from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from . import scheduler, service
from .config import get_settings
from .database import SessionLocal, get_db, init_db, utcnow
from .models import Job, Keyword, ScrapeRun
from .notifiers import dispatch
from .schemas import (
    DayCount,
    JobOut,
    JobPage,
    JobPatch,
    KeywordIn,
    KeywordOut,
    KeywordPatch,
    RunOut,
    SettingsOut,
    StatsOut,
)

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
settings = get_settings()


def _start_background_run(trigger: str) -> bool:
    if service.is_running():
        return False
    threading.Thread(target=service.run_scrape, kwargs={"trigger": trigger}, daemon=True).start()
    return True


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    with SessionLocal() as db:
        service.seed_keywords(db, settings)
        service.recover_interrupted_runs(db)
    scheduler.start_scheduler(settings)
    if settings.scrape_on_startup:
        _start_background_run("startup")
    yield
    scheduler.stop_scheduler()


app = FastAPI(title="Job & Tender Scraper", version="1.0.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health():
    return {"status": "ok"}


# --------------------------------------------------------------------- stats
@app.get("/api/stats", response_model=StatsOut)
def stats(db: Session = Depends(get_db)):
    now = utcnow()
    count = lambda *where: db.scalar(select(func.count(Job.id)).where(*where)) or 0  # noqa: E731

    by_source = dict(db.execute(select(Job.source, func.count(Job.id)).group_by(Job.source)).all())

    since = (now - timedelta(days=13)).replace(hour=0, minute=0, second=0, microsecond=0)
    buckets = {(since + timedelta(days=i)).date().isoformat(): 0 for i in range(14)}
    for (first_seen,) in db.execute(select(Job.first_seen).where(Job.first_seen >= since)):
        key = first_seen.date().isoformat()
        if key in buckets:
            buckets[key] += 1

    last_run = db.scalar(select(ScrapeRun).order_by(ScrapeRun.started_at.desc()).limit(1))
    return StatsOut(
        total_jobs=count(),
        new_24h=count(Job.first_seen >= now - timedelta(hours=24)),
        new_7d=count(Job.first_seen >= now - timedelta(days=7)),
        saved=count(Job.saved.is_(True)),
        active_keywords=db.scalar(select(func.count(Keyword.id)).where(Keyword.active.is_(True))) or 0,
        by_source=by_source,
        per_day=[DayCount(day=d, count=c) for d, c in buckets.items()],
        last_run=RunOut.model_validate(last_run) if last_run else None,
        next_run=scheduler.next_run_time(),
        running=service.is_running(),
    )


@app.get("/api/settings", response_model=SettingsOut)
def read_settings():
    return SettingsOut(
        telegram_enabled=settings.telegram_enabled,
        email_enabled=settings.email_enabled,
        sources=settings.enabled_sources,
        interval_minutes=settings.scrape_interval_minutes,
        exclude_terms=settings.exclude_terms,
    )


# ---------------------------------------------------------------------- jobs
@app.get("/api/jobs", response_model=JobPage)
def list_jobs(
    q: str | None = None,
    source: str | None = None,
    keyword: str | None = None,
    saved: bool | None = None,
    days: int | None = Query(default=None, ge=1, le=365),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    where = []
    if q:
        like = f"%{q.strip()}%"
        where.append(or_(Job.title.ilike(like), Job.company.ilike(like), Job.snippet.ilike(like)))
    if source:
        where.append(Job.source == source)
    if keyword:
        where.append(Job.matched_keyword == keyword)
    if saved is not None:
        where.append(Job.saved.is_(saved))
    if days:
        where.append(Job.first_seen >= utcnow() - timedelta(days=days))

    total = db.scalar(select(func.count(Job.id)).where(*where)) or 0
    items = db.scalars(
        select(Job)
        .where(*where)
        .order_by(Job.first_seen.desc(), Job.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return JobPage(items=[JobOut.model_validate(j) for j in items], total=total, page=page, page_size=page_size)


@app.patch("/api/jobs/{job_id}", response_model=JobOut)
def patch_job(job_id: int, body: JobPatch, db: Session = Depends(get_db)):
    job = db.get(Job, job_id)
    if job is None:
        raise HTTPException(404, "Job not found")
    job.saved = body.saved
    db.commit()
    return job


# ------------------------------------------------------------------ keywords
@app.get("/api/keywords", response_model=list[KeywordOut])
def list_keywords(db: Session = Depends(get_db)):
    return db.scalars(select(Keyword).order_by(Keyword.term)).all()


@app.post("/api/keywords", response_model=KeywordOut, status_code=201)
def add_keyword(body: KeywordIn, db: Session = Depends(get_db)):
    exists = db.scalar(select(Keyword).where(func.lower(Keyword.term) == body.term.lower()))
    if exists:
        raise HTTPException(409, "That keyword already exists")
    kw = Keyword(term=body.term)
    db.add(kw)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "That keyword already exists")
    return kw


@app.patch("/api/keywords/{keyword_id}", response_model=KeywordOut)
def patch_keyword(keyword_id: int, body: KeywordPatch, db: Session = Depends(get_db)):
    kw = db.get(Keyword, keyword_id)
    if kw is None:
        raise HTTPException(404, "Keyword not found")
    kw.active = body.active
    db.commit()
    return kw


@app.delete("/api/keywords/{keyword_id}", status_code=204)
def delete_keyword(keyword_id: int, db: Session = Depends(get_db)):
    kw = db.get(Keyword, keyword_id)
    if kw is None:
        raise HTTPException(404, "Keyword not found")
    db.delete(kw)
    db.commit()


# ---------------------------------------------------------------- scrape runs
@app.get("/api/runs", response_model=list[RunOut])
def list_runs(limit: int = Query(default=10, ge=1, le=50), db: Session = Depends(get_db)):
    return db.scalars(select(ScrapeRun).order_by(ScrapeRun.started_at.desc()).limit(limit)).all()


@app.post("/api/scrape", status_code=202)
def trigger_scrape():
    if not _start_background_run("manual"):
        raise HTTPException(409, "A scrape is already running")
    return {"status": "started"}


@app.post("/api/notifications/test")
def test_notifications():
    if not (settings.telegram_enabled or settings.email_enabled):
        raise HTTPException(400, "No alert channel is configured. Set Telegram or SMTP values in .env")
    sample = Job(
        fingerprint="test",
        source="test",
        title="Test alert: Junior React Developer",
        company="Your Alerts Are Working",
        location="Abuja",
        url="https://example.com/test",
        snippet="",
        posted_text="just now",
        matched_keyword="test",
    )
    return {"results": dispatch(settings, [sample])}
