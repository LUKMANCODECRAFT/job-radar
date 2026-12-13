import httpx
import pytest
from sqlalchemy import select

from app.config import Settings
from app.models import Job, Keyword, ScrapeRun
from app.scrapers import BaseScraper, JobData
from app.service import is_excluded, run_scrape, seed_keywords


class FakeScraper(BaseScraper):
    """Returns canned results per keyword; can be told to fail."""

    def __init__(self, name, results, fail=False):
        self.name = name
        self.results = results
        self.fail = fail
        self.calls = []

    def search(self, client, keyword):
        self.calls.append(keyword)
        if self.fail:
            raise RuntimeError("boom")
        return list(self.results.get(keyword, []))


def job(source, title, company="Acme", url=None):
    return JobData(source=source, title=title, company=company, url=url or f"https://x.test/{title}".replace(" ", "-"))


def make_settings(**kw):
    base = dict(
        exclude_terms=["senior", "lead"],
        request_delay_seconds=0,
        telegram_bot_token="",
        telegram_chat_id="",
        smtp_user="",
        smtp_password="",
        email_to="",
    )
    base.update(kw)
    return Settings(_env_file=None, **base)


@pytest.fixture
def seeded(session_factory):
    with session_factory() as db:
        db.add_all([Keyword(term="react developer"), Keyword(term="frontend developer")])
        db.commit()
    return session_factory


def run(session_factory, scrapers, settings=None, notify=None):
    sent = []

    def fake_notify(_settings, jobs):
        sent.append([j.title for j in jobs])
        return notify(_settings, jobs) if notify else {"telegram": True}

    run_id = run_scrape(
        "manual",
        session_factory=session_factory,
        settings=settings or make_settings(),
        scrapers=scrapers,
        client=httpx.Client(),
        notify_fn=fake_notify,
        sleep=lambda _s: None,
    )
    return run_id, sent


def test_stores_new_jobs_and_alerts_once(seeded):
    scraper = FakeScraper("a", {"react developer": [job("a", "React Developer"), job("a", "Frontend Engineer", "Beta")]})
    run_id, sent = run(seeded, [scraper])

    with seeded() as db:
        assert len(db.scalars(select(Job)).all()) == 2
        r = db.get(ScrapeRun, run_id)
        assert (r.status, r.found, r.new, r.alerts_sent) == ("ok", 2, 2, 2)
        assert all(j.notified for j in db.scalars(select(Job)))
    assert sorted(sent[0]) == ["Frontend Engineer", "React Developer"]


def test_second_run_finds_nothing_new_and_sends_no_alert(seeded):
    scraper = FakeScraper("a", {"react developer": [job("a", "React Developer")]})
    run(seeded, [scraper])
    _, sent = run(seeded, [scraper])

    with seeded() as db:
        assert len(db.scalars(select(Job)).all()) == 1
        latest = db.scalars(select(ScrapeRun).order_by(ScrapeRun.id.desc())).first()
        assert latest.new == 0
    assert sent == []  # notifier never called: nothing pending


def test_same_listing_under_two_keywords_is_stored_once(seeded):
    same = job("a", "React Developer", "Acme")
    scraper = FakeScraper("a", {"react developer": [same], "frontend developer": [same]})
    run(seeded, [scraper])
    with seeded() as db:
        assert len(db.scalars(select(Job)).all()) == 1


def test_same_role_on_two_boards_is_stored_once(seeded):
    a = FakeScraper("jobberman", {"react developer": [job("jobberman", "React Developer", "Acme Technologies Limited")]})
    b = FakeScraper("myjobmag", {"react developer": [job("myjobmag", "React Developer", "ACME Technologies Ltd")]})
    run(seeded, [a, b])
    with seeded() as db:
        rows = db.scalars(select(Job)).all()
        assert len(rows) == 1
        assert rows[0].source == "jobberman"  # first board wins


def test_excluded_titles_are_dropped(seeded):
    scraper = FakeScraper(
        "a", {"react developer": [job("a", "Senior React Developer"), job("a", "Junior React Developer", "B")]}
    )
    run(seeded, [scraper])
    with seeded() as db:
        assert [j.title for j in db.scalars(select(Job))] == ["Junior React Developer"]


def test_is_excluded_is_whole_word_and_punctuation_safe():
    assert is_excluded("Senior, React Dev", ["senior"])
    assert is_excluded("Head of Engineering", ["head of"])
    assert not is_excluded("Seniority Analyst", ["senior"])
    assert not is_excluded("Junior Developer", [])


def test_inactive_keywords_are_skipped(session_factory):
    with session_factory() as db:
        db.add_all([Keyword(term="on", active=True), Keyword(term="off", active=False)])
        db.commit()
    scraper = FakeScraper("a", {})
    run(session_factory, [scraper])
    assert scraper.calls == ["on"]


def test_one_failing_scraper_gives_partial_status(seeded):
    good = FakeScraper("good", {"react developer": [job("good", "React Developer")]})
    bad = FakeScraper("bad", {}, fail=True)
    run_id, _ = run(seeded, [bad, good])
    with seeded() as db:
        r = db.get(ScrapeRun, run_id)
        assert r.status == "partial"
        assert "bad" in r.errors
        assert len(db.scalars(select(Job)).all()) == 1


def test_all_scrapers_failing_gives_failed_status(seeded):
    run_id, _ = run(seeded, [FakeScraper("bad", {}, fail=True)])
    with seeded() as db:
        assert db.get(ScrapeRun, run_id).status == "failed"


def test_failed_alert_is_retried_on_next_run(seeded):
    scraper = FakeScraper("a", {"react developer": [job("a", "React Developer")]})

    run(seeded, [scraper], notify=lambda s, j: {"telegram": False})
    with seeded() as db:
        assert db.scalars(select(Job)).one().notified is False

    _, sent = run(seeded, [scraper])  # notifier works now
    with seeded() as db:
        assert db.scalars(select(Job)).one().notified is True
    assert sent == [["React Developer"]]


def test_no_channel_configured_marks_jobs_notified_without_flooding_later(seeded):
    scraper = FakeScraper("a", {"react developer": [job("a", "React Developer")]})
    run(seeded, [scraper], notify=lambda s, j: {})
    with seeded() as db:
        assert db.scalars(select(Job)).one().notified is True


def test_concurrent_run_is_refused(seeded):
    from app import service

    assert service._run_lock.acquire(blocking=False)
    try:
        run_id, _ = run(seeded, [FakeScraper("a", {})])
        assert run_id is None
    finally:
        service._run_lock.release()


def test_interrupted_runs_are_closed_out_on_startup(session_factory):
    from app.service import recover_interrupted_runs

    with session_factory() as db:
        db.add(ScrapeRun(status="running"))
        db.add(ScrapeRun(status="ok"))
        db.commit()
        assert recover_interrupted_runs(db) == 1
        statuses = sorted(r.status for r in db.scalars(select(ScrapeRun)))
        assert statuses == ["failed", "ok"]
        assert recover_interrupted_runs(db) == 0


def test_seed_keywords_only_when_empty(session_factory):
    s = make_settings(default_keywords=["one", "two"])
    with session_factory() as db:
        seed_keywords(db, s)
        seed_keywords(db, s)
        assert sorted(k.term for k in db.scalars(select(Keyword))) == ["one", "two"]
